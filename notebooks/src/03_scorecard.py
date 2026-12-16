# %% [markdown]
# # 03 · Simple credit scorecard (WoE + logistic regression) and cutoff strategy
#
# **Why this method.** Banks still use WoE-based logistic regression scorecards because every point can be explained to a credit committee and a regulator: each customer attribute adds or removes a fixed number of points. A gradient-boosting model would score a bit higher on AUC but is much harder to explain. The goal here is a transparent baseline, not a Kaggle leaderboard model.
#
# **Steps**
# 1. Split 70% train / 30% test (stratified on TARGET). All binning and fitting uses train only.
# 2. Bin every feature (quantile bins for numbers, grouped categories for text, missing = its own bin).
# 3. Replace each value with its **Weight of Evidence**: WoE = ln(%bad in bin / %good in bin). Positive WoE = riskier than average.
# 4. Keep features with **Information Value** ≥ 0.02 and drop near-duplicates (|correlation| > 0.7).
# 5. Fit logistic regression on WoE values, turn coefficients into points (600 points = odds 50:1, +20 points doubles the odds).
# 6. Evaluate with AUC / Gini / KS on the test set, then translate scores into an approval-cutoff decision.
#
# **Main assumptions and limits**
# - The data only contains **approved** loans (we never see how rejected applicants would have behaved: *reject inference* problem). Cutoff results are therefore an estimate for *this* population.
# - There are no dates, so the split is random, not out-of-time. A real validation would test on a later period.
# - Bins are not forced to be monotonic. A production scorecard would merge bins until risk moves in one direction.
# - **Gender is deliberately excluded** even though it is predictive: using it in a credit decision is discriminatory and in many markets illegal.

# %%
import duckdb, numpy as np, pandas as pd
import matplotlib.pyplot as plt
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, roc_curve

BLUE, ORANGE, GREY, INK, INK2 = "#257de0", "#f47230", "#bdbdbd", "#191919", "#666666"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": GREY, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
                     "figure.dpi": 110, "savefig.dpi": 150, "savefig.bbox": "tight"})
con = duckdb.connect("../data/home_credit.duckdb", read_only=True)
df = con.sql("SELECT * FROM features").df()

NUM = ["ext_source_1", "ext_source_2", "ext_source_3", "age_years", "employed_years", "income", "amt_credit",
       "credit_to_goods", "credit_to_income", "payment_to_income", "loan_term_months",
       "years_since_phone_change", "years_since_id_change", "n_children",
       "bureau_n_loans", "bureau_n_active", "bureau_n_loans_last_2y", "bureau_utilisation", "bureau_worst_dpd_bucket_ever",
       "prev_n_apps", "prev_n_refused", "prev_refusal_rate", "prev_months_since_last_app",
       "inst_late_rate", "inst_late30_rate", "inst_max_days_late", "inst_underpaid_rate"]
CAT = ["contract_type", "income_type", "education", "family_status", "housing_type", "occupation",
       "organization_type", "own_car", "own_realty", "region_rating"]
train, test = train_test_split(df, test_size=0.3, stratify=df.TARGET, random_state=42)
print(f"train {len(train):,} rows, test {len(test):,} rows, default rate {train.TARGET.mean():.2%} / {test.TARGET.mean():.2%}")

# %% [markdown]
# ## 1. Binning and Weight of Evidence

# %%
def make_bins(s: pd.Series, numeric: bool):
    """Return a function that maps raw values to bin labels, learned on train data."""
    if numeric:
        edges = np.unique(np.nanquantile(s.astype(float), np.linspace(0, 1, 11)))
        if len(edges) < 3:                      # almost constant column -> 2 bins
            edges = np.unique(np.r_[s.min(), s.median(), s.max()])
        inner = edges[1:-1]
        def f(x):
            x = x.astype(float)
            idx = np.searchsorted(inner, x, side="right")
            lab = np.array([f"{'-inf' if i == 0 else round(inner[i-1], 3)} – {'inf' if i == len(inner) else round(inner[i], 3)}"
                            for i in range(len(inner) + 1)], dtype=object)[idx]
            return pd.Series(np.where(np.isnan(x), "Missing", lab), index=x.index)
    else:
        share = s.fillna("Missing").astype(str).value_counts(normalize=True)
        keep = set(share[share >= 0.01].index)  # categories under 1% -> "Other"
        def f(x):
            x = x.fillna("Missing").astype(str)
            return x.where(x.isin(keep), "Other")
    return f

def woe_table(bins: pd.Series, y: pd.Series):
    t = pd.DataFrame({"bin": bins, "y": y}).groupby("bin").y.agg(n="size", bad="sum")
    t["good"] = t.n - t.bad
    pb = (t.bad + 0.5) / (t.bad.sum() + 0.5)      # +0.5 smoothing avoids log(0) in tiny bins
    pg = (t.good + 0.5) / (t.good.sum() + 0.5)
    t["bad_rate"] = t.bad / t.n
    t["woe"] = np.log(pb / pg)                     # > 0 means riskier than average
    t["iv_part"] = (pb - pg) * t.woe
    return t

binners, woes, iv = {}, {}, {}
for col in NUM + CAT:
    binners[col] = make_bins(train[col], col in NUM)
    t = woe_table(binners[col](train[col]), train.TARGET)
    woes[col], iv[col] = t, t.iv_part.sum()

iv = pd.Series(iv).sort_values(ascending=False)
iv_df = iv.rename("IV").to_frame()
iv_df["strength"] = pd.cut(iv_df.IV, [-1, 0.02, 0.1, 0.3, 10], labels=["useless (<0.02)", "weak", "medium", "strong (>0.3)"])
iv_df

# %% [markdown]
# Rule of thumb for IV: < 0.02 not useful, 0.02–0.1 weak, 0.1–0.3 medium, > 0.3 strong. The three external scores dominate; among the lender's own data, repayment history on previous loans, age and employment tenure carry the most information.

# %%
def to_woe(frame, cols):
    return pd.DataFrame({c: binners[c](frame[c]).map(woes[c].woe).fillna(0.0) for c in cols}, index=frame.index)

cand = [c for c in iv.index if iv[c] >= 0.02]
Xw = to_woe(train, cand)
corr = Xw.corr().abs()
selected = []
for c in cand:                                        # cand is sorted by IV, so the stronger twin is kept
    if all(corr.loc[c, s] <= 0.7 for s in selected):
        selected.append(c)
dropped = [c for c in cand if c not in selected]
print("selected:", selected)
print("dropped as near-duplicates:", dropped)

# %% [markdown]
# ## 2. Logistic regression on WoE features
# Features whose coefficient comes out negative or near zero are removed one at a time (see comments in the code).

# %%
# With WoE inputs every coefficient should be positive: a riskier bin (higher WoE) must raise the risk.
# A negative coefficient means the feature is being used to "correct" an overlapping feature
# (multicollinearity), which makes the points impossible to explain. Drop the worst one and refit.
removed_sign = []
while True:
    model = LogisticRegression(C=1.0, max_iter=1000).fit(to_woe(train, selected), train.TARGET)
    coefs = pd.Series(model.coef_[0], index=selected)
    if (coefs > 0.05).all():
        break
    worst = coefs.idxmin()
    removed_sign.append((worst, round(coefs[worst], 3)))
    selected.remove(worst)
print("removed for wrong/near-zero sign:", removed_sign)
print(coefs.sort_values(ascending=False).round(3).to_string())
X_tr, X_te = to_woe(train, selected), to_woe(test, selected)

# %%
def ks_stat(y, p):
    fpr, tpr, _ = roc_curve(y, p)
    return np.max(tpr - fpr)

p_tr, p_te = model.predict_proba(X_tr)[:, 1], model.predict_proba(X_te)[:, 1]
perf = pd.DataFrame({
    "AUC": [roc_auc_score(train.TARGET, p_tr), roc_auc_score(test.TARGET, p_te)],
    "Gini": [2 * roc_auc_score(train.TARGET, p_tr) - 1, 2 * roc_auc_score(test.TARGET, p_te) - 1],
    "KS": [ks_stat(train.TARGET, p_tr), ks_stat(test.TARGET, p_te)],
}, index=["train", "test"]).round(3)
perf

# %% [markdown]
# **How to read this.** AUC = probability that a randomly chosen defaulter gets a higher risk score than a randomly chosen non-defaulter (0.5 = coin flip, 1 = perfect). KS = the largest gap between the cumulative score distributions of bads and goods. For application scorecards, AUC around 0.70–0.80 and KS around 0.3–0.45 are typical. Train and test are almost equal, so the model is not overfitting.
#
# **What the model does without the external scores** (a fair question in an interview: how much comes from the lender's own data?):

# %%
own = [c for c in selected if not c.startswith("ext_source")]
m_own = LogisticRegression(max_iter=1000).fit(to_woe(train, own), train.TARGET)
auc_own = roc_auc_score(test.TARGET, m_own.predict_proba(to_woe(test, own))[:, 1])
print(f"Test AUC without external scores: {auc_own:.3f}  (with: {perf.loc['test','AUC']:.3f})")

# %% [markdown]
# ## 3. From probabilities to points

# %%
PDO, BASE, BASE_ODDS = 20, 600, 50           # 600 points = good:bad odds of 50:1; +20 points doubles the odds
B = PDO / np.log(2)
A = BASE + B * np.log(1 / BASE_ODDS)          # score = A - B * ln(odds_bad)
n = len(selected)
rows = []
for c in selected:
    for b, r in woes[c].iterrows():
        pts = -(model.coef_[0][selected.index(c)] * r.woe + model.intercept_[0] / n) * B + A / n
        rows.append({"feature": c, "bin": b, "n_train": int(r.n), "bad_rate": round(r.bad_rate, 4),
                     "woe": round(r.woe, 3), "points": round(pts)})
scorecard = pd.DataFrame(rows)
scorecard.to_csv("../powerbi/scorecard_points.csv", index=False)

def score(frame):
    logit = model.intercept_[0] + to_woe(frame, selected).values @ model.coef_[0]
    return np.round(A - B * logit)

test = test.assign(score=score(test), pd_hat=p_te)
scorecard[scorecard.feature == "ext_source_2"]

# %%
fig, ax = plt.subplots(figsize=(9, 4))
bins = np.arange(test.score.min() // 10 * 10, test.score.max() + 10, 10)
ax.hist(test.loc[test.TARGET == 0, "score"], bins=bins, density=True, color=BLUE, alpha=0.75, label="Repaid (good)")
ax.hist(test.loc[test.TARGET == 1, "score"], bins=bins, density=True, color=ORANGE, alpha=0.75, label="Defaulted (bad)")
ax.set_xlabel("Score (higher = safer)"); ax.set_ylabel("Share of customers")
ax.set_title(f"Score distribution on the test set (AUC {perf.loc['test','AUC']:.2f}, KS {perf.loc['test','KS']:.2f})", loc="left", color=INK)
ax.legend(frameon=False)
fig.savefig("../figures/04_score_distribution.png")
plt.show()

# %% [markdown]
# **Calibration check:** within each score decile, does the predicted default probability match what actually happened?

# %%
test["decile"] = pd.qcut(test.score.rank(method="first"), 10, labels=range(1, 11))
cal = test.groupby("decile", observed=True).agg(score_min=("score", "min"), score_max=("score", "max"), n=("TARGET", "size"),
                                                predicted_pct=("pd_hat", "mean"), actual_pct=("TARGET", "mean"))
cal[["predicted_pct", "actual_pct"]] *= 100
cal.round(2)

# %% [markdown]
# ## 4. Cutoff strategy: where should the lender tighten?
#
# If the lender rejects everyone below a score cutoff, how many applications are lost and how many defaults are avoided?
#
# Money assumptions (stated so they can be challenged):
# - **Loss on a defaulted loan = 45% of the credit amount** (LGD 45%, the Basel foundation-IRB value for senior unsecured exposures). Real LGD depends on collections and would come from the lender's recovery data.
# - Revenue lost on a rejected good customer is **not** modelled (no interest rate in the data), so the table shows the trade-off in volume terms: approvals lost vs. defaults and losses avoided.

# %%
LGD = 0.45
tot_bad, tot_n = test.TARGET.sum(), len(test)
tot_loss = (test.TARGET * test.amt_credit * LGD).sum()
rows = []
for pct in [0, 5, 10, 15, 20, 25, 30]:
    cut = np.percentile(test.score, pct) if pct else -np.inf
    rej = test.score < cut
    acc = ~rej
    rows.append({"reject_lowest_%": pct,
                 "score_cutoff": None if pct == 0 else int(cut),
                 "approval_rate_%": acc.mean() * 100,
                 "bad_rate_approved_%": test.loc[acc, "TARGET"].mean() * 100,
                 "bad_rate_rejected_%": test.loc[rej, "TARGET"].mean() * 100 if rej.any() else np.nan,
                 "defaults_avoided_%": test.loc[rej, "TARGET"].sum() / tot_bad * 100,
                 "goods_rejected_per_bad_avoided": ((rej & (test.TARGET == 0)).sum() / max((rej & (test.TARGET == 1)).sum(), 1)),
                 "loss_avoided_%": (test.loc[rej, "TARGET"] * test.loc[rej, "amt_credit"] * LGD).sum() / tot_loss * 100})
cutoffs = pd.DataFrame(rows).round(2)
cutoffs.to_csv("../powerbi/cutoff_scenarios.csv", index=False)
cutoffs

# %%
fig, ax = plt.subplots(figsize=(9, 4))
ax.plot(cutoffs["reject_lowest_%"], cutoffs["defaults_avoided_%"], color=ORANGE, lw=2, marker="o", ms=8)
ax.plot([0, 30], [0, 30], color=GREY, lw=1, ls="--")
ax.text(30.5, 30, "random rejection", color=INK2, fontsize=8.5, va="center")
for x, y in zip(cutoffs["reject_lowest_%"], cutoffs["defaults_avoided_%"]):
    if x in (10, 20):
        ax.annotate(f"reject {x}% → avoid {y:.0f}% of defaults", (x, y), xytext=(x + 1, y - 7), fontsize=8.5, color=INK)
ax.set_xlabel("% of applications rejected (lowest scores first)"); ax.set_ylabel("% of defaults avoided")
ax.set_title("Trade-off: approvals given up vs. defaults avoided (test set)", loc="left", color=INK)
fig.savefig("../figures/05_cutoff_tradeoff.png")
plt.show()

# %% [markdown]
# ## 5. Who sits below the cutoff? (profile of the lowest-scoring 10%)

# %%
cut10 = np.percentile(test.score, 10)
low = test.score < cut10
prof = pd.DataFrame({
    "lowest 10%": [test.loc[low, "TARGET"].mean() * 100, test.loc[low, "age_years"].median(), test.loc[low, "employed_years"].median(),
                   test.loc[low, "ext_source_2"].median(), (test.loc[low, "prev_n_refused"] >= 2).mean() * 100,
                   (test.loc[low, "inst_late_rate"] >= 0.1).mean() * 100, (test.loc[low, "credit_to_goods"] > 1.2).mean() * 100],
    "everyone else": [test.loc[~low, "TARGET"].mean() * 100, test.loc[~low, "age_years"].median(), test.loc[~low, "employed_years"].median(),
                      test.loc[~low, "ext_source_2"].median(), (test.loc[~low, "prev_n_refused"] >= 2).mean() * 100,
                      (test.loc[~low, "inst_late_rate"] >= 0.1).mean() * 100, (test.loc[~low, "credit_to_goods"] > 1.2).mean() * 100],
}, index=["default rate %", "median age", "median tenure (y)", "median ext_source_2", "% with 2+ previous refusals",
          "% late on 10%+ of past instalments", "% credit-to-goods > 1.2"]).round(2)
prof

# %% [markdown]
# ## 6. Export for Power BI

# %%
out = test[["SK_ID_CURR", "TARGET", "score", "pd_hat", "amt_credit", "contract_type", "age_years", "employed_years",
            "income_type", "education", "region_rating", "prev_n_refused", "inst_late_rate", "credit_to_goods", "ext_source_2"]].copy()
out["score_band"] = pd.cut(out.score, bins=[-np.inf, 520, 540, 560, 580, 600, np.inf],
                           labels=["<520", "520-539", "540-559", "560-579", "580-599", "600+"], right=False)
out.to_csv("../powerbi/scored_test_set.csv", index=False)
print(out.score_band.value_counts().sort_index())
