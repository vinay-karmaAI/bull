from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT_DIR = Path(__file__).resolve().parent.parent
UPLOADS_DIR = ROOT_DIR / "uploads"
GENERATED_DIR = ROOT_DIR / "generated"
STATIC_DIR = Path(__file__).resolve().parent / "static"
TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"

for _p in (UPLOADS_DIR, GENERATED_DIR):
    _p.mkdir(parents=True, exist_ok=True)

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "").strip()
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5").strip()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

# auto | gemini | claude
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "auto").strip().lower()


def active_provider() -> str | None:
    """Return which LLM provider will actually be used, or None if neither is
    configured."""
    if LLM_PROVIDER == "gemini" and GEMINI_API_KEY:
        return "gemini"
    if LLM_PROVIDER == "claude" and ANTHROPIC_API_KEY:
        return "claude"
    if LLM_PROVIDER == "auto":
        if GEMINI_API_KEY:
            return "gemini"
        if ANTHROPIC_API_KEY:
            return "claude"
    return None


def active_model() -> str | None:
    provider = active_provider()
    if provider == "gemini":
        return GEMINI_MODEL
    if provider == "claude":
        return ANTHROPIC_MODEL
    return None


HOST = os.getenv("HOST", "127.0.0.1")
PORT = int(os.getenv("PORT", "8000"))
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "25"))
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024

ALLOWED_EXTENSIONS = {".pdf", ".txt", ".csv", ".json", ".md"}

BRAND_NAME = "Bull AI Research"
BRAND_TAGLINE = "AI-Generated Equity Research"
