

from __future__ import annotations

import json
import logging
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import config, extractor, llm
from .pdf_builder import build_pdf

logger = logging.getLogger("bull-ai")
logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")

app = FastAPI(
    title="Bull AI Research",
    version="1.0.0",
    description="Upload a company's context document, get back a "
                "Geojit-style equity research PDF.",
)

app.mount("/static", StaticFiles(directory=str(config.STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(config.TEMPLATES_DIR))


# ---------- home ------------------------------------------------------------


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    provider = config.active_provider()
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "brand": config.BRAND_NAME,
            "tagline": config.BRAND_TAGLINE,
            "provider": provider,          # "gemini" | "claude" | None
            "model": config.active_model(),
            "max_upload_mb": config.MAX_UPLOAD_MB,
            "allowed": ", ".join(sorted(config.ALLOWED_EXTENSIONS)),
        },
    )


@app.get("/healthz")
async def healthz():
    provider = config.active_provider()
    return {
        "status": "ok",
        "provider": provider,
        "model": config.active_model(),
        "llm_configured": provider is not None,
    }


# ---------- generation ------------------------------------------------------


@app.post("/api/generate")
async def generate(
    company_name: str = Form(...),
    files: List[UploadFile] = File(...),
):
    if not company_name.strip():
        raise HTTPException(400, "Company name is required.")
    if not files:
        raise HTTPException(400, "At least one file is required.")

    job_id = uuid.uuid4().hex[:12]
    job_dir = config.UPLOADS_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    saved_paths: list[Path] = []
    total_bytes = 0
    try:
        for upload in files:
            suffix = Path(upload.filename or "").suffix.lower()
            if suffix not in config.ALLOWED_EXTENSIONS:
                raise HTTPException(
                    400,
                    f"Unsupported file type '{suffix}'. Allowed: "
                    f"{', '.join(sorted(config.ALLOWED_EXTENSIONS))}",
                )
            dst = job_dir / (upload.filename or f"file{suffix}")
            with dst.open("wb") as f:
                while chunk := await upload.read(1024 * 1024):
                    total_bytes += len(chunk)
                    if total_bytes > config.MAX_UPLOAD_BYTES:
                        raise HTTPException(
                            413,
                            f"Uploads exceed the {config.MAX_UPLOAD_MB} MB limit.",
                        )
                    f.write(chunk)
            saved_paths.append(dst)

        logger.info("job=%s company=%s files=%d bytes=%d",
                    job_id, company_name, len(saved_paths), total_bytes)

        # 1. extract text
        source_text = extractor.extract_many(saved_paths)

        # 2. LLM -> ReportData
        report, mode = llm.build_report_data(company_name.strip(), source_text)
        logger.info("job=%s extraction_mode=%s", job_id, mode)

        # 3. render PDF
        out_path = config.GENERATED_DIR / f"{job_id}.pdf"
        build_pdf(report, out_path)

        # 4. persist metadata sidecar for later downloads / debugging
        meta = {
            "job_id": job_id,
            "company_name": company_name,
            "created_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "source_files": [p.name for p in saved_paths],
            "extraction_mode": mode,
            "pdf_bytes": out_path.stat().st_size,
        }
        (config.GENERATED_DIR / f"{job_id}.json").write_text(
            json.dumps(meta, indent=2)
        )
        (config.GENERATED_DIR / f"{job_id}.data.json").write_text(
            report.model_dump_json(indent=2)
        )

    except HTTPException:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise
    except Exception as exc:  # noqa: BLE001 — surface as 500 with a message
        shutil.rmtree(job_dir, ignore_errors=True)
        logger.exception("job=%s failed", job_id)
        raise HTTPException(500, f"Report generation failed: {exc}") from exc

    return JSONResponse(
        {
            "job_id": job_id,
            "download_url": f"/api/download/{job_id}",
            "metadata_url": f"/api/report/{job_id}",
            "extraction_mode": mode,
            "company_name": company_name,
        }
    )


@app.get("/api/report/{job_id}")
async def report_meta(job_id: str):
    meta_path = config.GENERATED_DIR / f"{job_id}.json"
    if not meta_path.exists():
        raise HTTPException(404, "Unknown job id.")
    return JSONResponse(json.loads(meta_path.read_text()))


@app.get("/api/download/{job_id}")
async def download(job_id: str):
    pdf_path = config.GENERATED_DIR / f"{job_id}.pdf"
    if not pdf_path.exists():
        raise HTTPException(404, "Report not found or expired.")

    meta_path = config.GENERATED_DIR / f"{job_id}.json"
    filename = "report.pdf"
    if meta_path.exists():
        meta = json.loads(meta_path.read_text())
        safe = "".join(c if c.isalnum() else "_" for c in meta.get("company_name", "report"))
        filename = f"{safe}_Research_Report.pdf"

    return FileResponse(pdf_path, media_type="application/pdf", filename=filename)
