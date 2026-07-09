

from __future__ import annotations

import io
import json
from pathlib import Path

import pypdfium2 as pdfium
from fastapi.testclient import TestClient

from app import extractor, llm
from app.main import app
from app.pdf_builder import build_pdf
from app.schemas import (
    ChartData,
    Header,
    ReportData,
    Row,
    SeriesPoint,
    Table,
)

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "sample_inputs" / "LTTS Q2FY26.pdf"


def _extract_pdf_text(path: Path) -> str:
    pdf = pdfium.PdfDocument(str(path))
    text = []
    for i in range(len(pdf)):
        tp = pdf[i].get_textpage()
        text.append(tp.get_text_range())
        tp.close()
    pdf.close()
    return "\n".join(text)


def test_extract_pdf_returns_text():
    text = extractor.extract(SAMPLE)
    assert "LTTS" in text or "L&T Technology" in text
    assert len(text) > 500


def test_heuristic_produces_valid_report():
    text = extractor.extract(SAMPLE)
    report, mode = llm.build_report_data("L&T Technology Services", text)
    assert isinstance(report, ReportData)
    assert report.header.company_name == "L&T Technology Services"
    assert mode in {"llm", "heuristic"}


def test_pdf_builds_from_minimal_report(tmp_path):
    minimal = ReportData(
        header=Header(company_name="Acme Corp"),
        highlights=["Only one bullet."],
    )
    out = tmp_path / "acme.pdf"
    build_pdf(minimal, out)
    assert out.exists()
    assert out.stat().st_size > 3_000
    assert "Acme Corp" in _extract_pdf_text(out)


def test_pdf_builds_with_full_data(tmp_path):
    data = ReportData(
        header=Header(company_name="Test Ltd.", rating="BUY",
                      target_price="Rs. 500", cmp="Rs. 400",
                      upside_return="+25%"),
        highlights=["A" * 100, "B bullet"],
        outlook="Outlook narrative.",
        annual_estimates=Table(
            columns=["Metric", "FY24", "FY25"],
            rows=[Row(label="Sales", cells=["100", "200"])],
        ),
        charts=[
            ChartData(
                title="Revenue",
                series_label="Revenue",
                growth_label="Growth",
                points=[
                    SeriesPoint(label="Q1", value=100, growth_pct=10.0),
                    SeriesPoint(label="Q2", value=120, growth_pct=20.0),
                ],
            )
        ],
    )
    out = tmp_path / "full.pdf"
    build_pdf(data, out)
    assert out.exists()


def test_api_healthz():
    client = TestClient(app)
    r = client.get("/healthz")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert "llm_configured" in body


def test_api_generate_and_download(tmp_path):
    client = TestClient(app)
    with SAMPLE.open("rb") as f:
        r = client.post(
            "/api/generate",
            data={"company_name": "LTTS Test"},
            files={"files": ("ltts.pdf", f, "application/pdf")},
        )
    assert r.status_code == 200, r.text
    payload = r.json()
    job_id = payload["job_id"]

    meta = client.get(f"/api/report/{job_id}")
    assert meta.status_code == 200
    assert meta.json()["company_name"] == "LTTS Test"

    dl = client.get(payload["download_url"])
    assert dl.status_code == 200
    assert dl.headers["content-type"] == "application/pdf"
    assert len(dl.content) > 5_000


def test_api_rejects_bad_extension():
    client = TestClient(app)
    r = client.post(
        "/api/generate",
        data={"company_name": "Bad"},
        files={"files": ("evil.exe", b"MZ...", "application/octet-stream")},
    )
    assert r.status_code == 400


def test_api_missing_company_name():
    client = TestClient(app)
    r = client.post(
        "/api/generate",
        data={"company_name": ""},
        files={"files": ("a.txt", b"hi", "text/plain")},
    )
    assert r.status_code in (400, 422)
