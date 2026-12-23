"""
seed.py — creates the tables and loads the synthetic cluster into Postgres (Neon).

Run (Windows cmd, from backend/):
    set DATABASE_URL=<your Neon connection string>
    python db\\seed.py
Safe to re-run: it clears the demo tables first (demo data only, never real data).
"""

import hashlib
import json
import os
import sys
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parents[1]
USERS = [
    ("owner-a112", "Mohammed (owner, A-112)", "owner", "A-112"),
    ("ca-1", "CA Priya", "ca", None),
    ("officer-1", "GST Officer 1", "officer", None),
    ("officer-2", "GST Officer 2", "officer", None),
    ("dic-1", "DIC Officer", "dic", None),
]


def main():
    url = os.environ.get("DATABASE_URL")
    if not url:
        sys.exit("Set DATABASE_URL first.")
    data = json.loads((ROOT / "data" / "cluster.json").read_text())
    with psycopg.connect(url) as conn, conn.cursor() as cur:
        cur.execute((ROOT / "db" / "schema.sql").read_text())
        cur.execute("TRUNCATE approvals, ledger, cases, karigars, monthly_returns, users, units, model_versions "
                    "RESTART IDENTITY CASCADE")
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
        cur.executemany("INSERT INTO users (user_id, name, role, unit_id) VALUES (%s,%s,%s,%s)", USERS)
        model_json = (ROOT / "ml" / "model.json").read_text()
        card = (ROOT / "ml" / "model_card.json").read_text()
        cur.execute("INSERT INTO model_versions (version, model_json, card, active) VALUES (%s,%s,%s,TRUE)",
                    (json.loads(card)["version"], model_json, card))
        genesis = hashlib.sha256(b"DHAAGA genesis").hexdigest()
        detail = json.dumps({"units": len(data["units"]), "note": "synthetic seed"})
        h = hashlib.sha256((genesis + "system:seed" + detail).encode()).hexdigest()
        cur.execute("INSERT INTO ledger (actor, action, detail, prev_hash, hash) VALUES (%s,%s,%s,%s,%s)",
                    ("system", "seed", detail, genesis, h))
    print(f"Seeded {len(data['units'])} units, {len(data['returns'])} returns, {len(data['workers'])} karigars.")


if __name__ == "__main__":
    main()
