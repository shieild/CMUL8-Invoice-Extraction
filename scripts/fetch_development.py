"""Supply missing development references for scoring, optionally the PDFs for OCR."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256

from cmul8_invoice_extraction.common import DATA, DEV, digest, url
from download import RAW, fetch

ANNOTATION_SHA = "34c8b61aa600b516b5e65d6412c272d9cb5640a529484c00b1e7c90b2b87827f"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdfs", action="store_true", help="Also obtain the development scans")
    args = parser.parse_args()
    labels = DATA / "annotation"
    labels.mkdir(parents=True, exist_ok=True)

    def reference(doc):
        path = labels / f"{doc}.json"
        return path.read_bytes() if path.exists() else fetch(f"{RAW}/annotation/{doc}.json")

    def pdf(doc):
        path = DATA / "pdf" / f"{doc}.pdf"
        if not path.exists():
            body = fetch(url(doc))
            if sha256(body).hexdigest() != DEV[doc]["pdf_sha256"]:
                raise ValueError(f"Source PDF differs for {doc}")
            with path.open("xb") as stream:
                stream.write(body)
        if digest(path) != DEV[doc]["pdf_sha256"]:
            raise ValueError(f"Local PDF differs for {doc}")

    with ThreadPoolExecutor(max_workers=4) as pool:
        contents = list(pool.map(reference, DEV))
        if sha256(b"".join(contents)).hexdigest() != ANNOTATION_SHA:
            raise ValueError("Development references differ from the pinned release")
        for doc, body in zip(DEV, contents, strict=True):
            path = labels / f"{doc}.json"
            if not path.exists():
                with path.open("xb") as stream:
                    stream.write(body)
        print(f"Verified {len(contents)} development annotations")
        if args.pdfs:
            (DATA / "pdf").mkdir(exist_ok=True)
            list(pool.map(pdf, DEV))
            print(f"Verified {len(DEV)} development PDFs")


if __name__ == "__main__":
    main()
