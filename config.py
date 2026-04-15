"""
DriveShare – Configuration
Centralizes app settings so they can be changed in one place.
"""

import os

class Config:
    # Secret key used by Flask to sign session cookies
    SECRET_KEY = os.environ.get("SECRET_KEY", "driveshare-dev-secret-key")

    # SQLite database stored in the project root
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    SQLALCHEMY_DATABASE_URI = "sqlite:///" + os.path.join(BASE_DIR, "driveshare.db")

    # Silence the SQLAlchemy modification-tracking overhead warning
    SQLALCHEMY_TRACK_MODIFICATIONS = False
