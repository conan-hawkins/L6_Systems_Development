"""Wrapper around the OpenAI API.

Keeping all OpenAI calls here means the rest of the app (and the tests)
never talk to the API directly, so it can be mocked or swapped.
"""
from flask import current_app

import openai


def get_reply(instructions, messages: list) -> str:
    """Return the text output from the OpenAI API for this conversation.
    """
    client = openai.OpenAI(api_key=current_app.config["OPENAI_API_KEY"])

    response = client.responses.create(
        model=current_app.config["OPENAI_MODEL"],       # from config: OPENAI_MODEL
        instructions=instructions,                      # the system prompt: how the bot must behave
        input=messages,                                 # the conversation so far
    )

    return response.output_text