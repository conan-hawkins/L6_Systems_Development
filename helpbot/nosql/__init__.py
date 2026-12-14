"""MongoDB access for semi-structured and unstructured data.

Holds the PyMongo client and exposes the collections used by the app.
"""
from flask import current_app
from pymongo import MongoClient


def init_mongo(app):
    """Connect to MongoDB and store the database on the app."""
    client = MongoClient(app.config["MONGO_URI"])
    app.extensions["mongo_db"] = client.get_default_database()


def get_db():
    """Return the MongoDB database for the current app."""
    return current_app.extensions["mongo_db"]