"""Search the workshop manual sections stored in MongoDB."""

from helpbot.nosql import get_db


def search_sections(question, range_id, chapters, limit=3):
    """Return the best-matching manual sections for this car, best first."""
    # The query uses the text index on title + text, and filters by vehicle_id.
    query = {
        "$text": {"$search": question},   # uses the text index on title + text
        "vehicle_id": range_id,           # only this car's manual
    }

    # The projection specifies which fields to return and includes the text search score.
    projection = {
        "score": {"$meta": "textScore"},  # include the text search score
        "title": 1,
        "text": 1,
        "chapter": 1,
    }

    if chapters is not None:
        # If chapters is provided, filter by chapter. This is useful for variants that only have a subset of chapters.
        query["chapter"] = {"$in": chapters}

    cursor = get_db().manual_sections.find(query, projection)
    return list(cursor.sort([("score", {"$meta": "textScore"})]).limit(limit))