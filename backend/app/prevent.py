"""
prevent.py — Loop 1 PREVENT (PRD section 5, FR-1 to FR-4, tasks T1-T4).

EXPLAIN (for Q&A):
  A LangGraph graph with four nodes, run once per bill the owner sends:
    T1 read_bill        L1  Gemini reads the bill photo (falls back to the sample bill's known fields)
    T2 preflight        L1  fixed rules compare GSTR-1, 3B and 2B for the period -> list of mismatches
    T3 supplier_health  L1  fake GSTIN lookup: cancelled? linked to a flagged GSTIN? late filer?
    T4 draft_fix        L2  proposes corrected 3B figures + a message to the supplier
  The graph ENDS at the owner gate. It never changes the return. The case is saved as
  status 'waiting_owner'; only POST /cases/{id}/decide by the unit's owner applies the fix (gates.py).
  Numbers always come from code; text comes from TEMPLATES in en / hi / mr.
"""

import re
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from app import gemini
from app.rules import RULES, SAMPLE_BILL, SUPPLIERS, TEMPLATES

GSTIN_RE = re.compile(r"^\d{2}[A-Z0-9]{10}[A-Z0-9]Z[A-Z0-9]$")
LANGS = ("en", "hi", "mr")


class PreventState(TypedDict, total=False):
    unit: dict
    ret: dict
    image: bytes | None
    mime: str
    bill: dict
    bill_source: str
    issues: list[dict]
    supplier: dict
    fix: dict
    message: dict
    steps: list[dict]


def _step(state, task, agent, summary, **extra):
    return state.get("steps", []) + [{"task": task, "agent": agent, "summary": summary, **extra}]


def read_bill(state: PreventState) -> PreventState:
    bill, source = None, "fallback"
    if state.get("image"):
        prompt = ("You read Indian GST tax invoices. Extract these fields from the image and reply with JSON only: "
                  "supplier_name, supplier_gstin, invoice_no, invoice_date (YYYY-MM-DD), description, "
                  "taxable_value, cgst, sgst, igst, total_tax (numbers in rupees, no commas). "
                  "Use null for anything you cannot read. Do not guess.")
        got = gemini.ask_json(prompt, state["image"], state.get("mime", "image/png"))
        if got and got.get("supplier_gstin"):
            bill, source = got, "gemini"
    if bill is None:
        bill = dict(SAMPLE_BILL)
    checks = []
    if not GSTIN_RE.match(str(bill.get("supplier_gstin") or "")):
        checks.append("Supplier GSTIN does not look valid; please check the photo.")
    try:
        parts = sum(float(bill.get(k) or 0) for k in ("cgst", "sgst", "igst"))
        if abs(parts - float(bill.get("total_tax") or 0)) > 1:
            checks.append("CGST + SGST + IGST does not add up to the total tax.")
    except (TypeError, ValueError):
        checks.append("Tax amounts could not be read as numbers.")
    bill["checks"] = checks
    return {"bill": bill, "bill_source": source,
            "steps": _step(state, "T1", "ai:bill_reader", f"Read bill {bill.get('invoice_no')} from "
                           f"{bill.get('supplier_name')}: tax Rs {int(float(bill.get('total_tax') or 0)):,}",
                           source=source)}


def preflight(state: PreventState) -> PreventState:
    r, u, bill = state["ret"], state["unit"], state["bill"]
    issues = []
    gap = r["gstr1_tax"] - r["gstr3b_tax"]
    if gap > 0:
        issues.append({"type": "gstr1_3b_gap", "amount": gap, "rule": RULES["21A"]["cite"], "severity": "high",
                       "vars": {"gstr1": r["gstr1_tax"], "gstr3b": r["gstr3b_tax"], "gap": gap}})
    excess = r["itc_claimed"] - r["itc_2b"]
    if excess > 0:
        issues.append({"type": "itc_excess_2b", "amount": excess, "rule": RULES["16_2_aa"]["cite"],
                       "severity": "high",
                       "vars": {"claimed": r["itc_claimed"], "itc2b": r["itc_2b"], "excess": excess}})
    sup = SUPPLIERS.get(bill.get("supplier_gstin"), {})
    if sup and sup.get("gstr1_filed_till", "") < r["period"]:
        issues.append({"type": "bill_not_in_2b", "amount": int(float(bill.get("total_tax") or 0)),
                       "rule": RULES["16_2_aa"]["cite"], "severity": "medium",
                       "vars": {"supplier": bill.get("supplier_name"), "invoice": bill.get("invoice_no"),
                                "tax": int(float(bill.get("total_tax") or 0))}})
    if u.get("itc04_missed"):
        issues.append({"type": "itc04_due", "amount": 0, "rule": RULES["itc04"]["cite"], "severity": "medium",
                       "vars": {}})
    return {"issues": issues,
            "steps": _step(state, "T2", "ai:preflight", f"{len(issues)} mismatch(es) found for {r['period']}",
                           issues=[i["type"] for i in issues])}


def supplier_health(state: PreventState) -> PreventState:
    bill = state["bill"]
    sup = SUPPLIERS.get(bill.get("supplier_gstin"))
    if sup is None:
        health = {"gstin": bill.get("supplier_gstin"), "status": "unknown", "risk": "check manually"}
    else:
        risky = sup["status"] != "active" or sup["linked_to_flagged"]
        health = {"gstin": bill.get("supplier_gstin"), "name": sup["name"], "status": sup["status"],
                  "gstr1_filed_till": sup["gstr1_filed_till"], "linked_to_flagged": sup["linked_to_flagged"],
                  "risk": "high" if risky else "low"}
    issues = list(state["issues"])
    if health.get("risk") == "high":
        status = "cancelled" if health["status"] == "cancelled" else "linked to a flagged GSTIN"
        issues.append({"type": "supplier_risk", "amount": 0, "rule": RULES["16_2_aa"]["cite"], "severity": "high",
                       "vars": {"supplier": health.get("name"), "status": status}})
    return {"supplier": health, "issues": issues,
            "steps": _step(state, "T3", "ai:supplier_check",
                           f"Supplier {health.get('name', health['gstin'])}: {health['status']}, risk {health['risk']}")}


def draft_fix(state: PreventState) -> PreventState:
    r, bill = state["ret"], state["bill"]
    corrected_tax = max(r["gstr3b_tax"], r["gstr1_tax"])
    corrected_itc = min(r["itc_claimed"], r["itc_2b"])
    fix = {"period": r["period"],
           "gstr3b_tax": {"before": r["gstr3b_tax"], "after": corrected_tax},
           "itc_claimed": {"before": r["itc_claimed"], "after": corrected_itc},
           "extra_tax_to_pay": corrected_tax - r["gstr3b_tax"],
           "itc_deferred": r["itc_claimed"] - corrected_itc,
           "deferred_rule": RULES["16_4"]["cite"] if r["itc_claimed"] > corrected_itc else None,
           "supplier_message": None}
    if any(i["type"] == "bill_not_in_2b" for i in state["issues"]):
        d = str(bill.get("invoice_date") or "")
        d = f"{d[8:10]}-{d[5:7]}-{d[0:4]}" if re.match(r"^\d{4}-\d{2}-\d{2}$", d) else d
        tax = int(float(bill.get("total_tax") or 0))
        fix["supplier_message"] = (f"Namaste. Our bill {bill.get('invoice_no')} dated {d} (tax Rs {tax:,}) is not in "
                                   f"our GSTR-2B. Please report it in your GSTR-1 this month. Unit "
                                   f"{state['unit']['unit_id']}, Bhiwandi.")
    message = {}
    for lang in LANGS:
        lines = [TEMPLATES[i["type"]][lang].format(**i["vars"]) for i in state["issues"]]
        lines.append(TEMPLATES["approve_prompt"][lang])
        message[lang] = "\n".join(f"{n}. {t}" if n <= len(state["issues"]) else t
                                  for n, t in enumerate(lines, 1))
    return {"fix": fix, "message": message,
            "steps": _step(state, "T4", "ai:fix_drafter",
                           f"Drafted fix: pay Rs {fix['extra_tax_to_pay']:,} more, defer Rs {fix['itc_deferred']:,} "
                           f"credit. Waiting for owner approval.")}


def build_graph():
    g = StateGraph(PreventState)
    for name, fn in [("read_bill", read_bill), ("preflight", preflight),
                     ("supplier_health", supplier_health), ("draft_fix", draft_fix)]:
        g.add_node(name, fn)
    g.add_edge(START, "read_bill")
    g.add_edge("read_bill", "preflight")
    g.add_edge("preflight", "supplier_health")
    g.add_edge("supplier_health", "draft_fix")
    g.add_edge("draft_fix", END)   # END = the owner gate. Nothing past here runs without a human.
    return g.compile()


GRAPH = build_graph()


def run(unit: dict, ret: dict, image: bytes | None = None, mime: str = "image/png") -> dict[str, Any]:
    out = GRAPH.invoke({"unit": unit, "ret": ret, "image": image, "mime": mime, "steps": []})
    out.pop("image", None)
    return out
