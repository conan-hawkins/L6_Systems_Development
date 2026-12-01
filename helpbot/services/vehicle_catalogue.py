"""Load the car range data from the JSON files in helpbot/data/vehicles/.

This module only reads the data, and vehicle_matching.py only applies the
rules to it, so the two are kept apart.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path

DATA_DIR = Path(__file__).parent.parent / "data" / "vehicles"


def load_range(family):
    """Load a car range's JSON, or None if there is no such range.

    The family is checked against the files that exist, rather than being
    put into a path, so a made-up family can never reach outside DATA_DIR.
    """
    available = {path.stem: path for path in DATA_DIR.glob("*.json")}
    path = available.get(family)
    if path is None:
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


@dataclass
class Catalogue:
    """Every car range, so the vehicle form's choices can be built from it."""

    # The models of each make, e.g. {"Volkswagen": [("vw_golf_mk2", "Golf", "Golf Mk2 (1984-1992)"), ...]}
    makes: dict = field(default_factory=dict)
    # The trims of each model, keyed "family:model", e.g. {"vw_golf_mk2:Golf": ["base", "C", ...]}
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
    """Read every car range's JSON file into one Catalogue."""
    catalogue = Catalogue()
    for path in sorted(DATA_DIR.glob("*.json")):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        family = data["id"]
        years = f"{data['built_from'][:4]}-{data['built_before'][:4]}"
        for name in data["models"]:
            label = f"{name} {data['generation']} ({years})"
            catalogue.makes.setdefault(data["make"], []).append((family, name, label))
            catalogue.trims[f"{family}:{name}"] = data["trims"].get(name, [])
        catalogue.engines[family] = sorted({cc for v in data["variants"] for cc in v["engine_cc"]})
        catalogue.trim_engines[family] = {
            trim: rule["engine_cc"] for trim, rule in data["trim_rules"].items() if "engine_cc" in rule
        }
        catalogue.options.update(data.get("options", {}))
        for key in data.get("options", {}):
            catalogue.option_families.setdefault(key, []).append(family)
    return catalogue


def make_for_family(family):
    """Return the make a car range belongs to, or None if it isn't in the catalogue."""
    catalogue = load_catalogue()
    for make, models in catalogue.makes.items():
        for model_family, _, _ in models:
            if model_family == family:
                return make
    return None