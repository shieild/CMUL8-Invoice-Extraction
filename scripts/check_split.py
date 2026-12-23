"""Quick independent check. Requires only Python and the two public CSVs."""

from collections import Counter
import csv
from hashlib import sha256
from pathlib import Path

SPLITS = Path(__file__).resolve().parents[1] / "splits"
SORTED_IDS_SHA = "6f4f8210f3a38915e25c7e7f4af71659dcbf73a5b56cb5b6b7d0c5636c8948b3"


def check(rows, pairs):
    ids = [row["document_id"] for row in rows]
    if len(ids) != 350 or len(set(ids)) != 350:
        raise ValueError("Expected 350 unique document IDs")
    if sha256("\n".join(sorted(ids)).encode()).hexdigest() != SORTED_IDS_SHA:
        raise ValueError("IDs differ from the official labeled list")
    counts = Counter(row["split"] for row in rows)
    if counts != {"development": 200, "test": 150}:
        raise ValueError("Wrong split sizes")

    # Rebuild connected groups by following links independently of prepare.py.
    neighbors = {doc: set() for doc in ids}
    for pair in pairs:
        a, b = pair["id_a"], pair["id_b"]
        if a >= b or a not in neighbors or b not in neighbors or b in neighbors[a]:
            raise ValueError("Invalid or repeated pair")
        neighbors[a].add(b)
        neighbors[b].add(a)
    expected = {}
    for doc in sorted(ids):
        stack = [doc]
        while stack:
            node = stack.pop()
            if node not in expected:
                expected[node] = doc
                stack.extend(neighbors[node])

    for field in ("group_id", "pdf_sha256", "page1_gray_sha256"):
        seen = {}
        for row in rows:
            if row["group_id"] != expected[row["document_id"]]:
                raise ValueError("Group ID disagrees with visual links")
            if seen.setdefault(row[field], row["split"]) != row["split"]:
                raise ValueError(f"{field} crosses the split")
    return counts, len(set(expected.values()))


if __name__ == "__main__":
    manifest = SPLITS / "manifest.csv"
    links = SPLITS / "similar_pairs.csv"
    with manifest.open(newline="") as source, links.open(newline="") as edges:
        counts, groups = check(list(csv.DictReader(source)), list(csv.DictReader(edges)))
    print(f"PASS: {dict(counts)}, {groups} groups, no group or exact match crosses the split")
    for path in (manifest, links):
        print(path.name, sha256(path.read_bytes()).hexdigest())
