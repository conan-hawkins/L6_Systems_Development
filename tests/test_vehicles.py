"""Tests for the vehicle pages."""

import pytest

from helpbot.extensions import db
from helpbot.models import User, Vehicle
from helpbot.services.vehicle_catalogue import load_catalogue
from helpbot.views import vehicles as vehicles_view

# User credentials for logging in. The tests don't care about the password, just that the user exists.
EMAIL = "t@example.com"
PASSWORD = "correct-horse-battery"
ADD_URL = "/vehicles/add"

# A second user, to test that the index page only shows the logged-in user's information.
EMAIL_2 = "other@example.com"
PASSWORD_2 = "correct-horse-battery"

# A valid Golf with no optional details. Each test overrides what it needs. Submitted using the add-vehicle form.
BASE = {
    "make": "Volkswagen",
    "model": "vw_golf_mk2:Golf",
    "gearbox": "manual",
    "mileage": "90000",
    "build_year": "1988",
}

# A valid vehicle for the second user, added straight to the database, so it uses the model's column names.
USER_2_CAR = {
    "range_id": "vw_golf_mk2",
    "model": "Jetta",
    "gearbox": "automatic",
    "mileage": 100000,
    "build_year": 1989,
}

# ---------- helpers ----------


@pytest.fixture
def logged_in(app, client, seeded):
    """Create a user, log them in, and return their id. seeded is in conftest.py."""
    user = User(email=EMAIL)
    user.set_password(PASSWORD)
    db.session.add(user)
    db.session.commit()
    user_id = user.id
    client.post("/auth/login", data={"email": EMAIL, "password": PASSWORD})
    return user_id


def post_vehicle(client, **overrides):
    """Submit the add-vehicle form, overriding any of the default fields."""
    return client.post(ADD_URL, data={**BASE, **overrides})


def count_vehicles():
    """Return the number of vehicles in the database."""
    return db.session.scalar(db.select(db.func.count()).select_from(Vehicle))


def latest_vehicle():
    """Return the most recently added vehicle."""
    return db.session.scalars(db.select(Vehicle).order_by(Vehicle.id.desc())).first()


def add_user_2_and_vehicle():
    """Add a second user and a vehicle for them, so the index page can be tested."""
    other_user = User(email=EMAIL_2)
    other_user.set_password(PASSWORD_2)
    db.session.add(other_user)
    db.session.commit()
    vehicle = Vehicle(user_id=other_user.id, **USER_2_CAR)
    db.session.add(vehicle)
    db.session.commit()
    return vehicle.id


# ---------- tests ----------


def test_edit_other_users_vehicle_404(client, logged_in):
    "A user can't open another user's car, and a 404 doesn't reveal that it exists."
    other_id = add_user_2_and_vehicle()
    response = client.get(f"/vehicles/{other_id}/edit")
    assert response.status_code == 404


def test_edit_other_users_vehicle_post_404(client, logged_in):
    """Posting an edit straight to another user's car is refused, and their car is unchanged."""
    other_id = add_user_2_and_vehicle()  # their Jetta, 100,000 miles
    response = client.post(f"/vehicles/{other_id}/edit", data={**BASE, "mileage": "1"})
    assert response.status_code == 404
    # A 404 alone doesn't prove nothing was saved, so check their data too.
    assert db.session.get(Vehicle, other_id).mileage == 100000


def test_edit_own_vehicle_saved(client, logged_in):
    """Editing your own car saves the change to that car, without adding a new one."""
    post_vehicle(client)  # the base Golf, 90,000 miles
    vehicle_id = latest_vehicle().id
    # The edit form needs every required field, just like add.
    response = client.post(f"/vehicles/{vehicle_id}/edit", data={**BASE, "mileage": "95000"})
    assert response.status_code == 302
    assert latest_vehicle().mileage == 95000
    assert count_vehicles() == 1  # updated, not added


def test_edit_out_of_range_rejected(client, logged_in):
    """An edit that fails the matching is rejected, and the saved car is unchanged."""
    post_vehicle(client)  # the base Golf, built 1988
    vehicle_id = latest_vehicle().id
    # 1983 is a real year, but before the Golf Mk2, so it fails the matching.
    response = client.post(f"/vehicles/{vehicle_id}/edit", data={**BASE, "build_year": "1983"})
    assert response.status_code == 200  # the form is shown again, not redirected
    assert b"outside that" in response.data
    assert latest_vehicle().build_year == 1988


def test_edit_adding_detail_confirms_variant(client, logged_in):
    """An unconfirmed car is matched to its variant once the user adds the missing detail."""
    post_vehicle(client)  # a Golf with no trim, engine size or month, so it is ambiguous
    assert latest_vehicle().variant_id is None
    response = client.post(f"/vehicles/{latest_vehicle().id}/edit", data={**BASE, "trim": "GTI 16V"})
    assert response.status_code == 302
    assert latest_vehicle().variant_id == "vw_golf_mk2_16v"


def test_my_cars_list_own_vehicles(client, logged_in):
    """The index page shows the user's own cars, but not other users'."""
    # Add a car for this user.
    post_vehicle(client)
    # Add a car for another user.
    add_user_2_and_vehicle()
    # Check that the index page only shows the logged-in user's car.
    response = client.get("/vehicles/")
    assert response.status_code == 200
    assert b"Golf, 1988" in response.data
    assert b"Jetta, 1989" not in response.data


def test_add_vehicle_requires_login(client):
    """The add-vehicle page requires the user to be logged in."""
    response = client.get(ADD_URL)
    assert response.status_code == 302
    assert "/auth/login" in response.headers["Location"]


def test_add_valid_vehicle_saved(client, logged_in):
    """A valid vehicle is saved to the database."""
    response = post_vehicle(client)
    assert response.status_code == 302
    assert count_vehicles() == 1
    assert latest_vehicle().user_id == logged_in


def test_add_out_of_range_vehicle_rejected(client, logged_in):
    """A vehicle with a build year outside the range of the JSON is rejected."""
    response = post_vehicle(client, build_year="1944")
    assert response.status_code == 200
    assert count_vehicles() == 0
    assert b"outside that" in response.data


@pytest.mark.parametrize("year", ["1111", "2999"])
def test_add_impossible_year_rejected(client, logged_in, year):
    """A build year no car could have is rejected by the form."""
    response = post_vehicle(client, build_year=year)
    assert response.status_code == 200
    assert count_vehicles() == 0
    assert b"Enter a year between 1900 and" in response.data


def test_add_exact_match_sets_variant(client, logged_in):
    """A vehicle that exactly matches a variant is saved with the variant_id set."""
    response = post_vehicle(client, trim="GTI 16V")
    assert response.status_code == 302
    assert latest_vehicle().variant_id == "vw_golf_mk2_16v"


def test_add_ambiguous_vehicle_saved_unconfirmed(client, logged_in):
    """A vehicle that matches multiple variants is saved with variant_id null."""
    response = post_vehicle(client)  # a Golf with no trim, engine size or month
    assert response.status_code == 302
    assert count_vehicles() == 1
    assert latest_vehicle().variant_id is None


def test_add_trim_that_does_not_fit_model_rejected(client, logged_in):
    """A trim that is not in the JSON for the model is rejected."""
    response = post_vehicle(client, model="vw_golf_mk2:Jetta", trim="GTI")
    assert response.status_code == 200
    assert count_vehicles() == 0
    assert b"not a known trim" in response.data


@pytest.mark.parametrize("answer, expected", [("yes", True), ("no", False), ("", None)])
def test_add_stores_option_answers(client, logged_in, answer, expected):
    """The form stores the user's answers to the options in the JSON."""
    response = post_vehicle(client, option_sunroof=answer)
    assert response.status_code == 302
    assert latest_vehicle().options["sunroof"] is expected


@pytest.mark.parametrize(
    "overrides",
    [
        {"mileage": "-1"},
        {"mileage": "90000", "last_service_mileage": "100000"},
    ],
    ids=["negative_mileage", "service_mileage_above_mileage"],
)
def test_add_invalid_mileage_rejected(client, logged_in, overrides):
    """A vehicle with invalid mileage is rejected."""
    response = post_vehicle(client, **overrides)
    assert response.status_code == 200
    assert count_vehicles() == 0


def test_add_service_mileage_error_is_shown(client, logged_in):
    """Shows the validate_ method ran, not just that something rejected the form."""
    response = post_vehicle(client, last_service_mileage="100000")
    assert b"higher than the current mileage" in response.data


def test_add_future_service_date_rejected(client, logged_in):
    """A vehicle with a last service date in the future is rejected."""
    response = post_vehicle(client, last_service_date="2099-01-01")
    assert response.status_code == 200
    assert count_vehicles() == 0
    assert b"in the future" in response.data


# ---------- a second car range ----------
# helpbot/data/vehicles/test_hatch_mk1.json is a made-up range. If nothing in the
# code is Golf-specific, it works with no code changes, just the JSON and a seed.

HATCH_CAR = {**BASE, "make": "Testmake", "model": "test_hatch_mk1:Hatch", "build_year": "1993"}


def test_second_range_shown_on_add_page(client, logged_in):
    """The second range's make and model are shown on the add-vehicle page."""
    response = client.get(ADD_URL)
    assert b"Testmake" in response.data
    assert b"Hatch Mk1 (1990-1996)" in response.data


def test_second_range_car_added_and_matched(client, logged_in):
    """A Hatch is matched using its own trim rule, and only its own options are stored."""
    response = post_vehicle(client, **{**HATCH_CAR, "trim": "Sport", "option_electric_windows": "yes"})
    assert response.status_code == 302
    car = latest_vehicle()
    assert car.range_id == "test_hatch_mk1"
    assert car.variant_id == "test_hatch_mk1_large"
    # The Golf's options, e.g. contact_breaker_ignition, aren't stored for this car.
    assert car.options == {"sunroof": None, "electric_windows": True}


def test_second_range_uses_its_own_rules(client, logged_in):
    """A Golf trim and a Golf-era date are rejected for the Hatch, so each range keeps its own rules."""
    response = post_vehicle(client, **{**HATCH_CAR, "trim": "GTI"})
    assert b"not a known trim" in response.data
    response = post_vehicle(client, **{**HATCH_CAR, "build_year": "1986"})
    assert b"outside that" in response.data
    assert count_vehicles() == 0


def test_option_questions_belong_to_their_ranges(seeded):
    """Each option question lists only the ranges that ask it, so the page can hide the rest.

    The hiding happens in the browser, so this checks the data the page is given.
    The catalogue is read from the database, so it needs the seeded data.
    """
    families = load_catalogue().option_families
    assert families["contact_breaker_ignition"] == ["vw_golf_mk2"]  # Golf only
    assert families["electric_windows"] == ["test_hatch_mk1"]  # Hatch only
    assert sorted(families["sunroof"]) == ["test_hatch_mk1", "vw_golf_mk2"]  # both


def test_trim_engine_limits_come_from_each_range(seeded):
    """The trims that only come with some engine sizes are read from each range's row in the database."""
    trim_engines = load_catalogue().trim_engines
    assert trim_engines["vw_golf_mk2"] == {"GTI": [1781]}
    assert trim_engines["test_hatch_mk1"] == {"Sport": [1998]}


def test_second_range_model_must_match_make(client, logged_in):
    """A Hatch with the Volkswagen make is rejected, because the model has to belong to the chosen make."""
    response = post_vehicle(client, **{**HATCH_CAR, "make": "Volkswagen"})
    assert b"Choose a model made by the selected make." in response.data
    assert count_vehicles() == 0


def test_delete_other_users_vehicle_404(client, logged_in, monkeypatch):
    "A user can't delete another user's car, and nothing is deleted."
    def fail(*args):
        raise AssertionError("conversations should not be deleted")
    monkeypatch.setattr(vehicles_view, "delete_vehicle_conversations", fail)
    other_id = add_user_2_and_vehicle()

    response = client.post(f"/vehicles/{other_id}/delete")

    assert response.status_code == 404
    assert count_vehicles() == 1       # the other user's car is still there