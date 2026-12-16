-- 05_vintage.sql
-- Vintage-style analysis on PREVIOUS Home Credit loans.
--
-- Why previous loans: application_train has no calendar dates and no repayment
-- history after approval. previous_application + installments do: for each
-- earlier loan we know when it was approved (DAYS_DECISION) and how every
-- instalment was paid.
--
-- Important limitation: all DAYS_* are relative to each customer's *current*
-- application date, which differs per customer. So a "cohort" here means
-- "loans approved N years before the customer applied again", not a calendar
-- vintage like "Q1-2016". Read the curves as relative trends only.
--
-- Definitions
--   cohort       : years between previous loan decision and current application (1y, 2y, ...)
--   MOB          : month on book = instalment number (1 = first scheduled payment)
--   bad (30+ DPD): an instalment paid more than 30 days after its due date
--   metric       : cumulative % of loans that have been 30+ DPD at least once by MOB k

CREATE OR REPLACE TABLE vintage_curves AS
WITH loans AS (   -- approved loans with at least 18 scheduled instalments, decided 1-7 years before
    SELECT SK_ID_PREV,
           CAST(FLOOR(-DAYS_DECISION / 365.25) AS INT) AS years_before_application,
           NAME_CONTRACT_TYPE
    FROM previous_application
    WHERE NAME_CONTRACT_STATUS = 'Approved'
      AND CNT_PAYMENT >= 18                -- term well beyond MOB 12, so the last-instalment effect does not distort the curve
      AND -DAYS_DECISION >= 365.25         -- at least 12 months could be observed
      AND -DAYS_DECISION <  365.25 * 7
),
first_bad AS (    -- first instalment number at which the loan was 30+ days late
    SELECT i.SK_ID_PREV,
           MIN(i.NUM_INSTALMENT_NUMBER) AS first_bad_mob
    FROM installments i
    WHERE i.DAYS_ENTRY_PAYMENT - i.DAYS_INSTALMENT > 30
      AND i.NUM_INSTALMENT_VERSION > 0     -- version 0 = credit-card style rows, skip
    GROUP BY i.SK_ID_PREV
),
observed AS (     -- keep only loans that actually have instalment records
    SELECT DISTINCT SK_ID_PREV FROM installments
),
mob AS (SELECT range AS mob FROM range(1, 13))
SELECT l.years_before_application        AS cohort_years_before,
       m.mob,
       COUNT(*)                          AS n_loans,
       ROUND(AVG(CASE WHEN fb.first_bad_mob <= m.mob THEN 1.0 ELSE 0 END) * 100, 2) AS cum_bad_rate_pct
FROM loans l
JOIN observed o USING (SK_ID_PREV)
LEFT JOIN first_bad fb USING (SK_ID_PREV)
CROSS JOIN mob m
GROUP BY ALL
ORDER BY cohort_years_before, mob;

-- Compact view: MOB 3, 6, 12 by cohort
PIVOT (SELECT cohort_years_before, 'MOB_' || mob AS mob, cum_bad_rate_pct FROM vintage_curves WHERE mob IN (3, 6, 12))
ON mob USING FIRST(cum_bad_rate_pct)
ORDER BY cohort_years_before;

SELECT cohort_years_before, MAX(n_loans) AS n_loans FROM vintage_curves GROUP BY ALL ORDER BY 1;
