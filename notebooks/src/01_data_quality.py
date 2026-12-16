# %% [markdown]
# # 01 · Load, data quality and feature table
#
# **Business question of the project:** which customer groups carry the highest default risk, and where should the lender tighten approval rules?
#
# This notebook runs the SQL in `sql/` against a local DuckDB file and shows the checks that decided how the data was cleaned.
# DuckDB was chosen because it runs SQL directly on the CSV files on a laptop (no server, free), and the SQL is close to BigQuery syntax.

# %%
import duckdb, pandas as pd
pd.set_option("display.width", 160)
con = duckdb.connect("../data/home_credit.duckdb", read_only=True)
q = lambda sql: con.sql(sql).df()

# %% [markdown]
# ## 1. What is in the database
# `sql/01_load.sql` loads five of the Kaggle tables. One row in `application` = one loan application, `TARGET = 1` means the client had payment difficulties (late more than X days on at least one of the first instalments).

# %%
q("""
SELECT 'application' AS tbl, COUNT(*) AS n_rows FROM application
UNION ALL SELECT 'bureau', COUNT(*) FROM bureau
UNION ALL SELECT 'bureau_balance', COUNT(*) FROM bureau_balance
UNION ALL SELECT 'previous_application', COUNT(*) FROM previous_application
UNION ALL SELECT 'installments', COUNT(*) FROM installments
""")

# %% [markdown]
# ## 2. Data quality checks (`sql/02_data_quality.sql`)

# %%
q("SELECT COUNT(*) n_rows, COUNT(DISTINCT SK_ID_CURR) n_unique_ids, ROUND(AVG(TARGET)*100,2) default_rate_pct FROM application")

# %% [markdown]
# **Placeholder value.** `DAYS_EMPLOYED = 365243` (about 1,000 years) is not a real tenure. It appears on 55,374 rows, almost all pensioners. Treating it as a number would make "longest-employed" look like the safest group, so it is set to NULL with a separate flag.

# %%
q("""
SELECT NAME_INCOME_TYPE, COUNT(*) n, ROUND(AVG(TARGET)*100,2) default_rate_pct
FROM application WHERE DAYS_EMPLOYED = 365243 GROUP BY ALL ORDER BY n DESC
""")

# %%
q("""
SELECT 'CODE_GENDER = XNA' AS check_name, COUNT(*) AS n FROM application WHERE CODE_GENDER = 'XNA'
UNION ALL SELECT 'NAME_FAMILY_STATUS = Unknown', COUNT(*) FROM application WHERE NAME_FAMILY_STATUS = 'Unknown'
UNION ALL SELECT 'AMT_INCOME_TOTAL > 10M', COUNT(*) FROM application WHERE AMT_INCOME_TOTAL > 10000000
UNION ALL SELECT 'AMT_GOODS_PRICE is NULL', COUNT(*) FROM application WHERE AMT_GOODS_PRICE IS NULL
""")

# %% [markdown]
# **Missing values.** 49 of 122 columns are more than 40% empty, mostly building/housing statistics (`COMMONAREA_*`, `LIVINGAPARTMENTS_*`...). They are left out of the feature table: they are hard to explain to a business user and a bank would rarely collect them reliably.

# %%
q("""
WITH nulls AS (UNPIVOT (SELECT COUNT(*) - COUNT(COLUMNS(*)) FROM application) ON COLUMNS(*) INTO NAME column_name VALUE n_null)
SELECT column_name, ROUND(n_null*100.0/(SELECT COUNT(*) FROM application),1) pct_missing
FROM nulls WHERE column_name IN ('EXT_SOURCE_1','EXT_SOURCE_2','EXT_SOURCE_3','OCCUPATION_TYPE','OWN_CAR_AGE','AMT_ANNUITY','COMMONAREA_AVG')
ORDER BY pct_missing DESC
""")

# %% [markdown]
# **Join coverage.** Not every applicant has history elsewhere. Missing history is itself information (a "thin-file" client), so it is kept as a flag rather than dropped.

# %%
q("""
SELECT ROUND(AVG((b.SK_ID_CURR IS NOT NULL)::INT)*100,1) pct_with_bureau,
       ROUND(AVG((p.SK_ID_CURR IS NOT NULL)::INT)*100,1) pct_with_prev_app,
       ROUND(AVG((i.SK_ID_CURR IS NOT NULL)::INT)*100,1) pct_with_installments
FROM application a
LEFT JOIN (SELECT DISTINCT SK_ID_CURR FROM bureau) b USING (SK_ID_CURR)
LEFT JOIN (SELECT DISTINCT SK_ID_CURR FROM previous_application) p USING (SK_ID_CURR)
LEFT JOIN (SELECT DISTINCT SK_ID_CURR FROM installments) i USING (SK_ID_CURR)
""")

# %% [markdown]
# ## 3. Feature table (`sql/03_features.sql`)
# One row per applicant: cleaned application fields + aggregates from the credit bureau, previous Home Credit applications and their instalment payments. Check: row count and default rate are unchanged after the joins (no duplicated applicants).

# %%
q("SELECT COUNT(*) n_rows, COUNT(DISTINCT SK_ID_CURR) n_ids, ROUND(AVG(TARGET)*100,2) default_rate_pct FROM features")

# %%
q("SUMMARIZE features").loc[:, ["column_name", "column_type", "min", "max", "null_percentage"]]
