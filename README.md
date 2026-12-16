# Credit Risk Analysis: Home Credit Default Risk

**Business question:** which customer groups carry the highest default risk, and where should a consumer lender tighten its approval rules?

Analysis of **307,511 real loan applications** (Home Credit, Kaggle) with their credit-bureau records and previous loans: SQL feature engineering in DuckDB, segment and vintage analysis, a points-based scorecard, and a cutoff strategy that turns the model into an approval decision.

> 📄 **Short report for non-specialists:** [reports/credit_risk_summary.md](reports/credit_risk_summary.md)

## Key results

- Portfolio default rate **8.07%**. Riskiest groups: lowest external-score band **18.8%** (2.3× average), 4+ previous refusals **13.3%**, loans above 1.2× the goods price **11.7%**.
- Under-35s with < 3 years in their job are **13% of applicants but 20% of all defaults**.
- Scorecard (18 explainable features, WoE + logistic regression): **test AUC 0.75, Gini 0.50, KS 0.37**, well calibrated across score deciles.
- **Cutoff strategy:** rejecting the lowest-scoring 10% lowers the approved-book default rate from **8.1% to 6.1%**, avoids **31% of defaults** and an estimated **27% of credit losses** (LGD 45% assumption).

![Default rate by segment](figures/01_default_rate_by_segment.png)
![Cutoff trade-off](figures/05_cutoff_tradeoff.png)

## Project structure

```
sql/
  01_load.sql            load raw CSVs into DuckDB
  02_data_quality.sql    uniqueness, placeholders (DAYS_EMPLOYED = 365243), missing values, join coverage
  03_features.sql        one row per applicant: cleaned fields + bureau, previous-loan and repayment aggregates
  04_segments.sql        default rate / lift by 16 customer dimensions
  05_vintage.sql         30+ DPD curves by month on book for previous loans
notebooks/
  01_data_quality.ipynb  data checks and cleaning decisions
  02_segments.ipynb      segment analysis, age × tenure, vintage curves, findings
  03_scorecard.ipynb     WoE/IV, logistic regression, AUC/KS, points, calibration, cutoff strategy
  src/                   plain-text sources of the notebooks
powerbi/                 CSV exports + dashboard build guide with DAX
reports/                 1–2 page summary for business readers
figures/                 charts used in README and report
scripts/                 SQL runner and notebook builder
```

## How to reproduce

1. Download the data from [Kaggle: Home Credit Default Risk](https://www.kaggle.com/competitions/home-credit-default-risk/data) (accept the competition rules first) and put the CSVs in `data/raw/`.
2. `pip install -r requirements.txt`
3. From the repo root:
   ```
   python scripts/run_sql.py sql/01_load.sql
   python scripts/run_sql.py sql/02_data_quality.sql
   python scripts/run_sql.py sql/03_features.sql
   python scripts/run_sql.py sql/04_segments.sql
   python scripts/run_sql.py sql/05_vintage.sql
   ```
4. Run the notebooks in `notebooks/` in order (`jupyter lab`).

## Methods and why

| Step | Method | Why this one |
|---|---|---|
| Storage & transformation | DuckDB SQL | Runs SQL on a laptop with no server; syntax close to BigQuery |
| Segment risk | Default rate and lift by band | Easy for business readers; shows where risk concentrates |
| Vintage | Cumulative 30+ DPD by month on book | Standard way banks compare loan cohorts over time |
| Scorecard | WoE binning + logistic regression | Every point is explainable to a credit committee; handles missing values as their own bin |
| Evaluation | AUC, Gini, KS, decile calibration | Industry-standard scorecard metrics |
| Decision | Cutoff scenarios with loss estimate | Turns model output into an approval-rate vs. risk trade-off |

## Limitations

- The data contains only **approved** loans, so cutoff effects on future applicants are estimates (no reject inference).
- There are **no calendar dates**: train/test split is random (not out-of-time), and vintage cohorts are relative to each customer's application date.
- No interest-rate or profit data, so cutoff options are compared on volume and expected loss only. LGD 45% is an assumption.
- Results describe **correlation, not causation**.
- Gender was excluded from the scorecard on fairness grounds even though it is predictive.

Data: Home Credit Group via Kaggle, used under the competition's terms for non-commercial analysis.
