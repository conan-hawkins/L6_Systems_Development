"""Shared pytest fixtures."""

import pytest

from helpbot import create_app
from helpbot.extensions import db


@pytest.fixture
def app():
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        yield app
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def seeded(app):
    """Load the vehicle reference data, the same command as `flask --app helpbot seed-vehicles`.

    The test CLI runner is used instead of a subprocess so the command writes to
    this test's in-memory database.
    """
    result = app.test_cli_runner().invoke(args=["seed-vehicles"])
    assert result.exit_code == 0, result.output
