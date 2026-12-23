# %% 1. Explore saved OCR. This does not load the engine, PDFs or references.
from collections import Counter
from itertools import groupby

from cmul8_invoice_extraction.common import DEV, RUN, read_lines

pages = list(read_lines(RUN / "ocr.jsonl"))
expected = [(d, n+1) for d in DEV for n in range(int(DEV[d]["pages"]))]
assert [(p["id"], p["page"]) for p in pages] == expected
print(len(DEV), "development PDFs and", len(pages), "pages")
print("Failed pages", sum(bool(p["error"]) for p in pages))
print("Empty pages", sum(not p.get("words") for p in pages))
print("Word count", sum(len(p.get("words", [])) for p in pages))


# %% 2. Reconstruct lines using Tesseract's block, paragraph and line numbers.
# Compare these lines with the supplied development boxes in explore_dataset.py.
sample = next(p for p in pages if p["id"] == "ffcy0002" and p["page"] == 1)
print(sample["width"], sample["height"], "pixels")
for line, items in groupby(sample["words"], key=lambda word: word["line"]):
    print(line, " ".join(word["text"] for word in items))


# %% 3. How much does the baseline propose? A proposal is one possible answer.
proposals = list(read_lines(RUN / "proposals.jsonl"))
records = list(read_lines(RUN / "extractions.jsonl"))
assert all(p["id"] in DEV for p in proposals)
assert [r["id"] for r in records] == list(DEV)
selected = [p for p in proposals if p["selected"]]
print("All candidates", len(proposals), "Chosen", len(selected))
print("Choices by field", Counter(p["field"] for p in selected))
print("Choices by page", Counter(p["page"] for p in selected))
print("Documents without a chosen answer", sum(not any(r["fields"].values()) for r in records))


# %% 4. Trace a purchase order proposal back to its original OCR words.
# The nearby BOX token explains why an address can be mistaken for an order.
example = next(p for p in selected if p["id"] == sample["id"] and p["field"] == "purchase_order")
start, end = example["word_span"]
print("Keyword", example["keyword"], "value", example["value"], "box", example["box"])
print("Nearby text", " ".join(w["text"] for w in sample["words"][max(0, start-4):end+1]))
print("Evidence", sample["words"][start:end])
