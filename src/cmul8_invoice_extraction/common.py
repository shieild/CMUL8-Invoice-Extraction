"""Shared paths, frozen split allowlists and file formats."""
import csv
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/inv-cdip"
RUN = ROOT / os.getenv("CMUL8_RUN_DIR", "artifacts/development/baseline_v1")
TEST_ROOT = ROOT / os.getenv("CMUL8_TEST_DIR", "artifacts/test")
FINAL = "refined_200"
VERSION = "tesseract-rules-v1"
POSTAL_VERSION = "tesseract-rules-v1-no-po-box"
TRIALS = RUN.with_name(RUN.name + "_trials")
CLEAN_OCR = TRIALS / "clean_ocr"
CLEAN_VERSION = "tesseract-300-otsu-v1"
FEATURES = {
    "weight": {"weight"},
    "clean": {"clean"},
    "boxes": {"boxes"},
    "page": {"page"},
    "nearby": {"nearby"},
    "combined": {"weight", "clean", "boxes", "page", "nearby"},
    "combined_200": {"weight", "boxes", "page", "nearby"},
    "refined": {"weight", "clean", "boxes", "page", "nearby", "refine"},
    "refined_200": {"weight", "boxes", "page", "nearby", "refine"},
}
SPLIT_COMMIT = "70f5ad4c386235446ff071fc05b455c0b6046afd"
SPLIT_SHA = "0c679e408e4a6b3f776eb64ea143fb1de6cb61b65de3297e5ef50a24ab815c35"
SOURCE = "https://ucsf-idl-dataset.s3.us-east-1.amazonaws.com"
LABELS = {r["label"]: r["field"] for r in json.loads(
    (ROOT / "artifacts/chosen_fields.json").read_text(encoding="utf8")
)}
FIELDS = tuple(LABELS.values())


def add_variant_args(parser):
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--test", choices=("baseline", "final"), help="Run one frozen test method")
    group.add_argument("--exclude-po-box", action="store_true")
    group.add_argument("--trial", choices=FEATURES, help="Development trial on top of the postal filter")


def variant(args):
    trial = FINAL if args.test == "final" else args.trial
    return args.exclude_po_box, trial, bool(args.test)


def ocr_dir(trial, test=False):
    if test:
        return TEST_ROOT / "ocr"
    return CLEAN_OCR if trial and "clean" in FEATURES[trial] else RUN


def version_for(exclude_po_box, trial):
    if trial:
        return "rules-v2-" + trial
    return POSTAL_VERSION if exclude_po_box else VERSION


def prediction_dir(exclude_po_box, trial=None, test=False):
    """Keep each experiment's predictions separate from the saved baseline."""
    if test:
        if exclude_po_box or trial not in (None, FINAL):
            raise ValueError("Only the two frozen methods are available for testing")
        return TEST_ROOT / ("final" if trial else "baseline")
    if trial:
        return TRIALS / trial
    return RUN.with_name(RUN.name + "_no_po_box") if exclude_po_box else RUN


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _partitions():
    # Check the exact reviewed bytes before trusting any ID or path.
    manifest = ROOT / "splits/manifest.csv"
    if digest(manifest) != SPLIT_SHA:
        raise ValueError("The manifest differs from the frozen split")
    with manifest.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    dev = {r["document_id"]: r for r in rows if r["split"] == "development"}
    test = {r["document_id"] for r in rows if r["split"] == "test"}
    if len(rows) != 350 or len(dev) != 200 or len(test) != 150 or test.intersection(dev):
        raise ValueError("Invalid development/test partition")
    return dev, {r["document_id"]: r for r in rows if r["split"] == "test"}


DEV, TEST = _partitions()


def documents(test=False):
    return TEST if test else DEV


def development():
    return DEV


def url(doc):
    return f"{SOURCE}/{'/'.join(doc[:4])}/{doc}/{doc}.pdf"


def read_lines(path):
    with path.open(encoding="utf8") as stream:
        for line in stream:
            yield json.loads(line)


def save_lines(path, rows):
    with path.open("x", encoding="utf8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n")


def save_json(path, obj):
    with path.open("x", encoding="utf8", newline="\n") as stream:
        json.dump(obj, stream, indent=2, ensure_ascii=False, allow_nan=False)
        stream.write("\n")
