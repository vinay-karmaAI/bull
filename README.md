# Bull AI — AI-Generated Equity Research

Bull AI is a production-ready web app that takes a company's earnings / financial
context document (PDF, CSV, TXT, JSON, MD) and returns a **downloadable
Geojit-style research PDF** — cover page, financial tables, trend charts,
outlook narrative, and disclaimer, all rendered from a single ReportData
schema.

Built for the **Bull AI Software Engineer Assessment**.

<p align="center">
  <img src="docs/screenshot-ui.png" alt="Bull AI UI" width="640"/>
</p>

---

## Table of Contents
1. [How it works](#how-it-works)
2. [Quick start](#quick-start)
3. [Using the app](#using-the-app)
4. [Sample outputs](#sample-outputs)
5. [Where the template fields are defined](#where-the-template-fields-are-defined)
6. [Tech stack](#tech-stack)
7. [Project layout](#project-layout)
8. [Extending the template](#extending-the-template)
9. [API reference](#api-reference)
10. [Troubleshooting](#troubleshooting)

---

## How it works

```
┌─────────────┐    ┌───────────┐    ┌────────────┐    ┌───────────────┐
│  UI upload  │──▶ │ extractor │──▶ │  Gemini/Claude    │──▶ │  ReportLab    │──▶ PDF
│  (multipart)│    │  (PDF/CSV │    │  (JSON     │    │  (Geojit-like │
│             │    │   /TXT/…) │    │   schema)  │    │   template)   │
└─────────────┘    └───────────┘    └────────────┘    └───────────────┘
                                          │
                                          └─ heuristic fallback
                                             when no API key
```

1. **Ingest.** `app/extractor.py` reads any allowed file into a single UTF-8
   corpus. PDF uses `pdfplumber` with a `pypdfium2` fallback so mixed-quality
   filings still parse.
2. **Extract.** `app/llm.py` calls **Google Gemini** (default) or **Anthropic
   Claude** (alternative) with a strict JSON schema and a senior-analyst system
   prompt. Missing fields come back as `null` — the model is instructed never
   to invent numbers. If no key is configured, a deterministic regex heuristic
   still populates a minimal report so the pipeline stays end-to-end runnable.
   Set `LLM_PROVIDER=gemini|claude|auto` in `.env` to choose.
3. **Validate.** The JSON is validated into `app/schemas.py::ReportData`.
   Shape drift from the LLM (rows-as-lists instead of `{label,cells}` dicts,
   `None` cells, extra keys) is repaired in `llm._normalise`.
4. **Render.** `app/pdf_builder.py` uses ReportLab flowables to draw a
   two-column cover, four charts on page 2, four financial statements on
   page 3, and a rating framework / disclaimer on page 4. The header banner
   and page footer are painted directly on the canvas.
5. **Charts.** `app/charts.py` renders each `ChartData` as an in-memory PNG
   (bar + growth line, palette matched to the Geojit sample) that ReportLab
   embeds as an `Image` flowable.

---

## Quick start

Requires **Python 3.10+**.

```bash
git clone <repo-url> bull.ai
cd bull.ai

python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt

cp .env.example .env
# open .env and paste your GEMINI_API_KEY (or ANTHROPIC_API_KEY)

python run.py
# → http://127.0.0.1:8000
```

Without an API key the app still works but produces a sparse report drawn from
regex-extracted numbers. **Set `GEMINI_API_KEY` (default) or
`ANTHROPIC_API_KEY` to get a fully populated research note.**

### Alternative launch (uvicorn direct)
```bash
uvicorn app.main:app --reload --port 8000
```

---

## Using the app

1. Open http://127.0.0.1:8000.
2. Type the company name.
3. Drop one or more supported documents (`.pdf`, `.txt`, `.csv`, `.json`,
   `.md` — up to 25 MB total).
4. Click **Generate report**. The extraction runs; on success a **Download
   PDF** button appears.

You can also drive the pipeline from the shell without booting the server:

```bash
# All three test docs → examples/*.pdf
python -m scripts.generate_samples

# Fully-populated demo derived from the Geojit sample (no API key needed)
python -m scripts.generate_showcase
```

---

## Sample outputs

Located in `examples/`:

| File                                          | Source doc                              | Mode       |
|-----------------------------------------------|-----------------------------------------|------------|
| `Eternal_Ltd_showcase.pdf`                    | `sample_inputs/Eternal-Geojit.pdf`      | Curated JSON — showcases the full template |
| `ICICI_Bank_report.pdf`                       | `sample_inputs/ICICI Q2FY26.pdf`        | Heuristic (add API key for full extraction) |
| `LandT_Technology_Services_report.pdf`        | `sample_inputs/LTTS Q2FY26.pdf`         | Heuristic  |
| `JSW_Energy_report.pdf`                       | `sample_inputs/JSW Energy Q2FY26.pdf`   | Heuristic  |

`Eternal_Ltd_showcase.pdf` is the recommended file for reviewers — it
demonstrates every section, table and chart the template can render. The
three "heuristic" PDFs prove the multi-format ingestion path; regenerate them
with your Anthropic key to see the full narrative.

---

## Where the template fields are defined

Everything the PDF renders lives on `ReportData` in `app/schemas.py`.

| Section on the PDF        | Field(s) on `ReportData`                                     |
|---------------------------|--------------------------------------------------------------|
| Header banner + rating chip | `header.*` (company, sector, rating, target, CMP, return)  |
| Company Data card         | `company_data.*`                                             |
| Shareholding table        | `shareholding.periods` + per-holder-type lists               |
| Price Performance table   | `price_performance.*`                                        |
| Cover thesis title        | `thesis_title`                                               |
| Company description       | `description`                                                |
| Cover bullets             | `highlights[]`                                               |
| Outlook & Valuation       | `outlook`                                                    |
| Annual Estimates          | `annual_estimates` (`Table`)                                 |
| Quarterly Financials      | `quarterly_financials` (`Table`)                             |
| Page-2 bullet list        | `key_highlights[]`                                           |
| 2×2 chart grid            | `charts[]` (up to 4; each is a `ChartData`)                  |
| Change in Estimates       | `change_in_estimates` (`Table`)                              |
| P&L / BS / CF / Ratios    | `profit_loss`, `balance_sheet`, `cashflow`, `ratios`         |
| Disclosure footer         | `analyst_name`, `disclaimer_note`                            |

Every field is `Optional`; missing values render as `—`, not exceptions.

---

## Tech stack

| Layer        | Choice                    | Why                                                          |
|--------------|---------------------------|--------------------------------------------------------------|
| Web framework | FastAPI + Jinja2         | Type-safe, auto-docs at `/docs`, tiny footprint              |
| PDF ingest    | pdfplumber + pypdfium2   | Great text + table extraction, fallback covers weird PDFs    |
| LLM           | google-generativeai (Gemini) · anthropic (Claude) | JSON-mode output, long context, senior-analyst prompt |
| Validation    | Pydantic v2              | Strict schema + graceful missing-field handling              |
| Charts        | matplotlib (Agg backend) | Embedded PNG per chart, dark-line-on-teal palette            |
| PDF render    | ReportLab (Platypus)     | Precise multi-column, multi-frame layout                     |
| Frontend      | Vanilla HTML / CSS / JS  | Zero build step, drop-and-go                                 |

Runtime deps are pinned in `requirements.txt`.

---

## Project layout

```
bull.ai/
├── app/
│   ├── __init__.py
│   ├── config.py            # env + paths
│   ├── schemas.py           # ReportData / Table / ChartData
│   ├── extractor.py         # PDF/CSV/TXT/JSON → text
│   ├── llm.py               # Gemini/Claude call + heuristic fallback
│   ├── charts.py            # matplotlib → PNG bytes
│   ├── pdf_builder.py       # ReportLab template
│   ├── main.py              # FastAPI endpoints
│   ├── templates/index.html # single-page UI
│   └── static/{style.css,app.js}
├── scripts/
│   ├── generate_samples.py  # ingest → LLM → PDF for every sample_input
│   └── generate_showcase.py # curated Eternal Ltd. demo
├── sample_inputs/           # raw test docs from the assessment
├── examples/                # generated PDFs (checked in)
├── uploads/                 # per-job scratch (gitignored)
├── generated/               # PDF outputs from the API (gitignored)
├── requirements.txt
├── .env.example
├── run.py
└── README.md
```

---

## Extending the template

Add a new table (say **"Segment Revenue"**):

1. Add a field on `ReportData`:
   ```python
   segment_revenue: Table = Field(default_factory=Table)
   ```
2. Extend the schema hint in `app/llm.py::JSON_SCHEMA_HINT` so Gemini/Claude knows to
   populate it.
3. Add a section in `app/pdf_builder.py::_highlights_and_charts` (or another
   page method):
   ```python
   if d.segment_revenue.rows:
       story.append(Paragraph("Segment Revenue", STYLE_H2))
       story.append(_grid_table(d.segment_revenue, width))
   ```

Add a new chart type — subclass `_bar_line_chart` in `app/charts.py` (e.g. a
stacked bar for margin breakdown) and append a new `ChartData` in the LLM
schema.

Add a new input format — register a handler in `_HANDLERS` in
`app/extractor.py`. That's it.

---

## API reference

Auto-generated docs at http://127.0.0.1:8000/docs. Manual summary:

| Method | Path                        | Body                                     | Response                                   |
|--------|-----------------------------|------------------------------------------|--------------------------------------------|
| GET    | `/`                         | —                                        | HTML UI                                    |
| GET    | `/healthz`                  | —                                        | `{status, llm_configured, model}`          |
| POST   | `/api/generate`             | multipart: `company_name`, `files[]`     | `{job_id, download_url, metadata_url, …}` |
| GET    | `/api/report/{job_id}`      | —                                        | JSON metadata sidecar                      |
| GET    | `/api/download/{job_id}`    | —                                        | The generated PDF                          |

Each successful `POST /api/generate` also writes a sibling
`generated/<job_id>.data.json` containing the exact `ReportData` used to
render the PDF — handy for debugging LLM output.

---

## Troubleshooting

**"Heuristic mode" chip in the top-right.**
No LLM key is configured. Add `GEMINI_API_KEY` (or `ANTHROPIC_API_KEY`) to
`.env` and restart. Set `LLM_PROVIDER=gemini|claude` to force one.

**LLM returns invalid JSON.**
`llm._call_claude` strips code fences and repairs the most common shape drift.
If the LLM still returns junk, inspect
`generated/<job_id>.data.json` — the raw payload is preserved.

**PDF layout looks cramped.**
Trim narrative sections — `outlook` and `highlights[]` are the two most
common culprits. `outlook` renders best under 500 characters.

**Upload rejected (413).**
Bump `MAX_UPLOAD_MB` in `.env`. Default is 25 MB total across all files.

---

## License

Provided as an assessment submission. Not for external distribution.
