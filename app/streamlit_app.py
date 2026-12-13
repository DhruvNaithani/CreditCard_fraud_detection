"""Interactive Streamlit Dashboard for Credit Card Fraud Pattern Analysis.

Reads cleaned Star-Schema tables from `data/clean/` (`fact_transactions.csv`,
`dim_merchants.csv`, `dim_cards.csv`, `dim_date.csv`), applies interactive
sidebar filters, and renders dynamic KPI tiles, Altair visualizations, and a
flagged-transactions preview table.
"""

from datetime import date
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CLEAN_DIR = PROJECT_ROOT / "data" / "clean"

RULE_DEFINITIONS = [
    ("Rule 1: Amount Outlier", "rule_outlier_flag"),
    ("Rule 2: Velocity Check", "rule_velocity_flag"),
    ("Rule 3: Midnight Anomaly", "rule_midnight_flag"),
    ("Combined (Any Rule)", "any_rule_flagged"),
]

RISK_TIER_ORDER = ["Low", "Medium", "High"]


@st.cache_data
def load_star_schema() -> pd.DataFrame:
    """Load and join cleaned fact and dimension tables into a star-schema view."""
    fact_df = pd.read_csv(CLEAN_DIR / "fact_transactions.csv")
    merchants_df = pd.read_csv(CLEAN_DIR / "dim_merchants.csv")
    cards_df = pd.read_csv(CLEAN_DIR / "dim_cards.csv")
    date_df = pd.read_csv(CLEAN_DIR / "dim_date.csv")

    merged = (
        fact_df.merge(
            merchants_df.rename(columns={"city": "merchant_city"}),
            on="merchant_id",
            how="left",
        )
        .merge(cards_df, on="card_id", how="left")
        .merge(date_df, on="date_key", how="left")
    )

    merged["transaction_timestamp"] = pd.to_datetime(merged["transaction_timestamp"])
    merged["full_date"] = pd.to_datetime(merged["full_date"]).dt.date

    minutes_of_day = (
        merged["transaction_timestamp"].dt.hour * 60
        + merged["transaction_timestamp"].dt.minute
    )
    merged["is_midnight_window"] = (minutes_of_day >= 23 * 60 + 55) | (
        minutes_of_day <= 5
    )
    merged["time_window"] = merged["is_midnight_window"].map(
        {True: "Midnight Window (23:55-00:05)", False: "Regular Hours"}
    )
    return merged


def filter_transactions(
    df: pd.DataFrame,
    start_date: date,
    end_date: date,
    channels: list[str],
    risk_tiers: list[str],
    status_filter: str,
) -> pd.DataFrame:
    """Apply sidebar filters to the joined star-schema DataFrame."""
    mask = (
        (df["full_date"] >= start_date)
        & (df["full_date"] <= end_date)
        & (df["channel"].isin(channels))
        & (df["risk_tier"].isin(risk_tiers))
    )
    if status_filter == "Flagged Only (any_rule_flagged == 1)":
        mask &= df["any_rule_flagged"] == 1
    elif status_filter == "Labelled Fraud Only (is_fraud == 1)":
        mask &= df["is_fraud"] == 1
    return df.loc[mask].copy()


def compute_overall_kpis(df: pd.DataFrame) -> dict[str, float | int]:
    """Compute top-row KPI metrics with safe zero-division handling."""
    total_txns = int(len(df))
    total_volume = float(df["amount"].sum()) if total_txns else 0.0
    fraud_count = int(df["is_fraud"].sum()) if total_txns else 0
    flagged_count = int(df["any_rule_flagged"].sum()) if total_txns else 0

    tp = (
        int(((df["any_rule_flagged"] == 1) & (df["is_fraud"] == 1)).sum())
        if total_txns
        else 0
    )
    fp = flagged_count - tp
    fn = fraud_count - tp

    fraud_rate_pct = (100.0 * fraud_count / total_txns) if total_txns else 0.0
    flagged_rate_pct = (100.0 * flagged_count / total_txns) if total_txns else 0.0
    precision_pct = (100.0 * tp / flagged_count) if flagged_count else 0.0
    recall_pct = (100.0 * tp / fraud_count) if fraud_count else 0.0

    return {
        "total_transactions": total_txns,
        "total_volume_inr": round(total_volume, 2),
        "labelled_fraud_count": fraud_count,
        "fraud_rate_pct": round(fraud_rate_pct, 2),
        "flagged_count": flagged_count,
        "flagged_rate_pct": round(flagged_rate_pct, 2),
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": fn,
        "precision_pct": round(precision_pct, 2),
        "recall_pct": round(recall_pct, 2),
    }


def compute_rule_performance(df: pd.DataFrame) -> pd.DataFrame:
    """Compute Precision (%) and Recall (%) per rule and for the combined flag."""
    total_fraud = int(df["is_fraud"].sum()) if len(df) else 0
    rows = []
    for rule_name, col in RULE_DEFINITIONS:
        flagged = int(df[col].sum()) if len(df) else 0
        tp = int(((df[col] == 1) & (df["is_fraud"] == 1)).sum()) if len(df) else 0
        precision = round(100.0 * tp / flagged, 2) if flagged else 0.0
        recall = round(100.0 * tp / total_fraud, 2) if total_fraud else 0.0
        rows.append(
            {
                "Rule": rule_name,
                "Flagged": flagged,
                "True Positives": tp,
                "Precision (%)": precision,
                "Recall (%)": recall,
            }
        )
    return pd.DataFrame(rows)


def render_rule_chart(rule_df: pd.DataFrame) -> alt.Chart:
    """Render Chart 1: grouped bar chart comparing Precision vs. Recall by rule."""
    long_df = rule_df.melt(
        id_vars=["Rule", "Flagged", "True Positives"],
        value_vars=["Precision (%)", "Recall (%)"],
        var_name="Metric",
        value_name="Percentage",
    )
    rule_order = [r[0] for r in RULE_DEFINITIONS]

    return (
        alt.Chart(long_df)
        .mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
        .encode(
            x=alt.X("Rule:N", sort=rule_order, title=None, axis=alt.Axis(labelAngle=-12)),
            xOffset=alt.XOffset("Metric:N"),
            y=alt.Y("Percentage:Q", scale=alt.Scale(domain=[0, 105]), title="Percentage (%)"),
            color=alt.Color(
                "Metric:N",
                scale=alt.Scale(
                    domain=["Precision (%)", "Recall (%)"],
                    range=["#1E3A8A", "#0F766E"],
                ),
                legend=alt.Legend(orient="top", title=None),
            ),
            tooltip=[
                alt.Tooltip("Rule:N"),
                alt.Tooltip("Metric:N"),
                alt.Tooltip("Percentage:Q", format=".2f"),
                alt.Tooltip("Flagged:Q", format=","),
                alt.Tooltip("True Positives:Q", format=","),
            ],
        )
        .properties(height=340, title="Chart 1: Rule-by-Rule Precision vs. Recall")
    )


def render_channel_risk_heatmap(df: pd.DataFrame) -> alt.LayerChart:
    """Render Chart 2: Fraud Rate (%) heatmap by Payment Channel and Risk Tier."""
    grouped = (
        df.groupby(["channel", "risk_tier"], as_index=False)
        .agg(
            txn_count=("transaction_id", "count"),
            fraud_count=("is_fraud", "sum"),
            flagged_count=("any_rule_flagged", "sum"),
        )
    )
    grouped["fraud_rate_pct"] = (
        100.0 * grouped["fraud_count"] / grouped["txn_count"]
    ).round(2)
    grouped["label"] = grouped["fraud_rate_pct"].map(lambda v: f"{v:.2f}%")

    base = alt.Chart(grouped).encode(
        x=alt.X("risk_tier:N", sort=RISK_TIER_ORDER, title="Merchant Risk Tier"),
        y=alt.Y("channel:N", title="Payment Channel"),
    )

    heatmap = base.mark_rect(cornerRadius=4).encode(
        color=alt.Color(
            "fraud_rate_pct:Q",
            scale=alt.Scale(scheme="orangered"),
            title="Fraud Rate (%)",
        ),
        tooltip=[
            alt.Tooltip("channel:N", title="Channel"),
            alt.Tooltip("risk_tier:N", title="Risk Tier"),
            alt.Tooltip("txn_count:Q", title="Transactions", format=","),
            alt.Tooltip("fraud_count:Q", title="Labelled Fraud", format=","),
            alt.Tooltip("flagged_count:Q", title="Rule Flagged", format=","),
            alt.Tooltip("fraud_rate_pct:Q", title="Fraud Rate (%)", format=".2f"),
        ],
    )

    text = base.mark_text(fontWeight="bold", fontSize=11).encode(
        text="label:N",
        color=alt.condition(
            alt.datum.fraud_rate_pct > grouped["fraud_rate_pct"].max() * 0.55,
            alt.value("white"),
            alt.value("#0F172A"),
        ),
    )

    return (heatmap + text).properties(
        height=340, title="Chart 2: Fraud Rate (%) by Channel & Merchant Risk Tier"
    )


def render_daily_trend_chart(df: pd.DataFrame) -> alt.Chart:
    """Render Chart 3: Daily transaction volume vs. labelled fraud & flagged trend."""
    daily = (
        df.groupby("full_date", as_index=False)
        .agg(
            total_txns=("transaction_id", "count"),
            labelled_fraud=("is_fraud", "sum"),
            rule_flagged=("any_rule_flagged", "sum"),
            midnight_txns=("is_midnight_window", "sum"),
        )
        .sort_values("full_date")
    )
    daily["full_date_dt"] = pd.to_datetime(daily["full_date"])

    long_daily = daily.melt(
        id_vars=["full_date_dt", "total_txns", "midnight_txns"],
        value_vars=["labelled_fraud", "rule_flagged"],
        var_name="Series",
        value_name="Count",
    )
    long_daily["Series"] = long_daily["Series"].map(
        {
            "labelled_fraud": "Labelled Fraud",
            "rule_flagged": "Rule-Flagged",
        }
    )

    return (
        alt.Chart(long_daily)
        .mark_line(point=True, strokeWidth=2.2)
        .encode(
            x=alt.X("full_date_dt:T", title="Transaction Date"),
            y=alt.Y("Count:Q", title="Daily Transaction Count"),
            color=alt.Color(
                "Series:N",
                scale=alt.Scale(
                    domain=["Labelled Fraud", "Rule-Flagged"],
                    range=["#DC2626", "#D97706"],
                ),
                legend=alt.Legend(orient="top", title=None),
            ),
            tooltip=[
                alt.Tooltip("full_date_dt:T", title="Date"),
                alt.Tooltip("Series:N"),
                alt.Tooltip("Count:Q", format=","),
                alt.Tooltip("total_txns:Q", title="Total Daily Txns", format=","),
                alt.Tooltip("midnight_txns:Q", title="Midnight Window Txns", format=","),
            ],
        )
        .properties(height=320, title="Chart 3A: Daily Labelled Fraud vs. Rule-Flagged Trend")
    )


def render_midnight_window_chart(df: pd.DataFrame) -> alt.Chart:
    """Render Chart 3B: Midnight Window (23:55-00:05) vs. Regular Hours fraud rate."""
    window_df = (
        df.groupby("time_window", as_index=False)
        .agg(
            txn_count=("transaction_id", "count"),
            fraud_count=("is_fraud", "sum"),
            flagged_count=("any_rule_flagged", "sum"),
            avg_amount=("amount", "mean"),
        )
    )
    window_df["fraud_rate_pct"] = (
        100.0 * window_df["fraud_count"] / window_df["txn_count"]
    ).round(2)

    return (
        alt.Chart(window_df)
        .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4, size=55)
        .encode(
            x=alt.X("time_window:N", title=None, axis=alt.Axis(labelAngle=0)),
            y=alt.Y("fraud_rate_pct:Q", title="Fraud Rate (%)"),
            color=alt.Color(
                "time_window:N",
                scale=alt.Scale(
                    domain=["Midnight Window (23:55-00:05)", "Regular Hours"],
                    range=["#DC2626", "#64748B"],
                ),
                legend=None,
            ),
            tooltip=[
                alt.Tooltip("time_window:N", title="Time Window"),
                alt.Tooltip("txn_count:Q", title="Transactions", format=","),
                alt.Tooltip("fraud_count:Q", title="Labelled Fraud", format=","),
                alt.Tooltip("flagged_count:Q", title="Rule Flagged", format=","),
                alt.Tooltip("fraud_rate_pct:Q", title="Fraud Rate (%)", format=".2f"),
                alt.Tooltip("avg_amount:Q", title="Avg Amount (INR)", format=",.2f"),
            ],
        )
        .properties(height=320, title="Chart 3B: Midnight Boundary (23:55–00:05) Fraud Rate")
    )


def main() -> None:
    """Render the interactive Streamlit fraud analytics dashboard."""
    st.set_page_config(
        page_title="Credit Card Fraud Pattern Analysis",
        page_icon="💳",
        layout="wide",
    )

    st.title("Credit Card Transaction & Fraud Pattern Analysis")
    st.markdown(
        "Interactive star-schema fraud monitoring dashboard evaluating Python outlier/midnight "
        "rules and velocity checks against labelled credit card fraud."
    )

    df = load_star_schema()

    # Sidebar Filters
    st.sidebar.header("Dashboard Filters")
    min_date = df["full_date"].min()
    max_date = df["full_date"].max()
    date_selection = st.sidebar.date_input(
        "Date Range",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
    )
    if isinstance(date_selection, tuple) and len(date_selection) == 2:
        start_date, end_date = date_selection
    elif isinstance(date_selection, tuple) and len(date_selection) == 1:
        start_date = end_date = date_selection[0]
    else:
        start_date = end_date = date_selection

    all_channels = sorted(df["channel"].dropna().unique().tolist())
    selected_channels = st.sidebar.multiselect(
        "Payment Channel",
        options=all_channels,
        default=all_channels,
    )

    present_tiers = [t for t in RISK_TIER_ORDER if t in set(df["risk_tier"].dropna())]
    selected_tiers = st.sidebar.multiselect(
        "Merchant Risk Tier",
        options=present_tiers,
        default=present_tiers,
    )

    status_filter = st.sidebar.selectbox(
        "Rule / Fraud Status",
        options=[
            "All",
            "Flagged Only (any_rule_flagged == 1)",
            "Labelled Fraud Only (is_fraud == 1)",
        ],
        index=0,
    )

    filtered_df = filter_transactions(
        df,
        start_date=start_date,
        end_date=end_date,
        channels=selected_channels,
        risk_tiers=selected_tiers,
        status_filter=status_filter,
    )

    st.sidebar.markdown("---")
    st.sidebar.metric(
        "Filtered Slice",
        f"{len(filtered_df):,} / {len(df):,} txns",
    )

    # Top-Row KPI Tiles
    kpis = compute_overall_kpis(filtered_df)
    col1, col2, col3, col4 = st.columns(4)
    col1.metric(
        "Total Transactions",
        f"{kpis['total_transactions']:,}",
        f"₹{kpis['total_volume_inr']:,.2f} INR",
    )
    col2.metric(
        "Labelled Fraud",
        f"{kpis['labelled_fraud_count']:,}",
        f"{kpis['fraud_rate_pct']:.2f}% fraud rate",
    )
    col3.metric(
        "Rule-Flagged Transactions",
        f"{kpis['flagged_count']:,}",
        f"{kpis['flagged_rate_pct']:.2f}% flagged rate",
    )
    col4.metric(
        "Rule Precision / Recall",
        f"{kpis['precision_pct']:.2f}% / {kpis['recall_pct']:.2f}%",
        f"TP {kpis['true_positives']:,} | FP {kpis['false_positives']:,} | FN {kpis['false_negatives']:,}",
    )

    if filtered_df.empty:
        st.warning("No transactions match the current sidebar filters. Adjust filters to view charts.")
    else:
        # Row 1: Chart 1 & Chart 2
        c1, c2 = st.columns(2)
        with c1:
            rule_perf_df = compute_rule_performance(filtered_df)
            st.altair_chart(render_rule_chart(rule_perf_df), width="stretch")
        with c2:
            st.altair_chart(render_channel_risk_heatmap(filtered_df), width="stretch")

        # Row 2: Chart 3 (Daily Trend + Midnight Boundary Highlight)
        c3_left, c3_right = st.columns([2, 1])
        with c3_left:
            st.altair_chart(render_daily_trend_chart(filtered_df), width="stretch")
        with c3_right:
            st.altair_chart(render_midnight_window_chart(filtered_df), width="stretch")

    # Flagged Transactions Preview Table
    with st.expander("Preview Top Flagged Transactions (by Amount)", expanded=False):
        flagged_preview = (
            filtered_df[filtered_df["any_rule_flagged"] == 1]
            .sort_values("amount", ascending=False)
            .head(100)
        )
        if flagged_preview.empty:
            st.info("No rule-flagged transactions in the current filter selection.")
        else:
            display_cols = [
                "transaction_id",
                "transaction_timestamp",
                "amount",
                "channel",
                "merchant_name",
                "merchant_category",
                "risk_tier",
                "card_type",
                "is_fraud",
                "rule_outlier_flag",
                "rule_velocity_flag",
                "rule_midnight_flag",
            ]
            st.dataframe(flagged_preview[display_cols], width="stretch", hide_index=True)

    st.caption(
        "Data source: `data/clean/fact_transactions.csv` joined with "
        "`data/clean/dim_merchants.csv`, `data/clean/dim_cards.csv`, and "
        "`data/clean/dim_date.csv` from the synthetic Credit Card Fraud dataset."
    )


if __name__ == "__main__":
    main()
