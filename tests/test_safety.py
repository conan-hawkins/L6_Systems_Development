"""Test the safety warning functionality."""

from helpbot.services.safety import needs_warning

brake = {"chapter": "9"}
suspension = {"chapter": "10"}


# ---------- tests ----------


def test_brake_section_gets_warning():
    assert needs_warning([brake], "vw_golf_mk2") is True


def test_suspension_section_gets_warning():
    assert needs_warning([suspension], "vw_golf_mk2") is True


def test_routine_section_gets_no_warning():
    assert needs_warning([{"chapter": "1"}], "vw_golf_mk2") is False


def test_mixed_sections_gets_warning():
    assert needs_warning([{"chapter": "1"}, brake], "vw_golf_mk2") is True
    assert needs_warning([{"chapter": "1"}, suspension], "vw_golf_mk2") is True
    assert needs_warning([brake, suspension], "vw_golf_mk2") is True


def test_unknown_range_always_gets_warning():
    # if we don't know the range, use safety-first approach and recommend a warning
    assert needs_warning([{"chapter": "1"}], "unknown_range") is True