-- ============================================================================
-- Project #7: Credit Card Transaction and Fraud Pattern Analysis
-- 7 Analytical SQL Queries (SQLite) with Oracle SQL Differences Noted
-- ============================================================================

-- QUERY: q1_overall_fraud_and_rule_kpis
-- Q1: Overall labelled fraud rate vs. combined rule-flagged rate, precision, and recall
-- Oracle difference: SQLite uses CAST(... AS REAL) for float division; Oracle performs float division natively.
SELECT
    COUNT(*) AS total_transactions,
    SUM(is_fraud) AS labelled_fraud_count,
    ROUND(100.0 * SUM(is_fraud) / COUNT(*), 2) AS fraud_rate_pct,
    SUM(any_rule_flagged) AS flagged_count,
    SUM(CASE WHEN any_rule_flagged = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) AS true_positives,
    SUM(CASE WHEN any_rule_flagged = 1 AND is_fraud = 0 THEN 1 ELSE 0 END) AS false_positives,
    SUM(CASE WHEN any_rule_flagged = 0 AND is_fraud = 1 THEN 1 ELSE 0 END) AS false_negatives,
    ROUND(
        100.0 * SUM(CASE WHEN any_rule_flagged = 1 AND is_fraud = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(any_rule_flagged), 0),
        2
    ) AS precision_pct,
    ROUND(
        100.0 * SUM(CASE WHEN any_rule_flagged = 1 AND is_fraud = 1 THEN 1 ELSE 0 END)
        / NULLIF(SUM(is_fraud), 0),
        2
    ) AS recall_pct
FROM fact_transactions;

-- QUERY: q2_fraud_by_channel_and_risk_tier
-- Q2: Fraud and rule-flag breakdown by payment channel and merchant risk tier (JOIN + GROUP BY + CASE)
-- Oracle difference: Identical ANSI SQL; works in both SQLite and Oracle without modification.
SELECT
    f.channel,
    m.risk_tier,
    COUNT(*) AS txn_count,
    ROUND(SUM(f.amount), 2) AS total_amount,
    SUM(f.is_fraud) AS fraud_count,
    ROUND(100.0 * SUM(f.is_fraud) / COUNT(*), 2) AS fraud_rate_pct,
    SUM(f.any_rule_flagged) AS flagged_count,
    CASE
        WHEN 100.0 * SUM(f.is_fraud) / COUNT(*) >= 5.0 THEN 'Critical Risk'
        WHEN 100.0 * SUM(f.is_fraud) / COUNT(*) >= 2.5 THEN 'Elevated Risk'
        ELSE 'Normal Risk'
    END AS segment_risk_status
FROM fact_transactions f
JOIN dim_merchants m ON f.merchant_id = m.merchant_id
GROUP BY f.channel, m.risk_tier
ORDER BY fraud_rate_pct DESC, txn_count DESC;

-- QUERY: q3_velocity_window_check
-- Q3: Card-level rapid repeat velocity check using LAG() window function (<= 600 seconds between adjacent txns)
-- Oracle difference: SQLite uses (julianday(ts) - julianday(prev_ts)) * 86400;
-- Oracle uses EXTRACT(DAY FROM (ts - prev_ts)) * 86400 + EXTRACT(HOUR FROM ...) * 3600 + ... or CAST(ts AS DATE) subtraction * 86400.
WITH card_sequence AS (
    SELECT
        f.transaction_id,
        f.card_id,
        c.card_type,
        f.transaction_timestamp,
        LAG(f.transaction_timestamp) OVER (
            PARTITION BY f.card_id
            ORDER BY f.transaction_timestamp
        ) AS prev_timestamp,
        f.amount,
        f.channel,
        f.is_fraud,
        f.rule_velocity_flag
    FROM fact_transactions f
    JOIN dim_cards c ON f.card_id = c.card_id
),
velocity_calc AS (
    SELECT
        *,
        ROUND((julianday(transaction_timestamp) - julianday(prev_timestamp)) * 86400.0, 1) AS seconds_since_prev
    FROM card_sequence
    WHERE prev_timestamp IS NOT NULL
)
SELECT
    transaction_id,
    card_id,
    card_type,
    prev_timestamp,
    transaction_timestamp,
    seconds_since_prev,
    amount,
    channel,
    is_fraud,
    rule_velocity_flag
FROM velocity_calc
WHERE seconds_since_prev <= 600
ORDER BY seconds_since_prev ASC, transaction_timestamp ASC;

-- QUERY: q4_midnight_boundary_analysis
-- Q4: Midnight boundary window (23:55-00:05) vs. regular hours comparison (CASE + GROUP BY)
-- Oracle difference: SQLite uses strftime('%H:%M', transaction_timestamp);
-- Oracle uses TO_CHAR(transaction_timestamp, 'HH24:MI').
SELECT
    CASE
        WHEN strftime('%H:%M', transaction_timestamp) >= '23:55'
          OR strftime('%H:%M', transaction_timestamp) <= '00:05'
        THEN 'Midnight Window (23:55-00:05)'
        ELSE 'Regular Hours'
    END AS time_window,
    COUNT(*) AS txn_count,
    ROUND(AVG(amount), 2) AS avg_amount,
    SUM(is_fraud) AS labelled_fraud,
    ROUND(100.0 * SUM(is_fraud) / COUNT(*), 2) AS fraud_rate_pct,
    SUM(rule_midnight_flag) AS midnight_rule_flagged
FROM fact_transactions
GROUP BY time_window
ORDER BY fraud_rate_pct DESC;

-- QUERY: q5_top_merchants_by_fraud
-- Q5: Top 10 merchants ranked by labelled fraud count and fraud exposure (JOIN + GROUP BY)
-- Oracle difference: SQLite uses LIMIT 10; Oracle 12c+ uses FETCH FIRST 10 ROWS ONLY (or ROWNUM <= 10 in a subquery).
SELECT
    m.merchant_id,
    m.merchant_name,
    m.merchant_category,
    m.city,
    m.risk_tier,
    COUNT(f.transaction_id) AS total_txns,
    SUM(f.is_fraud) AS fraud_txns,
    ROUND(100.0 * SUM(f.is_fraud) / COUNT(f.transaction_id), 2) AS fraud_rate_pct,
    ROUND(SUM(CASE WHEN f.is_fraud = 1 THEN f.amount ELSE 0 END), 2) AS fraud_amount_exposure
FROM fact_transactions f
JOIN dim_merchants m ON f.merchant_id = m.merchant_id
GROUP BY m.merchant_id, m.merchant_name, m.merchant_category, m.city, m.risk_tier
HAVING SUM(f.is_fraud) > 0
ORDER BY fraud_txns DESC, fraud_amount_exposure DESC
LIMIT 10;

-- QUERY: q6_daily_and_weekend_trend
-- Q6: Monthly and weekday/weekend fraud trend using dim_date (JOIN + GROUP BY + CASE)
-- Oracle difference: Identical ANSI SQL; works in both SQLite and Oracle.
SELECT
    d.year,
    d.month,
    CASE WHEN d.is_weekend = 1 THEN 'Weekend' ELSE 'Weekday' END AS day_type,
    COUNT(f.transaction_id) AS txn_count,
    ROUND(SUM(f.amount), 2) AS total_volume,
    SUM(f.is_fraud) AS fraud_count,
    SUM(f.any_rule_flagged) AS flagged_count,
    ROUND(100.0 * SUM(f.is_fraud) / COUNT(f.transaction_id), 2) AS fraud_rate_pct
FROM fact_transactions f
JOIN dim_date d ON f.date_key = d.date_key
GROUP BY d.year, d.month, day_type
ORDER BY d.year, d.month, day_type;

-- QUERY: q7_rule_level_precision_recall
-- Q7: Individual rule performance comparison (Rule 1 Outlier, Rule 2 Velocity, Rule 3 Midnight)
-- Oracle difference: Oracle requires FROM DUAL for standalone SELECTs in UNION ALL blocks.
SELECT
    'Rule 1: Amount Outlier' AS rule_name,
    SUM(rule_outlier_flag) AS flagged_count,
    SUM(CASE WHEN rule_outlier_flag = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) AS true_positives,
    ROUND(100.0 * SUM(CASE WHEN rule_outlier_flag = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) / NULLIF(SUM(rule_outlier_flag), 0), 2) AS precision_pct,
    ROUND(100.0 * SUM(CASE WHEN rule_outlier_flag = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) / NULLIF(SUM(is_fraud), 0), 2) AS recall_pct
FROM fact_transactions
UNION ALL
SELECT
    'Rule 2: Velocity Check' AS rule_name,
    SUM(rule_velocity_flag) AS flagged_count,
    SUM(CASE WHEN rule_velocity_flag = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) AS true_positives,
    ROUND(100.0 * SUM(CASE WHEN rule_velocity_flag = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) / NULLIF(SUM(rule_velocity_flag), 0), 2) AS precision_pct,
    ROUND(100.0 * SUM(CASE WHEN rule_velocity_flag = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) / NULLIF(SUM(is_fraud), 0), 2) AS recall_pct
FROM fact_transactions
UNION ALL
SELECT
    'Rule 3: Midnight Anomaly' AS rule_name,
    SUM(rule_midnight_flag) AS flagged_count,
    SUM(CASE WHEN rule_midnight_flag = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) AS true_positives,
    ROUND(100.0 * SUM(CASE WHEN rule_midnight_flag = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) / NULLIF(SUM(rule_midnight_flag), 0), 2) AS precision_pct,
    ROUND(100.0 * SUM(CASE WHEN rule_midnight_flag = 1 AND is_fraud = 1 THEN 1 ELSE 0 END) / NULLIF(SUM(is_fraud), 0), 2) AS recall_pct
FROM fact_transactions;
