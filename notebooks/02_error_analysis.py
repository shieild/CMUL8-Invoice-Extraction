# %% 1. Read saved development scores and reference comparisons.
import json
from collections import Counter

from cmul8_invoice_extraction.common import DEV, RUN, read_lines

folder = RUN / "scoring"
scores = json.loads((folder / "metrics.json").read_bytes())
rows = list(read_lines(folder / "disagreements.jsonl"))
assert [row["id"] for row in rows] == list(DEV)
errors = [(r["id"], e) for r in rows for e in r["disagreements"]]
print(len(errors), "document-field disagreements in", len({d for d, e in errors}), "PDFs")
print(Counter(e["reason"] for d, e in errors))


# %% 2. Compare correct text alone with correct text, page and box together.
for field, metrics in scores["per_field"].items():
    print(field)
    for name, result in metrics.items():
        print(f"  {name}  precision {result['precision']:.1%}  recall {result['recall']:.1%}"
              f"  F1 {result['f1']:.1%}")
print("Overall", scores["micro"])


# %% 3. Look at real failures. The diagnostic categories are clues, not proof.
for doc, field in [("ffcy0002", "invoice_number"), ("fklk0189", "total_amount"),
                   ("ffyb0108", "invoice_date"), ("fflw0037", "invoice_number")]:
    error = next(e for d, e in errors if d == doc and e["field"] == field)
    print(doc, field, error["reason"])
    print("OCR inside the reference box", error["ocr_at_reference"])
    print("Reference", error["references"])
    print("Prediction", error["prediction"], "page", error["page"], "box", error["box"])
    print("Box overlap for the matched value", error["matched_value_iou"])


# %% 4. Compare scan groups. A linked group is only a rough layout proxy.
for group, summary in scores["breakdown"].items():
    print(group, summary["documents"], "documents", summary["value"]["f1"],
          "value F1,", summary["joint"]["f1"], "joint F1")
