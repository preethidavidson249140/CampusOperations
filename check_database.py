
from database import fetch_all

tables = fetch_all(
    "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
)

print("\nDATABASE TABLES:")
for table in tables:
    print(table["name"])

from database import fetch_all

events = fetch_all(
    "SELECT title, registration_type FROM events WHERE title = ?",
    ("Tech Fest 2026",)
)

for event in events:
    print(dict(event))