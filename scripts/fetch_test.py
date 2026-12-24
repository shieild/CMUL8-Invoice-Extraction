"""Restore only the test inputs from the pinned release for a local replay."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256

from cmul8_invoice_extraction.common import DATA, FINAL, TEST, url
from cmul8_invoice_extraction.score import load_predictions
from download import RAW, fetch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=["pdf", "annotation"])
    kind = parser.parse_args().kind
    if kind == "annotation":
        for trial in (None, FINAL):
            load_predictions(False, trial, test=True)
    folder = DATA / kind
    folder.mkdir(parents=True, exist_ok=True)

    def restore(doc):
        pdf = kind == "pdf"
        path = folder / (doc + (".pdf" if pdf else ".json"))
        address = url(doc) if pdf else f"{RAW}/annotation/{doc}.json"
        body = path.read_bytes() if path.exists() else fetch(address)
        if pdf and sha256(body).hexdigest() != TEST[doc]["pdf_sha256"]:
            raise ValueError(f"PDF differs from frozen manifest for {doc}")
        if not path.exists():
            with path.open("xb") as f:
                f.write(body)
        return body

    with ThreadPoolExecutor(max_workers=4) as pool:
        fingerprint = sha256()
        for body in pool.map(restore, TEST):
            fingerprint.update(body)
    print(kind, len(TEST), "SHA-256 in manifest order", fingerprint.hexdigest())


if __name__ == "__main__":
    main()
