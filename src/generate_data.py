"""Synthetic credit card transaction dataset generator.

Generates raw CSV files (`cards.csv`, `merchants.csv`, `transactions.csv`) in
`data/raw/` with intentional data-quality issues and fraud edge cases:
- Class imbalance (~2.5% fraud rate)
- Duplicate transaction rows (150 exact duplicates)
- Midnight boundary velocity bursts (23:57-23:59 -> 00:01-00:03)
- Missing values, negative/zero amounts, negative credit limit, and messy text
"""

import os
import random
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

SEED = 42
OUTPUT_DIR = os.path.join("data", "raw")
CITIES = ["Mumbai", "Delhi", "Bengaluru", "Hyderabad", "Pune", "Chennai"]


def generate_cards(n_cards: int = 200) -> pd.DataFrame:
    """Generate synthetic card dimension records with injected anomalies."""
    card_types = ["Visa Platinum", "Mastercard Gold", "RuPay Select", "Visa Classic"]
    credit_limits = [50000, 100000, 150000, 250000, 500000]

    cards_data = []
    for i in range(1, n_cards + 1):
        issue_dt = datetime(2022, 1, 1) + timedelta(days=random.randint(0, 900))
        cards_data.append(
            {
                "card_id": f"CARD_{i:04d}",
                "customer_id": f"CUST_{random.randint(1000, 1180)}",
                "card_type": random.choice(card_types),
                "credit_limit": float(random.choice(credit_limits)),
                "home_city": random.choice(CITIES),
                "issue_date": issue_dt.strftime("%Y-%m-%d"),
            }
        )

    cards_df = pd.DataFrame(cards_data)
    # Inject invalid credit limit and missing home_city for cleaning tests
    cards_df.loc[5, "credit_limit"] = -10000.0
    cards_df.loc[12, "home_city"] = np.nan
    return cards_df


def generate_merchants(n_merchants: int = 60) -> pd.DataFrame:
    """Generate synthetic merchant dimension records with messy text casing."""
    categories = ["Grocery", "Electronics", "Travel", "Dining", "Fuel", "Retail"]
    risk_tiers = ["Low", "Low", "Low", "Medium", "High"]

    merchants_data = []
    for i in range(1, n_merchants + 1):
        cat = random.choice(categories)
        if random.random() < 0.15:
            cat = random.choice([cat.lower(), f" {cat.upper()} ", f"{cat} "])

        merchants_data.append(
            {
                "merchant_id": f"MERCH_{i:03d}",
                "merchant_name": f"Merchant_{i:03d}_{cat.strip()[:4]}",
                "merchant_category": cat,
                "city": random.choice(CITIES),
                "risk_tier": random.choice(risk_tiers),
            }
        )

    return pd.DataFrame(merchants_data)


def generate_base_transactions(
    n_txns: int = 10000,
    n_cards: int = 200,
    n_merchants: int = 60,
) -> pd.DataFrame:
    """Generate base transactions with outlier and online fraud patterns."""
    channels = ["POS", "Online", "ATM", "Contactless"]
    start_date = datetime(2025, 1, 1, 0, 0, 0)

    txns_data = []
    for i in range(1, n_txns + 1):
        card_id = f"CARD_{random.randint(1, n_cards):04d}"
        merchant_id = f"MERCH_{random.randint(1, n_merchants):03d}"
        ts = start_date + timedelta(seconds=random.randint(0, 90 * 86400))
        amount = round(float(np.random.lognormal(mean=7.2, sigma=0.9)), 2)
        channel = random.choice(channels)
        is_fraud = 0

        # Pattern A: High-amount outliers
        if random.random() < 0.012:
            amount = round(random.uniform(45000, 120000), 2)
            is_fraud = 1
        # Pattern B: Moderate fraud concentrated in Online channel
        elif random.random() < 0.008:
            channel = "Online"
            amount = round(random.uniform(15000, 40000), 2)
            is_fraud = 1

        if random.random() < 0.10:
            channel = random.choice([channel.lower(), f" {channel.upper()} ", f"{channel} "])

        txns_data.append(
            {
                "transaction_id": f"TXN_{i:06d}",
                "card_id": card_id,
                "merchant_id": merchant_id,
                "transaction_timestamp": ts.strftime("%Y-%m-%d %H:%M:%S"),
                "amount": amount,
                "currency": "INR",
                "channel": channel,
                "is_fraud": is_fraud,
            }
        )

    return pd.DataFrame(txns_data)


def generate_midnight_bursts(
    start_txn_id: int,
    n_bursts: int = 40,
    n_cards: int = 200,
    n_merchants: int = 60,
) -> pd.DataFrame:
    """Generate transaction pairs straddling the 23:57-00:03 midnight boundary."""
    midnight_rows = []
    next_id = start_txn_id

    for b in range(n_bursts):
        card_id = f"CARD_{random.randint(1, n_cards):04d}"
        merchant_id = f"MERCH_{random.randint(1, n_merchants):03d}"
        base_day = datetime(2025, 1, 10) + timedelta(days=b)

        ts1 = base_day.replace(
            hour=23, minute=random.randint(57, 59), second=random.randint(0, 59)
        )
        ts2 = (base_day + timedelta(days=1)).replace(
            hour=0, minute=random.randint(1, 3), second=random.randint(0, 59)
        )
        is_fraud_burst = 1 if b < 30 else 0  # 30 fraudulent bursts, 10 legitimate edge cases

        for ts in (ts1, ts2):
            midnight_rows.append(
                {
                    "transaction_id": f"TXN_{next_id:06d}",
                    "card_id": card_id,
                    "merchant_id": merchant_id,
                    "transaction_timestamp": ts.strftime("%Y-%m-%d %H:%M:%S"),
                    "amount": round(random.uniform(8000, 35000), 2),
                    "currency": "INR",
                    "channel": "Online",
                    "is_fraud": is_fraud_burst,
                }
            )
            next_id += 1

    return pd.DataFrame(midnight_rows)


def inject_data_quality_issues(txns_df: pd.DataFrame) -> pd.DataFrame:
    """Inject missing values, invalid amounts, and exact duplicates, then shuffle."""
    df = txns_df.copy()

    missing_amt_idx = np.random.choice(df.index, size=50, replace=False)
    df.loc[missing_amt_idx, "amount"] = np.nan

    missing_chan_idx = np.random.choice(df.index, size=100, replace=False)
    df.loc[missing_chan_idx, "channel"] = np.nan

    invalid_amt_idx = np.random.choice(
        df.index.difference(missing_amt_idx), size=40, replace=False
    )
    df.loc[invalid_amt_idx, "amount"] = np.random.choice(
        [-250.0, -1200.50, 0.0], size=40
    )

    duplicates = df.sample(n=150, random_state=SEED)
    df = pd.concat([df, duplicates], ignore_index=True)
    return df.sample(frac=1.0, random_state=SEED).reset_index(drop=True)


def main() -> None:
    """Run synthetic dataset generation and write CSVs to data/raw/."""
    random.seed(SEED)
    np.random.seed(SEED)
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    n_cards = 200
    n_merchants = 60
    n_txns = 10000

    cards_df = generate_cards(n_cards=n_cards)
    merchants_df = generate_merchants(n_merchants=n_merchants)
    base_txns_df = generate_base_transactions(
        n_txns=n_txns, n_cards=n_cards, n_merchants=n_merchants
    )
    midnight_df = generate_midnight_bursts(
        start_txn_id=n_txns + 1, n_bursts=40, n_cards=n_cards, n_merchants=n_merchants
    )

    txns_df = pd.concat([base_txns_df, midnight_df], ignore_index=True)
    txns_df = inject_data_quality_issues(txns_df)

    cards_df.to_csv(os.path.join(OUTPUT_DIR, "cards.csv"), index=False)
    merchants_df.to_csv(os.path.join(OUTPUT_DIR, "merchants.csv"), index=False)
    txns_df.to_csv(os.path.join(OUTPUT_DIR, "transactions.csv"), index=False)

    print(f"Generated cards.csv: {len(cards_df)} rows")
    print(f"Generated merchants.csv: {len(merchants_df)} rows")
    print(
        f"Generated transactions.csv: {len(txns_df)} rows "
        f"(Fraud rate: {txns_df['is_fraud'].mean():.2%})"
    )


if __name__ == "__main__":
    main()
