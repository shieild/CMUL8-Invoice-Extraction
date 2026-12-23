"""One fixed, keyword-based baseline. No reference data is read here."""
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from itertools import groupby
import re
import time

from .common import DEV, FIELDS, RUN, VERSION, digest, read_lines, save_json, save_lines, url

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


def spans(words):
    """Locate keyword phrases and plausible values, keeping their OCR word offsets."""
    keys = defaultdict(list)
    candidates = defaultdict(list)
    for _, line in groupby(enumerate(words), key=lambda pair: pair[1]["line"]):
        items = list(line)
        text = " ".join(w["text"] for i, w in items)
        tokens = list(re.finditer(r"\S+", text))
        for field, pattern in KEYS.items():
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
    return keys, candidates


def propose(page):
    """Link values on the right or just below a keyword. Keep each occurrence once."""
    words = page.get("words", [])
    keys, candidates = spans(words)
    width, height = page.get("width"), page.get("height")
    found = {}
    for field, anchors in keys.items():
        kind = "date" if field == "invoice_date" else "amount" if field in (
            "amount_due", "total_amount") else "id"
        for a, b, keyword in anchors:
            left, top, right, bottom = union(words[a:b])
            for i, end, raw in candidates[kind]:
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
                    "distance": round(distance, 6), "version": VERSION, "selected": False,
                }
    return list(found.values())


def rank(proposal):
    return proposal["page"], proposal["distance"], proposal["word_span"]


def extract(doc, pages):
    proposals = [p for page in pages for p in propose(page)]
    fields = dict.fromkeys(FIELDS)
    for field in FIELDS:
        options = [p for p in proposals if p["field"] == field]
        if options:
            best = min(options, key=rank)
            best["selected"] = True
            fields[field] = best["value"]
    return {"id": doc, "filename": f"{doc}.pdf", "fileurl": url(doc), "fields": fields}, proposals


def main():
    start = time.perf_counter()
    records, proposals = [], []
    groups = groupby(read_lines(RUN / "ocr.jsonl"), key=lambda row: row["id"])
    for expected, (doc, group) in zip(DEV, groups, strict=True):
        pages = list(group)
        if doc != expected or [p["page"] for p in pages] != list(range(1, int(DEV[doc]["pages"])+1)):
            raise ValueError("Missing or unexpected development pages")
        record, candidates = extract(doc, pages)
        records.append(record)
        proposals.extend(candidates)
    save_lines(RUN / "extractions.jsonl", records)
    save_lines(RUN / "proposals.jsonl", proposals)
    save_json(RUN / "predictions.json", {
        "version": VERSION, "documents": len(records), "proposals": len(proposals),
        "extraction_seconds": round(time.perf_counter()-start, 3),
        "sha256": {n: digest(RUN / n) for n in ("extractions.jsonl", "proposals.jsonl")},
    })
    print(f"Saved {len(records)} records and {len(proposals)} proposals")


if __name__ == "__main__":
    main()
