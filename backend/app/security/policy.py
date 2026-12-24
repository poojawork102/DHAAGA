"""
policy.py — loads config/security_policy.json and answers "who may do what" questions.

EXPLAIN (for Q&A):
  Rules live in a JSON file so they can be reviewed and tested without reading code. Every gateway
  decision records POLICY["version"]. The mode decides how strict the gateway is:
    strict      the local SLM must be running; if it is not, nothing goes to an outside AI (fail-closed)
    rules_only  used where no SLM can run (Vercel): the fixed rules alone decide, and every decision
                records "SLM not deployed"
  Default: rules_only on Vercel, strict everywhere else. Override with SECURITY_MODE.
"""

import fnmatch
import json
import os
from functools import lru_cache
from pathlib import Path

PATH = Path(__file__).resolve().parents[2] / "config" / "security_policy.json"


@lru_cache
def policy() -> dict:
    return json.loads(Path(os.environ.get("SECURITY_POLICY_FILE", PATH)).read_text())


def version() -> str:
    return policy()["version"]


def mode() -> str:
    m = os.environ.get("SECURITY_MODE") or ("rules_only" if os.environ.get("VERCEL") else "strict")
    return m if m in ("strict", "rules_only") else "strict"


def purpose(name: str) -> dict | None:
    return policy()["purposes"].get(name)


def ca_may_act_for(user_id: str, unit_id: str) -> bool:
    pats = policy()["tenants"]["ca_clients"].get(user_id, [])
    return any(fnmatch.fnmatch(unit_id, p) for p in pats)


def may_act_for_unit(user: dict, unit_id: str | None) -> bool:
    """Tenant isolation: an owner only for their unit, a CA only for assigned clients, officers and the
    DIC only through their own (non-unit) workflows."""
    if unit_id is None:
        return True
    role = user.get("role")
    if role == "owner":
        return user.get("unit_id") == unit_id
    if role == "ca":
        return ca_may_act_for(user.get("user_id", ""), unit_id)
    return role in ("officer", "dic")


def action(kind: str) -> str:
    return policy()["identifiers"].get(kind, "redact")
