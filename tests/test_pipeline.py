import os
import sqlite3
import sys
import pandas as pd

CLEAN_DIR = os.path.join("data", "clean")
DB_PATH = os.path.join("data", "fraud_analysis.db")
RESULTS_CSV = os.path.join("reports", "test_results.csv")


def run_tests() -> list[dict]:
    results = []

    def record(test_id: str, test_name: str, category: str, passed: bool, expected: str, actual: str, details: str) -> None:
        status = "PASS" if passed else "FAIL"
        results.append({
            "test_id": test_id,
            "test_name": test_name,
            "category": category,
            "status": status,
            "expected": expected,
            "actual": actual,
            "details": details,
        })
        print(f"[{status}] {test_id} - {test_name}: {details}")

    # Load cleaned CSVs
    cards = pd.read_csv(os.path.join(CLEAN_DIR, "dim_cards.csv"))
    merchants = pd.read_csv(os.path.join(CLEAN_DIR, "dim_merchants.csv"))
    dates = pd.read_csv(os.path.join(CLEAN_DIR, "dim_date.csv"))
    facts = pd.read_csv(os.path.join(CLEAN_DIR, "fact_transactions.csv"))

    # -------------------------------------------------------------------------
    # 1. No Duplicate Primary Keys
    # -------------------------------------------------------------------------
    pk_checks = [
        ("T01", "Unique PK: dim_cards.card_id", cards, "card_id"),
        ("T02", "Unique PK: dim_merchants.merchant_id", merchants, "merchant_id"),
        ("T03", "Unique PK: dim_date.date_key", dates, "date_key"),
        ("T04", "Unique PK: fact_transactions.transaction_id", facts, "transaction_id"),
    ]
    for tid, name, df, col in pk_checks:
        dups = int(df[col].duplicated().sum())
        record(tid, name, "Duplicate Keys", dups == 0, "0 duplicates", f"{dups} duplicates", f"Checked {len(df):,} rows on {col}")

    # -------------------------------------------------------------------------
    # 2. No Missing Required Fields
    # -------------------------------------------------------------------------
    null_checks = [
        ("T05", "No nulls in dim_cards", cards, ["card_id", "customer_id", "card_type", "credit_limit", "home_city", "issue_date"]),
        ("T06", "No nulls in dim_merchants", merchants, ["merchant_id", "merchant_name", "merchant_category", "city", "risk_tier"]),
        ("T07", "No nulls in dim_date", dates, ["date_key", "full_date", "day_of_week", "month", "year", "is_weekend"]),
        ("T08", "No nulls in fact_transactions", facts, [
            "transaction_id", "card_id", "merchant_id", "date_key", "transaction_timestamp",
            "amount", "currency", "channel", "is_fraud",
            "rule_outlier_flag", "rule_velocity_flag", "rule_midnight_flag", "any_rule_flagged",
        ]),
    ]
    for tid, name, df, cols in null_checks:
        null_cnt = int(df[cols].isna().sum().sum())
        record(tid, name, "Missing Fields", null_cnt == 0, "0 nulls", f"{null_cnt} nulls", f"Checked {len(cols)} required columns")

    # -------------------------------------------------------------------------
    # 3. Valid Value Ranges & Domains
    # -------------------------------------------------------------------------
    bad_amount = int((facts["amount"] <= 0).sum())
    record("T09", "Valid range: fact_transactions.amount > 0", "Value Ranges", bad_amount == 0, "0 rows <= 0", f"{bad_amount} rows <= 0", "Verified positive transaction amounts")

    bad_credit = int((cards["credit_limit"] <= 0).sum())
    record("T10", "Valid range: dim_cards.credit_limit > 0", "Value Ranges", bad_credit == 0, "0 rows <= 0", f"{bad_credit} rows <= 0", "Verified positive card credit limits")

    allowed_channels = {"POS", "Online", "ATM", "Contactless", "Unknown"}
    bad_channels = int((~facts["channel"].isin(allowed_channels)).sum())
    record("T11", "Valid domain: fact_transactions.channel", "Value Ranges", bad_channels == 0, "0 invalid", f"{bad_channels} invalid", f"Allowed: {sorted(allowed_channels)}")

    allowed_tiers = {"Low", "Medium", "High"}
    bad_tiers = int((~merchants["risk_tier"].isin(allowed_tiers)).sum())
    record("T12", "Valid domain: dim_merchants.risk_tier", "Value Ranges", bad_tiers == 0, "0 invalid", f"{bad_tiers} invalid", f"Allowed: {sorted(allowed_tiers)}")

    flag_cols = ["is_fraud", "rule_outlier_flag", "rule_velocity_flag", "rule_midnight_flag", "any_rule_flagged"]
    bad_flags = sum(int((~facts[c].isin({0, 1})).sum()) for c in flag_cols)
    record("T13", "Valid binary flags (0/1) in fact_transactions", "Value Ranges", bad_flags == 0, "0 invalid", f"{bad_flags} invalid", f"Checked {len(flag_cols)} flag columns")

    # -------------------------------------------------------------------------
    # 4. Python Totals == SQLite SQL Totals
    # -------------------------------------------------------------------------
    if not os.path.exists(DB_PATH):
        record("T14", "SQLite DB exists for reconciliation", "Python vs SQL", False, DB_PATH, "Missing", "Run src/load_and_query.py first")
    else:
        conn = sqlite3.connect(DB_PATH)
        try:
            sql_row = pd.read_sql_query(
                """
                SELECT
                    COUNT(*) AS row_cnt,
                    ROUND(SUM(amount), 2) AS total_amt,
                    SUM(is_fraud) AS fraud_cnt,
                    SUM(any_rule_flagged) AS flagged_cnt
                FROM fact_transactions;
                """,
                conn,
            ).iloc[0]
        finally:
            conn.close()

        py_rows = int(len(facts))
        py_amt = round(float(facts["amount"].sum()), 2)
        py_fraud = int(facts["is_fraud"].sum())
        py_flagged = int(facts["any_rule_flagged"].sum())

        record("T14", "Reconcile row count (Python == SQL)", "Python vs SQL", py_rows == int(sql_row["row_cnt"]), str(py_rows), str(int(sql_row["row_cnt"])), "fact_transactions row count match")
        amt_match = abs(py_amt - float(sql_row["total_amt"])) < 0.01
        record("T15", "Reconcile total amount (Python == SQL)", "Python vs SQL", amt_match, f"{py_amt:.2f}", f"{float(sql_row['total_amt']):.2f}", "Total transaction volume match")
        record("T16", "Reconcile labelled fraud count (Python == SQL)", "Python vs SQL", py_fraud == int(sql_row["fraud_cnt"]), str(py_fraud), str(int(sql_row["fraud_cnt"])), "Total is_fraud count match")
        record("T17", "Reconcile rule-flagged count (Python == SQL)", "Python vs SQL", py_flagged == int(sql_row["flagged_cnt"]), str(py_flagged), str(int(sql_row["flagged_cnt"])), "Total any_rule_flagged count match")

    # -------------------------------------------------------------------------
    # 5. Referential Integrity (Every Fact Row Matches a Dimension Row)
    # -------------------------------------------------------------------------
    orphan_cards = int((~facts["card_id"].isin(set(cards["card_id"]))).sum())
    record("T18", "FK integrity: fact.card_id in dim_cards", "Referential Integrity", orphan_cards == 0, "0 orphans", f"{orphan_cards} orphans", "Checked all fact card_id keys")

    orphan_merchants = int((~facts["merchant_id"].isin(set(merchants["merchant_id"]))).sum())
    record("T19", "FK integrity: fact.merchant_id in dim_merchants", "Referential Integrity", orphan_merchants == 0, "0 orphans", f"{orphan_merchants} orphans", "Checked all fact merchant_id keys")

    orphan_dates = int((~facts["date_key"].astype(str).isin(set(dates["date_key"].astype(str)))).sum())
    record("T20", "FK integrity: fact.date_key in dim_date", "Referential Integrity", orphan_dates == 0, "0 orphans", f"{orphan_dates} orphans", "Checked all fact date_key values")

    return results


if __name__ == "__main__":
    os.makedirs(os.path.dirname(RESULTS_CSV), exist_ok=True)
    test_results = run_tests()
    df_out = pd.DataFrame(test_results)
    df_out.to_csv(RESULTS_CSV, index=False)

    passed_cnt = int((df_out["status"] == "PASS").sum())
    total_cnt = len(df_out)
    print(f"\nSummary: {passed_cnt}/{total_cnt} tests PASSED -> {RESULTS_CSV}")
    sys.exit(0 if passed_cnt == total_cnt else 1)
