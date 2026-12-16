# Copy to instance/config.py, restrict permissions, then replace placeholders.
# Generate SECRET_KEY with: python -c 'import secrets; print(secrets.token_hex(32))'
SECRET_KEY = "REPLACE_ME"
DATABASE_HOST = "tools.db.svc.wikimedia.cloud"
DATABASE_USER = "REPLACE_ME"
DATABASE_PASSWORD = "REPLACE_ME"
DATABASE_NAME = "REPLACE_ME"
OAUTH_CONSUMER_KEY = "REPLACE_ME"
OAUTH_CONSUMER_SECRET = "REPLACE_ME"
APP_NAME = "Iskra"
HUB_NAME = "North America Hub"
HUB_URL = ""  # Optional public hub page (https URL).
COMMITTEE_NAME = "Steering Committee"
APP_SYMBOL = "✨"
VOTING_TIMEZONE = "UTC"  # Or, e.g., America/New_York; all displayed times use this zone.
