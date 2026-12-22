"""Pages for adding and editing a user's vehicles."""

from flask import Blueprint, flash, redirect, render_template, url_for, request
from flask_login import current_user, login_required

from helpbot.extensions import db
from helpbot.forms import DONT_KNOW, vehicle_form_for
from helpbot.models import Vehicle
from helpbot.nosql.conversations import delete_vehicle_conversations
from helpbot.services.vehicle_catalogue import load_catalogue, load_range, make_for_range
from helpbot.services.vehicle_matching import match_variants

vehicles = Blueprint("vehicles", __name__, url_prefix="/vehicles")

# How a Yes / No / I don't know answer is stored in vehicle.options.
# Any other answer, such as "" for I don't know, is stored as None.
OPTION_VALUES = {"yes": True, "no": False}

# Does the opposite of OPTION_VALUES, so that the form can be filled in with the stored values.
# None isn't in the dictionary, so it becomes "" for I don't know.
OPTION_ANSWERS = {True: "yes", False: "no"}


def get_own_vehicle(vehicle_id):
    """Get a vehicle by id, but only if it belongs to the logged-in user."""
    return db.first_or_404(db.select(Vehicle).filter_by(id=vehicle_id, user_id=current_user.id))


def trim_attributes(catalogue, model_value, trim):
    """Return the data-* attributes for a trim option, so the page's JavaScript can filter it.

    Every trim gets its model. A trim that only comes with some engine sizes gets those too.
    """
    attributes = {"data-model": model_value}
    family = model_value.split(":", 1)[0]
    engines = catalogue.trim_engines[family].get(trim)
    if engines:
        attributes["data-engines"] = " ".join(str(cc) for cc in engines)
    return attributes


def build_vehicle_form(**kwargs):
    """Create a vehicle form with every choice filled in from the JSON files.

    The data-* attributes let the page's JavaScript show only the models of the
    chosen make, and only the trims and engine sizes of the chosen model. The
    browser can't be trusted to do this, so the form and match_variants check
    the same things on the server.
    """
    catalogue = load_catalogue()
    form = vehicle_form_for(catalogue.options, **kwargs)
    form.make.choices = sorted(catalogue.makes)
    # The value carries the car range, so the view knows which JSON to use.
    form.model.choices = [
        (f"{family}:{name}", label, {"data-make": make})
        for make, ranges in catalogue.makes.items()
        for family, name, label in ranges
    ]
    form.trim.choices = [DONT_KNOW] + [
        (trim, trim, trim_attributes(catalogue, model_value, trim))
        for model_value, trims in catalogue.trims.items()
        for trim in trims
    ]
    form.engine_cc.choices = [DONT_KNOW] + [
        (cc, f"{cc} cc", {"data-family": family})
        for family, sizes in catalogue.engines.items()
        for cc in sizes
    ]
    # The page's JavaScript uses this to hide the questions the chosen range doesn't ask.
    # fill_vehicle only stores the answers for the chosen range, so this is only for convenience.
    form.option_families = {
        f"option_{key}": " ".join(families) for key, families in catalogue.option_families.items()
    }
    return form


def fill_vehicle(form, vehicle):
    """Check the submitted form and copy it onto the vehicle, so add and edit share the same checks.

    Return False if the form is invalid or the car doesn't match its range, and
    leave the vehicle unchanged. The user_id isn't set here, because add sets it
    and an edited car keeps its owner.
    """
    if not form.validate_on_submit():
        return False

    # The model value is "family:model", so match_variants can find the right JSON.
    family, model = form.model.data.split(":", 1)
    result = match_variants(
        family, model, form.trim.data, form.engine_cc.data, form.build_year.data, form.build_month.data
    )
    if result.status == "rejected":
        # The reason can be about the trim, engine or date, so it is shown at the top of the form.
        form.form_errors.append(result.reason)
        return False

    vehicle.range_id = family
    vehicle.model = model
    # Ambiguous cars are saved without a variant until it is confirmed, see decision 6.
    vehicle.variant_id = result.variants[0].id if result.status == "matched" else None
    vehicle.trim = form.trim.data
    vehicle.engine_cc = form.engine_cc.data
    vehicle.build_year = form.build_year.data
    vehicle.build_month = form.build_month.data
    vehicle.gearbox = form.gearbox.data
    # Only store the options that belong to this car's range.
    vehicle.options = {
        key: OPTION_VALUES.get(getattr(form, f"option_{key}").data)
        for key in load_range(family).options
    }
    vehicle.mileage = form.mileage.data
    vehicle.last_service_date = form.last_service_date.data
    vehicle.last_service_mileage = form.last_service_mileage.data
    return True


@vehicles.route("/")
@login_required
def index():
    """Show the user's own vehicles."""
    # The view only shows the user's own cars, so the query is filtered by user_id.
    cars = db.session.scalars(db.select(Vehicle).filter_by(user_id=current_user.id).order_by(Vehicle.created_at)).all()
    return render_template("vehicles/index.html", vehicles=cars)


@vehicles.route("/add", methods=["GET", "POST"])
@login_required
def add():
    """Show the add-vehicle form, and save the car when it matches a supported range."""
    form = build_vehicle_form()
    vehicle = Vehicle(user_id=current_user.id)

    if fill_vehicle(form, vehicle):
        db.session.add(vehicle)
        db.session.commit()
        flash("Vehicle added.")
        # Redirect after a successful POST, so refreshing the page can't add it again.
        return redirect(url_for("vehicles.index"))

    return render_template("vehicles/add.html", form=form)


@vehicles.route("/<int:vehicle_id>/edit", methods=["GET", "POST"])
@login_required
def edit(vehicle_id):
    """Edit a vehicle."""
    vehicle = get_own_vehicle(vehicle_id)
    form = build_vehicle_form(obj=vehicle)
    # add.html is shared with the add page, so the button text is changed here.
    form.submit.label.text = "Save changes"

    if request.method == "GET":
        # The dropdown values are "family:model", so build the value from the saved car.
        form.model.data = f"{vehicle.range_id}:{vehicle.model}"
        form.make.data = make_for_range(vehicle.range_id)

        for key, value in vehicle.options.items():
            # If the form has a field for this option, set its data to "yes", "no" or "".
            if hasattr(form, f"option_{key}"):
                getattr(form, f"option_{key}").data = OPTION_ANSWERS.get(value, "")

    if fill_vehicle(form, vehicle):
        # The car came from the database, so committing is enough to save the changes.
        db.session.commit()
        flash("Vehicle updated.")
        return redirect(url_for("vehicles.index"))

    return render_template("vehicles/add.html", form=form, heading="Edit your car")


@vehicles.route("/<int:vehicle_id>/delete", methods=["POST"])
@login_required
def delete(vehicle_id):
    """Delete one of the user's cars and its chat history."""
    vehicle = get_own_vehicle(vehicle_id)                           # 404 if it isn't theirs
    delete_vehicle_conversations(current_user.id, vehicle_id)
    db.session.delete(vehicle)
    db.session.commit()
    flash("Car deleted.")
    return redirect(url_for("vehicles.index"))