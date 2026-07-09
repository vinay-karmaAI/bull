

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


# ---------- primitives -------------------------------------------------------


class SeriesPoint(BaseModel):
    """A single (label, value) pair used for chart series."""

    label: str
    value: Optional[float] = None
    growth_pct: Optional[float] = None


class Row(BaseModel):
    """A generic table row: an identifying label plus one or more cells."""

    label: str
    cells: List[str] = Field(default_factory=list)


class Table(BaseModel):
    title: Optional[str] = None
    columns: List[str] = Field(default_factory=list)
    rows: List[Row] = Field(default_factory=list)


# ---------- report sections --------------------------------------------------


class Header(BaseModel):
    company_name: str
    sector: Optional[str] = None
    report_date: Optional[str] = None
    period: Optional[str] = None                    # e.g. "Q2FY26 Result Update"
    rating: Optional[str] = None                    # BUY / HOLD / SELL
    target_price: Optional[str] = None              # e.g. "Rs. 337"
    cmp: Optional[str] = None                       # current market price
    upside_return: Optional[str] = None             # e.g. "+10%"
    stock_type: Optional[str] = None                # Large Cap / Mid / Small
    bloomberg_code: Optional[str] = None
    nse_code: Optional[str] = None
    bse_code: Optional[str] = None
    time_frame: Optional[str] = None
    sensex: Optional[str] = None


class CompanyData(BaseModel):
    market_cap_cr: Optional[str] = None
    week52_high_low: Optional[str] = None
    enterprise_value_cr: Optional[str] = None
    outstanding_shares_cr: Optional[str] = None
    free_float_pct: Optional[str] = None
    dividend_yield_pct: Optional[str] = None
    avg_volume_6m_cr: Optional[str] = None
    beta: Optional[str] = None
    face_value: Optional[str] = None


class Shareholding(BaseModel):
    periods: List[str] = Field(default_factory=list)         # e.g. ["Q3FY25","Q4FY25","Q1FY26"]
    promoters: List[Optional[str]] = Field(default_factory=list)
    fii: List[Optional[str]] = Field(default_factory=list)
    mf_institutions: List[Optional[str]] = Field(default_factory=list)
    public: List[Optional[str]] = Field(default_factory=list)
    others: List[Optional[str]] = Field(default_factory=list)
    promoter_pledge: List[Optional[str]] = Field(default_factory=list)


class PricePerformance(BaseModel):
    periods: List[str] = Field(default_factory=lambda: ["3 Month", "6 Month", "1 Year"])
    absolute_return: List[Optional[str]] = Field(default_factory=list)
    absolute_sensex: List[Optional[str]] = Field(default_factory=list)
    relative_return: List[Optional[str]] = Field(default_factory=list)


class ChartData(BaseModel):
    title: str
    y_label: Optional[str] = None
    series_label: Optional[str] = None              # e.g. "Revenue (Rs.cr)"
    growth_label: Optional[str] = None              # e.g. "Growth (QoQ)"
    points: List[SeriesPoint] = Field(default_factory=list)


class ReportData(BaseModel):
    """Everything needed to render the full PDF."""

    header: Header
    company_data: CompanyData = Field(default_factory=CompanyData)
    shareholding: Shareholding = Field(default_factory=Shareholding)
    price_performance: PricePerformance = Field(default_factory=PricePerformance)

    # narrative
    description: Optional[str] = None
    thesis_title: Optional[str] = None
    highlights: List[str] = Field(default_factory=list)     # bullets on cover page
    outlook: Optional[str] = None
    key_highlights: List[str] = Field(default_factory=list) # bullets on page 2

    # annual estimates table (right column of cover)
    annual_estimates: Table = Field(default_factory=Table)

    # quarterly comparison table
    quarterly_financials: Table = Field(default_factory=Table)

    # change in estimates
    change_in_estimates: Table = Field(default_factory=Table)

    # detailed statements
    profit_loss: Table = Field(default_factory=Table)
    balance_sheet: Table = Field(default_factory=Table)
    cashflow: Table = Field(default_factory=Table)
    ratios: Table = Field(default_factory=Table)

    # charts
    charts: List[ChartData] = Field(default_factory=list)

    # meta
    analyst_name: Optional[str] = None
    disclaimer_note: Optional[str] = None
