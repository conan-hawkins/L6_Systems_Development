"""Match a car's details to the vehicle variants it could be.

The car range data is loaded by vehicle_catalogue.py; this module only
applies the matching rules to it.
"""

import calendar
from dataclasses import dataclass, field

from helpbot.extensions import db
from helpbot.models import VehicleVariant
from helpbot.services.vehicle_catalogue import load_range


@dataclass
class MatchResult:
    status: str  # "matched", "ambiguous" or "rejected"
    variants: list = field(default_factory=list)
    reason: str | None = None  # why it was rejected


def _rejected(reason):
    return MatchResult(status="rejected", reason=reason)


def match_variants(family, model, trim, engine_cc, build_year, build_month):
    """Return the variants a car could be. trim, engine_cc and build_month may be None."""
    data = load_range(family)
    if data is None:
        return _rejected(f"Unknown vehicle range: {family}.")

    variants = db.session.scalars(
        db.select(VehicleVariant).filter_by(family=family)
    ).all()
    return _match(data, variants, model, trim, engine_cc, build_year, build_month)


def _match(data, variants, model, trim, engine_cc, build_year, build_month):
    """The matching rules, separate from loading so they can be tested without a database."""
    # Rule 2: model and trim
    if model not in data["models"]:
        return _rejected(f"{model} is not covered by this range.")

    rule = data["trim_rules"].get(trim) if trim else None

    # Checked before the trim list: a trim like GTD is not in the list at all,
    # and "diesel is not supported" is a better reason than "unknown trim".
    if rule and "unsupported" in rule:
        return _rejected(f"{trim} is not supported ({rule['unsupported']}).")

    if trim and trim not in data["trims"].get(model, []):
        return _rejected(f"{trim} is not a known trim for the {model}.")

    # Rule 3: trim rules narrow the engine sizes and variants
    allowed_cc = None if engine_cc is None else {engine_cc}
    if rule and "engine_cc" in rule:
        if engine_cc is not None and engine_cc not in rule["engine_cc"]:
            return _rejected(f"The {trim} does not come with a {engine_cc} cc engine.")
        if engine_cc is None:
            allowed_cc = set(rule["engine_cc"])
    only_variant = rule.get("variant") if rule else None

    # Rule 4: the date range, as "YYYY-MM" strings, because these compare correctly as text.
    # The form's choices and the database already limit build_month to 1-12, so it isn't checked here.
    if build_month is None:
        earliest, latest = f"{build_year:04d}-01", f"{build_year:04d}-12"
    else:
        earliest = latest = f"{build_year:04d}-{build_month:02d}"

    if latest < data["built_from"] or earliest >= data["built_before"]:
        return _rejected(
            f"This range was built from {data['built_from']} to {data['built_before']}, "
            "and the car is outside that."
        )

    # Rule 5: filter the variants
    matches = [
        v
        for v in variants
        if earliest < v.built_before
        and latest >= v.built_from
        and (allowed_cc is None or allowed_cc & set(v.engine_cc))
        and (only_variant is None or v.id == only_variant)
    ]
    matches.sort(key=lambda v: (v.built_from, v.id))

    # Rule 6: the result
    if len(matches) == 1:
        return MatchResult(status="matched", variants=matches)
    if len(matches) > 1:
        return MatchResult(status="ambiguous", variants=matches)
    if not variants:
        # The JSON file exists but its variants aren't in the database, so seed-vehicles
        # hasn't been run. That isn't the user's mistake, so the message doesn't blame them.
        return _rejected(f"The {model} can't be added yet. Please try again later.")
    return _rejected(_no_match_reason(model, trim, engine_cc, build_year, build_month))


def _no_match_reason(model, trim, engine_cc, build_year, build_month):
    """Return a message listing the details that were checked, so the user knows what to look at."""
    details = []
    if trim:
        details.append(f"the {trim} trim")
    if engine_cc is not None:
        details.append(f"a {engine_cc} cc engine")
    month = f"{calendar.month_name[build_month]} " if build_month else ""
    details.append(f"a build date of {month}{build_year}")
    # Join the details into a list, e.g. "the GTI 16V trim, a 1781 cc engine and a build date of 1985".
    listed = " and ".join([", ".join(details[:-1]), details[-1]]) if len(details) > 1 else details[0]
    return (
        f"No version of the {model} matches {listed}. "
        "Check these details, or choose \"I don't know\" for any you're unsure of."
    )