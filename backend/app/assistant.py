"""
assistant.py — the owner's voice agent (PRD 4: owners prefer voice in Hindi or Marathi).

EXPLAIN (for Q&A):
  The browser turns the owner's speech into text (Web Speech API) and speaks the answer back.
  The question is untrusted: it goes through the security gateway (injection screen, masking).
  This file only answers the question, using ONLY the owner's own open cases as facts:
  amounts, deadlines and next steps come from the database, never from the model's memory.
  Gemini phrases the answer in the owner's language when it is available; otherwise a rule-based
  answer is built from the same facts. The agent can explain and remind. It cannot approve,
  file or change anything: those stay buttons the owner presses (L1 in the Autonomy Map).
"""

import json

from app.security import gateway

LANG_NAMES = {"en": "English", "hi": "Hindi", "mr": "Marathi"}

FALLBACK = {
    "fix": {"en": "Your December return has a fix waiting. Pay Rs {tax:,} more in GSTR-3B and claim Rs {defer:,} of "
                  "credit later. Open the message and tap Approve fix if you agree.",
            "hi": "दिसंबर के रिटर्न में एक सुधार आपकी मंज़ूरी का इंतज़ार कर रहा है। GSTR-3B में ₹{tax:,} और भरें और "
                  "₹{defer:,} का क्रेडिट बाद में लें। सहमत हों तो संदेश खोलकर 'फ़िक्स मंज़ूर करें' दबाएँ।",
            "mr": "डिसेंबरच्या रिटर्नमध्ये एक दुरुस्ती तुमच्या मंजुरीची वाट पाहत आहे. GSTR-3B मध्ये ₹{tax:,} जास्त भरा "
                  "आणि ₹{defer:,} चे क्रेडिट नंतर घ्या. पटल्यास संदेश उघडून 'दुरुस्ती मंजूर करा' दाबा."},
    "notice": {"en": "You have a notice about ITC-04. It is not a final penalty. Reply by {deadline}. Your CA has a "
                     "draft reply ready.",
               "hi": "आपको ITC-04 के बारे में नोटिस मिला है। यह अंतिम जुर्माना नहीं है। {deadline} तक जवाब देना है। "
                     "आपके CA के पास जवाब का मसौदा तैयार है।",
               "mr": "तुम्हाला ITC-04 बद्दल नोटीस आली आहे. हा अंतिम दंड नाही. {deadline} पर्यंत उत्तर द्यायचे आहे. "
                     "तुमच्या CA कडे उत्तराचा मसुदा तयार आहे."},
    "none": {"en": "There is nothing waiting for you right now. Send a bill photo before you file, and I will check it.",
             "hi": "अभी आपके लिए कुछ भी बाकी नहीं है। रिटर्न भरने से पहले बिल की फ़ोटो भेजें, मैं जाँच कर दूँगा।",
             "mr": "आत्ता तुमच्यासाठी काहीही बाकी नाही. रिटर्न भरण्यापूर्वी बिलाचा फोटो पाठवा, मी तपासून देईन."},
}


def facts_for(cases: list[dict]) -> dict:
    out = {"open_fix": None, "open_notice": None}
    for c in cases:
        p = c["payload"]
        if c["loop"] == "prevent" and c["status"].startswith("waiting") and not out["open_fix"]:
            out["open_fix"] = {"case_id": c["case_id"], "extra_tax": p["fix"]["extra_tax_to_pay"],
                               "credit_deferred": p["fix"]["itc_deferred"],
                               "issues": [i["type"] for i in p["issues"]]}
        if c["loop"] == "resolve" and c["status"].startswith("waiting") and not out["open_notice"]:
            out["open_notice"] = {"case_id": c["case_id"], "kind": p["kind"], "deadline": p["deadline"],
                                  "with": "CA"}
    return out


def answer(question: str, lang: str, facts: dict, user: dict | None = None) -> dict:
    lang = lang if lang in LANG_NAMES else "hi"
    instructions = (f"You are DHAAGA, a helper for a small powerloom owner in Bhiwandi. Answer the owner's question "
                    f"in simple {LANG_NAMES[lang]}, in at most 3 short sentences, using ONLY the facts given. If the "
                    "facts don't answer it, say their CA will help. Never promise an outcome. You cannot approve or "
                    "file anything; tell them which button to press instead. Reply with JSON: {\"answer\": \"...\"}")
    sec = gateway.run(gateway.AIRequest(purpose="owner_assist", user=user, unit_id=(user or {}).get("unit_id"),
                                        instructions=instructions, untrusted={"question": question}, facts=facts))
    got = sec.output
    if got and isinstance(got.get("answer"), str) and got["answer"].strip():
        return {"answer": got["answer"].strip(), "lang": lang, "source": "gemini", "security": sec}
    q = question.lower()
    wants_notice = any(w in q for w in ("notice", "नोटिस", "नोटीस", "itc", "deadline", "तारीख", "penalty", "जुर्माना",
                                        "दंड"))
    if facts["open_notice"] and (wants_notice or not facts["open_fix"]):
        d = facts["open_notice"]["deadline"] or "the date on the notice"
        if d and len(d) == 10 and d[4] == "-":
            d = f"{d[8:10]}-{d[5:7]}-{d[0:4]}"
        text = FALLBACK["notice"][lang].format(deadline=d)
    elif facts["open_fix"]:
        f = facts["open_fix"]
        text = FALLBACK["fix"][lang].format(tax=f["extra_tax"], defer=f["credit_deferred"])
    else:
        text = FALLBACK["none"][lang]
    return {"answer": text, "lang": lang, "source": "fallback", "security": sec}
