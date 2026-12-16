-- 01_load.sql
-- Load the raw Home Credit CSVs into a local DuckDB database.
-- Run from repo root:  duckdb data/home_credit.duckdb < sql/01_load.sql
-- Raw files are expected in data/raw/ (gzipped or plain CSV both work).

CREATE OR REPLACE TABLE application AS
SELECT * FROM read_csv_auto('data/raw/application_train.csv*', sample_size = -1);

CREATE OR REPLACE TABLE bureau AS
SELECT * FROM read_csv_auto('data/raw/bureau.csv*', sample_size = -1);

CREATE OR REPLACE TABLE bureau_balance AS
SELECT * FROM read_csv_auto('data/raw/bureau_balance.csv*', sample_size = -1);

CREATE OR REPLACE TABLE previous_application AS
SELECT * FROM read_csv_auto('data/raw/previous_application.csv*', sample_size = -1);

CREATE OR REPLACE TABLE installments AS
SELECT * FROM read_csv_auto('data/raw/installments_payments.csv*', sample_size = -1);

-- Row counts for the README
SELECT 'application' AS tbl, COUNT(*) AS n_rows FROM application
UNION ALL SELECT 'bureau', COUNT(*) FROM bureau
UNION ALL SELECT 'bureau_balance', COUNT(*) FROM bureau_balance
UNION ALL SELECT 'previous_application', COUNT(*) FROM previous_application
UNION ALL SELECT 'installments', COUNT(*) FROM installments;
