"""Render docs/report/REPORT.md to a print-ready HTML file and a PDF.

This is a convenience for submission only and is not needed to run the simulator.
It needs the third-party ``markdown`` package and a local Chrome/Chromium:

    python -m pip install markdown
    python -B tools/render_report.py            # writes docs/report/REPORT.html and REPORT.pdf

Set CHROME to the browser executable if it is not found automatically.
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys

import markdown

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs" / "report"

CSS = """
@page { size: A4; margin: 18mm 16mm 18mm 16mm; }
body { font-family: "Helvetica Neue", Helvetica, Arial, sans-serif; font-size: 10.3pt; line-height: 1.45;
       color: #1d1d1f; background: #fff; max-width: 860px; margin: 0 auto; }
h1 { font-size: 20pt; line-height: 1.2; margin: 0 0 6pt; }
h2 { font-size: 14pt; border-bottom: 1px solid #ccc; padding-bottom: 3pt; margin-top: 18pt; break-after: avoid; }
h3 { font-size: 11.5pt; margin-top: 12pt; break-after: avoid; }
p, li { text-align: justify; }
table { border-collapse: collapse; width: 100%; margin: 8pt 0; font-size: 9pt; break-inside: avoid; }
th, td { border: 1px solid #c9c9c9; padding: 3pt 5pt; vertical-align: top; }
th { background: #f1f3f5; }
code { font-family: Menlo, Consolas, monospace; font-size: 8.6pt; background: #f4f4f4; padding: 0 2px; }
pre { background: #f6f8fa; border: 1px solid #e1e4e8; padding: 6pt; font-size: 8pt; white-space: pre-wrap;
      break-inside: avoid; }
pre code { background: none; padding: 0; }
blockquote { margin: 8pt 0; padding: 4pt 10pt; border-left: 3px solid #1f6fb2; background: #f3f7fb; }
img { display: block; max-width: 78%; margin: 8pt auto 2pt; break-inside: avoid; }
img[src*="layout"] { max-width: 100%; }
em { color: #333; }
hr { border: none; border-top: 1px solid #ddd; margin: 12pt 0; }
"""


def find_chrome() -> str:
    """Return a Chrome/Chromium executable path or exit with a hint."""
    candidates = [
        os.environ.get("CHROME", ""),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        shutil.which("google-chrome") or "",
        shutil.which("chromium") or "",
        shutil.which("chrome") or "",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    ]
    for path in candidates:
        if path and Path(path).exists():
            return path
    raise SystemExit("Chrome/Chromium not found; set the CHROME environment variable")


def main() -> int:
    """Convert the Markdown report to HTML, then print it to PDF with headless Chrome."""
    text = (REPORT / "REPORT.md").read_text(encoding="utf-8")
    body = markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists"])
    html = (
        "<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'>"
        "<title>Smart Warehouse Vehicle Routing</title>"
        f"<style>{CSS}</style></head><body>{body}</body></html>"
    )
    html_path = REPORT / "REPORT.html"
    html_path.write_text(html, encoding="utf-8")
    pdf_path = REPORT / "REPORT.pdf"
    subprocess.run(
        [find_chrome(), "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
         f"--print-to-pdf={pdf_path}", html_path.as_uri()],
        check=True, capture_output=True,
    )
    print(f"wrote {html_path}\nwrote {pdf_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
