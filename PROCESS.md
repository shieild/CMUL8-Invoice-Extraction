# CMUL8 · INV-CDIP dataset preparation

## Scope and sources

This stage covers the labeled documents and a development/test split only. No OCR, model work, Label Studio or evaluation was run. Keep the test annotations sealed during development.

The source is [Salesforce's INV-CDIP release](https://github.com/salesforce/inv-cdip/tree/80a7c2cfb6838f4a02d04257444b528837d6fda9) by Gao et al., *Field Extraction from Forms with Unlabeled Data* (2022). Its [download script](https://github.com/salesforce/inv-cdip/blob/80a7c2cfb6838f4a02d04257444b528837d6fda9/download_data.py) maps the **labeled** option to `test_set.txt`. That file supplies our entire population. Our 150 test IDs are a new assignment split. The unlabeled list and corpus were never fetched. The [release terms](https://github.com/salesforce/inv-cdip#license) say CC BY-NC 4.0 for the dataset and refer readers to [UCSF's separate copyright guidance](https://www.industrydocuments.ucsf.edu/help/copyright/) for underlying documents. Keep the scans and annotations private.

## Work log

Times are local on 23 December 2026 (IST, UTC+05:30), measured with `Get-Date -Format o`. These are elapsed times for this assisted session, including downloads, checks and writing. They do not include earlier setup or claim human work time.

- **10:41:59–10:42:40** · Inspected `Get-ChildItem -Force`, `git status --short --branch`, `git log -5 --oneline`, the empty README, source stub, `pyproject.toml`, `uv.lock` and Python configuration. Git reported no commits on main. The first piped source read resolved the wrong path. Reading `src\cmul8_invoice_extraction\__init__.py` directly worked. Bare `uv` was missing from this shell's PATH. `python -m uv --version` worked (0.14.0). The launcher uses Python 3.15.3, while the project pins 3.11 and the virtual environment runs 3.11.18. Kept the existing project and Git identity.
- **10:42:40–10:44:24** · Checked the GitHub commit and recursive tree via the API and the labeled list via HTTPS. Found 350 unique IDs and 350 annotation paths. The upstream downloader has a placeholder URL and silently ignores failures. The old download host failed certificate verification in Python and curl. A diagnostic header-only `curl.exe -kI` returned 403. The alias also failed TLS. Two guessed S3 paths returned 404 and 403. No files from those attempts were used. Checked the [public UCSF viewer](https://www.industrydocuments.ucsf.edu/docs/lkxd0060/) and its published JavaScript (`index-D0AvLSC9.js` and `api-utils-DzxA_ZMK.js`). Its PDF path uses the first four ID letters as directories. `curl.exe -sSI https://ucsf-idl-dataset.s3.us-east-1.amazonaws.com/l/k/x/d/lkxd0060/lkxd0060.pdf` returned 200 and application/pdf with normal certificate checks. Added a separate preparation dependency group with `python -m uv add --group prep pypdfium2 pillow numpy opencv-python-headless --no-install-project`.
- **10:44:24–10:45:47** · Added the data exclusion before saving anything. Verified it with `git check-ignore data/inv-cdip/pdf/lkxd0060.pdf`. Wrote and ran `scripts/download.py` (10:44:54–10:45:47). It checks the exact ID set against GitHub filenames, checks the list and every JSON against Git's file fingerprints, and downloads the matching PDFs with HTTPS, limited concurrency, retries and resumable writes. All 350 pairs completed. No text or OCR sidecars were requested.
- **10:45:47–10:46:49** · Checked the schema using only JSON member names and types. No field texts, label names, box coordinates or other annotation values were displayed, compared or used for selection. Each file has a string `image_dims` and a `Fields` list. Entries have `key` and `value` objects. The value has string `tag` and `label`, plus a `bbox` object with four integer coordinates. A key can have a null tag without a box. The [official README](https://github.com/salesforce/inv-cdip#annotation-description) describes the seven target fields. This checks structure, not label accuracy or field completeness.

  Rendered only page one at 200 dpi, following Salesforce's page and resolution convention. Used grayscale for visual comparison. 276 PDFs have one page, 74 have multiple pages (up to 13). All 350 opened and produced nonblank first pages. IDs are matched by exact filenames and UCSF paths. This does not certify the meaning of the annotations or the contents of later pages.

## Duplicate investigation and selection

**10:46:49–10:48:48** · Compared all 61,075 unordered pairs without using annotations. The 350 PDF byte hashes and 350 first-page pixel hashes were each unique. Hashing pixels as well as PDF bytes catches identical images packaged differently. For near matches I used three signals.

| Signal | When to link | Why |
| --- | --- | --- |
| Perceptual hash | At most 10 differing bits out of 64 | Captures the coarse pattern of light and dark areas. |
| Layout correlation | At least 0.75 after rounding to four decimals | Compares blurred ink patterns while ignoring the outer border. |
| ORB image patches | At least 20 consistent matches | Catches shifted or rotated copies that page-wide comparisons miss. |

An exact match or **any one** of these rules links the two IDs. For example, `fklk0189` and `jhlk0189` had identical perceptual hashes but distinct pixels. Another pair, `mykk0143` and `npkk0143`, had only 0.2420 layout correlation but 150 consistent patches.

Experiments retained locally under ignored `data/inv-cdip/`:

- `trial.json` holds image hashes and page comparisons from `inventory()` and `scan(ids)`. A hash-only rule missed some strong patch matches. Using a hash distance of 16 or layout correlation of 0.65 linked 200 documents into one group. Some links were too weak to trust.
- `trial2.json` holds the first `compare_patches(ids, pairs)` run. Several source points could match one target location. With 20 matches alone, one group reached 213 documents. I removed repeated target matches and required a plausible scale between 0.7 and 1.4. The revised scores are in `trial3.json`. An intermediate calculation accidentally used the old scores (225 in one group). Repeating it with the revised file resolved the discrepancy.
- With hash distance 10 and correlation 0.75, allowing just 12 or 15 matching patches gave largest groups of 68 or 53. Requiring 20 reduced this to 24. I chose 20 to limit chains of weak links, while keeping the two whole-page checks. These are conservative visual candidates, not confirmed copies. Common forms may be grouped together. Heavy damage or cropping could still hide copies.
- `python -m uv lock --check` passed. A trial `python -m uv sync --locked --group prep --no-install-project` temporarily removed the editable project from the environment. `python -m uv sync --locked --group prep` restored it.

**10:48:48–10:50:22** · Finalized the rule and ran the one-time `.\.venv\Scripts\python.exe scripts\prepare.py --freeze` at 10:49:22. All 568 links stay within groups. Links are transitive, so if A matches B and B matches C, all three stay together. There are 160 singletons and 43 multi-document groups. Each group takes its alphabetically first ID as its name.

To get a repeatable order, sort groups by the SHA-256 fingerprint of `CMUL8-INV-CDIP-v1:<group_id>`. The constant prefix is the fixed seed. Track the first whole-group combination for each reachable size up to 200. Stop when 200 is reachable and assign those groups to development. All others go to test. There was no selection by label, extraction quality or model performance. This produced 200 development documents in 120 groups and 150 test documents in 83 groups.

## Reproduce and verify

PowerShell commands from the repository root, using the project Python environment:

```powershell
# Fast structural check, even without private data
python scripts\check_split.py

# Recreate the environment and private files, then recheck both CSVs
python -m uv sync --locked --group prep
.\.venv\Scripts\python.exe scripts\download.py
.\.venv\Scripts\python.exe scripts\prepare.py
```

The last command regenerates local PNGs and recomputes both CSVs in memory. It fails on differences. Keep the committed CSVs fixed if a source or rendering library changes. Investigate the discrepancy before using the data. The quick check verifies structural constraints only. Compare its hashes to the frozen hashes below for file integrity.

| File | Purpose |
| --- | --- |
| `scripts/download.py` | Fetch and check only the labeled files, pinned to the Salesforce revision above. |
| `scripts/prepare.py` | Verify the inventory and JSON structure, compare images, group IDs and reproduce the split. |
| `scripts/check_split.py` | Use Python alone to check official ID coverage, counts, groups and exact-match separation. |
| `splits/manifest.csv` | Frozen lookup of ID, split, group, PDF and first-page fingerprints, and source page count. Filter on `split` before opening any labels in future work. |
| `splits/similar_pairs.csv` | The visual evidence for each link, with no annotation text. |
| `data/inv-cdip/` | Local `test_set.txt`, original `pdf/<id>.pdf`, `annotation/<id>.json`, derived `first_page/<id>.png` and trial files. |
| `.gitignore` and `.gitattributes` | Exclude local data and preserve CSV line endings on Windows. |
| `pyproject.toml` and `uv.lock` | Declare and pin preparation tools. PDFium renders pages, Pillow writes PNGs, NumPy and OpenCV compare pixels. |

## Validation and freeze

**10:50:26–10:51:28** · A fresh run of `scripts/prepare.py` reproduced both CSVs byte for byte. In parallel, `scripts/check_split.py` independently verified 350 unique official IDs, 200/150 membership, 203 groups and zero crossing links. In-memory negative tests introduced a repeated ID, a repeated link and a cross-group swap preserving split sizes. The checker rejected each. A second `--freeze` correctly refused to overwrite existing files.

| Frozen artifact | SHA-256 |
| --- | --- |
| `manifest.csv` | `0c679e408e4a6b3f776eb64ea143fb1de6cb61b65de3297e5ef50a24ab815c35` |
| `similar_pairs.csv` | `19b26aaa67f27951e80cbed74326873422e7de52b404bba757582993bef701d5` |

Elapsed from the first project inspection through full validation was **9 minutes 29 seconds**. For the first local commit I staged the project scaffold and preparation files explicitly with `git add --`, reviewed `git diff --cached --stat`, ran `git diff --cached --check` and confirmed `git ls-files data` was empty. Git warned about Windows line endings for ordinary text files. The CSVs are explicitly set to LF. The freeze commit uses `git commit -m "Freeze verified INV-CDIP split of 200 development and 150 test documents"`.

**10:51:45** · Committed the split locally on main as `70f5ad4`. Total elapsed time from inspection to the freeze and post-commit check was **9 minutes 46 seconds**. `git status --short --branch` was clean, `git ls-files --eol splits` confirmed LF in both CSVs and `python scripts\check_split.py` passed again. This final log entry was recorded after the freeze.

Stop here. For a future stage, start by selecting only the 200 development IDs from the manifest. Do not browse the shared annotation directory for examples. The test files are logically held out and remain on disk alongside the development files.
