-- ============================================================================
-- Project #7: Credit Card Transaction and Fraud Pattern Analysis
-- Star Schema DDL for Oracle SQL (sql/schema_oracle.sql)
-- Compatible with Oracle 11g / 12c / 19c / 21c / 23c
-- ============================================================================

-- Safely drop existing tables in reverse dependency order (ignores ORA-00942)
BEGIN
    FOR t IN (
        SELECT table_name
        FROM user_tables
        WHERE table_name IN ('FACT_TRANSACTIONS', 'DIM_DATE', 'DIM_MERCHANTS', 'DIM_CARDS')
    ) LOOP
        EXECUTE IMMEDIATE 'DROP TABLE ' || t.table_name || ' CASCADE CONSTRAINTS';
    END LOOP;
END;
/

-- ----------------------------------------------------------------------------
-- 1. Dimension: Cards (200 rows)
-- ----------------------------------------------------------------------------
CREATE TABLE dim_cards (
    card_id       VARCHAR2(15)   NOT NULL,
    customer_id   VARCHAR2(15)   NOT NULL,
    card_type     VARCHAR2(30)   NOT NULL,
    credit_limit  NUMBER(12, 2)  NOT NULL,
    home_city     VARCHAR2(30)   NOT NULL,
    issue_date    DATE           NOT NULL,
    CONSTRAINT pk_dim_cards          PRIMARY KEY (card_id),
    CONSTRAINT chk_cards_limit       CHECK (credit_limit > 0)
);

-- ----------------------------------------------------------------------------
-- 2. Dimension: Merchants (60 rows)
-- ----------------------------------------------------------------------------
CREATE TABLE dim_merchants (
    merchant_id        VARCHAR2(15)  NOT NULL,
    merchant_name      VARCHAR2(50)  NOT NULL,
    merchant_category  VARCHAR2(30)  NOT NULL,
    city               VARCHAR2(30)  NOT NULL,
    risk_tier          VARCHAR2(10)  NOT NULL,
    CONSTRAINT pk_dim_merchants      PRIMARY KEY (merchant_id),
    CONSTRAINT chk_merchants_tier    CHECK (risk_tier IN ('Low', 'Medium', 'High'))
);

-- ----------------------------------------------------------------------------
-- 3. Dimension: Date (90 rows)
-- ----------------------------------------------------------------------------
CREATE TABLE dim_date (
    date_key     VARCHAR2(15)  NOT NULL,
    full_date    DATE          NOT NULL,
    day_of_week  VARCHAR2(15)  NOT NULL,
    month        NUMBER(2)     NOT NULL,
    year         NUMBER(4)     NOT NULL,
    is_weekend   NUMBER(1)     NOT NULL,
    CONSTRAINT pk_dim_date           PRIMARY KEY (date_key),
    CONSTRAINT chk_date_month        CHECK (month BETWEEN 1 AND 12),
    CONSTRAINT chk_date_year         CHECK (year >= 2000),
    CONSTRAINT chk_date_weekend      CHECK (is_weekend IN (0, 1))
);

-- ----------------------------------------------------------------------------
-- 4. Fact: Transactions (9,990 cleaned rows)
-- ----------------------------------------------------------------------------
CREATE TABLE fact_transactions (
    transaction_id         VARCHAR2(20)   NOT NULL,
    card_id                VARCHAR2(15)   NOT NULL,
    merchant_id            VARCHAR2(15)   NOT NULL,
    date_key               VARCHAR2(15)   NOT NULL,
    transaction_timestamp  TIMESTAMP      NOT NULL,
    amount                 NUMBER(12, 2)  NOT NULL,
    currency               VARCHAR2(5)    NOT NULL,
    channel                VARCHAR2(20)   NOT NULL,
    is_fraud               NUMBER(1)      NOT NULL,
    rule_outlier_flag      NUMBER(1)      NOT NULL,
    rule_velocity_flag     NUMBER(1)      NOT NULL,
    rule_midnight_flag     NUMBER(1)      NOT NULL,
    any_rule_flagged       NUMBER(1)      NOT NULL,
    CONSTRAINT pk_fact_transactions  PRIMARY KEY (transaction_id),
    CONSTRAINT fk_fact_card          FOREIGN KEY (card_id)     REFERENCES dim_cards(card_id),
    CONSTRAINT fk_fact_merchant      FOREIGN KEY (merchant_id) REFERENCES dim_merchants(merchant_id),
    CONSTRAINT fk_fact_date          FOREIGN KEY (date_key)    REFERENCES dim_date(date_key),
    CONSTRAINT chk_fact_amount       CHECK (amount > 0),
    CONSTRAINT chk_fact_channel      CHECK (channel IN ('POS', 'Online', 'ATM', 'Contactless', 'Unknown')),
    CONSTRAINT chk_fact_is_fraud     CHECK (is_fraud IN (0, 1)),
    CONSTRAINT chk_fact_outlier      CHECK (rule_outlier_flag IN (0, 1)),
    CONSTRAINT chk_fact_velocity     CHECK (rule_velocity_flag IN (0, 1)),
    CONSTRAINT chk_fact_midnight     CHECK (rule_midnight_flag IN (0, 1)),
    CONSTRAINT chk_fact_any_rule     CHECK (any_rule_flagged IN (0, 1))
);

-- ----------------------------------------------------------------------------
-- 5. Indexes for Star Schema Joins & Velocity Window Queries (LAG / OVER)
-- ----------------------------------------------------------------------------
CREATE INDEX idx_fact_card_ts   ON fact_transactions (card_id, transaction_timestamp);
CREATE INDEX idx_fact_merchant  ON fact_transactions (merchant_id);
CREATE INDEX idx_fact_date      ON fact_transactions (date_key);
