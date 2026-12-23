-- DHAAGA database schema (PostgreSQL / Neon). SYNTHETIC DATA ONLY.
--
-- EXPLAIN THIS FILE (for Q&A):
--   units / monthly_returns / karigars  = the synthetic Bhiwandi cluster
--   cases      = one row per thing DHAAGA is working on (a pre-flight fix,
--                a notice, a fraud flag, a blocked unit)
--   approvals  = every HUMAN decision. A case can only move past a gate when
--                the right role approves here. Suspension needs 2 officer rows.
--   ledger     = append-only evidence log. Each row stores the hash of the
--                previous row, so editing history breaks the chain (tamper-evident).
--   model_versions = trained models stored in the DB (Vercel's disk is read-only),
--                so "overturned flags retrain the model" works on serverless.

CREATE TABLE IF NOT EXISTS users (
    user_id     TEXT PRIMARY KEY,               -- e.g. owner-a112, officer-1
    name        TEXT NOT NULL,
    role        TEXT NOT NULL CHECK (role IN ('owner', 'ca', 'officer', 'dic')),
    unit_id     TEXT                            -- set for owners only
);
ALTER TABLE users ADD COLUMN IF NOT EXISTS password_hash TEXT;   -- PBKDF2, see app/auth.py

CREATE TABLE IF NOT EXISTS units (
    unit_id             TEXT PRIMARY KEY,        -- A-112, S-202 ...
    gstin               TEXT UNIQUE NOT NULL,    -- fake: 27DEMO...
    archetype           TEXT NOT NULL,           -- hidden from the UI; used only to check the demo
    looms               INT  NOT NULL,
    karigars            INT  NOT NULL,
    free_looms          INT  NOT NULL DEFAULT 0, -- spare capacity for Karigar Link
    reg_age_months      INT  NOT NULL,
    shared_links        INT  NOT NULL,
    linked_gstins       JSONB NOT NULL DEFAULT '[]',
    power_kwh_month     INT  NOT NULL,
    round_invoice_share REAL NOT NULL,
    supplier_risk       REAL NOT NULL,
    new_buyer_share     REAL NOT NULL,
    itc04_missed        INT  NOT NULL,
    status              TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'suspended'))
);

CREATE TABLE IF NOT EXISTS monthly_returns (
    unit_id      TEXT REFERENCES units(unit_id),
    period       TEXT NOT NULL,                  -- 2026-01 ...
    turnover     BIGINT NOT NULL,
    gstr1_tax    BIGINT NOT NULL,
    gstr3b_tax   BIGINT NOT NULL,
    itc_claimed  BIGINT NOT NULL,
    itc_2b       BIGINT NOT NULL,
    late_days    INT NOT NULL DEFAULT 0,
    PRIMARY KEY (unit_id, period)
);

CREATE TABLE IF NOT EXISTS karigars (
    worker_id    TEXT PRIMARY KEY,
    unit_id      TEXT REFERENCES units(unit_id),  -- current unit
    name         TEXT NOT NULL,
    skill        TEXT NOT NULL,
    migrant      BOOLEAN NOT NULL,
    home_state   TEXT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'working' CHECK (status IN ('working', 'at_risk', 'matched', 'moved')),
    consent      BOOLEAN NOT NULL DEFAULT FALSE   -- worker opted in to Karigar Link
);

CREATE TABLE IF NOT EXISTS cases (
    case_id     SERIAL PRIMARY KEY,
    unit_id     TEXT REFERENCES units(unit_id),
    loop        TEXT NOT NULL CHECK (loop IN ('prevent', 'resolve', 'triage', 'protect')),
    task        TEXT NOT NULL,                    -- T1..T14 from the Autonomy Map
    status      TEXT NOT NULL,                    -- e.g. waiting_owner, waiting_officer_2, done
    payload     JSONB NOT NULL DEFAULT '{}',      -- AI output: mismatch, draft reply, score+reasons ...
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS approvals (
    approval_id SERIAL PRIMARY KEY,
    case_id     INT REFERENCES cases(case_id),
    user_id     TEXT REFERENCES users(user_id),
    role        TEXT NOT NULL,
    decision    TEXT NOT NULL CHECK (decision IN ('approve', 'reject', 'edit', 'override')),
    note        TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (case_id, user_id)                     -- the same officer can't turn both keys
);

CREATE TABLE IF NOT EXISTS ledger (
    entry_id    SERIAL PRIMARY KEY,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    actor       TEXT NOT NULL,                    -- 'ai:<agent>' or a user_id
    case_id     INT,
    action      TEXT NOT NULL,
    detail      JSONB NOT NULL DEFAULT '{}',
    prev_hash   TEXT NOT NULL,
    hash        TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS model_versions (
    version     TEXT PRIMARY KEY,                 -- v1, v2 ...
    model_json  TEXT NOT NULL,
    card        JSONB NOT NULL,
    active      BOOLEAN NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- KPIs shown live in the Round 2 demo
CREATE OR REPLACE VIEW kpis AS
SELECT
    (SELECT count(*) FROM cases WHERE loop = 'prevent' AND status = 'done')            AS fixed_before_filing,
    (SELECT count(*) FROM cases WHERE loop = 'resolve')                                AS notices,
    (SELECT count(*) FROM units WHERE status = 'suspended')                            AS units_suspended,
    (SELECT count(*) FROM approvals WHERE decision = 'override')                       AS officer_overrides,
    (SELECT count(*) FROM karigars WHERE status = 'at_risk')                           AS karigars_at_risk,
    (SELECT count(*) FROM karigars WHERE status IN ('matched', 'moved'))               AS karigars_protected;
