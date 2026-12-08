"""Read the car range data from the database.

seed-vehicles (commands.py) copies the JSON files into vehicle_ranges and
vehicle_variants, and this module only reads those tables. vehicle_matching.py
applies the matching rules to what it returns, so the two are kept apart.
"""

from dataclasses import dataclass, field

from helpbot.extensions import db
from helpbot.models import VehicleRange, VehicleVariant


def load_range(range_id):
    """Return the VehicleRange with this id, or None if there is no such range."""
    return db.session.get(VehicleRange, range_id)


def make_for_range(range_id):
    """Return the make a car range belongs to, or None if there is no such range."""
    vehicle_range = load_range(range_id)
    return vehicle_range.make if vehicle_range else None


@dataclass
class Catalogue:
    """Every car range, so the vehicle form's choices can be built from it."""

    # The models of each make, e.g. {"Volkswagen": [("vw_golf_mk2", "Golf", "Golf Mk2 (1984-1992)"), ...]}
    makes: dict = field(default_factory=dict)
    # The trims of each model, keyed "range_id:model", e.g. {"vw_golf_mk2:Golf": ["base", "C", ...]}
    trims: dict = field(default_factory=dict)
    # The engine sizes of each range, e.g. {"vw_golf_mk2": [1043, 1272, 1595, 1781]}
    engines: dict = field(default_factory=dict)
    # The trims that only come with some engine sizes, e.g. {"vw_golf_mk2": {"GTI": [1781]}}
    trim_engines: dict = field(default_factory=dict)
    # Every option question across all ranges, e.g. {"sunroof": "Sunroof", ...}
    options: dict = field(default_factory=dict)
    # The ranges that ask each question, e.g. {"sunroof": ["test_hatch_mk1", "vw_golf_mk2"], ...}
    option_families: dict = field(default_factory=dict)


def load_catalogue():
    """Read every range and its variants into one Catalogue.

    Two queries in total, one for the ranges and one for the variants, rather
    than one query for each range's variants inside the loop.
    """
    catalogue = Catalogue()
    ranges = db.session.scalars(db.select(VehicleRange).order_by(VehicleRange.id)).all()
    variants = db.session.scalars(db.select(VehicleVariant)).all()

    for r in ranges:
        years = f"{r.built_from[:4]}-{r.built_before[:4]}"
        for name in r.models:
            label = f"{name} {r.generation} ({years})"
            catalogue.makes.setdefault(r.make, []).append((r.id, name, label))
            catalogue.trims[f"{r.id}:{name}"] = r.trims.get(name, [])
        # Engine sizes come from the variants table, not a copy in the range.
        catalogue.engines[r.id] = sorted({cc for v in variants if v.range_id == r.id for cc in v.engine_cc})
        catalogue.trim_engines[r.id] = {
            trim: rule["engine_cc"] for trim, rule in r.trim_rules.items() if "engine_cc" in rule
        }
        catalogue.options.update(r.options)
        for key in r.options:
            catalogue.option_families.setdefault(key, []).append(r.id)
    return catalogue
