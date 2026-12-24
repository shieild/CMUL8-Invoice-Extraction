"""Validate the saved files without a PDF, model or annotation."""
import argparse
from collections import Counter, defaultdict
import json

from jsonschema import Draft202012Validator

from .common import documents, variant, FEATURES, FIELDS, ROOT, add_variant_args, ocr_dir, prediction_dir, read_lines, url
from .extract import extract, union
from .improvements import padded
from .score import load_predictions


def require(condition, message):
    if not condition:
        raise ValueError(message)


def schema(name):
    spec = json.loads((ROOT / "schemas" / f"{name}.schema.json").read_bytes())
    Draft202012Validator.check_schema(spec)
    return Draft202012Validator(spec, format_checker=Draft202012Validator.FORMAT_CHECKER)


def check_box(box, page):
    x, y, x2, y2 = box
    require(0 <= x < x2 <= page["width"] and 0 <= y < y2 <= page["height"],
            f"Bad box in {page['id']} page {page['page']}")


def check_proposal(p, page, trial=None):
    require(p["id"] == page["id"] and p["page"] == page["page"], "Page mismatch")
    require((p["width"], p["height"]) == (page["width"], page["height"]), "Size mismatch")
    start, end = p["word_span"]
    require(0 <= start < end <= len(page["words"]), "Invalid source words")
    check_box(p["box"], page)
    expected = union(page["words"][start:end])
    if trial and "boxes" in FEATURES[trial]:
        expected = padded(expected, page["width"], page["height"])
    require(expected == p["box"], "Proposal is not grounded in OCR")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_variant_args(parser)
    parser.add_argument("--predictions-only", action="store_true")
    args = parser.parse_args()
    postal, trial, test = variant(args)
    docs = documents(test)
    target = prediction_dir(postal, trial, test)
    ocr = ocr_dir(trial, test)
    chosen = json.loads((ROOT / "artifacts/chosen_fields.json").read_bytes())
    schema("chosen_fields").validate(chosen)
    require(len(set(FIELDS)) == 5, "Duplicate field or reference label")
    run, info, records, selected = load_predictions(postal, trial, test)
    schema("run").validate(run)
    schema("predictions").validate(info)
    page_schema, record_schema, proposal_schema = map(schema, ("ocr_page", "extraction", "proposal"))
    pages = {}
    failed = []
    for page in read_lines(ocr / "ocr.jsonl"):
        page_schema.validate(page)
        key = page["id"], page["page"]
        require(key not in pages, "Duplicate page")
        pages[key] = page
        if page["error"]:
            failed.append(page)
        for word in page.get("words", []):
            check_box(word["box"], page)
    expected = [(d, i+1) for d, row in docs.items() for i in range(int(row["pages"]))]
    require(list(pages) == expected, "OCR must cover all manifest pages in order")
    require(failed == list(read_lines(ocr / "errors.jsonl")), "Page error log mismatch")
    n_failed = len({p["id"] for p in failed})
    require((run["attempted"], run["completed"], run["failed"]) ==
            (len(docs), len(docs)-n_failed, n_failed), "OCR run counts disagree")

    ids = set()
    proposals = defaultdict(list)
    for p in read_lines(target / "proposals.jsonl"):
        proposal_schema.validate(p)
        require(p["proposal_id"] not in ids, "Duplicate proposal ID")
        ids.add(p["proposal_id"])
        check_proposal(p, pages[p["id"], p["page"]], trial)
        proposals[p["id"]].append(p)
    require((len(ids), len(records)) == (info["proposals"], info["documents"]), "Count mismatch")
    for record in records:
        record_schema.validate(record)
        doc = record["id"]
        require(record["fileurl"] == url(doc), "Source mismatch")
        source = [pages[doc, i+1] for i in range(int(docs[doc]["pages"]))]
        # Replay the cheap rules to detect missing candidates or changed rankings.
        replay = extract(doc, source, exclude_po_box=postal, trial=trial)
        require(replay == (record, proposals[doc]), f"Rule replay differs for {doc}")

    if args.predictions_only:
        print(f"Validated {len(records)} records, {len(pages)} pages and {len(ids)} proposals")
        return
    report = target / "scoring"
    metrics = json.loads((report / "metrics.json").read_bytes())
    schema("metrics").validate(metrics)
    require(metrics["version"] == info["version"], "Score version mismatch")
    require(metrics["prediction_sha256"] == info["sha256"], "Scores refer to different outputs")
    require(metrics["scored"] == len(docs), "Scored document count")
    disagreements = list(read_lines(report / "disagreements.jsonl"))
    require([d["id"] for d in disagreements] == list(docs), "Missing or unexpected score IDs")
    error_schema = schema("disagreements")
    reasons = Counter()
    for doc in disagreements:
        error_schema.validate(doc)
        for error in doc["disagreements"]:
            p = selected.get((doc["id"], error["field"]), {})
            for key in ("proposal_id", "page", "box"):
                require(error[key] == p.get(key), "Disagreement points to wrong proposal")
            require(error["prediction"] == p.get("value"), "Disagreement value mismatch")
            reasons[error["reason"]] += 1
    require(dict(reasons) == metrics["diagnostic_counts"], "Error summary mismatch")
    print(f"Validated {len(records)} PDFs, {len(pages)} pages, {len(ids)} proposals, "
          f"{len(selected)} selected, {len(disagreements)} scored documents")


if __name__ == "__main__":
    main()
