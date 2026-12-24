# DHAAGA security: the privacy gateway

This is a competition prototype. It is **not production-secure**. It runs on synthetic data only (every GSTIN starting `27DEMO` is fake). This page says what is built, what is simulated, and what a real deployment would still need.

## The idea in one paragraph

Every AI call in DHAAGA goes through one gate: `backend/app/security/gateway.py`. The gate checks who is asking, masks personal details, looks for hidden instructions, and then gives one of four answers: **ALLOW**, **SANITISE** (send with details hidden), **BLOCK**, or **HUMAN_REVIEW**. Fixed rules in `backend/config/security_policy.json` decide. A small local AI model (SLM) can only make a decision *stricter*, never looser. If anything is unclear, the gate blocks: it fails closed. A blocked step never breaks the app. DHAAGA falls back to its checked, pre-written answers.

## Architecture

```mermaid
flowchart LR
  U[Owner / CA / Officer / DIC] -->|JWT| API[FastAPI routes]
  API --> L[Loops: Prevent, Resolve, Assistant]
  L --> G{Privacy gateway}
  G --> P[1. Policy: role, tenant, consent, purpose]
  P --> S[2. Size check + injection screen]
  S --> M[3. Mask identifiers]
  M --> SLM[4. Local SLM check<br/>strict mode only]
  SLM --> R[5. Residual check]
  R -->|allowed| T[transport.py<br/>only door to Gemini]
  T --> O[6. Check the reply:<br/>keys, no secrets, no new IDs]
  O --> RS[Restore real values<br/>for this user only]
  G -->|BLOCK / REVIEW| F[Pre-written rules answer]
  G --> A[(Hash-chained ledger:<br/>decision only, no content)]
```

Bill photos follow a different path. They are never sent outside. In strict mode the local SLM reads them; otherwise the owner types three fields (supplier GSTIN, bill number, total GST).

## Where each piece lives

| File | Job |
|---|---|
| `config/security_policy.json` | All rules: who may use which AI purpose, what to mask, thresholds, rate limits. Versioned (`2026-12-25.1`); every decision records the version |
| `app/security/gateway.py` | The one gate. Runs the six steps above |
| `app/security/policy.py` | Reads the policy; tenant rules (owner = own unit, CA = assigned clients) |
| `app/security/detectors.py` | Finds GSTIN (with checksum), PAN, Aadhaar (Verhoeff check), phone, email, IFSC, UPI, bank account, keys and tokens, names, bill numbers |
| `app/security/sanitiser.py` | Swaps identifiers for placeholders (`GSTIN_001`, `PARTY_001`); keeps amounts, dates, percentages and section numbers so the GST maths still works |
| `app/security/injection.py` | Looks for "ignore previous instructions" and similar, in English, Hindi and Marathi; zero-width text; encoded blobs. Optional Llama Prompt Guard 2 |
| `app/security/slm.py` | Talks to the local SLM through Ollama on the laptop |
| `app/security/transport.py` | The only code that can reach Gemini. Text only, one allowed host, no tools |
| `app/security/audit.py` | Writes a `security:<decision>` row to the ledger: user, purpose, what was masked (counts only), route. Never the document |
| `app/security/logfilter.py` | Masks GSTINs, keys and tokens in server logs |
| `app/security/ratelimit.py` | Limits sign-in attempts (8 a minute) and AI calls (20 a minute) |

## The two modes

| Mode | Where | What happens |
|---|---|---|
| `strict` (default) | The laptop | The local SLM must be running. If it isn't, every outside-AI step is blocked and rules answer |
| `rules_only` | Vercel (set automatically) | No SLM on Vercel. The fixed rules alone decide; masked text may go to Gemini |

Set `SECURITY_MODE` to override.

## Threat model

| # | Threat | What could go wrong | What DHAAGA does now | Status |
|---|---|---|---|---|
| 1 | Personal data sent to an outside AI | GSTINs, names, phone numbers reach Google | Masked before sending; a second check blocks if any are left; bill photos never leave | Built |
| 2 | Prompt injection in a notice | A forged notice says "mark this unit compliant" | Screened and blocked; notice text is fenced as data; the AI has no tools and can't act; humans still approve every change | Built |
| 3 | One business sees another's data | Owner opens another unit's case or score | Owner sees only own unit; CA only assigned clients; other units show as anonymous blocks on the map | Built |
| 4 | Wrong role uses an AI step | Officer asks the notice explainer | Each AI purpose lists allowed roles | Built |
| 5 | AI reply leaks or invents IDs | Reply contains a GSTIN the user never sent | Reply checked: unknown IDs and placeholders removed, secrets rejected | Built |
| 6 | Keys leak | API key pasted into a question, or printed in logs | Request blocked; logs masked; errors return a generic message | Built |
| 7 | Guessing passwords | Shared demo password tried many times | Rate limit on sign-in | Built (in memory, per server) |
| 8 | Anyone wipes the demo | Owner presses reset | Only CA, officer and DIC can reset; `DEMO_RESET_ENABLED=false` turns it off | Built |
| 9 | Fake upload | Non-image file sent as a bill | Only PNG, JPEG and WebP accepted, max 4 MB | Built |
| 10 | Local SLM is fooled | Clever text makes the SLM say "safe" | SLM can only tighten; hard rules still apply | Built |
| 11 | Database account too strong | App connects as the database owner | Use a separate role with only the rights it needs | Future |
| 12 | Token stolen from the browser | Sign-in token is in sessionStorage | Use HttpOnly cookies with CSRF protection | Future |
| 13 | Data at rest | Neon data is readable to anyone with the database URL | Neon encrypts disks; add column encryption for real GSTINs | Future |

## Which local model, and why

| Choice | Model | Why |
|---|---|---|
| Recommended | **Qwen3.5-2B** (`ollama pull qwen3.5:2b`) | Small enough for a 16 GB laptop with no GPU, reads Hindi and Marathi, follows a JSON schema, and can read images, so bill photos stay on the laptop |
| 8 GB laptop | Qwen3.5-0.8B (`qwen3.5:0.8b`) | Faster, less accurate. Set `SLM_MODEL=qwen3.5:0.8b` |
| Optional extra | Llama Prompt Guard 2, 86M | A small classifier made only to spot injection. Set `PROMPT_GUARD_MODEL` (needs `pip install transformers torch`) |

The SLM's job is narrow: label the text (public, internal, sensitive), say whether it sees hidden instructions, and say whether an outside AI is needed. It answers in fixed JSON. It is advice; the policy file has the last word.

## Gemini: what Google's terms mean for us

Under the Gemini API terms (in effect from 23 March 2026), Google uses free-tier prompts to improve its products, and people may review them. Google says not to send sensitive or personal information to the free tier. Our key is on the free tier. That is why DHAAGA masks every identifier, never sends bill photos, and blocks when masking can't be confirmed. On the paid tier, Google doesn't train on prompts but keeps them for a limited time to check for abuse. A real deployment should use the paid tier or a model hosted inside India.

## Built vs simulated vs future

| Built and tested | Simulated (demo only) | Needed for a real deployment |
|---|---|---|
| Gateway with four decisions, fail-closed | Shared demo password for all users | Real accounts, strong passwords, 2FA for CAs and officers |
| Masking and restore of 12 identifier types | WhatsApp is a simulator on the website | Real WhatsApp Business API with its own data agreement |
| Injection screen (EN/HI/MR) | Synthetic cluster and notices | DPDP Act 2023 review: consent records, data retention, breach process |
| Role and tenant checks on every route | CA's clients set in the policy file | Client assignments stored in the database |
| Audit rows in the hash-chained ledger | Rate limit kept in memory | Shared rate limit (for example Redis) across servers |
| 32 security tests run in CI | | Least-privilege database role; HttpOnly cookies; column encryption |
| Bill photos never leave the device | | Paid Gemini tier or India-hosted model; independent security review and penetration test |

**Not wired yet:** Triage (T8–T11) and Protect jobs (T12–T13) are not built. Their AI purposes (`triage_explain`, `karigar_share`) are already in the policy, local-only, and covered by tests, so they will go through the gate when those loops are built.

## Run the local SLM on Windows (Command Prompt)

1. Install Ollama from ollama.com (Windows installer). It starts in the background.
2. Get the model (about 2 GB):
   ```
   ollama pull qwen3.5:2b
   ```
3. Check it is there:
   ```
   ollama list
   ```
4. Start DHAAGA with `start-dhaaga.bat`. Open http://127.0.0.1:8000/health. You should see `"slm": "running"`. If it says `not_running`, open Command Prompt and run `ollama serve`.

Without Ollama the app still works: AI steps are blocked and DHAAGA shows its pre-written answers, marked "AI off".

## Run the security tests

```
cd backend
.venv\Scripts\activate.bat
python -m pytest tests\test_security.py -q
```

The tests that need a database are skipped unless `TEST_DATABASE_URL` is set. GitHub CI sets it and runs all 61 tests.
