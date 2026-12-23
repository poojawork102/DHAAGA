# DHAAGA Round 2 build plan

**Target:** submit by **1 Jan 2027** (deadline 4 Jan). Everything on **Vercel**.
**Who:** Pooja builds the working demo → Anjali polishes UI, Hindi text and the demo script.

## What Round 2 scores, and what we build for it

| Criterion | Weight | Built for it |
|---|---|---|
| Working prototype | 25 | All 4 loops run end-to-end on the synthetic cluster |
| Human-AI split | 25 | Real approval gates; suspension needs 2 different officer logins |
| Failure autopsy | 20 | "Inject failure" button: S-206 (new fraud pattern) fools the model, officer overrides, ledger records it, model retrains |
| Q&A | 15 | Every file has an "EXPLAIN THIS FILE" note at the top |
| Demo | 15 | Scripted 8-minute walkthrough (`docs/DEMO.md`) |

## Real vs simulated (say this honestly in the demo)

| Deck item | Demo | How |
|---|---|---|
| Pre-flight mismatch check | Real | Rules on GSTR-1 / 3B / 2B |
| Read challans and bills | Real | Gemini Flash vision |
| Explain notice, draft reply | Real | Gemini Flash + CGST rule snippets |
| Fraud vs friction | Real | XGBoost + SHAP reasons (`backend/ml`) |
| Two keys to suspend | Real | DB rule: 2 distinct officers |
| Evidence ledger | Real | Hash-chained Postgres table |
| Jobs at risk, Karigar Link | Real, simple | Unit size + nearest free looms; DIC confirms, worker consents |
| 13 agents | Simplified | LangGraph nodes, grouped unit / department / district |
| WhatsApp | Simulated | Chat screen labelled "WhatsApp simulator" |
| Hindi / Marathi voice | Simplified | Gemini translation + browser text-to-speech |
| GSTN / AA data | Simulated | `backend/data/cluster.json` (60 units + 6 shells) |

## Architecture (Vercel only)

```
Vercel project "dhaaga-web"  (frontend/, Next.js)
   ├─ /owner      WhatsApp simulator (unit A-112)
   ├─ /ca         CA workspace
   ├─ /officer    triage console (two keys)
   ├─ /dic        jobs-at-risk + Karigar Link
   └─ KPI strip on every page
          │ fetch
Vercel project "dhaaga-api"  (backend/, FastAPI on Vercel Python runtime)
   ├─ LangGraph flows: prevent / resolve / triage / protect
   ├─ XGBoost scoring (model stored in Postgres, so retrain works on serverless)
   └─ Gemini Flash calls (rate-limited)
          │
Neon Postgres (schema: backend/db/schema.sql)
```

## Timeline

| Date | Work | Done when |
|---|---|---|
| 23 Dec | Repo, synthetic data, schema, model v1, tests, CI | ✅ tests green |
| 24 Dec | Neon DB + seed script; FastAPI skeleton deployed to Vercel | `/health` live on Vercel |
| 25 Dec | Prevent + Resolve loops (Gemini) | API returns mismatch, fix, draft reply |
| 26 Dec | Triage (two keys) + Protect jobs + ledger + KPIs | Whole flow runs via API |
| 27 Dec | Next.js: 4 role views + WhatsApp simulator | 5 demo steps clickable |
| 28 Dec | Failure autopsy button + retrain; deploy frontend | Live URLs |
| 29 Dec | **Handover to Anjali**: UI polish, Hindi copy, demo script. API frozen | |
| 30 Dec | Dry run ×2, fix bugs, backup screen recording | |
| 31 Dec | Q&A prep, buffer | |
| 1 Jan | **Submit** | |

## Build checklist (light, fit for a prototype)
- System design / architecture: diagram above + deck slide
- Frontend: Next.js; APIs: FastAPI; DB: Neon Postgres
- Auth: 5 seeded demo users with role checks on every gate
- Hosting: Vercel (2 projects); CI: GitHub Actions runs tests on push
- Security: secrets in `.env` / Vercel env vars only, synthetic data only, fake GSTINs
- Rate limiting: cap Gemini calls per minute; Caching: model cached in memory per instance
- Logs / monitoring: every action in the ledger; Vercel logs; `/health`
- Testing: `backend/tests`; Scaling: one slide, not code
