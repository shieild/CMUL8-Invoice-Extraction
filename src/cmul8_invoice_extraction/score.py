"""Score saved predictions without calling OCR or generating candidates."""
import argparse
from collections import Counter, defaultdict
import json

from .common import (CLEAN_OCR, CLEAN_VERSION, DATA, documents, variant, FIELDS, LABELS, SPLIT_COMMIT,
                     SPLIT_SHA, VERSION, add_variant_args, digest, ocr_dir, prediction_dir,
                     read_lines, save_json, save_lines, version_for)
from .extract import normalize

IOU_THRESHOLD = 0.50


def iou(a, b):
    """Intersection over union of two rectangles in the same pixel coordinates."""
    def area(box):
        return (box[2]-box[0]) * (box[3]-box[1])

    width = max(0, min(a[2], b[2])-max(a[0], b[0]))
    height = max(0, min(a[3], b[3])-max(a[1], b[1]))
    intersection = width * height
    return intersection / (area(a) + area(b) - intersection)


def references(doc, first_page, test=False):
    if doc not in documents(test):
        raise ValueError("Reference outside selected split")
    annotation = json.loads((DATA / "annotation" / f"{doc}.json").read_bytes())
    h, w, _ = json.loads(annotation["image_dims"])
    sx, sy = first_page["width"]/w, first_page["height"]/h
    refs = defaultdict(list)
    for item in annotation["Fields"]:
        val = item["value"]
        if val["label"] not in LABELS:
            continue
        field = LABELS[val["label"]]
        if not val["tag"].strip():
            raise ValueError(f"Unknown reference value in {doc}")
        b = val["bbox"]
        box = [b["xmin"]*sx, b["ymin"]*sy, b["xmax"]*sx, b["ymax"]*sy]
        refs[field].append({"value": normalize(field, val["tag"]), "box": box, "page": 1})
    return refs


def words_inside(words, box):
    """Diagnostic only. Read OCR words whose centers are inside a reference box."""
    result = []
    for word in words:
        x, y, x2, y2 = word["box"]
        if box[0] <= (x+x2)/2 <= box[2] and box[1] <= (y+y2)/2 <= box[3]:
            result.append(word["text"])
    return " ".join(result)


def compare(field, proposal, refs, words):
    # The extraction contract supplies at most one answer per field. If multiple
    # references match it, credit the one on the right page with the best IoU.
    value = proposal["value"] if proposal else None
    matching = [ref for ref in refs if ref["value"] == value]
    overlaps = [iou(proposal["box"], ref["box"]) for ref in matching
                if ref["page"] == proposal["page"]]
    best = max(overlaps, default=0.0)
    scores = Counter(predicted=int(proposal is not None), references=len(refs),
                     value=int(bool(matching)), joint=int(best >= IOU_THRESHOLD))
    if scores["joint"] == len(refs) == scores["predicted"]:
        return scores, None

    nearby = [words_inside(words, ref["box"]) for ref in refs]
    readable = any(normalize(field, text) == ref["value"] for text, ref in zip(nearby, refs))
    if not refs:
        error = "unannotated_field"
    elif matching:
        error = "wrong_page" if not overlaps else "low_iou" if best < IOU_THRESHOLD else "extra_reference"
    elif readable:
        error = "wrong_selection" if proposal else "missed_readable_value"
    else:
        error = "ocr_or_segmentation"
    return scores, {
        "field": field, "reason": error, "prediction": value,
        "proposal_id": proposal["proposal_id"] if proposal else None,
        "page": proposal["page"] if proposal else None,
        "box": proposal["box"] if proposal else None,
        "references": refs, "ocr_at_reference": nearby,
        "matched_value_iou": round(best, 5) if overlaps else None,
    }


def metrics(counts, mode):
    tp = counts[mode]
    predicted, refs = counts["predicted"], counts["references"]
    return {
        "correct": tp, "incorrect": predicted-tp, "missed": refs-tp,
        "precision": round(tp/predicted, 6) if predicted else 0,
        "recall": round(tp/refs, 6) if refs else 0,
        "f1": round(2*tp/(predicted+refs), 6) if predicted+refs else 0,
    }


def summarize(counts):
    return {mode: metrics(counts, mode) for mode in ("value", "joint")}


def load_predictions(exclude_po_box=False, trial=None, test=False):
    docs = documents(test)
    target = prediction_dir(exclude_po_box, trial, test)
    source = ocr_dir(trial, test)
    run = json.loads((source / "run.json").read_bytes())
    if run["version"] != (CLEAN_VERSION if source == CLEAN_OCR else VERSION):
        raise ValueError("Wrong OCR variant")
    info = json.loads((target / "predictions.json").read_bytes())
    if info["version"] != version_for(exclude_po_box, trial):
        raise ValueError("Unexpected prediction version")
    if (exclude_po_box or trial) and info["ocr_sha256"] != run["ocr_sha256"]:
        raise ValueError("Unexpected OCR fingerprint for experiment")
    if (run["manifest_commit"], run["manifest_sha256"], run["split"]) != (
        SPLIT_COMMIT, SPLIT_SHA, "test" if test else "development"
    ):
        raise ValueError("Unexpected split provenance")
    if digest(source / "ocr.jsonl") != run["ocr_sha256"]:
        raise ValueError("OCR changed")
    for name in ("extractions.jsonl", "proposals.jsonl"):
        if digest(target / name) != info["sha256"][name]:
            raise ValueError(f"Modified {name}")
    records = list(read_lines(target / "extractions.jsonl"))
    if [row["id"] for row in records] != list(docs):
        raise ValueError("Expected each document once in manifest order")
    selected = {}
    for p in read_lines(target / "proposals.jsonl"):
        if p["version"] != info["version"]:
            raise ValueError("Proposal version mismatch")
        if p["id"] not in docs or p["field"] not in FIELDS:
            raise ValueError("Unknown document or field")
        key = p["id"], p["field"]
        if p["selected"]:
            if key in selected:
                raise ValueError("More than one selected occurrence")
            selected[key] = p
    for row in records:
        expected = {f: selected.get((row["id"], f), {}).get("value") for f in FIELDS}
        if expected != row["fields"]:
            raise ValueError("Proposal and extraction disagree")
    return run, info, records, selected


def evaluate(exclude_po_box=False, trial=None, test=False):
    docs = documents(test)
    run, info, records, selected = load_predictions(exclude_po_box, trial, test)
    first = {p["id"]: p for p in read_lines(ocr_dir(trial, test) / "ocr.jsonl") if p["page"] == 1}
    totals = defaultdict(Counter)
    breakdown = defaultdict(Counter)
    group_counts = Counter()
    reasons = Counter()
    disagreements = []
    sizes = Counter(r["group_id"] for r in docs.values())
    for row in records:
        doc = row["id"]
        meta = docs[doc]
        categories = ["single_page" if int(meta["pages"]) == 1 else "multi_page",
                      "singleton" if sizes[meta["group_id"]] == 1 else "linked"]
        group_counts.update(categories)
        page = first[doc]
        if page["error"]:
            # Still count failed documents. Use reference dimensions when page 1 failed.
            page = {"width": 1, "height": 1, "words": []}
        refs = references(doc, page, test)
        errors = []
        for field in FIELDS:
            counts, error = compare(field, selected.get((doc, field)), refs[field], page["words"])
            totals[field].update(counts)
            for category in categories:
                breakdown[category].update(counts)
            if error:
                errors.append(error)
                reasons[error["reason"]] += 1
        disagreements.append({"id": doc, "disagreements": errors})

    results = {
        "version": info["version"], "split": run["split"], "iou_threshold": IOU_THRESHOLD,
        "manifest_commit": SPLIT_COMMIT, "manifest_sha256": SPLIT_SHA,
        "prediction_sha256": info["sha256"], "scored": len(records),
        **{key: run[key] for key in ("attempted", "completed", "failed", "ocr_seconds", "peak_gpu_memory_mib")},
        "extraction_seconds": info["extraction_seconds"],
        "per_field": {field: summarize(c) for field, c in totals.items()},
        "micro": summarize(sum(totals.values(), Counter())),
        "breakdown": {k: {"documents": group_counts[k], **summarize(c)} for k, c in breakdown.items()},
        "diagnostic_counts": dict(reasons),
    }
    return results, disagreements


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_variant_args(parser)
    parser.add_argument("--check", action="store_true", help="Compare with saved scores, without writing")
    args = parser.parse_args()
    postal, trial, test = variant(args)
    if test:
        # Verify both saved outputs before opening the first test reference.
        from .common import FINAL
        load_predictions(False, None if trial else FINAL, True)
    results, disagreements = evaluate(postal, trial, test)
    target = prediction_dir(postal, trial, test) / "scoring"
    if args.check:
        if (results != json.loads((target / "metrics.json").read_bytes()) or
                disagreements != list(read_lines(target / "disagreements.jsonl"))):
            raise ValueError("Scores or disagreements differ from the saved run")
        print("Saved metrics and disagreements reproduced exactly")
    else:
        target.mkdir(exist_ok=True)
        save_json(target / "metrics.json", results)
        save_lines(target / "disagreements.jsonl", disagreements)
    print(json.dumps(results["micro"], indent=2))


if __name__ == "__main__":
    main()
