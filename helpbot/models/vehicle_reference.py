"""Models for vehicle reference data."""

from helpbot.extensions import db


class VehicleRange(db.Model):
    """A car range, e.g. the VW Golf and Jetta Mk2, seeded from its JSON file.

    The form rules (models, trims, trim_rules, options) are semi-structured:
    nested, read as a whole and never queried inside, and no other row links
    to them. So they are stored as JSON columns, like the lists on
    VehicleVariant, rather than as separate tables.
    """
    __tablename__ = "vehicle_ranges"

    id = db.Column(db.String(64), primary_key=True)  # e.g. "vw_golf_mk2", the JSON file's "id"
    make = db.Column(db.String(64), nullable=False)
    generation = db.Column(db.String(32), nullable=False)
    built_from = db.Column(db.String(7), nullable=False)  # "YYYY-MM"
    built_before = db.Column(db.String(7), nullable=False)
    models = db.Column(db.JSON, nullable=False)  # e.g. ["Golf", "Jetta"]
    trims = db.Column(db.JSON, nullable=False)  # e.g. {"Golf": ["base", "C", "GTI"]}
    trim_rules = db.Column(db.JSON, nullable=False)  # e.g. {"GTI": {"engine_cc": [1781]}}
    options = db.Column(db.JSON, nullable=False)  # e.g. {"sunroof": "Sunroof"}


class ServiceSchedule(db.Model):
    """A service schedule for a vehicle family."""
    __tablename__ = "service_schedules"
   
    id = db.Column(db.String(64), primary_key=True)
    range_id = db.Column(db.String(64), db.ForeignKey("vehicle_ranges.id"), nullable=False)
    name = db.Column(db.String(64), nullable=False)
    items = db.relationship("ScheduleItem", back_populates="schedule")


class ScheduleItem(db.Model):
    """A single item in a service schedule."""
    __tablename__ = "schedule_items"
    __table_args__ = (db.UniqueConstraint("schedule_id", "task", name="uq_schedule_task"),)

    id = db.Column(db.Integer, primary_key=True)
    schedule_id = db.Column(db.String(64), db.ForeignKey("service_schedules.id"), nullable=False)
    task = db.Column(db.String(255), nullable=False)
    manual_section = db.Column(db.String(64), nullable=True)
    mileage_interval = db.Column(db.Integer, nullable=True)
    time_interval_months = db.Column(db.Integer, nullable=True)
    only_if_condition = db.Column(db.String(64), nullable=True)
    schedule = db.relationship("ServiceSchedule", back_populates="items")
    

class VehicleVariant(db.Model):
    """A specific variant of a vehicle family."""
    __tablename__ = "vehicle_variants"
   
    id = db.Column(db.String(64), primary_key=True)
    range_id = db.Column(db.String(64), db.ForeignKey("vehicle_ranges.id"), nullable=False)
    name = db.Column(db.String(255), nullable=False)
    built_from = db.Column(db.String(7), nullable=False)
    built_before = db.Column(db.String(7), nullable=False)
    engine_cc = db.Column(db.JSON, nullable=False)
    engine_codes = db.Column(db.JSON, nullable=False)
    valves = db.Column(db.Integer, nullable=False)
    oil_capacity_litres = db.Column(db.JSON, nullable=False)
    tyre_pressures_cold = db.Column(db.JSON, nullable=False)
    schedule_id = db.Column(db.String(64), db.ForeignKey("service_schedules.id"), nullable=False)
    chapters = db.Column(db.JSON, nullable=False)
    schedule = db.relationship("ServiceSchedule")