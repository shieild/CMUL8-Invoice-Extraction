"""Validate the private files and reproduce the frozen, image-only split."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
import io
from itertools import combinations
import json

import cv2
import numpy as np
from PIL import Image
import pypdfium2 as pdf

from download import DATA, ROOT

LIST_SHA = "675f6b213434564d22798b073970160395b597792c8b9932d3a51cc2be98bb9a"
ANNOTATIONS_SHA = "2335bc6d316eeb519e8a5d13da444423aa02e17c8c4c3e8a5aec9697c881515e"
SPLITS = ROOT / "splits"
SEED = "CMUL8-INV-CDIP-v1"


def check_format(path):
    """Only check container structure and types. Never emit field contents."""
    def box(obj):
        return isinstance(obj, dict) and all(
            type(obj.get(k)) is int for k in ("xmin", "ymin", "xmax", "ymax")
        )

    try:
        obj = json.loads(path.read_bytes())
        if not isinstance(obj["image_dims"], str) or not isinstance(obj["Fields"], list):
            raise ValueError
        for field in obj["Fields"]:
            key, value = field["key"], field["value"]
            if key["tag"] is not None and not (
                isinstance(key["tag"], str) and box(key["bbox"])
            ):
                raise ValueError
            if not (isinstance(value["label"], str) and isinstance(value["tag"], str)
                    and box(value["bbox"])):
                raise ValueError
    except (ValueError, KeyError, TypeError):
        raise ValueError(f"Unexpected JSON structure in {path.name}") from None


def inventory():
    raw = (DATA / "test_set.txt").read_bytes()
    if sha256(raw).hexdigest() != LIST_SHA:
        raise ValueError("Source ID list changed")
    ids = sorted(raw.decode("ascii").splitlines())
    if len(ids) != 350 or len(set(ids)) != 350:
        raise ValueError("Need exactly 350 different IDs")
    for folder, ext in [("pdf", ".pdf"), ("annotation", ".json")]:
        found = {file.name for file in (DATA / folder).iterdir() if file.is_file()}
        if found != {doc + ext for doc in ids}:
            raise ValueError(f"Missing or extra files in {folder}")
    digest = sha256()
    for doc in ids:
        path = DATA / "annotation" / f"{doc}.json"
        digest.update(sha256(path.read_bytes()).digest())
        check_format(path)
    if digest.hexdigest() != ANNOTATIONS_SHA:
        raise ValueError("Annotation files differ from the verified release")
    return ids


def fingerprints(doc):
    path = DATA / "pdf" / f"{doc}.pdf"
    with pdf.PdfDocument(path) as source:
        pages = len(source)
        page = source[0]
        bitmap = page.render(scale=200 / 72, grayscale=True)
        pixels = bitmap.to_numpy().copy()
    if pixels.ndim != 2 or pixels.min() == pixels.max():
        raise ValueError(f"Invalid first page: {doc}")
    image = DATA / "first_page" / f"{doc}.png"
    Image.fromarray(pixels).save(image, compress_level=1)
    digest = sha256(str(pixels.shape).encode() + pixels.tobytes()).hexdigest()
    metadata = (sha256(path.read_bytes()).hexdigest(), digest, pages)

    # The low-frequency pattern is robust to some changes in scan quality.
    small = cv2.resize(pixels, (32, 32), interpolation=cv2.INTER_AREA)
    block = cv2.dct(small.astype(np.float32))[:8, :8]
    phash = int.from_bytes(np.packbits(block > np.median(block)).tobytes(), "big")

    # Reduce dark edge artifacts and compare the layout of ink on the page.
    thumb = cv2.resize(pixels, (160, 208), interpolation=cv2.INTER_AREA)
    ink = (255 - thumb[6:-6, 5:-5]).astype(np.float32)
    layout = cv2.GaussianBlur(ink, (9, 9), 2).ravel()
    layout -= layout.mean()
    layout /= max(np.linalg.norm(layout), 1e-6)
    return metadata, phash, layout


def scan(ids):
    (DATA / "first_page").mkdir(exist_ok=True)
    metadata, hashes, layouts = zip(*(fingerprints(doc) for doc in ids))
    matrix = np.stack(layouts)
    similarities = matrix @ matrix.T
    pairs = []
    for i, j in combinations(range(len(ids)), 2):
        distance = (hashes[i] ^ hashes[j]).bit_count()
        similarity = round(float(similarities[i, j]), 4)
        pairs.append((ids[i], ids[j], distance, similarity))
    return dict(zip(ids, metadata)), pairs


def features(doc):
    image = cv2.imread(str(DATA / "first_page" / f"{doc}.png"), cv2.IMREAD_GRAYSCALE)
    thumb = cv2.resize(image, (768, 992), interpolation=cv2.INTER_AREA)
    points, descriptors = cv2.ORB_create(nfeatures=400).detectAndCompute(thumb, None)
    if len(points) < 2:
        raise ValueError(f"Insufficient visual features: {doc}")
    return np.float32([point.pt for point in points]), descriptors


def local_matches(left, right):
    # Count distinctive patches that agree on a common shift, scale and rotation.
    xy1, a = left
    xy2, b = right
    nearest = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(a, b, k=2)
    good = [m for m, n in nearest if m.distance < 0.75 * n.distance]
    # Repeated corners can otherwise all match a single spot on another page.
    good = list({m.trainIdx: m for m in sorted(good, key=lambda m: -m.distance)}.values())
    if len(good) < 4:
        return 0
    src = xy1[[m.queryIdx for m in good]]
    dst = xy2[[m.trainIdx for m in good]]
    transform, mask = cv2.estimateAffinePartial2D(src, dst, ransacReprojThreshold=4)
    if transform is None or not 0.7 <= np.linalg.norm(transform[:, 0]) <= 1.4:
        return 0
    return int(mask.sum())


def compare_patches(ids, pairs):
    cv2.setNumThreads(1)
    with ThreadPoolExecutor(max_workers=6) as pool:
        points = dict(zip(ids, pool.map(features, ids)))

        def score(pair):
            a, b, _, _ = pair
            return (*pair, local_matches(points[a], points[b]))

        return list(pool.map(score, pairs))


def group_documents(ids, edges):
    # A linked to B and B linked to C means all three must stay together.
    groups = {doc: doc for doc in ids}
    for a, b, *_ in edges:
        left, right = groups[a], groups[b]
        if left != right:
            for doc in ids:
                if groups[doc] == max(left, right):
                    groups[doc] = min(left, right)
    return groups


def assign(groups):
    members = defaultdict(list)
    for doc, group in groups.items():
        members[group].append(doc)

    def rank(group):
        return sha256(f"{SEED}:{group}".encode()).digest()

    # Keep the first way to reach each possible total using whole groups.
    choices = {0: ()}
    for group in sorted(members, key=rank):
        for count, selected in list(choices.items()):
            total = count + len(members[group])
            if total <= 200:
                choices.setdefault(total, selected + (group,))
        if 200 in choices:
            break
    if 200 not in choices:
        raise ValueError("No whole-group split reaches 200")
    development = set(choices[200])
    return {doc: "development" if group in development else "test"
            for doc, group in groups.items()}


def csv_bytes(header, rows):
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return buffer.getvalue().encode("ascii")


def build(ids, metadata, pairs):
    if len(pairs) != 61075:
        raise ValueError("Incomplete pair comparison")
    edges = []
    for a, b, distance, similarity, matches in pairs:
        identical = metadata[a][0] == metadata[b][0] or metadata[a][1] == metadata[b][1]
        if identical or distance <= 10 or similarity >= 0.75 or matches >= 20:
            edges.append((a, b, distance, f"{similarity:.4f}", matches))
    groups = group_documents(ids, edges)
    split = assign(groups)
    if set(split) != set(ids) or Counter(split.values()) != {"development": 200, "test": 150}:
        raise ValueError("Wrong split coverage or counts")
    if any(split[a] != split[b] for a, b, *_ in edges):
        raise ValueError("A duplicate candidate crosses the split")
    print(f"{len(edges)} links, {len(set(groups.values()))} groups, 200 development, 150 test")
    return {
        "similar_pairs.csv": csv_bytes(
            ("id_a", "id_b", "phash_distance", "layout_correlation", "patch_matches"), edges
        ),
        "manifest.csv": csv_bytes(
            ("document_id", "split", "group_id", "pdf_sha256", "page1_gray_sha256", "pages"),
            ((doc, split[doc], groups[doc], *metadata[doc]) for doc in ids),
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", action="store_true", help="Create new CSVs once, never overwrite")
    args = parser.parse_args()
    targets = [SPLITS / "similar_pairs.csv", SPLITS / "manifest.csv"]
    if args.freeze and any(path.exists() for path in targets):
        parser.error("Split already exists. Run without --freeze to verify it.")
    ids = inventory()
    print("Verified IDs and private annotation files. Rendering first pages...", flush=True)
    metadata, pairs = scan(ids)
    print("Comparing 61,075 pairs...", flush=True)
    results = build(ids, metadata, compare_patches(ids, pairs))
    for name, expected in results.items():
        path = SPLITS / name
        if args.freeze:
            SPLITS.mkdir(exist_ok=True)
            with path.open("xb") as output:
                output.write(expected)
        if path.read_bytes() != expected:
            raise ValueError(f"{name} differs from computed results. Investigate before use.")
        print(name, sha256(expected).hexdigest())


if __name__ == "__main__":
    main()
