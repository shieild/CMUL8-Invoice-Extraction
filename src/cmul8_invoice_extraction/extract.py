"""Keyword baseline and optional development experiments. No reference data."""
import argparse
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from itertools import groupby
import re
import time

from .common import (FIELDS, POSTAL_VERSION, VERSION, add_variant_args, digest, documents, variant,
                     ocr_dir, prediction_dir, read_lines, save_json, save_lines, url, version_for)

KEYS = {
    "invoice_number": r"\b(?:invoice|inv)\.?\s*(?:number|no\.?|#|num)?\b",
    "purchase_order": r"\b(?:purchase\s+order|p\.?\s*o\b\.?|order\s+(?:no|number))",
    "invoice_date": r"\b(?:invoice\s+)?date\b",
    "total_amount": r"\b(?:grand\s+total|invoice\s+total|total\s+(?:invoice|amount)|total)\b(?!\s+due)",
    "amount_due": r"\b(?:amount\s+due|total\s+due|balance(?:\s+due)?|amt\.?\s+due)\b",
}
MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
DATE = re.compile(
    rf"(?:\d{{1,2}}[./-]\d{{1,2}}[./-](?:\d{{2}}|\d{{4}})|\d{{1,2}}[ -]{MONTH}[ -]\d{{2,4}}|"
    rf"{MONTH}\s+\d{{1,2}},?\s+\d{{2,4}})", re.I)
MONEY = re.compile(r"\$?(?:\d{1,3}(?:,\d{3})+|\d*)\.\d{2}")
IDENTIFIER = re.compile(r"(?=.*\d)[a-zA-Z0-9][a-zA-Z0-9/-]{2,}")
POSTAL_BOX = re.compile(
    r"\b(?:p[.\s]*[o0]|post\s+office)[\s.,:-]*(?:b[o0]x|bax|bok)(?=\W|\d|$)"
    r"(?:[\s.,:#-]*(?:no\.?\s*)?\d[\w/-]*)?", re.I)


def normalize(field, raw):
    """Normalize identically for scoring OCR and hand-entered values."""
    text = raw.strip().upper()
    if field in ("total_amount", "amount_due"):
        clean = re.sub(r"[$,\s]", "", text)
        if re.fullmatch(r"-?\d*\.?\d+", clean):
            return f"{Decimal(clean):.2f}"
    if field == "invoice_date":
        clean = " ".join(re.sub(r"[,./-]", " ", text).split())
        for fmt in ("%m %d %y", "%m %d %Y", "%Y %m %d", "%d %b %y", "%d %b %Y",
                    "%d %B %Y", "%b %d %Y", "%B %d %Y"):
            try:
                return datetime.strptime(clean, fmt).date().isoformat()
            except ValueError:
                continue
    if field in ("invoice_number", "purchase_order"):
        return re.sub(r"\s+", "", text).lstrip("#")
    return text


def union(words):
    boxes = [w["box"] for w in words]
    return [min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes)]


def spans(words, *, exclude_po_box=False, patterns=KEYS):
    """Locate keyword phrases and plausible values, keeping their OCR word offsets."""
    keys = defaultdict(list)
    candidates = defaultdict(list)
    postal_words = set()
    for _, line in groupby(enumerate(words), key=lambda pair: pair[1]["line"]):
        items = list(line)
        text = " ".join(w["text"] for i, w in items)
        tokens = list(re.finditer(r"\S+", text))
        if exclude_po_box:
            # Mark just the address phrase. A valid PO can share this line.
            for address in POSTAL_BOX.finditer(text):
                postal_words.update(i for (i, _), t in zip(items, tokens)
                                    if t.start() < address.end() and t.end() > address.start())
        for field, pattern in patterns.items():
            for match in re.finditer(pattern, text, re.I):
                if field == "invoice_date" and re.search(r"\bdue\s+$", text[:match.start()], re.I):
                    continue
                indices = [i for (i, _), t in zip(items, tokens)
                           if t.start() < match.end() and t.end() > match.start()]
                keys[field].append((indices[0], indices[-1]+1, match.group()))
        for i, word in items:
            token = word["text"].strip(" |:;_#")
            if IDENTIFIER.fullmatch(token) and not DATE.fullmatch(token):
                candidates["id"].append((i, i+1, token))
            if MONEY.fullmatch(token):
                candidates["amount"].append((i, i+1, token))
            for end in (i+1, i+3):
                if end <= items[-1][0]+1:
                    raw = " ".join(w["text"] for w in words[i:end]).strip(" |:;_")
                    if DATE.fullmatch(raw):
                        candidates["date"].append((i, end, raw))
    return keys, candidates, postal_words


def propose(page, *, exclude_po_box=False):
    """Link values on the right or just below a keyword. Keep each occurrence once."""
    words = page.get("words", [])
    keys, candidates, postal_words = spans(words, exclude_po_box=exclude_po_box)
    width, height = page.get("width"), page.get("height")
    found = {}
    for field, anchors in keys.items():
        kind = "date" if field == "invoice_date" else "amount" if field in (
            "amount_due", "total_amount") else "id"
        for a, b, keyword in anchors:
            if field == "purchase_order" and a in postal_words:
                continue
            left, top, right, bottom = union(words[a:b])
            for i, end, raw in candidates[kind]:
                # A different nearby label must not reuse a mailbox number.
                if field == "purchase_order" and i in postal_words:
                    continue
                box = union(words[i:end])
                x, y, x2, y2 = box
                if words[i]["line"] == words[a]["line"] and b <= i < b+6:
                    distance = i-b
                    rule = "right"
                elif 0 <= y-bottom <= 0.045*height and abs(x-left) <= 0.13*width:
                    distance = 6 + (y-bottom)/height + abs(x-left)/width
                    rule = "below"
                else:
                    continue
                key = (field, i, end)
                if key in found and found[key]["distance"] <= distance:
                    continue
                doc, number = page["id"], page["page"]
                found[key] = {
                    "proposal_id": f"{doc}-p{number}-{field}-{i}-{end}",
                    "id": doc, "field": field, "value": normalize(field, raw),
                    "raw": raw, "page": number, "box": box, "width": width, "height": height,
                    "word_span": [i, end], "keyword": keyword, "rule": rule,
                    "distance": round(distance, 6),
                    "version": POSTAL_VERSION if exclude_po_box else VERSION, "selected": False,
                }
    return list(found.values())


def rank(proposal):
    return proposal["page"], proposal["distance"], proposal["word_span"]


def extract(doc, pages, *, exclude_po_box=False, trial=None):
    if trial:
        from .improvements import trial_proposals
        proposals = trial_proposals(pages, trial)
    else:
        proposals = [p for page in pages for p in propose(page, exclude_po_box=exclude_po_box)]
    fields = dict.fromkeys(FIELDS)
    for field in FIELDS:
        options = [p for p in proposals if p["field"] == field]
        if options:
            best = min(options, key=rank)
            best["selected"] = True
            fields[field] = best["value"]
    return {"id": doc, "filename": f"{doc}.pdf", "fileurl": url(doc), "fields": fields}, proposals


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_variant_args(parser)
    args = parser.parse_args()
    postal, trial, test = variant(args)
    docs = documents(test)
    target = prediction_dir(postal, trial, test)
    source = ocr_dir(trial, test)
    target.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    records, proposals = [], []
    groups = groupby(read_lines(source / "ocr.jsonl"), key=lambda row: row["id"])
    for expected, (doc, group) in zip(docs, groups, strict=True):
        pages = list(group)
        if doc != expected or [p["page"] for p in pages] != list(range(1, int(docs[doc]["pages"])+1)):
            raise ValueError("Missing or unexpected manifest pages")
        record, candidates = extract(doc, pages, exclude_po_box=postal, trial=trial)
        records.append(record)
        proposals.extend(candidates)
    save_lines(target / "extractions.jsonl", records)
    save_lines(target / "proposals.jsonl", proposals)
    save_json(target / "predictions.json", {
        "version": version_for(postal, trial),
        "documents": len(records), "proposals": len(proposals),
        **({"ocr_sha256": digest(source / "ocr.jsonl")} if postal or trial else {}),
        "extraction_seconds": round(time.perf_counter()-start, 3),
        "sha256": {n: digest(target / n) for n in ("extractions.jsonl", "proposals.jsonl")},
    })
    print(f"Saved {len(records)} records and {len(proposals)} proposals")


if __name__ == "__main__":
    main()
