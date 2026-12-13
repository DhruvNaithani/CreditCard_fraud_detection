"""Data cleaning, quality logging, and baseline fraud rule flagging.

Reads raw CSVs from `data/raw/`, resolves data-quality issues (duplicates,
missing values, invalid amounts/limits, inconsistent casing/whitespace,
referential integrity), builds the star-schema tables in `data/clean/`, logs
all anomalies to `data/clean/data_quality_log.csv`, and applies the 3 baseline
fraud detection rules:
1. `rule_outlier_flag`: Statistical amount outlier (Z-score > 2.0).
2. `rule_velocity_flag`: Rapid card velocity (<= 600s to adjacent card txn).
3. `rule_midnight_flag`: Midnight window anomaly (23:55-00:05 and amount >= 8000
   or rapid card velocity <= 600s).
"""

import os
from typing import Any

import numpy as np
import pandas as pd

RAW_DIR = os.path.join("data", "raw")
CLEAN_DIR = os.path.join("data", "clean")

CHANNEL_MAP = {
    "pos": "POS",
    "online": "Online",
    "atm": "ATM",
    "contactless": "Contactless",
}

Z_SCORE_THRESHOLD = 2.0
VELOCITY_WINDOW_SECONDS = 600
MIDNIGHT_AMOUNT_THRESHOLD = 8000.0


def log_quality_issue(
    logs: list[dict[str, Any]],
    table_name: str,
    issue_type: str,
    column_name: str,
    rows_affected: int,
    action_taken: str,
    details: str,
) -> None:
    """Append a structured data-quality event to the audit log list."""
    logs.append(
        {
            "step_order": len(logs) + 1,
            "table_name": table_name,
            "issue_type": issue_type,
            "column_name": column_name,
            "rows_affected": int(rows_affected),
            "action_taken": action_taken,
            "details": details,
        }
    )


def clean_cards(cards_df: pd.DataFrame, logs: list[dict[str, Any]]) -> pd.DataFrame:
    """Clean card dimension records and log anomalies."""
    df = cards_df.copy()

    # Standardize string columns
    for col in ("card_id", "customer_id", "card_type", "home_city"):
        non_null = df[col].notna()
        stripped = df.loc[non_null, col].astype(str).str.strip()
        changed = int((stripped != df.loc[non_null, col].astype(str)).sum())
        df.loc[non_null, col] = stripped
        if changed > 0:
            log_quality_issue(
                logs,
                "dim_cards",
                "whitespace_trimming",
                col,
                changed,
                "Stripped leading/trailing whitespace",
                f"Normalized whitespace in {changed} rows",
            )

    # Fix non-positive credit limits using median of valid limits
    invalid_limit_mask = df["credit_limit"].isna() | (df["credit_limit"] <= 0)
    invalid_limit_count = int(invalid_limit_mask.sum())
    if invalid_limit_count > 0:
        valid_median = float(df.loc[~invalid_limit_mask, "credit_limit"].median())
        df.loc[invalid_limit_mask, "credit_limit"] = valid_median
        log_quality_issue(
            logs,
            "dim_cards",
            "invalid_credit_limit",
            "credit_limit",
            invalid_limit_count,
            f"Imputed with median valid limit ({valid_median:.2f})",
            "Replaced missing or non-positive credit_limit values",
        )

    # Impute missing home_city
    missing_city_mask = df["home_city"].isna() | (df["home_city"].astype(str).str.strip() == "")
    missing_city_count = int(missing_city_mask.sum())
    if missing_city_count > 0:
        df.loc[missing_city_mask, "home_city"] = "Unknown"
        log_quality_issue(
            logs,
            "dim_cards",
            "missing_value",
            "home_city",
            missing_city_count,
            "Imputed with 'Unknown'",
            "Filled missing home_city values",
        )

    df["issue_date"] = pd.to_datetime(df["issue_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    df = df.drop_duplicates(subset=["card_id"], keep="first").reset_index(drop=True)
    return df


def clean_merchants(merchants_df: pd.DataFrame, logs: list[dict[str, Any]]) -> pd.DataFrame:
    """Clean merchant dimension records and standardize category casing."""
    df = merchants_df.copy()

    raw_cat = df["merchant_category"].astype(str)
    clean_cat = raw_cat.str.strip().str.title()
    changed_cat = int((raw_cat != clean_cat).sum())
    df["merchant_category"] = clean_cat

    if changed_cat > 0:
        log_quality_issue(
            logs,
            "dim_merchants",
            "inconsistent_text_casing_whitespace",
            "merchant_category",
            changed_cat,
            "Trimmed whitespace and applied Title Case",
            f"Standardized merchant_category in {changed_cat} rows",
        )

    for col in ("merchant_id", "merchant_name", "city", "risk_tier"):
        df[col] = df[col].astype(str).str.strip()

    df = df.drop_duplicates(subset=["merchant_id"], keep="first").reset_index(drop=True)
    return df


def clean_transactions(
    txns_df: pd.DataFrame,
    valid_card_ids: set[str],
    valid_merchant_ids: set[str],
    logs: list[dict[str, Any]],
) -> pd.DataFrame:
    """Deduplicate, validate, standardize, and sort transaction records."""
    df = txns_df.copy()

    # 1. Exact duplicate rows
    exact_dup_count = int(df.duplicated().sum())
    if exact_dup_count > 0:
        df = df.drop_duplicates(keep="first")
        log_quality_issue(
            logs,
            "fact_transactions",
            "exact_duplicate_rows",
            "ALL",
            exact_dup_count,
            "Dropped exact duplicate rows (keep='first')",
            f"Removed {exact_dup_count} exact duplicate records",
        )

    # 2. Duplicate transaction_id check (safety guard)
    id_dup_count = int(df.duplicated(subset=["transaction_id"]).sum())
    if id_dup_count > 0:
        df = df.drop_duplicates(subset=["transaction_id"], keep="first")
        log_quality_issue(
            logs,
            "fact_transactions",
            "duplicate_primary_key",
            "transaction_id",
            id_dup_count,
            "Dropped duplicate transaction_id rows",
            f"Removed {id_dup_count} duplicate transaction_id records",
        )

    # 3. Missing amount
    missing_amt_mask = df["amount"].isna()
    missing_amt_count = int(missing_amt_mask.sum())
    if missing_amt_count > 0:
        df = df.loc[~missing_amt_mask]
        log_quality_issue(
            logs,
            "fact_transactions",
            "missing_value",
            "amount",
            missing_amt_count,
            "Dropped rows with missing amount",
            "Excluded records with null transaction amount to preserve CHECK (amount > 0)",
        )

    # 4. Invalid non-positive amount
    invalid_amt_mask = df["amount"] <= 0
    invalid_amt_count = int(invalid_amt_mask.sum())
    if invalid_amt_count > 0:
        df = df.loc[~invalid_amt_mask]
        log_quality_issue(
            logs,
            "fact_transactions",
            "invalid_nonpositive_amount",
            "amount",
            invalid_amt_count,
            "Dropped rows with amount <= 0",
            "Excluded negative or zero amounts to preserve CHECK (amount > 0)",
        )

    # 5. Missing channel
    missing_chan_mask = df["channel"].isna() | (df["channel"].astype(str).str.strip() == "")
    missing_chan_count = int(missing_chan_mask.sum())
    if missing_chan_count > 0:
        df.loc[missing_chan_mask, "channel"] = "Unknown"
        log_quality_issue(
            logs,
            "fact_transactions",
            "missing_value",
            "channel",
            missing_chan_count,
            "Imputed with 'Unknown'",
            "Replaced missing channel values with 'Unknown'",
        )

    # 6. Standardize channel casing and whitespace
    non_unknown_mask = df["channel"] != "Unknown"
    raw_chan = df.loc[non_unknown_mask, "channel"].astype(str)
    norm_chan = raw_chan.str.strip().str.lower().map(CHANNEL_MAP).fillna(raw_chan.str.strip().str.title())
    changed_chan_count = int((raw_chan != norm_chan).sum())
    df.loc[non_unknown_mask, "channel"] = norm_chan
    if changed_chan_count > 0:
        log_quality_issue(
            logs,
            "fact_transactions",
            "inconsistent_text_casing_whitespace",
            "channel",
            changed_chan_count,
            "Trimmed whitespace and mapped to canonical channel names",
            f"Normalized channel labels in {changed_chan_count} rows",
        )

    # 7. Parse and validate timestamps
    parsed_ts = pd.to_datetime(df["transaction_timestamp"], errors="coerce")
    bad_ts_mask = parsed_ts.isna()
    bad_ts_count = int(bad_ts_mask.sum())
    if bad_ts_count > 0:
        df = df.loc[~bad_ts_mask]
        parsed_ts = parsed_ts.loc[~bad_ts_mask]
        log_quality_issue(
            logs,
            "fact_transactions",
            "invalid_timestamp",
            "transaction_timestamp",
            bad_ts_count,
            "Dropped rows with unparseable timestamp",
            "Excluded rows failing datetime parsing",
        )
    df["transaction_timestamp_dt"] = parsed_ts

    # 8. Referential integrity against dim_cards and dim_merchants
    df["card_id"] = df["card_id"].astype(str).str.strip()
    df["merchant_id"] = df["merchant_id"].astype(str).str.strip()
    orphan_mask = ~df["card_id"].isin(valid_card_ids) | ~df["merchant_id"].isin(valid_merchant_ids)
    orphan_count = int(orphan_mask.sum())
    if orphan_count > 0:
        df = df.loc[~orphan_mask]
        log_quality_issue(
            logs,
            "fact_transactions",
            "referential_integrity_violation",
            "card_id / merchant_id",
            orphan_count,
            "Dropped orphan transaction rows",
            "Removed transactions without matching dimension keys",
        )

    df["amount"] = df["amount"].astype(float).round(2)
    df["is_fraud"] = df["is_fraud"].astype(int)
    df = df.sort_values(["card_id", "transaction_timestamp_dt", "transaction_id"]).reset_index(drop=True)
    return df


def apply_fraud_rules(df: pd.DataFrame) -> pd.DataFrame:
    """Compute the 3 baseline fraud flags and combined flag on cleaned transactions."""
    flagged = df.copy()
    ts = flagged["transaction_timestamp_dt"]

    # Rule 1: Statistical amount outlier (Z-score > 2.0)
    mean_amt = flagged["amount"].mean()
    std_amt = flagged["amount"].std(ddof=1)
    z_scores = (flagged["amount"] - mean_amt) / std_amt if std_amt > 0 else 0.0
    flagged["rule_outlier_flag"] = (z_scores > Z_SCORE_THRESHOLD).astype(int)

    # Rule 2: Rapid card velocity (within <= 600s of adjacent transaction on same card)
    prev_diff = (ts - flagged.groupby("card_id")["transaction_timestamp_dt"].shift(1)).dt.total_seconds()
    next_diff = (flagged.groupby("card_id")["transaction_timestamp_dt"].shift(-1) - ts).dt.total_seconds()
    min_adjacent_diff = np.minimum(prev_diff.fillna(np.inf), next_diff.fillna(np.inf))
    flagged["rule_velocity_flag"] = (min_adjacent_diff <= VELOCITY_WINDOW_SECONDS).astype(int)

    # Rule 3: Midnight window anomaly (23:55-00:05 and high-value or rapid velocity)
    minutes_of_day = ts.dt.hour * 60 + ts.dt.minute
    in_midnight_window = (minutes_of_day >= 23 * 60 + 55) | (minutes_of_day <= 5)
    midnight_anomaly = in_midnight_window & (
        (flagged["amount"] >= MIDNIGHT_AMOUNT_THRESHOLD) | (flagged["rule_velocity_flag"] == 1)
    )
    flagged["rule_midnight_flag"] = midnight_anomaly.astype(int)

    flagged["any_rule_flagged"] = (
        (flagged["rule_outlier_flag"] == 1)
        | (flagged["rule_velocity_flag"] == 1)
        | (flagged["rule_midnight_flag"] == 1)
    ).astype(int)

    return flagged


def build_dim_date(ts_series: pd.Series) -> pd.DataFrame:
    """Build date dimension table from unique transaction dates."""
    unique_dates = pd.Series(ts_series.dt.normalize().unique()).sort_values().reset_index(drop=True)
    return pd.DataFrame(
        {
            "date_key": unique_dates.dt.strftime("%Y%m%d").astype(int),
            "full_date": unique_dates.dt.strftime("%Y-%m-%d"),
            "day_of_week": unique_dates.dt.day_name(),
            "month": unique_dates.dt.month.astype(int),
            "year": unique_dates.dt.year.astype(int),
            "is_weekend": unique_dates.dt.day_of_week.isin([5, 6]).astype(int),
        }
    )


def main() -> None:
    """Run cleaning, star-schema transformation, flagging, and CSV export."""
    os.makedirs(CLEAN_DIR, exist_ok=True)
    logs: list[dict[str, Any]] = []

    raw_cards = pd.read_csv(os.path.join(RAW_DIR, "cards.csv"))
    raw_merchants = pd.read_csv(os.path.join(RAW_DIR, "merchants.csv"))
    raw_txns = pd.read_csv(os.path.join(RAW_DIR, "transactions.csv"))

    dim_cards = clean_cards(raw_cards, logs)
    dim_merchants = clean_merchants(raw_merchants, logs)

    cleaned_txns = clean_transactions(
        raw_txns,
        valid_card_ids=set(dim_cards["card_id"]),
        valid_merchant_ids=set(dim_merchants["merchant_id"]),
        logs=logs,
    )
    flagged_txns = apply_fraud_rules(cleaned_txns)
    dim_date = build_dim_date(flagged_txns["transaction_timestamp_dt"])

    flagged_txns["date_key"] = flagged_txns["transaction_timestamp_dt"].dt.strftime("%Y%m%d").astype(int)
    flagged_txns["transaction_timestamp"] = flagged_txns["transaction_timestamp_dt"].dt.strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    fact_columns = [
        "transaction_id",
        "card_id",
        "merchant_id",
        "date_key",
        "transaction_timestamp",
        "amount",
        "currency",
        "channel",
        "is_fraud",
        "rule_outlier_flag",
        "rule_midnight_flag",
        "rule_velocity_flag",
        "any_rule_flagged",
    ]
    fact_transactions = (
        flagged_txns[fact_columns]
        .sort_values(["transaction_timestamp", "transaction_id"])
        .reset_index(drop=True)
    )

    dim_cards.to_csv(os.path.join(CLEAN_DIR, "dim_cards.csv"), index=False)
    dim_merchants.to_csv(os.path.join(CLEAN_DIR, "dim_merchants.csv"), index=False)
    dim_date.to_csv(os.path.join(CLEAN_DIR, "dim_date.csv"), index=False)
    fact_transactions.to_csv(os.path.join(CLEAN_DIR, "fact_transactions.csv"), index=False)

    log_df = pd.DataFrame(logs)
    log_df.to_csv(os.path.join(CLEAN_DIR, "data_quality_log.csv"), index=False)

    # Summary printout
    total = len(fact_transactions)
    fraud_total = int(fact_transactions["is_fraud"].sum())
    flagged_total = int(fact_transactions["any_rule_flagged"].sum())
    tp = int(((fact_transactions["any_rule_flagged"] == 1) & (fact_transactions["is_fraud"] == 1)).sum())
    precision = tp / flagged_total if flagged_total else 0.0
    recall = tp / fraud_total if fraud_total else 0.0

    print(f"Raw transactions:   {len(raw_txns)}")
    print(f"Clean transactions: {total} (removed {len(raw_txns) - total} duplicate/invalid rows)")
    print(f"Labelled fraud:     {fraud_total} ({fraud_total / total:.2%})")
    print(f"Rule 1 (Outlier):   {int(fact_transactions['rule_outlier_flag'].sum())} flagged")
    print(f"Rule 2 (Velocity):  {int(fact_transactions['rule_velocity_flag'].sum())} flagged")
    print(f"Rule 3 (Midnight):  {int(fact_transactions['rule_midnight_flag'].sum())} flagged")
    print(f"Any Rule Flagged:   {flagged_total} | TP={tp} | Precision={precision:.2%} | Recall={recall:.2%}")
    print(f"Data quality events logged: {len(log_df)}")


if __name__ == "__main__":
    main()
