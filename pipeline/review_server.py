"""Dev-only review page (brief §4). Runs on YOUR machine, next to the PDFs and site/data/. Never deployed.

    python pipeline/review_server.py            # then open http://127.0.0.1:8765/

Shows each parsed question next to the rendered PDF pages it came from. Correct / Wrong / Skip
verdicts are saved to pipeline/reports/human_review.json (git-ignored). The next
`python pipeline/build.py` turns them into the `verified` field ("human"), and a "wrong"
verdict flags the question so it leaves tests until fixed.

It listens on 127.0.0.1 only, so nothing is reachable from other devices.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pymupdf

sys.path.insert(0, str(Path(__file__).parent))
from check_sources import EXPECTED, find  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
REPORTS = ROOT / "pipeline" / "reports"
VERDICTS = REPORTS / "human_review.json"
PAGES = ROOT / "pipeline" / "work" / "pages"
PORT = 8765
_docs: dict[str, pymupdf.Document] = {}


def page_png(pdf: str, n: int) -> bytes:
    """Renders 1-based page n of a source PDF (cached under pipeline/work/pages/)."""
    out = PAGES / f"{pdf}-{n:04d}.png"
    if not out.exists():
        if pdf not in _docs:
            _docs[pdf] = pymupdf.open(find(EXPECTED[pdf][0]))
        PAGES.mkdir(parents=True, exist_ok=True)
        _docs[pdf][n - 1].get_pixmap(matrix=pymupdf.Matrix(1.6, 1.6)).save(out)
    return out.read_bytes()


def load_verdicts() -> dict:
    return json.loads(VERDICTS.read_text()) if VERDICTS.exists() else {}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(SITE), **kw)

    def log_message(self, *a):
        pass

    def send_bytes(self, body: bytes, ctype: str, code: int = 200):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if u.path in ("/", "/review", "/review.html"):
            return self.send_bytes((ROOT / "pipeline" / "review" / "review.html").read_bytes(), "text/html; charset=utf-8")
        if u.path == "/api/queue":
            exam = q.get("exam", "csat")
            f = REPORTS / f"{exam}_review_queue.json"
            body = {"flagged": json.loads(f.read_text()) if f.exists() else {},
                    "verdicts": load_verdicts().get(exam, {})}
            return self.send_bytes(json.dumps(body).encode(), "application/json")
        if u.path == "/api/page":
            try:
                return self.send_bytes(page_png(q["pdf"], int(q["n"])), "image/png")
            except Exception as e:  # noqa: BLE001
                return self.send_bytes(str(e).encode(), "text/plain", 404)
        return super().do_GET()   # site files, including data/ (the dev copy of the bundle)

    def do_POST(self):
        if urlparse(self.path).path != "/api/verdict":
            return self.send_bytes(b"not found", "text/plain", 404)
        d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if d.get("verdict") not in ("correct", "wrong", "skip"):
            return self.send_bytes(b"bad verdict", "text/plain", 400)
        allv = load_verdicts()
        allv.setdefault(d["exam"], {})[d["id"]] = {
            "verdict": d["verdict"], "note": d.get("note", ""), "at": datetime.now().isoformat(timespec="seconds")}
        REPORTS.mkdir(exist_ok=True)
        VERDICTS.write_text(json.dumps(allv, indent=1, ensure_ascii=False), encoding="utf-8")
        return self.send_bytes(b'{"ok":true}', "application/json")


if __name__ == "__main__":
    if not (SITE / "data" / "manifest.json").exists():
        sys.exit("site/data/ is empty: run `python pipeline/build.py` first.")
    print(f"Review page: http://127.0.0.1:{PORT}/   (Ctrl+C to stop)")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
