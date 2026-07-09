

from __future__ import annotations

import io
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from reportlab.lib import colors
from reportlab.lib.enums import TA_JUSTIFY, TA_LEFT, TA_RIGHT, TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    Image,
    KeepInFrame,
    KeepTogether,
    ListFlowable,
    ListItem,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table as PlatypusTable,
    TableStyle,
)

from . import charts as chart_module, config
from .schemas import ReportData, Table

logger = logging.getLogger("bull-ai")

# ---------- Unicode font registration ----------------------------------------
#
# ReportLab's built-in "Helvetica" is one of the 14 base PDF fonts and only
# covers WinAnsi/StandardEncoding — it has NO glyph for the Indian Rupee
# sign (U+20B9) or most other non-Latin-1 characters. Any of those render
# as a missing-glyph box ("tofu", shown as a black square) regardless of
# encoding settings, because the glyph simply isn't in the font.
#
# Fix: register a real Unicode TTF font and use it everywhere in place of
# Helvetica. DejaVu Sans covers U+20B9 (confirmed) and ships inside the
# matplotlib package, which this project already depends on for chart
# rendering — so this works offline with no extra download.
#
# FONT_* constants below are the names to use everywhere in this module
# instead of the literal strings "Helvetica" / "Helvetica-Bold" / etc.

FONT_REGULAR = "Helvetica"
FONT_BOLD = "Helvetica-Bold"
FONT_ITALIC = "Helvetica-Oblique"
FONT_BOLD_ITALIC = "Helvetica-BoldOblique"


def _register_unicode_fonts() -> None:
    """Register a Unicode-capable font family, preferring DejaVu Sans
    bundled with matplotlib. Falls back to Helvetica (ASCII-only, will
    show tofu boxes for ₹ etc.) only if no Unicode font can be found, so
    the app never crashes even if matplotlib isn't installed.
    """
    global FONT_REGULAR, FONT_BOLD, FONT_ITALIC, FONT_BOLD_ITALIC

    candidates = []

    # 1. matplotlib's bundled DejaVu Sans (preferred — no network needed).
    try:
        import matplotlib
        mpl_font_dir = os.path.join(
            os.path.dirname(matplotlib.__file__), "mpl-data", "fonts", "ttf"
        )
        candidates.append((
            os.path.join(mpl_font_dir, "DejaVuSans.ttf"),
            os.path.join(mpl_font_dir, "DejaVuSans-Bold.ttf"),
            os.path.join(mpl_font_dir, "DejaVuSans-Oblique.ttf"),
            os.path.join(mpl_font_dir, "DejaVuSans-BoldOblique.ttf"),
            "DejaVuSans",
        ))
    except Exception:
        pass

    # 2. Common Linux system locations for DejaVu Sans, as a fallback if
    #    matplotlib isn't installed but the OS package is.
    candidates.append((
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-BoldOblique.ttf",
        "DejaVuSans",
    ))

    for regular, bold, italic, bold_italic, family_name in candidates:
        if not os.path.isfile(regular):
            continue
        try:
            pdfmetrics.registerFont(TTFont(family_name, regular))
            if os.path.isfile(bold):
                pdfmetrics.registerFont(TTFont(f"{family_name}-Bold", bold))
            if os.path.isfile(italic):
                pdfmetrics.registerFont(TTFont(f"{family_name}-Oblique", italic))
            if os.path.isfile(bold_italic):
                pdfmetrics.registerFont(TTFont(f"{family_name}-BoldOblique", bold_italic))

            pdfmetrics.registerFontFamily(
                family_name,
                normal=family_name,
                bold=f"{family_name}-Bold" if os.path.isfile(bold) else family_name,
                italic=f"{family_name}-Oblique" if os.path.isfile(italic) else family_name,
                boldItalic=f"{family_name}-BoldOblique" if os.path.isfile(bold_italic) else family_name,
            )

            FONT_REGULAR = family_name
            FONT_BOLD = f"{family_name}-Bold" if os.path.isfile(bold) else family_name
            FONT_ITALIC = f"{family_name}-Oblique" if os.path.isfile(italic) else family_name
            FONT_BOLD_ITALIC = f"{family_name}-BoldOblique" if os.path.isfile(bold_italic) else family_name
            logger.info("pdf: registered Unicode font %s from %s", family_name, regular)
            return
        except Exception:
            logger.exception("pdf: failed to register font family from %s", regular)
            continue

    logger.warning(
        "pdf: no Unicode TTF font found (tried matplotlib's bundled DejaVu "
        "Sans and common system paths); falling back to Helvetica, which "
        "will render ₹ and other non-Latin-1 characters as blank boxes. "
        "Install matplotlib or a system font package (e.g. fonts-dejavu-core) "
        "to fix this."
    )


_register_unicode_fonts()


# ---------- colour palette (Geojit-inspired) --------------------------------

BRAND_GREEN = colors.HexColor("#186A5C")
BRAND_GREEN_DARK = colors.HexColor("#0F4A40")
BRAND_ACCENT = colors.HexColor("#3AA38C")
INK = colors.HexColor("#1F2A2A")
SUBTLE = colors.HexColor("#6B7C7A")
TABLE_HEADER_BG = colors.HexColor("#EAF3F0")
TABLE_ROW_ALT = colors.HexColor("#F6FAF8")
CARD_BG = colors.HexColor("#F0F6F4")
RULE = colors.HexColor("#C7D5D1")
POS = colors.HexColor("#2E7D5B")
NEG = colors.HexColor("#B23A3A")
NEUTRAL = colors.HexColor("#6A6A6A")

RATING_STYLE = {
    "BUY":        {"bg": colors.HexColor("#1E8449"), "fg": colors.white},
    "ACCUMULATE": {"bg": colors.HexColor("#2E86C1"), "fg": colors.white},
    "HOLD":       {"bg": colors.HexColor("#B7791F"), "fg": colors.white},
    "REDUCE":     {"bg": colors.HexColor("#CB4335"), "fg": colors.white},
    "SELL":       {"bg": colors.HexColor("#922B21"), "fg": colors.white},
}


# ---------- paragraph styles -------------------------------------------------


_base = getSampleStyleSheet()

STYLE_BODY = ParagraphStyle(
    "Body", parent=_base["BodyText"],
    fontName=FONT_REGULAR, fontSize=8.5, leading=11.5,
    textColor=INK, alignment=TA_JUSTIFY, spaceAfter=4,
)
STYLE_BODY_TIGHT = ParagraphStyle(
    "BodyTight", parent=STYLE_BODY, spaceAfter=2, leading=10.5,
)
STYLE_H2 = ParagraphStyle(
    "H2", parent=_base["Heading2"],
    fontName=FONT_BOLD, fontSize=11, leading=14,
    textColor=BRAND_GREEN_DARK, spaceBefore=4, spaceAfter=4,
)
STYLE_H3 = ParagraphStyle(
    "H3", parent=STYLE_H2,
    fontSize=9.5, leading=12, spaceBefore=2, spaceAfter=2,
)
STYLE_THESIS = ParagraphStyle(
    "Thesis", parent=_base["Heading2"],
    fontName=FONT_BOLD, fontSize=12.5, leading=15,
    textColor=BRAND_GREEN_DARK, spaceAfter=4,
)
STYLE_META = ParagraphStyle(
    "Meta", parent=STYLE_BODY,
    fontSize=7.5, leading=10, textColor=SUBTLE, alignment=TA_LEFT,
)
STYLE_BULLET = ParagraphStyle(
    "Bullet", parent=STYLE_BODY, fontSize=8.5, leading=11.5, spaceAfter=2,
)
STYLE_DISCLAIMER = ParagraphStyle(
    "Disclaimer", parent=STYLE_BODY,
    fontSize=7, leading=9, textColor=SUBTLE, alignment=TA_JUSTIFY,
)


# ---------- helpers ----------------------------------------------------------


def _p(text: Optional[str], style: ParagraphStyle = STYLE_BODY) -> Paragraph:
    return Paragraph(text or "&mdash;", style)


def _bullets(items: List[str], style: ParagraphStyle = STYLE_BULLET) -> ListFlowable:
    if not items:
        items = ["No highlights detected."]
    flow = [
        ListItem(Paragraph(item, style), leftIndent=6, bulletColor=BRAND_ACCENT)
        for item in items
    ]
    return ListFlowable(
        flow,
        bulletType="bullet",
        start="•",
        bulletFontName=FONT_BOLD,
        bulletFontSize=9,
        leftIndent=12,
        bulletOffsetY=-1,
    )


def _key_value_table(pairs: List[tuple[str, Optional[str]]], col_widths=None) -> PlatypusTable:
    data = [[k, v if v not in (None, "") else "—"] for k, v in pairs]
    tbl = PlatypusTable(data, colWidths=col_widths or [55 * mm, 30 * mm])
    tbl.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, -1), FONT_REGULAR, 8),
        ("TEXTCOLOR", (0, 0), (0, -1), INK),
        ("TEXTCOLOR", (1, 0), (1, -1), INK),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("BACKGROUND", (0, 0), (-1, 0), TABLE_HEADER_BG),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, TABLE_ROW_ALT]),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, RULE),
    ]))
    return tbl


def _data_card(title: str, pairs: List[tuple[str, Optional[str]]], width) -> PlatypusTable:
    """A titled two-column data card that scales to the given total width."""
    header = PlatypusTable([[title]], colWidths=[width])
    header.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), BRAND_GREEN),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.white),
        ("FONT", (0, 0), (-1, -1), FONT_BOLD, 8.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
    ]))
    body = _key_value_table(pairs, col_widths=[width * 0.62, width * 0.38])
    wrap = PlatypusTable([[header], [body]], colWidths=[width])
    wrap.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    return wrap


def _grid_table(t: Table, width, first_col_ratio: float = 0.32) -> PlatypusTable:
    """Render a full-width table (columns header + row labels + cells)."""
    if not t.columns and not t.rows:
        return PlatypusTable([["No data available."]], colWidths=[width])

    columns = t.columns or [""] * (1 + max((len(r.cells) for r in t.rows), default=0))
    if len(columns) < 2:
        columns = columns + [""]

    data = [columns]
    for r in t.rows:
        row = [r.label] + list(r.cells)
        # pad short rows so the grid stays rectangular
        while len(row) < len(columns):
            row.append("")
        row = row[: len(columns)]
        data.append(row)

    ncols = len(columns)
    first = width * first_col_ratio
    rest = (width - first) / max(ncols - 1, 1)
    col_widths = [first] + [rest] * (ncols - 1)

    tbl = PlatypusTable(data, colWidths=col_widths, repeatRows=1)
    style = [
        ("FONT", (0, 0), (-1, 0), FONT_BOLD, 7.5),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("BACKGROUND", (0, 0), (-1, 0), BRAND_GREEN),
        ("FONT", (0, 1), (-1, -1), FONT_REGULAR, 7.5),
        ("TEXTCOLOR", (0, 1), (-1, -1), INK),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("ALIGN", (0, 0), (0, -1), "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, TABLE_ROW_ALT]),
        ("LINEBELOW", (0, 0), (-1, 0), 0.4, BRAND_GREEN_DARK),
        ("LINEBELOW", (0, 1), (-1, -1), 0.2, RULE),
    ]

    # colour numeric cells that look negative
    for r_idx, row in enumerate(data[1:], start=1):
        for c_idx, cell in enumerate(row[1:], start=1):
            if isinstance(cell, str) and cell.strip().startswith("-") and any(ch.isdigit() for ch in cell):
                style.append(("TEXTCOLOR", (c_idx, r_idx), (c_idx, r_idx), NEG))

    tbl.setStyle(TableStyle(style))
    return tbl


def _titled(title: str, body) -> KeepTogether:
    return KeepTogether([Paragraph(title, STYLE_H2), body, Spacer(1, 4)])


# ---------- header banner (drawn on the canvas) ------------------------------


class _HeaderCanvas:
    """Draw the coloured banner + rating chip on page 1 of the document."""

    def __init__(self, data: ReportData):
        self.data = data

    def _cover_banner(self, canv, doc):
        page_w, page_h = A4
        # main banner
        canv.setFillColor(BRAND_GREEN)
        canv.rect(0, page_h - 38 * mm, page_w, 38 * mm, fill=1, stroke=0)

        # left cluster — brand + title
        canv.setFillColor(colors.white)
        canv.setFont(FONT_BOLD, 9)
        canv.drawString(15 * mm, page_h - 12 * mm, config.BRAND_NAME.upper())
        canv.setFont(FONT_REGULAR, 7.5)
        canv.drawString(15 * mm, page_h - 16 * mm, config.BRAND_TAGLINE)

        canv.setFont(FONT_REGULAR, 8)
        h = self.data.header
        canv.drawString(15 * mm, page_h - 22 * mm, (h.period or "Result Update").upper())

        canv.setFont(FONT_BOLD, 20)
        canv.drawString(15 * mm, page_h - 32 * mm, h.company_name)

        canv.setFont(FONT_REGULAR, 8.5)
        canv.drawString(15 * mm, page_h - 36.5 * mm,
                        f"Sector: {h.sector or '—'}")

        # right cluster — rating chip + target/CMP/return
        rating = (h.rating or "").upper()
        style = RATING_STYLE.get(rating, {"bg": colors.HexColor("#4A4A4A"),
                                         "fg": colors.white})
        chip_w = 40 * mm
        chip_h = 10 * mm
        chip_x = page_w - chip_w - 15 * mm
        chip_y = page_h - 18 * mm
        canv.setFillColor(style["bg"])
        canv.roundRect(chip_x, chip_y, chip_w, chip_h, 2, fill=1, stroke=0)
        canv.setFillColor(style["fg"])
        canv.setFont(FONT_BOLD, 12)
        canv.drawCentredString(chip_x + chip_w / 2, chip_y + 3, rating or "N/R")

        # target / CMP / return under chip
        canv.setFillColor(colors.white)
        canv.setFont(FONT_REGULAR, 8)
        y = chip_y - 4 * mm
        for label, value in (
            ("Target", h.target_price),
            ("CMP", h.cmp),
            ("Return", h.upside_return),
        ):
            canv.setFont(FONT_REGULAR, 7.5)
            canv.drawString(chip_x, y, label)
            canv.setFont(FONT_BOLD, 8.5)
            canv.drawRightString(chip_x + chip_w, y, value or "—")
            y -= 4 * mm

        # date badge
        canv.setFillColor(colors.white)
        canv.setFont(FONT_ITALIC, 7.5)
        canv.drawRightString(page_w - 15 * mm, page_h - 36.5 * mm,
                             h.report_date or datetime.now().strftime("%d %B %Y"))

    def _standard_banner(self, canv, doc):
        page_w, page_h = A4
        canv.setFillColor(BRAND_GREEN)
        canv.rect(0, page_h - 15 * mm, page_w, 15 * mm, fill=1, stroke=0)
        canv.setFillColor(colors.white)
        canv.setFont(FONT_BOLD, 9)
        canv.drawString(15 * mm, page_h - 9.5 * mm, config.BRAND_NAME.upper())
        canv.setFont(FONT_REGULAR, 8)
        canv.drawString(15 * mm, page_h - 13 * mm,
                        f"{self.data.header.company_name} — {self.data.header.period or 'Research Note'}")
        canv.drawRightString(page_w - 15 * mm, page_h - 11 * mm,
                             self.data.header.report_date or datetime.now().strftime("%d %B %Y"))

    def _footer(self, canv, doc):
        page_w, _ = A4
        canv.setStrokeColor(RULE)
        canv.setLineWidth(0.3)
        canv.line(15 * mm, 12 * mm, page_w - 15 * mm, 12 * mm)
        canv.setFillColor(SUBTLE)
        canv.setFont(FONT_REGULAR, 7)
        canv.drawString(15 * mm, 7.5 * mm,
                        f"{config.BRAND_NAME} · AI-Generated · Not investment advice")
        canv.drawRightString(page_w - 15 * mm, 7.5 * mm, f"Page {doc.page}")

    def cover_page(self, canv, doc):
        canv.saveState()
        self._cover_banner(canv, doc)
        self._footer(canv, doc)
        canv.restoreState()

    def standard_page(self, canv, doc):
        canv.saveState()
        self._standard_banner(canv, doc)
        self._footer(canv, doc)
        canv.restoreState()


# ---------- document assembly ------------------------------------------------


class ReportBuilder:
    def __init__(self, data: ReportData):
        self.data = data
        self.styles = getSampleStyleSheet()

    def build(self, out_path: Path) -> Path:
        buf = io.BytesIO()

        page_w, page_h = A4
        margin = 12 * mm

        cover_top = page_h - 42 * mm            # below banner
        cover_bottom = 15 * mm

        # cover: two columns
        col_gap = 6 * mm
        col_w = (page_w - 2 * margin - col_gap) / 2
        left = Frame(margin, cover_bottom, col_w,
                     cover_top - cover_bottom,
                     leftPadding=0, rightPadding=0, topPadding=0,
                     bottomPadding=0, id="cover_left")
        right = Frame(margin + col_w + col_gap, cover_bottom, col_w,
                      cover_top - cover_bottom,
                      leftPadding=0, rightPadding=0, topPadding=0,
                      bottomPadding=0, id="cover_right")

        # standard: full width, below smaller banner
        std_top = page_h - 20 * mm
        std_bottom = 15 * mm
        std_frame = Frame(margin, std_bottom, page_w - 2 * margin,
                          std_top - std_bottom,
                          leftPadding=0, rightPadding=0, topPadding=0,
                          bottomPadding=0, id="std")

        hdr = _HeaderCanvas(self.data)

        cover_tpl = PageTemplate(id="cover", frames=[left, right],
                                 onPage=hdr.cover_page)
        std_tpl = PageTemplate(id="std", frames=[std_frame],
                               onPage=hdr.standard_page)

        doc = BaseDocTemplate(buf, pagesize=A4,
                              leftMargin=margin, rightMargin=margin,
                              topMargin=42 * mm, bottomMargin=cover_bottom,
                              title=f"{self.data.header.company_name} — Research Report",
                              author=config.BRAND_NAME,
                              subject=self.data.header.period or "Equity Research",
                              creator=config.BRAND_NAME,
                              pageTemplates=[cover_tpl, std_tpl])

        story: list = []
        self._cover(story, col_w)
        story.append(NextPageTemplate("std"))
        story.append(PageBreak())

        self._highlights_and_charts(story, page_w - 2 * margin)
        story.append(PageBreak())

        self._consolidated_financials(story, page_w - 2 * margin)
        story.append(PageBreak())

        self._disclosures(story, page_w - 2 * margin)

        doc.build(story)

        out_path.write_bytes(buf.getvalue())
        return out_path

    # ---------- individual sections -----------------------------------------

    def _cover(self, story: list, col_w: float) -> None:
        d = self.data
        # LEFT COLUMN
        story.append(_data_card("Company Data", [
            ("Market Cap (Rs.cr)", d.company_data.market_cap_cr),
            ("52 Week High — Low (Rs.)", d.company_data.week52_high_low),
            ("Enterprise Value (Rs.cr)", d.company_data.enterprise_value_cr),
            ("Outstanding Shares (cr)", d.company_data.outstanding_shares_cr),
            ("Free Float (%)", d.company_data.free_float_pct),
            ("Dividend Yield (%)", d.company_data.dividend_yield_pct),
            ("6m avg volume (cr)", d.company_data.avg_volume_6m_cr),
            ("Beta", d.company_data.beta),
            ("Face value (Rs.)", d.company_data.face_value),
        ], width=col_w))
        story.append(Spacer(1, 6))

        # Shareholding
        sh = d.shareholding
        if sh.periods:
            cols = ["Shareholding (%)"] + sh.periods
            rows = []
            for label, series in (
                ("Promoters", sh.promoters),
                ("FII's", sh.fii),
                ("MFs/Institutions", sh.mf_institutions),
                ("Public", sh.public),
                ("Others", sh.others),
                ("Promoter Pledge", sh.promoter_pledge),
            ):
                if any(v not in (None, "") for v in series):
                    padded = list(series) + [""] * (len(sh.periods) - len(series))
                    rows.append({"label": label, "cells": [str(v or "—") for v in padded[: len(sh.periods)]]})
            if rows:
                from .schemas import Row as _Row
                tbl_data = Table(columns=cols,
                                 rows=[_Row(label=r["label"], cells=r["cells"]) for r in rows])
                story.append(_grid_table(tbl_data, col_w, first_col_ratio=0.45))
                story.append(Spacer(1, 6))

        # Price Performance
        pp = d.price_performance
        if any(pp.absolute_return + pp.absolute_sensex + pp.relative_return):
            from .schemas import Row as _Row
            pp_tbl = Table(
                columns=["Price Performance"] + pp.periods,
                rows=[
                    _Row(label="Absolute Return",
                         cells=[v or "—" for v in pp.absolute_return]),
                    _Row(label="Absolute Sensex",
                         cells=[v or "—" for v in pp.absolute_sensex]),
                    _Row(label="Relative Return",
                         cells=[v or "—" for v in pp.relative_return]),
                ],
            )
            story.append(_grid_table(pp_tbl, col_w, first_col_ratio=0.45))
            story.append(Spacer(1, 6))

        # Annual estimates
        if d.annual_estimates.rows:
            story.append(Paragraph("Annual Estimates", STYLE_H3))
            story.append(_grid_table(d.annual_estimates, col_w, first_col_ratio=0.4))

        # RIGHT COLUMN
        if d.thesis_title:
            story.append(Paragraph(d.thesis_title, STYLE_THESIS))
        if d.description:
            story.append(Paragraph(d.description, STYLE_BODY))
            story.append(Spacer(1, 4))

        if d.highlights:
            story.append(_bullets(d.highlights))
            story.append(Spacer(1, 6))

        if d.outlook:
            story.append(Paragraph("Outlook & Valuation", STYLE_H2))
            story.append(Paragraph(d.outlook, STYLE_BODY))
            story.append(Spacer(1, 6))

        if d.quarterly_financials.rows:
            story.append(Paragraph("Quarterly Financials", STYLE_H2))
            story.append(_grid_table(d.quarterly_financials, col_w, first_col_ratio=0.32))

    def _highlights_and_charts(self, story: list, width: float) -> None:
        d = self.data

        if d.key_highlights:
            story.append(Paragraph("Key Highlights", STYLE_H2))
            story.append(_bullets(d.key_highlights))
            story.append(Spacer(1, 6))

        # Chart grid — up to 4 charts in a 2x2 layout
        chart_imgs = self._render_chart_images(width, max_charts=4)
        if chart_imgs:
            rows = []
            for i in range(0, len(chart_imgs), 2):
                pair = chart_imgs[i : i + 2]
                if len(pair) == 1:
                    pair.append("")
                rows.append(pair)
            grid = PlatypusTable(rows, colWidths=[width / 2, width / 2])
            grid.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 2),
                ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]))
            story.append(grid)
            story.append(Spacer(1, 8))

        if d.change_in_estimates.rows:
            story.append(Paragraph("Change in Estimates", STYLE_H2))
            story.append(_grid_table(d.change_in_estimates, width, first_col_ratio=0.24))
            story.append(Spacer(1, 6))

    def _consolidated_financials(self, story: list, width: float) -> None:
        d = self.data
        story.append(Paragraph("Consolidated Financials", STYLE_H2))
        story.append(Spacer(1, 2))

        # Stack pair-per-row: two tables side-by-side, but the ReportLab
        # cells hold *lists* of flowables (title + table). This avoids the
        # "tallest cell 16777223" height error you get when nesting
        # KeepTogether inside a table cell.
        pairs = [
            [("Profit & Loss", d.profit_loss), ("Balance Sheet", d.balance_sheet)],
            [("Cash Flow", d.cashflow), ("Ratios", d.ratios)],
        ]
        col_w = (width - 6 * mm) / 2

        for row in pairs:
            cells = []
            for title, tbl in row:
                if tbl.rows:
                    cells.append([
                        Paragraph(title, STYLE_H3),
                        _grid_table(tbl, col_w, first_col_ratio=0.42),
                    ])
                else:
                    cells.append([
                        Paragraph(title, STYLE_H3),
                        Paragraph("No data extracted from source.", STYLE_META),
                    ])
            grid = PlatypusTable([cells], colWidths=[col_w + 3 * mm, col_w + 3 * mm])
            grid.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]))
            story.append(grid)

    def _disclosures(self, story: list, width: float) -> None:
        d = self.data
        story.append(Paragraph("Investment Rating Framework", STYLE_H2))
        rating_tbl = PlatypusTable(
            [
                ["Rating", "Large Caps", "Mid Caps", "Small Caps"],
                ["Buy", "Upside > 10%", "Upside > 15%", "Upside > 20%"],
                ["Accumulate", "—", "10% – 15%", "10% – 20%"],
                ["Hold", "0% – 10%", "0% – 10%", "0% – 10%"],
                ["Reduce / Sell", "Downside > 0%", "Downside > 0%", "Downside > 0%"],
            ],
            colWidths=[width * 0.22, width * 0.26, width * 0.26, width * 0.26],
        )
        rating_tbl.setStyle(TableStyle([
            ("FONT", (0, 0), (-1, 0), FONT_BOLD, 8),
            ("BACKGROUND", (0, 0), (-1, 0), BRAND_GREEN),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONT", (0, 1), (-1, -1), FONT_REGULAR, 8),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, TABLE_ROW_ALT]),
            ("ALIGN", (1, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("LINEBELOW", (0, 0), (-1, -1), 0.25, RULE),
        ]))
        story.append(rating_tbl)
        story.append(Spacer(1, 10))

        story.append(Paragraph("Analyst", STYLE_H2))
        story.append(Paragraph(
            f"This report was drafted by {config.BRAND_NAME} "
            f"using an automated large-language-model pipeline. "
            f"Analyst on file: <b>{d.analyst_name or 'Bull AI Research'}</b>.",
            STYLE_BODY,
        ))
        story.append(Spacer(1, 6))

        story.append(Paragraph("Disclaimer &amp; Disclosures", STYLE_H2))
        story.append(Paragraph(
            "This document has been generated automatically for research "
            "and educational purposes only. It is not investment advice, "
            "an offer, or a solicitation to buy or sell any security. All "
            "figures are extracted from the source document provided by "
            "the user; while every effort is made to ensure accuracy, "
            f"{config.BRAND_NAME} makes no representation or warranty as "
            "to completeness or correctness. Readers should perform their "
            "own due diligence and consult a SEBI-registered adviser "
            "before making any investment decision. Past performance is "
            "not indicative of future results. Investment in securities "
            "market are subject to market risks; read all related "
            "documents carefully before investing.",
            STYLE_DISCLAIMER,
        ))

        if d.disclaimer_note:
            story.append(Spacer(1, 4))
            story.append(Paragraph(d.disclaimer_note, STYLE_DISCLAIMER))

    # ---------- utilities ---------------------------------------------------

    def _render_chart_images(self, width: float, max_charts: int) -> list:
        pngs = []
        for c in self.data.charts[:max_charts]:
            if not c.points:
                continue
            try:
                png = chart_module.render_chart(c)
            except Exception:
                continue
            img = Image(io.BytesIO(png), width=(width / 2) - 6, height=52 * mm)
            img.hAlign = "LEFT"
            pngs.append(img)
        return pngs


def build_pdf(data: ReportData, out_path: Path) -> Path:
    return ReportBuilder(data).build(out_path)