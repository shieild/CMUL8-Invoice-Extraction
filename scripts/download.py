"""Fetch only Salesforce's labeled list, its JSON files and UCSF PDFs."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import http.client
import json
from pathlib import Path
import re
import threading
import time
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "inv-cdip"
REV = "80a7c2cfb6838f4a02d04257444b528837d6fda9"
RAW = f"https://raw.githubusercontent.com/salesforce/inv-cdip/{REV}"
TREE = f"https://api.github.com/repos/salesforce/inv-cdip/git/trees/{REV}?recursive=1"
UCSF = "https://ucsf-idl-dataset.s3.us-east-1.amazonaws.com"
LOCAL = threading.local()


def fetch(url):
    # Reuse a connection per host and worker. Keep certificate checks enabled.
    host, path = urlsplit(url).netloc, urlsplit(url).path
    if urlsplit(url).query:
        path += "?" + urlsplit(url).query
    if not hasattr(LOCAL, "connections"):
        LOCAL.connections = {}
    for attempt in range(4):
        if host not in LOCAL.connections:
            LOCAL.connections[host] = http.client.HTTPSConnection(host, timeout=40)
        connection = LOCAL.connections[host]
        try:
            connection.request("GET", path, headers={"User-Agent": "CMUL8-dataset-prep"})
            response = connection.getresponse()
            body = response.read()
            if response.status != 200:
                raise OSError(f"HTTP {response.status}")
            return body
        except (OSError, http.client.HTTPException) as error:
            print(path, type(error).__name__, str(error), flush=True)
            LOCAL.connections.pop(host).close()
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def save(path, url, blob=None):
    body = path.read_bytes() if path.exists() else fetch(url)
    if blob:
        # Compare with GitHub's object ID, without displaying annotation content.
        header = f"blob {len(body)}\0".encode()
        if hashlib.sha1(header + body).hexdigest() != blob:
            raise ValueError(f"Git blob mismatch: {path.name}")
    elif not body.startswith(b"%PDF-") or b"%%EOF" not in body[-2048:]:
        raise ValueError(f"Invalid PDF: {path.name}")
    if not path.exists():
        partial = path.with_suffix(".part")
        partial.write_bytes(body)
        partial.replace(path)
    return body


def main():
    for folder in ("annotation", "pdf"):
        (DATA / folder).mkdir(exist_ok=True, parents=True)
    tree = json.loads(fetch(TREE))
    if tree["truncated"]:
        raise ValueError("Incomplete source listing")
    blobs = {entry["path"]: entry["sha"] for entry in tree["tree"]}
    raw = save(DATA / "test_set.txt", RAW + "/test_set.txt", blobs["test_set.txt"])
    ids = raw.decode("ascii").splitlines()
    if len(ids) != 350 or len(set(ids)) != 350 or not all(
        re.fullmatch("[a-z]{4}[0-9]{4}", doc) for doc in ids
    ):
        raise ValueError("Unexpected labeled ID list")
    if {f"annotation/{doc}.json" for doc in ids} != {
        path for path in blobs if path.startswith("annotation/")
    }:
        raise ValueError("Annotation filenames differ from labeled list")
    print("Verified 350 unique IDs and 350 matching JSON paths", flush=True)

    def download(doc):
        name = f"annotation/{doc}.json"
        save(DATA / name, f"{RAW}/{name}", blobs[name])
        url = f"{UCSF}/{'/'.join(doc[:4])}/{doc}/{doc}.pdf"
        save(DATA / "pdf" / f"{doc}.pdf", url)

    with ThreadPoolExecutor(max_workers=6) as pool:
        for count, _ in enumerate(pool.map(download, ids), 1):
            if count % 25 == 0:
                print(f"{count} pairs ready", flush=True)


if __name__ == "__main__":
    main()
