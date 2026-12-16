-- 03_features.sql
-- Build one row per applicant (SK_ID_CURR) with cleaned application fields
-- plus aggregated history from the credit bureau, previous Home Credit
-- applications and their instalment payments.
--
-- Cleaning rules (see 02_data_quality.sql for the evidence):
--   * DAYS_EMPLOYED = 365243 is a placeholder (55,374 rows, almost all pensioners)
--     -> set to NULL and keep a flag.
--   * CODE_GENDER 'XNA' (4 rows) and NAME_FAMILY_STATUS 'Unknown' (2 rows) -> NULL.
--   * DAYS_* are negative "days before application" -> converted to positive years.
--   * Ratios use NULLIF to avoid division by zero.

-- 1) Credit bureau: other lenders' loans, as reported by the credit bureau
CREATE OR REPLACE TABLE f_bureau AS
WITH bb AS (   -- worst monthly status per bureau loan (STATUS 1-5 = days past due buckets)
    SELECT SK_ID_BUREAU,
           MAX(CASE WHEN STATUS IN ('1','2','3','4','5') THEN CAST(STATUS AS INT) ELSE 0 END) AS worst_dpd_bucket
    FROM bureau_balance
    GROUP BY SK_ID_BUREAU
)
SELECT b.SK_ID_CURR,
       COUNT(*)                                                     AS bureau_n_loans,
       COUNT(*) FILTER (WHERE b.CREDIT_ACTIVE = 'Active')           AS bureau_n_active,
       COUNT(*) FILTER (WHERE b.DAYS_CREDIT >= -730)                AS bureau_n_loans_last_2y,
       SUM(CASE WHEN b.CREDIT_ACTIVE = 'Active' THEN b.AMT_CREDIT_SUM_DEBT END)  AS bureau_active_debt,
       SUM(CASE WHEN b.CREDIT_ACTIVE = 'Active' THEN b.AMT_CREDIT_SUM END)       AS bureau_active_credit,
       SUM(b.AMT_CREDIT_SUM_OVERDUE)                                AS bureau_amt_overdue,
       MAX(b.CREDIT_DAY_OVERDUE)                                    AS bureau_max_days_overdue_now,
       MAX(bb.worst_dpd_bucket)                                     AS bureau_worst_dpd_bucket_ever
FROM bureau b
LEFT JOIN bb USING (SK_ID_BUREAU)
GROUP BY b.SK_ID_CURR;

-- 2) Previous Home Credit applications
CREATE OR REPLACE TABLE f_prev AS
SELECT SK_ID_CURR,
       COUNT(*)                                                     AS prev_n_apps,
       COUNT(*) FILTER (WHERE NAME_CONTRACT_STATUS = 'Approved')    AS prev_n_approved,
       COUNT(*) FILTER (WHERE NAME_CONTRACT_STATUS = 'Refused')     AS prev_n_refused,
       COUNT(*) FILTER (WHERE NAME_CONTRACT_STATUS = 'Refused') * 1.0 / COUNT(*) AS prev_refusal_rate,
       -MAX(DAYS_DECISION) / 30.4                                   AS prev_months_since_last_app
FROM previous_application
GROUP BY SK_ID_CURR;

-- 3) Instalment repayment behaviour on previous Home Credit loans
CREATE OR REPLACE TABLE f_inst AS
SELECT SK_ID_CURR,
       COUNT(*)                                                                  AS inst_n_payments,
       AVG(CASE WHEN DAYS_ENTRY_PAYMENT > DAYS_INSTALMENT THEN 1.0 ELSE 0 END)   AS inst_late_rate,
       AVG(CASE WHEN DAYS_ENTRY_PAYMENT - DAYS_INSTALMENT > 30 THEN 1.0 ELSE 0 END) AS inst_late30_rate,
       MAX(DAYS_ENTRY_PAYMENT - DAYS_INSTALMENT)                                 AS inst_max_days_late,
       AVG(CASE WHEN AMT_PAYMENT < AMT_INSTALMENT - 1 THEN 1.0 ELSE 0 END)       AS inst_underpaid_rate
FROM installments
WHERE DAYS_ENTRY_PAYMENT IS NOT NULL
GROUP BY SK_ID_CURR;

-- 4) Final applicant-level feature table
CREATE OR REPLACE TABLE features AS
SELECT
    a.SK_ID_CURR,
    a.TARGET,
    -- loan
    a.NAME_CONTRACT_TYPE                                   AS contract_type,
    a.AMT_CREDIT                                           AS amt_credit,
    a.AMT_ANNUITY                                          AS amt_annuity,
    a.AMT_GOODS_PRICE                                      AS amt_goods_price,
    a.AMT_CREDIT / NULLIF(a.AMT_GOODS_PRICE, 0)            AS credit_to_goods,      -- >1 = financing more than the item price
    a.AMT_CREDIT / NULLIF(a.AMT_ANNUITY, 0)                AS loan_term_months,    -- approx. term
    -- applicant
    CASE WHEN a.CODE_GENDER = 'XNA' THEN NULL ELSE a.CODE_GENDER END              AS gender,
    -a.DAYS_BIRTH / 365.25                                 AS age_years,
    CASE WHEN a.DAYS_EMPLOYED = 365243 THEN NULL ELSE -a.DAYS_EMPLOYED / 365.25 END AS employed_years,
    (a.DAYS_EMPLOYED = 365243)::INT                        AS flag_employment_unknown,
    a.NAME_INCOME_TYPE                                     AS income_type,
    a.NAME_EDUCATION_TYPE                                  AS education,
    CASE WHEN a.NAME_FAMILY_STATUS = 'Unknown' THEN NULL ELSE a.NAME_FAMILY_STATUS END AS family_status,
    a.NAME_HOUSING_TYPE                                    AS housing_type,
    a.OCCUPATION_TYPE                                      AS occupation,
    a.ORGANIZATION_TYPE                                    AS organization_type,
    a.CNT_CHILDREN                                         AS n_children,
    a.FLAG_OWN_CAR                                         AS own_car,
    a.FLAG_OWN_REALTY                                      AS own_realty,
    a.REGION_RATING_CLIENT_W_CITY                          AS region_rating,       -- 1 = best, 3 = worst
    -a.DAYS_LAST_PHONE_CHANGE / 365.25                     AS years_since_phone_change,
    -a.DAYS_ID_PUBLISH / 365.25                            AS years_since_id_change,
    -- affordability
    a.AMT_INCOME_TOTAL                                     AS income,
    a.AMT_CREDIT  / NULLIF(a.AMT_INCOME_TOTAL, 0)          AS credit_to_income,
    a.AMT_ANNUITY / NULLIF(a.AMT_INCOME_TOTAL, 0)          AS payment_to_income,   -- share of yearly income going to this loan
    -- external scores (anonymised scores from outside data sources)
    a.EXT_SOURCE_1 AS ext_source_1, a.EXT_SOURCE_2 AS ext_source_2, a.EXT_SOURCE_3 AS ext_source_3,
    -- credit bureau
    COALESCE(b.bureau_n_loans, 0)                          AS bureau_n_loans,
    COALESCE(b.bureau_n_active, 0)                         AS bureau_n_active,
    COALESCE(b.bureau_n_loans_last_2y, 0)                  AS bureau_n_loans_last_2y,
    b.bureau_active_debt / NULLIF(b.bureau_active_credit, 0) AS bureau_utilisation,
    COALESCE(b.bureau_amt_overdue, 0) > 0                  AS bureau_has_overdue,
    b.bureau_worst_dpd_bucket_ever,
    (b.SK_ID_CURR IS NULL)::INT                            AS flag_no_bureau_history,
    -- previous Home Credit applications
    COALESCE(p.prev_n_apps, 0)                             AS prev_n_apps,
    COALESCE(p.prev_n_refused, 0)                          AS prev_n_refused,
    p.prev_refusal_rate,
    p.prev_months_since_last_app,
    -- repayment behaviour on previous Home Credit loans
    i.inst_n_payments,
    i.inst_late_rate,
    i.inst_late30_rate,
    i.inst_max_days_late,
    i.inst_underpaid_rate
FROM application a
LEFT JOIN f_bureau b USING (SK_ID_CURR)
LEFT JOIN f_prev   p USING (SK_ID_CURR)
LEFT JOIN f_inst   i USING (SK_ID_CURR);

-- Sanity check: still one row per applicant, same default rate as the raw table
SELECT COUNT(*) AS n_rows, COUNT(DISTINCT SK_ID_CURR) AS n_ids,
       ROUND(AVG(TARGET) * 100, 2) AS default_rate_pct,
       ROUND(AVG(flag_no_bureau_history) * 100, 1) AS pct_no_bureau
FROM features;
