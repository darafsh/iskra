"""Bootstrap an administrator on a newly initialized instance."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import create_app
from app.extensions import get_db

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("username", help="Exact Wikimedia username of the first administrator")
args = parser.parse_args()
username = args.username.strip()
if not username or len(username) > 255:
    parser.error("Enter a valid non-empty username.")
with create_app().app_context():
    db = get_db()
    with db.cursor() as cursor:
        cursor.execute("SELECT id FROM admins LIMIT 1")
        if cursor.fetchone():
            raise SystemExit("An administrator already exists; use the web interface to add others.")
        cursor.execute("INSERT INTO admins (username, added_by) VALUES (%s, %s)", (username, "System"))
    db.commit()
print("Initial administrator created.")
