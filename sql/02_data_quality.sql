-- 02_data_quality.sql
-- Data quality checks on the main table (application) and join keys.
-- Each block answers one question; results are summarised in README / notes.

-- Q1. Is SK_ID_CURR unique? What is the overall default rate (TARGET = 1)?
SELECT COUNT(*)                         AS n_rows,
       COUNT(DISTINCT SK_ID_CURR)       AS n_unique_ids,
       ROUND(AVG(TARGET) * 100, 2)      AS default_rate_pct
FROM application;

-- Q2. Known placeholder: DAYS_EMPLOYED = 365243 (~1,000 years) means "not employed / unknown".
SELECT DAYS_EMPLOYED = 365243           AS is_placeholder,
       NAME_INCOME_TYPE,
       COUNT(*)                         AS n,
       ROUND(AVG(TARGET) * 100, 2)      AS default_rate_pct
FROM application
GROUP BY ALL
HAVING DAYS_EMPLOYED = 365243
ORDER BY n DESC;

-- Q3. Invalid categories and extreme values
SELECT 'CODE_GENDER = XNA'                 AS check_name, COUNT(*) AS n FROM application WHERE CODE_GENDER = 'XNA'
UNION ALL SELECT 'NAME_FAMILY_STATUS = Unknown', COUNT(*) FROM application WHERE NAME_FAMILY_STATUS = 'Unknown'
UNION ALL SELECT 'AMT_INCOME_TOTAL > 10M',       COUNT(*) FROM application WHERE AMT_INCOME_TOTAL > 10000000
UNION ALL SELECT 'AMT_ANNUITY is NULL',          COUNT(*) FROM application WHERE AMT_ANNUITY IS NULL
UNION ALL SELECT 'AMT_GOODS_PRICE is NULL',      COUNT(*) FROM application WHERE AMT_GOODS_PRICE IS NULL
UNION ALL SELECT 'OWN_CAR_AGE > 60',             COUNT(*) FROM application WHERE OWN_CAR_AGE > 60;

-- Q4. Income distribution (to choose sensible caps / bands)
SELECT quantile_cont(AMT_INCOME_TOTAL, [0.01, 0.25, 0.5, 0.75, 0.99]) AS income_p01_p25_p50_p75_p99,
       MAX(AMT_INCOME_TOTAL) AS income_max
FROM application;

-- Q5. Missing-value rate per column (top 15). Uses UNPIVOT over all columns.
WITH nulls AS (
    UNPIVOT (SELECT COUNT(*) - COUNT(COLUMNS(*)) FROM application)
    ON COLUMNS(*) INTO NAME column_name VALUE n_null
)
SELECT column_name,
       ROUND(n_null * 100.0 / (SELECT COUNT(*) FROM application), 1) AS pct_missing
FROM nulls
ORDER BY pct_missing DESC
LIMIT 15;

-- Q6. How many columns are more than 40% missing? (mostly building/housing fields)
WITH nulls AS (
    UNPIVOT (SELECT COUNT(*) - COUNT(COLUMNS(*)) FROM application)
    ON COLUMNS(*) INTO NAME column_name VALUE n_null
)
SELECT COUNT(*) FILTER (WHERE n_null * 1.0 / (SELECT COUNT(*) FROM application) > 0.4) AS cols_over_40pct_missing,
       COUNT(*) AS total_cols
FROM nulls;

-- Q7. Join coverage: how many applicants have history in each side table?
SELECT ROUND(AVG(CASE WHEN b.SK_ID_CURR IS NOT NULL THEN 1 ELSE 0 END) * 100, 1) AS pct_with_bureau,
       ROUND(AVG(CASE WHEN p.SK_ID_CURR IS NOT NULL THEN 1 ELSE 0 END) * 100, 1) AS pct_with_prev_app,
       ROUND(AVG(CASE WHEN i.SK_ID_CURR IS NOT NULL THEN 1 ELSE 0 END) * 100, 1) AS pct_with_installments
FROM application a
LEFT JOIN (SELECT DISTINCT SK_ID_CURR FROM bureau) b USING (SK_ID_CURR)
LEFT JOIN (SELECT DISTINCT SK_ID_CURR FROM previous_application) p USING (SK_ID_CURR)
LEFT JOIN (SELECT DISTINCT SK_ID_CURR FROM installments) i USING (SK_ID_CURR);

-- Q8. Placeholder dates in previous_application (365243 again)
SELECT COUNT(*) FILTER (WHERE DAYS_FIRST_DUE = 365243)       AS days_first_due_placeholder,
       COUNT(*) FILTER (WHERE DAYS_TERMINATION = 365243)     AS days_termination_placeholder,
       COUNT(*)                                              AS n_prev_apps
FROM previous_application;
