"""Public defaults; deployment secrets belong in instance/config.py."""
class Config:
    APP_NAME = "Iskra"
    HUB_NAME = "Wikimedia Hub"
    HUB_URL = "https://meta.wikimedia.org/wiki/Wikimedia_Hubs"
    COMMITTEE_NAME = "Steering Committee"
    APP_SYMBOL = "✨"
    VOTING_TIMEZONE = "UTC"
    SECRET_KEY = None
    DATABASE_HOST = "tools.db.svc.wikimedia.cloud"
    DATABASE_USER = None
    DATABASE_PASSWORD = None
    DATABASE_NAME = None
    OAUTH_CONSUMER_KEY = None
    OAUTH_CONSUMER_SECRET = None
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
