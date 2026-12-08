"""The test database enforces foreign keys, as Postgres does in production."""

import pytest
from sqlalchemy.exc import IntegrityError

from helpbot.extensions import db
from helpbot.models import ServiceSchedule


def test_unknown_range_id_is_refused(app):
    """A row pointing at a range that doesn't exist is refused by the database itself."""
    db.session.add(ServiceSchedule(id="made_up_standard", range_id="no_such_range", name="standard"))
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()
