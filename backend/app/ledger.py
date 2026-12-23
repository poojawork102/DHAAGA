"""
ledger.py — the append-only evidence ledger (PRD FR-13, NFR Auditability).

EXPLAIN (for Q&A):
  Every AI step and every human decision becomes one row. Each row stores the hash of the
  row before it:  hash = sha256(prev_hash | actor | action | case_id | detail).
  If anyone edits or deletes an old row, every hash after it stops matching, and /ledger/verify
  shows the first broken row. That makes the log tamper-evident without a blockchain.
"""

import hashlib
import json

GENESIS = hashlib.sha256(b"DHAAGA genesis").hexdigest()


def canonical(detail: dict) -> str:
    return json.dumps(detail, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def make_hash(prev_hash: str, actor: str, action: str, case_id, detail: dict) -> str:
    raw = "|".join([prev_hash, actor, action, str(case_id or ""), canonical(detail)])
    return hashlib.sha256(raw.encode()).hexdigest()


def append(cur, actor: str, action: str, detail: dict, case_id=None) -> str:
    """Add one row. Locks the table so two requests can't both chain onto the same row."""
    cur.execute("LOCK TABLE ledger IN EXCLUSIVE MODE")
    cur.execute("SELECT hash FROM ledger ORDER BY entry_id DESC LIMIT 1")
    row = cur.fetchone()
    prev = row[0] if row else GENESIS
    h = make_hash(prev, actor, action, case_id, detail)
    cur.execute("INSERT INTO ledger (actor, case_id, action, detail, prev_hash, hash) "
                "VALUES (%s,%s,%s,%s,%s,%s)", (actor, case_id, action, canonical(detail), prev, h))
    return h


def verify(cur) -> dict:
    cur.execute("SELECT entry_id, actor, case_id, action, detail, prev_hash, hash FROM ledger ORDER BY entry_id")
    prev = GENESIS
    n = 0
    for entry_id, actor, case_id, action, detail, prev_hash, h in cur.fetchall():
        n += 1
        if prev_hash != prev or make_hash(prev, actor, action, case_id, detail) != h:
            return {"ok": False, "entries": n, "broken_at": entry_id}
        prev = h
    return {"ok": True, "entries": n, "broken_at": None}
