"""
routes.py — the loop endpoints (PRD 10.2 request flow). Day 3: Prevent + Resolve + gates + ledger + KPIs.

EXPLAIN (for Q&A):
  Sign-in: POST /auth/login returns a JWT; every other call below sends "Authorization: Bearer <token>".
  Gates are checked on the server in gates.py, using the user the token names.
    POST  /auth/login, GET /auth/me
    POST  /assistant/ask       the owner's voice agent (explains, never acts)
    POST  /prevent/check       owner sends a bill -> T1-T4 run -> case waits for the owner
    POST  /resolve/notice      a notice arrives -> T5-T6 run -> case waits for the CA
    PATCH /cases/{id}/draft    CA edits the reply (logged)
    POST  /cases/{id}/decide   the right human approves or rejects; only then does anything change
    GET   /cases, /cases/{id}, /ledger, /ledger/verify, /kpis, /users
    POST  /demo/reset          seeded reset button for the demo (synthetic data only)
"""

import base64
from pathlib import Path

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse
from psycopg.types.json import Jsonb
from pydantic import BaseModel

from app import assistant, auth, gates, ledger, prevent, resolve
from app.security import audit, policy, ratelimit
from app.db import connect, seed
from app.rules import DEMO_NOTICE

router = APIRouter()
SAMPLES = Path(__file__).resolve().parents[1] / "data" / "samples"
UNIT_COLS = ("unit_id", "gstin", "looms", "karigars", "free_looms", "reg_age_months", "shared_links",
             "power_kwh_month", "round_invoice_share", "supplier_risk", "itc04_missed", "status")
RET_COLS = ("unit_id", "period", "turnover", "gstr1_tax", "gstr3b_tax", "itc_claimed", "itc_2b", "late_days")


def _err(e):
    raise HTTPException(e.status, e.msg)


def _who(cur, authorization: str | None) -> dict:
    """The signed-in user, read fresh from the database (role changes apply at once)."""
    try:
        return gates.get_user(cur, auth.user_id_from_header(authorization))
    except (auth.AuthError, gates.GateError) as e:
        _err(e)


def _may_act_for(user: dict, unit_id: str):
    if user["role"] not in ("owner", "ca"):
        raise HTTPException(403, "Only the unit's owner or a CA can do this")
    if not policy.may_act_for_unit(user, unit_id):
        raise HTTPException(403, "That unit belongs to someone else")


def _case_scope(user: dict) -> tuple[str, list]:
    """SQL filter for the cases a user may see (tenant isolation and least privilege).
    owner: own unit. CA: assigned clients. Officer: only Triage cases, never an owner's private
    pre-filing checks or notice replies. DIC: none (DIC works on karigar data, not tax cases)."""
    role = user["role"]
    if role == "owner":
        return " AND unit_id=%s", [user["unit_id"]]
    if role == "ca":
        pats = policy.policy()["tenants"]["ca_clients"].get(user["user_id"], [])
        if not pats:
            return " AND FALSE", []
        return " AND (" + " OR ".join("unit_id LIKE %s" for _ in pats) + ")", [p.replace("*", "%") for p in pats]
    if role == "officer":
        return " AND loop='triage'", []
    return " AND FALSE", []


class LoginIn(BaseModel):
    user_id: str
    password: str


@router.post("/auth/login")
def login(body: LoginIn, request: Request):
    ip = request.client.host if request.client else "?"
    ratelimit.check("login", f"{ip}|{body.user_id.strip().lower()[:40]}")
    if len(body.password) > 200:
        raise HTTPException(400, "Password too long")
    with connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT user_id, name, role, unit_id, password_hash FROM users WHERE user_id=%s",
                    (body.user_id.strip().lower(),))
        row = cur.fetchone()
        if not row or not auth.check_password(body.password, row[4]):
            raise HTTPException(401, "That user ID and password don't match")
        user = dict(zip(("user_id", "name", "role", "unit_id"), row[:4]))
        try:
            token = auth.issue(user)
        except auth.AuthError as e:
            _err(e)
        ledger.append(cur, user["user_id"], "sign_in", {"role": user["role"]})
    return {"token": token, "user": user, "expires_in": auth.TTL_S}


@router.get("/auth/me")
def me(authorization: str | None = Header(default=None)):
    with connect() as conn, conn.cursor() as cur:
        return _who(cur, authorization)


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


class BillIn(BaseModel):
    supplier_gstin: str
    invoice_no: str
    total_tax: float
    supplier_name: str | None = None
    invoice_date: str | None = None
    taxable_value: float | None = None


class PreventIn(BaseModel):
    unit_id: str = "A-112"
    period: str | None = None
    image_b64: str | None = None
    mime: str = "image/png"
    bill: BillIn | None = None      # typed by the owner when the photo can't be read on this device


@router.post("/prevent/check")
def prevent_check(body: PreventIn, authorization: str | None = Header(default=None)):
    image = None
    if body.image_b64:
        try:
            image = base64.b64decode(body.image_b64.split(",")[-1], validate=True)
        except Exception:
            raise HTTPException(400, "image_b64 is not valid base64")
        if len(image) > 4_000_000:
            raise HTTPException(413, "Image too large (max 4 MB)")
        if not (image.startswith(b"\x89PNG") or image.startswith(b"\xff\xd8") or image[8:12] == b"WEBP"):
            raise HTTPException(415, "Send a PNG, JPEG or WebP photo")
    with connect() as conn, conn.cursor() as cur:
        user = _who(cur, authorization)
        ratelimit.check("ai", user["user_id"])
        _may_act_for(user, body.unit_id)
        unit, ret = _unit(cur, body.unit_id), _return(cur, body.unit_id, body.period)
        manual = body.bill.model_dump() if body.bill else None
        out = prevent.run(unit, ret, image, body.mime, user=user, manual_bill=manual)
        payload = {k: out[k] for k in ("bill", "bill_source", "issues", "supplier", "fix", "message")}
        payload["return"] = ret
        payload["security"] = out["security"].public()
        status = "waiting_owner" if out["issues"] else "done"
        case_id = _new_case(cur, unit["unit_id"], "prevent", "T4", status, payload, out["steps"])
        audit.record(cur, out["security"], case_id)
    return {"case_id": case_id, "status": status, "steps": out["steps"], **payload}


class NoticeIn(BaseModel):
    unit_id: str = "A-112"
    notice_text: str | None = None


@router.post("/resolve/notice")
def resolve_notice(body: NoticeIn, authorization: str | None = Header(default=None)):
    text = body.notice_text or DEMO_NOTICE
    if len(text) > 20_000:
        raise HTTPException(413, "Notice text too long")
    with connect() as conn, conn.cursor() as cur:
        user = _who(cur, authorization)
        ratelimit.check("ai", user["user_id"])
        _may_act_for(user, body.unit_id)
        unit = _unit(cur, body.unit_id)
        out = resolve.run(unit, text, user=user)
        payload = {k: out[k] for k in ("kind", "deadline", "explanation", "reasons", "cites", "draft_reply",
                                      "evidence", "source", "draft_source")}
        payload["notice"] = text
        payload["security"] = out["security"].public()
        case_id = _new_case(cur, unit["unit_id"], "resolve", "T6", "waiting_ca", payload, out["steps"])
        audit.record(cur, out["security"], case_id)
    return {"case_id": case_id, "status": "waiting_ca", "steps": out["steps"], **payload}


class DraftIn(BaseModel):
    draft_reply: str


@router.patch("/cases/{case_id}/draft")
def edit_draft(case_id: int, body: DraftIn, authorization: str | None = Header(default=None)):
    with connect() as conn, conn.cursor() as cur:
        user = _who(cur, authorization)
        try:
            return gates.edit_draft(cur, case_id, user["user_id"], body.draft_reply)
        except gates.GateError as e:
            conn.rollback()
            _err(e)


class DecideIn(BaseModel):
    decision: str
    note: str | None = None


@router.post("/cases/{case_id}/decide")
def decide(case_id: int, body: DecideIn, authorization: str | None = Header(default=None)):
    with connect() as conn, conn.cursor() as cur:
        user = _who(cur, authorization)
        try:
            return gates.decide(cur, case_id, user["user_id"], body.decision, body.note)
        except gates.GateError as e:
            conn.rollback()
            _err(e)


@router.get("/cases")
def list_cases(unit_id: str | None = None, loop: str | None = None, status: str | None = None,
               authorization: str | None = Header(default=None)):
    with connect() as conn, conn.cursor() as cur:
        user = _who(cur, authorization)
        scope, args = _case_scope(user)
        q = "SELECT case_id, unit_id, loop, task, status, payload, created_at, updated_at FROM cases WHERE TRUE" + scope
        for col, val in (("unit_id", unit_id), ("loop", loop), ("status", status)):
            if val:
                q += f" AND {col}=%s"
                args.append(val)
        cur.execute(q + " ORDER BY case_id DESC LIMIT 200", args)
        cols = ("case_id", "unit_id", "loop", "task", "status", "payload", "created_at", "updated_at")
        return [dict(zip(cols, r)) for r in cur.fetchall()]


@router.get("/cases/{case_id}")
def get_case(case_id: int, authorization: str | None = Header(default=None)):
    with connect() as conn, conn.cursor() as cur:
        user = _who(cur, authorization)
        try:
            case = gates.get_case(cur, case_id)
        except gates.GateError as e:
            _err(e)
        scope, args = _case_scope(user)
        cur.execute("SELECT 1 FROM cases WHERE case_id=%s" + scope, [case_id, *args])
        if not cur.fetchone():
            raise HTTPException(403, "You can't open this case")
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
def get_ledger(limit: int = 50, authorization: str | None = Header(default=None)):
    """Officers see everything (they audit). Everyone else sees their own actions and the cases they may
    open; other rows are hidden. The chain check below still covers every row."""
    with connect() as conn, conn.cursor() as cur:
        user = _who(cur, authorization)
        q = "SELECT entry_id, created_at, actor, case_id, action, detail, prev_hash, hash FROM ledger"
        args: list = []
        if user["role"] != "officer":
            scope, sargs = _case_scope(user)
            q += (" WHERE (case_id IS NULL AND (actor=%s OR (action LIKE 'security:%%' AND detail->>'user'=%s)))"
                  " OR case_id IN (SELECT case_id FROM cases WHERE TRUE" + scope + ")")
            args = [user["user_id"], user["user_id"], *sargs]
        cur.execute(q + " ORDER BY entry_id DESC LIMIT %s", (*args, min(limit, 500)))
        cols = ("entry_id", "created_at", "actor", "case_id", "action", "detail", "prev_hash", "hash")
        return [dict(zip(cols, r)) for r in cur.fetchall()]


@router.get("/ledger/verify")
def verify_ledger(authorization: str | None = Header(default=None)):
    with connect() as conn, conn.cursor() as cur:
        _who(cur, authorization)
        return ledger.verify(cur)


@router.get("/kpis")
def kpis():
    with connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT * FROM kpis")
        return dict(zip([d.name for d in cur.description], cur.fetchone()))


@router.get("/users")
def users(authorization: str | None = Header(default=None)):
    with connect() as conn, conn.cursor() as cur:
        _who(cur, authorization)
        cur.execute("SELECT user_id, name, role, unit_id FROM users ORDER BY user_id")
        return [dict(zip(("user_id", "name", "role", "unit_id"), r)) for r in cur.fetchall()]


@router.post("/demo/reset")
def demo_reset(authorization: str | None = Header(default=None)):
    """Wipe and reload the SYNTHETIC demo data (PRD NFR Reliability: seeded reset button).
    Only the roles in security_policy.json "demo.reset_roles" (not unit owners), and only while
    DEMO_RESET_ENABLED is not "false". Turn it off for any real deployment."""
    import os
    if os.environ.get("DEMO_RESET_ENABLED", "true").lower() == "false":
        raise HTTPException(403, "Demo reset is turned off on this server")
    with connect() as conn, conn.cursor() as cur:
        user = _who(cur, authorization)
        if user["role"] not in policy.policy()["demo"]["reset_roles"]:
            raise HTTPException(403, "Unit owners can't reset the demo")
        ratelimit.check("ai", user["user_id"])
    return seed(truncate=True)


class AskIn(BaseModel):
    question: str
    lang: str = "hi"


@router.post("/assistant/ask")
def assistant_ask(body: AskIn, authorization: str | None = Header(default=None)):
    if not body.question.strip() or len(body.question) > 500:
        raise HTTPException(400, "Ask a question of up to 500 characters")
    with connect() as conn, conn.cursor() as cur:
        user = _who(cur, authorization)
        if user["role"] != "owner":
            raise HTTPException(403, "The voice helper is for unit owners")
        ratelimit.check("ai", user["user_id"])
        cur.execute("SELECT case_id, loop, status, payload FROM cases WHERE unit_id=%s ORDER BY case_id DESC "
                    "LIMIT 20", (user["unit_id"],))
        cases = [dict(zip(("case_id", "loop", "status", "payload"), r)) for r in cur.fetchall()]
        facts = assistant.facts_for(cases)
        out = assistant.answer(body.question, body.lang, facts, user=user)
        sec = out.pop("security")
        audit.record(cur, sec)
        ledger.append(cur, "ai:voice_agent", "ai:assist", {"lang": out["lang"], "source": out["source"],
                                                           "request_id": sec.audit["request_id"]})
    return {**out, "facts": facts, "security": sec.public()}


@router.get("/ai/models")
def ai_models(authorization: str | None = Header(default=None)):
    """Which Gemini models the configured key can use (names only). Officers only."""
    from app.security import gateway
    with connect() as conn, conn.cursor() as cur:
        if _who(cur, authorization)["role"] != "officer":
            raise HTTPException(403, "Officers only")
    return gateway.models()


@router.get("/samples/bill")
def sample_bill():
    return FileResponse(SAMPLES / "bill_a112.png", media_type="image/png")


@router.get("/samples/notice", response_class=PlainTextResponse)
def sample_notice():
    return DEMO_NOTICE
