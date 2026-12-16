"""Add a take to garage recommendation for chapters that are considered high-risk."""

CRITICAL_CHAPTERS = {"vw_golf_mk2": {"9", "10"}}
SAFETY_WARNING = "Safety warning: The question involves your brakes, steering or suspension. These components are considered high-risk. Please take your vehicle to a qualified garage for inspection and service."


def needs_warning(sections, range_id):
    """Return True if any of the sections are in the critical chapters for this range."""
    if range_id not in CRITICAL_CHAPTERS:
        # if we don't know the range, use safety-first approach and recommend a warning
        return True
    
    critical = CRITICAL_CHAPTERS[range_id]
    return any(section["chapter"] in critical for section in sections)


def safe_reply(sections):
    """Return a fixed reply for safety-critical questions, without asking the LLM."""
    if not sections:
        return SAFETY_WARNING
    titles = [f"- {s['title']}" for s in sections]
    return f"{SAFETY_WARNING}\n\nThis relates to:\n" + "\n".join(titles)