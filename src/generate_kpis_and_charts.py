import json
import os
import sqlite3
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker

DB_PATH = os.path.join("data", "fraud_analysis.db")
SQL_RESULTS_DIR = os.path.join("reports", "sql_results")
CHARTS_DIR = os.path.join("reports", "charts")
KPIS_PATH = os.path.join("reports", "kpis.json")

os.makedirs(CHARTS_DIR, exist_ok=True)

# Clean publication-style matplotlib defaults
plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["DejaVu Sans", "Arial", "Helvetica"],
    "axes.edgecolor": "#CBD5E1",
    "axes.linewidth": 0.8,
    "axes.titlesize": 13,
    "axes.titleweight": "bold",
    "axes.labelsize": 10,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})

PALETTE = {
    "navy": "#1E3A8A",
    "teal": "#0F766E",
    "amber": "#D97706",
    "crimson": "#DC2626",
    "slate": "#64748B",
    "light_grid": "#E2E8F0",
}


def load_query_csv(filename: str) -> pd.DataFrame:
    path = os.path.join(SQL_RESULTS_DIR, filename)
    if not os.path.exists(path):
        raise FileNotFoundError(f"Expected SQL result not found: {path}. Run load_and_query.py first.")
    return pd.read_csv(path)


def build_kpis_json(q1: pd.DataFrame, q2: pd.DataFrame, q4: pd.DataFrame, q5: pd.DataFrame, q7: pd.DataFrame) -> dict:
    """Assemble structured KPIs dictionary from SQL query outputs and database."""
    conn = sqlite3.connect(DB_PATH)
    try:
        total_volume = pd.read_sql_query("SELECT ROUND(SUM(amount), 2) AS vol, ROUND(SUM(CASE WHEN is_fraud = 1 THEN amount ELSE 0 END), 2) AS fraud_vol FROM fact_transactions;", conn)
    finally:
        conn.close()

    overall_row = q1.iloc[0].to_dict()
    overall_row["total_volume_inr"] = float(total_volume.loc[0, "vol"])
    overall_row["fraud_exposure_inr"] = float(total_volume.loc[0, "fraud_vol"])

    kpis = {
        "project": "Credit Card Transaction and Fraud Pattern Analysis",
        "overall_kpis": {k: (int(v) if isinstance(v, (np.integer,)) else float(v) if isinstance(v, (np.floating,)) else v) for k, v in overall_row.items()},
        "rule_performance": q7.to_dict(orient="records"),
        "midnight_vs_regular": q4.to_dict(orient="records"),
        "top_risk_segments": q2.head(5).to_dict(orient="records"),
        "top_merchants_by_fraud": q5.to_dict(orient="records"),
    }

    with open(KPIS_PATH, "w", encoding="utf-8") as f:
        json.dump(kpis, f, indent=2)
    print(f"[OK] Saved KPIs -> {KPIS_PATH}")
    return kpis


def chart_1_rule_precision_recall(q1: pd.DataFrame, q7: pd.DataFrame) -> None:
    """Chart 1: Rule-by-rule and combined Precision vs. Recall comparison."""
    combined = pd.DataFrame([{
        "rule_name": "Combined (Any Rule)",
        "flagged_count": int(q1.loc[0, "flagged_count"]),
        "true_positives": int(q1.loc[0, "true_positives"]),
        "precision_pct": float(q1.loc[0, "precision_pct"]),
        "recall_pct": float(q1.loc[0, "recall_pct"]),
    }])
    df = pd.concat([q7, combined], ignore_index=True)

    x = np.arange(len(df))
    width = 0.36

    fig, ax = plt.subplots(figsize=(9.5, 5.2))
    bars_p = ax.bar(x - width / 2, df["precision_pct"], width, label="Precision (%)", color=PALETTE["navy"], zorder=3)
    bars_r = ax.bar(x + width / 2, df["recall_pct"], width, label="Recall (%)", color=PALETTE["teal"], zorder=3)

    ax.set_title("Fraud Rule Performance: Precision vs. Recall", loc="left", pad=22)
    ax.text(0, 1.02, "Evaluated on 9,990 cleaned transactions (296 labelled fraud cases)", transform=ax.transAxes, fontsize=9.5, color=PALETTE["slate"])
    ax.set_ylabel("Percentage (%)")
    ax.set_ylim(0, 112)
    ax.set_xticks(x)
    ax.set_xticklabels([f"{r['rule_name']}\n(Flagged: {int(r['flagged_count'])}, TP: {int(r['true_positives'])})" for _, r in df.iterrows()])
    ax.yaxis.grid(True, linestyle="--", color=PALETTE["light_grid"], zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=False, loc="upper right")

    for bar in list(bars_p) + list(bars_r):
        h = bar.get_height()
        ax.annotate(f"{h:.1f}%", xy=(bar.get_x() + bar.get_width() / 2, h), xytext=(0, 4),
                    textcoords="offset points", ha="center", va="bottom", fontsize=8.5, fontweight="bold")

    plt.tight_layout()
    out = os.path.join(CHARTS_DIR, "01_rule_precision_recall.png")
    plt.savefig(out, dpi=300, bbox_inches="tight")
    plt.close()
    print(f"[OK] Saved chart -> {out}")


def chart_2_channel_risk_heatmap(q2: pd.DataFrame) -> None:
    """Chart 2: Fraud Rate (%) heatmap by Payment Channel and Merchant Risk Tier."""
    tier_order = [t for t in ["Low", "Medium", "High"] if t in q2["risk_tier"].unique()]
    pivot_rate = q2.pivot(index="channel", columns="risk_tier", values="fraud_rate_pct").reindex(columns=tier_order).fillna(0)
    pivot_cnt = q2.pivot(index="channel", columns="risk_tier", values="fraud_count").reindex(columns=tier_order).fillna(0)

    fig, ax = plt.subplots(figsize=(8.2, 5.0))
    im = ax.imshow(pivot_rate.values, cmap="YlOrRd", aspect="auto", vmin=0, vmax=max(pivot_rate.values.max(), 5.0))

    ax.set_title("Fraud Rate (%) by Payment Channel & Merchant Risk Tier", loc="left", pad=22)
    ax.text(0, 1.02, "Cell labels show Fraud Rate (%) and labelled fraud count (n)", transform=ax.transAxes, fontsize=9.5, color=PALETTE["slate"])
    ax.set_xticks(np.arange(len(pivot_rate.columns)))
    ax.set_xticklabels([f"{c} Risk" for c in pivot_rate.columns], fontweight="bold")
    ax.set_yticks(np.arange(len(pivot_rate.index)))
    ax.set_yticklabels(pivot_rate.index, fontweight="bold")

    threshold = pivot_rate.values.max() * 0.55
    for i in range(len(pivot_rate.index)):
        for j in range(len(pivot_rate.columns)):
            rate = pivot_rate.values[i, j]
            cnt = int(pivot_cnt.values[i, j])
            txt_color = "white" if rate > threshold else "#0F172A"
            ax.text(j, i, f"{rate:.2f}%\n(n={cnt})", ha="center", va="center", color=txt_color, fontsize=9, fontweight="bold")

    cbar = plt.colorbar(im, ax=ax, fraction=0.04, pad=0.04)
    cbar.set_label("Fraud Rate (%)", fontsize=9)

    plt.tight_layout()
    out = os.path.join(CHARTS_DIR, "02_fraud_by_channel_risk.png")
    plt.savefig(out, dpi=300, bbox_inches="tight")
    plt.close()
    print(f"[OK] Saved chart -> {out}")


def chart_3_midnight_and_trend(q4: pd.DataFrame, q6: pd.DataFrame) -> None:
    """Chart 3: Dual-panel — Midnight Window vs Regular Hours & Monthly Weekday/Weekend Trend."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.0, 4.8))

    # Left panel: Midnight vs Regular Hours
    q4_sorted = q4.sort_values("fraud_rate_pct", ascending=False)
    colors = [PALETTE["crimson"] if "Midnight" in str(w) else PALETTE["slate"] for w in q4_sorted["time_window"]]
    bars = ax1.bar(q4_sorted["time_window"], q4_sorted["fraud_rate_pct"], width=0.5, color=colors, zorder=3)
    ax1.set_title("Midnight Boundary vs. Regular Hours", loc="left", pad=18)
    ax1.set_ylabel("Fraud Rate (%)")
    ax1.set_ylim(0, max(q4_sorted["fraud_rate_pct"].max() * 1.25, 10))
    ax1.yaxis.grid(True, linestyle="--", color=PALETTE["light_grid"], zorder=0)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    for bar, (_, row) in zip(bars, q4_sorted.iterrows()):
        h = bar.get_height()
        ax1.annotate(f"{h:.2f}%\n({int(row['labelled_fraud'])}/{int(row['txn_count'])} txns)",
                     xy=(bar.get_x() + bar.get_width() / 2, h), xytext=(0, 4),
                     textcoords="offset points", ha="center", va="bottom", fontsize=8.5, fontweight="bold")

    # Right panel: Monthly Weekday vs Weekend Fraud Rate
    q6 = q6.copy()
    q6["ym"] = q6["year"].astype(str) + "-" + q6["month"].astype(int).astype(str).str.zfill(2)
    for day_type, color, marker in [("Weekday", PALETTE["navy"], "o"), ("Weekend", PALETTE["amber"], "s")]:
        sub = q6[q6["day_type"] == day_type].sort_values("ym")
        ax2.plot(sub["ym"], sub["fraud_rate_pct"], marker=marker, linewidth=2.2, label=day_type, color=color, zorder=3)
        for _, r in sub.iterrows():
            ax2.annotate(f"{r['fraud_rate_pct']:.2f}%", (r["ym"], r["fraud_rate_pct"]),
                         textcoords="offset points", xytext=(0, 7), ha="center", fontsize=8)

    ax2.set_title("Monthly Fraud Rate: Weekday vs. Weekend", loc="left", pad=18)
    ax2.set_ylabel("Fraud Rate (%)")
    ax2.set_ylim(0, max(q6["fraud_rate_pct"].max() * 1.35, 5))
    ax2.yaxis.grid(True, linestyle="--", color=PALETTE["light_grid"], zorder=0)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    ax2.legend(frameon=False, loc="upper right")

    plt.tight_layout()
    out = os.path.join(CHARTS_DIR, "03_midnight_vs_regular_hours.png")
    plt.savefig(out, dpi=300, bbox_inches="tight")
    plt.close()
    print(f"[OK] Saved chart -> {out}")


def chart_4_top_merchants(q5: pd.DataFrame) -> None:
    """Chart 4: Top 10 Merchants by Fraud Amount Exposure (INR)."""
    df = q5.sort_values("fraud_amount_exposure", ascending=True).copy()
    tier_colors = {"High": PALETTE["crimson"], "Medium": PALETTE["amber"], "Low": PALETTE["teal"]}
    colors = [tier_colors.get(t, PALETTE["slate"]) for t in df["risk_tier"]]

    fig, ax = plt.subplots(figsize=(9.5, 5.5))
    labels = [f"{r['merchant_name']} ({r['merchant_category']})" for _, r in df.iterrows()]
    bars = ax.barh(labels, df["fraud_amount_exposure"], color=colors, height=0.65, zorder=3)

    ax.set_title("Top 10 Merchants by Fraud Amount Exposure (INR)", loc="left", pad=22)
    ax.text(0, 1.02, "Colored by Merchant Risk Tier (Red = High, Amber = Medium, Teal = Low)", transform=ax.transAxes, fontsize=9.5, color=PALETTE["slate"])
    ax.set_xlabel("Fraud Exposure (INR)")
    ax.xaxis.set_major_formatter(mticker.StrMethodFormatter("₹{x:,.0f}"))
    ax.set_xlim(0, df["fraud_amount_exposure"].max() * 1.24)
    ax.xaxis.grid(True, linestyle="--", color=PALETTE["light_grid"], zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    for bar, (_, row) in zip(bars, df.iterrows()):
        w = bar.get_width()
        ax.annotate(f"₹{w:,.0f} ({int(row['fraud_txns'])} txns)",
                    xy=(w, bar.get_y() + bar.get_height() / 2), xytext=(5, 0),
                    textcoords="offset points", ha="left", va="center", fontsize=8.5, fontweight="bold")

    plt.tight_layout()
    out = os.path.join(CHARTS_DIR, "04_top_merchants_exposure.png")
    plt.savefig(out, dpi=300, bbox_inches="tight")
    plt.close()
    print(f"[OK] Saved chart -> {out}")


def main() -> None:
    q1 = load_query_csv("q1_overall_fraud_and_rule_kpis.csv")
    q2 = load_query_csv("q2_fraud_by_channel_and_risk_tier.csv")
    q4 = load_query_csv("q4_midnight_boundary_analysis.csv")
    q5 = load_query_csv("q5_top_merchants_by_fraud.csv")
    q6 = load_query_csv("q6_daily_and_weekend_trend.csv")
    q7 = load_query_csv("q7_rule_level_precision_recall.csv")

    build_kpis_json(q1, q2, q4, q5, q7)
    chart_1_rule_precision_recall(q1, q7)
    chart_2_channel_risk_heatmap(q2)
    chart_3_midnight_and_trend(q4, q6)
    chart_4_top_merchants(q5)
    print("\nP9 complete: kpis.json and 4 PNG charts generated.")


if __name__ == "__main__":
    main()
