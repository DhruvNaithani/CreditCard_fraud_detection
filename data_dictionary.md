# Data Dictionary — Credit Card Transaction and Fraud Pattern Analysis

This document defines the schema, data types, descriptions, and validation rules for the raw and cleaned dataset tables (`transactions`, `merchants`, and `cards`).

| Table | Column | Type | Description | Example / Rule |
| :--- | :--- | :--- | :--- | :--- |
| `transactions` | `transaction_id` | String (`VARCHAR2(20)`) | Unique identifier for each credit card transaction | `TXN_000001`; Primary Key, non-null, deduplicated |
| `transactions` | `card_id` | String (`VARCHAR2(15)`) | Identifier of the card used for the transaction | `CARD_0042`; Foreign Key referencing `cards(card_id)`, non-null |
| `transactions` | `merchant_id` | String (`VARCHAR2(15)`) | Identifier of the merchant where the transaction occurred | `MERCH_015`; Foreign Key referencing `merchants(merchant_id)`, non-null |
| `transactions` | `transaction_timestamp` | Datetime (`TIMESTAMP`) | Date and time when the transaction took place | `2025-01-10 23:58:12`; `YYYY-MM-DD HH:MM:SS`, used for velocity & midnight checks |
| `transactions` | `amount` | Float (`NUMBER(12,2)`) | Monetary value of the transaction | `2450.75`; Must be `> 0` after cleaning (nulls/negatives logged & fixed) |
| `transactions` | `currency` | String (`VARCHAR2(5)`) | Three-letter ISO currency code for the transaction | `INR`; Fixed/standardized uppercase |
| `transactions` | `channel` | String (`VARCHAR2(20)`) | Payment channel used to execute the transaction | `Online`; Standardized to `POS`, `Online`, `ATM`, `Contactless` (trimmed/title-cased) |
| `transactions` | `is_fraud` | Integer (`NUMBER(1)`) | Ground-truth fraud label (`1` = Fraud, `0` = Legitimate) | `0` or `1`; Binary `CHECK (is_fraud IN (0, 1))`, imbalanced (~2.5% `1`) |
| `merchants` | `merchant_id` | String (`VARCHAR2(15)`) | Unique identifier for each merchant | `MERCH_001`; Primary Key, non-null |
| `merchants` | `merchant_name` | String (`VARCHAR2(50)`) | Display name of the merchant | `Merchant_001_Groc`; Non-null string |
| `merchants` | `merchant_category` | String (`VARCHAR2(30)`) | Business category of the merchant | `Grocery`; Standardized to `Grocery`, `Electronics`, `Travel`, `Dining`, `Fuel`, `Retail` |
| `merchants` | `city` | String (`VARCHAR2(30)`) | City where the merchant is located | `Mumbai`; Non-null, title-cased |
| `merchants` | `risk_tier` | String (`VARCHAR2(10)`) | Assigned fraud risk level of the merchant | `Medium`; Allowed values: `Low`, `Medium`, `High` |
| `cards` | `card_id` | String (`VARCHAR2(15)`) | Unique identifier for each credit card | `CARD_0001`; Primary Key, non-null |
| `cards` | `customer_id` | String (`VARCHAR2(15)`) | Identifier of the cardholder/customer | `CUST_1045`; Non-null |
| `cards` | `card_type` | String (`VARCHAR2(30)`) | Product tier or network of the credit card | `Visa Platinum`; e.g., `Visa Platinum`, `Mastercard Gold`, `RuPay Select`, `Visa Classic` |
| `cards` | `credit_limit` | Float (`NUMBER(12,2)`) | Maximum authorized credit limit on the card | `150000.00`; Must be `> 0` after cleaning |
| `cards` | `home_city` | String (`VARCHAR2(30)`) | Registered home city of the cardholder | `Bengaluru`; Imputed/flagged if missing in raw data |
| `cards` | `issue_date` | Date (`DATE`) | Date the credit card was issued | `2023-06-15`; Format `YYYY-MM-DD`, non-null |
