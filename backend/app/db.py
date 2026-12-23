"""
db.py — Postgres (Neon) connection and seeding.

EXPLAIN (for Q&A):
  - Vercel's Neon integration names the variable DHAAGA_DATABASE_URL; locally we use DATABASE_URL.
    db_url() accepts either, so the same code runs on the laptop and on Vercel.
  - ensure_seeded() runs once: if the units table is empty it creates the tables and loads the
    SYNTHETIC cluster. It never deletes anything, so it is safe on every cold start.
  - seed(truncate=True) is the full reset, used only by db/seed.py from the command line.
"""

import json
import os
from pathlib import Path

from app import ledger
from app.auth import DEMO_PASSWORD, hash_password

ROOT = Path(__file__).resolve().parents[1]
URL_KEYS = ("DATABASE_URL", "DHAAGA_DATABASE_URL", "POSTGRES_URL", "DHAAGA_POSTGRES_URL")
USERS = [
    ("owner-a112", "Mohammed (owner, A-112)", "owner", "A-112"),
    ("ca-1", "CA Priya", "ca", None),
    ("officer-1", "GST Officer 1", "officer", None),
    ("officer-2", "GST Officer 2", "officer", None),
    ("dic-1", "DIC Officer", "dic", None),
]


def db_url() -> str | None:
    for key in URL_KEYS:
        if os.environ.get(key):
            return os.environ[key]
    return None


_ready = False


def _raw_connect():
    import psycopg
    url = db_url()
    if not url:
        raise RuntimeError("no database configured")
    return psycopg.connect(url, connect_timeout=10)


_pool = None


def _get_pool():
    """One small pool per server process. Opening a fresh TLS connection to Neon costs about 2 s from
    India (and ~100 ms next to it on Vercel); reusing pooled connections makes each query a single round trip.
    Connections are checked before use, because Neon closes idle ones when its compute sleeps."""
    global _pool
    if _pool is None:
        from psycopg_pool import ConnectionPool
        _pool = ConnectionPool(db_url(), min_size=1, max_size=4, max_idle=120, open=True,
                               check=ConnectionPool.check_connection, kwargs={"connect_timeout": 10})
    return _pool


def connect():
    """A pooled connection, used as `with connect() as conn:` (commits on success, rolls back on error).
    The first call in each server process brings the schema up to date (new columns such as
    users.password_hash) and loads the synthetic data if the database is empty, so an older database
    never breaks a newer API."""
    global _ready
    if not db_url():
        raise RuntimeError("no database configured")
    if not _ready:
        _ready = True
        try:
            seed(truncate=False)
        except Exception:
            _ready = False
            raise
    try:
        return _get_pool().connection()
    except ImportError:   # psycopg-pool not installed yet (run start-dhaaga.bat again): slower, still correct
        return _raw_connect()


def _load(cur, data: dict) -> None:
    for u in data["units"]:
        cur.execute(
            """INSERT INTO units (unit_id, gstin, archetype, looms, karigars, free_looms, reg_age_months,
               shared_links, linked_gstins, power_kwh_month, round_invoice_share, supplier_risk,
               new_buyer_share, itc04_missed) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (u["unit_id"], u["gstin"], u["archetype"], u["looms"], u["karigars"], u["free_looms"],
             u["reg_age_months"], u["shared_links"], json.dumps(u["linked_gstins"]), u["power_kwh_month"],
             u["round_invoice_share"], u["supplier_risk"], u["new_buyer_share"], u["itc04_missed"]))
    cur.executemany(
        """INSERT INTO monthly_returns (unit_id, period, turnover, gstr1_tax, gstr3b_tax, itc_claimed,
           itc_2b, late_days) VALUES (%(unit_id)s,%(period)s,%(turnover)s,%(gstr1_tax)s,%(gstr3b_tax)s,
           %(itc_claimed)s,%(itc_2b)s,%(late_days)s)""", data["returns"])
    cur.executemany(
        """INSERT INTO karigars (worker_id, unit_id, name, skill, migrant, home_state, status)
           VALUES (%(worker_id)s,%(unit_id)s,%(name)s,%(skill)s,%(migrant)s,%(home_state)s,%(status)s)""",
        data["workers"])
    cur.executemany("INSERT INTO users (user_id, name, role, unit_id, password_hash) VALUES (%s,%s,%s,%s,%s)",
                    [(*u, hash_password(DEMO_PASSWORD)) for u in USERS])
    model_json = (ROOT / "ml" / "model.json").read_text()
    card = (ROOT / "ml" / "model_card.json").read_text()
    cur.execute("INSERT INTO model_versions (version, model_json, card, active) VALUES (%s,%s,%s,TRUE)",
                (json.loads(card)["version"], model_json, card))
    ledger.append(cur, "system", "seed", {"units": len(data["units"]), "note": "synthetic seed"})


def seed(truncate: bool = False) -> dict:
    """Create tables and load the synthetic cluster. truncate=True wipes demo tables first."""
    data = json.loads((ROOT / "data" / "cluster.json").read_text())
    with _raw_connect() as conn, conn.cursor() as cur:
        cur.execute((ROOT / "db" / "schema.sql").read_text())
        if truncate:
            cur.execute("TRUNCATE approvals, ledger, cases, karigars, monthly_returns, users, units, "
                        "model_versions RESTART IDENTITY CASCADE")
        else:
            cur.execute("SELECT count(*) FROM units")
            if cur.fetchone()[0] > 0:
                cur.execute("SELECT user_id FROM users WHERE password_hash IS NULL")
                for (uid,) in cur.fetchall():   # databases seeded before sign-in existed
                    cur.execute("UPDATE users SET password_hash=%s WHERE user_id=%s",
                                (hash_password(DEMO_PASSWORD), uid))
                return {"seeded": False, "reason": "already has data"}
        _load(cur, data)
    return {"seeded": True, "units": len(data["units"]), "returns": len(data["returns"]),
            "karigars": len(data["workers"])}


def counts() -> dict:
    with connect() as conn, conn.cursor() as cur:
        out = {}
        for t in ("units", "monthly_returns", "karigars", "users", "cases", "approvals", "ledger",
                  "model_versions"):
            cur.execute(f"SELECT count(*) FROM {t}")
            out[t] = cur.fetchone()[0]
        return out
