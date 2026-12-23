# How to run and test DHAAGA (Days 1-3)

## 0. The website on your laptop (start here)

Needs Python 3.12 and Node.js 20+ (LTS) installed on Windows.

1. Make sure `backend\.env` exists (copy `backend\.env.example` and fill in `DATABASE_URL`; add `GEMINI_API_KEY`
   for live AI, or leave it empty to use the pre-written answers).
2. Double-click `start-dhaaga.bat` in the DHAAGA folder. First run installs packages (a few minutes).
3. The browser opens http://localhost:3000. Every demo account's password is `dhaaga@2026`.

| # | Sign in as | Page | Do | Expect |
|---|---|---|---|---|
| 1 | Mohammed (owner) | WhatsApp | Paperclip, Send the sample yarn bill | AI thread draws T1 to T4, 4 issues, pay Rs 10,099 more, defer Rs 3,810 |
| 2 | | | Listen | Message read aloud in Hindi (switch to मराठी or English first to change language) |
| 3 | | | Approve fix | Knot turns green, Fixed before filing = 1 |
| 4 | | | Paperclip, Forward the ITC-04 notice | Explained in your language, Reply by 14-01-2027 |
| 5 | | | Mic (Chrome/Edge), ask "मेरा नोटिस कब तक है?" | Spoken answer from your own cases |
| 6 | | Cluster | Drag the 3D map, tap a block | Unit score, track and top reasons |
| 7 | CA Priya | CA workspace | Edit the reply, Save reply, tick the evidence, Sign and file, Yes | Signed and filed; the owner sees "Done" |
| 8 | GST Officer 1 | Risk scores | Pick S-202, then S-206 | S-202 0.995 with reasons; S-206 scores as friction (the miss for the failure autopsy) |
| 9 | anyone | Evidence log | Check the chain | All entries check out |
| 10 | anyone | Reset demo data (sidebar, or page bottom on phones) | Reset demo | Clean slate for the next run |

Phone test: on the same Wi-Fi, open `http://<laptop-IP>:3000` after setting `NEXT_PUBLIC_API_URL=http://<laptop-IP>:8000`
in `frontend\.env.local` and starting the API with `--host 0.0.0.0`. Or use Chrome DevTools, device toolbar.
Voice input needs Chrome or Edge and microphone permission. Reading aloud works in every modern browser;
if Windows has no Marathi voice, a Hindi voice reads the Marathi text.

The sections below test the API directly. The API now needs sign-in: call `POST /auth/login` first, then paste `Bearer <token>`
into the **authorization** field of each endpoint in `/docs` (the old x-user field is gone).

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
