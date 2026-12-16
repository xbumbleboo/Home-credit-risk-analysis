"""Run a .sql file against the project DuckDB database and print each SELECT result.

Usage: python scripts/run_sql.py sql/02_data_quality.sql
"""
import sys
import duckdb

DB_PATH = "data/home_credit.duckdb"


def split_statements(sql_text: str):
    no_comments = "\n".join(l for l in sql_text.splitlines() if not l.strip().startswith("--"))
    for stmt in no_comments.split(";"):
        if stmt.strip():
            yield stmt.strip()


def main(path: str):
    con = duckdb.connect(DB_PATH)
    con.execute("SET enable_progress_bar = false")
    for stmt in split_statements(open(path, encoding="utf-8").read()):
        rel = con.sql(stmt)
        if rel is not None and stmt.lstrip().upper().startswith(("SELECT", "WITH", "PIVOT")):
            print(rel.df().to_string(index=False))
            print()


if __name__ == "__main__":
    main(sys.argv[1])
