"""Cards over time against the design doc's change log.

Writes outputs/timeline_monthly.csv and prints before/after comparisons for each change inside the data window.
"""
import pandas as pd
from scipy.stats import chi2_contingency, spearmanr

CHANGES = [("2023-09-12", "v1.0: echo model with rules R1-R3"),
           ("2024-02-08", "v2.0: routing moved to shared classifier"),
           ("2024-11-20", "v2.1: rejection reason required"),
           ("2025-06-02", "v2.2 / model v1.3: EF linker accepts ranges and decimals"),
           ("2026-10-14", "v2.3: monitoring + feedback contract (no_action on expiry)")]

A = pd.read_csv("data/derived/analysis.csv").merge(
    pd.read_csv("data/raw/recommendations.csv", parse_dates=["doc_date", "recommendation_date"])[["doc_id", "doc_date", "recommendation_date"]], on="doc_id")
lo, hi = A.recommendation_date.min(), A.recommendation_date.max()
print("data window (recommendation dates):", lo.date(), "to", hi.date(), "| document dates from", A.doc_date.min().date())
for d, c in CHANGES:
    print(f"  {d}  {'INSIDE' if lo <= pd.Timestamp(d) <= hi else 'before window' if pd.Timestamp(d) < lo else 'after'}  {c}")

A["month"] = A.recommendation_date.dt.to_period("M").astype(str)
g = A.groupby("month")
M = pd.DataFrame({
    "cards": g.size(),
    "accepted": g.apply(lambda x: (x.provider_action == "Accepted").sum()),
    "rejected": g.apply(lambda x: (x.provider_action == "Rejected").sum()),
    "no_action": g.apply(lambda x: (x.provider_action == "No action").sum()),
    "justified": g.apply(lambda x: x.primary_cause.str.startswith("5").sum()),
    "wrong_patient": g.apply(lambda x: x.wrong_patient.sum()),
    "not_echo": g.apply(lambda x: x.primary_cause.str.startswith("2").sum()),
    "decimal_ef": g.apply(lambda x: (x.R1_spurious_reason == "decimal_ef_units_bug").sum()),
    "range_low_end": g.apply(lambda x: (x.R1_spurious_reason == "range_low_end").sum()),
}).reset_index()
M["acceptance_among_acted"] = (M.accepted / (M.accepted + M.rejected)).round(3)
M["no_action_share"] = (M.no_action / M.cards).round(3)
M["justified_share"] = (M.justified / M.cards).round(3)
M.to_csv("outputs/timeline_monthly.csv", index=False)
print(M.to_string(index=False))

# trend over the window (month index), Spearman
idx = range(len(M))
for col in ["acceptance_among_acted", "no_action_share", "justified_share"]:
    rho, p = spearmanr(list(idx), M[col])
    print(f"trend {col}: rho={rho:.2f} p={p:.2f}")

# the one change inside the window: v2.3 (2026-10-14)
cut = pd.Timestamp("2026-10-14")
b, a = A[A.recommendation_date < cut], A[A.recommendation_date >= cut]
tab = [[(x.provider_action == k).sum() for k in ("Accepted", "Rejected", "No action")] for x in (b, a)]
chi, p, _, _ = chi2_contingency(tab)
print("v2.3 before/after (acc, rej, no action):", tab, f"chi2 p={p:.2f}")
print("before: no-action", round(tab[0][2] / sum(tab[0]), 3), "acceptance", round(tab[0][0] / (tab[0][0] + tab[0][1]), 3))
print("after:  no-action", round(tab[1][2] / sum(tab[1]), 3), "acceptance", round(tab[1][0] / (tab[1][0] + tab[1][1]), 3))
# first 6 months vs last 6 months
first, last = M.month.iloc[:6].tolist(), M.month.iloc[-6:].tolist()
f, l = A[A.month.isin(first)], A[A.month.isin(last)]
tab2 = [[(x.provider_action == k).sum() for k in ("Accepted", "Rejected", "No action")] for x in (f, l)]
print("first 6 vs last 6 months:", tab2, f"chi2 p={chi2_contingency(tab2)[1]:.2f}")
