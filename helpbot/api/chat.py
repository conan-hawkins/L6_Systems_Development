"""POST /api/v1/chat: send a message about one of your cars and get the reply."""

from bson import ObjectId
from bson.errors import InvalidId
from flask import abort, request
from flask_login import current_user, login_required

from helpbot.api import api
from helpbot.services.chat_service import send_message
from helpbot.views.vehicles import get_own_vehicle


@api.post("/chat")
@login_required
def chat():
    data = request.get_json(silent=True) or {}

    # 0. Get "text". If it's missing or empty, return an error with status 400.
    text = (data.get("text") or "").strip()
    if not text:
        abort(400)

    # 1. If the text is longer than 500 characters, abort(400) to prevent abuse.
    if len(text) > 500: 
        abort(400)

    # 2. Get the car with get_own_vehicle(...). It gives a 404 if the car isn't theirs.
    car = get_own_vehicle(data.get("vehicle_id"))

    # 3. If there's a "conversation_id", turn it into an ObjectId.
    #    If it isn't a valid ID, abort(404).
    conversation_id = data.get("conversation_id")
    if conversation_id is not None:
        try:
            conversation_id = ObjectId(conversation_id)
        except (InvalidId, TypeError):
            abort(404)

    # 4. Call send_message. If it returns None, abort(404).
    result = send_message(current_user, car, conversation_id, text)
    if result is None:
        abort(404)

    # 5. Return the result. Flask turns a dict into JSON.
    return result