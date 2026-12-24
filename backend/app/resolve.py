"""
resolve.py — Loop 2 RESOLVE (PRD section 5, FR-5 and FR-6, tasks T5-T7).

EXPLAIN (for Q&A):
  A LangGraph graph run when a notice arrives anyway:
    T5 explain_notice   L1  classify the notice, find the deadline and the rule, explain it in en/hi/mr
    T6 draft_reply      L2  draft a reply and an evidence-pack checklist for the CA
  The graph ENDS at the CA gate (status 'waiting_ca'). The CA can edit the draft (logged in the ledger),
  and T7 "sign and file" is L4: only a CA account can do it, through gates.py. DHAAGA never files.
  The notice goes to Gemini only through the security gateway: GSTIN, unit code, notice reference and
  names are masked first, hidden instructions block it or send it to a person, and the reply is checked.
  The deadline is read by code from the original text, and any rule the AI cites must be one we know.
"""

import re
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app.security import gateway
from app.rules import NOTICE_EXPLAIN, RULES

DATE_RE = re.compile(r"(?:last date|reply (?:by|within)|due)[^0-9]{0,30}(\d{2})-(\d{2})-(\d{4})", re.I)
KNOWN_CITES = {r["cite"] for r in RULES.values()}


class ResolveState(TypedDict, total=False):
    user: dict
    security: dict
    unit: dict
    notice: str
    lang: str
    kind: str
    deadline: str | None
    explanation: dict
    reasons: list[str]
    cites: list[str]
    draft_reply: str
    evidence: list[str]
    source: str
    draft_source: str
    steps: list[dict]


def classify(text: str) -> str:
    t = text.lower()
    if "itc-04" in t or "itc 04" in t:
        return "itc04_penalty"
    if "reg-31" in t or "21a" in t or "suspen" in t:
        return "mismatch_21a"
    if "asmt-10" in t or "scrutiny" in t:
        return "scrutiny"
    return "other"


def find_deadline(text: str) -> str | None:
    m = DATE_RE.search(text)
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else None


def _fallback(state: ResolveState) -> dict:
    kind, unit = state["kind"], state["unit"]
    d = state["deadline"]
    dl = f"{d[8:10]}-{d[5:7]}-{d[0:4]}" if d else "the date on the notice"
    if kind == "itc04_penalty":
        explanation = {k: v.format(deadline=dl) for k, v in NOTICE_EXPLAIN["itc04_penalty"].items()}
        reasons = ["ITC-04 for FY 2025-26 not filed although goods went to job workers",
                   "Penalty proposed under Section 125 (up to Rs 25,000)",
                   f"Reply due by {dl}"]
        cites = [RULES["itc04"]["cite"], RULES["125"]["cite"], RULES["126"]["cite"]]
        draft = (f"To the Superintendent, CGST Range-IV, Bhiwandi Division\n\n"
                 f"Subject: Reply to show cause notice on non-filing of FORM GST ITC-04, FY 2025-26\n"
                 f"GSTIN: {unit['gstin']}\n\n"
                 "Respected Sir/Madam,\n\n"
                 "1. We are a small powerloom unit with no in-house accountant. Goods sent to job workers during "
                 "FY 2025-26 were sent under delivery challans and all of them have come back to our unit.\n"
                 "2. The omission to file FORM ITC-04 was a procedural lapse without any intent to evade tax. "
                 "No tax is involved: all job-work goods were returned within the time allowed.\n"
                 "3. We have now filed FORM ITC-04 for FY 2025-26 (ARN: [CA to fill in]).\n"
                 "4. This is our first such lapse. Under Section 126 of the CGST Act, no penalty is to be imposed "
                 "for an easily rectifiable procedural mistake made without fraudulent intent or gross negligence.\n\n"
                 "We therefore request that the proceedings be dropped without penalty, and that we be given a "
                 "personal hearing before any order is passed.\n\n"
                 "Yours faithfully,\n[Authorised signatory]  /  [CA name and membership no.]")
        evidence = ["Job-work delivery challans for FY 2025-26 (Rule 55)",
                    "Return challans / proof goods came back from job workers",
                    "Acknowledgement (ARN) of the ITC-04 now filed",
                    "Copy of this notice",
                    "Statement that no earlier ITC-04 notice was received"]
    else:
        explanation = {"en": "DHAAGA could not explain this notice automatically. Your CA will read it and call you.",
                       "hi": "DHAAGA यह नोटिस अपने-आप नहीं समझा सका। आपका CA इसे पढ़कर आपसे बात करेगा।",
                       "mr": "DHAAGA ही नोटीस आपोआप समजावू शकले नाही. तुमचे CA ती वाचून तुमच्याशी बोलतील."}
        reasons, cites, evidence = ["Notice type not recognised"], [], ["Copy of this notice"]
        draft = "[CA to draft the reply]"
    return {"explanation": explanation, "reasons": reasons, "cites": cites, "draft_reply": draft,
            "evidence": evidence, "source": "fallback"}


def explain_notice(state: ResolveState) -> ResolveState:
    text = state["notice"]
    kind, deadline = classify(text), find_deadline(text)
    base = {**state, "kind": kind, "deadline": deadline}
    rules_text = "\n".join(f"- {r['cite']}: {r['text']}" for r in RULES.values())
    instructions = (
        "You help a small Indian powerloom owner understand a GST notice. Use ONLY these rules and cite them "
        f"exactly as written:\n{rules_text}\n\n"
        "Reply with JSON: explain_en (plain English, under 90 words, say clearly whether it is a final order), "
        "explain_hi (same in simple Hindi), explain_mr (same in simple Marathi), reasons (the 3 main reasons the "
        "department gives in the notice, short), cites (list of rule citations used), draft_reply (formal reply "
        "for the CA to edit, with placeholders in square brackets for ARN and signature), evidence (list of "
        "documents to attach).")
    unit = state["unit"]
    sec = gateway.run(gateway.AIRequest(
        purpose="notice_explain", user=state.get("user"), unit_id=unit["unit_id"], instructions=instructions,
        untrusted={"notice": text}, known={unit["gstin"]: "gstin", unit["unit_id"]: "unit_code"}))
    got = sec.output
    ok = bool(got and all(isinstance(got.get(k), str) and got.get(k) for k in
                          ("explain_en", "explain_hi", "explain_mr", "draft_reply"))
              and set(got.get("cites") or []) <= KNOWN_CITES)
    fb = _fallback(base)
    if ok:
        out = {"explanation": {"en": got["explain_en"], "hi": got["explain_hi"], "mr": got["explain_mr"]},
               "reasons": list(got.get("reasons") or [])[:3] or fb["reasons"], "cites": got.get("cites") or [],
               "source": "gemini"}
        if kind == "other":   # unknown notice type: the AI draft is all we have; the CA must edit it
            out.update(draft_reply=got["draft_reply"], evidence=got.get("evidence") or [], draft_source="gemini")
        else:                 # known type: our checked template reply is stronger than a free-form draft
            out.update(draft_reply=fb["draft_reply"], evidence=fb["evidence"], draft_source="template")
    else:
        out = {**fb, "draft_source": "template"}
    if deadline:   # the deadline is read by code, never trusted to the AI, and always shown
        d = f"{deadline[8:10]}-{deadline[5:7]}-{deadline[0:4]}"
        out["explanation"] = {**out["explanation"]}
        for lang, line in (("en", f"Last date to reply: {d}."), ("hi", f"जवाब देने की आखिरी तारीख: {d}।"),
                           ("mr", f"उत्तर देण्याची शेवटची तारीख: {d}.")):
            if d not in out["explanation"][lang] and deadline not in out["explanation"][lang]:
                out["explanation"][lang] = out["explanation"][lang].rstrip() + " " + line
    steps = state.get("steps", []) + [{"task": "T5", "agent": "ai:notice_explainer",
                                       "summary": f"Notice type {kind}, deadline {deadline}", "source": out["source"]}]
    return {"kind": kind, "deadline": deadline, "draft_source": out["draft_source"], "security": sec,
            **{k: out[k] for k in ("explanation", "reasons", "cites", "source")},
            "draft_reply": out["draft_reply"], "evidence": out["evidence"], "steps": steps}


def draft_reply(state: ResolveState) -> ResolveState:
    steps = state["steps"] + [{"task": "T6", "agent": "ai:reply_drafter",
                               "summary": f"Draft reply + {len(state['evidence'])}-item evidence pack ready. "
                                          "Waiting for CA to edit and file.", "source": state["source"]}]
    return {"steps": steps}


def build_graph():
    g = StateGraph(ResolveState)
    g.add_node("explain_notice", explain_notice)
    g.add_node("draft_reply", draft_reply)
    g.add_edge(START, "explain_notice")
    g.add_edge("explain_notice", "draft_reply")
    g.add_edge("draft_reply", END)   # END = the CA gate (T7 is L4: human only)
    return g.compile()


GRAPH = build_graph()


def run(unit: dict, notice: str, user: dict | None = None) -> dict:
    return GRAPH.invoke({"unit": unit, "notice": notice, "steps": [], "user": user})
