"""
gates.py — the human gates (PRD section 7 Autonomy Map, FR-4, FR-6, FR-9, FR-11, NFR Human control).

EXPLAIN (for Q&A):
  A case that reaches a gate waits until the RIGHT person decides. The server checks the role,
  not the frontend, so no API call can skip a gate:
    T4  prevent  owner of that unit approves the corrected return         (L2, 1 key)
    T6  resolve  a CA edits, then signs and files the reply (T7)          (L2 then L4, 1 key)
    Day 4 adds T11 (two DIFFERENT officers to suspend) and T13 (DIC + worker consent).
  Every decision is one row in `approvals` (UNIQUE(case_id, user_id): one person, one key) and one row
  in the ledger. Effects (e.g. updating the return) run only after the gate opens.
"""

from psycopg.types.json import Jsonb

from app import ledger
from app.security import policy


class GateError(Exception):
    def __init__(self, status: int, msg: str):
        super().__init__(msg)
        self.status, self.msg = status, msg


def _apply_prevent_fix(cur, case, note=None):
    fix = case["payload"]["fix"]
    cur.execute("UPDATE monthly_returns SET gstr3b_tax=%s, itc_claimed=%s WHERE unit_id=%s AND period=%s",
                (fix["gstr3b_tax"]["after"], fix["itc_claimed"]["after"], case["unit_id"], fix["period"]))
    return {"return_updated": fix["period"], "gstr3b_tax": fix["gstr3b_tax"]["after"],
            "itc_claimed": fix["itc_claimed"]["after"]}


def _file_reply(cur, case, note=None):
    return {"filed": True, "note": "Reply marked as filed by the CA (prototype: no real portal).",
            "ca_note": note}


# (loop, task) -> who may decide, how many distinct keys, what happens on approval
GATES = {
    ("prevent", "T4"): {"role": "owner", "own_unit": True, "keys": 1, "effect": _apply_prevent_fix,
                        "label": "Owner approved the corrected return"},
    ("resolve", "T6"): {"role": "ca", "own_unit": False, "keys": 1, "effect": _file_reply,
                        "label": "CA signed and filed the reply (T7)"},
}


def get_user(cur, user_id: str | None) -> dict:
    if not user_id:
        raise GateError(401, "Sign in first")
    cur.execute("SELECT user_id, name, role, unit_id FROM users WHERE user_id=%s", (user_id,))
    row = cur.fetchone()
    if not row:
        raise GateError(401, f"Unknown user {user_id}")
    return dict(zip(("user_id", "name", "role", "unit_id"), row))


def get_case(cur, case_id: int, lock: bool = False) -> dict:
    cur.execute("SELECT case_id, unit_id, loop, task, status, payload, created_at, updated_at FROM cases "
                "WHERE case_id=%s" + (" FOR UPDATE" if lock else ""), (case_id,))
    row = cur.fetchone()
    if not row:
        raise GateError(404, f"Case {case_id} not found")
    return dict(zip(("case_id", "unit_id", "loop", "task", "status", "payload", "created_at", "updated_at"), row))


def decide(cur, case_id: int, user_id: str, decision: str, note: str | None = None) -> dict:
    if decision not in ("approve", "reject"):
        raise GateError(400, "decision must be approve or reject")
    user = get_user(cur, user_id)
    case = get_case(cur, case_id, lock=True)
    gate = GATES.get((case["loop"], case["task"]))
    if gate is None:
        raise GateError(400, f"No human gate on {case['loop']} {case['task']}")
    if not case["status"].startswith("waiting"):
        raise GateError(409, f"Case is already {case['status']}")
    if user["role"] != gate["role"]:
        raise GateError(403, f"Only a {gate['role']} can decide this case; you are {user['role']}")
    if gate["own_unit"] and user["unit_id"] != case["unit_id"]:
        raise GateError(403, "Only this unit's own owner can approve its return")
    if not policy.may_act_for_unit(user, case["unit_id"]):
        raise GateError(403, "That unit belongs to someone else")
    cur.execute("SELECT 1 FROM approvals WHERE case_id=%s AND user_id=%s", (case_id, user_id))
    if cur.fetchone():
        raise GateError(409, "You have already decided this case (one person, one key)")
    cur.execute("INSERT INTO approvals (case_id, user_id, role, decision, note) VALUES (%s,%s,%s,%s,%s)",
                (case_id, user_id, user["role"], decision, note))
    effect = None
    if decision == "reject":
        status = "rejected"
    else:
        cur.execute("SELECT count(DISTINCT user_id) FROM approvals WHERE case_id=%s AND decision='approve'",
                    (case_id,))
        keys = cur.fetchone()[0]
        if keys >= gate["keys"]:
            effect = gate["effect"](cur, case, note)
            status = "done"
        else:
            status = f"waiting_{gate['role']}_{keys + 1}"
    payload = dict(case["payload"])
    if effect:
        payload["result"] = effect
    cur.execute("UPDATE cases SET status=%s, payload=%s, updated_at=now() WHERE case_id=%s",
                (status, Jsonb(payload), case_id))
    ledger.append(cur, user_id, f"{decision}:{case['task']}",
                  {"label": gate["label"] if decision == "approve" else "Rejected", "note": note,
                   "status": status, "effect": effect}, case_id)
    return {"case_id": case_id, "status": status, "decided_by": user_id, "effect": effect}


def edit_draft(cur, case_id: int, user_id: str, draft: str) -> dict:
    user = get_user(cur, user_id)
    case = get_case(cur, case_id, lock=True)
    if case["loop"] != "resolve" or not case["status"].startswith("waiting"):
        raise GateError(409, "Only an open notice reply can be edited")
    if user["role"] != "ca":
        raise GateError(403, "Only a CA can edit the reply")
    if not policy.may_act_for_unit(user, case["unit_id"]):
        raise GateError(403, "That unit belongs to someone else")
    if len(draft) > 20_000:
        raise GateError(413, "Reply too long")
    payload = dict(case["payload"])
    before = payload.get("draft_reply", "")
    payload["draft_reply"] = draft
    payload["edited_by"] = user_id
    cur.execute("UPDATE cases SET payload=%s, updated_at=now() WHERE case_id=%s", (Jsonb(payload), case_id))
    ledger.append(cur, user_id, "edit:T6", {"chars_before": len(before), "chars_after": len(draft)}, case_id)
    return {"case_id": case_id, "edited": True}
