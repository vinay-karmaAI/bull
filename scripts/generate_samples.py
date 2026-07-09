

from __future__ import annotations

import sys
from pathlib import Path

# make sure `app` is importable when run as a script
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import extractor, llm  # noqa: E402
from app.pdf_builder import build_pdf  # noqa: E402

EXAMPLES = ROOT / "examples"
EXAMPLES.mkdir(exist_ok=True)

TARGETS = [
    ("ICICI Bank", ROOT / "sample_inputs" / "ICICI Q2FY26.pdf"),
    ("L&T Technology Services", ROOT / "sample_inputs" / "LTTS Q2FY26.pdf"),
    ("JSW Energy", ROOT / "sample_inputs" / "JSW Energy Q2FY26.pdf"),
]


def main() -> None:
    for company, path in TARGETS:
        if not path.exists():
            print(f"[skip] {path} not found.")
            continue
        print(f"[extract] {company} <- {path.name}")
        text = extractor.extract(path)
        report, mode = llm.build_report_data(company, text)
        out = EXAMPLES / f"{company.replace(' ', '_').replace('&','and')}_report.pdf"
        build_pdf(report, out)
        print(f"[ok] {mode:>9s}  {out.relative_to(ROOT)}  ({out.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
