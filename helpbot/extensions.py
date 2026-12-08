"""Flask extension objects.

Created here without an app and bound later in init_extensions(), so any
module can import them without causing circular imports.
"""

import sqlite3

from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import CSRFProtect
from flask_migrate import Migrate
from authlib.integrations.flask_client import OAuth
from sqlalchemy import event
from sqlalchemy.engine import Engine


@event.listens_for(Engine, "connect")
def enable_sqlite_foreign_keys(dbapi_connection, connection_record):
    """Make SQLite check foreign keys, as Postgres always does.

    SQLite (used by the tests) ignores foreign keys unless this is switched on
    for each new connection. Other databases are left alone.
    https://docs.sqlalchemy.org/en/20/dialects/sqlite.html#foreign-key-support
    """
    if isinstance(dbapi_connection, sqlite3.Connection):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


db = SQLAlchemy()
oauth = OAuth()
migrate = Migrate()
login_manager = LoginManager()
csrf = CSRFProtect()


def init_extensions(app):
    """Bind every extension to the given app."""
    db.init_app(app)
    oauth.init_app(app)
    oauth.register(
        name="google",
        server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
        client_kwargs={"scope": "openid email"},
    )

    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    csrf.init_app(app)
    migrate.init_app(app, db)
    # TODO: connect to MongoDB (see helpbot/nosql/__init__.py).
