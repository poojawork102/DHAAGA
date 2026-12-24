"""
audit.py — writes every gateway decision into the existing hash-chained evidence ledger.

EXPLAIN (for Q&A):
  One ledger row per AI request, action "security:<decision>". It records WHO (user, role), WHY
  (purpose), WHICH RULES (policy version, rule hits, SLM label and confidence), WHAT (decision,
  how many identifiers of each kind were masked, whether an outside AI was used and which model).
  It never records the document, the masked text, the placeholder map, keys, passwords or tokens:
  only counts and names. The row is chained like every other ledger row, so it can't be edited quietly.
"""

from app import ledger


def record(cur, result, case_id=None) -> None:
    a = result.audit
    detail = {
        "request_id": a["request_id"], "user": a["user"], "role": a["role"], "purpose": a["purpose"],
        "policy_version": a["policy_version"], "mode": a["mode"], "decision": result.decision,
        "route": result.route, "rules": a["rules"], "slm": a["slm"], "masked": a["masked"],
        "sanitised": bool(a["masked"]), "external": a["external"], "review_required": result.decision == "HUMAN_REVIEW",
        "summary": a["summary"],
    }
    ledger.append(cur, "security_gateway", f"security:{result.decision}", detail, case_id)
