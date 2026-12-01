"""Forms for user registration, login, and vehicle information."""
import calendar

from datetime import date
from flask_wtf import FlaskForm
from wtforms import BooleanField, PasswordField, SubmitField, SelectField, IntegerField, RadioField, DateField
from wtforms.fields import EmailField
from wtforms.validators import DataRequired, Email, EqualTo, Length, InputRequired, NumberRange, Optional, ValidationError


class RegistrationForm(FlaskForm):
    email = EmailField(
        "Email",
        validators=[
            DataRequired(),
            Email(),
            Length(max=255),
        ],
    )
    password = PasswordField(
        "Password",
        validators=[
            DataRequired(),
            Length(min=12, max=128, message="Password must be between 12 and 128 characters long"),
        ],
    )
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[
            DataRequired(),
            EqualTo("password", message="Passwords must match"),
        ],
    )
    submit = SubmitField("Register")


class LoginForm(FlaskForm):
    email = EmailField(
        "Email",
        validators=[
            DataRequired(),
            Email(),
            Length(max=255),
        ],
    )
    password = PasswordField(
        "Password",
        validators=[
            DataRequired(),
        ],
    )
    remember_me = BooleanField("Remember Me")
    submit = SubmitField("Login")


DONT_KNOW = ("", "I don't know")


def int_or_none(value):
    """Turn a choice value into an int, or None for I don't know."""
    return int(value) if value else None


def str_or_none(value):
    """Turn a choice value into a string, or None for I don't know."""
    return value or None


class VehicleForm(FlaskForm):
    """ The view fills in the choices for make, model, trim and engine_cc from the JSON. """
    make = SelectField("Make", choices=[], validators=[DataRequired()])

    # Each model choice is ("family:model", label, {"data-make": make}).
    model = SelectField("Model", choices=[], validators=[DataRequired()])
    trim = SelectField("Trim", choices=[DONT_KNOW], coerce=str_or_none)
    engine_cc = SelectField("Engine size (cc)", choices=[DONT_KNOW], coerce=int_or_none)
    build_year = IntegerField("Year built or first registered", validators=[InputRequired()])
    build_month = SelectField(
        "Month",
        choices=[DONT_KNOW] + [(m, calendar.month_name[m]) for m in range(1, 13)],
        coerce=int_or_none,
    )
    gearbox = RadioField(
        "Gearbox",
        choices=[("manual", "Manual"), ("automatic", "Automatic")],
        validators=[InputRequired()],
    )
    mileage = IntegerField("Mileage", validators=[InputRequired(), NumberRange(min=0, max=1000000)])
    last_service_date = DateField("Last service date", validators=[Optional()])
    last_service_mileage = IntegerField(
        "Mileage at last service", validators=[Optional(), NumberRange(min=0, max=1000000)]
    )
    submit = SubmitField("Add Vehicle")


    def validate_build_year(self, field):
        """Ensure that the build year is a sensible year for any car."""
        this_year = date.today().year
        if field.data is not None and not 1900 <= field.data <= this_year:
            raise ValidationError(f"Enter a year between 1900 and {this_year}.")

    def validate_model(self, field):
        """Ensure that the model is made by the selected make, because the browser only hides the others."""
        for value, _label, *extra in field.choices:
            if value == field.data and extra and extra[0].get("data-make") != self.make.data:
                raise ValidationError("Choose a model made by the selected make.")

    def validate_last_service_mileage(self, field):
        """Ensure that the last service mileage is not greater than the current mileage."""
        if (
            field.data is not None
            and self.mileage.data is not None
            and field.data > self.mileage.data
        ):
            raise ValidationError("Mileage at last service can't be higher than the current mileage.")


    def validate_last_service_date(self, field):
        """Ensure that the last service date is not in the future."""
        if field.data is not None and field.data > date.today():
            raise ValidationError("The last service date can't be in the future.")


OPTION_CHOICES = [("yes", "Yes"), ("no", "No"), DONT_KNOW]


def vehicle_form_for(options, **kwargs):
    """Create a VehicleForm with a Yes / No / I don't know question for each option in the JSON."""
    class CustomVehicleForm(VehicleForm):
        pass

    for key, label in options.items():
        setattr(CustomVehicleForm, f"option_{key}", RadioField(label, choices=OPTION_CHOICES, default=""))

    return CustomVehicleForm(**kwargs)