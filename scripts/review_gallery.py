"""Verify the screenshot index and optionally build a private, offline gallery."""
import argparse
import csv
import hashlib
import html
import json
from pathlib import Path

from cmul8_invoice_extraction.common import DEV, ROOT

INDEX = ROOT / "evidence/label_studio/captures.csv"
REVIEW = ROOT / "artifacts/review/round_03"
LOCAL = ROOT / "data/review-evidence"


def read_index():
    with INDEX.open(encoding="utf8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    tasks = {str(t["id"]): t["data"] for t in json.loads((REVIEW / "export.json").read_bytes())}
    if set(tasks) != {row["task"] for row in rows}:
        raise ValueError("Review task coverage differs")
    for key in ("source", "sha256"):
        if len({r[key] for r in rows}) != len(rows):
            raise ValueError(f"Duplicate {key}")
    for r in rows:
        data = tasks[r["task"]]
        if (r["document"] not in DEV or r["document"] != data["document"]
                or int(r["page"]) != data["page"] or not r["caption"]
                or Path(r["source"]).name != r["source"] or not r["source"].endswith(".png")):
            raise ValueError(r["source"])
    return rows


def build(rows, source):
    LOCAL.mkdir(parents=True, exist_ok=True)
    parts = ["""<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Invoice review | December 2026</title>
    <style>body{font:17px/1.5 system-ui;max-width:1140px;margin:auto;padding:3%;
    color:#17334a;background:#f4f7fa}figure{margin:1em 0 2em;background:white;padding:1em}
    h2{margin-top:2em;border-bottom:2px solid #157568}img{width:100%;margin-top:1em}
    small,a{color:#156056}summary{cursor:pointer;font-weight:bold}a{margin-right:1em}</style>
    <h1>Invoice review</h1><p>23 December 2026 · 9 pages · 7 development invoices</p>
    <p>Select any screenshot to open the original. Times are local to India.</p>"""]
    for r in rows:
        name = r["source"]
        raw = (source / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != r["sha256"]:
            raise ValueError(f"Screenshot changed: {name}")
        dest = LOCAL / name
        if not dest.exists():
            with dest.open("xb") as out:
                out.write(raw)
        if dest.read_bytes() != raw:
            raise ValueError(f"Local copy differs: {name}")
    for section, ids in [("Review actions", [1, 2, 3, 4, 8]), ("Second pages", [7, 9]),
                         ("Earlier edits · see round 3 for the saved values", [5, 6])]:
        parts.append(f"<h2>{section}</h2>")
        parts.extend(f'<a href="#task{i}">Task {i}</a>' for i in ids)
        for task in ids:
            group = [r for r in rows if int(r["task"]) == task]
            first = group[0]
            parts.append(f'<h3 id="task{task}">Task {task} · {first["document"]} · Page {first["page"]}</h3>')
            for r in group:
                name, caption, stage = (html.escape(r[k]) for k in ("source", "caption", "stage"))
                parts.append(f'<figure><small>{name} · {stage}</small><figcaption>{caption}</figcaption>'
                             f'<a href="{name}"><img loading="lazy" src="{name}" alt="{caption}"></a></figure>')
    (LOCAL / "index.html").write_text("\n".join(parts) + "</html>", encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Original screenshot folder or data/review-evidence")
    args = parser.parse_args()
    rows = read_index()
    print(f"Checked {len(rows)} captions against all nine exported page identities")
    if args.source:
        build(rows, args.source)
        print("Verified image hashes and copies. Open data/review-evidence/index.html")
