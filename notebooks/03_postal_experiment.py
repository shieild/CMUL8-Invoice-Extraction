# %% 1. Compare the same development pages, scoring policy and OCR.
import csv
import json
from collections import Counter

from cmul8_invoice_extraction.common import DEV, FIELDS, ROOT, RUN, prediction_dir, read_lines
from cmul8_invoice_extraction.score import load_predictions

FIELD = "purchase_order"
trial = prediction_dir(True)
base_run, _, before, old = load_predictions(False)
trial_run, _, after, new = load_predictions(True)
assert base_run["ocr_sha256"] == trial_run["ocr_sha256"]
for original, revised in zip(before, after, strict=True):
    for name in FIELDS:
        if name != FIELD:
            assert original["fields"][name] == revised["fields"][name]


# %% 2. Compare same-field precision, recall and F1, then overall scores.
def metrics(path):
    return json.loads((path / "scoring/metrics.json").read_bytes())


baseline, experiment = metrics(RUN), metrics(trial)
assert baseline["iou_threshold"] == experiment["iou_threshold"] == 0.5
for name in FIELDS:
    if name != FIELD:
        assert baseline["per_field"][name] == experiment["per_field"][name]
for data in (baseline, experiment):
    print(data["version"])
    for mode in ("value", "joint"):
        score = data["per_field"][FIELD][mode]
        print(mode, score, "overall F1", data["micro"][mode]["f1"])


# %% 3. Separate newly correct values from wrong answers replaced by blanks.
def outcomes(path, selected):
    result = {}
    for row in read_lines(path / "scoring/disagreements.jsonl"):
        doc = row["id"]
        errors = [e for e in row["disagreements"] if e["field"] == FIELD]
        if (doc, FIELD) not in selected:
            result[doc] = "blank"
        elif not errors:
            result[doc] = "joint"
        elif errors[0]["reason"] in ("wrong_page", "low_iou"):
            result[doc] = "value_only"
        else:
            result[doc] = "wrong"
    assert set(result) == set(DEV)
    return result


previous, current = outcomes(RUN, old), outcomes(trial, new)
changes = Counter()
details = []
for doc in DEV:
    a, b = old.get((doc, FIELD), {}), new.get((doc, FIELD), {})
    if a.get("proposal_id") != b.get("proposal_id"):
        changes[previous[doc], current[doc]] += 1
        details.append([doc, a.get("proposal_id", ""), a.get("value", ""), previous[doc],
                        b.get("proposal_id", ""), b.get("value", ""), current[doc]])
        print(doc, a.get("value"), "->", b.get("value"), previous[doc], "->", current[doc])
print("Changed selections", sum(changes.values()), changes)
with (ROOT / "reports/postal_changes.csv").open(encoding="utf8", newline="") as stream:
    reader = csv.reader(stream)
    next(reader)
    assert list(reader) == details, "Saved comparison differs from this run"


# %% 4. A nearby BOX is only a diagnostic. The rule checks the actual phrase.
pages = {(p["id"], p["page"]): p["words"] for p in read_lines(RUN / "ocr.jsonl")}
for selections in (old, new):
    nearby = 0
    for (doc, field), p in selections.items():
        if field == FIELD:
            start, end = p["word_span"]
            words = pages[doc, p["page"]][max(0, start-4):end+1]
            nearby += "BOX" in " ".join(w["text"] for w in words).upper()
    print("Selections with BOX nearby", nearby)
