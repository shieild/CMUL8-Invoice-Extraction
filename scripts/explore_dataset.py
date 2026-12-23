# %% 1. Set up the exploration
"""Explore INV-CDIP in order with Run Cell, or run this file as a script.

Only the frozen CSVs are used for test statistics. All examples, images and
annotation values come from development documents. Nothing is written to disk.
"""

import csv
import json
from collections import Counter
from decimal import Decimal
from hashlib import sha256
from itertools import combinations
from pathlib import Path

from PIL import Image, ImageDraw

# Interactive cells usually start in the project root or the scripts folder.
folder = Path(__file__).resolve().parent if "__file__" in globals() else Path.cwd()
root = folder.parent if folder.name == "scripts" else folder
data = root / "data" / "inv-cdip"


def frozen_csv(name, expected_hash):
    """Stop before opening labels if a file differs from commit 70f5ad4."""
    raw = (root / "splits" / name).read_bytes()
    if sha256(raw).hexdigest() != expected_hash:
        raise ValueError(f"{name} has changed since the split was frozen")
    return list(csv.DictReader(raw.decode("ascii").splitlines()))


rows = frozen_csv(
    "manifest.csv", "0c679e408e4a6b3f776eb64ea143fb1de6cb61b65de3297e5ef50a24ab815c35"
)
pairs = frozen_csv(
    "similar_pairs.csv", "19b26aaa67f27951e80cbed74326873422e7de52b404bba757582993bef701d5"
)
dev = {row["document_id"]: row for row in rows if row["split"] == "development"}
if len(dev) != 200:
    raise ValueError("Expected 200 development invoices")


# %% 2. How many documents and pages do we have?
# A document stays in one split even when its PDF has several pages.
# The official annotations cover page one only.
for split in ("development", "test"):
    subset = [row for row in rows if row["split"] == split]
    pages = [int(row["pages"]) for row in subset]
    print(split, len(subset), "PDFs,", sum(n > 1 for n in pages), "multi-page,",
          sum(pages), "pages,", sum(pages) - len(subset), "additional pages")
    print("Pages per PDF -> PDF count", dict(sorted(Counter(pages).items())))


# %% 3. Summarize the frozen visual links without changing the groups
# A pair can pass several checks. The counts below overlap.
groups = Counter(row["group_id"] for row in rows)
print(len(groups), "groups,", sum(n == 1 for n in groups.values()), "singletons,",
      max(groups.values()), "in the largest group")
print(len(pairs), "similar pairs in the frozen CSV")
print("Similar overall appearance", sum(int(p["phash_distance"]) <= 10 for p in pairs))
print("Similar layout", sum(float(p["layout_correlation"]) >= 0.75 for p in pairs))
print("Matching image details", sum(int(p["patch_matches"]) >= 20 for p in pairs))
crossings = sum((p["id_a"] in dev) != (p["id_b"] in dev) for p in pairs)
print("Recorded pairs crossing splits", crossings)


# %% 4. Inspect one development annotation and check the coordinates
# Start from the development allowlist. Never loop over the whole JSON folder.
annotations = {}
for doc in dev:
    path = data / "annotation" / f"{doc}.json"
    annotations[doc] = json.loads(path.read_text(encoding="utf-8"))

# key.tag is the printed caption. value.label names the field and value.tag
# stores the answer as text, preserving leading zeros. Each bbox is in pixels.
print(json.dumps(annotations["ffcy0002"]["Fields"][0], indent=2))

size_differences = Counter()
missing_keys = Counter()
bad_boxes = Counter()
for doc, annotation in annotations.items():
    # image_dims is itself a string containing [height, width, channels].
    height, width, channels = json.loads(annotation["image_dims"])
    with Image.open(data / "first_page" / f"{doc}.png") as image:
        size_differences[image.width - width, image.height - height] += 1
    for field in annotation["Fields"]:
        if field["key"]["tag"] is None:
            missing_keys[field["value"]["label"]] += 1
        for part in ("key", "value"):
            box = field[part].get("bbox")
            if box is None and part == "key" and field["key"]["tag"] is None:
                continue
            if not box or not (0 <= box["xmin"] < box["xmax"] <= width
                               and 0 <= box["ymin"] < box["ymax"] <= height):
                bad_boxes[part] += 1
print("PNG minus annotation size (width, height) in pixels", dict(size_differences))
print("Null printed keys", sum(missing_keys.values()), dict(missing_keys))
print("Missing or invalid required boxes", sum(bad_boxes.values()))


# %% 5. Count each field once per invoice, even if it occurs twice
# Keep a list of values for each label so repeated entries are never overwritten.
by_document = {}
coverage = Counter()
entries = Counter()
for doc, annotation in annotations.items():
    values = {}
    for field in annotation["Fields"]:
        value = field["value"]
        if value["tag"].strip():
            label = value["label"]
            values.setdefault(label, []).append(value["tag"])
            entries[label] += 1
    by_document[doc] = values
    coverage.update(values.keys())

print(f"{'Field':<21} {'Entries':>7} {'PDFs':>5} {'Missing':>8} {'Coverage':>9} {'Groups':>7}")
for label, count in coverage.most_common():
    group_ids = {dev[d]["group_id"] for d, values in by_document.items() if label in values}
    print(f"{label:<21} {entries[label]:7} {count:5} {len(dev) - count:8} "
          f"{count / len(dev):9.1%} {len(group_ids):7}")
print("Repeated entries by field", dict(entries - coverage))


# %% 6. Which five fields have the most development examples?
# An absent annotation does not prove the field is absent from the PDF.
recommended = [label for label, count in coverage.most_common(5)]
print("Suggested by coverage", recommended)
selected_count = sum(coverage[label] for label in recommended)
print(f"{selected_count} of {coverage.total()} annotated document-field combinations "
      f"({selected_count / coverage.total():.1%})")
per_invoice = Counter(len(set(recommended).intersection(v)) for v in by_document.values())
for n in range(6):
    print(f"{n} of 5 fields present in {per_invoice[n]} development invoices")

# A different question is which five fields most often appear together.
# This can favor a rarer field, so we recommend by individual coverage above.
def complete_invoices(labels):
    return sum(set(labels).issubset(values) for values in by_document.values())


most_together = max(combinations(coverage, 5), key=complete_invoices)
print("Most common complete set", most_together, complete_invoices(most_together), "PDFs")


# %% 7. Is the invoice total always the amount still due?
# Compare only the two annotated amounts. Keep the original strings unchanged.
def money(text):
    return Decimal(text.strip().replace("$", "").replace(",", "").replace(" ", ""))


total_ids = {d for d, values in by_document.items() if "total_amount" in values}
due_ids = {d for d, values in by_document.items() if "amount_due" in values}
both = total_ids & due_ids
print("Total only", len(total_ids - due_ids), "Due only", len(due_ids - total_ids))
print("Both", len(both), "Neither", len(set(dev) - total_ids - due_ids))
equal = 0
for doc in both:
    # Unpack exactly one value per amount. Stop if the data is ambiguous.
    total, = by_document[doc]["total_amount"]
    due, = by_document[doc]["amount_due"]
    if money(total) == money(due):
        equal += 1
print("Numerically equal", equal, "Different", len(both) - equal)


# %% 8. Prepare five development examples from different visual groups
# In an interactive Python window the last line of each example cell shows
# the image. A terminal run prints the same fields and their coordinates.
examples = ["ffcy0002", "lzfw0051", "fxxp0137", "hgcf0145", "mkhn0043"]
if len({dev[doc]["group_id"] for doc in examples}) != 5:
    raise ValueError("Choose five distinct development groups")


def annotated_page(doc):
    """Draw the supplied key (blue) and answer (orange) on an in-memory copy."""
    annotation = annotations[doc]  # Only development IDs exist in this dictionary.
    height, width, _ = json.loads(annotation["image_dims"])
    with Image.open(data / "first_page" / f"{doc}.png") as image:
        page = image.convert("RGB")
    draw = ImageDraw.Draw(page)
    print(f"\n{doc}    Page 1 of {dev[doc]['pages']}    Blue = key, orange = value")
    for field in annotation["Fields"]:
        value = field["value"]
        print(value["label"], repr(value["tag"]), value["bbox"])
        for part, color in (("key", "#065ad8"), ("value", "#e66000")):
            box = field[part].get("bbox")
            if box:
                # x grows rightwards and y grows downwards from the top left.
                draw.rectangle(
                    (box["xmin"] * page.width / width, box["ymin"] * page.height / height,
                     box["xmax"] * page.width / width, box["ymax"] * page.height / height),
                    outline=color, width=max(3, page.width // 400),
                )
    page.thumbnail((1000, 1350))
    return page


# %% 9. Invoice number and purchase order on the first page of a three-page PDF
annotated_page(examples[0])

# %% 10. Invoice total and amount due have separate boxes
annotated_page(examples[1])

# %% 11. A tax value can have a box even when the printed key is null
annotated_page(examples[2])

# %% 12. Leading zeros in the invoice number are part of the annotation
annotated_page(examples[3])

# %% 13. Invoice date and due date are different fields
annotated_page(examples[4])
