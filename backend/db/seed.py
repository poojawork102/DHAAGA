"""
seed.py — full reset: creates the tables and reloads the synthetic cluster into Postgres (Neon).

Run (Windows cmd, from backend/):
    set DATABASE_URL=<your Neon connection string>
    python db\\seed.py
Wipes the demo tables first (demo data only, never real data).
The deployed API seeds itself automatically when the database is empty, so this is only for resets.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db import db_url, seed  # noqa: E402

if __name__ == "__main__":
    if not db_url():
        sys.exit("Set DATABASE_URL first.")
    print(seed(truncate=True))
