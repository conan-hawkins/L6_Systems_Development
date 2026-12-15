"""Account actions that touch both databases."""

from helpbot.extensions import db
from helpbot.models import Vehicle
from helpbot.nosql.conversations import delete_conversations


def delete_account(user):
    """Delete this user's account and all associated data."""
    # Delete the user's conversations
    delete_conversations(user.id)

    # Delete the user's vehicles from the SQL database
    db.session.execute(db.delete(Vehicle).where(Vehicle.user_id == user.id))

    # Delete the user's account from the database
    db.session.delete(user)

    # Commit the changes to the database
    db.session.commit()