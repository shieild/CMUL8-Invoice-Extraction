"""Render each manifest page and save English Tesseract words in reading order."""
import argparse
from functools import partial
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

from .common import (CLEAN_OCR, CLEAN_VERSION, DATA, ROOT, TEST_ROOT, RUN, SPLIT_COMMIT, SPLIT_SHA, VERSION,
                     digest, documents, save_json, save_lines)

MODEL = ROOT / "data/tessdata/eng.traineddata"
REV = "87416418657359cb625c412a48b6e1d6d41c29bd"
MODEL_SHA = "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2"
DPI = 200
CLEAN_DPI = 300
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


def recognize(api, page, clean=False):
    dpi = CLEAN_DPI if clean else DPI
    pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY, alpha=False)
    image = Image.frombytes("L", (pix.width, pix.height), pix.samples)
    if clean:
        import cv2
        import numpy as np
        cv2.setNumThreads(1)
        # Smooth speckles before separating dark ink from the page background.
        smooth = cv2.GaussianBlur(np.asarray(image), (3, 3), 0.65)
        _, pixels = cv2.threshold(smooth, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
        image = Image.fromarray(pixels)
    api.SetImage(image)
    api.SetSourceResolution(dpi)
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


def process(doc, clean=False, test=False):
    row = documents(test)[doc]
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
                    output.update(recognize(api, source[i], clean))
                except Exception as exc:
                    output["error"] = f"{type(exc).__name__}: {exc}"
    except Exception as exc:
        for output in pages:
            if "words" not in output:
                output["error"] = f"{type(exc).__name__}: {exc}"
    return pages


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--test", action="store_true", help="Shared frozen test OCR")
    group.add_argument("--clean", action="store_true", help="300 dpi with smoothing and Otsu thresholding")
    args = parser.parse_args()
    clean = args.clean
    docs = documents(args.test)
    target = TEST_ROOT / "ocr" if args.test else (CLEAN_OCR if clean else RUN)
    os.environ["OMP_THREAD_LIMIT"] = "1"
    setup()
    target.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    started = datetime.now(timezone.utc).isoformat()
    errors = []

    def results():
        with ProcessPoolExecutor(max_workers=WORKERS) as pool:
            for n, pages in enumerate(pool.map(partial(process, clean=clean, test=args.test), docs), 1):
                errors.extend(p for p in pages if p["error"])
                yield from pages
                if n % 20 == 0:
                    print(f"{n} documents, {len(errors)} page errors", flush=True)

    save_lines(target / "ocr.jsonl", results())
    save_lines(target / "errors.jsonl", errors)
    failed = len({p["id"] for p in errors})
    save_json(target / "run.json", {
        "version": CLEAN_VERSION if clean else VERSION, "split": "test" if args.test else "development", "manifest_sha256": SPLIT_SHA,
        "manifest_commit": SPLIT_COMMIT, "started_utc": started, "dpi": CLEAN_DPI if clean else DPI,
        "tesseract": tess.tesseract_version().splitlines()[0], "language": "eng",
        "model_commit": REV, "model_sha256": MODEL_SHA, "psm": 3, "oem": 1,
        "python": sys.version.split()[0], "pymupdf": version("pymupdf"),
        "tesserocr": version("tesserocr"), "workers": WORKERS, "peak_gpu_memory_mib": 0,
        "attempted": len(docs), "completed": len(docs)-failed, "failed": failed,
        "ocr_seconds": round(time.perf_counter()-start, 3), "ocr_sha256": digest(target / "ocr.jsonl"),
    })


if __name__ == "__main__":
    main()
