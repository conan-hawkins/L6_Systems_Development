from helpbot.services.service_due import add_months, next_due, due_status, applies, due_items
from datetime import date
from types import SimpleNamespace


item = SimpleNamespace(mileage_interval=10000, time_interval_months=12, only_if_condition="sunroof")
vehicle = SimpleNamespace(gearbox="manual", options={"sunroof": True})

# ---------- tests ----------


def test_add_months():
    assert add_months(date(2023, 1, 31), 1) == date(2023, 2, 28)


def test_next_due():
    assert next_due(item, 20000, date(2026, 1, 31)) == (30000, date(2027, 1, 31))


def test_due_status_overdue_on_mileage():
    assert due_status(10000, date(2027, 1, 31), 20000, date(2026, 1, 31)) == "overdue"


def test_due_status_overdue_on_date():
    assert due_status(30000, date(2026, 1, 31), 20000, date(2027, 1, 31)) == "overdue"


def test_due_status_due_soon_on_mileage():
    assert due_status(10000, date(2027, 1, 31), 9500, date(2026, 1, 31)) == "due_soon"


def test_due_status_no_history_is_overdue():
    assert due_status(None, None, 20000, date(2026, 1, 31)) == "overdue"


def test_applies_option_the_car_has():
    assert applies(item, vehicle) is True


def test_applies_unknown_option_is_none():
    vehicle = SimpleNamespace(gearbox="manual", options={})
    assert applies(item, vehicle) is None