"""Cloud function: email each car owner their due service items (R4).

Runs once a day from Cloud Scheduler. Calls the app's reminders endpoint
with the secret key, then sends one email per car through Resend.
"""

import os

import functions_framework
import requests
import resend


def build_email(car):
    """Return the email text for one car."""
    email_text = f"Your {car['car']} has service items due:\n\n"
    for item in car["items"]:
        email_text += f" - {item['task']}: {item['status'].replace('_', ' ')} (by {item['due_date'].replace('_', ' ')} or {item['due_mileage']} miles)\n"
    return email_text


@functions_framework.http
def send_reminders(request):
    """Fetch the due items from the app and email each owner."""
    response = requests.get(
        os.environ["APP_URL"] + "/api/v1/reminders",
        headers={"X-API-Key": os.environ["REMINDERS_API_KEY"]},
        timeout=30,
    )
    response.raise_for_status()

    resend.api_key = os.environ["RESEND_API_KEY"]

    sent = 0
    failed = 0
    for car in response.json():
        try:
            resend.Emails.send({
                "from": "HelpBot <onboarding@resend.dev>",
                "to": car["email"],
                "subject": f"Service reminder for your {car['car']}",
                "text": build_email(car),
            })
            sent += 1
        except resend.exceptions.ResendError as error:
            print(f"Could not email about {car['car']}: {error}")
            failed += 1

    return {"sent": sent, "failed": failed}