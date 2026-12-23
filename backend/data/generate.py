"""
generate.py — builds the SYNTHETIC data DHAAGA runs on. No real taxpayer data.

EXPLAIN THIS FILE (for Q&A):
  Real GST returns are confidential, so the prototype runs on a made-up cluster
  that behaves like Bhiwandi. Every unit is one of five "archetypes":

    clean     honest unit, files on time, returns match
    friction  honest unit with paperwork problems (late, missed ITC-04,
              one bad month) -> the people DHAAGA protects
    shell     fake-invoice firm: big ITC gaps, shared phone/bank, no power use
    hidden    smarter shell: returns look tidy, but no power use + shared links
    novel     a NEW fraud pattern the model has never seen (used in the
              Round 2 failure autopsy: it fools the model, a human catches it)

  Two outputs:
    cluster.json   the demo cluster (60 honest units + 6 shells, fixed seed)
    training.csv   4,000 historical cases with a fraud label, to train the model

Run:  python backend/data/generate.py
"""

import csv
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.features import FEATURES, compute_features  # noqa: E402

OUT = Path(__file__).resolve().parent

FIRST = ["Ramesh", "Suresh", "Anil", "Mohammed", "Imran", "Sanjay", "Ravi", "Arif", "Deepak", "Salim",
         "Vinod", "Rajesh", "Iqbal", "Ganesh", "Ashok", "Farhan", "Manoj", "Javed", "Sunil", "Rahul"]
LAST = ["Ansari", "Shaikh", "Yadav", "Momin", "Patil", "Khan", "Gupta", "Pawar", "Siddiqui", "Jadhav"]
HOME_STATES = ["Maharashtra", "Uttar Pradesh", "Bihar", "Telangana", "Jharkhand"]
SKILLS = ["weaver", "weaver", "weaver", "jobber", "helper"]


def gstin(code: str) -> str:
    """Clearly fake GSTIN: state 27 (Maharashtra) + 'DEMO' PAN so nobody mistakes it for real."""
    digits = "".join(ch for ch in code if ch.isdigit()).zfill(4)[-4:]
    return f"27DEMO{code[0]}{digits}A1ZX"


def make_unit(rng: random.Random, unit_id: str, archetype: str) -> dict:
    """One unit's profile. Numbers are tuned so archetypes overlap a little (real life is messy)."""
    if archetype in ("clean", "friction"):
        looms = rng.randint(12, 48)
        unit = dict(
            looms=looms,
            karigars=max(4, int(looms * rng.uniform(0.6, 0.9))),
            reg_age_months=rng.randint(24, 180),
            shared_links=rng.choice([0, 0, 0, 0, 1]),
            power_kwh_month=looms * rng.uniform(180, 300),  # calibrated: 24-loom unit pays ~Rs 23-25k/month
            round_invoice_share=round(rng.uniform(0.02, 0.15), 3),
            supplier_risk=round(rng.uniform(0.0, 0.08), 3),
            itc04_missed=0 if archetype == "clean" else rng.choice([0, 1, 1, 2]),
            free_looms=rng.choice([0, 0, 1, 2, 3, 4]),
        )
        if archetype == "friction":
            # Real life is messy: family units share an address, some share one
            # electricity meter, some registered recently. These honest units
            # LOOK a bit like shells, which is exactly why a human must lead.
            if rng.random() < 0.25:
                unit["shared_links"] = rng.randint(1, 2)
            if rng.random() < 0.2:
                unit["power_kwh_month"] = looms * rng.uniform(90, 160)
            if rng.random() < 0.15:
                unit["reg_age_months"] = rng.randint(6, 20)
            if rng.random() < 0.2:  # one of their suppliers got cancelled
                unit["supplier_risk"] = round(rng.uniform(0.1, 0.3), 3)
    elif archetype == "shell":
        looms = rng.randint(8, 30)  # declared looms that don't really run
        unit = dict(
            looms=looms, karigars=rng.randint(0, 3),
            reg_age_months=rng.randint(2, 18),
            shared_links=rng.randint(2, 7),
            power_kwh_month=looms * rng.uniform(5, 60),
            round_invoice_share=round(rng.uniform(0.35, 0.8), 3),
            supplier_risk=round(rng.uniform(0.2, 0.6), 3),
            itc04_missed=rng.choice([0, 1, 2]), free_looms=0,
        )
        if rng.random() < 0.25:  # careful shells hide some signals
            unit["shared_links"] = rng.randint(0, 2)
            unit["power_kwh_month"] = looms * rng.uniform(60, 140)
            unit["careful"] = True
    elif archetype == "hidden":
        looms = rng.randint(10, 30)
        unit = dict(
            looms=looms, karigars=rng.randint(0, 4),
            reg_age_months=rng.randint(6, 30),
            shared_links=rng.randint(1, 4),
            power_kwh_month=looms * rng.uniform(30, 120),
            round_invoice_share=round(rng.uniform(0.1, 0.3), 3),
            supplier_risk=round(rng.uniform(0.05, 0.25), 3),
            itc04_missed=0, free_looms=0,
        )
    elif archetype == "novel":
        # New pattern: a real-looking unit that splits fake invoices across many
        # brand-new buyers. Everything the model checks looks normal.
        looms = rng.randint(14, 26)
        unit = dict(
            looms=looms, karigars=int(looms * 0.6),
            reg_age_months=rng.randint(30, 60),
            shared_links=0,
            power_kwh_month=looms * rng.uniform(170, 260),
            round_invoice_share=round(rng.uniform(0.08, 0.15), 3),
            supplier_risk=round(rng.uniform(0.02, 0.06), 3),
            itc04_missed=1, free_looms=0,
            new_buyer_share=round(rng.uniform(0.7, 0.9), 2),  # the signal the model doesn't have yet
        )
    else:
        raise ValueError(archetype)

    unit.setdefault("new_buyer_share", round(rng.uniform(0.02, 0.15), 2))
    unit.update(unit_id=unit_id, archetype=archetype, gstin=gstin(unit_id),
                power_kwh_month=round(unit["power_kwh_month"]),
                is_fraud=archetype in ("shell", "hidden", "novel"))
    return unit


def make_returns(rng: random.Random, unit: dict, months: int = 12) -> list[dict]:
    """Twelve monthly returns. Tax rate on fabric job work is taken as 5%."""
    a = unit["archetype"]
    rows = []
    for m in range(months):
        turnover = unit["looms"] * rng.uniform(18000, 32000)
        tax = turnover * 0.05
        gstr1, gstr3b = tax, tax
        itc_claimed = tax * rng.uniform(0.55, 0.8)
        itc_2b = itc_claimed * rng.uniform(0.97, 1.0)
        late = 0

        if a == "friction":
            if rng.random() < 0.3:
                late = rng.randint(3, 25)
            if rng.random() < 0.2:             # one messy month: a bill entered twice, etc.
                gstr3b = tax * rng.uniform(0.7, 0.9)
                itc_2b = itc_claimed * rng.uniform(0.75, 0.92)
        elif a == "shell":
            itc_claimed = tax * rng.uniform(0.9, 1.4)
            careful = unit.get("careful")
            itc_2b = itc_claimed * (rng.uniform(0.7, 0.92) if careful else rng.uniform(0.2, 0.6))
            gstr3b = tax * (rng.uniform(0.75, 0.95) if careful else rng.uniform(0.3, 0.7))
            late = rng.choice([0, 0, 5, 12])
        elif a == "hidden":
            itc_2b = itc_claimed * rng.uniform(0.85, 0.97)
        elif a == "novel":
            if rng.random() < 0.15:
                late = rng.randint(2, 8)

        rows.append(dict(
            unit_id=unit["unit_id"], period=f"2026-{m + 1:02d}",
            turnover=round(turnover), gstr1_tax=round(gstr1), gstr3b_tax=round(gstr3b),
            itc_claimed=round(itc_claimed), itc_2b=round(itc_2b), late_days=late,
        ))
    return rows


def make_workers(rng: random.Random, unit: dict) -> list[dict]:
    return [dict(
        worker_id=f"{unit['unit_id']}-K{i + 1:02d}", unit_id=unit["unit_id"],
        name=f"{rng.choice(FIRST)} {rng.choice(LAST)}",
        skill=rng.choice(SKILLS), migrant=rng.random() < 0.55,
        home_state=rng.choice(HOME_STATES), status="working",
    ) for i in range(unit["karigars"])]


def build_cluster(seed: int = 112) -> dict:
    """The fixed demo cluster. A-112 (honest, messy) and S-202 (shell) are the demo's main characters."""
    rng = random.Random(seed)
    units = []
    for i in range(101, 161):
        arche = "friction" if i % 3 == 0 or i == 112 else "clean"
        units.append(make_unit(rng, f"A-{i}", arche))
    for i, arche in zip(range(201, 207), ["shell", "shell", "shell", "shell", "hidden", "novel"]):
        units.append(make_unit(rng, f"S-{i}", arche))

    # Make A-112 match the deck exactly: 24 looms, 18 karigars, missed one ITC-04.
    a112 = next(u for u in units if u["unit_id"] == "A-112")
    a112.update(looms=24, karigars=18, itc04_missed=1, power_kwh_month=24 * 230, free_looms=0)
    # Shells share phones/banks with each other (Cluster Radar finds this ring).
    ring = ["S-201", "S-202", "S-203", "S-204"]
    for u in units:
        u["linked_gstins"] = [gstin(o) for o in ring if o != u["unit_id"]] if u["unit_id"] in ring else []

    returns = [r for u in units for r in make_returns(rng, u)]
    workers = [w for u in units for w in make_workers(rng, u)]
    return {"generated_with_seed": seed, "note": "SYNTHETIC DATA - not real taxpayers",
            "units": units, "returns": returns, "workers": workers}


def build_training(n: int = 4000, seed: int = 7) -> list[dict]:
    """Historical cases with labels. 'novel' is deliberately NOT included."""
    rng = random.Random(seed)
    mix = [("clean", 0.45), ("friction", 0.37), ("shell", 0.12), ("hidden", 0.06)]
    rows = []
    for i in range(n):
        arche = rng.choices([m[0] for m in mix], weights=[m[1] for m in mix])[0]
        u = make_unit(rng, f"T-{i:04d}", arche)
        feats = compute_features(u, make_returns(rng, u))
        label = int(u["is_fraud"])
        if rng.random() < 0.02:  # past decisions are imperfect: ~2% of old labels are wrong
            label = 1 - label
        rows.append({**feats, "archetype": arche, "is_fraud": label})
    return rows


if __name__ == "__main__":
    cluster = build_cluster()
    (OUT / "cluster.json").write_text(json.dumps(cluster, indent=1))
    train = build_training()
    with open(OUT / "training.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FEATURES + ["archetype", "is_fraud"])
        w.writeheader()
        w.writerows(train)
    print(f"cluster.json: {len(cluster['units'])} units, {len(cluster['returns'])} returns, "
          f"{len(cluster['workers'])} karigars")
    print(f"training.csv: {len(train)} cases, {sum(r['is_fraud'] for r in train)} fraud")
