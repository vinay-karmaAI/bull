

from __future__ import annotations

import json
import logging
import re
from datetime import date
from typing import Any, Optional

from pydantic import ValidationError

from . import config
from .schemas import (
    ChartData,
    CompanyData,
    Header,
    PricePerformance,
    ReportData,
    Row,
    SeriesPoint,
    Shareholding,
    Table,
)

logger = logging.getLogger("bull-ai")

SYSTEM_PROMPT = """You are a senior sell-side equity research analyst.

You will receive raw text extracted from one or more company documents
(earnings press releases, investor decks, 10-Qs, transcripts, letters
to shareholders, spreadsheets). Your job is to produce a **structured
JSON object** that captures every field a Geojit-style one-pager
research note needs.

Rules:
1. Return VALID JSON that matches the schema you are given. No prose
   before or after the JSON.
2. If a value is genuinely absent in the source, use null (or an empty
   list). Never invent numbers.
3. Preserve units and currency symbols exactly as reported (e.g. "Rs.
   7,167cr", "$337 million", "16.4% YoY").
4. Narrative fields ("outlook", "highlights", "key_highlights",
   "description") should read like professional analyst commentary — no
   bullet markers, no markdown, no first-person voice.
5. Highlights are short bullet-sized sentences (<= 40 words each), 4-6
   items typical for `highlights`, 4-6 for `key_highlights`.
6. When you have historical numbers for revenue / EBITDA / PAT / GOV
   across quarters, populate the corresponding chart series with the
   period label (e.g. "Q2FY25") and numeric value.
7. Tables: `columns` is the header row, `rows[].label` is the leftmost
   cell, `rows[].cells` are the remaining cells (as strings). Keep
   number formatting consistent within a column.
8. `rating` must be one of BUY / ACCUMULATE / HOLD / REDUCE / SELL if
   you can infer it, otherwise null.
9. Be CONCISE in narrative fields. `outlook` should be 4-6 sentences
   max, `description` 2-3 sentences max. Do not pad tables with rows
   you don't have real data for — omit unknown rows entirely rather
   than filling with nulls. This keeps the response compact enough to
   avoid truncation.
"""

JSON_SCHEMA_HINT = """Return JSON with EXACTLY this top-level shape:

{
  "header": {
    "company_name": str,
    "sector": str|null,
    "report_date": str|null,           // e.g. "17 October 2025"
    "period": str|null,                // e.g. "Q2FY26 Result Update"
    "rating": "BUY"|"ACCUMULATE"|"HOLD"|"REDUCE"|"SELL"|null,
    "target_price": str|null,          // e.g. "Rs. 337"
    "cmp": str|null,
    "upside_return": str|null,         // e.g. "+10%"
    "stock_type": "Large Cap"|"Mid Cap"|"Small Cap"|null,
    "bloomberg_code": str|null,
    "nse_code": str|null,
    "bse_code": str|null,
    "time_frame": str|null,            // e.g. "12 Months"
    "sensex": str|null
  },
  "company_data": {
    "market_cap_cr": str|null, "week52_high_low": str|null,
    "enterprise_value_cr": str|null, "outstanding_shares_cr": str|null,
    "free_float_pct": str|null, "dividend_yield_pct": str|null,
    "avg_volume_6m_cr": str|null, "beta": str|null, "face_value": str|null
  },
  "shareholding": {
    "periods": [str,...],
    "promoters": [str|null,...], "fii": [...], "mf_institutions": [...],
    "public": [...], "others": [...], "promoter_pledge": [...]
  },
  "price_performance": {
    "periods": ["3 Month","6 Month","1 Year"],
    "absolute_return": [str|null,str|null,str|null],
    "absolute_sensex": [str|null,str|null,str|null],
    "relative_return": [str|null,str|null,str|null]
  },
  "description": str|null,             // 2-3 sentence company overview
  "thesis_title": str|null,            // punchy 6-10 word thesis
  "highlights": [str,...],             // cover-page bullets
  "outlook": str|null,                 // 4-6 sentence Outlook & Valuation paragraph
  "key_highlights": [str,...],         // page-2 bullets

  "annual_estimates": {                // small right-column table on cover
    "title": "Y.E March (cr)",
    "columns": ["Metric","FY25A","FY26E","FY27E"],
    "rows": [{"label":"Sales","cells":["20,243","35,020","54,632"]}, ...]
  },
  "quarterly_financials": {
    "columns": ["Rs.cr","Q_curr","Q_yoy","YoY %","Q_prev","QoQ %"],
    "rows": [...]
  },
  "change_in_estimates": {
    "columns": ["Metric","Old FY26E","Old FY27E","New FY26E","New FY27E","Chg FY26E","Chg FY27E"],
    "rows": [...]
  },
  "profit_loss":  {"columns":[...],"rows":[...]},
  "balance_sheet":{"columns":[...],"rows":[...]},
  "cashflow":     {"columns":[...],"rows":[...]},
  "ratios":       {"columns":[...],"rows":[...]},

  "charts": [
    {
      "title":"Revenue",
      "series_label":"Revenue (Rs.cr)",
      "growth_label":"Growth (QoQ)",
      "points":[{"label":"Q2FY24","value":3200,"growth_pct":17.9}, ...]
    }, ...
  ],
  "analyst_name": str|null,
  "disclaimer_note": str|null
}

Populate as many fields as you can extract with confidence. Missing =
null / [] / omitted table rows. Do not include tables or chart entries
you cannot support with real numbers from the source text.
"""

# Give the model real headroom. If your configured model supports more
# (e.g. gemini-2.x / claude models with larger output windows), raise this.
MAX_OUTPUT_TOKENS = getattr(config, "LLM_MAX_OUTPUT_TOKENS", 32000)


# ---------- primary path -----------------------------------------------------


def _user_prompt(company_name: str, source_text: str) -> str:
    return (
        f"Company: {company_name}\n\n"
        f"{JSON_SCHEMA_HINT}\n\n"
        f"Source document(s):\n<<<\n{source_text}\n>>>\n\n"
        "Return the JSON object now. No prose, no code fences."
    )


def _strip_trailing_commas(text: str) -> str:
    """Remove trailing commas before a closing ] or } — a common cause of
    'Expecting property name enclosed in double quotes' errors."""
    return re.sub(r",\s*([\]}])", r"\1", text)


def _balance_and_close(text: str) -> str:
    """If the JSON was cut off mid-object (truncated response), try to
    produce a syntactically valid document by closing any open strings,
    objects, and arrays. This recovers a *partial* but parseable payload
    instead of throwing away the whole response.
    """
    out = []
    stack: list[str] = []
    in_string = False
    escape = False

    for ch in text:
        out.append(ch)
        if in_string:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_string = False
            continue

        if ch == '"':
            in_string = True
        elif ch in "{[":
            stack.append(ch)
        elif ch in "}]":
            if stack:
                stack.pop()

    if in_string:
        out.append('"')

    # Drop a dangling trailing comma/colon right before we close things out.
    joined = "".join(out)
    joined = re.sub(r"[,:]\s*$", "", joined)

    for opener in reversed(stack):
        joined += "}" if opener == "{" else "]"

    return joined


def _extract_json(text: str) -> dict[str, Any]:
    text = text.strip()

    # Strip accidental code fences.
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?", "", text).strip()
        text = re.sub(r"```$", "", text).strip()

    # Grab from the first '{' onward — ignore any stray prose before it.
    first = text.find("{")
    if first > 0:
        text = text[first:]

    candidates = [text, _strip_trailing_commas(text)]

    for candidate in candidates:
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            continue

    # Last resort: assume truncation, balance brackets/strings, and retry.
    logger.warning("llm response looked malformed/truncated; attempting repair")
    repaired = _balance_and_close(_strip_trailing_commas(text))
    try:
        return json.loads(repaired)
    except json.JSONDecodeError as exc:
        logger.error("json repair failed: %s\n--- raw text (first 2000 chars) ---\n%s",
                    exc, text[:2000])
        raise


def _call_gemini(company_name: str, source_text: str) -> Optional[dict[str, Any]]:
    if not config.GEMINI_API_KEY:
        return None
    import google.generativeai as genai

    genai.configure(api_key=config.GEMINI_API_KEY)
    model = genai.GenerativeModel(
        config.GEMINI_MODEL,
        system_instruction=SYSTEM_PROMPT,
        generation_config={
            "temperature": 0.2,
            "max_output_tokens": MAX_OUTPUT_TOKENS,
            "response_mime_type": "application/json",
        },
    )
    resp = model.generate_content(_user_prompt(company_name, source_text))

    # Detect truncation explicitly so it's obvious in logs why parsing failed.
    finish_reason = None
    if getattr(resp, "candidates", None):
        finish_reason = getattr(resp.candidates[0], "finish_reason", None)
    if finish_reason is not None and str(finish_reason).upper() in ("2", "MAX_TOKENS"):
        logger.warning(
            "gemini response hit max_output_tokens=%s and was truncated; "
            "consider raising LLM_MAX_OUTPUT_TOKENS or shortening the source text",
            MAX_OUTPUT_TOKENS,
        )

    text = getattr(resp, "text", "") or ""
    if not text and getattr(resp, "candidates", None):
        parts = resp.candidates[0].content.parts
        text = "".join(getattr(p, "text", "") for p in parts)
    return _extract_json(text)


def _call_claude(company_name: str, source_text: str) -> Optional[dict[str, Any]]:
    if not config.ANTHROPIC_API_KEY:
        return None
    from anthropic import Anthropic

    client = Anthropic(api_key=config.ANTHROPIC_API_KEY)
    resp = client.messages.create(
        model=config.ANTHROPIC_MODEL,
        max_tokens=MAX_OUTPUT_TOKENS,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": _user_prompt(company_name, source_text)}],
    )

    if getattr(resp, "stop_reason", None) == "max_tokens":
        logger.warning(
            "claude response hit max_tokens=%s and was truncated; "
            "consider raising LLM_MAX_OUTPUT_TOKENS or shortening the source text",
            MAX_OUTPUT_TOKENS,
        )

    text = "".join(
        block.text for block in resp.content if getattr(block, "type", "") == "text"
    )
    return _extract_json(text)


def _call_llm(company_name: str, source_text: str) -> tuple[Optional[dict[str, Any]], Optional[str]]:
    """Dispatch to the configured provider. Returns (payload, provider_used)."""
    provider = config.active_provider()
    if provider == "gemini":
        return _call_gemini(company_name, source_text), "gemini"
    if provider == "claude":
        return _call_claude(company_name, source_text), "claude"
    return None, None


# ---------- fallback heuristic ----------------------------------------------


_NUM_RE = re.compile(r"([-+]?\d[\d,]*(?:\.\d+)?)")


def _first_number(pattern: str, text: str) -> Optional[str]:
    m = re.search(pattern, text, flags=re.IGNORECASE)
    if not m:
        return None
    return m.group(1).strip()


def _heuristic(company_name: str, source_text: str) -> ReportData:
    """Best-effort extraction without an LLM. Enough to keep the app usable."""
    text = source_text.replace("–", "-").replace("—", "-")

    revenue = _first_number(
        r"revenue[^\n]*?(?:at|of|₹|Rs\.?)\s*([₹Rs\.\s\d,\.]+(?:crore|cr|million|mn|billion|bn)?)",
        text,
    )
    net_profit = _first_number(
        r"net profit[^\n]*?(?:at|of|₹|Rs\.?)\s*([₹Rs\.\s\d,\.]+(?:crore|cr|million|mn|billion|bn)?)",
        text,
    )
    ebit_margin = _first_number(r"EBIT[^\n]{0,20}margin[^\n]*?([\d\.]+%)", text)

    # Pull short bullets: any line that contains a % or Rs figure and looks
    # sentence-like.
    highlights: list[str] = []
    for line in text.splitlines():
        stripped = line.strip(" •\t-•●▪○·").strip()
        if 30 < len(stripped) < 260 and re.search(r"\d", stripped):
            if any(k in stripped.lower() for k in ("revenue", "growth", "margin",
                                                    "profit", "ebitda", "order",
                                                    "yoy", "qoq")):
                highlights.append(stripped)
        if len(highlights) >= 6:
            break

    # Company description: first paragraph mentioning the company name.
    description = None
    for para in re.split(r"\n\s*\n", text):
        p = para.strip()
        if 80 < len(p) < 800 and company_name.split()[0].lower() in p.lower():
            description = re.sub(r"\s+", " ", p)
            break

    header = Header(
        company_name=company_name,
        report_date=date.today().strftime("%d %B %Y"),
        period="Latest Result Update",
        rating=None,
    )

    return ReportData(
        header=header,
        description=description,
        thesis_title=f"{company_name} — result snapshot",
        highlights=highlights or ["No structured highlights were detected. Please provide a richer source document or configure ANTHROPIC_API_KEY for full extraction."],
        outlook=(
            "Automatic outlook generation requires an LLM. Configure "
            "ANTHROPIC_API_KEY in .env to enable AI-drafted narrative "
            "sections. The tables below reflect only what could be parsed "
            "from the raw document."
        ),
        key_highlights=[],
        quarterly_financials=Table(
            columns=["Metric", "Current period", "Notes"],
            rows=[
                Row(label="Revenue", cells=[revenue or "—", "auto-detected"]),
                Row(label="Net profit", cells=[net_profit or "—", "auto-detected"]),
                Row(label="EBIT margin", cells=[ebit_margin or "—", "auto-detected"]),
            ],
        ),
        charts=[
            ChartData(
                title="Revenue",
                series_label="Revenue",
                growth_label="Growth",
                points=[SeriesPoint(label="Latest", value=_maybe_float(revenue))],
            )
        ],
    )


def _maybe_float(s: Optional[str]) -> Optional[float]:
    if not s:
        return None
    m = re.search(r"[-+]?\d[\d,]*(?:\.\d+)?", s)
    if not m:
        return None
    try:
        return float(m.group(0).replace(",", ""))
    except ValueError:
        return None


# ---------- public API -------------------------------------------------------


def build_report_data(company_name: str, source_text: str) -> tuple[ReportData, str]:
    """Return (report_data, mode) where mode is 'gemini' | 'claude' | 'heuristic'.

    IMPORTANT: this function must never let a pydantic ValidationError (or any
    other exception coming out of the LLM payload) propagate to the caller.
    Any failure to validate — even after the normalise/fill-in pass — falls
    back to the deterministic heuristic so the request always succeeds.
    """
    try:
        payload, provider = _call_llm(company_name, source_text)
    except Exception:
        logger.exception("LLM call failed; falling back to heuristic")
        return _heuristic(company_name, source_text), "heuristic"

    if payload is None or provider is None:
        return _heuristic(company_name, source_text), "heuristic"

    # Force company_name to the user-provided value so the report header
    # never contradicts the form input.
    payload.setdefault("header", {})["company_name"] = company_name

    # First attempt: validate the raw payload as-is.
    try:
        return ReportData.model_validate(payload), provider
    except ValidationError as exc:
        logger.warning("initial ReportData validation failed, attempting repair: %s", exc)

    # Second attempt: coerce common shape drift, fill in anything required
    # that's still missing, then validate again.
    try:
        _normalise(payload)
        _fill_missing_sections(payload, company_name)
        return ReportData.model_validate(payload), provider
    except ValidationError:
        logger.exception(
            "ReportData validation failed even after normalise/fill-in; "
            "falling back to heuristic extraction"
        )
        return _heuristic(company_name, source_text), "heuristic"


def _fill_missing_sections(payload: dict[str, Any], company_name: str) -> None:
    """Ensure every field pydantic considers required is at least present
    with a schema-valid empty/default value, so validation doesn't fail on
    a field the LLM simply omitted (as opposed to got wrong)."""
    header = payload.setdefault("header", {})
    header.setdefault("company_name", company_name)
    header.setdefault("sector", None)
    header.setdefault("report_date", date.today().strftime("%d %B %Y"))
    header.setdefault("period", None)
    header.setdefault("rating", None)
    header.setdefault("target_price", None)
    header.setdefault("cmp", None)
    header.setdefault("upside_return", None)
    header.setdefault("stock_type", None)
    header.setdefault("bloomberg_code", None)
    header.setdefault("nse_code", None)
    header.setdefault("bse_code", None)
    header.setdefault("time_frame", None)
    header.setdefault("sensex", None)

    payload.setdefault("company_data", {})
    payload.setdefault("shareholding", {"periods": []})
    payload.setdefault(
        "price_performance",
        {
            "periods": ["3 Month", "6 Month", "1 Year"],
            "absolute_return": [None, None, None],
            "absolute_sensex": [None, None, None],
            "relative_return": [None, None, None],
        },
    )

    payload.setdefault("description", None)
    payload.setdefault("thesis_title", None)
    payload.setdefault("highlights", [])
    payload.setdefault("outlook", None)
    payload.setdefault("key_highlights", [])

    # These are required Table fields in the schema (not Optional[Table]),
    # so an omitted field must be backfilled with a valid-but-empty Table,
    # not None — None fails validation just as hard as a missing key.
    _EMPTY_TABLE = {"columns": [], "rows": []}
    for key in (
        "annual_estimates",
        "quarterly_financials",
        "change_in_estimates",
        "profit_loss",
        "balance_sheet",
        "cashflow",
        "ratios",
    ):
        existing = payload.get(key)
        if not isinstance(existing, dict):
            payload[key] = dict(_EMPTY_TABLE)
        else:
            existing.setdefault("columns", [])
            existing.setdefault("rows", [])

    payload.setdefault("charts", [])

    payload.setdefault("analyst_name", None)
    payload.setdefault("disclaimer_note", None)

    # Guard against None where a list/dict is expected.
    if not isinstance(payload.get("highlights"), list):
        payload["highlights"] = []
    if not isinstance(payload.get("key_highlights"), list):
        payload["key_highlights"] = []
    if not isinstance(payload.get("charts"), list):
        payload["charts"] = []


def _normalise(payload: dict[str, Any]) -> None:
    """Best-effort in-place coercion of common LLM shape drift."""
    for key in (
        "annual_estimates",
        "quarterly_financials",
        "change_in_estimates",
        "profit_loss",
        "balance_sheet",
        "cashflow",
        "ratios",
    ):
        tbl = payload.get(key)
        if isinstance(tbl, dict):
            rows = tbl.get("rows") or []
            fixed_rows: list[dict[str, Any]] = []
            for row in rows:
                if isinstance(row, dict) and "label" in row:
                    cells = row.get("cells")
                    if isinstance(cells, list):
                        row["cells"] = [
                            "" if c is None else str(c) for c in cells
                        ]
                    else:
                        row["cells"] = []
                    fixed_rows.append(row)
                elif isinstance(row, list) and row:
                    fixed_rows.append(
                        {"label": str(row[0]),
                         "cells": ["" if c is None else str(c) for c in row[1:]]}
                    )
            tbl["rows"] = fixed_rows
            tbl["columns"] = [str(c) for c in (tbl.get("columns") or [])]

    charts = payload.get("charts") or []
    fixed_charts = []
    for c in charts:
        if not isinstance(c, dict):
            continue
        pts = []
        for p in c.get("points") or []:
            if isinstance(p, dict):
                pts.append(p)
        c["points"] = pts
        fixed_charts.append(c)
    payload["charts"] = fixed_charts