"""Render each development page and save English Tesseract words in reading order."""
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from importlib.metadata import version
from urllib.request import urlopen

import pymupdf
import tesserocr as tess
from PIL import Image

from .common import (DATA, DEV, ROOT, RUN, SPLIT_COMMIT, SPLIT_SHA, VERSION,
                     digest, save_json, save_lines)

MODEL = ROOT / "data/tessdata/eng.traineddata"
REV = "87416418657359cb625c412a48b6e1d6d41c29bd"
MODEL_SHA = "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2"
DPI = 200
WORKERS = 6


def setup():
    MODEL.parent.mkdir(parents=True, exist_ok=True)
    if not MODEL.exists():
        address = f"https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/{REV}/{MODEL.name}"
        with urlopen(address, timeout=90) as response:
            temp = MODEL.with_suffix(".part")
            temp.write_bytes(response.read())
        if digest(temp) != MODEL_SHA:
            raise ValueError("English model download failed verification")
        temp.replace(MODEL)
    if digest(MODEL) != MODEL_SHA:
        raise ValueError("Unexpected Tesseract English model")


def recognize(api, page):
    pix = page.get_pixmap(dpi=DPI, colorspace=pymupdf.csGRAY, alpha=False)
    api.SetImage(Image.frombytes("L", (pix.width, pix.height), pix.samples))
    api.SetSourceResolution(DPI)
    words = []
    for row in api.GetTSVText(0).splitlines():
        parts = row.split("\t", 11)
        if parts[0] != "5" or not parts[11].strip():
            continue
        x, y, w, h = map(int, parts[6:10])
        if w > 0 and h > 0:
            words.append({"text": parts[11].strip(), "line": ".".join(parts[2:5]),
                          "box": [x, y, x+w, y+h], "confidence": round(float(parts[10]), 2)})
    return {"width": pix.width, "height": pix.height, "words": words}


def process(doc):
    row = DEV[doc]
    path = DATA / "pdf" / f"{doc}.pdf"
    pages = [{"id": doc, "page": i+1, "error": None} for i in range(int(row["pages"]))]
    try:
        if digest(path) != row["pdf_sha256"]:
            raise ValueError("PDF checksum mismatch")
        with pymupdf.open(path) as source, tess.PyTessBaseAPI(
            path=str(MODEL.parent), lang="eng", psm=tess.PSM.AUTO, oem=tess.OEM.LSTM_ONLY
        ) as api:
            if len(source) != len(pages):
                raise ValueError("Page count mismatch")
            for i, output in enumerate(pages):
                try:
                    output.update(recognize(api, source[i]))
                except Exception as exc:
                    output["error"] = f"{type(exc).__name__}: {exc}"
    except Exception as exc:
        for output in pages:
            if "words" not in output:
                output["error"] = f"{type(exc).__name__}: {exc}"
    return pages


def main():
    os.environ["OMP_THREAD_LIMIT"] = "1"
    setup()
    RUN.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    started = datetime.now(timezone.utc).isoformat()
    errors = []

    def results():
        with ProcessPoolExecutor(max_workers=WORKERS) as pool:
            for n, pages in enumerate(pool.map(process, DEV), 1):
                errors.extend(p for p in pages if p["error"])
                yield from pages
                if n % 20 == 0:
                    print(f"{n} documents, {len(errors)} page errors", flush=True)

    save_lines(RUN / "ocr.jsonl", results())
    save_lines(RUN / "errors.jsonl", errors)
    failed = len({p["id"] for p in errors})
    save_json(RUN / "run.json", {
        "version": VERSION, "split": "development", "manifest_sha256": SPLIT_SHA,
        "manifest_commit": SPLIT_COMMIT, "started_utc": started, "dpi": DPI,
        "tesseract": tess.tesseract_version().splitlines()[0], "language": "eng",
        "model_commit": REV, "model_sha256": MODEL_SHA, "psm": 3, "oem": 1,
        "python": sys.version.split()[0], "pymupdf": version("pymupdf"),
        "tesserocr": version("tesserocr"), "workers": WORKERS, "peak_gpu_memory_mib": 0,
        "attempted": len(DEV), "completed": len(DEV)-failed, "failed": failed,
        "ocr_seconds": round(time.perf_counter()-start, 3), "ocr_sha256": digest(RUN / "ocr.jsonl"),
    })


if __name__ == "__main__":
    main()
