# DHAAGA: keep the looms running

Humanova 2026 (Unstop, SCIT Pune), Round 2. SDG 8: Decent Work and Economic Growth.
Team: Pooja Lingwat and Anjali, MIT-WPU Pune.

> **All data here is fake.** Every GSTIN starts with `27DEMO` and belongs to no real business.

## The problem, in short

GST uses automated risk checks to catch fake-invoice fraud. Under **Rule 21A**, a unit's GST
registration can be suspended for a return mismatch, often before anyone talks to the owner.

The same rule hits a shell-company racket and an honest powerloom unit in **Bhiwandi** that only
missed some paperwork. When a small unit is frozen, the **karigars (weavers) stop getting paid that
day**, and nobody counts those jobs.

**Our answer: DHAAGA** keeps the fraud checks, but makes them fair. It does four things:

| Loop | What the AI does | Who decides |
|---|---|---|
| 1. Prevent | Reads the owner's bills and finds mismatches **before** filing | The owner approves the fix |
| 2. Resolve | Explains a GST notice in Hindi or Marathi and drafts the reply | The CA signs and files |
| 3. Triage | Scores fraud vs honest mistake, with reasons | Two different officers must agree to suspend |
| 4. Protect jobs | Counts karigars at risk and finds them running looms nearby | The DIC confirms, and the worker agrees |

**Our one rule:** the more a step can hurt a person and the harder it is to undo, the more a human
decides. The AI never files, suspends or moves anyone on its own.

## Documents

| What | Where |
|---|---|
| Full plan (PRD) | [docs/DHAAGA_PRD.pdf](docs/DHAAGA_PRD.pdf) |
| How to test, click by click | [docs/TESTING.md](docs/TESTING.md) |
| Security: privacy gateway, threat model, local AI | [docs/SECURITY.md](docs/SECURITY.md) |
| Where the data comes from (real vs fake) | [docs/DATA.md](docs/DATA.md) |
| Round 1 deck | Canva design DAHd0SXIUNs (ask Pooja for access) |

## Run it on a Windows laptop

You need **Python 3.12** and **Node.js 20 or newer**.

1. Put the secrets file in place: `backend\.env` (Pooja shares it privately; it is never on GitHub).
2. Double-click **`start-dhaaga.bat`**. The first run takes a few minutes.
3. Your browser opens **http://localhost:3000**.

Every demo account's password is **`dhaaga@2026`**.

**Optional, for private AI on the laptop:** install Ollama from ollama.com, then in Command Prompt run `ollama pull qwen3.5:2b`. Without it the app still works, with DHAAGA's pre-written answers. Details in [docs/SECURITY.md](docs/SECURITY.md).

| Sign in as | You see |
|---|---|
| Mohammed (owner, unit A-112) | WhatsApp simulator: send a bill, approve the fix, forward a notice, ask by voice |
| CA Priya | Notices with draft replies: edit, sign, file |
| GST Officer 1 / 2 | Risk scores with reasons, model card |
| DIC Officer | Cluster map and evidence log |

Everyone also sees the **3D cluster map** and the **evidence log**. "Reset demo data" (in the sidebar,
or at the bottom of the page on a phone) gives you a clean start.

## What is done

| Part | PRD tasks | Status |
|---|---|---|
| Fake Bhiwandi cluster: 66 units, 792 monthly returns, 1,346 karigars | Data | ✅ Done |
| Fraud-vs-mistake model with 3 plain-language reasons per score | T8 | ✅ Done (AUC 0.968) |
| Same model tested on real Indian audit data, with an honest note | Data | ✅ Done |
| Database (Neon Postgres) | Schema | ✅ Done |
| API (FastAPI), with sign-in using JWT tokens | All | ✅ Done |
| Read the bill photo on the laptop (local AI), or the owner types 3 fields | T1 | ✅ Done |
| Check GSTR-1, 3B and 2B before filing | T2 | ✅ Done |
| Check the supplier | T3 | ✅ Done |
| Draft the fix; the owner approves | T4 | ✅ Done |
| Explain the notice in English, Hindi and Marathi | T5 | ✅ Done |
| Draft the reply and the evidence list | T6 | ✅ Done |
| CA signs and files (with name, membership number, ARN) | T7 | ✅ Done |
| Voice helper for the owner (ask by mic, hear the answer) | Owner | ✅ Done |
| Tamper-proof evidence log, with a check button | FR-13 | ✅ Done |
| Live KPI strip | FR-15 | ✅ Done |
| Website: owner, CA, officer, cluster, evidence log, case pages | UI | ✅ Done (works on phone and desktop) |
| 3D views: spinning spool on the sign-in page, 3D cluster map | UI | ✅ Done |
| Privacy gateway: every AI call checked, personal details hidden, blocks when unsure | Security | ✅ Done |
| Each user sees only their own units and cases; other units are anonymous on the map | Security | ✅ Done |
| Automatic tests (61, of which 32 are security tests) that run on every push | CI | ✅ Done |

## What is left

| To do | PRD | Who |
|---|---|---|
| Nudge honest units before any penalty | T10 | Pooja |
| Suspension needs **two different officers** (screens + API) | T11, FR-9 | Pooja |
| Jobs-at-risk alert and Karigar Link page for the DIC | T12, T13 | Pooja |
| Officer can overrule a score; the override retrains the model | T9, FR-14 | Pooja |
| Failure autopsy button: S-206 fools the model, then gets caught | FR-17 | Pooja |
| Map of linked GSTINs (shared phone, address or bank) | FR-16 (P1) | Pooja |
| "AI finishes the reply" button for the CA (optional) | T6 | Pooja |
| Put the website online (the API is live; the website is not deployed yet) | Deploy | Pooja |
| Route Triage and Protect jobs through the privacy gateway once they are built | Security | Pooja |
| Update the PRD's model numbers to AUC 0.968, recall 91.6% | PRD | Pooja |
| Polish the Hindi and Marathi text, and the screens | UI | Anjali |
| 8-minute demo script and a backup screen recording | Demo | Anjali |
| AI-made explainer video | Demo | Both |

## Folders

```
start-dhaaga.bat   double-click to run everything
frontend/          the website (Next.js). Pages are in frontend/app/
backend/           the API (FastAPI, Python)
  app/             code: prevent.py, resolve.py, gates.py, ledger.py, assistant.py ...
  app/security/    the privacy gateway: every AI call goes through gateway.py
  config/          security_policy.json, the rules the gateway follows
  data/            fake cluster, training data, sample bill, real audit data
  ml/              model training and the trained model
  db/              database tables (schema.sql)
  tests/           automatic tests
docs/              PRD, testing guide, data note, security
```

Every code file starts with a short **EXPLAIN** note in plain words, which helps with judges' questions.

## Two rules for the team

1. **Never put keys or passwords on GitHub.** They go only in `backend\.env` (on your laptop) and in Vercel settings.
2. **Only fake data.** Never put a real business, GSTIN or person into the demo.
