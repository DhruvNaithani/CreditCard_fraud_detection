# Credit Card Transaction & Fraud Pattern Analysis

> **Domain:** Banking & Finance (Project #7)  
> **Tech Stack:** Python (`pandas`, `NumPy`, `Matplotlib`, `Streamlit`), SQLite & Oracle SQL, Power BI  
> **Pipeline Status:** End-to-End Implemented & Verified (`20/20` Integrity Tests Passing)

An end-to-end financial analytics and rule-based fraud detection pipeline that cleans raw transaction logs, resolves edge-case anomalies, models transactions into a **Star Schema**, evaluates **3 complementary fraud rules** (statistical outlier, rapid card velocity, and midnight-boundary anomaly), and surfaces results in SQL reports, Jupyter notebooks, Streamlit, and Power BI.

---

## 1. Problem

Raw credit card transaction logs are notoriously difficult to analyze reliably due to three core challenges:

1. **Severe Class Imbalance:** Fraud accounts for only **~3%** of transactions (`296` out of `9,990` clean records), making naive accuracy metrics misleading and requiring **Precision** and **Recall** evaluation.
2. **Data-Quality Anomalies:** Raw feeds contain **150 exact duplicate transactions**, missing amounts (`50` rows), negative/zero amounts (`40` rows), missing channels (`99` rows), invalid negative credit limits, missing cardholder cities, and inconsistent text casing/whitespace (`944` channel values, `9` merchant categories).
3. **Midnight Boundary & Velocity Evasion:** Fraudsters frequently split rapid bursts across midnight (`23:57–23:59` followed by `00:01–00:03`), which evade simple calendar-day aggregations and require continuous timestamp window functions (`LAG` / `LEAD`).

**Objective:** Build a reproducible, auditable Star-Schema pipeline that cleans and logs all anomalies, detects suspicious transactions using Python and SQL rules, reconciles Python totals against SQLite, and delivers interactive analyst dashboards.

---

## 2. Key Results (Verified Metrics)

All metrics below are reconciled identically across Python (`src/clean_and_flag.py`), SQLite (`sql/queries.sql`), `reports/kpis.json`, and `tests/test_pipeline.py` (`20/20 PASS`):

### Overall Pipeline & Detection KPIs

| Metric | Verified Value |
| :--- | :--- |
| **Raw Transactions Ingested** | `10,230` (`240` duplicate/invalid rows removed) |
| **Clean Transactions (`fact_transactions`)** | `9,990` |
| **Total Transaction Volume** | `₹35,407,828.37` INR |
| **Labelled Fraud (`is_fraud = 1`)** | `296` (`2.96%` fraud rate) |
| **Labelled Fraud Exposure** | `₹15,504,989.31` INR |
| **Combined Rule-Flagged (`any_rule_flagged = 1`)** | `344` (`3.44%` flagged rate) |
| **Confusion Matrix (Combined)** | `258` TP \| `86` FP \| `38` FN |
| **Combined Precision** | **`75.00%`** |
| **Combined Recall** | **`87.16%`** |

### Rule-by-Rule Performance

| Fraud Rule | Logic Summary | Flagged | True Positives | Precision | Recall |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **Rule 1: Amount Outlier** | Amount Z-score `> 2.0` | `235` | `221` | `94.04%` | `74.66%` |
| **Rule 2: Velocity Check** | Same-card txn gap `<= 600s` (10 min) | `135` | `58` | `42.96%` | `19.59%` |
| **Rule 3: Midnight Anomaly** | `23:55–00:05` & (`amount >= ₹8,000` or velocity `<= 600s`) | `85` | `61` | `71.76%` | `20.61%` |
| **Combined (`any_rule_flagged`)** | Any of Rules 1–3 triggered | **`344`** | **`258`** | **`75.00%`** | **`87.16%`** |

### Midnight Window vs. Regular Hours (`q4_midnight_boundary_analysis.csv`)

| Time Window | Transactions | Avg Amount (INR) | Labelled Fraud | Fraud Rate | Midnight Rule Flagged |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Midnight Window (`23:55–00:05`)** | `145` | `₹13,280.87` | `61` | **`42.07%`** | `85` |
| **Regular Hours** | `9,845` | `₹3,400.92` | `235` | `2.39%` | `0` |

---

## 3. Folder Structure Tree

```text
creditcard_fraud_detection/
├── app/
│   └── streamlit_app.py                  # Interactive Streamlit dashboard (KPI tiles, Altair charts, filters)
├── assets/                               # Dashboard & Power BI model screenshots (Streamlit dark UI & Power BI)
├── data/
│   ├── raw/                              # Raw synthetic CSVs (cards.csv, merchants.csv, transactions.csv)
│   ├── clean/                            # Star-schema CSVs (dim_cards, dim_merchants, dim_date, fact_transactions)
│   │                                     # + data_quality_log.csv (8 logged cleaning events)
│   └── fraud_analysis.db                 # SQLite database populated from data/clean/
├── notebooks/
│   └── fraud_analysis.ipynb              # Executed exploratory analysis & SQLite reconciliation notebook
├── powerbi/
│   ├── creditcard_fraud_detection_.pbix   # Power BI interactive dashboard
│   └── creditcard_fraud_detection_(!).pdf # Exported Power BI report PDF
├── reports/
│   ├── charts/                           # 4 publication-style PNG charts (01–04)
│   ├── sql_results/                      # 7 CSV exports from sql/queries.sql (q1–q7)
│   ├── er_diagram.png                    # Star-schema Entity-Relationship diagram
│   ├── kpis.json                         # Machine-readable overall, rule, segment & merchant KPIs
│   └── test_results.csv                  # Automated 20/20 PASS pipeline verification results
├── sql/
│   ├── schema.sql                        # SQLite Star-Schema DDL (PK, FK, CHECK constraints)
│   ├── schema_oracle.sql                 # Oracle SQL Star-Schema DDL equivalent
│   └── queries.sql                       # 7 analytical & window-function queries (q1–q7)
├── src/
│   ├── generate_data.py                  # Deterministic synthetic dataset generator (SEED=42)
│   ├── clean_and_flag.py                 # Cleaning, audit logging, star-schema export & fraud flags
│   ├── load_and_query.py                 # SQLite loader & named SQL query runner
│   └── generate_kpis_and_charts.py       # KPI JSON & Matplotlib chart generator
├── tests/
│   └── test_pipeline.py                  # 20 automated data-integrity & Python-vs-SQL reconciliation tests
├── data_dictionary.md                    # Column-level schema, types & validation rules
├── scripts.md                            # Supporting pipeline command notes
└── README.md                             # Project documentation & runbook
```

---

## 4. How to Run in 5 Steps

> **Prerequisites:** Python 3.10+ with `pandas`, `numpy`, `matplotlib`, and `streamlit` installed (plus `jupyter`/`nbconvert` if re-running the notebook). Run all commands from the repository root.

1. **Generate Raw Synthetic Data**
   ```bash
   python src/generate_data.py
   ```
   Creates `data/raw/cards.csv` (`200` rows), `merchants.csv` (`60` rows), and `transactions.csv` (`10,230` rows with injected duplicates, nulls, invalid amounts, and midnight bursts).

2. **Clean Data, Log Anomalies & Apply Fraud Rules**
   ```bash
   python src/clean_and_flag.py
   ```
   Deduplicates, standardizes text, resolves missing/invalid values, logs `8` cleaning events to `data/clean/data_quality_log.csv`, computes the 3 fraud flags, and exports Star-Schema CSVs to `data/clean/`.

3. **Load Star Schema into SQLite & Run Analytical Queries**
   ```bash
   python src/load_and_query.py
   ```
   Initializes `data/fraud_analysis.db` using `sql/schema.sql`, loads all 4 tables, and runs all 7 named queries in `sql/queries.sql` into `reports/sql_results/`. *(For Oracle deployments, use `sql/schema_oracle.sql`.)*

4. **Generate KPIs, Charts & Run Automated Pipeline Tests**
   ```bash
   python src/generate_kpis_and_charts.py
   python tests/test_pipeline.py
   ```
   Exports `reports/kpis.json` and 4 PNG charts in `reports/charts/`, then runs `20` automated checks verifying primary keys, non-nulls, value domains, foreign keys, and Python-vs-SQL reconciliation (`reports/test_results.csv`).

5. **Launch the Interactive Dashboard (or Open Notebook / Power BI)**
   ```bash
   python -m streamlit run app/streamlit_app.py
   ```
   Opens the interactive Streamlit dashboard with dynamic sidebar filters, 4 KPI tiles, 3 Altair charts, and flagged-transaction previews. You can also explore `notebooks/fraud_analysis.ipynb` or open `powerbi/creditcard_fraud_detection_.pbix`.

---

## 5. Data Source

The dataset is a **deterministic synthetic banking dataset** (`SEED = 42` in `src/generate_data.py`), designed to model real-world card-fraud patterns and data-engineering edge cases while supporting Star-Schema joins (`reports/er_diagram.png` and `data_dictionary.md`):

| Table | File (`data/clean/`) | Clean Rows | Key Columns |
| :--- | :--- | :---: | :--- |
| **`FACT_TRANSACTIONS`** | `fact_transactions.csv` | `9,990` | `transaction_id` (PK), `card_id` (FK), `merchant_id` (FK), `date_key` (FK), `transaction_timestamp`, `amount`, `currency`, `channel`, `is_fraud`, `rule_outlier_flag`, `rule_midnight_flag`, `rule_velocity_flag`, `any_rule_flagged` |
| **`DIM_CARDS`** | `dim_cards.csv` | `200` | `card_id` (PK), `customer_id`, `card_type`, `credit_limit`, `home_city`, `issue_date` |
| **`DIM_MERCHANTS`** | `dim_merchants.csv` | `60` | `merchant_id` (PK), `merchant_name`, `merchant_category`, `city`, `risk_tier` |
| **`DIM_DATE`** | `dim_date.csv` | `90` | `date_key` (PK, `YYYYMMDD`), `full_date`, `day_of_week`, `month`, `year`, `is_weekend` |

- **Raw Fraud Patterns Injected:** High-amount outliers (`₹45,000–₹120,000`), elevated-risk `Online` transactions (`₹15,000–₹40,000`), and `40` cross-midnight velocity bursts (`30` fraudulent, `10` legitimate) occurring between `23:57–23:59` and `00:01–00:03`.

---

## 6. Assumptions

### Modelling Assumptions
- **Star-Schema Grain:** One row in `fact_transactions` represents one unique, validated credit card transaction (`transaction_id`).
- **Date Surrogate Key & Currency:** `date_key` uses `YYYYMMDD` integers derived from `transaction_timestamp`; all monetary amounts are denominated in `INR`.
- **Evaluation Ground Truth:** `is_fraud` (`0`/`1`) serves strictly as the post-hoc ground-truth label for precision/recall evaluation and is never used as an input to any detection rule.

### Cleaning Assumptions
- **Deduplication (`keep='first'`):** Exact duplicate rows (`150` rows) and duplicate `transaction_id`s keep the first occurrence rather than aggregating, assuming duplicates reflect upstream ingestion retries.
- **Invalid/Missing Amounts:** Transactions with null `amount` (`50` rows) or `amount <= 0` (`40` rows) are excluded rather than imputed so monetary distributions and `CHECK (amount > 0)` constraints are not distorted by fabricated values.
- **Dimension & Text Imputation:** Non-positive `credit_limit` (`1` card) is imputed with the median of valid card limits (`₹150,000.00`), missing `home_city` (`1` card) and `channel` (`99` transactions) are labelled `'Unknown'`, and `channel` / `merchant_category` strings are whitespace-trimmed and case-normalized.

### Rule-Threshold Assumptions
- **Rule 1 (`Z-score > 2.0`):** Uses global sample mean and standard deviation (`ddof=1`) across cleaned transactions rather than per-card history, avoiding cold-start noise on low-volume cards while achieving `94.04%` precision.
- **Rule 2 (`<= 600` seconds):** Defines rapid velocity using adjacent transactions on the same `card_id` within a 10-minute window (`LAG`/`LEAD`), capturing cross-day bursts regardless of calendar date resets.
- **Rule 3 (`23:55–00:05` & `amount >= ₹8,000` or velocity `<= 600s`):** Combines a strict 10-minute midnight boundary window with a minimum amount/velocity filter to avoid flagging routine low-value midnight purchases.
- **Combined Rule (`OR` Union):** Flagging a transaction when *any* of the 3 rules fires prioritizes high recall (`87.16%`) over single-rule conservatism, suitable for tiered analyst review / step-up OTP workflows.

---

## 7. Dashboards & Analytical Charts

### Interactive Streamlit Dashboard (Dark Theme)
- **Full Star-Schema Overview (`9,990` Transactions | `75.00%` Precision / `87.16%` Recall):**

  ![Streamlit Dashboard Overview](assets/Screenshot%202026-12-13%20172846.png)

- **Filtered Fraud Slice (`Jan 2025` — Labelled Fraud Only):**

  ![Streamlit Dashboard Filtered View](assets/Screenshot%202026-12-13%20194400.png)

- **Daily Fraud Trend, Midnight Window & Top Flagged Transactions Table:**

  ![Streamlit Daily Trend and Flagged Table](assets/Screenshot%202026-12-13%20194506.png)

### Power BI Dashboard & Star-Schema Model
- **Executive KPI Overview & Slicers (`risk_tier`, `card_type`, `full_date`):**

  ![Power BI Executive Overview](assets/Screenshot%202026-12-13%20194528.png)

- **Category, Risk Tier, City & Card-Type Fraud Breakdown:**

  ![Power BI Segment Breakdown](assets/Screenshot%202026-12-13%20194547.png)
   
- **Power BI Star-Schema Model View:**

  ![Power BI Star Schema Model](assets/Screenshot%202026-12-13%20162333.png)

### Analytical Charts (`reports/charts/`) & ER Diagram
- **Rule-by-Rule Precision vs. Recall:**

  ![Rule Precision vs Recall](reports/charts/01_rule_precision_recall.png)

- **Fraud Rate by Channel & Merchant Risk Tier:**

  ![Fraud by Channel and Risk Tier](reports/charts/02_fraud_by_channel_risk.png)

- **Midnight Boundary (`23:55–00:05`) vs. Regular Hours:**

  ![Midnight vs Regular Hours](reports/charts/03_midnight_vs_regular_hours.png)

- **Top Merchants by Fraud Exposure:**

  ![Top Merchants Exposure](reports/charts/04_top_merchants_exposure.png)

- **Star-Schema ER Diagram:**

  ![Star Schema ER Diagram](reports/er_diagram.png)
