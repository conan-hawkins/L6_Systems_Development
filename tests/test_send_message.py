"""Tests for the chat service, with MongoDB and OpenAI faked."""

from types import SimpleNamespace

from helpbot.services import chat_service


def test_brake_question_never_calls_openai(monkeypatch):
    # A search result from the brakes chapter.
    brake = {"_id": "vw_golf_mk2:9:2", "chapter": "9", "title": "Brake pads"}

    def fail(*args):
        raise AssertionError("OpenAI should not be called")

    # Swap the real functions for fakes, only for this test.
    monkeypatch.setattr(chat_service, "search_sections", lambda *args: [brake])
    monkeypatch.setattr(chat_service, "create_conversation", lambda *args: "abc")
    monkeypatch.setattr(chat_service, "add_message", lambda *args: None)
    monkeypatch.setattr(chat_service, "get_reply", fail)

    user = SimpleNamespace(id=1)
    car = SimpleNamespace(id=1, model="Golf", build_year=2000, range_id="vw_golf_mk2", variant=None)

    result = chat_service.send_message(user, car, None, "What are the brake pads for a 2000 Golf?")

    assert result["warning"] is True