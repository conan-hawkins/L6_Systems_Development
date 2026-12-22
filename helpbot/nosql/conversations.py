"""Conversation stored in MongoDB. 

Contains the messages exchanged with the user and the vehicle_id for context.
"""

from datetime import datetime, timezone

from helpbot.nosql import get_db


def create_conversation(user_id, vehicle_id):
    """Create a new conversation in the MongoDB collection."""
    conversation = {
        "user_id": user_id,
        "vehicle_id": vehicle_id,
        "messages": [],
        "created_at": datetime.now(timezone.utc)
    }
    return get_db().conversations.insert_one(conversation).inserted_id


def add_message(conversation_id, message):
    """Add a message to this conversation."""
    get_db().conversations.update_one({"_id": conversation_id}, {"$push": {"messages": message}})


def get_conversation(conversation_id, user_id):
    """Return this user's conversation, or None if it isn't theirs."""
    return get_db().conversations.find_one({"_id": conversation_id, "user_id": user_id})


def delete_conversations(user_id):
    """Delete this user's conversations."""
    return get_db().conversations.delete_many({"user_id": user_id}).deleted_count


def delete_vehicle_conversations(user_id, vehicle_id):
    """Delete all conversations for this vehicle."""
    return get_db().conversations.delete_many({"user_id": user_id, "vehicle_id": vehicle_id}).deleted_count