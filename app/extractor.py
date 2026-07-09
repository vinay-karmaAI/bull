

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Iterable

import pdfplumber
import pypdfium2 as pdfium

# Cap extracted text so we stay within LLM context comfortably and never
# feed a runaway upload into memory. Roughly 60k tokens of headroom.
MAX_CHARS = 240_000


def _read_pdf(path: Path) -> str:
    text_parts: list[str] = []
    try:
        with pdfplumber.open(str(path)) as pdf:
            for i, page in enumerate(pdf.pages, start=1):
                page_text = page.extract_text() or ""
                text_parts.append(f"--- Page {i} ---\n{page_text}")
                # tables sometimes contain data pdfplumber's text pass misses
                for tbl in page.extract_tables() or []:
                    for row in tbl:
                        cells = [c for c in row if c]
                        if cells:
                            text_parts.append(" | ".join(cells))
    except Exception:
        # pdfplumber can choke on unusual PDFs; fall back to pdfium.
        text_parts = []
        pdf = pdfium.PdfDocument(str(path))
        for i in range(len(pdf)):
            page = pdf[i]
            textpage = page.get_textpage()
            text_parts.append(f"--- Page {i + 1} ---\n{textpage.get_text_range()}")
            textpage.close()
            page.close()
        pdf.close()
    return "\n".join(text_parts)


def _read_csv(path: Path) -> str:
    lines: list[str] = []
    with path.open("r", encoding="utf-8", errors="replace", newline="") as f:
        reader = csv.reader(f)
        for row in reader:
            lines.append(" | ".join(row))
    return "\n".join(lines)


def _read_json(path: Path) -> str:
    with path.open("r", encoding="utf-8", errors="replace") as f:
        try:
            data = json.load(f)
        except json.JSONDecodeError:
            f.seek(0)
            return f.read()
    return json.dumps(data, indent=2, ensure_ascii=False)


def _read_text(path: Path) -> str:
    with path.open("r", encoding="utf-8", errors="replace") as f:
        return f.read()


_HANDLERS = {
    ".pdf": _read_pdf,
    ".csv": _read_csv,
    ".json": _read_json,
    ".txt": _read_text,
    ".md": _read_text,
}


def extract(path: Path) -> str:
    """Extract text from a supported document. Raises ValueError on unsupported types."""
    ext = path.suffix.lower()
    handler = _HANDLERS.get(ext)
    if handler is None:
        raise ValueError(f"Unsupported file type: {ext}")
    text = handler(path)
    if len(text) > MAX_CHARS:
        # keep head + tail so we don't lose the closing highlights/disclaimers
        head = text[: MAX_CHARS - 20_000]
        tail = text[-20_000:]
        text = f"{head}\n...\n[TRUNCATED]\n...\n{tail}"
    return text


def extract_many(paths: Iterable[Path]) -> str:
    """Extract and concatenate several files with clear boundaries."""
    chunks: list[str] = []
    for p in paths:
        chunks.append(f"===== FILE: {p.name} =====\n{extract(p)}")
    joined = "\n\n".join(chunks)
    if len(joined) > MAX_CHARS:
        joined = joined[:MAX_CHARS] + "\n...[TRUNCATED]"
    return joined
