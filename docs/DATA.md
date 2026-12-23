# DHAAGA data: what's real, what's synthetic, and the research gap

## Three layers of data

| Layer | Data | Real? | Used for |
|---|---|---|---|
| 1. Real labelled benchmark | UCI **Audit Data** (Hooda et al., 2018): 777 real Indian firms from the Auditor Office of India, labelled fraudulent/high-risk or not | **Real** | `ml/train_real.py`: proves the method (XGBoost + per-case reasons + strict threshold) on real Indian firm data |
| 2. Real public figures | Bhiwandi power bills (24-loom unit pays about Rs 23-25k/month), loom counts, fake-ITC totals, Rule 21A, CBIC circulars | **Real** | Calibrates the synthetic generator; law knowledge base for notice explanations |
| 3. GST-specific training | Synthetic Bhiwandi cluster (66 units) + 4,000 labelled cases | Synthetic, **calibrated to layer 2** | `ml/train.py`: the fraud-vs-friction model used in the demo |
| Bill reading (T1) | Indian GST invoice images on Hugging Face | Real-looking invoices | Testing Gemini's extraction |

## Why there's no real GST training data (the research gap)

- **Law:** Section 158 of the CGST Act keeps all particulars in returns, statements and accounts confidential.
- **Courts:** the Bombay High Court refused to release GST returns under RTI, holding that GST confidentiality prevails over the RTI Act.
- **Precedent:** the only ML study on real Indian indirect-tax fraud (Berkeley; Delhi VAT bogus-firm detection) used data shared under an agreement with the tax department, not public data.
- **Labels are one-sided:** departments only confirm the firms they inspect, so "not fraud" is rarely confirmed. DHAAGA's evidence ledger collects exactly these upheld and overturned decisions.

**Gap statement:** *There is no public, labelled dataset of GST returns for fraud-vs-friction classification, because returns are confidential by law. DHAAGA therefore validates its method on real public Indian audit data, calibrates a synthetic cluster to real Bhiwandi figures, and proposes a department pilot in which the evidence ledger produces the real labels needed to retrain.*

## To run the real-data benchmark (Windows cmd)
1. Download "Audit Data" from https://archive.ics.uci.edu/dataset/475/audit+data
2. Unzip it and copy `audit_risk.csv` to `backend\data\real\audit_risk.csv`
3. Run:
```
cd backend
python ml\train_real.py
```
4. Commit `backend\ml\model_card_real.json`. The dataset is public, but cite it: Hooda, N., Bawa, S., Rana, P. S. (2018), *Fraudulent Firm Classification: A Case Study of an External Audit*, Applied Artificial Intelligence.

## Real-data benchmark result (run 23 Dec 2026)

| Metric | Value |
|---|---|
| Firms | 776 (305 high-risk) |
| 5-fold CV AUC | 0.998 |
| Precision / recall at 0.70 | 0.987 / 0.974 |
| Wrongful flags per 100 honest firms | 0.85 |
| Top reasons | TOTAL discrepancy, Money_Value, District_Loss |

**Honest caveat.** The label `Risk` is exactly `Audit_Risk > 1`, which the auditors computed from these same raw fields (checked: 100% match). The high AUC means the model re-learns the auditors' rule. It shows our method (tabular model + plain-language reasons) runs on real Indian firm data. It does **not** show fraud detection. Labelled GST fraud data is confidential under CGST Section 158. That is the research gap, and why the live demo uses a calibrated synthetic cluster.
