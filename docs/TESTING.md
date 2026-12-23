# How to run and test DHAAGA (Days 1-3)

All commands are Windows Command Prompt (cmd), run from `Desktop\DHAAGA`.
Synthetic data only. GSTINs starting `27DEMO` are fake.

## A. Test the live API (no setup)

Open https://dhaaga-workoholic2.vercel.app/docs. For each endpoint: **Try it out** -> fill in -> **Execute**.

| # | Endpoint | Fill in | Expect |
|---|---|---|---|
| 0 | `POST /demo/reset` | nothing | `seeded: true`, 66 units |
| 1 | `GET /health` | - | `database: ok`, `gemini_configured: true` |
| 2 | `GET /units/A-112/score` | - | score ~0.004, track `friction` |
| 3 | `GET /units/S-202/score` | - | score ~0.995, `fraud_review`, 3 reasons |
| 4 | `POST /prevent/check` | body `{"unit_id": "A-112"}` | 4 issues, fix: pay Rs 10,099, defer Rs 3,810; Hindi + Marathi message; `status: waiting_owner`. Note the `case_id`. |
| 5 | `POST /cases/{id}/decide` | case_id from 4, X-User `ca-1`, body `{"decision": "approve"}` | **403** (a CA can't approve the owner's return) |
| 6 | same | X-User `owner-a112` | `status: done`, return updated |
| 7 | same again | X-User `owner-a112` | **409** (one person, one key) |
| 8 | `POST /resolve/notice` | body `{"unit_id": "A-112"}` | notice explained in en/hi/mr, deadline 2027-01-14, draft reply, `waiting_ca` |
| 9 | `POST /cases/{id}/decide` | case_id from 8, X-User `owner-a112` | **403** (only a CA files) |
| 10 | `PATCH /cases/{id}/draft` | X-User `ca-1`, body `{"draft_reply": "edited text"}` | `edited: true` |
| 11 | `POST /cases/{id}/decide` | X-User `ca-1`, `{"decision": "approve"}` | `status: done`, `filed: true` |
| 12 | `GET /cases/{id}` | case_id from 8 | ledger rows: ai:T5, ai:T6, edit:T6, approve:T6 |
| 13 | `GET /ledger/verify` | - | `ok: true` |
| 14 | `GET /kpis` | - | `fixed_before_filing: 1`, `notices: 1` |
| 15 | `GET /model/card` and `/model/card/real` | - | synthetic and real-data metrics |
| 16 | `POST /demo/reset` | - | clean again for the next person |

Bill photo test (Gemini vision): open `/samples/bill` to see the bill. Step 4 without a photo uses the
stored bill fields (`bill_source: fallback`); the frontend (Day 5) will send the photo (`bill_source: gemini`).

## B. Run the tests on your laptop

Needs Python 3.12 (`python --version`).

```
cd %USERPROFILE%\Desktop\DHAAGA\backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
python -m pytest -q
```

Expect `17 passed, 7 skipped`. The 7 skipped are the database tests: they need an empty test Postgres
(`set TEST_DATABASE_URL=...`). Never point them at the Neon demo database: they wipe it. They all run
on GitHub Actions on every push (repo -> Actions tab).

## C. Run the API on your laptop

```
cd %USERPROFILE%\Desktop\DHAAGA\backend
.venv\Scripts\activate
set DATABASE_URL=<copy DATABASE_URL from Vercel -> dhaaga -> Storage -> dhaag-db -> .env.local>
set GEMINI_API_KEY=<your key>
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs and repeat the steps in A. This uses the same Neon demo database as the
live site.

## D. Rebuild data and model (optional)

```
python data\generate.py
python ml\train.py
python ml\train_real.py
```

`train.py` prints AUC about 0.968; `train_real.py` prints the UCI benchmark (AUC 0.998, see DATA.md
for why that number is not a fraud-detection claim).
