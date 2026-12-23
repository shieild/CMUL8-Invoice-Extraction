# %% 1. Measure recognition separately from selection on the development set.
import csv
import json
from cmul8_invoice_extraction.common import (
    DEV, FEATURES, ROOT, RUN, TRIALS, CLEAN_OCR, prediction_dir, read_lines,
)
from cmul8_invoice_extraction.score import references, words_inside, normalize


def readable(folder):
    matched = set()
    count = 0
    for page in read_lines(folder / "ocr.jsonl"):
        if page["page"] != 1:
            continue
        for field, refs in references(page["id"], page).items():
            for index, ref in enumerate(refs):
                count += 1
                text = words_inside(page["words"], ref["box"])
                if normalize(field, text) == ref["value"]:
                    matched.add((page["id"], field, index))
    assert count == 664
    return matched


before, after = readable(RUN), readable(CLEAN_OCR)
print("OCR matches at reference boxes, original / cleaned / gained / lost",
      len(before), len(after), len(after-before), len(before-after))


# %% 2. Compare individual successes, including regressions hidden by averages.
def successes(folder):
    errors = {(d["id"], e["field"]): e["reason"]
              for d in read_lines(folder / "scoring/disagreements.jsonl")
              for e in d["disagreements"]}
    selected = {(p["id"], p["field"]) for p in read_lines(folder / "proposals.jsonl")
                if p["selected"]}
    assert all(doc in DEV for doc, field in selected)
    # One document has two dates. Matching one can still leave an extra reference.
    joint = {k for k in selected if errors.get(k) in (None, "extra_reference")}
    value = joint | {k for k in selected if errors.get(k) in ("wrong_page", "low_iou")}
    return {"value": value, "joint": joint}


folders = {"baseline": RUN, "postal": prediction_dir(True),
           **{name: TRIALS / name for name in FEATURES}}
control = successes(folders["postal"])
rows = []
for name, folder in folders.items():
    scores = json.loads((folder / "scoring/metrics.json").read_bytes())
    assert scores["scored"] == len(DEV) and scores["iou_threshold"] == 0.5
    row = {"trial": name}
    for mode, hits in successes(folder).items():
        metrics = scores["micro"][mode]
        assert len(hits) == metrics["correct"]
        row.update({mode+"_"+key: value for key, value in metrics.items()})
        row[mode+"_gained_vs_postal"] = len(hits-control[mode])
        row[mode+"_lost_vs_postal"] = len(control[mode]-hits)
    row.update(scores["diagnostic_counts"])
    rows.append(row)
    print(name, *(row[k] for k in ("value_f1", "joint_f1", "value_gained_vs_postal",
                                    "value_lost_vs_postal", "joint_gained_vs_postal",
                                    "joint_lost_vs_postal")))

# %% 3. Create the comparison once. Later runs check it without overwriting.
path = ROOT / "reports/improvements.csv"
columns = list(dict.fromkeys(key for row in rows for key in row))
if not path.exists():
    with path.open("x", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, restval=0, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
with path.open(encoding="utf8", newline="") as stream:
    assert list(csv.DictReader(stream)) == [
        {key: str(row.get(key, 0)) for key in columns} for row in rows
    ]
