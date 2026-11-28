"""One command for the whole data build (brief section 7):

    python pipeline/build.py            # rebuild every available book, then manifest + search + dist/data-bundle.zip
    python pipeline/build.py --skip-books   # only re-pack what is already in site/data/
    python pipeline/build.py --inline-images  # embed images as data: URIs (one self-contained JSON per exam)

Books not built yet (GS Paper I, Mains) are simply absent from the manifest.
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import subprocess
import sys
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from blocks import blocks_to_plain  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
DIST = ROOT / "dist"
BOOK_BUILDS = [("csat", "build_csat.py"), ("gs1", "build_gs1.py"), ("mains", "build_mains.py")]
TITLES = {"csat": "CSAT (Paper II)", "gs1": "GS Paper I", "mains": "Mains GS I–IV"}
# A "single" answer still can't be scored when the book left out what the question needs.
UNSCORABLE = {"options_missing_in_source", "passage_missing_in_source", "key_conflicts_with_explanation"}
IST = timezone(timedelta(hours=5, minutes=30))


def prelims_manifest(exam: str, d: dict) -> dict:
    qs = d["questions"]
    ys = sorted({q["year"] for q in qs if q["year"]})
    return {"file": f"{exam}.json", "kind": "prelims", "title": TITLES[exam], "questions": len(qs),
            "passages": len(d["passages"]), "years": [ys[0], ys[-1]] if ys else [],
            "scorable": sum(1 for q in qs if q["answer_kind"] == "single" and not set(q["review_reasons"]) & UNSCORABLE),
            "topics": [{"slug": t["slug"], "name": t["name"],
                        "questions": sum(1 for q in qs if q["topic"] == t["slug"])} for t in d["topics"]]}


def search_docs(exam: str, d: dict) -> list:
    out = []
    if exam == "mains":
        for it in d["items"]:
            out.append([it["id"], exam, " ".join(it["question"].lower().split())])
    else:
        for q in d["questions"]:
            txt = blocks_to_plain(q["stem_blocks"]) + " " + " ".join(q["options"].values())
            out.append([q["id"], exam, " ".join(txt.lower().split())])
    return out


def inline(obj, root: Path):
    """Replace every 'src' path with a data: URI (for --inline-images)."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "src" and isinstance(v, str) and v.startswith("img/"):
                obj[k] = "data:image/webp;base64," + base64.b64encode((root / v).read_bytes()).decode()
            else:
                inline(v, root)
    elif isinstance(obj, list):
        for v in obj:
            inline(v, root)


REPORTS = Path(__file__).resolve().parent / "reports"


def apply_verification(exam: str, d: dict) -> None:
    """Fill each question's `verified` field (schema §3).

    "human": marked Correct on the dev review page (pipeline/reports/human_review.json).
    "auto":  no flags in the exam file and not in the validator's review queue.
    A "wrong" verdict adds the `human_marked_wrong` flag; nothing is ever changed automatically.
    """
    hr = REPORTS / "human_review.json"
    verdicts = json.loads(hr.read_text()).get(exam, {}) if hr.exists() else {}
    rq = REPORTS / f"{exam}_review_queue.json"
    queue = json.loads(rq.read_text()) if rq.exists() else {}
    for q in d.get("questions", []):
        v = (verdicts.get(q["id"]) or {}).get("verdict")
        if v == "wrong" and "human_marked_wrong" not in q["review_reasons"]:
            q["needs_review"] = True
            q["review_reasons"].append("human_marked_wrong")
        q["verified"] = ("human" if v == "correct" else
                         "auto" if not q["needs_review"] and q["id"] not in queue else None)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-books", action="store_true")
    ap.add_argument("--inline-images", action="store_true")
    args = ap.parse_args()

    if not args.skip_books:
        for exam, script in BOOK_BUILDS:
            path = Path(__file__).parent / script
            if path.exists():
                print(f"== building {exam}")
                subprocess.run([sys.executable, "-W", "ignore", str(path)], check=True)
    exams, docs = {}, []
    for exam, _ in BOOK_BUILDS:
        f = DATA / f"{exam}.json"
        if not f.exists():
            continue
        d = json.loads(f.read_text())
        if exam != "mains":
            apply_verification(exam, d)
            f.write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        exams[exam] = prelims_manifest(exam, d) if exam != "mains" else {
            "file": "mains.json", "kind": "mains", "title": TITLES[exam], "items": len(d["items"])}
        docs += search_docs(exam, d)
    if not exams:
        print("nothing built")
        return 1
    now = datetime.now(IST)
    manifest = {"schema_version": 1, "bundle_version": now.strftime("%Y-%m-%d.%H%M"),
                "generated_at": now.isoformat(timespec="seconds"), "exams": exams, "search": "search.json"}
    (DATA / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    (DATA / "search.json").write_text(json.dumps({"v": 1, "docs": docs}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    DIST.mkdir(exist_ok=True)
    zpath = DIST / "data-bundle.zip"
    used = set()
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(DATA / "manifest.json", "manifest.json")
        z.write(DATA / "search.json", "search.json")
        for exam in exams:
            text = (DATA / f"{exam}.json").read_text()
            if args.inline_images:
                d = json.loads(text)
                inline(d, DATA)
                z.writestr(f"{exam}.json", json.dumps(d, ensure_ascii=False, separators=(",", ":")))
            else:
                z.writestr(f"{exam}.json", text)
                used |= set(re.findall(r'"(img/[^"]+)"', text))
        for rel in sorted(used):
            z.write(DATA / rel, rel, compress_type=zipfile.ZIP_STORED)   # webp is already compressed
    missing = [r for r in used if not (DATA / r).exists()]
    counts = ", ".join(f"{k}={v.get('questions', v.get('items'))}" for k, v in exams.items())
    print(f"bundle {manifest['bundle_version']}: {counts}; {len(used)} images; "
          f"{zpath.stat().st_size / 1e6:.1f} MB -> {zpath}")
    if missing:
        print("MISSING IMAGES:", missing[:10])
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
