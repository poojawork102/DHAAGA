"""
routes.py — the loop endpoints (PRD 10.2 request flow). Day 3: Prevent + Resolve + gates + ledger + KPIs.

EXPLAIN (for Q&A):
  Demo login = the X-User header (owner-a112, ca-1, officer-1, officer-2, dic-1). Prototype only;
  production would use real sign-in. Gates are checked on the server in gates.py.
    POST  /prevent/check       owner sends a bill -> T1-T4 run -> case waits for the owner
    POST  /resolve/notice      a notice arrives -> T5-T6 run -> case waits for the CA
    PATCH /cases/{id}/draft    CA edits the reply (logged)
    POST  /cases/{id}/decide   the right human approves or rejects; only then does anything change
    GET   /cases, /cases/{id}, /ledger, /ledger/verify, /kpis, /users
    POST  /demo/reset          seeded reset button for the demo (synthetic data only)
"""

import base64
from pathlib import Path

from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from psycopg.types.json import Jsonb
from pydantic import BaseModel

from app import gates, ledger, prevent, resolve
from app.db import connect, seed
from app.rules import DEMO_NOTICE

router = APIRouter()
SAMPLES = Path(__file__).resolve().parents[1] / "data" / "samples"
UNIT_COLS = ("unit_id", "gstin", "looms", "karigars", "free_looms", "reg_age_months", "shared_links",
             "power_kwh_month", "round_invoice_share", "supplier_risk", "itc04_missed", "status")
RET_COLS = ("unit_id", "period", "turnover", "gstr1_tax", "gstr3b_tax", "itc_claimed", "itc_2b", "late_days")


def _err(e: gates.GateError):
    raise HTTPException(e.status, e.msg)


def _unit(cur, unit_id: str) -> dict:
    cur.execute(f"SELECT {', '.join(UNIT_COLS)} FROM units WHERE unit_id=%s", (unit_id,))
    row = cur.fetchone()
    if not row:
        raise HTTPException(404, f"Unknown unit {unit_id}")
    return dict(zip(UNIT_COLS, row))


def _return(cur, unit_id: str, period: str | None) -> dict:
    q = f"SELECT {', '.join(RET_COLS)} FROM monthly_returns WHERE unit_id=%s"
    args = [unit_id]
    if period:
        q += " AND period=%s"
        args.append(period)
    cur.execute(q + " ORDER BY period DESC LIMIT 1", args)
    row = cur.fetchone()
    if not row:
        raise HTTPException(404, "No return for that period")
    return dict(zip(RET_COLS, row))


def _new_case(cur, unit_id, loop, task, status, payload, steps) -> int:
    cur.execute("INSERT INTO cases (unit_id, loop, task, status, payload) VALUES (%s,%s,%s,%s,%s) "
                "RETURNING case_id", (unit_id, loop, task, status, Jsonb(payload)))
    case_id = cur.fetchone()[0]
    for s in steps:
        ledger.append(cur, s["agent"], f"ai:{s['task']}", {"summary": s["summary"], "source": s.get("source")},
                      case_id)
    return case_id


class PreventIn(BaseModel):
    unit_id: str = "A-112"
    period: str | None = None
    image_b64: str | None = None
    mime: str = "image/png"


@router.post("/prevent/check")
def prevent_check(body: PreventIn, x_user: str | None = Header(default=None)):
    image = None
    if body.image_b64:
        try:
            image = base64.b64decode(body.image_b64.split(",")[-1], validate=True)
        except Exception:
            raise HTTPException(400, "image_b64 is not valid base64")
        if len(image) > 4_000_000:
            raise HTTPException(413, "Image too large (max 4 MB)")
    with connect() as conn, conn.cursor() as cur:
        unit, ret = _unit(cur, body.unit_id), _return(cur, body.unit_id, body.period)
        out = prevent.run(unit, ret, image, body.mime)
        payload = {k: out[k] for k in ("bill", "bill_source", "issues", "supplier", "fix", "message")}
        payload["return"] = ret
        status = "waiting_owner" if out["issues"] else "done"
        case_id = _new_case(cur, unit["unit_id"], "prevent", "T4", status, payload, out["steps"])
    return {"case_id": case_id, "status": status, "steps": out["steps"], **payload}


class NoticeIn(BaseModel):
    unit_id: str = "A-112"
    notice_text: str | None = None


@router.post("/resolve/notice")
def resolve_notice(body: NoticeIn):
    text = body.notice_text or DEMO_NOTICE
    if len(text) > 20_000:
        raise HTTPException(413, "Notice text too long")
    with connect() as conn, conn.cursor() as cur:
        unit = _unit(cur, body.unit_id)
        out = resolve.run(unit, text)
        payload = {k: out[k] for k in ("kind", "deadline", "explanation", "reasons", "cites", "draft_reply",
                                      "evidence", "source", "draft_source")}
        payload["notice"] = text
        case_id = _new_case(cur, unit["unit_id"], "resolve", "T6", "waiting_ca", payload, out["steps"])
    return {"case_id": case_id, "status": "waiting_ca", "steps": out["steps"], **payload}


class DraftIn(BaseModel):
    draft_reply: str


@router.patch("/cases/{case_id}/draft")
def edit_draft(case_id: int, body: DraftIn, x_user: str | None = Header(default=None)):
    with connect() as conn, conn.cursor() as cur:
        try:
            return gates.edit_draft(cur, case_id, x_user, body.draft_reply)
        except gates.GateError as e:
            conn.rollback()
            _err(e)


class DecideIn(BaseModel):
    decision: str
    note: str | None = None


@router.post("/cases/{case_id}/decide")
def decide(case_id: int, body: DecideIn, x_user: str | None = Header(default=None)):
    with connect() as conn, conn.cursor() as cur:
        try:
            return gates.decide(cur, case_id, x_user, body.decision, body.note)
        except gates.GateError as e:
            conn.rollback()
            _err(e)


@router.get("/cases")
def list_cases(unit_id: str | None = None, loop: str | None = None, status: str | None = None):
    q, args = "SELECT case_id, unit_id, loop, task, status, created_at, updated_at FROM cases WHERE TRUE", []
    for col, val in (("unit_id", unit_id), ("loop", loop), ("status", status)):
        if val:
            q += f" AND {col}=%s"
            args.append(val)
    with connect() as conn, conn.cursor() as cur:
        cur.execute(q + " ORDER BY case_id DESC LIMIT 200", args)
        cols = ("case_id", "unit_id", "loop", "task", "status", "created_at", "updated_at")
        return [dict(zip(cols, r)) for r in cur.fetchall()]


@router.get("/cases/{case_id}")
def get_case(case_id: int):
    with connect() as conn, conn.cursor() as cur:
        try:
            case = gates.get_case(cur, case_id)
        except gates.GateError as e:
            _err(e)
        cur.execute("SELECT user_id, role, decision, note, created_at FROM approvals WHERE case_id=%s "
                    "ORDER BY approval_id", (case_id,))
        case["approvals"] = [dict(zip(("user_id", "role", "decision", "note", "created_at"), r))
                             for r in cur.fetchall()]
        cur.execute("SELECT entry_id, created_at, actor, action, detail, hash FROM ledger WHERE case_id=%s "
                    "ORDER BY entry_id", (case_id,))
        case["ledger"] = [dict(zip(("entry_id", "created_at", "actor", "action", "detail", "hash"), r))
                          for r in cur.fetchall()]
        return case


@router.get("/ledger")
def get_ledger(limit: int = 50):
    with connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT entry_id, created_at, actor, case_id, action, detail, prev_hash, hash FROM ledger "
                    "ORDER BY entry_id DESC LIMIT %s", (min(limit, 500),))
        cols = ("entry_id", "created_at", "actor", "case_id", "action", "detail", "prev_hash", "hash")
        return [dict(zip(cols, r)) for r in cur.fetchall()]


@router.get("/ledger/verify")
def verify_ledger():
    with connect() as conn, conn.cursor() as cur:
        return ledger.verify(cur)


@router.get("/kpis")
def kpis():
    with connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT * FROM kpis")
        return dict(zip([d.name for d in cur.description], cur.fetchone()))


@router.get("/users")
def users():
    with connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT user_id, name, role, unit_id FROM users ORDER BY user_id")
        return [dict(zip(("user_id", "name", "role", "unit_id"), r)) for r in cur.fetchall()]


@router.post("/demo/reset")
def demo_reset():
    """Wipe and reload the SYNTHETIC demo data (PRD NFR Reliability: seeded reset button)."""
    return seed(truncate=True)


@router.get("/ai/models")
def ai_models():
    """Which Gemini models the configured key can use (names only, never the key)."""
    from app import gemini
    try:
        return {"current": gemini.MODEL, "available": gemini.available_models()}
    except Exception as e:
        return {"current": gemini.MODEL, "error": type(e).__name__}


@router.get("/samples/bill")
def sample_bill():
    return FileResponse(SAMPLES / "bill_a112.png", media_type="image/png")


@router.get("/samples/notice", response_class=PlainTextResponse)
def sample_notice():
    return DEMO_NOTICE
