"""This module contains the Vehicle model, which represents a car saved by a user in the database."""

from helpbot.extensions import db

class Vehicle(db.Model):
    """A car saved by a user. variant_id is null until the variant is confirmed."""
    __tablename__ = "vehicles"
    __table_args__ = (
        db.CheckConstraint("gearbox IN ('manual', 'automatic')", name="ck_vehicles_gearbox"),
        db.CheckConstraint("mileage >= 0", name="ck_vehicles_mileage_non_negative"),
        db.CheckConstraint(
            "build_month IS NULL OR build_month BETWEEN 1 AND 12",
            name="ck_vehicles_build_month_range",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    range_id = db.Column(db.String(64), db.ForeignKey("vehicle_ranges.id"), nullable=False)  # e.g. "vw_golf_mk2"
    variant_id = db.Column(db.String(64), db.ForeignKey("vehicle_variants.id"), nullable=True)
    model = db.Column(db.String(32), nullable=False)
    trim = db.Column(db.String(32), nullable=True)
    engine_cc = db.Column(db.Integer, nullable=True)
    build_year = db.Column(db.Integer, nullable=False)
    build_month = db.Column(db.Integer, nullable=True)
    gearbox = db.Column(db.String(16), nullable=False)
    # e.g. {"air_conditioning": True, "sunroof": False, "contact_breaker_ignition": None}
    options = db.Column(db.JSON, nullable=False, default=dict)
    mileage = db.Column(db.Integer, nullable=False)
    last_service_date = db.Column(db.Date, nullable=True)
    last_service_mileage = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, server_default=db.func.now())
    variant = db.relationship("VehicleVariant")