"""Work out which service items are due for a vehicle."""

import calendar

from dataclasses import dataclass
from datetime import date


# How close to a limit counts as "due soon".
DUE_SOON_MILES = 500
DUE_SOON_MONTHS = 1

# The only_if labels that depend on the gearbox, and the gearbox each one needs.
GEARBOX_CONDITIONS = {"manual_gearbox": "manual", "automatic": "automatic"}


@dataclass
class DueItem:
    task: str             # e.g. "Engine oil and filter renewal"
    status: str           # "overdue", "due_soon", "not_due" or "check"
    due_mileage: int | None   # the mileage it's next due at, or None if no mileage limit
    due_date: date | None     # the date it's next due by, or None if no time limit


def add_months(start, months):
    """Add a number of months to a date, returning the new date."""
    month = start.month - 1 + months
    year = start.year + month // 12
    month = month % 12 + 1

    # Clamp the day to the last day of the month, in case the start date was at the end of a month.
    day = min(start.day, calendar.monthrange(year, month)[1])

    return date(year, month, day)


def next_due(item, last_service_mileage, last_service_date):
    """Return the mileage and date a service item is next due. 
    A car without a last service is handled 
    by the baseline rule (assume no service has been done).
    """
    if item.mileage_interval and last_service_mileage is not None:
        # The next due mileage is the last service mileage plus the interval.
        due_mileage = last_service_mileage + item.mileage_interval
    else:
        due_mileage = None

    if item.time_interval_months and last_service_date is not None:
        # The next due date is the last service date plus the interval.
        due_date = add_months(last_service_date, item.time_interval_months)
    else:
        due_date = None

    return due_mileage, due_date


def due_status(due_mileage, due_date, mileage, today):
    """Return the status of a service item, given its due 
    mileage and date, and the car's current mileage and date.
    """

    # baseline rule: If no there is no way to tell if the service is due, assume the service is overdue.
    if due_mileage is None and due_date is None:
        return "overdue"

    if due_mileage is not None and mileage >= due_mileage:
        return "overdue"
    if due_date is not None and today >= due_date:
        return "overdue"

    if due_mileage is not None and mileage + DUE_SOON_MILES >= due_mileage:
        return "due_soon"
    if due_date is not None and add_months(today, DUE_SOON_MONTHS) >= due_date:
        return "due_soon"

    return "not_due"


def applies(item, vehicle):
    """Return True if a service item applies to the car, False if not, or None if we don't know."""
    if item.only_if_condition is None:
        return True
    if item.only_if_condition in GEARBOX_CONDITIONS:
        return vehicle.gearbox == GEARBOX_CONDITIONS[item.only_if_condition]

    return vehicle.options.get(item.only_if_condition)


def due_items(vehicle, today=None):
    """Return a list of DueItem objects for the service items that apply to this car."""
    if today is None:
        today = date.today()

    items = []

    if vehicle.variant is None:
        # If the variant is unknown, we can't know which service items apply.
        return items

    for item in vehicle.variant.schedule.items:
        # Check whether the service item applies to this car, and if so, work out when it's next due.
        applies_result = applies(item, vehicle)
        if applies_result is False:
            # The service item doesn't apply to this car, so skip it.
            continue
        if applies_result is None:
            # We don't know whether the service item applies to this car, so mark it as "check".
            status = "check"
            due_mileage = None
            due_date = None
        else:
            # The service item applies to this car, so work out when it's next due.
            due_mileage, due_date = next_due(item, vehicle.last_service_mileage, vehicle.last_service_date)
            status = due_status(due_mileage, due_date, vehicle.mileage, today)

        items.append(DueItem(task=item.task, status=status, due_mileage=due_mileage, due_date=due_date))

    return items