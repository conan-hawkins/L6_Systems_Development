"""Tests for the chat API."""

from helpbot.api import chat as chat_api
from tests.test_vehicles import add_user_2_and_vehicle, logged_in  # noqa: F401


def test_chat_other_users_vehicle_404(client, logged_in, monkeypatch):
    """A user can't chat about another user's car."""

    def fail(*args):
        raise AssertionError("send_message should not be called")

    monkeypatch.setattr(chat_api, "send_message", fail)
    other_id = add_user_2_and_vehicle()
    response = client.post("/api/v1/chat", json={"vehicle_id": other_id, "text": "How do I change the oil?"})

    assert response.status_code == 404