"""GET /api/v1/reminders: due service items for every car, for the daily cloud function."""

import hmac

from flask import abort, current_app, request

from helpbot.api import api
from helpbot.extensions import db
from helpbot.models import User, Vehicle
from helpbot.services.service_due import due_items

DUE = {"overdue", "due_soon"}


def check_key():
    """Stop the request with 401 unless it sends the right secret key."""
    expected = current_app.config["REMINDERS_API_KEY"]
    sent = request.headers.get("X-API-Key", "")
    if not expected or not hmac.compare_digest(sent, expected):
        abort(401)


@api.get("/reminders")
def reminders():
    """Return every car with items overdue or due soon, with its owner's email."""
    check_key()

    # Each row is one car and its owner.
    rows = db.session.execute(db.select(Vehicle, User).join(User, Vehicle.user_id == User.id))

    results = []
    for vehicle, user in rows:
        # keep only the items whose status is in DUE
        items = [i for i in due_items(vehicle) if i.status in DUE]

        # skip this car if it has nothing due
        if not items:
            continue

        results.append({
            "email": user.email,
            "car": f"{vehicle.model} {vehicle.build_year}",
            "items": [
                # the due date as text, or None
                {"task": i.task, "status": i.status, "due_mileage": i.due_mileage, "due_date": i.due_date.isoformat() if i.due_date else None}
                for i in items
            ],
        })
    return results