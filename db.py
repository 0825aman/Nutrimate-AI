"""Tiny SQLite store so the profile survives app restarts."""
import json, sqlite3
from models import Profile

DB = "nutrimate.db"


def _conn():
    c = sqlite3.connect(DB)
    c.execute("CREATE TABLE IF NOT EXISTS profile (id INTEGER PRIMARY KEY, data TEXT)")
    return c


def load_profile() -> Profile:
    with _conn() as c:
        row = c.execute("SELECT data FROM profile WHERE id = 1").fetchone()
    return Profile(**json.loads(row[0])) if row else Profile()


def save_profile(p: Profile):
    with _conn() as c:
        c.execute("INSERT OR REPLACE INTO profile (id, data) VALUES (1, ?)", (p.model_dump_json(),))
