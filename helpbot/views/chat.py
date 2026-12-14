"""Chat blueprint: the main chatbot interface for logged-in users."""

from flask import Blueprint, render_template
from flask_login import login_required

from helpbot.views.vehicles import get_own_vehicle

chat = Blueprint("chat", __name__, url_prefix="/chat")


@chat.route("/<int:vehicle_id>")
@login_required
def index(vehicle_id):
    """Show the chat interface for a specific vehicle."""
    car = get_own_vehicle(vehicle_id)
    return render_template("chat/chat.html", vehicle=car)