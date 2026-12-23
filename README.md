# DHAAGA — keep the looms running

Agentic AI that prevents unfair automated GST shutdowns of textile MSMEs and protects the jobs inside them.
Humanova 2026 (SDG 8) · Team: Pooja Lingwat & Anjali, MIT-WPU Pune

> **All data in this repo is synthetic.** GSTINs start with `27DEMO` and belong to no real business.

## Four loops
1. **Prevent**: pre-flight check before filing; owner approves every fix
2. **Resolve**: notice explained in Hindi/Marathi; CA reviews and files the reply
3. **Triage**: fraud vs friction model with reasons; officer leads; **suspension needs two officers**
4. **Protect jobs**: karigars at risk counted; DIC confirms moves to running looms

Rule: the more a step can hurt a person and the harder it is to undo, the further it moves from AI to a human.

## Repo layout
```
backend/
  app/features.py   9 red-flag features the model reads
  app/model.py      score + top-3 SHAP reasons + track (friction / review / fraud_review)
  data/generate.py  builds the synthetic cluster and training set
  ml/train.py       trains XGBoost, writes model.json + model_card.json
  db/schema.sql     Postgres schema (approvals, hash-chained ledger, KPIs)
  tests/            demo-protecting tests
frontend/           Next.js website: owner WhatsApp simulator, CA workspace, officer console, 3D cluster, evidence log
start-dhaaga.bat    one-click local start (API + website) on Windows
docs/PLAN.md        Round 2 build plan
```

## Run the website locally
Double-click `start-dhaaga.bat` (needs Python 3.12, Node.js 20+, and `backend\.env`). See docs/TESTING.md.

## Run the backend only (Windows cmd)
```
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
python data\generate.py
python ml\train.py
python -m pytest -q
```

## Model v1 (synthetic test set)
See `backend/ml/model_card.json`. The novel pattern (S-206) is deliberately missed by v1. That's the Round 2 failure autopsy.
