# %% [markdown]
# # 02 · Which customers default most? Segment and vintage analysis
#
# Default rate = share of applicants with `TARGET = 1`. Portfolio average = **8.07%**.
# **Lift** = segment default rate / portfolio average (1.5 means 50% riskier than average).
#
# Everything here is **correlation, not causation**: e.g. "young applicants default more" does not mean age causes default; age travels with income stability, tenure, family situation and so on.

# %%
import duckdb, pandas as pd, numpy as np
import matplotlib.pyplot as plt
con = duckdb.connect("../data/home_credit.duckdb", read_only=True)
q = lambda sql: con.sql(sql).df()

BLUE, ORANGE, GREY, INK, INK2 = "#257de0", "#f47230", "#bdbdbd", "#191919", "#666666"
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": GREY, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
                     "figure.dpi": 110, "savefig.dpi": 150, "savefig.bbox": "tight"})
AVG = q("SELECT AVG(TARGET)*100 AS r FROM features").r[0]
seg = q("SELECT * FROM segment_default_rates")
print(f"Portfolio default rate: {AVG:.2f}%")

# %% [markdown]
# ## 1. Default rate by segment
# Bars in orange are at least 25% riskier than average (lift ≥ 1.25). Segments with fewer than 100 applicants are hidden (too small to trust).

# %%
dims = ["External score 2", "Previous refusals", "Previous HC repayment", "Employment tenure",
        "Age band", "Credit-to-goods", "Region rating", "Payment-to-income"]
fig, axes = plt.subplots(4, 2, figsize=(12, 13))
for ax, d in zip(axes.flat, dims):
    s = seg[(seg.dimension == d) & (seg.n >= 100)].sort_values("segment", ascending=False)
    colors = [ORANGE if l >= 1.25 else BLUE for l in s.lift]
    ax.barh(s.segment, s.default_rate, color=colors, height=0.6)
    ax.axvline(AVG, color=INK2, lw=1, ls="--")
    for y, (v, n) in enumerate(zip(s.default_rate, s.pct_portfolio)):
        ax.text(v + 0.3, y, f"{v:.1f}%  ({n:.0f}% of apps)", va="center", fontsize=8.5, color=INK)
    ax.set_title(d, loc="left", fontsize=11, color=INK)
    ax.set_xlim(0, max(s.default_rate) * 1.55)
    ax.set_xlabel("Default rate (%)")
fig.suptitle(f"Default rate by segment (dashed line = portfolio average {AVG:.1f}%)", x=0.01, ha="left", fontsize=13, color=INK)
fig.tight_layout()
fig.savefig("../figures/01_default_rate_by_segment.png")
plt.show()

# %% [markdown]
# ## 2. Combining two risk drivers: age × employment tenure
# Single dimensions overlap (young people also tend to have short tenure). A two-way table shows where risk concentrates.

# %%
ct = q("""
SELECT age_band, tenure_band, COUNT(*) n, AVG(TARGET)*100 dr
FROM features_banded GROUP BY ALL
""")
piv = ct.pivot(index="age_band", columns="tenure_band", values="dr").sort_index(ascending=False)
npiv = ct.pivot(index="age_band", columns="tenure_band", values="n").reindex(index=piv.index)
fig, ax = plt.subplots(figsize=(10, 4.2))
im = ax.imshow(piv.values, cmap="Blues", aspect="auto", vmin=0, vmax=16)
ax.set_xticks(range(piv.shape[1]), [c[3:] for c in piv.columns], rotation=0)
ax.set_yticks(range(piv.shape[0]), [r[3:] for r in piv.index])
for i in range(piv.shape[0]):
    for j in range(piv.shape[1]):
        v, n = piv.values[i, j], npiv.values[i, j]
        if not np.isnan(v):
            ax.text(j, i, f"{v:.1f}%\nn={n:,.0f}", ha="center", va="center", fontsize=8,
                    color="white" if v > 10 else INK)
ax.set_xlabel("Employment tenure"); ax.set_ylabel("Age")
ax.set_title("Default rate by age and employment tenure", loc="left", color=INK)
fig.colorbar(im, ax=ax, label="Default rate (%)")
fig.savefig("../figures/02_age_x_tenure.png")
plt.show()

# %%
q("""
SELECT CASE WHEN age_years < 35 AND employed_years < 3 THEN 'Under 35 and <3y tenure' ELSE 'Everyone else' END AS grp,
       COUNT(*) n, ROUND(COUNT(*)*100.0/SUM(COUNT(*)) OVER (),1) pct_apps,
       ROUND(AVG(TARGET)*100,2) default_rate,
       ROUND(SUM(TARGET)*100.0/SUM(SUM(TARGET)) OVER (),1) pct_of_all_defaults
FROM features GROUP BY 1
""")

# %% [markdown]
# ## 3. Vintage-style view on previous Home Credit loans (`sql/05_vintage.sql`)
# Cumulative % of loans that were 30+ days late at least once, by month on book. Only approved loans with a term of 18+ instalments are used, so the curve up to month 12 is not distorted by loans ending (final instalments behave differently).
#
# **Limitation:** the data has no calendar dates. A cohort here = "loans approved N years before the customer's current application", which is a *relative* timeline per customer. The product mix also shifts between cohorts (older cohorts have more consumer/point-of-sale loans with shorter terms), so the gap between cohorts can come from policy changes, product mix, or which customers came back to apply again. It should be read as a trend to investigate, not proof that underwriting improved.

# %%
v = q("SELECT * FROM vintage_curves ORDER BY cohort_years_before, mob")
cohorts = sorted(v.cohort_years_before.unique())
ramp = ["#84b9f3", "#519ced", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]   # light = recent, dark = old
fig, ax = plt.subplots(figsize=(9, 4.5))
for c, col in zip(cohorts, ramp):
    d = v[v.cohort_years_before == c]
    ax.plot(d.mob, d.cum_bad_rate_pct, color=col, lw=2)
    y_end = d.cum_bad_rate_pct.iloc[-1]
    ax.text(12.2, y_end + {1: -0.05, 2: 0.05}.get(c, 0), f"{c}y before", va="center", fontsize=8.5, color=INK)
ax.set_xlabel("Month on book (instalment number)"); ax.set_ylabel("Cum. % of loans ever 30+ DPD")
ax.set_xlim(1, 13.5); ax.set_xticks(range(1, 13))
ax.set_title("Previous loans: 30+ DPD rate by month on book and cohort", loc="left", color=INK)
fig.savefig("../figures/03_vintage_curves.png")
plt.show()

# %%
q("""PIVOT (SELECT cohort_years_before, 'MOB_' || lpad(mob::VARCHAR, 2, '0') AS mob, cum_bad_rate_pct FROM vintage_curves WHERE mob IN (3, 6, 12))
ON mob USING FIRST(cum_bad_rate_pct) ORDER BY cohort_years_before""")

# %% [markdown]
# ## 4. Key findings (numbers from the tables above)
# 1. **External credit score is the strongest single signal.** Applicants with `EXT_SOURCE_2` < 0.2 (9% of applications) default at **18.8%**, 2.3× the average; those above 0.6 (42%) default at 4.6%.
# 2. **Past behaviour at Home Credit matters.** Clients refused 4+ times before default at **13.3%** (1.65×); clients who paid 10%+ of previous instalments late default at **10.9%** vs 6.8% for clients who were never late.
# 3. **Young, short-tenure applicants are the riskiest demographic group.** Under-35s with less than 3 years in their job are **13.1%** of applications, default at **12.4%**, and account for **20.2%** of all defaults.
# 4. **Loans that finance more than the goods price** (credit-to-goods > 1.2, 21% of applications) default at **11.7%** vs 6.8% when the loan is at or below the goods price.
# 5. **Payment-to-income is surprisingly flat** (7.3%–8.8% across bands). A likely reason is that the lender already caps loan size by income, so the riskiest high-burden applications never reached this dataset (selection effect). It is a reminder that this data only contains *approved* applications.
# 6. **Region rating 3 (worst)** defaults at 11.4% vs 4.8% in rating 1.
