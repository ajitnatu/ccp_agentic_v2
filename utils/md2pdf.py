"""Convert a Markdown file to PDF using the 'markdown' package and headless Microsoft Edge.

Usage: python utils/md2pdf.py <input.md> <output.pdf>
"""
import os
import subprocess
import sys
import tempfile

import markdown

EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]

CSS = """
body { font-family: Segoe UI, Arial, sans-serif; font-size: 10pt; margin: 0; }
h1, h2, h3, h4 { color: #1f3a5f; page-break-after: avoid; }
table { border-collapse: collapse; margin: 8px 0; width: 100%; }
th, td { border: 1px solid #999; padding: 3px 6px; vertical-align: top; font-size: 9pt; }
th { background: #e8eef6; }
pre { background: #f5f5f5; border: 1px solid #ddd; padding: 6px; font-size: 8pt;
      white-space: pre-wrap; word-wrap: break-word; page-break-inside: avoid; }
code { font-family: Consolas, monospace; font-size: 9pt; }
"""


def find_edge() -> str:
    for path in EDGE_CANDIDATES:
        if os.path.isfile(path):
            return path
    raise FileNotFoundError("Microsoft Edge not found")


def main(argv: list) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    src, dst = os.path.abspath(argv[1]), os.path.abspath(argv[2])
    with open(src, encoding="utf-8") as handle:
        body = markdown.markdown(handle.read(), extensions=["tables", "fenced_code"])
    html = f"<html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{body}</body></html>"
    with tempfile.TemporaryDirectory(dir=os.path.dirname(dst)) as tmp:
        html_path = os.path.join(tmp, "doc.html")
        with open(html_path, "w", encoding="utf-8") as handle:
            handle.write(html)
        cmd = [
            find_edge(), "--headless", "--disable-gpu", "--no-pdf-header-footer",
            f"--user-data-dir={os.path.join(tmp, 'profile')}",
            f"--print-to-pdf={dst}", "file:///" + html_path.replace("\\", "/"),
        ]
        subprocess.run(cmd, check=True, timeout=120, capture_output=True)
    return 0 if os.path.isfile(dst) and os.path.getsize(dst) > 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
