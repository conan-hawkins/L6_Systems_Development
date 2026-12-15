"""Tests for the API endpoints."""

from helpbot.api import chat as chat_api
from helpbot.extensions import db
from helpbot.models import User
from helpbot.services import account_service

from tests.test_vehicles import add_user_2_and_vehicle, count_vehicles, post_vehicle, logged_in  # noqa: F401


def test_chat_other_users_vehicle_404(client, logged_in, monkeypatch):
    """A user can't chat about another user's car."""

    def fail(*args):
        raise AssertionError("send_message should not be called")

    monkeypatch.setattr(chat_api, "send_message", fail)
    other_id = add_user_2_and_vehicle()
    response = client.post("/api/v1/chat", json={"vehicle_id": other_id, "text": "How do I change the oil?"})

    assert response.status_code == 404


def test_delete_account_removes_data_from_both_stores(client, logged_in, monkeypatch):
    """Deleting an account removes the user, their cars and conversations, and nobody else's."""
    deleted_for = []

    # swap delete_conversations in account_service for a fake that records the user id
    monkeypatch.setattr(account_service, "delete_conversations", lambda user_id: deleted_for.append(user_id))

    post_vehicle(client)        # my car
    add_user_2_and_vehicle()    # someone else's car
    assert count_vehicles() == 2   # both cars exist before the delete

    # send a DELETE request to the account endpoint
    response = client.delete("/api/v1/account")
    assert response.status_code == 204
    # check the fake was called once, with my user id (logged_in is my id)
    assert deleted_for == [logged_in]
    # check my user is gone from Postgres
    assert db.session.get(User, logged_in) is None
    # check the other user's car is still there
    assert count_vehicles() == 1


def test_reminders_needs_the_right_key(app, client):
    """The reminders endpoint refuses a missing or wrong key."""
    app.config["REMINDERS_API_KEY"] = "right-key"

    # No key
    assert client.get("/api/v1/reminders").status_code == 401

    # Wrong key
    assert client.get("/api/v1/reminders", headers={"X-API-Key": "wrong-key"}).status_code == 401

    # The right key gets in
    assert client.get("/api/v1/reminders", headers={"X-API-Key": "right-key"}).status_code == 200