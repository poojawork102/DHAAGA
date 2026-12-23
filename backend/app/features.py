"""
features.py — turns a unit's raw GST data into the 9 numbers the model reads.

EXPLAIN THIS FILE (for Q&A):
  The fraud-vs-friction model never sees raw returns. It sees 9 "features",
  each one a red flag an experienced GST officer already looks for. Keeping
  them human-readable is what lets us show REASONS for every score.

  The same function is used for training (ml/train.py) and for live scoring
  (app/model.py), so the model always sees data in the same shape.
"""

from statistics import mean

# Order matters: the model is trained on columns in exactly this order.
FEATURES = [
    "gstr1_3b_gap",        # avg |tax declared on sales (GSTR-1) - tax paid (GSTR-3B)| / turnover
    "itc_excess_2b",       # avg share of ITC claimed that suppliers never reported (GSTR-2B)
    "late_filings",        # share of the last 12 months filed late (0..1)
    "itc04_missed",        # job-work ITC-04 filings missed in the year (0..2)
    "reg_age_months",      # how old the GST registration is
    "shared_links",        # other GSTINs sharing this unit's phone / address / bank
    "power_per_loom",      # electricity units per loom per month (real looms use power)
    "round_invoice_share", # share of invoices with round-figure amounts
    "supplier_risk",       # share of purchases from suppliers already flagged/cancelled
]

# Plain-language reason shown to the owner and the officer when a feature
# pushes the score towards "fraud". Used by app/model.py.
REASONS = {
    "gstr1_3b_gap": "Sales declared in GSTR-1 don't match tax paid in GSTR-3B",
    "itc_excess_2b": "Claims more input credit than suppliers reported in GSTR-2B",
    "late_filings": "Returns are often filed late",
    "itc04_missed": "Job-work (ITC-04) filings were missed",
    "reg_age_months": "GST registration is very new",
    "shared_links": "Shares phone, address or bank with other GSTINs",
    "power_per_loom": "Electricity use is too low for the looms declared",
    "round_invoice_share": "Many invoices are round-figure amounts",
    "supplier_risk": "Buys from suppliers that are already flagged or cancelled",
}


def compute_features(unit: dict, returns: list[dict]) -> dict:
    """
    unit:    one row of the units table (looms, reg_age_months, shared_links, ...)
    returns: that unit's monthly returns, each with
             turnover, gstr1_tax, gstr3b_tax, itc_claimed, itc_2b, late_days
    Returns a dict {feature_name: value} in FEATURES order.
    """
    if not returns:
        raise ValueError(f"No returns for unit {unit.get('unit_id')}")

    gaps, itc_excess = [], []
    for r in returns:
        turnover = max(r["turnover"], 1.0)  # avoid divide-by-zero
        gaps.append(abs(r["gstr1_tax"] - r["gstr3b_tax"]) / turnover)
        claimed = max(r["itc_claimed"], 1.0)
        itc_excess.append(max(r["itc_claimed"] - r["itc_2b"], 0) / claimed)

    looms = max(unit["looms"], 1)
    return {
        "gstr1_3b_gap": round(mean(gaps), 4),
        "itc_excess_2b": round(mean(itc_excess), 4),
        "late_filings": round(sum(1 for r in returns if r["late_days"] > 0) / len(returns), 4),
        "itc04_missed": unit["itc04_missed"],
        "reg_age_months": unit["reg_age_months"],
        "shared_links": unit["shared_links"],
        "power_per_loom": round(unit["power_kwh_month"] / looms, 2),
        "round_invoice_share": unit["round_invoice_share"],
        "supplier_risk": unit["supplier_risk"],
    }


def to_row(features: dict) -> list[float]:
    """Feature dict -> list in the exact column order the model expects."""
    return [float(features[name]) for name in FEATURES]
