-- 04_segments.sql
-- Default rate by customer segment. For every segment we report:
--   n            : number of applicants
--   pct_portfolio: share of all applicants
--   default_rate : % with TARGET = 1 (payment difficulties)
--   lift         : default_rate / portfolio average (1.5 = 50% riskier than average)
-- All breakdowns are stacked into one long table (dimension, segment) so the
-- same query feeds both the notebook and the Power BI report.

CREATE OR REPLACE TABLE features_banded AS

SELECT *,
        CASE WHEN age_years < 25 THEN '1. <25' WHEN age_years < 35 THEN '2. 25-34'
             WHEN age_years < 45 THEN '3. 35-44' WHEN age_years < 55 THEN '4. 45-54'
             ELSE '5. 55+' END                                         AS age_band,
        CASE WHEN employed_years IS NULL THEN '0. Not employed / unknown'
             WHEN employed_years < 1 THEN '1. <1y' WHEN employed_years < 3 THEN '2. 1-3y'
             WHEN employed_years < 5 THEN '3. 3-5y' WHEN employed_years < 10 THEN '4. 5-10y'
             ELSE '5. 10y+' END                                        AS tenure_band,
        CASE WHEN payment_to_income < 0.10 THEN '1. <10%' WHEN payment_to_income < 0.20 THEN '2. 10-20%'
             WHEN payment_to_income < 0.30 THEN '3. 20-30%' WHEN payment_to_income < 0.40 THEN '4. 30-40%'
             WHEN payment_to_income IS NULL THEN '9. Missing' ELSE '5. 40%+' END AS pti_band,
        CASE WHEN credit_to_goods IS NULL THEN '9. Missing' WHEN credit_to_goods <= 1.0 THEN '1. <=1.0 (no top-up)'
             WHEN credit_to_goods <= 1.1 THEN '2. 1.0-1.1' WHEN credit_to_goods <= 1.2 THEN '3. 1.1-1.2'
             ELSE '4. >1.2' END                                        AS credit_to_goods_band,
        CASE WHEN income < 100000 THEN '1. <100k' WHEN income < 150000 THEN '2. 100-150k'
             WHEN income < 200000 THEN '3. 150-200k' WHEN income < 300000 THEN '4. 200-300k'
             ELSE '5. 300k+' END                                       AS income_band,
        CASE WHEN flag_no_bureau_history = 1 THEN '0. No bureau record'
             WHEN bureau_worst_dpd_bucket_ever IS NULL THEN '1. Bureau, no monthly history'
             WHEN bureau_worst_dpd_bucket_ever = 0 THEN '2. Never late'
             WHEN bureau_worst_dpd_bucket_ever = 1 THEN '3. Worst 1-30 DPD'
             ELSE '4. Worst 31+ DPD' END                               AS bureau_history,
        CASE WHEN inst_late_rate IS NULL THEN '0. No previous HC loan'
             WHEN inst_late_rate = 0 THEN '1. Never late'
             WHEN inst_late_rate < 0.10 THEN '2. Late <10% of payments'
             ELSE '3. Late 10%+ of payments' END                       AS prev_repayment,
        CASE WHEN prev_n_refused = 0 THEN '0' WHEN prev_n_refused = 1 THEN '1'
             WHEN prev_n_refused <= 3 THEN '2-3' ELSE '4+' END         AS prev_refusals,
        CASE WHEN ext_source_2 IS NULL THEN '9. Missing'
             WHEN ext_source_2 < 0.2 THEN '1. <0.2' WHEN ext_source_2 < 0.4 THEN '2. 0.2-0.4'
             WHEN ext_source_2 < 0.6 THEN '3. 0.4-0.6' ELSE '4. 0.6+' END AS ext_source_2_band
FROM features;

CREATE OR REPLACE TABLE segment_default_rates AS
WITH long AS (
          SELECT 'Contract type' AS dimension, contract_type AS segment, TARGET FROM features_banded
UNION ALL SELECT 'Gender', COALESCE(gender, 'Unknown'), TARGET FROM features_banded
UNION ALL SELECT 'Age band', age_band, TARGET FROM features_banded
UNION ALL SELECT 'Employment tenure', tenure_band, TARGET FROM features_banded
UNION ALL SELECT 'Income type', income_type, TARGET FROM features_banded
UNION ALL SELECT 'Education', education, TARGET FROM features_banded
UNION ALL SELECT 'Housing', housing_type, TARGET FROM features_banded
UNION ALL SELECT 'Occupation', COALESCE(occupation, 'Missing'), TARGET FROM features_banded
UNION ALL SELECT 'Region rating', CAST(region_rating AS VARCHAR), TARGET FROM features_banded
UNION ALL SELECT 'Income band', income_band, TARGET FROM features_banded
UNION ALL SELECT 'Payment-to-income', pti_band, TARGET FROM features_banded
UNION ALL SELECT 'Credit-to-goods', credit_to_goods_band, TARGET FROM features_banded
UNION ALL SELECT 'Bureau history', bureau_history, TARGET FROM features_banded
UNION ALL SELECT 'Previous HC repayment', prev_repayment, TARGET FROM features_banded
UNION ALL SELECT 'Previous refusals', prev_refusals, TARGET FROM features_banded
UNION ALL SELECT 'External score 2', ext_source_2_band, TARGET FROM features_banded
)
SELECT dimension,
       segment,
       COUNT(*)                                                             AS n,
       ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (PARTITION BY dimension), 1) AS pct_portfolio,
       ROUND(AVG(TARGET) * 100, 2)                                          AS default_rate,
       ROUND(AVG(TARGET) / (SELECT AVG(TARGET) FROM features), 2)           AS lift
FROM long
GROUP BY dimension, segment
ORDER BY dimension, segment;

-- Print the full table (about 100 rows)
SELECT * FROM segment_default_rates;
