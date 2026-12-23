"""Build and check development-only Label Studio tasks from saved OCR and predictions."""
import argparse
import json
from collections import defaultdict
from pathlib import Path

import pymupdf
from PIL import Image

from .common import DATA, DEV, FIELDS, ROOT, RUN, digest, read_lines, save_json, save_lines
from .score import load_predictions
from .validate import require, schema

BASE = ROOT / "label_studio"
IMAGES = ROOT / "data/review-images/pages"
TASKS = BASE / "tasks.json"
TRIAL = "refined_200"
# Intentional examples, not an evaluation sample. Keep all pages of these documents.
SAMPLE = ("lfdl0024", "kgpj0035", "hzpn0004", "gmfh0118", "mkhn0043", "pnnp0115", "fsyl0189")


def suggestion(p):
    w, h = p["width"], p["height"]
    x, y, r, b = p["box"]
    region = dict(id=p["proposal_id"], to_name="scan", original_width=w,
                  original_height=h, image_rotation=0)
    return [
        dict(region, from_name="field", type="rectanglelabels",
             value=dict(x=x*100/w, y=y*100/h, width=(r-x)*100/w, height=(b-y)*100/h,
                        rotation=0, rectanglelabels=[p["field"]])),
        dict(region, from_name="value", type="textarea", value={"text": [p["value"]]}),
    ]


def build(render=False):
    run, info, _, selected = load_predictions(trial=TRIAL)
    pages = {(p["id"], p["page"]): p for p in read_lines(RUN / "ocr.jsonl")}
    IMAGES.mkdir(parents=True, exist_ok=True)
    tasks = []
    for doc, row in DEV.items():
        pdf = DATA / "pdf" / (doc + ".pdf")
        if render:
            require(digest(pdf) == row["pdf_sha256"], "PDF hash mismatch")
            with pymupdf.open(pdf) as source:
                require(len(source) == int(row["pages"]), "Unexpected page count")
                for n, page in enumerate(source, 1):
                    pixels = page.get_pixmap(dpi=run["dpi"], colorspace=pymupdf.csGRAY, alpha=False)
                    pixels.save(IMAGES / f"{doc}-p{n}.png")
        for n in range(1, int(row["pages"])+1):
            ocr = pages[doc, n]
            key = f"{doc}-p{n}"
            path = IMAGES / (key + ".png")
            with Image.open(path) as img:
                w, h = img.size
                img.verify()
            require((w, h) == (ocr["width"], ocr["height"]), key)
            data = dict(key=key, document=doc, page=n, width=w, height=h,
                        image="/data/local-files/?d=pages/" + path.name, sha256=digest(path),
                        title=f"{doc} | Page {n} of {row['pages']}",
                        queue="review" if doc in SAMPLE else "other")
            results = []
            for field in FIELDS:
                p = selected.get((doc, field))
                if p and p["page"] == n:
                    require((p["width"], p["height"]) == (w, h), key)
                    results.extend(suggestion(p))
            predictions = [dict(model_version=info["version"], result=results)] if results else []
            tasks.append(dict(data=data, predictions=predictions))
    return sorted(tasks, key=lambda t: SAMPLE.index(t["data"]["document"])
                  if t["data"]["document"] in SAMPLE else len(SAMPLE))


def regions(results, data):
    """Pair rectangle and text by region ID. Refuse incomplete or rotated boxes."""
    groups = defaultdict(dict)
    for item in results:
        kind = item["type"]
        group = groups[item["id"]]
        require(kind in ("rectanglelabels", "textarea") and kind not in group, "Unexpected control")
        require(item["to_name"] == "scan" and item["from_name"] ==
                ("field" if kind == "rectanglelabels" else "value"), "Wrong control")
        group[kind] = item
    output = {}
    w, h = data["width"], data["height"]
    for rid, pair in groups.items():
        require(len(pair) == 2, f"{data['key']} region {rid} needs both a box and text")
        rect = pair["rectanglelabels"]
        require((rect["original_width"], rect["original_height"]) == (w, h), "Wrong image size")
        v = rect["value"]
        require(not rect.get("image_rotation") and not v.get("rotation"), "Remove rotation")
        field, = v["rectanglelabels"]
        text, = pair["textarea"]["value"]["text"]
        require(field in FIELDS and text.strip(), "Missing field or value")
        x, y = v["x"], v["y"]
        r, b = x+v["width"], y+v["height"]
        require(-1e-6 <= x < r <= 100.000001 and -1e-6 <= y < b <= 100.000001, "Outside page")
        box = [round(z*s/100) for z, s in zip((x, y, r, b), (w, h, w, h))]
        require(box[0] < box[2] and box[1] < box[3], "Empty rectangle")
        output[rid] = dict(field=field, value=text, box=box)
    return output


def check():
    tasks = json.loads(TASKS.read_bytes())
    require(tasks == build(), "Tasks, saved extractions or rendered images changed")
    validator = schema("label_task")
    _, _, _, selected = load_predictions(trial=TRIAL)
    remaining = {p["proposal_id"]: p for p in selected.values()}
    for task in tasks:
        validator.validate(task)
        data = task["data"]
        for pred in task["predictions"]:
            for rid, region in regions(pred["result"], data).items():
                p = remaining.pop(rid)
                require((p["id"], p["page"]) == (data["document"], data["page"])
                        and region == {k: p[k] for k in region}, rid)
    require(not remaining, "Missing selected proposals")
    print(f"Verified {len(tasks)} pages, {len(selected)} predictions and pixel round trips")
    return {t["data"]["key"]: t for t in tasks}


def changes(task, annotation, original):
    data = original["data"]
    before = {}
    for pred in original["predictions"]:
        before.update(regions(pred["result"], data))
    after = regions(annotation["result"], data)
    for rid in sorted(before.keys() | after.keys()):
        old, new = before.get(rid), after.get(rid)
        if old is None:
            action = "added"
        elif new is None:
            action = "rejected"
        elif old == new:
            action = "accepted"
        else:
            action = "corrected"
        yield dict(task=task["id"], annotation=annotation["id"], document=data["document"],
                   page=data["page"], proposal_id=rid if old else None, region_id=rid,
                   action=action, before=old, after=new)


def process(path, output, originals, verify=False):
    """Only completed human annotations contribute. Never change predictions."""
    raw = path.read_bytes()
    tasks = json.loads(raw)
    require(isinstance(tasks, list), "Use the full JSON export")
    export_schema, change_schema = schema("review_export"), schema("review_change")
    seen, ids, records, completed = set(), set(), [], []
    for task in tasks:
        data = task["data"]
        key = data["key"]
        require(key in originals and data == originals[key]["data"], "Unknown or modified task")
        require(key not in seen and task["id"] not in ids, "Duplicate task")
        seen.add(key)
        ids.add(task["id"])
        export_schema.validate(task)
        reviews = [a for a in task["annotations"] if not a["was_cancelled"]]
        if not reviews:
            continue
        require(len(reviews) == 1, f"Ambiguous annotations for {key}")
        review = reviews[0]
        require(isinstance(review["result"], list) and review.get("completed_by")
                and not review.get("ground_truth") and not review.get("import_id"),
                f"Expected a completed manual review for {key}")
        completed.append(key)
        for record in changes(task, review, originals[key]):
            change_schema.validate(record)
            records.append(record)
    require(completed, "No completed human annotations")
    summary = dict(tasks_sha256=digest(TASKS), export_sha256=digest(path),
                   completed=completed, changes=len(records))
    if verify:
        require(json.loads((output / "review.json").read_bytes()) == summary, "Summary mismatch")
        require(list(read_lines(output / "changes.jsonl")) == records, "Change log mismatch")
        return
    output.mkdir(parents=True, exist_ok=False)
    with (output / "export.json").open("xb") as f:
        f.write(raw)
    save_lines(output / "changes.jsonl", records)
    save_json(output / "review.json", summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["build", "check", "review", "check-review"])
    parser.add_argument("export", type=Path, nargs="?")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.command == "build":
        tasks = build(render=True)
        if not TASKS.exists():
            save_json(TASKS, tasks)
        require(tasks == json.loads(TASKS.read_bytes()), "Original tasks differ")
        print(len(tasks))
    elif args.command == "check":
        check()
    elif args.command == "check-review":
        require(args.output, "Provide --output REVIEW_DIRECTORY")
        process(args.output / "export.json", args.output, check(), verify=True)
        print("Verified reviewed export and changes")
    else:
        require(args.export and args.output, "Provide the JSON export and --output NEW_DIRECTORY")
        process(args.export, args.output, check())
        print("Saved review files to", args.output)
