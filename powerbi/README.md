# Power BI dashboard: build guide

> Step-by-step guide in Vietnamese with explained DAX and check values: [HUONG_DAN_POWERBI.md](HUONG_DAN_POWERBI.md). The page plan there (3 pages + optional vintage appendix) supersedes the 4-page outline below.

The dashboard is built in Power BI Desktop from the CSV files in this folder (all produced by the SQL and notebooks).

| File | Grain | Used for |
|---|---|---|
| `segment_default_rates.csv` | one row per (dimension, segment) | Page 1 risk-by-segment visuals |
| `scored_test_set.csv` | one row per test-set applicant (92,254) | Page 2 score bands and slicers |
| `cutoff_scenarios.csv` | one row per cutoff option | Page 3 cutoff trade-off |
| `vintage_curves.csv` | one row per (cohort, month on book) | Page 4 vintage curves |
| `scorecard_points.csv` | one row per (feature, bin) | Appendix: the scorecard itself |

## Pages

**1. Portfolio risk overview**
- KPI cards: Applications, Default rate, Defaults (from `scored_test_set` or the full-portfolio numbers in the report).
- Slicer: `dimension` (single select).
- Clustered bar: `segment` on axis, `default_rate` as value, sorted by segment. Add a constant line at 8.07 (portfolio average) via Analytics pane.
- Conditional formatting on bar colour: `lift` ≥ 1.25 → orange.
- Table: segment, n, pct_portfolio, default_rate, lift.

**2. Score bands**
- Column chart: `score_band` × [Default rate].
- Column chart: `score_band` × [Applicants].
- Slicers: contract_type, region_rating, income_type, education.

**3. Cutoff strategy (the business decision)**
- Line chart: `reject_lowest_%` (x) vs `defaults_avoided_%` and `reject_lowest_%` (diagonal = random rejection).
- Table of all columns in `cutoff_scenarios.csv`.
- What-if parameter `Cutoff` (500–620, step 5) + measures below to show approval rate and bad rate for any score.

**4. Vintage (previous loans)**
- Line chart: `mob` (x), `cum_bad_rate_pct` (y), legend `cohort_years_before`.
- Text box with the limitation: cohorts are relative to each customer's application date, not calendar months.

## DAX measures (on `scored_test_set`)

```DAX
Applicants = COUNTROWS ( scored_test_set )
Defaults = SUM ( scored_test_set[TARGET] )
Default rate = DIVIDE ( [Defaults], [Applicants] )

-- What-if: create a parameter "Cutoff" (Modeling > New parameter), which gives Cutoff[Cutoff Value]
Approved = CALCULATE ( [Applicants], scored_test_set[score] >= SELECTEDVALUE ( Cutoff[Cutoff Value] ) )
Approval rate = DIVIDE ( [Approved], [Applicants] )
Bad rate approved =
    DIVIDE (
        CALCULATE ( [Defaults], scored_test_set[score] >= SELECTEDVALUE ( Cutoff[Cutoff Value] ) ),
        [Approved]
    )
Defaults avoided % =
    DIVIDE (
        CALCULATE ( [Defaults], scored_test_set[score] < SELECTEDVALUE ( Cutoff[Cutoff Value] ) ),
        [Defaults]
    )
Expected loss avoided (LGD 45%) =
    0.45 * CALCULATE (
        SUMX ( scored_test_set, scored_test_set[TARGET] * scored_test_set[amt_credit] ),
        scored_test_set[score] < SELECTEDVALUE ( Cutoff[Cutoff Value] )
    )
```

Sort `score_band` by a helper column (e.g. `band_order = SWITCH(score_band, "<520",1,"520-539",2,"540-559",3,"560-579",4,"580-599",5,"600+",6)`) so bands appear in order.
