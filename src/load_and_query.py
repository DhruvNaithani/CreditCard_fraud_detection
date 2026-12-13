import os
import re
import sqlite3
import pandas as pd

CLEAN_DIR = os.path.join("data", "clean")
DB_PATH = os.path.join("data", "fraud_analysis.db")
SCHEMA_PATH = os.path.join("sql", "schema.sql")
QUERIES_PATH = os.path.join("sql", "queries.sql")
RESULTS_DIR = os.path.join("reports", "sql_results")

os.makedirs(RESULTS_DIR, exist_ok=True)


def init_and_load_db() -> sqlite3.Connection:
    """Create SQLite database from sql/schema.sql and load cleaned CSVs."""
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        schema_sql = f.read()
    conn.executescript(schema_sql)

    # Load dimensions first, then fact table (respects foreign key constraints)
    tables = [
        ("dim_cards", "dim_cards.csv"),
        ("dim_merchants", "dim_merchants.csv"),
        ("dim_date", "dim_date.csv"),
        ("fact_transactions", "fact_transactions.csv"),
    ]

    for table_name, filename in tables:
        csv_path = os.path.join(CLEAN_DIR, filename)
        df = pd.read_csv(csv_path)
        df.to_sql(table_name, conn, if_exists="append", index=False)
        print(f"Loaded {len(df):,} rows into {table_name}")

    conn.commit()
    return conn


def parse_named_queries(sql_path: str) -> list[tuple[str, str]]:
    """Parse sql/queries.sql into (query_name, sql_statement) pairs."""
    with open(sql_path, "r", encoding="utf-8") as f:
        content = f.read()

    pattern = re.compile(r"--\s*QUERY:\s*(\w+)\s*\n(.*?)(?=--\s*QUERY:|\Z)", re.DOTALL)
    matches = pattern.findall(content)

    queries = []
    for name, block in matches:
        # Remove single-line comments and trailing semicolons for clean execution
        lines = [line for line in block.splitlines() if not line.strip().startswith("--")]
        stmt = "\n".join(lines).strip().rstrip(";")
        if stmt:
            queries.append((name, stmt))
    return queries


def run_queries(conn: sqlite3.Connection) -> None:
    """Execute every query in sql/queries.sql and export results to CSV."""
    queries = parse_named_queries(QUERIES_PATH)
    print(f"\nRunning {len(queries)} SQL queries...")

    for name, stmt in queries:
        df = pd.read_sql_query(stmt, conn)
        out_path = os.path.join(RESULTS_DIR, f"{name}.csv")
        df.to_csv(out_path, index=False)
        print(f"  [OK] {name} -> {out_path} ({len(df)} rows)")


if __name__ == "__main__":
    connection = init_and_load_db()
    try:
        run_queries(connection)
    finally:
        connection.close()
    print(f"\nSQLite database ready at: {DB_PATH}")
