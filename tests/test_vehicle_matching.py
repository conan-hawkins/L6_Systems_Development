"""Tests for variant matching. The real seed data is loaded into the in-memory database."""

from helpbot.extensions import db
from helpbot.models import VehicleRange
from helpbot.services.vehicle_matching import match_variants

FAMILY = "vw_golf_mk2"


# ---------- helpers ----------


def ids(result):
    """Variant ids without the family prefix, in a fixed order."""
    return sorted(v.id.removeprefix(f"{FAMILY}_") for v in result.variants)


def match(model="Golf", trim=None, engine_cc=None, build_year=1988, build_month=None):
    return match_variants(FAMILY, model, trim, engine_cc, build_year, build_month)


# ---------- tests ----------


def test_match_1985_no_month_no_engine_is_ambiguous(seeded):
    result = match(build_year=1985)
    assert result.status == "ambiguous"
    assert ids(result) == ["8v_post85", "8v_pre85", "small_post85", "small_pre85"]


def test_match_gtd_rejected_as_diesel(seeded):
    result = match(trim="GTD")
    assert result.status == "rejected"
    assert result.variants == []
    assert "diesel" in result.reason


def test_match_known_month_and_engine_gives_one_variant(seeded):
    result = match(engine_cc=1595, build_year=1985, build_month=3)
    assert result.status == "matched"
    assert ids(result) == ["8v_pre85"]


def test_match_gti_16v_trim_picks_16v_variant(seeded):
    result = match(trim="GTI 16V", build_year=1988)
    assert result.status == "matched"
    assert ids(result) == ["16v"]


def test_match_gti_with_wrong_engine_rejected(seeded):
    result = match(trim="GTI", engine_cc=1272)
    assert result.status == "rejected"
    assert result.variants == []


def test_match_date_outside_range_rejected(seeded):
    result = match(build_year=1983)
    assert result.status == "rejected"
    assert result.variants == []


def test_match_unknown_family_rejected(seeded):
    """A made-up range id, including a path-traversal attempt, is only looked up in the database and not found."""
    for family in ["../x", "../../etc/passwd", "no_such_range", ""]:
        result = match_variants(family, "Golf", None, None, 1988, None)
        assert result.status == "rejected"
        assert result.variants == []
        assert "Unknown vehicle range" in result.reason


def test_match_no_variant_says_which_details(seeded):
    """A 1985 GTI 16V is rejected, because the 16V started in October 1986. The reason lists the details checked."""
    result = match(trim="GTI 16V", build_year=1985)
    assert result.status == "rejected"
    assert "the GTI 16V trim and a build date of 1985" in result.reason
    assert "I don't know" in result.reason


def test_match_range_not_seeded_is_not_blamed_on_user(app):
    """A range with no variants in the database gets a message that doesn't blame the user's details.

    This is the state the migration leaves: a placeholder range row, before seed-vehicles has run.
    """
    db.session.add(VehicleRange(
        id=FAMILY, make=FAMILY, generation="", built_from="0000-01", built_before="0000-01",
        models=["Golf"], trims={}, trim_rules={}, options={},
    ))
    db.session.commit()

    result = match()
    assert result.status == "rejected"
    assert "can't be added yet" in result.reason


def test_match_built_before_is_exclusive(seeded):
    """The range ends at 1992-02, so February 1992 is outside it but January 1992 is inside."""
    assert match(build_year=1992, build_month=2).status == "rejected"
    assert match(build_year=1992, build_month=1).status in ("matched", "ambiguous")