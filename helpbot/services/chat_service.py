"""Chat workflow: save the user's message, call the LLM, save the reply."""

from helpbot.nosql.conversations import create_conversation, add_message, get_conversation
from helpbot.nosql.manual import search_sections
from helpbot.services.openai_service import get_reply
from helpbot.services.safety import needs_warning, safe_reply


def build_instructions(vehicle, sections):
    """Return the system prompt for this conversation."""

    # Combine the text from all sections.
    text_sections = "\n\n".join([f"{s['title']}: {s['text']}" for s in sections])

    service_schedule = ""
    if vehicle.variant is None:
        # If the variant is unknown, this prevents a crash.
        variant = "unknown variant"
    else:
        variant = vehicle.variant.name
        for i in vehicle.variant.schedule.items:
            # Add each service schedule item to the instructions.
            service_schedule_item = f"{i.task} mileage interval: {i.mileage_interval} miles or time interval: {i.time_interval_months} months."
            service_schedule += f"\n{service_schedule_item}"

    instructions = f"""You are a helpful assistant for {vehicle.model} {variant} {vehicle.build_year}. 
    If the information is not available in the manual or service schedule, never use generic advice.
    For brakes, steering and suspension, explain what the part does, but never give repair steps or procedures 
    and always suggest a qualified mechanic. For any other job, give the steps from the manual sections as a numbered list.
    You have access to the following workshop manual sections: {text_sections}. 
    You also have access to the following service schedule: {service_schedule}.
    Only answer car maintenance questions about this car that are covered in the sections above."""

    return instructions


def send_message(user, vehicle, conversation_id, text):
    """Answer the user's message and save both messages. Return the reply."""

    # 1. Find the conversation for this user, or create a new one if conversation_id is None.
    if conversation_id is None:
        # No conversation_id: create a new conversation and start with no history.
        conversation_id = create_conversation(user.id, vehicle.id)
        history = []
    else:
        # If the conversation_id is provided, get the conversation for this user.
        conversation = get_conversation(conversation_id, user.id)
        if conversation is None:
            # If that gives None, return None.
            return None
        # If it exists, get the history of messages.
        history = conversation["messages"]

    # 2. Search the manual for this vehicle variant.
    if vehicle.variant is not None:
        chapters = vehicle.variant.chapters 
    else:
        chapters = None

    # Follow-ups like "how do I remove it?" have no keywords, so also search
    # with the user's previous question to keep the topic.
    previous = [m["content"] for m in history if m["role"] == "user"]
    search_text = " ".join(previous[-2:] + [text])
    sections = search_sections(search_text, vehicle.range_id, chapters) 

    # 3. If needs_warning, reply with SAFETY_WARNING only don't get the reply for API calls.
    if needs_warning(sections, vehicle.range_id) == True: 
        # If the message is about a safety critical issue, return a safe reply and set warning to True.
        reply = safe_reply(sections)
        warning = True
    elif any(m.get("warning") for m in history):
        # If message history already contains a warning, return a safe reply and set warning to True.
        reply = safe_reply(None)
        warning = True
    else:
        # If not a safety warning, get the reply from the OpenAI API.
        warning = False

        # Build the instructions.
        instructions = build_instructions(vehicle, sections)

        # Add new Message from LLM to the history.
        messages = [{"role": m["role"], "content": m["content"]} for m in history] + [{"role": "user", "content": text}]

        # Get the reply.
        reply = get_reply(instructions, messages)

    # 4. Save the user's message, then the bot's message.
    add_message(conversation_id, {"role": "user", "content": text})
    add_message(conversation_id, {"role": "assistant", "content": reply, "warning": warning, "sections": [s["_id"] for s in sections]})

    # 5. Return a dict: conversation_id (as a string), reply, warning.
    return {
        "conversation_id": str(conversation_id),
        "reply": reply,
        "warning": warning
    }