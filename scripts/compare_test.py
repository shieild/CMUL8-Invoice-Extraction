"""Summarize the two committed test runs without opening a PDF or reference file."""
import csv
import io
import json

from cmul8_invoice_extraction.common import FIELDS, ROOT, TEST, digest, read_lines

folder = ROOT / "artifacts/test"
proof = json.loads((folder / "provenance.json").read_bytes())
for name, expected in proof["files"].items():
    if digest(folder / name) != expected:
        raise ValueError(f"Prediction snapshot differs for {name}")


def read_run(method):
    path = folder / method
    report = path / "scoring"
    scores = json.loads((report / "metrics.json").read_bytes())
    if scores["split"] != "test" or scores["scored"] != len(TEST):
        raise ValueError("Wrong evaluation partition")
    for name, fingerprint in scores["prediction_sha256"].items():
        if digest(path / name) != fingerprint:
            raise ValueError("Scores refer to different predictions")
    # Count gains and losses from the frozen scorer's classifications.
    # Only selections can earn credit. An extra reference can remain unmatched.
    errors = list(read_lines(report / "disagreements.jsonl"))
    if [d["id"] for d in errors] != list(TEST):
        raise ValueError("Unexpected disagreement IDs")
    reasons = {(d["id"], e["field"]): e["reason"] for d in errors for e in d["disagreements"]}
    selected = {(p["id"], p["field"]) for p in read_lines(path / "proposals.jsonl") if p["selected"]}
    joint = {k for k in selected if reasons.get(k) in (None, "extra_reference")}
    value = joint | {k for k in selected if reasons.get(k) in ("low_iou", "wrong_page")}
    print(method, "documents without disagreements", sum(not d["disagreements"] for d in errors))
    return scores, {"joint": joint, "value": value}


baseline, final = map(read_run, ("baseline", "final"))
output = io.StringIO()
writer = csv.writer(output, lineterminator="\n")
keys = ["correct", "incorrect", "missed", "precision", "recall", "f1"]
writer.writerow(["field", "measure", "references",
                 *(f"{m}_{k}" for m in ("baseline", "final") for k in keys),
                 "gained", "lost", "f1_delta_percentage_points"])
for field in ("micro", *FIELDS):
    for mode in ("value", "joint"):
        hits, metrics = [], []
        for scores, matched in (baseline, final):
            subset = {k for k in matched[mode] if field == "micro" or k[1] == field}
            result = (scores["micro"] if field == "micro" else scores["per_field"][field])[mode]
            if len(subset) != result["correct"]:
                raise ValueError("Paired matches differ from saved counts")
            hits.append(subset)
            metrics.append(result)
        counts = {m["correct"] + m["missed"] for m in metrics}
        if len(counts) != 1:
            raise ValueError("Reference totals differ")
        writer.writerow([field, mode, counts.pop(), *(m[k] for m in metrics for k in keys),
                         len(hits[1]-hits[0]), len(hits[0]-hits[1]),
                         round(100*(metrics[1]["f1"]-metrics[0]["f1"]), 4)])

target = ROOT / "reports/test_comparison.csv"
if not target.exists():
    with target.open("x", encoding="utf8", newline="") as stream:
        stream.write(output.getvalue())
if target.read_text(encoding="utf8") != output.getvalue():
    raise ValueError("Saved comparison differs")
print("Verified comparison for all five fields")
