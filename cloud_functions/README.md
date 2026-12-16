# Cloud functions

Serverless functions deployed separately from the Flask app
(e.g. Google Cloud Functions). Each folder is one function with its own
main.py and requirements.txt.

- send_reminders/ - runs once a day from Cloud Scheduler. Calls the app's
  GET /api/v1/reminders with a secret key, and emails each owner their
  overdue and due-soon service items through Resend.