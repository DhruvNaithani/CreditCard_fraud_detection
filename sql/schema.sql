-- ============================================================================
-- Project #7: Credit Card Transaction and Fraud Pattern Analysis
-- Star Schema DDL for SQLite (sql/schema.sql)
-- ============================================================================

-- Enable foreign key enforcement in SQLite
PRAGMA foreign_keys = ON;

-- Drop tables in reverse dependency order for clean re-runs
DROP TABLE IF EXISTS fact_transactions;
DROP TABLE IF EXISTS dim_date;
DROP TABLE IF EXISTS dim_merchants;
DROP TABLE IF EXISTS dim_cards;

-- 1. Dimension: Cards (200 rows)
CREATE TABLE dim_cards (
    card_id       TEXT PRIMARY KEY,
    customer_id   TEXT NOT NULL,
    card_type     TEXT NOT NULL,
    credit_limit  REAL NOT NULL CHECK (credit_limit > 0),
    home_city     TEXT NOT NULL,
    issue_date    TEXT NOT NULL
);

-- 2. Dimension: Merchants (60 rows)
CREATE TABLE dim_merchants (
    merchant_id        TEXT PRIMARY KEY,
    merchant_name      TEXT NOT NULL,
    merchant_category  TEXT NOT NULL,
    city               TEXT NOT NULL,
    risk_tier          TEXT NOT NULL CHECK (risk_tier IN ('Low', 'Medium', 'High'))
);

-- 3. Dimension: Date (90 rows)
CREATE TABLE dim_date (
    date_key     TEXT PRIMARY KEY,
    full_date    TEXT NOT NULL,
    day_of_week  TEXT NOT NULL,
    month        INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
    year         INTEGER NOT NULL CHECK (year >= 2000),
    is_weekend   INTEGER NOT NULL CHECK (is_weekend IN (0, 1))
);

-- 4. Fact: Transactions (9,990 cleaned rows)
CREATE TABLE fact_transactions (
    transaction_id         TEXT PRIMARY KEY,
    card_id                TEXT NOT NULL,
    merchant_id            TEXT NOT NULL,
    date_key               TEXT NOT NULL,
    transaction_timestamp  TEXT NOT NULL,
    amount                 REAL NOT NULL CHECK (amount > 0),
    currency               TEXT NOT NULL,
    channel                TEXT NOT NULL CHECK (channel IN ('POS', 'Online', 'ATM', 'Contactless', 'Unknown')),
    is_fraud               INTEGER NOT NULL CHECK (is_fraud IN (0, 1)),
    rule_outlier_flag      INTEGER NOT NULL CHECK (rule_outlier_flag IN (0, 1)),
    rule_velocity_flag     INTEGER NOT NULL CHECK (rule_velocity_flag IN (0, 1)),
    rule_midnight_flag     INTEGER NOT NULL CHECK (rule_midnight_flag IN (0, 1)),
    any_rule_flagged       INTEGER NOT NULL CHECK (any_rule_flagged IN (0, 1)),
    FOREIGN KEY (card_id)     REFERENCES dim_cards(card_id),
    FOREIGN KEY (merchant_id) REFERENCES dim_merchants(merchant_id),
    FOREIGN KEY (date_key)    REFERENCES dim_date(date_key)
);

-- Indexes for Star Schema joins and velocity window queries
CREATE INDEX idx_fact_card_ts   ON fact_transactions(card_id, transaction_timestamp);
CREATE INDEX idx_fact_merchant  ON fact_transactions(merchant_id);
CREATE INDEX idx_fact_date      ON fact_transactions(date_key);
