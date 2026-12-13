"""Programmatic PDF Report Generator for Credit Card Fraud Pattern Analysis (Project #7).

Reads verified pipeline artifacts (KPIs JSON, cleaned Star-Schema CSVs, SQL result
exports, data quality log, automated test results, ER diagram, and Matplotlib charts)
and builds a publication-grade PDF at `reports/final_project_report.pdf`.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

import matplotlib
import numpy as np
import pandas as pd
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    Image,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_PDF = PROJECT_ROOT / "reports" / "final_project_report.pdf"

# Executive Palette: Dark Navy/Slate + White/Light-Gray + Crimson Alert
NAVY_DARK = colors.HexColor("#0F172A")
NAVY_PRIMARY = colors.HexColor("#1E3A8A")
SLATE_TEXT = colors.HexColor("#1E293B")
SLATE_MUTED = colors.HexColor("#475569")
SLATE_LIGHT = colors.HexColor("#64748B")
BORDER_GRAY = colors.HexColor("#CBD5E1")
ROW_ALT = colors.HexColor("#F8FAFC")
CALLOUT_BG = colors.HexColor("#F1F5F9")
CRIMSON = colors.HexColor("#DC2626")
CRIMSON_BG = colors.HexColor("#FEF2F2")
WHITE = colors.white


def register_fonts() -> tuple[str, str, str]:
    """Register TrueType fonts supporting INR (₹) and mathematical symbols."""
    ttf_dir = Path(matplotlib.__file__).resolve().parent / "mpl-data" / "fonts" / "ttf"
    pdfmetrics.registerFont(TTFont("ReportSans", str(ttf_dir / "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont("ReportSans-Bold", str(ttf_dir / "DejaVuSans-Bold.ttf")))
    pdfmetrics.registerFont(TTFont("ReportSans-Italic", str(ttf_dir / "DejaVuSans-Oblique.ttf")))
    pdfmetrics.registerFont(TTFont("ReportSans-BoldItalic", str(ttf_dir / "DejaVuSans-BoldOblique.ttf")))
    pdfmetrics.registerFont(TTFont("ReportMono", str(ttf_dir / "DejaVuSansMono.ttf")))
    pdfmetrics.registerFontFamily(
        "ReportSans",
        normal="ReportSans",
        bold="ReportSans-Bold",
        italic="ReportSans-Italic",
        boldItalic="ReportSans-BoldItalic",
    )
    return "ReportSans", "ReportSans-Bold", "ReportMono"


class NumberedCanvas(canvas.Canvas):
    """Canvas subclass enabling dynamic 'Page X of Y' footers."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict[str, Any]] = []

    def showPage(self) -> None:
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_page_number(total_pages)
            super().showPage()
        super().save()

    def _draw_page_number(self, page_count: int) -> None:
        page_num = self._pageNumber
        width, _ = letter
        margin = 0.72 * inch

        self.saveState()
        self.setStrokeColor(BORDER_GRAY)
        self.setLineWidth(0.6)
        self.line(margin, 0.54 * inch, width - margin, 0.54 * inch)

        self.setFont("ReportSans", 7.8)
        self.setFillColor(SLATE_LIGHT)
        self.drawString(
            margin,
            0.39 * inch,
            "Credit Card Transaction & Fraud Pattern Analysis (Project #7)  •  Verified Pipeline Report (Q1 2025)",
        )
        self.setFont("ReportSans-Bold", 7.8)
        self.setFillColor(NAVY_DARK)
        self.drawRightString(width - margin, 0.39 * inch, f"Page {page_num} of {page_count}")
        self.restoreState()


def draw_first_page(c: canvas.Canvas, doc: BaseDocTemplate) -> None:
    """Page 1 chrome (minimal; title banner sits in flowables)."""
    pass


def draw_later_pages(c: canvas.Canvas, doc: BaseDocTemplate) -> None:
    """Running header on Pages 2+."""
    width, height = letter
    margin = 0.72 * inch

    c.saveState()
    c.setFont("ReportSans-Bold", 8.0)
    c.setFillColor(NAVY_PRIMARY)
    c.drawString(margin, height - 0.45 * inch, "PROJECT #7  |  CREDIT CARD TRANSACTION & FRAUD PATTERN ANALYSIS")

    c.setFont("ReportSans", 8.0)
    c.setFillColor(SLATE_LIGHT)
    c.drawRightString(width - margin, height - 0.45 * inch, "Q1 2025 Technical & Analytical Report")

    c.setStrokeColor(BORDER_GRAY)
    c.setLineWidth(0.7)
    c.line(margin, height - 0.53 * inch, width - margin, height - 0.53 * inch)
    c.restoreState()


def build_styles() -> dict[str, ParagraphStyle]:
    """Create cohesive typographic styles."""
    base = getSampleStyleSheet()
    styles: dict[str, ParagraphStyle] = {}

    styles["body"] = ParagraphStyle(
        "Body",
        parent=base["Normal"],
        fontName="ReportSans",
        fontSize=9.2,
        leading=13.4,
        textColor=SLATE_TEXT,
        alignment=TA_JUSTIFY,
        spaceAfter=6,
    )
    styles["body_left"] = ParagraphStyle(
        "BodyLeft",
        parent=styles["body"],
        alignment=TA_LEFT,
    )
    styles["bullet"] = ParagraphStyle(
        "BulletItem",
        parent=styles["body_left"],
        leftIndent=14,
        firstLineIndent=-9,
        spaceAfter=4,
    )
    styles["h1"] = ParagraphStyle(
        "SectionH1",
        parent=base["Heading1"],
        fontName="ReportSans-Bold",
        fontSize=12.5,
        leading=16,
        textColor=NAVY_DARK,
        spaceBefore=12,
        spaceAfter=6,
    )
    styles["h2"] = ParagraphStyle(
        "SectionH2",
        parent=base["Heading2"],
        fontName="ReportSans-Bold",
        fontSize=10.2,
        leading=13.5,
        textColor=NAVY_PRIMARY,
        spaceBefore=8,
        spaceAfter=4,
    )
    styles["tbl_hdr"] = ParagraphStyle(
        "TblHdr",
        fontName="ReportSans-Bold",
        fontSize=7.9,
        leading=10.0,
        textColor=WHITE,
        alignment=TA_LEFT,
    )
    styles["tbl_hdr_center"] = ParagraphStyle(
        "TblHdrCenter",
        parent=styles["tbl_hdr"],
        alignment=TA_CENTER,
    )
    styles["tbl_hdr_right"] = ParagraphStyle(
        "TblHdrRight",
        parent=styles["tbl_hdr"],
        alignment=TA_RIGHT,
    )
    styles["tbl_cell"] = ParagraphStyle(
        "TblCell",
        fontName="ReportSans",
        fontSize=7.7,
        leading=10.0,
        textColor=SLATE_TEXT,
        alignment=TA_LEFT,
    )
    styles["tbl_cell_center"] = ParagraphStyle(
        "TblCellCenter",
        parent=styles["tbl_cell"],
        alignment=TA_CENTER,
    )
    styles["tbl_cell_right"] = ParagraphStyle(
        "TblCellRight",
        parent=styles["tbl_cell"],
        alignment=TA_RIGHT,
    )
    styles["tbl_cell_bold"] = ParagraphStyle(
        "TblCellBold",
        parent=styles["tbl_cell"],
        fontName="ReportSans-Bold",
        textColor=NAVY_DARK,
    )
    styles["tbl_cell_crimson"] = ParagraphStyle(
        "TblCellCrimson",
        parent=styles["tbl_cell"],
        fontName="ReportSans-Bold",
        textColor=CRIMSON,
    )
    styles["caption"] = ParagraphStyle(
        "Caption",
        fontName="ReportSans-Italic",
        fontSize=8.0,
        leading=10.8,
        textColor=SLATE_MUTED,
        alignment=TA_CENTER,
        spaceBefore=3,
        spaceAfter=9,
    )
    styles["callout_title"] = ParagraphStyle(
        "CalloutTitle",
        fontName="ReportSans-Bold",
        fontSize=9.0,
        leading=12.0,
        textColor=NAVY_DARK,
        spaceAfter=2,
    )
    styles["callout_body"] = ParagraphStyle(
        "CalloutBody",
        fontName="ReportSans",
        fontSize=8.6,
        leading=12.2,
        textColor=SLATE_TEXT,
    )
    return styles


def section_header(num: int, title: str, styles: dict[str, ParagraphStyle], usable_w: float) -> Table:
    """Create a numbered section header with left accent bar and bottom hairline."""
    p = Paragraph(f"<font color='#1E3A8A'>{num}.</font>  {escape(title)}", styles["h1"])
    tbl = Table([["", p]], colWidths=[4.5, usable_w - 4.5])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, 0), NAVY_PRIMARY),
                ("LINEBELOW", (0, 0), (-1, -1), 0.9, BORDER_GRAY),
                ("LEFTPADDING", (0, 0), (0, 0), 0),
                ("RIGHTPADDING", (0, 0), (0, 0), 0),
                ("LEFTPADDING", (1, 0), (1, 0), 8),
                ("RIGHTPADDING", (1, 0), (1, 0), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    return tbl


def callout_box(
    title: str,
    body_html: str,
    styles: dict[str, ParagraphStyle],
    usable_w: float,
    alert: bool = False,
) -> Table:
    """Left-accent callout box for key takeaways or risk alerts."""
    accent = CRIMSON if alert else NAVY_PRIMARY
    bg = CRIMSON_BG if alert else CALLOUT_BG
    title_color = "#DC2626" if alert else "#1E3A8A"
    content = [
        Paragraph(f"<font color='{title_color}'><b>{escape(title)}</b></font>", styles["callout_title"]),
        Paragraph(body_html, styles["callout_body"]),
    ]
    tbl = Table([[content]], colWidths=[usable_w])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg),
                ("LINEBEFORE", (0, 0), (0, -1), 3.5, accent),
                ("BOX", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    return tbl


def styled_table(
    rows: list[list[Any]],
    col_widths: list[float],
    repeat_rows: int = 1,
    highlight_rows: list[int] | None = None,
    pad_v: float = 4.5,
) -> Table:
    """Render an executive data table with dark navy header and alternating light rows."""
    tbl = Table(rows, colWidths=col_widths, repeatRows=repeat_rows)
    cmds: list[Any] = [
        ("BACKGROUND", (0, 0), (-1, 0), NAVY_DARK),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("GRID", (0, 0), (-1, -1), 0.45, BORDER_GRAY),
        ("LINEBELOW", (0, 0), (-1, 0), 1.2, NAVY_PRIMARY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), pad_v),
        ("BOTTOMPADDING", (0, 0), (-1, -1), pad_v),
    ]
    for r_idx in range(1, len(rows)):
        bg = ROW_ALT if r_idx % 2 == 0 else WHITE
        if highlight_rows and r_idx in highlight_rows:
            bg = CRIMSON_BG
        cmds.append(("BACKGROUND", (0, r_idx), (-1, r_idx), bg))
    tbl.setStyle(TableStyle(cmds))
    return tbl


def build_kpi_card_row(kpis: dict[str, Any], usable_w: float) -> Table:
    """Create a 6-card scannable KPI row matching executive banking style."""
    o = kpis["overall_kpis"]
    cards_spec = [
        ("TOTAL TXNS", f"{int(o['total_transactions']):,}", "Clean Q1 2025", False),
        ("TOTAL VOLUME", f"₹{o['total_volume_inr']/1e6:.2f}M", f"₹{o['total_volume_inr']:,.2f}", False),
        ("LABELLED FRAUD", f"{int(o['labelled_fraud_count']):,} ({o['fraud_rate_pct']:.2f}%)", f"₹{o['fraud_exposure_inr']/1e6:.2f}M exp.", True),
        ("RULE-FLAGGED", f"{int(o['flagged_count']):,}", f"{100.0*o['flagged_count']/o['total_transactions']:.2f}% flagged", False),
        ("PRECISION", f"{o['precision_pct']:.2f}%", f"{int(o['true_positives'])} TP / {int(o['false_positives'])} FP", False),
        ("RECALL", f"{o['recall_pct']:.2f}%", f"{int(o['true_positives'])} TP / {int(o['false_negatives'])} FN", False),
    ]

    gap = 4.0
    card_w = (usable_w - gap * (len(cards_spec) - 1)) / len(cards_spec)
    col_widths: list[float] = []
    cells: list[Any] = []

    lbl_style = ParagraphStyle("KpiLbl", fontName="ReportSans-Bold", fontSize=6.6, leading=8.5, textColor=SLATE_LIGHT, alignment=TA_CENTER)
    val_style_norm = ParagraphStyle("KpiValN", fontName="ReportSans-Bold", fontSize=10.2, leading=13.0, textColor=NAVY_DARK, alignment=TA_CENTER)
    val_style_alert = ParagraphStyle("KpiValA", fontName="ReportSans-Bold", fontSize=10.2, leading=13.0, textColor=CRIMSON, alignment=TA_CENTER)
    sub_style = ParagraphStyle("KpiSub", fontName="ReportSans", fontSize=6.8, leading=8.8, textColor=SLATE_MUTED, alignment=TA_CENTER)

    for idx, (lbl, val, sub, is_alert) in enumerate(cards_spec):
        v_style = val_style_alert if is_alert else val_style_norm
        inner = Table(
            [
                [Paragraph(lbl, lbl_style)],
                [Paragraph(val, v_style)],
                [Paragraph(sub, sub_style)],
            ],
            colWidths=[card_w - 4],
        )
        top_color = CRIMSON if is_alert else NAVY_PRIMARY
        bg_color = CRIMSON_BG if is_alert else ROW_ALT
        inner.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), bg_color),
                    ("BOX", (0, 0), (-1, -1), 0.5, BORDER_GRAY),
                    ("LINEABOVE", (0, 0), (-1, 0), 2.5, top_color),
                    ("LEFTPADDING", (0, 0), (-1, -1), 2),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                    ("TOPPADDING", (0, 0), (0, 0), 5),
                    ("TOPPADDING", (0, 1), (0, 2), 1),
                    ("BOTTOMPADDING", (0, 0), (0, 1), 1),
                    ("BOTTOMPADDING", (0, 2), (0, 2), 5),
                ]
            )
        )
        cells.append(inner)
        col_widths.append(card_w)
        if idx < len(cards_spec) - 1:
            cells.append("")
            col_widths.append(gap)

    outer = Table([cells], colWidths=col_widths)
    outer.setStyle(
        TableStyle(
            [
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return outer


def scaled_image(img_path: Path, max_w: float, max_h: float) -> Image:
    """Load an image preserving exact aspect ratio within (max_w, max_h)."""
    with PILImage.open(img_path) as im:
        w_px, h_px = im.size
    ratio = min(max_w / w_px, max_h / h_px)
    return Image(str(img_path), width=w_px * ratio, height=h_px * ratio)


def framed_image(img_path: Path, max_w: float, max_h: float) -> Table:
    """Wrap a scaled image in a crisp hairline border frame for white-bg screenshots."""
    img = scaled_image(img_path, max_w - 4, max_h - 4)
    tbl = Table([[img]], colWidths=[img.drawWidth + 4])
    tbl.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.7, BORDER_GRAY),
                ("LEFTPADDING", (0, 0), (-1, -1), 2),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    return tbl


def load_project_data() -> dict[str, Any]:
    """Load all verified metrics, CSVs, and logs directly from workspace files."""
    with open(PROJECT_ROOT / "reports" / "kpis.json", "r", encoding="utf-8") as f:
        kpis = json.load(f)

    data: dict[str, Any] = {
        "kpis": kpis,
        "dq_log": pd.read_csv(PROJECT_ROOT / "data" / "clean" / "data_quality_log.csv"),
        "test_results": pd.read_csv(PROJECT_ROOT / "reports" / "test_results.csv"),
        "q1": pd.read_csv(PROJECT_ROOT / "reports" / "sql_results" / "q1_overall_fraud_and_rule_kpis.csv"),
        "q2": pd.read_csv(PROJECT_ROOT / "reports" / "sql_results" / "q2_fraud_by_channel_and_risk_tier.csv"),
        "q3": pd.read_csv(PROJECT_ROOT / "reports" / "sql_results" / "q3_velocity_window_check.csv"),
        "q4": pd.read_csv(PROJECT_ROOT / "reports" / "sql_results" / "q4_midnight_boundary_analysis.csv"),
        "q5": pd.read_csv(PROJECT_ROOT / "reports" / "sql_results" / "q5_top_merchants_by_fraud.csv"),
        "q6": pd.read_csv(PROJECT_ROOT / "reports" / "sql_results" / "q6_daily_and_weekend_trend.csv"),
        "q7": pd.read_csv(PROJECT_ROOT / "reports" / "sql_results" / "q7_rule_level_precision_recall.csv"),
        "raw_tx": pd.read_csv(PROJECT_ROOT / "data" / "raw" / "transactions.csv"),
        "raw_cards": pd.read_csv(PROJECT_ROOT / "data" / "raw" / "cards.csv"),
        "raw_merch": pd.read_csv(PROJECT_ROOT / "data" / "raw" / "merchants.csv"),
        "dim_cards": pd.read_csv(PROJECT_ROOT / "data" / "clean" / "dim_cards.csv"),
        "dim_merch": pd.read_csv(PROJECT_ROOT / "data" / "clean" / "dim_merchants.csv"),
        "dim_date": pd.read_csv(PROJECT_ROOT / "data" / "clean" / "dim_date.csv"),
        "fact": pd.read_csv(PROJECT_ROOT / "data" / "clean" / "fact_transactions.csv"),
    }
    return data


def build_pdf() -> None:
    register_fonts()
    styles = build_styles()
    d = load_project_data()

    kpis = d["kpis"]
    o = kpis["overall_kpis"]
    fact = d["fact"]
    raw_tx = d["raw_tx"]
    dim_date = d["dim_date"]
    dim_cards = d["dim_cards"]
    dim_merch = d["dim_merch"]
    dq_log = d["dq_log"]
    test_df = d["test_results"]
    q2 = d["q2"]
    q3 = d["q3"]
    q4 = d["q4"]
    q5 = d["q5"]
    q6 = d["q6"]
    q7 = d["q7"]

    # Derived verified summary metrics
    raw_txn_cnt = len(raw_tx)
    clean_txn_cnt = len(fact)
    removed_cnt = raw_txn_cnt - clean_txn_cnt
    mean_amt = float(fact["amount"].mean())
    std_amt = float(fact["amount"].std(ddof=1))
    z2_cutoff = mean_amt + 2.0 * std_amt
    median_amt = float(fact["amount"].median())
    fraud_avg_amt = float(fact.loc[fact["is_fraud"] == 1, "amount"].mean())
    legit_avg_amt = float(fact.loc[fact["is_fraud"] == 0, "amount"].mean())

    online_df = fact[fact["channel"] == "Online"]
    online_cnt = len(online_df)
    online_vol = float(online_df["amount"].sum())
    online_fraud = int(online_df["is_fraud"].sum())
    online_fraud_rate = 100.0 * online_fraud / online_cnt
    online_fraud_share = 100.0 * online_fraud / int(o["labelled_fraud_count"])

    r1_only = fact["rule_outlier_flag"] == 1
    r2_only = fact["rule_velocity_flag"] == 1
    r3_only = fact["rule_midnight_flag"] == 1
    r2_r3_unique_tp = int((~r1_only & (r2_only | r3_only) & (fact["is_fraud"] == 1)).sum())
    r1_tp = int(q7.loc[q7["rule_name"] == "Rule 1: Amount Outlier", "true_positives"].iloc[0])

    date_min = str(dim_date["full_date"].min())
    date_max = str(dim_date["full_date"].max())
    weekend_days = int(dim_date["is_weekend"].sum())
    weekday_days = int((dim_date["is_weekend"] == 0).sum())

    margin_x = 0.72 * inch
    margin_top = 0.72 * inch
    margin_bot = 0.72 * inch
    page_w, page_h = letter
    usable_w = page_w - 2 * margin_x

    doc = BaseDocTemplate(
        str(OUTPUT_PDF),
        pagesize=letter,
        leftMargin=margin_x,
        rightMargin=margin_x,
        topMargin=margin_top,
        bottomMargin=margin_bot,
        title="Credit Card Transaction and Fraud Pattern Analysis (Project #7)",
        author="Banking & Finance Analytics Pipeline",
    )

    frame_p1 = Frame(margin_x, margin_bot, usable_w, page_h - 0.50 * inch - margin_bot, id="p1", topPadding=0, bottomPadding=0, leftPadding=0, rightPadding=0)
    frame_later = Frame(margin_x, margin_bot, usable_w, page_h - margin_top - margin_bot, id="later", topPadding=0, bottomPadding=0, leftPadding=0, rightPadding=0)

    doc.addPageTemplates(
        [
            PageTemplate(id="First", frames=[frame_p1], onPage=draw_first_page),
            PageTemplate(id="Later", frames=[frame_later], onPage=draw_later_pages),
        ]
    )

    story: list[Any] = [NextPageTemplate("Later")]

    # =========================================================================
    # PAGE 1 TITLE BANNER & KPI CARD ROW
    # =========================================================================
    banner_title = ParagraphStyle("BTitle", fontName="ReportSans-Bold", fontSize=17.5, leading=21.5, textColor=WHITE)
    banner_sub = ParagraphStyle("BSub", fontName="ReportSans", fontSize=9.5, leading=13.0, textColor=colors.HexColor("#CBD5E1"))
    banner_meta = ParagraphStyle("BMeta", fontName="ReportSans-Bold", fontSize=7.8, leading=11.0, textColor=colors.HexColor("#E2E8F0"))

    banner_tbl = Table(
        [
            [Paragraph("BANKING &amp; FINANCE ANALYTICS  •  PROJECT #7  •  FINAL TECHNICAL REPORT", ParagraphStyle("BKicker", fontName="ReportSans-Bold", fontSize=7.8, leading=10, textColor=colors.HexColor("#FCA5A5")))],
            [Paragraph("Credit Card Transaction &amp; Fraud Pattern Analysis", banner_title)],
            [Paragraph("End-to-End Star-Schema Data Pipeline, Window-Function Anomaly Detection &amp; Interactive BI Evaluation (Q1 2025)", banner_sub)],
            [Paragraph(f"Period: {date_min} to {date_max} ({len(dim_date)} Days)   |   Clean Grain: {clean_txn_cnt:,} Txns / {len(dim_cards)} Cards / {len(dim_merch)} Merchants   |   Integrity: {int((test_df['status']=='PASS').sum())}/{len(test_df)} PASS", banner_meta)],
        ],
        colWidths=[usable_w],
    )
    banner_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY_DARK),
                ("LINEABOVE", (0, 0), (-1, 0), 4.0, CRIMSON),
                ("LINEBELOW", (0, -1), (-1, -1), 2.5, NAVY_PRIMARY),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                ("TOPPADDING", (0, 0), (0, 0), 10),
                ("TOPPADDING", (0, 1), (0, 3), 3),
                ("BOTTOMPADDING", (0, 0), (0, 2), 2),
                ("BOTTOMPADDING", (0, 3), (0, 3), 10),
            ]
        )
    )
    story.append(banner_tbl)
    story.append(Spacer(1, 10))
    story.append(build_kpi_card_row(kpis, usable_w))
    story.append(Spacer(1, 10))

    # =========================================================================
    # SECTION 1: ABSTRACT
    # =========================================================================
    story.append(KeepTogether([
        section_header(1, "Abstract", styles, usable_w),
        Spacer(1, 4),
        Paragraph(
            f"This report presents the design, implementation, and empirical validation of an end-to-end financial analytics and "
            f"rule-based fraud detection pipeline for Q1 2025 ({date_min} through {date_max}, {len(dim_date)} calendar days). "
            f"Starting from {raw_txn_cnt:,} raw synthetic transaction records across {len(dim_cards):,} payment cards and {len(dim_merch):,} merchants "
            f"(seeded deterministically at <font name='ReportMono' size='8.4'>SEED = 42</font>), the cleaning layer remediated {removed_cnt:,} invalid or duplicate "
            f"transaction rows and normalized dimension attributes across 8 logged quality steps, yielding <b>{clean_txn_cnt:,}</b> validated "
            f"transactions representing <b>₹{o['total_volume_inr']:,.2f} INR</b> in gross volume.",
            styles["body"],
        ),
        Paragraph(
            f"Within the cleaned dataset, <b>{int(o['labelled_fraud_count']):,} transactions ({o['fraud_rate_pct']:.2f}%)</b> carry a ground-truth fraud label, "
            f"accounting for <b>₹{o['fraud_exposure_inr']:,.2f} INR</b> in total exposure (average fraudulent ticket ₹{fraud_avg_amt:,.2f} vs. ₹{legit_avg_amt:,.2f} legitimate). "
            f"Three complementary detection rules—statistical amount outlier (<font name='ReportMono' size='8.4'>Z &gt; 2.0</font>), rapid card velocity "
            f"(<font name='ReportMono' size='8.4'>≤ 600s</font> between adjacent transactions via <font name='ReportMono' size='8.4'>LAG</font>/<font name='ReportMono' size='8.4'>LEAD</font>), "
            f"and midnight boundary anomaly (<font name='ReportMono' size='8.4'>23:55–00:05</font>)—were evaluated individually and as a combined union flag. "
            f"The combined engine flagged <b>{int(o['flagged_count']):,}</b> transactions (<b>{int(o['true_positives']):,}</b> True Positives, "
            f"<b>{int(o['false_positives']):,}</b> False Positives, <b>{int(o['false_negatives']):,}</b> False Negatives), achieving <b>{o['precision_pct']:.2f}% Precision</b> "
            f"and <b>{o['recall_pct']:.2f}% Recall</b> with 100% Python-to-SQLite reconciliation and <b>{int((test_df['status']=='PASS').sum())}/{len(test_df)} PASS</b> automated integrity checks.",
            styles["body"],
        ),
    ]))

    # =========================================================================
    # SECTION 2: PROBLEM STATEMENT & OBJECTIVES
    # =========================================================================
    story.append(KeepTogether([
        section_header(2, "Problem Statement & Objectives", styles, usable_w),
        Spacer(1, 4),
        Paragraph(
            "Production credit card transaction logs present persistent analytical and engineering hurdles that undermine naive fraud monitoring:",
            styles["body"],
        ),
    ]))
    story.append(Paragraph(
        f"• <b>Severe Class Imbalance:</b> Labelled fraud represents only <b>{o['fraud_rate_pct']:.2f}%</b> ({int(o['labelled_fraud_count']):,} of {clean_txn_cnt:,}) "
        f"of cleaned transactions, yet drives <b>{100.0*o['fraud_exposure_inr']/o['total_volume_inr']:.2f}%</b> (₹{o['fraud_exposure_inr']:,.2f}) of monetary volume. "
        f"Overall classification accuracy is misleading under such skew, requiring Precision, Recall, and exposure-weighted KPIs.",
        styles["bullet"],
    ))
    story.append(Paragraph(
        f"• <b>Upstream Data-Quality Anomalies:</b> Raw feeds contain {int(dq_log.loc[dq_log['issue_type']=='exact_duplicate_rows','rows_affected'].iloc[0])} exact duplicate retries, "
        f"missing amounts ({int(dq_log.loc[(dq_log['table_name']=='fact_transactions')&(dq_log['column_name']=='amount')&(dq_log['issue_type']=='missing_value'),'rows_affected'].iloc[0])} rows), "
        f"non-positive amounts ({int(dq_log.loc[dq_log['issue_type']=='invalid_nonpositive_amount','rows_affected'].iloc[0])} rows), missing channels "
        f"({int(dq_log.loc[(dq_log['table_name']=='fact_transactions')&(dq_log['column_name']=='channel')&(dq_log['issue_type']=='missing_value'),'rows_affected'].iloc[0])} rows), "
        f"a negative card credit limit, a missing cardholder city, and inconsistent whitespace/casing across 9 merchant categories and 944 transaction channel strings.",
        styles["bullet"],
    ))
    story.append(Paragraph(
        "• <b>Midnight Boundary &amp; Velocity Evasion:</b> Fraudsters split rapid purchase bursts across midnight (<font name='ReportMono' size='8.4'>23:57–23:59</font> followed by "
        "<font name='ReportMono' size='8.4'>00:01–00:03</font>). Calendar-day aggregations sever these linked events across two <font name='ReportMono' size='8.4'>date_key</font> partitions, "
        "necessitating continuous timestamp window functions (<font name='ReportMono' size='8.4'>LAG</font> / <font name='ReportMono' size='8.4'>LEAD</font>) partitioned by card.",
        styles["bullet"],
    ))

    story.append(Spacer(1, 3))
    obj_rows = [
        [
            Paragraph("<b>4 Measurable Engineering &amp; Analytical Objectives</b>", styles["tbl_hdr"]),
            Paragraph("<b>5 Core Business Questions Answered</b>", styles["tbl_hdr"]),
        ],
        [
            Paragraph(
                "<b>O1. Auditable Remediation:</b> Clean 100% of raw anomalies and log every transformation step to <font name='ReportMono' size='7.3'>data_quality_log.csv</font> with zero silent drops.<br/><br/>"
                "<b>O2. Constrained Star Schema:</b> Model entities into 4 normalized tables with PK, FK, and <font name='ReportMono' size='7.3'>CHECK</font> constraints across SQLite and Oracle SQL.<br/><br/>"
                "<b>O3. Multi-Rule Detection:</b> Implement 3 interpretable rules targeting statistical outliers, rapid velocity, and midnight evasion, targeting ≥85% combined recall.<br/><br/>"
                "<b>O4. Verified BI Delivery:</b> Pass 20/20 automated integrity and Python-vs-SQL reconciliation checks and expose metrics via Streamlit and Power BI.",
                styles["tbl_cell"],
            ),
            Paragraph(
                "<b>Q1. Overall Baseline:</b> What are the verified transaction volume, fraud rate, INR exposure, and combined Precision/Recall?<br/><br/>"
                "<b>Q2. Segment Risk:</b> Which payment channel and merchant risk-tier combinations drive Critical Risk (≥5.0% fraud rate)?<br/><br/>"
                "<b>Q3. Card Velocity:</b> How effectively does a ≤600-second <font name='ReportMono' size='7.3'>LAG()</font> check isolate rapid repeat card bursts?<br/><br/>"
                "<b>Q4. Temporal &amp; Midnight Risk:</b> How does fraud incidence in <font name='ReportMono' size='7.3'>23:55–00:05</font> and on weekends compare to regular hours?<br/><br/>"
                "<b>Q5. Merchant &amp; Rule Trade-offs:</b> Which merchants face the highest INR exposure, and how do Rules 1–3 balance precision vs. recall?",
                styles["tbl_cell"],
            ),
        ],
    ]
    story.append(styled_table(obj_rows, [usable_w * 0.49, usable_w * 0.51]))
    story.append(Spacer(1, 8))

    # =========================================================================
    # SECTION 3: DATA & CLEANING
    # =========================================================================
    story.append(KeepTogether([
        section_header(3, "Data & Cleaning", styles, usable_w),
        Spacer(1, 4),
        Paragraph(
            "All cleaned outputs conform to a 4-table Star Schema stored in <font name='ReportMono' size='8.4'>data/clean/</font> and documented in "
            "<font name='ReportMono' size='8.4'>data_dictionary.md</font>. Table 1 summarizes the grain, row counts, and primary/foreign keys of the modeled tables.",
            styles["body"],
        ),
    ]))

    schema_summary = [
        [
            Paragraph("Table", styles["tbl_hdr"]),
            Paragraph("Role &amp; Grain", styles["tbl_hdr"]),
            Paragraph("Clean Rows", styles["tbl_hdr_right"]),
            Paragraph("Key Columns &amp; Constraints", styles["tbl_hdr"]),
        ],
        [
            Paragraph("fact_transactions", styles["tbl_cell_bold"]),
            Paragraph("Fact: 1 row per validated transaction", styles["tbl_cell"]),
            Paragraph(f"{len(fact):,}", styles["tbl_cell_right"]),
            Paragraph("<font name='ReportMono' size='7.2'>transaction_id</font> (PK); FKs: <font name='ReportMono' size='7.2'>card_id, merchant_id, date_key</font>; amount &gt; 0; 5 binary flags", styles["tbl_cell"]),
        ],
        [
            Paragraph("dim_cards", styles["tbl_cell_bold"]),
            Paragraph("Dimension: 1 row per credit card", styles["tbl_cell"]),
            Paragraph(f"{len(dim_cards):,}", styles["tbl_cell_right"]),
            Paragraph("<font name='ReportMono' size='7.2'>card_id</font> (PK), <font name='ReportMono' size='7.2'>customer_id, card_type, credit_limit &gt; 0, home_city, issue_date</font>", styles["tbl_cell"]),
        ],
        [
            Paragraph("dim_merchants", styles["tbl_cell_bold"]),
            Paragraph("Dimension: 1 row per merchant", styles["tbl_cell"]),
            Paragraph(f"{len(dim_merch):,}", styles["tbl_cell_right"]),
            Paragraph("<font name='ReportMono' size='7.2'>merchant_id</font> (PK), <font name='ReportMono' size='7.2'>merchant_name, merchant_category, city, risk_tier</font> (Low/Medium/High)", styles["tbl_cell"]),
        ],
        [
            Paragraph("dim_date", styles["tbl_cell_bold"]),
            Paragraph(f"Dimension: 1 row per Q1 day ({date_min}–{date_max})", styles["tbl_cell"]),
            Paragraph(f"{len(dim_date):,}", styles["tbl_cell_right"]),
            Paragraph("<font name='ReportMono' size='7.2'>date_key</font> (PK, YYYYMMDD), <font name='ReportMono' size='7.2'>full_date, day_of_week, month, year, is_weekend</font> (26 wknd / 64 wkday)", styles["tbl_cell"]),
        ],
    ]
    story.append(styled_table(schema_summary, [usable_w * 0.19, usable_w * 0.25, usable_w * 0.11, usable_w * 0.45]))
    story.append(Spacer(1, 8))

    story.append(Paragraph(
        f"During ingestion in <font name='ReportMono' size='8.4'>src/clean_and_flag.py</font>, every anomaly was deterministically resolved and recorded in "
        f"<font name='ReportMono' size='8.4'>data/clean/data_quality_log.csv</font>. Across {raw_txn_cnt:,} raw transactions, <b>{removed_cnt:,}</b> rows were dropped "
        f"(150 exact duplicates, 50 null amounts, and 40 non-positive amounts; note that 1 of 100 raw null-channel rows overlapped with dropped rows, leaving 99 imputed) "
        f"to avoid fabricating monetary distributions while strictly satisfying <font name='ReportMono' size='8.4'>CHECK (amount &gt; 0)</font>.",
        styles["body"],
    ))

    dq_rows = [
        [
            Paragraph("#", styles["tbl_hdr_center"]),
            Paragraph("Table", styles["tbl_hdr"]),
            Paragraph("Issue Type", styles["tbl_hdr"]),
            Paragraph("Column", styles["tbl_hdr"]),
            Paragraph("Rows", styles["tbl_hdr_right"]),
            Paragraph("Remediation Action &amp; Rationale", styles["tbl_hdr"]),
        ]
    ]
    for _, r in dq_log.iterrows():
        raw_issue = str(r["issue_type"])
        issue_html = escape(raw_issue)
        if raw_issue == "inconsistent_text_casing_whitespace":
            issue_html = "inconsistent_text_<br/>casing_whitespace"
        elif raw_issue == "invalid_nonpositive_amount":
            issue_html = "invalid_nonpositive_<br/>amount"
        dq_rows.append(
            [
                Paragraph(str(int(r["step_order"])), styles["tbl_cell_center"]),
                Paragraph(f"<font size='7.3'>{escape(str(r['table_name']))}</font>", styles["tbl_cell_bold"]),
                Paragraph(f"<font size='7.2'>{issue_html}</font>", styles["tbl_cell"]),
                Paragraph(f"<font name='ReportMono' size='6.8'>{escape(str(r['column_name']))}</font>", styles["tbl_cell"]),
                Paragraph(f"{int(r['rows_affected']):,}", styles["tbl_cell_right"]),
                Paragraph(f"<b>{escape(str(r['action_taken']))}</b> — {escape(str(r['details']))}", styles["tbl_cell"]),
            ]
        )
    story.append(styled_table(dq_rows, [usable_w * 0.045, usable_w * 0.175, usable_w * 0.215, usable_w * 0.16, usable_w * 0.075, usable_w * 0.33], pad_v=4.0))
    story.append(Paragraph("Table 2: Complete 8-step data quality remediation log extracted from data/clean/data_quality_log.csv.", styles["caption"]))

    # =========================================================================
    # SECTION 4: SYSTEM DESIGN & DATA MODEL
    # =========================================================================
    story.append(KeepTogether([
        section_header(4, "System Design & Data Model", styles, usable_w),
        Spacer(1, 4),
        Paragraph(
            "The analytics platform follows a decoupled <b>5-layer modular architecture</b> ensuring deterministic reproduction, database portability, and auditability:",
            styles["body"],
        ),
    ]))

    arch_rows = [
        [
            Paragraph("Layer", styles["tbl_hdr"]),
            Paragraph("Component / Script", styles["tbl_hdr"]),
            Paragraph("Responsibilities &amp; Artifacts Produced", styles["tbl_hdr"]),
        ],
        [
            Paragraph("1. Synthetic Ingestion", styles["tbl_cell_bold"]),
            Paragraph("<font name='ReportMono' size='7.3'>src/generate_data.py</font>", styles["tbl_cell"]),
            Paragraph("Generates raw Q1 2025 feeds (<font name='ReportMono' size='7.2'>cards.csv, merchants.csv, transactions.csv</font>) at <font name='ReportMono' size='7.2'>SEED=42</font> with injected anomalies and 40 midnight velocity bursts.", styles["tbl_cell"]),
        ],
        [
            Paragraph("2. Cleaning &amp; Rule Engine", styles["tbl_cell_bold"]),
            Paragraph("<font name='ReportMono' size='7.3'>src/clean_and_flag.py</font>", styles["tbl_cell"]),
            Paragraph("Deduplicates, standardizes text, logs 8 quality steps (<font name='ReportMono' size='7.2'>data_quality_log.csv</font>), computes Rules 1–3 + combined flag, and exports Star-Schema CSVs.", styles["tbl_cell"]),
        ],
        [
            Paragraph("3. Relational Warehouse", styles["tbl_cell_bold"]),
            Paragraph("<font name='ReportMono' size='6.9'>sql/schema.sql<br/>sql/schema_oracle.sql<br/>sql/queries.sql<br/>src/load_and_query.py</font>", styles["tbl_cell"]),
            Paragraph("Initializes <font name='ReportMono' size='7.2'>data/fraud_analysis.db</font> with PK/FK/CHECK constraints and 3 B-tree indexes; runs 7 analytical SQL queries to <font name='ReportMono' size='7.2'>reports/sql_results/</font>.", styles["tbl_cell"]),
        ],
        [
            Paragraph("4. KPIs, Charts &amp; QA", styles["tbl_cell_bold"]),
            Paragraph("<font name='ReportMono' size='6.9'>src/generate_kpis_and_charts.py<br/>tests/test_pipeline.py</font>", styles["tbl_cell"]),
            Paragraph("Produces <font name='ReportMono' size='7.2'>reports/kpis.json</font>, 4 high-DPI PNG charts (300 DPI), and executes 20 integrity &amp; Python-vs-SQLite reconciliation tests (<font name='ReportMono' size='7.2'>test_results.csv</font>).", styles["tbl_cell"]),
        ],
        [
            Paragraph("5. BI &amp; Presentation", styles["tbl_cell_bold"]),
            Paragraph("<font name='ReportMono' size='6.9'>app/streamlit_app.py<br/>powerbi/*.pbix<br/>notebooks/fraud_analysis.ipynb</font>", styles["tbl_cell"]),
            Paragraph("Delivers interactive KPI tiles, dynamic filtering, Altair/Power BI cross-filtering, and flagged-transaction inspection.", styles["tbl_cell"]),
        ],
    ]
    story.append(styled_table(arch_rows, [usable_w * 0.19, usable_w * 0.31, usable_w * 0.50]))
    story.append(Spacer(1, 8))

    story.append(Paragraph(
        "At the warehouse core, <font name='ReportMono' size='8.4'>fact_transactions</font> sits at the center of three <b>one-to-many (<font name='ReportMono' size='8.4'>1:*</font>)</b> "
        "relationships: <font name='ReportMono' size='8.4'>dim_cards.card_id (1) → fact_transactions.card_id (N)</font>, "
        "<font name='ReportMono' size='8.4'>dim_merchants.merchant_id (1) → fact_transactions.merchant_id (N)</font>, and "
        "<font name='ReportMono' size='8.4'>dim_date.date_key (1) → fact_transactions.date_key (N)</font>. Composite indexing on "
        "<font name='ReportMono' size='8.4'>(card_id, transaction_timestamp)</font> accelerates partitioned <font name='ReportMono' size='8.4'>LAG()</font> window scans.",
        styles["body"],
    ))

    er_path = PROJECT_ROOT / "reports" / "er_diagram.png"
    er_img = scaled_image(er_path, usable_w, 3.65 * inch)
    story.append(KeepTogether([
        er_img,
        Paragraph("Figure 1: Star-Schema Entity-Relationship diagram illustrating 1:N relationships, PK/FK constraints, and Oracle SQL type mappings (reports/er_diagram.png).", styles["caption"]),
    ]))

    # =========================================================================
    # SECTION 5: IMPLEMENTATION
    # =========================================================================
    story.append(KeepTogether([
        section_header(5, "Implementation", styles, usable_w),
        Spacer(1, 4),
        Paragraph("5.1 Python Cleaning &amp; Fraud Rule Engine (clean_and_flag.py)", styles["h2"]),
        Paragraph(
            f"The cleaning module processes dimension tables before facts so referential integrity sets (<font name='ReportMono' size='8.4'>valid_card_ids</font>, "
            f"<font name='ReportMono' size='8.4'>valid_merchant_ids</font>) are validated prior to rule computation. Cleaned records are sorted by "
            f"<font name='ReportMono' size='8.4'>(card_id, transaction_timestamp, transaction_id)</font>, and three deterministic baseline rules are evaluated strictly "
            f"without using the post-hoc evaluation label <font name='ReportMono' size='8.4'>is_fraud</font>:",
            styles["body"],
        ),
    ]))

    rule_logic_rows = [
        [
            Paragraph("Rule Flag", styles["tbl_hdr"]),
            Paragraph("Detection Mechanism &amp; Thresholds", styles["tbl_hdr"]),
            Paragraph("Verified Parameters (Q1 2025)", styles["tbl_hdr"]),
        ],
        [
            Paragraph("Rule 1: Amount Outlier\n(rule_outlier_flag)", styles["tbl_cell_bold"]),
            Paragraph("Flags transactions whose global amount Z-score exceeds 2.0 sample standard deviations (<font name='ReportMono' size='7.2'>ddof=1</font>).", styles["tbl_cell"]),
            Paragraph(f"Mean = ₹{mean_amt:,.2f}; Std = ₹{std_amt:,.2f}; Cutoff &gt; <b>₹{z2_cutoff:,.2f}</b> (Median ₹{median_amt:,.2f}).", styles["tbl_cell"]),
        ],
        [
            Paragraph("Rule 2: Velocity Check\n(rule_velocity_flag)", styles["tbl_cell_bold"]),
            Paragraph("Flags transactions occurring within <b>≤ 600 seconds (10 min)</b> of either the previous or next transaction on the same <font name='ReportMono' size='7.2'>card_id</font>.", styles["tbl_cell"]),
            Paragraph(f"Bidirectional adjacency (<font name='ReportMono' size='7.2'>shift(1)</font> &amp; <font name='ReportMono' size='7.2'>shift(-1)</font>) captures both legs of cross-day pairs; SQL <font name='ReportMono' size='7.2'>LAG()</font> finds {len(q3)} trailing events ({q3['seconds_since_prev'].min():.0f}s–{q3['seconds_since_prev'].max():.0f}s).", styles["tbl_cell"]),
        ],
        [
            Paragraph("Rule 3: Midnight Anomaly\n(rule_midnight_flag)", styles["tbl_cell_bold"]),
            Paragraph("Flags transactions inside the <b>23:55–00:05</b> boundary window that also satisfy <font name='ReportMono' size='7.2'>amount ≥ ₹8,000</font> OR <font name='ReportMono' size='7.2'>rule_velocity_flag = 1</font>.", styles["tbl_cell"]),
            Paragraph("Isolates cross-midnight bursts while filtering out routine low-ticket late-night purchases.", styles["tbl_cell"]),
        ],
        [
            Paragraph("Combined Union\n(any_rule_flagged)", styles["tbl_cell_bold"]),
            Paragraph("Logical <font name='ReportMono' size='7.2'>OR</font> union across Rules 1, 2, and 3 to maximize fraud capture for analyst triage.", styles["tbl_cell"]),
            Paragraph(f"Adds <b>+{r2_r3_unique_tp}</b> unique True Positives beyond Rule 1 alone ({r1_tp} → {int(o['true_positives'])} TP).", styles["tbl_cell"]),
        ],
    ]
    story.append(styled_table(rule_logic_rows, [usable_w * 0.24, usable_w * 0.42, usable_w * 0.34]))
    story.append(Spacer(1, 6))

    story.append(Paragraph("5.2 SQL Schema Portability &amp; Window-Function Velocity Checks", styles["h2"]))
    story.append(Paragraph(
        "Dual DDL scripts (<font name='ReportMono' size='8.4'>sql/schema.sql</font> for SQLite with <font name='ReportMono' size='8.4'>PRAGMA foreign_keys = ON</font>, and "
        "<font name='ReportMono' size='8.4'>sql/schema_oracle.sql</font> for Oracle 11g–23c) enforce identical domain integrity: positive amounts/limits, "
        "enumerated <font name='ReportMono' size='8.4'>risk_tier</font> (<font name='ReportMono' size='8.4'>Low/Medium/High</font>) and <font name='ReportMono' size='8.4'>channel</font> domains, "
        "and binary flag constraints (<font name='ReportMono' size='8.4'>0/1</font>). In <font name='ReportMono' size='8.4'>sql/queries.sql</font>, Query 3 computes inter-transaction intervals "
        "using <font name='ReportMono' size='8.4'>LAG(transaction_timestamp) OVER (PARTITION BY card_id ORDER BY transaction_timestamp)</font>, converting elapsed time to seconds via "
        "<font name='ReportMono' size='8.4'>julianday()</font> in SQLite (or <font name='ReportMono' size='8.4'>EXTRACT</font> / date arithmetic in Oracle) and surfacing all "
        f"<b>{len(q3)}</b> follow-on rapid transactions within ≤600s ({int(q3['is_fraud'].sum())} labelled fraud). Query 4 uses <font name='ReportMono' size='8.4'>strftime('%H:%M')</font> "
        "(Oracle <font name='ReportMono' size='8.4'>TO_CHAR(..., 'HH24:MI')</font>) to isolate the midnight boundary.",
        styles["body"],
    ))

    story.append(Paragraph("5.3 Three-View Power BI &amp; Interactive Streamlit Dashboard Design", styles["h2"]))
    story.append(Paragraph(
        "Operational analytics are delivered across <font name='ReportMono' size='8.4'>powerbi/creditcard_fraud_detection_.pbix</font> and <font name='ReportMono' size='8.4'>app/streamlit_app.py</font>, "
        "organized into three complementary analytical views backed by the <font name='ReportMono' size='8.4'>1:*</font> Star Schema:",
        styles["body"],
    ))
    bi_rows = [
        [
            Paragraph("Dashboard View / Page", styles["tbl_hdr"]),
            Paragraph("Primary Visuals &amp; Slicers", styles["tbl_hdr"]),
            Paragraph("Analytical Purpose", styles["tbl_hdr"]),
        ],
        [
            Paragraph("Page 1: Executive KPI &amp; Trend Overview", styles["tbl_cell_bold"]),
            Paragraph("KPI cards (Total Txns, Volume INR, Fraud Count/Rate, Flagged Count, Precision %, Recall %); global slicers (<font name='ReportMono' size='7.2'>full_date, risk_tier, card_type, channel, status</font>); daily/annual trend chart.", styles["tbl_cell"]),
            Paragraph("Real-time executive monitoring of detection yield, alert volume, and temporal spikes.", styles["tbl_cell"]),
        ],
        [
            Paragraph("Page 2: Segment, Channel &amp; Midnight Risk", styles["tbl_cell_bold"]),
            Paragraph("Channel × Risk Tier fraud-rate heatmap; <font name='ReportMono' size='7.2'>merchant_category</font> &amp; <font name='ReportMono' size='7.2'>city</font> fraud breakdowns; <font name='ReportMono' size='7.2'>card_type</font> summary matrix; Rule 1–3 bar chart &amp; Midnight vs. Regular comparison.", styles["tbl_cell"]),
            Paragraph("Pinpoints Critical Risk segments (Online across all risk tiers) and midnight boundary concentration.", styles["tbl_cell"]),
        ],
        [
            Paragraph("Page 3: Flagged Queue &amp; Star-Schema Drill-Through", styles["tbl_cell_bold"]),
            Paragraph("Top 100 flagged-transactions table sorted by amount with rule-trigger attribution (<font name='ReportMono' size='7.2'>rule_outlier_flag, rule_velocity_flag, rule_midnight_flag</font>) and Star-Schema cross-filtering.", styles["tbl_cell"]),
            Paragraph("Supports fraud-ops case triage, false-positive auditing, and card/merchant drill-through.", styles["tbl_cell"]),
        ],
    ]
    story.append(styled_table(bi_rows, [usable_w * 0.24, usable_w * 0.48, usable_w * 0.28]))
    story.append(Spacer(1, 8))

    story.append(Paragraph("5.4 Interactive Streamlit Dashboard Views", styles["h2"]))
    story.append(Paragraph(
        "The Streamlit web application (<font name='ReportMono' size='8.4'>app/streamlit_app.py</font>) joins all four Star-Schema CSVs in memory and exposes "
        "a dark-themed analyst workspace with sidebar controls (Date Range, Payment Channel multiselect, Merchant Risk Tier multiselect, and Rule/Fraud Status selector) "
        "driving live KPI tiles, Altair visualizations, and a sortable flagged-transaction inspection table.",
        styles["body"],
    ))

    st_ov_img = framed_image(PROJECT_ROOT / "assets" / "Screenshot 2026-12-13 172846.png", usable_w, 3.05 * inch)
    story.append(KeepTogether([
        st_ov_img,
        Paragraph(
            "Figure 2: Streamlit Dashboard Overview (full Q1 2025 slice: 9,990 / 9,990 txns, ₹35,407,828.37 INR) showing top KPI tiles "
            "(296 fraud, 344 flagged, 75.00% Precision / 87.16% Recall), Chart 1 (Rule Precision vs. Recall), and Chart 2 (Channel × Risk Tier heatmap).",
            styles["caption"],
        ),
    ]))

    st_tbl_img = framed_image(PROJECT_ROOT / "assets" / "Screenshot 2026-12-13 194506.png", usable_w, 3.05 * inch)
    story.append(KeepTogether([
        st_tbl_img,
        Paragraph(
            "Figure 3: Streamlit Filtered Fraud Slice (Mar 2025, is_fraud == 1: 75 / 9,990 txns) displaying Chart 3A (Daily Labelled Fraud vs. "
            "Rule-Flagged trend), Chart 3B (Midnight Window comparison), and the expandable Top Flagged Transactions table with per-rule flags.",
            styles["caption"],
        ),
    ]))

    story.append(Paragraph("5.5 Power BI Executive, Segment &amp; Drill-Through Dashboard Views", styles["h2"]))
    story.append(Paragraph(
        "The Power BI workbook (<font name='ReportMono' size='8.4'>powerbi/creditcard_fraud_detection_.pbix</font>) connects the Star Schema via explicit "
        "<font name='ReportMono' size='8.4'>1:*</font> relationships (<font name='ReportMono' size='8.4'>dim_cards</font>, <font name='ReportMono' size='8.4'>dim_merchants</font>, "
        "and <font name='ReportMono' size='8.4'>dim_date</font> filtering <font name='ReportMono' size='8.4'>fact_transactions</font>) across three analytical report pages plus the data model view:",
        styles["body"],
    ))

    pbi_p1_img = framed_image(PROJECT_ROOT / "assets" / "Screenshot 2026-12-13 194528.png", usable_w, 2.85 * inch)
    story.append(KeepTogether([
        pbi_p1_img,
            Paragraph(
            "Figure 4: Power BI Page 1 (Executive KPI Overview) featuring six KPI cards (shown filtered to 26 Jan–31 Mar 2025: 7,213 txns, 231 flagged, "
            "69.70% Precision, 186 fraud, 86.56% Recall, 2.58% Fraud Rate) alongside risk_tier, card_type, and full_date slicers.",
            styles["caption"],
        ),
    ]))

    pbi_p2_img = framed_image(PROJECT_ROOT / "assets" / "Screenshot 2026-12-13 194547.png", usable_w, 2.85 * inch)
    story.append(KeepTogether([
        pbi_p2_img,
        Paragraph(
            "Figure 5: Power BI Page 2 (Segment &amp; Category Breakdown) illustrating Fraud Rate (%) by merchant_category, Labelled Fraud vs. Total Transactions "
            "by risk_tier, Labelled Fraud Count by city, the card_type summary matrix (9,990 txns, 2.96% fraud rate, 296 fraud), and category/city slicers.",
            styles["caption"],
        ),
    ]))

    pbi_p3_img = framed_image(PROJECT_ROOT / "assets" / "Screenshot 2026-12-13 222936.png", usable_w, 2.75 * inch)
    story.append(KeepTogether([
        pbi_p3_img,
        Paragraph(
            "Figure 6: Power BI Page 3 (Drill-Through &amp; Transaction Detail) with back-navigation button, a comparative bar chart of Rule 1/2/3 flagged counts "
            "against Labelled Fraud, and a granular transaction-level audit table (transaction_id, date hierarchy, amount, channel, merchant_name, risk_tier).",
            styles["caption"],
        ),
    ]))

    pbi_model_img = framed_image(PROJECT_ROOT / "assets" / "Screenshot 2026-12-13 162333.png", usable_w * 0.92, 2.55 * inch)
    story.append(KeepTogether([
        pbi_model_img,
        Paragraph(
            "Figure 7: Power BI Star-Schema Model View confirming active 1:* single-direction filter propagation from dim_cards, dim_merchants, "
            "and dim_date into fact_transactions.",
            styles["caption"],
        ),
    ]))

    # =========================================================================
    # SECTION 6: RESULTS
    # =========================================================================
    story.append(KeepTogether([
        section_header(6, "Results", styles, usable_w),
        Spacer(1, 5),
        build_kpi_card_row(kpis, usable_w),
        Spacer(1, 8),
        Paragraph("6.1 Rule-by-Rule vs. Combined Performance", styles["h2"]),
        Paragraph(
            f"Table 3 compares each individual rule against the combined <font name='ReportMono' size='8.4'>any_rule_flagged</font> union across all {clean_txn_cnt:,} cleaned transactions "
            f"({int(o['labelled_fraud_count']):,} labelled fraud cases). Rule 1 provides high precision (<b>94.04%</b>), while Rules 2 and 3 capture moderate-value "
            f"bursts below ₹{z2_cutoff:,.0f}, lifting combined Recall from <b>74.66%</b> to <b>87.16%</b>.",
            styles["body"],
        ),
    ]))

    r_rows = [
        [
            Paragraph("Detection Rule", styles["tbl_hdr"]),
            Paragraph("Flagged", styles["tbl_hdr_right"]),
            Paragraph("True Positives", styles["tbl_hdr_right"]),
            Paragraph("False Positives", styles["tbl_hdr_right"]),
            Paragraph("Precision (%)", styles["tbl_hdr_right"]),
            Paragraph("Recall (%)", styles["tbl_hdr_right"]),
        ]
    ]
    for _, r in q7.iterrows():
        flg = int(r["flagged_count"])
        tp = int(r["true_positives"])
        fp = flg - tp
        r_rows.append(
            [
                Paragraph(escape(str(r["rule_name"])), styles["tbl_cell_bold"]),
                Paragraph(f"{flg:,}", styles["tbl_cell_right"]),
                Paragraph(f"{tp:,}", styles["tbl_cell_right"]),
                Paragraph(f"{fp:,}", styles["tbl_cell_right"]),
                Paragraph(f"{float(r['precision_pct']):.2f}%", styles["tbl_cell_right"]),
                Paragraph(f"{float(r['recall_pct']):.2f}%", styles["tbl_cell_right"]),
            ]
        )
    r_rows.append(
        [
            Paragraph("Combined (any_rule_flagged = 1)", styles["tbl_cell_crimson"]),
            Paragraph(f"<b>{int(o['flagged_count']):,}</b>", styles["tbl_cell_right"]),
            Paragraph(f"<b>{int(o['true_positives']):,}</b>", styles["tbl_cell_right"]),
            Paragraph(f"<b>{int(o['false_positives']):,}</b>", styles["tbl_cell_right"]),
            Paragraph(f"<b>{o['precision_pct']:.2f}%</b>", styles["tbl_cell_right"]),
            Paragraph(f"<b>{o['recall_pct']:.2f}%</b>", styles["tbl_cell_right"]),
        ]
    )
    story.append(styled_table(r_rows, [usable_w * 0.34, usable_w * 0.12, usable_w * 0.14, usable_w * 0.14, usable_w * 0.13, usable_w * 0.13], highlight_rows=[4]))
    story.append(Spacer(1, 6))

    c1_img = scaled_image(PROJECT_ROOT / "reports" / "charts" / "01_rule_precision_recall.png", usable_w, 2.75 * inch)
    story.append(KeepTogether([
        c1_img,
        Paragraph("Figure 8: Precision vs. Recall across Rules 1–3 and the combined detection union (reports/charts/01_rule_precision_recall.png).", styles["caption"]),
    ]))

    story.append(Paragraph("6.2 Channel × Merchant Risk Tier Analysis", styles["h2"]))
    story.append(Paragraph(
        f"Evaluating SQL query <font name='ReportMono' size='8.4'>q2_fraud_by_channel_and_risk_tier.csv</font> across all 15 Channel × Risk Tier segments reveals a striking structural concentration: "
        f"the <b>Online</b> channel generates {online_cnt:,} transactions ({100.0*online_cnt/clean_txn_cnt:.2f}% of count, ₹{online_vol:,.2f} INR) yet accounts for "
        f"<b>{online_fraud:,} of {int(o['labelled_fraud_count']):,} fraud cases ({online_fraud_share:.2f}%)</b> at an aggregate fraud rate of <b>{online_fraud_rate:.2f}%</b>. "
        f"All three Online risk tiers exceed the ≥5.0% <i>Critical Risk</i> threshold.",
        styles["body"],
    ))

    seg_rows = [
        [
            Paragraph("Channel", styles["tbl_hdr"]),
            Paragraph("Risk Tier", styles["tbl_hdr"]),
            Paragraph("Txns", styles["tbl_hdr_right"]),
            Paragraph("Volume (INR)", styles["tbl_hdr_right"]),
            Paragraph("Fraud", styles["tbl_hdr_right"]),
            Paragraph("Fraud Rate", styles["tbl_hdr_right"]),
            Paragraph("Flagged", styles["tbl_hdr_right"]),
            Paragraph("Risk Status", styles["tbl_hdr_center"]),
        ]
    ]
    crit_indices: list[int] = []
    for idx, (_, r) in enumerate(q2.iterrows(), start=1):
        status = str(r["segment_risk_status"])
        is_crit = status == "Critical Risk"
        if is_crit:
            crit_indices.append(idx)
        status_style = styles["tbl_cell_crimson"] if is_crit else styles["tbl_cell_center"]
        seg_rows.append(
            [
                Paragraph(escape(str(r["channel"])), styles["tbl_cell_bold"]),
                Paragraph(escape(str(r["risk_tier"])), styles["tbl_cell"]),
                Paragraph(f"{int(r['txn_count']):,}", styles["tbl_cell_right"]),
                Paragraph(f"₹{float(r['total_amount']):,.2f}", styles["tbl_cell_right"]),
                Paragraph(f"{int(r['fraud_count']):,}", styles["tbl_cell_right"]),
                Paragraph(f"{float(r['fraud_rate_pct']):.2f}%", styles["tbl_cell_right"]),
                Paragraph(f"{int(r['flagged_count']):,}", styles["tbl_cell_right"]),
                Paragraph(escape(status), status_style),
            ]
        )
    story.append(styled_table(
        seg_rows,
        [usable_w * 0.13, usable_w * 0.10, usable_w * 0.08, usable_w * 0.19, usable_w * 0.08, usable_w * 0.11, usable_w * 0.10, usable_w * 0.21],
        highlight_rows=crit_indices,
    ))
    story.append(Spacer(1, 6))

    c2_img = scaled_image(PROJECT_ROOT / "reports" / "charts" / "02_fraud_by_channel_risk.png", usable_w * 0.92, 2.75 * inch)
    story.append(KeepTogether([
        c2_img,
        Paragraph("Figure 9: Fraud rate (%) heatmap by Payment Channel and Merchant Risk Tier (reports/charts/02_fraud_by_channel_risk.png).", styles["caption"]),
    ]))

    story.append(Paragraph("6.3 Midnight Boundary, Temporal Trends &amp; Top Exposed Merchants", styles["h2"]))
    mid_row = q4[q4["time_window"].str.contains("Midnight")].iloc[0]
    reg_row = q4[~q4["time_window"].str.contains("Midnight")].iloc[0]
    story.append(Paragraph(
        f"Transactions within the 10-minute <b>Midnight Window (23:55–00:05)</b> represent {int(mid_row['txn_count']):,} events (1.45% of dataset) with an average ticket of "
        f"<b>₹{float(mid_row['avg_amount']):,.2f}</b> and a <b>{float(mid_row['fraud_rate_pct']):.2f}% fraud rate</b> ({int(mid_row['labelled_fraud'])}/{int(mid_row['txn_count'])}), "
        f"which is <b>{float(mid_row['fraud_rate_pct'])/float(reg_row['fraud_rate_pct']):.1f}×</b> higher than Regular Hours ({float(reg_row['fraud_rate_pct']):.2f}%, "
        f"avg ₹{float(reg_row['avg_amount']):,.2f}). Across Q1 months (<font name='ReportMono' size='8.4'>q6_daily_and_weekend_trend.csv</font>), weekend fraud rates consistently exceed "
        f"weekday rates: Jan ({float(q6.loc[(q6['month']==1)&(q6['day_type']=='Weekend'),'fraud_rate_pct'].iloc[0]):.2f}% vs. {float(q6.loc[(q6['month']==1)&(q6['day_type']=='Weekday'),'fraud_rate_pct'].iloc[0]):.2f}%), "
        f"Feb ({float(q6.loc[(q6['month']==2)&(q6['day_type']=='Weekend'),'fraud_rate_pct'].iloc[0]):.2f}% vs. {float(q6.loc[(q6['month']==2)&(q6['day_type']=='Weekday'),'fraud_rate_pct'].iloc[0]):.2f}%), and "
        f"Mar ({float(q6.loc[(q6['month']==3)&(q6['day_type']=='Weekend'),'fraud_rate_pct'].iloc[0]):.2f}% vs. {float(q6.loc[(q6['month']==3)&(q6['day_type']=='Weekday'),'fraud_rate_pct'].iloc[0]):.2f}%).",
        styles["body"],
    ))

    c3_img = scaled_image(PROJECT_ROOT / "reports" / "charts" / "03_midnight_vs_regular_hours.png", usable_w, 2.45 * inch)
    story.append(KeepTogether([
        c3_img,
        Paragraph("Figure 10: Midnight boundary (23:55–00:05) vs. Regular Hours fraud rate and Q1 2025 monthly weekday/weekend trend (reports/charts/03_midnight_vs_regular_hours.png).", styles["caption"]),
    ]))

    top_m = q5.iloc[0]
    story.append(Paragraph(
        f"At the merchant level (<font name='ReportMono' size='8.4'>q5_top_merchants_by_fraud.csv</font>), the top 10 exposed merchants account for {int(q5['fraud_txns'].sum())} fraud "
        f"transactions and <b>₹{float(q5['fraud_amount_exposure'].sum()):,.2f} INR</b> in fraud exposure ({100.0*float(q5['fraud_amount_exposure'].sum())/o['fraud_exposure_inr']:.2f}% of total fraud exposure), "
        f"led by <b>{escape(str(top_m['merchant_name']))}</b> (Electronics, Pune, Low Risk tier) with {int(top_m['fraud_txns'])} fraud events ({float(top_m['fraud_rate_pct']):.2f}%) "
        f"totaling <b>₹{float(top_m['fraud_amount_exposure']):,.2f} INR</b>. Notably, 5 of the top 10 merchants by fraud exposure carry a static <font name='ReportMono' size='8.4'>Low</font> risk tier.",
        styles["body"],
    ))

    c4_img = scaled_image(PROJECT_ROOT / "reports" / "charts" / "04_top_merchants_exposure.png", usable_w * 0.96, 2.85 * inch)
    story.append(KeepTogether([
        c4_img,
        Paragraph("Figure 11: Top 10 merchants ranked by INR fraud exposure, color-coded by merchant risk tier (reports/charts/04_top_merchants_exposure.png).", styles["caption"]),
    ]))

    # =========================================================================
    # SECTION 7: INSIGHTS & RECOMMENDATIONS
    # =========================================================================
    story.append(KeepTogether([
        section_header(7, "Insights & Recommendations", styles, usable_w),
        Spacer(1, 4),
        callout_box(
            "CRITICAL FINDING: Online Channel & Midnight Boundary Drive Concentrated Exposure",
            f"Online transactions account for only <b>{100.0*online_cnt/clean_txn_cnt:.2f}%</b> of total transaction count yet produce <b>{online_fraud_share:.2f}%</b> "
            f"({online_fraud}/{int(o['labelled_fraud_count'])}) of all labelled fraud (6.90%–7.87% across all merchant risk tiers). Simultaneously, the 10-minute "
            f"<font name='ReportMono' size='7.8'>23:55–00:05</font> midnight boundary exhibits a <b>42.07%</b> fraud rate—over 17× higher than regular hours.",
            styles,
            usable_w,
            alert=True,
        ),
        Spacer(1, 7),
    ]))

    story.append(Paragraph(
        f"• <b>Precision–Recall Trade-Off Across Rules:</b> Rule 1 (Outlier, Z &gt; 2.0) achieves <b>94.04%</b> precision with only 14 false positives, making it suitable for high-confidence "
        f"automated holds. However, it misses 75 fraud cases below ₹{z2_cutoff:,.0f}. Layering Rules 2 &amp; 3 rescues <b>+{r2_r3_unique_tp}</b> additional true positives (+12.50 pp recall to 87.16%), "
        f"while introducing 72 incremental false positives—predominantly from Rule 2 (42.96% precision) flagging legitimate rapid daytime Contactless/POS taps.",
        styles["bullet"],
    ))
    story.append(Paragraph(
        "• <b>Static Merchant Risk Tiers Lag Observed Exposure:</b> Five of the top 10 highest-exposure merchants—including #1 <font name='ReportMono' size='8.4'>Merchant_043_ELEC</font> "
        "(₹584,114.64) and #2 <font name='ReportMono' size='8.4'>Merchant_040_Trav</font> (₹576,168.71)—are labelled <font name='ReportMono' size='8.4'>Low</font> risk, demonstrating that "
        "static onboarding tiers fail to capture channel-driven and high-ticket abuse.",
        styles["bullet"],
    ))
    story.append(Spacer(1, 4))

    rec_rows = [
        [
            Paragraph("Priority", styles["tbl_hdr_center"]),
            Paragraph("Operational Recommendation", styles["tbl_hdr"]),
            Paragraph("Expected Impact on Precision / Exposure", styles["tbl_hdr"]),
        ],
        [
            Paragraph("<b>P1</b>", styles["tbl_cell_crimson"]),
            Paragraph("<b>Enforce Mandatory Step-Up Auth on Online High-Value &amp; Midnight Traffic:</b> Trigger 3DS/OTP challenges for Online transactions ≥₹8,000 inside <font name='ReportMono' size='7.2'>23:55–00:05</font> and Z &gt; 2.0 outliers.", styles["tbl_cell"]),
            Paragraph("Directly targets the 42.07% midnight fraud window and 64.53% Online fraud share with minimal friction on regular POS/ATM traffic.", styles["tbl_cell"]),
        ],
        [
            Paragraph("<b>P2</b>", styles["tbl_cell_bold"]),
            Paragraph("<b>Refine Rule 2 Velocity Scoping:</b> Restrict daytime rapid-velocity alerts (≤600s) to Online transactions or require a minimum ticket floor (e.g., ≥₹5,000) for Contactless/POS.", styles["tbl_cell"]),
            Paragraph("Eliminates low-value daytime Contactless false positives while preserving cross-midnight Online burst recall.", styles["tbl_cell"]),
        ],
        [
            Paragraph("<b>P3</b>", styles["tbl_cell_bold"]),
            Paragraph("<b>Adopt Tiered Alert Dispositioning:</b> Route Rule 1 (94.04% P) &amp; Rule 3 (71.76% P) to immediate soft-block/OTP; route standalone daytime Rule 2 hits to passive analyst review.", styles["tbl_cell"]),
            Paragraph("Aligns customer friction to rule precision while maintaining 87.16% combined fraud recall.", styles["tbl_cell"]),
        ],
        [
            Paragraph("<b>P4</b>", styles["tbl_cell_bold"]),
            Paragraph("<b>Dynamic Rolling Merchant Risk Re-Tiering:</b> Re-score <font name='ReportMono' size='7.2'>dim_merchants.risk_tier</font> monthly using trailing 30-day fraud rate and INR exposure.", styles["tbl_cell"]),
            Paragraph("Upgrades high-exposure Low-tier merchants (<font name='ReportMono' size='7.2'>MERCH_043, MERCH_040, MERCH_042, MERCH_053</font>) to tighter monitoring.", styles["tbl_cell"]),
        ],
    ]
    story.append(styled_table(rec_rows, [usable_w * 0.09, usable_w * 0.51, usable_w * 0.40]))
    story.append(Spacer(1, 8))

    # =========================================================================
    # SECTION 8: TESTING & VALIDATION
    # =========================================================================
    passed_cnt = int((test_df["status"] == "PASS").sum())
    story.append(KeepTogether([
        section_header(8, "Testing & Validation", styles, usable_w),
        Spacer(1, 4),
        Paragraph(
            f"Pipeline correctness is gated by 20 automated checks in <font name='ReportMono' size='8.4'>tests/test_pipeline.py</font>, persisted to "
            f"<font name='ReportMono' size='8.4'>reports/test_results.csv</font>. All <b>{passed_cnt}/{len(test_df)} checks PASS</b> across five validation dimensions: "
            f"Primary Key uniqueness (T01–T04), zero required nulls (T05–T08), value-range &amp; domain constraints (T09–T13), exact Python-to-SQLite reconciliation "
            f"(T14–T17: 9,990 rows, ₹35,407,828.37 INR, 296 fraud, 344 flagged), and Star-Schema referential integrity (T18–T20: 0 orphan keys).",
            styles["body"],
        ),
    ]))

    t_rows = [
        [
            Paragraph("ID", styles["tbl_hdr_center"]),
            Paragraph("Category", styles["tbl_hdr"]),
            Paragraph("Test Check", styles["tbl_hdr"]),
            Paragraph("Status", styles["tbl_hdr_center"]),
            Paragraph("Expected / Actual", styles["tbl_hdr"]),
            Paragraph("Scope Verified", styles["tbl_hdr"]),
        ]
    ]
    for _, r in test_df.iterrows():
        st_val = str(r["status"])
        st_color = "#0F766E" if st_val == "PASS" else "#DC2626"
        t_rows.append(
            [
                Paragraph(escape(str(r["test_id"])), styles["tbl_cell_center"]),
                Paragraph(escape(str(r["category"])), styles["tbl_cell"]),
                Paragraph(escape(str(r["test_name"])), styles["tbl_cell_bold"]),
                Paragraph(f"<font color='{st_color}'><b>{escape(st_val)}</b></font>", styles["tbl_cell_center"]),
                Paragraph(f"{escape(str(r['expected']))} / {escape(str(r['actual']))}", styles["tbl_cell"]),
                Paragraph(escape(str(r["details"])), styles["tbl_cell"]),
            ]
        )
    story.append(styled_table(t_rows, [usable_w * 0.06, usable_w * 0.16, usable_w * 0.27, usable_w * 0.08, usable_w * 0.18, usable_w * 0.25], pad_v=3.2))
    story.append(Paragraph("Table 4: Automated 20-check pipeline verification matrix from reports/test_results.csv (20/20 PASS).", styles["caption"]))

    # =========================================================================
    # SECTION 9: LIMITATIONS
    # =========================================================================
    story.append(KeepTogether([
        section_header(9, "Limitations", styles, usable_w),
        Spacer(1, 4),
        Paragraph(
            "Three structural constraints should be weighed when generalizing these findings to production banking environments:",
            styles["body"],
        ),
    ]))
    story.append(Paragraph(
        f"• <b>Synthetic Q1 2025 Dataset Scope:</b> All records originate from a deterministic generator (<font name='ReportMono' size='8.4'>SEED = 42</font>) spanning 90 days "
        f"({date_min} to {date_max}), 200 cards, 60 merchants, and single-currency INR transactions. It does not capture holiday seasonality, cross-border FX exposure, "
        f"or delayed chargeback label arrival.",
        styles["bullet"],
    ))
    story.append(Paragraph(
        "• <b>Static Rule Thresholds vs. Adaptive Machine Learning:</b> Fixed heuristic boundaries (<font name='ReportMono' size='8.4'>Z &gt; 2.0</font>, <font name='ReportMono' size='8.4'>≤ 600s</font>, "
        "<font name='ReportMono' size='8.4'>23:55–00:05 &amp; ≥ ₹8,000</font>) are highly explainable but cannot adapt automatically to concept drift or non-linear feature interactions "
        "(e.g., merchant category × card utilization × geolocation) that gradient-boosted ensembles or calibrated anomaly models learn.",
        styles["bullet"],
    ))
    story.append(Paragraph(
        f"• <b>Absence of Pre-2025 Cardholder History:</b> Because no historical baseline prior to 2025-01-01 exists, Rule 1 relies on global sample statistics "
        f"(mean ₹{mean_amt:,.2f}, std ₹{std_amt:,.2f}) rather than personalized per-card spend baselines or credit-limit utilization ratios, contributing to the "
        f"{int(o['false_negatives'])} missed fraud cases (False Negatives) and {int(o['false_positives'])} False Positives.",
        styles["bullet"],
    ))
    story.append(Spacer(1, 4))

    # =========================================================================
    # SECTION 10: CONCLUSION
    # =========================================================================
    story.append(KeepTogether([
        section_header(10, "Conclusion", styles, usable_w),
        Spacer(1, 4),
        Paragraph(
            f"Project #7 demonstrates a complete, production-structured fraud analytics workflow—from messy raw ingestion ({raw_txn_cnt:,} transactions) through "
            f"audited cleaning (8 logged remediation steps), dual SQLite/Oracle Star-Schema modeling, and multi-rule detection. Combining statistical amount outlier checks, "
            f"continuous <font name='ReportMono' size='8.4'>LAG</font>/<font name='ReportMono' size='8.4'>LEAD</font> card velocity windowing, and midnight-boundary heuristics yields "
            f"<b>{o['precision_pct']:.2f}% Precision</b> and <b>{o['recall_pct']:.2f}% Recall</b> across {clean_txn_cnt:,} validated transactions totaling ₹{o['total_volume_inr']:,.2f} INR. "
            f"With <b>{passed_cnt}/{len(test_df)} automated integrity tests passing</b> and interactive Streamlit and Power BI views grounded in reconciled SQL outputs, the framework "
            f"establishes a transparent, auditable baseline ready for channel-specific threshold tuning and supervised ML scoring.",
            styles["body"],
        ),
        Spacer(1, 4),
        callout_box(
            "EXECUTIVE TAKEAWAY",
            "Transparent, SQL-reconciled rule engines remain essential first-line controls in banking: pairing high-precision outlier detection (94.04% P) with continuous "
            "cross-midnight velocity windowing lifts fraud capture to 87.16% while pinpointing Online and 23:55–00:05 traffic for immediate step-up authentication.",
            styles,
            usable_w,
            alert=False,
        ),
        Spacer(1, 6),
    ]))

    # =========================================================================
    # SECTION 11: REFERENCES
    # =========================================================================
    story.append(KeepTogether([
        section_header(11, "References", styles, usable_w),
        Spacer(1, 3),
    ]))
    ref_rows = [
        [
            Paragraph("Asset Category", styles["tbl_hdr"]),
            Paragraph("Workspace File Path(s)", styles["tbl_hdr"]),
            Paragraph("Description", styles["tbl_hdr"]),
        ],
        [
            Paragraph("Pipeline Scripts", styles["tbl_cell_bold"]),
            Paragraph("<font name='ReportMono' size='6.7'>src/generate_data.py, src/clean_and_flag.py<br/>src/load_and_query.py, src/generate_kpis_and_charts.py<br/>src/generate_report_pdf.py</font>", styles["tbl_cell"]),
            Paragraph("Data synthesis, cleaning &amp; flagging, SQLite ETL/queries, KPI/charts, and PDF builder.", styles["tbl_cell"]),
        ],
        [
            Paragraph("SQL DDL &amp; Queries", styles["tbl_cell_bold"]),
            Paragraph("<font name='ReportMono' size='6.7'>sql/schema.sql, sql/schema_oracle.sql, sql/queries.sql</font>", styles["tbl_cell"]),
            Paragraph("SQLite &amp; Oracle Star-Schema DDL (PK, FK, CHECK, indexes) and 7 analytical queries.", styles["tbl_cell"]),
        ],
        [
            Paragraph("Datasets &amp; DB", styles["tbl_cell_bold"]),
            Paragraph("<font name='ReportMono' size='6.7'>data/raw/*.csv, data/clean/dim_{cards,merchants,date}.csv<br/>data/clean/{fact_transactions,data_quality_log}.csv, data/fraud_analysis.db</font>", styles["tbl_cell"]),
            Paragraph("Raw inputs (10,230 txns), cleaned Star-Schema CSVs (9,990 facts), audit log &amp; SQLite DB.", styles["tbl_cell"]),
        ],
        [
            Paragraph("Metrics, QA &amp; Charts", styles["tbl_cell_bold"]),
            Paragraph("<font name='ReportMono' size='6.7'>reports/kpis.json, reports/sql_results/q1–q7.csv, reports/test_results.csv<br/>reports/er_diagram.png, reports/charts/01–04*.png</font>", styles["tbl_cell"]),
            Paragraph("Verified KPI JSON, 7 SQL tables, 20/20 PASS QA log, ER diagram &amp; 300-DPI charts.", styles["tbl_cell"]),
        ],
        [
            Paragraph("Dashboards &amp; Docs", styles["tbl_cell_bold"]),
            Paragraph("<font name='ReportMono' size='6.7'>app/streamlit_app.py, powerbi/creditcard_fraud_detection_.pbix<br/>assets/Screenshot*.png, notebooks/fraud_analysis.ipynb<br/>README.md, data_dictionary.md</font>", styles["tbl_cell"]),
            Paragraph("Interactive Streamlit app, Power BI workbook, dashboard screenshots, notebook &amp; docs.", styles["tbl_cell"]),
        ],
    ]
    story.append(styled_table(ref_rows, [usable_w * 0.16, usable_w * 0.49, usable_w * 0.35], pad_v=2.8))

    doc.build(story, canvasmaker=NumberedCanvas)
    print(f"[OK] Generated PDF report -> {OUTPUT_PDF}")


if __name__ == "__main__":
    build_pdf()
