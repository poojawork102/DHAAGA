"""Builds docs/DHAAGA_PRD.pdf. Run: python docs/build_prd.py"""
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, KeepTogether, PageBreak, PageTemplate,
                                Paragraph, Spacer, Table, TableStyle)

FD = "/usr/share/fonts/truetype/google-fonts/ofl/firasans/"
pdfmetrics.registerFont(TTFont("Fira", FD + "FiraSans-Regular.ttf"))
pdfmetrics.registerFont(TTFont("Fira-B", FD + "FiraSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("Fira-I", FD + "FiraSans-Italic.ttf"))
pdfmetrics.registerFont(TTFont("Fira-SB", FD + "FiraSans-SemiBold.ttf"))
pdfmetrics.registerFontFamily("Fira", normal="Fira", bold="Fira-B", italic="Fira-I", boldItalic="Fira-B")

NAVY = colors.HexColor("#19154B")
IND = colors.HexColor("#3C3489")
ORANGE = colors.HexColor("#D2601A")
PEACH = colors.HexColor("#FBE3D3")
LAV = colors.HexColor("#EEEDFE")
MINT = colors.HexColor("#E3F1DC")
GREEN = colors.HexColor("#3B8C2E")
GREY = colors.HexColor("#5E5A7A")
LINE = colors.HexColor("#D6D3EE")

S = {
    "title": ParagraphStyle("title", fontName="Fira-B", fontSize=40, leading=44, textColor=NAVY),
    "sub": ParagraphStyle("sub", fontName="Fira-SB", fontSize=16, leading=21, textColor=ORANGE),
    "h1": ParagraphStyle("h1", fontName="Fira-B", fontSize=17, leading=21, textColor=NAVY, spaceBefore=10, spaceAfter=6),
    "h2": ParagraphStyle("h2", fontName="Fira-SB", fontSize=12.5, leading=16, textColor=IND, spaceBefore=8, spaceAfter=3),
    "p": ParagraphStyle("p", fontName="Fira", fontSize=10, leading=14.2, textColor=colors.HexColor("#1E1A4A"), spaceAfter=5),
    "small": ParagraphStyle("small", fontName="Fira", fontSize=8.5, leading=11.5, textColor=GREY),
    "cell": ParagraphStyle("cell", fontName="Fira", fontSize=8.8, leading=11.4, textColor=colors.HexColor("#1E1A4A")),
    "cellb": ParagraphStyle("cellb", fontName="Fira-B", fontSize=8.8, leading=11.4, textColor=colors.white),
    "bul": ParagraphStyle("bul", fontName="Fira", fontSize=10, leading=14, leftIndent=12, bulletIndent=2, spaceAfter=2,
                          textColor=colors.HexColor("#1E1A4A")),
    "callout": ParagraphStyle("callout", fontName="Fira-SB", fontSize=10.5, leading=15, textColor=NAVY),
}

story = []
def H1(t): story.append(Paragraph(t, S["h1"]))
def H2(t): story.append(Paragraph(t, S["h2"]))
def P(t): story.append(Paragraph(t, S["p"]))
def B(items):
    for i in items:
        story.append(Paragraph(i, S["bul"], bulletText="\u2022"))
    story.append(Spacer(1, 3))
def SP(h=6): story.append(Spacer(1, h))

def T(rows, widths, head_bg=IND, zebra=True, first_col_bold=False):
    data = []
    for r_i, row in enumerate(rows):
        st = S["cellb"] if r_i == 0 else S["cell"]
        out = []
        for c_i, c in enumerate(row):
            txt = f"<b>{c}</b>" if (first_col_bold and c_i == 0 and r_i > 0) else str(c)
            out.append(Paragraph(txt, st))
        data.append(out)
    t = Table(data, colWidths=[w * mm for w in widths], repeatRows=1)
    style = [("BACKGROUND", (0, 0), (-1, 0), head_bg), ("VALIGN", (0, 0), (-1, -1), "TOP"),
             ("GRID", (0, 0), (-1, -1), 0.4, LINE), ("TOPPADDING", (0, 0), (-1, -1), 3.5),
             ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5), ("LEFTPADDING", (0, 0), (-1, -1), 4.5),
             ("RIGHTPADDING", (0, 0), (-1, -1), 4.5)]
    if zebra:
        for i in range(1, len(rows)):
            if i % 2 == 0:
                style.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#F7F6FD")))
    t.setStyle(TableStyle(style))
    story.append(t)
    SP(8)

def CALLOUT(text, bg=PEACH):
    t = Table([[Paragraph(text, S["callout"])]], colWidths=[174 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), bg), ("LEFTPADDING", (0, 0), (-1, -1), 9),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 9), ("TOPPADDING", (0, 0), (-1, -1), 7),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
    story.append(t)
    SP(8)

# ---------------- COVER ----------------
SP(70)
story.append(Paragraph("DHAAGA", S["title"]))
SP(4)
story.append(Paragraph("keep the looms running", S["sub"]))
SP(14)
P("<b>Product Requirements Document</b> &middot; Round 2 prototype &middot; v1.0")
P("Agentic AI that prevents unfair automated GST shutdowns of textile MSMEs and protects the jobs inside them.")
SP(18)
T([["Field", "Detail"],
   ["Competition", "Humanova 2026 (Unstop), Round 2: live prototype demo + Q&amp;A"],
   ["Theme", "SDG 8, Decent Work and Economic Growth (targets 8.3, 8.5, 8.8)"],
   ["Team", "Pooja Lingwat (build lead) &amp; Anjali, MIT-WPU Pune"],
   ["Repository", "github.com/poojawork102/DHAAGA"],
   ["Hosting", "Vercel only (Next.js frontend + FastAPI Python functions), Neon Postgres"],
   ["Internal target", "Submit by 1 Jan 2027 (official deadline 4 Jan 2027)"],
   ["Data", "Synthetic only. All GSTINs start with 27DEMO and belong to no real business."],
   ["Date", "23 Dec 2026"]], [38, 136], first_col_bold=True)
story.append(PageBreak())

# ---------------- CONTENTS ----------------
H1("Contents")
for i, s in enumerate(["Summary", "Problem and evidence", "Goals, non-goals and success metrics", "Users and personas",
                       "The solution: four loops and five rules", "Functional requirements", "Autonomy Map",
                       "AI and ML design", "Data requirements", "System architecture and tech stack",
                       "Non-functional requirements", "Round 2 demo scope", "Risks and mitigations",
                       "Delivery plan and ownership", "Open questions", "Appendix: references and glossary"], 1):
    story.append(Paragraph(f"{i}.&nbsp;&nbsp;{s}", S["p"]))
story.append(PageBreak())

# ---------------- 1 SUMMARY ----------------
H1("1. Summary")
P("India's GST system uses automated risk analytics to catch fake-invoice fraud, and Rule 21A(2A) lets a registration be "
  "suspended on a return mismatch, often without a prior hearing. The same rule hits a shell-firm racket and an honest "
  "powerloom unit that missed paperwork. When a small unit is frozen, karigar wages stop the same day and nobody tracks those jobs.")
P("<b>DHAAGA</b> keeps the fraud checks but makes them fair. It prevents mismatches before filing, explains notices in the "
  "owner's language, separates honest friction from likely fraud with reasons an officer can challenge, requires two officers "
  "to suspend, and makes the jobs at stake visible to the District Industries Centre (DIC) so karigars can be moved to running looms.")
CALLOUT("Design rule: the more a step can hurt a person and the harder it is to undo, the further it moves from AI to a human. "
        "AI acts alone only on safe, reversible steps. Filing, suspension and redeployment always end with a person.")
H2("What this PRD covers")
P("The full product as pitched in Round 1, and the exact scope of the Round 2 prototype, including what is real, what is "
  "simplified and what is simulated. Where the two differ, Section 12 is the source of truth for the build.")

# ---------------- 2 PROBLEM ----------------
H1("2. Problem and evidence")
H2("2.1 The real-world case: Bhiwandi powerlooms")
T([["Fact", "Figure", "Source"],
   ["Powerlooms in Maharashtra", "~12.7 lakh (about half of India's); ~30 lakh livelihoods", "Free Press Journal, MLA letter"],
   ["Industry pushback", "Sep 2026: Bhiwandi industry asks for job-work (ITC-04) penalty notices to be withdrawn", "Free Press Journal, 6 Sep 2026"],
   ["Suspension rule", "Rule 21A(2A): suspension on GSTR-1 vs 3B / 2B vs 3B mismatch, possible without prior hearing", "Notfn 94/2020-CT; Circular 145/01/2021-GST"],
   ["Risk analytics in use", "BIFA (GSTN) and ADVAIT (CBIC) profile every taxpayer", "NACIN e-book 'GST Prime and Analytics', 2024"],
   ["Fraud is real", "Rs 74,782 crore of fake ITC detected in FY26", "SAG Infotech, 2026"],
   ["Typical unit (used in demo)", "24 looms, 18 piece-rate karigars, no accountant", "Composite, illustrative"]],
  [42, 82, 50])
H2("2.2 How AI decides today, and what goes wrong")
T([["Step today", "What happens", "Problem"],
   ["Risk analytics", "ADVAIT / BIFA flag mismatches and risky profiles", "Black-box score; no reason the owner can act on"],
   ["Automated actions", "Rule 21A suspension, e-way bill blocks, ITC blocks", "Often no hearing and no nudge before the penalty"],
   ["Same treatment", "Shell racket and honest unit follow one rule", "Honest friction is punished like fraud"],
   ["Notice", "English portal text", "Owners without an accountant can't read or respond in time"],
   ["After the block", "Unit frozen, wages stop", "No view of jobs lost; migrant karigars leave the cluster"],
   ["Learning", "Overturned flags are not fed back", "The same wrongful pattern repeats"]], [32, 66, 76])
H2("2.3 Problem statement")
CALLOUT("Small textile units are being shut down by automated GST enforcement that cannot tell honest paperwork friction from "
        "fraud, cannot explain itself, and does not count the workers it puts out of work.")

# ---------------- 3 GOALS ----------------
H1("3. Goals, non-goals and success metrics")
H2("Goals")
B(["Prevent avoidable mismatches before filing, so honest units never reach a penalty.",
   "Give every flag plain-language reasons, in Hindi or Marathi for the owner, so it can be fixed or challenged.",
   "Separate honest friction from likely fraud, keep officers in charge, and require two officers to suspend.",
   "Make the jobs at stake visible and help the DIC move karigars to running looms, with worker consent.",
   "Keep fraud detection strong: shell firms must still be caught."])
H2("Non-goals")
B(["DHAAGA never suspends, files or redeploys anyone on its own.",
   "It does not replace GSTN, ADVAIT or BIFA; it sits beside them as a fairness and prevention layer.",
   "It is not a tax-filing product or a CA replacement. CAs still sign and file.",
   "The Round 2 prototype does not connect to any real government system or use real taxpayer data."])
H2("Success metrics (shown live in Round 2)")
T([["KPI", "Definition", "Direction", "Pilot target (illustrative)"],
   ["Wrongful suspensions", "Honest units suspended per 100 flags", "Down", "Under 1"],
   ["Fixed before penalty", "Share of mismatches corrected at pre-flight (T2 to T4)", "Up", "1,200 notices down to 330"],
   ["Days to restore", "First flag to lifted block for honest units", "Down", "140 units blocked 7+ days down to 60"],
   ["Karigar-days protected", "Work days kept through Karigar Link (T12 to T14)", "Up", "All at-risk karigars visible to DIC"],
   ["Officer hours on real fraud", "Time shifted from friction cases to fraud cases", "Up", "Tracked per officer"],
   ["Fraud recall", "Share of shells reaching officer review", "Hold", "At least 90% (model v1: 92.7%)"]],
  [36, 62, 18, 58])
P("<i>All pilot figures are illustrative, from a synthetic 60-unit cluster, not real data.</i>")

# ---------------- 4 USERS ----------------
H1("4. Users and personas")
T([["User", "Who they are", "Needs", "Where they use DHAAGA"],
   ["Unit owner", "Runs a 24-loom unit, no accountant, prefers voice in Hindi or Marathi", "Know what's wrong before filing; understand notices; keep the unit running", "WhatsApp (simulator in prototype)"],
   ["Karigar", "Piece-rate weaver, often a migrant", "Wages not cut off; another loom if the unit stops", "Consent message; no app needed"],
   ["CA", "Handles filings for many small units", "Drafts ready to edit; evidence in one place", "CA workspace"],
   ["GST officer", "Reviews flags in the jurisdiction", "Reasons, not black boxes; focus time on real fraud", "Officer console (two keys)"],
   ["DIC officer", "District Industries Centre", "See jobs at risk; approve moves to running looms", "DIC dashboard"],
   ["Collector", "Convenes district response", "Escalation view for clusters at risk", "Out of prototype scope"]],
  [24, 44, 58, 48])

# ---------------- 5 SOLUTION ----------------
H1("5. The solution: four loops and five rules")
T([["Loop", "When", "AI does", "Human decides"],
   ["1 Prevent", "Monthly, before filing", "Reads challans and bills, runs the pre-flight mismatch check, checks supplier health, drafts the fix", "Owner approves each fix"],
   ["2 Resolve", "If a notice arrives anyway", "Explains the notice with reasons in Hindi/Marathi, drafts reply and evidence pack", "CA reviews, signs and files"],
   ["3 Triage", "Department side", "Scores fraud vs friction with top reasons, nudges friction cases first, links shared GSTINs", "Officer leads; two officers to suspend or block ITC"],
   ["4 Protect jobs", "Unit blocked 7+ days", "Counts karigars at risk, alerts DIC, proposes running looms nearby", "DIC confirms; worker opts in"]],
  [24, 30, 74, 46])
H2("Five rules we never break")
T([["Rule", "Enforced at", "Fixes"],
   ["Prevent before policing", "T2, T5", "Filing burden; unread notices"],
   ["No penalty without a nudge", "T10", "Penalty before nudge"],
   ["Every flag explained, on two tracks", "T8, T9", "Black-box score; same treatment"],
   ["Two keys to suspend", "T11", "Penalty before nudge; wrongful suspension"],
   ["Jobs visible, with consent per case", "T12", "Jobs and learning blind"]], [62, 30, 82])

# ---------------- 6 FUNCTIONAL ----------------
H1("6. Functional requirements")
P("Priority: <b>P0</b> must be in the Round 2 demo; <b>P1</b> should be; <b>P2</b> is roadmap only.")
fr = [["ID", "Requirement", "Task", "Pri"],
      ["FR-1", "Owner can send a bill or challan photo; AI extracts invoice no., GSTIN, taxable value and tax", "T1", "P0"],
      ["FR-2", "Pre-flight check compares GSTR-1, 3B and 2B for the period and lists each mismatch with amount", "T2", "P0"],
      ["FR-3", "Supplier health check flags suppliers that are cancelled or linked to flagged GSTINs", "T3", "P1"],
      ["FR-4", "AI drafts the corrected return; nothing is filed until the owner taps Approve", "T4", "P0"],
      ["FR-5", "Notice is classified and explained in plain Hindi/Marathi with the top reasons and the deadline", "T5", "P0"],
      ["FR-6", "AI drafts a reply and evidence pack; CA can edit; CA action required to file", "T6, T7", "P0"],
      ["FR-7", "Every flag shows a score, a track (friction / review / fraud review) and the top 3 reasons", "T8, T9", "P0"],
      ["FR-8", "Friction cases get an automatic nudge message before any penalty step", "T10", "P0"],
      ["FR-9", "Suspension or ITC block requires approvals from two different officer accounts", "T11", "P0"],
      ["FR-10", "When a unit is blocked 7+ days, karigars at risk are counted and the DIC is alerted", "T12", "P0"],
      ["FR-11", "Karigar Link proposes running looms with free capacity; DIC confirms; worker consent recorded", "T13", "P0"],
      ["FR-12", "Relief and fast-track hearing request goes to officials with the case file", "T14", "P1"],
      ["FR-13", "Every AI step and human decision is written to a hash-chained evidence ledger", "All", "P0"],
      ["FR-14", "Officer override of a flag is recorded and feeds the next model retrain", "T9", "P0"],
      ["FR-15", "Live KPI strip updates as cases move", "All", "P0"],
      ["FR-16", "Cluster Radar shows GSTINs linked by phone, address or bank", "T9", "P1"],
      ["FR-17", "'Inject failure' control for the demo (novel fraud pattern, OCR misread)", "Demo", "P0"],
      ["FR-18", "Real WhatsApp Business API, Sarvam voice, GSP / Account Aggregator integration", "-", "P2"]]
T(fr, [14, 128, 18, 14])

# ---------------- 7 AUTONOMY ----------------
H1("7. Autonomy Map")
P("Every task in the workflow is placed at one of four levels, with a reason. L1 AI alone; L2 AI proposes, human approves; "
  "L3 human leads, AI assists; L4 human only.")
am = [["ID", "Task", "Level", "Why this level"],
      ["T1", "Read challans and bills", "L1", "Read-only and reversible; owner sees it every time"],
      ["T2", "Pre-flight mismatch check", "L1", "Fixed rules on the unit's own data; it only warns"],
      ["T3", "Supplier health check", "L1", "Public GSTIN status lookup; acts on no one"],
      ["T4", "Correct return before filing", "L2", "Changes a legal filing; the owner is liable"],
      ["T5", "Read and explain notice", "L1", "Explains, never decides; original notice attached"],
      ["T6", "Evidence pack and draft reply", "L2", "A wrong legal claim can hurt; the CA edits it"],
      ["T7", "Sign and file the reply", "L4", "Legal signature and liability stay with the CA / owner"],
      ["T8", "Why was it flagged?", "L1", "Only explains an existing score; adds transparency"],
      ["T9", "Fraud vs friction score", "L3", "The model can miss new fraud patterns; officer leads"],
      ["T10", "Nudge friction cases first", "L1", "A reminder carries no penalty; cheap if wrong"],
      ["T11", "Suspend / block ITC", "L4", "Stops a business and its wages; needs two officers"],
      ["T12", "Jobs-at-risk alert", "L1", "Counting and alerting only; no action on a person"],
      ["T13", "Match karigars to looms", "L2", "A person's livelihood; DIC confirms, worker opts in"],
      ["T14", "Relief and fast-track hearing", "L3", "Public money and law; officials decide on AI data"]]
T(am, [12, 52, 14, 96])
P("Totals: L1 x7, L2 x3, L3 x2, L4 x2. In the Round 1 deck the eight workflow boxes map to these tasks; the prototype exposes all 14.")

# ---------------- 8 AI/ML ----------------
H1("8. AI and ML design")
H2("8.1 Components")
T([["Component", "Technique", "Used for", "Guardrail"],
   ["Pre-flight rules", "Deterministic rules", "T2 mismatch check", "Warns only; owner approves fixes"],
   ["Document reader", "Gemini Flash (vision)", "T1 bill / challan extraction", "Owner sees extracted fields; original photo kept in ledger"],
   ["Notice explainer", "Gemini Flash + CGST rule snippets", "T5, T6 explanation and draft reply", "Cites the rule; CA must edit and file"],
   ["Fraud vs friction model", "XGBoost (9 features) + SHAP", "T8, T9 score, track and reasons", "Scores only; officer leads; two keys"],
   ["Cluster Radar", "Graph links (NetworkX)", "Shared phone / address / bank", "Evidence for the officer, not a verdict"],
   ["Karigar Link", "Rules: skill, distance, free looms", "T13 matching", "DIC confirms; worker consent"],
   ["Orchestrator", "LangGraph", "Runs loops, pauses at every human gate", "No path skips a gate"]], [32, 38, 48, 56])
H2("8.2 Fraud vs friction model (v1, built 23 Dec)")
T([["Feature", "Red flag it captures"],
   ["gstr1_3b_gap", "Sales declared in GSTR-1 don't match tax paid in GSTR-3B"],
   ["itc_excess_2b", "Input credit claimed that suppliers never reported in GSTR-2B"],
   ["late_filings", "Share of months filed late"],
   ["itc04_missed", "Job-work ITC-04 filings missed"],
   ["reg_age_months", "Very new registration"],
   ["shared_links", "Phone, address or bank shared with other GSTINs"],
   ["power_per_loom", "Electricity use too low for the looms declared"],
   ["round_invoice_share", "Many round-figure invoices"],
   ["supplier_risk", "Purchases from flagged or cancelled suppliers"]], [44, 130])
T([["Metric (synthetic test set, 1,000 cases)", "Value"],
   ["AUC", "0.965"], ["Precision in fraud band (score above 0.70)", "0.976"],
   ["Recall in fraud band", "0.927"], ["Wrongful flags per 100 honest-but-messy units", "0.0"],
   ["Tracks", "Friction below 0.35 (nudge); review 0.35 to 0.70; fraud review above 0.70"]], [110, 64])
P("Training data: 4,000 synthetic historical cases with realistic overlap (family units sharing an address, shared meters, "
  "careful shells) and about 2% wrong labels. The novel pattern (S-206: fake invoices split across many new buyers) is deliberately "
  "absent from training, so v1 misses it; this powers the failure autopsy.")
H2("8.3 Learning from errors")
P("When an officer overrides a score, the case is stored with the officer's label. Retraining adds these cases and, for the novel "
  "pattern, the new signal (new_buyer_share). Models are stored in Postgres (model_versions) so retraining works on Vercel's read-only "
  "file system. The model card is shown in the officer console.")
H2("8.4 LLM guardrails")
B(["Synthetic data only to third-party APIs in the prototype; production moves to self-hosted open-weight models (DPDP Act 2023).",
   "Prompts include the relevant rule text; outputs must cite it and are always shown to a human before use.",
   "Rate limit on Gemini calls per minute; cached explanations per notice type.",
   "API keys only in Vercel environment variables, never in code or chat."])

# ---------------- 9 DATA ----------------
H1("9. Data requirements")
H2("9.1 Prototype (synthetic)")
T([["Dataset", "Size", "Generated by"],
   ["Demo cluster", "66 units (60 honest, 6 shells), 792 monthly returns, ~1,300 karigars", "backend/data/generate.py (seed 112)"],
   ["Training set", "4,000 labelled historical cases", "backend/data/generate.py (seed 7)"],
   ["Main characters", "A-112 honest unit (24 looms, 18 karigars, missed ITC-04); S-202 shell; S-206 novel pattern", "Fixed in generator"]],
  [32, 92, 50])
H2("9.2 Production data sources (roadmap)")
T([["Data", "Source", "Consent / basis"],
   ["Bills, challans, notices", "Owner sends on WhatsApp", "Owner shares it"],
   ["GSTR-1, 3B, 2B, ITC-04", "GSP or Account Aggregator", "Owner consent per case"],
   ["GSTIN status", "Public GSTIN search", "Public"],
   ["Worker counts", "Self-reported or e-Shram", "Worker opt-in for Karigar Link"],
   ["Law knowledge base", "CBIC notifications and circulars", "Public"],
   ["Flag outcomes", "Department decisions and overrides", "Department pilot agreement"]], [44, 64, 66])
H2("9.3 Database schema (Neon Postgres)")
T([["Table", "Purpose"],
   ["users", "Five demo logins: owner, CA, officer-1, officer-2, DIC"],
   ["units, monthly_returns, karigars", "The synthetic cluster"],
   ["cases", "Each item DHAAGA works on, with loop, task (T1-T14), status and AI payload"],
   ["approvals", "Every human decision; UNIQUE(case, user) so one officer can't turn both keys"],
   ["ledger", "Append-only evidence log; each row stores the previous row's hash (tamper-evident)"],
   ["model_versions", "Trained models and model cards; one active"],
   ["kpis (view)", "Live KPI numbers for the demo strip"]], [52, 122])

# ---------------- 10 ARCH ----------------
H1("10. System architecture and tech stack")
H2("10.1 Architecture (Vercel only)")
T([["Layer", "Component", "Notes"],
   ["Frontend", "Vercel project dhaaga-web: Next.js + Tailwind", "Four role views: Owner (WhatsApp simulator), CA, Officer, DIC; KPI strip"],
   ["API", "Vercel project dhaaga-api: FastAPI on the Vercel Python runtime", "Serverless functions; LangGraph flows; XGBoost (xgboost-cpu, ~6 MB)"],
   ["AI", "Gemini Flash API", "Vision, explanation, drafting, translation"],
   ["Database", "Neon Postgres", "Schema in backend/db/schema.sql; model stored in DB"],
   ["CI", "GitHub Actions", "Runs backend tests on every push"],
   ["Voice", "Browser text-to-speech (prototype)", "Sarvam / Bhashini in production"]], [24, 66, 84])
H2("10.2 Request flow")
B(["Owner uploads a bill in the WhatsApp simulator, which calls POST /prevent/check.",
   "LangGraph runs T1 to T3, writes a case and ledger rows, then pauses at the owner gate (T4).",
   "The owner taps Approve: an approval row is written, the case closes, and the KPIs update.",
   "Triage: POST /triage/score returns the score, track and reasons. Suspension stays pending until two distinct officers approve.",
   "Protect: a block of 7+ days triggers T12. The DIC approves T13 matches and karigar statuses update."])
H2("10.3 Build checklist coverage")
T([["Layer", "Prototype approach"],
   ["System design / architecture", "This document plus the deck slide"],
   ["Frontend / APIs / DB", "Next.js / FastAPI / Neon Postgres"],
   ["Auth and permissions", "Seeded role logins; every gate checks role server-side"],
   ["Hosting / CI/CD", "Vercel (2 projects); GitHub Actions; main branch deploys"],
   ["Security", "Secrets in Vercel env vars; synthetic data; fake GSTINs; no PII"],
   ["Rate limiting / caching", "Per-minute cap on Gemini; model cached per function instance"],
   ["Logs / monitoring", "Ledger for every action; Vercel logs; /health endpoint"],
   ["Testing", "pytest on data, model and gates; demo dry runs"],
   ["Scaling", "Stateless functions plus managed Postgres; one slide, not code"]], [56, 118])

# ---------------- 11 NFR ----------------
H1("11. Non-functional requirements")
T([["Area", "Requirement"],
   ["Explainability", "Every score shows its top 3 reasons in plain language; officers can disagree and the disagreement is stored"],
   ["Human control", "No API path changes a filing, suspends a unit or moves a worker without the required human approval"],
   ["Auditability", "Ledger hash chain verifies end to end; a broken link is shown in red"],
   ["Privacy", "Synthetic data only in the prototype; consent per case logged; DPDP Act 2023 principles"],
   ["Language", "Owner-facing text in Hindi and Marathi; English for officer and CA views"],
   ["Accessibility", "Voice playback, large touch targets, readable contrast"],
   ["Performance", "Each demo step responds in under 3 seconds (Gemini calls under 6 seconds)"],
   ["Reliability", "Demo has a seeded reset button and a backup screen recording"]], [32, 142])

# ---------------- 12 DEMO SCOPE ----------------
H1("12. Round 2 demo scope")
H2("12.1 What Round 2 scores")
T([["Criterion", "Weight", "How the prototype answers it"],
   ["Working prototype", "25", "All four loops run end to end on the synthetic cluster"],
   ["Human-AI split", "25", "Real gates; two-key suspension enforced in the database"],
   ["Failure autopsy", "20", "Inject S-206: model misses it, officer overrides, ledger records it, model retrains"],
   ["Q&amp;A", "15", "Every code file starts with an 'Explain this file' note"],
   ["Demo", "15", "Scripted 8-minute walkthrough with a backup recording"]], [34, 16, 124])
H2("12.2 Real, simplified or simulated")
T([["Deck item", "In the demo", "How"],
   ["Pre-flight check, model + reasons, two keys, ledger, KPIs", "Real", "Built and tested"],
   ["Bill reading, notice explanation, draft reply", "Real", "Gemini Flash"],
   ["Jobs at risk, Karigar Link", "Real, simple", "Unit size; nearest free looms"],
   ["13 agents", "Simplified", "LangGraph nodes grouped by unit, department and district"],
   ["WhatsApp", "Simulated", "Chat screen labelled 'WhatsApp simulator'"],
   ["Hindi / Marathi voice", "Simplified", "Gemini translation + browser speech"],
   ["GSTN / Account Aggregator data", "Simulated", "Synthetic cluster"]], [74, 26, 74])
H2("12.3 Demo script (8 minutes)")
T([["Min", "Scene", "Human gate shown"],
   ["0-1", "The case in one line; KPI strip at zero", "-"],
   ["1-2.5", "A-112 sends a bill; pre-flight finds a 2B mismatch; AI drafts the fix", "Owner approves (T4)"],
   ["2.5-4", "A-112 misses an ITC-04 filing; notice explained in Hindi; reply drafted", "CA edits and files (T7)"],
   ["4-5.5", "Triage: A-112 scores 0.004, gets a nudge. S-202 scores 0.996 with reasons", "Officer 1 approves, blocked until officer 2 (T11)"],
   ["5.5-6.5", "S-202's dependent unit blocked; 18 karigars at risk; matches proposed", "DIC confirms; worker consent (T13)"],
   ["6.5-8", "Failure autopsy: S-206 scores as friction; officer overrides; ledger; retrain; KPIs update", "Officer override (T9)"]], [14, 104, 56])

# ---------------- 13 RISKS ----------------
H1("13. Risks and mitigations")
T([["Risk", "Impact", "Mitigation", "Who catches it"],
   ["New fraud looks like friction", "Fraud slips through", "Officer leads T9; Cluster Radar; retrain on overrides", "Officer"],
   ["OCR misreads a challan", "Wrong fix proposed", "Owner approves every fix; photo kept in ledger", "Owner / CA"],
   ["Owners don't use apps", "No adoption", "WhatsApp + voice; CA workspace", "Design"],
   ["Tax data is sensitive", "Privacy breach", "Consent per case; synthetic data; self-hosted models later", "Design"],
   ["Gemini API down during demo", "Demo stalls", "Cached responses for demo cases; backup recording", "Team"],
   ["Vercel cold start", "Slow first call", "Warm-up call before the demo", "Team"],
   ["Scope too big for one builder", "Unfinished demo", "P0 list frozen; API frozen 29 Dec; Anjali on UI and copy", "Pooja"]],
  [38, 28, 76, 32])

# ---------------- 14 PLAN ----------------
H1("14. Delivery plan and ownership")
T([["Date", "Work", "Owner", "Done when"],
   ["23 Dec", "Repo, synthetic data, schema, model v1, tests, CI", "Pooja", "Done: 12 tests green"],
   ["24 Dec", "Neon DB + seed; FastAPI skeleton on Vercel", "Pooja", "/health live"],
   ["25 Dec", "Prevent and Resolve loops with Gemini", "Pooja", "API returns mismatch, fix, draft reply"],
   ["26 Dec", "Triage (two keys), Protect jobs, ledger, KPIs", "Pooja", "Full flow runs via API"],
   ["27 Dec", "Next.js: four role views + WhatsApp simulator", "Pooja", "Five demo steps clickable"],
   ["28 Dec", "Failure autopsy + retrain; deploy frontend", "Pooja", "Live URLs"],
   ["29 Dec", "Handover: UI polish, Hindi copy, demo script; API frozen", "Anjali", "Script v1"],
   ["30 Dec", "Two dry runs; bug fixes; backup recording", "Both", "8 minutes on time"],
   ["31 Dec", "Q&amp;A prep; buffer", "Both", "Answers to 20 likely questions"],
   ["1 Jan", "Submit", "Both", "Submitted on Unstop"]], [16, 84, 18, 56])

# ---------------- 15 OPEN ----------------
H1("15. Open questions")
B(["Exact Round 2 submission format on Unstop: live link, video, or both?",
   "Can the demo use a real WhatsApp number, or is the simulator acceptable to judges?",
   "Which language first for voice: Hindi or Marathi?",
   "One Vercel project (Services) or two projects (web + api)? Default: two projects.",
   "Does Anjali need her own login to Vercel and Neon for the handover?"])

# ---------------- 16 APPENDIX ----------------
H1("16. Appendix")
H2("References")
B(["Free Press Journal, 6 Sep 2026: Bhiwandi powerloom industry seeks relief from GST ITC-04 penalties.",
   "Free Press Journal: Bhiwandi MLA letter on the powerloom industry (~12.7 lakh looms, ~30 lakh livelihoods).",
   "CGST Rules, Rule 21A(2A); Notification 94/2020-Central Tax; CBIC Circular 145/01/2021-GST.",
   "NACIN e-book 'GST Prime and Analytics', 2024 (BIFA and ADVAIT).",
   "SAG Infotech, 2026: fake ITC detections of Rs 74,782 crore in FY26.",
   "Digital Personal Data Protection Act, 2023.",
   "Humanova 2026 brief, SCIT Pune on Unstop."])
H2("Glossary")
T([["Term", "Meaning"],
   ["GSTR-1 / 3B / 2B", "Outward sales return / summary return with tax paid / auto-drafted input credit from suppliers"],
   ["ITC", "Input tax credit"], ["ITC-04", "Half-yearly return for goods sent to job workers"],
   ["Rule 21A", "CGST rule allowing suspension of registration"],
   ["ADVAIT / BIFA", "CBIC and GSTN risk analytics systems"],
   ["Karigar", "Weaver / loom worker"], ["DIC", "District Industries Centre"],
   ["Friction", "An honest unit's paperwork error, as opposed to fraud"],
   ["SHAP", "Method that shows how much each feature pushed a model's score"]], [40, 134])

# ---------------- RENDER ----------------
def deco(canvas, doc):
    canvas.saveState()
    w, h = A4
    if doc.page > 1:
        canvas.setFillColor(NAVY)
        canvas.rect(0, h - 9 * mm, w, 9 * mm, fill=1, stroke=0)
        canvas.setFillColor(colors.white)
        canvas.setFont("Fira-SB", 8.5)
        canvas.drawString(18 * mm, h - 6 * mm, "DHAAGA  \u00b7  Product Requirements Document v1.0")
        canvas.drawRightString(w - 18 * mm, h - 6 * mm, "Humanova 2026 \u00b7 SDG 8")
        canvas.setFillColor(GREY)
        canvas.setFont("Fira", 8)
        canvas.drawString(18 * mm, 9 * mm, "Synthetic data only. Team: Pooja Lingwat & Anjali, MIT-WPU Pune")
        canvas.drawRightString(w - 18 * mm, 9 * mm, f"{doc.page}")
    else:
        canvas.setFillColor(ORANGE)
        canvas.rect(0, 0, 8 * mm, h, fill=1, stroke=0)
        canvas.setFillColor(NAVY)
        canvas.rect(8 * mm, 0, 3 * mm, h, fill=1, stroke=0)
    canvas.restoreState()

out = Path(__file__).resolve().parent / "DHAAGA_PRD.pdf"
doc = BaseDocTemplate(str(out), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                      bottomMargin=16 * mm, title="DHAAGA PRD v1.0", author="Pooja Lingwat & Anjali")
frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")
doc.addPageTemplates([PageTemplate(id="p", frames=[frame], onPage=deco)])
doc.build(story)
print(out)
