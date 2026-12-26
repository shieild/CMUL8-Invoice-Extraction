# CMUL8 invoice extraction work log

## Scope and sources

This chronological log covers dataset preparation through development, manual review, solution freeze, held-out evaluation and submission checks. Status statements inside dated entries describe that stage. See the [submission checklist](SUBMISSION.md) for remaining work.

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

## Follow-up checks after freezing

These checks took place on 23 December 2026. Earlier checks have start times but incomplete end times, so they are excluded from the elapsed time for saving the exploration below.

### Split review, started at 11:04:18 IST

Recomputing the original comparisons in a temporary directory reproduced both CSVs exactly. Of the 568 links, 190 passed the perceptual hash rule, 219 the layout rule and 505 the ORB rule. These counts overlap. None of the recorded links cross the split.

**Open issue.** ORB searches for matches from one image to another, and reversing the search can change the count. As an extra check, I used `compare_patches()` on the 30,000 development/test pairs in the opposite direction. Two pairs reached the 20-match cutoff only in reverse.

| Development | Test | Original count | Reverse count |
| --- | --- | ---: | ---: |
| `hmfk0009` | `knfk0009` | 19 | 21 |
| `tkkk0010` | `zfvb0105` | 18 | 20 |

An additional image comparison using SIFT to align corresponding points showed weak whole-page agreement for the first pair. For the second, the upper half matched much better than the lower half. Shared form elements could explain these similarities. Neither pair is a confirmed duplicate. I kept both findings separate from the frozen links. The exploration cells summarize the frozen comparison results and do not repeat this extra image search.

### Page availability, started at 11:09:10 IST

I checked the PDF fingerprints and page counts against the manifest and rendered every page in memory at 200 dpi with PDFium. All 541 pages rendered, with 539 distinct pixel fingerprints. No identical page occurred in different documents. The preparation script still saves only the first page as a PNG.

| Split | PDFs | Multi-page PDFs | All pages | Additional pages without separate annotations |
| --- | ---: | ---: | ---: | ---: |
| Development | 200 | 45 | 296 | 96 |
| Test | 150 | 29 | 245 | 95 |
| Total | 350 | 74 | 541 | 191 |

The [paper, section 4.1](https://arxiv.org/pdf/2110.04282) describes keeping the first page. The upstream renderer sets `last_page=1`. I verified the 350 JSON filenames and file fingerprints against the pinned release and checked structural key names. There is no page index or separate annotation file for later pages. For the assignment's every-page requirement, future processing must iterate through the original PDFs, keeping each page with its document and recording the page number. An unlabeled page provides no evidence that a field is absent.

## Development exploration

### How to reproduce

[scripts/explore_dataset.py](scripts/explore_dataset.py) contains 13 Python cells marked with `# %%`. Run them from top to bottom in a Python interactive window with the project environment, or run the following from the project root in PowerShell after preparation.

```powershell
python scripts\check_split.py
.\.venv\Scripts\python.exe scripts\explore_dataset.py
git diff --exit-code 70f5ad4 -- splits
```

The first cell checks both frozen fingerprints before reading any annotation. Cells 2–3 use the CSVs for page and group counts. Cells 4–7 load only development JSONs and check annotation structure, field coverage and amounts. Cells 8–13 show five development examples. The terminal prints values and coordinates. Interactive cells also display annotated first pages. Keep these outputs private. No files are generated by the script.

### Reading the annotations

At 11:15:55 IST I began inspecting examples from five different development groups. I chose scans with matching image dimensions that together illustrate all seven fields. This was a teaching sample. Coverage below uses all 200 development invoices.

- `ffcy0002` has three pages and shows how the invoice number and purchase order are stored on page one.
- `lzfw0051` has separate boxes for total and amount due, even though their values agree.
- `fxxp0137` has a tax value with a null printed key.
- `hgcf0145` illustrates why invoice numbers stay as strings to preserve leading zeros.
- `mkhn0043` distinguishes the invoice date from the due date.

In each `Fields` entry, `key.tag` is the printed caption, `value.label` identifies the field and `value.tag` is the supplied answer. A `bbox` runs from the top-left corner `(xmin, ymin)` to the bottom-right corner `(xmax, ymax)` in pixels. The origin is the image's top left. The script draws caption boxes in blue and answer boxes in orange.

Across development, 18 entries have a null key and no key box. All required boxes have positive area and fit inside the declared dimensions. The PNG dimensions exactly matched the annotation dimensions for 162 documents. Another 19 were one pixel wider, 7 one pixel taller and 12 both. The example function scales coordinates to the displayed image without modifying the original annotations.

### Field choice

I counted a field once per document when it had a nonblank annotated value. One invoice has two distinct invoice date annotations. Keeping both entries and counting that document once explains the difference between 712 entries and 711 document-field combinations.

| Official label | Development PDFs | Missing annotation | Coverage | Visual groups represented |
| --- | ---: | ---: | ---: | ---: |
| `Invoice_date` | 195 | 5 | 97.5% | 115 |
| `Invoice_number` | 190 | 10 | 95.0% | 115 |
| `total_amount` | 129 | 71 | 64.5% | 86 |
| `amount_due` | 88 | 112 | 44.0% | 45 |
| `Purchase_order` | 61 | 139 | 30.5% | 30 |
| `total_tax_amount` | 32 | 168 | 16.0% | 15 |
| `due_date` | 16 | 184 | 8.0% | 15 |

I recommend the first five fields by individual coverage. Together they include identifiers, dates and amounts and account for 663 of 711 annotated document-field combinations (93.2%). Only 11 invoices have all five. Of the others, 55 have four, 120 have three and 14 have two. An alternative that replaces amount due with tax yields 15 complete examples but only 32 tax examples overall. Individual field coverage was the priority. An unannotated field may still be printed on the invoice.

For the two money fields, 103 invoices have only total, 62 only amount due, 26 both and 9 neither. Among the 26 with both, 19 are numerically equal after removing currency and grouping characters and 7 differ. Keep these fields separate. Original value strings remain intact.

### Time and validation

**11:23:35.8–11:25:59.0 IST, 23 December 2026** · About 2 minutes 23 seconds elapsed from inspection through saving the exploration, updating these findings and rerunning validation. This excludes the earlier exploratory sessions and this timing note. The script ran successfully in the terminal. I also executed the cells in sequence from the project root and from `scripts/` with a temporary Python audit hook that would reject attempts to open non-development data. Each run accessed exactly 200 development JSON files and 200 development PNGs and produced five in-memory previews. I checked the cell results without launching an editor. Both CSV fingerprints matched the freeze commit and the split check passed. No OCR or test evaluation was performed.

## First OCR baseline · 23 December 2026, IST

**Plan.** Read the assignment, preserve the existing exploration, generate and save predictions for all development pages before scoring, and diagnose the first rules without revising them in response to results. The split stays at `70f5ad4`. No test scans or test annotations enter this workflow. The historical preparation commands earlier in this log cover the entire original download and should not be used for development.

### Setup and first run

- **11:27:01–11:28:34** · Located the local CMUL8 AI Engineering assignment PDF and read the extraction, evaluation and trace requirements. Verified the split with `python scripts/check_split.py` and `git diff --exit-code 70f5ad4 -- splits`. Preserved the preceding exploration in `ec49ff2`.
- No standalone Tesseract executable was available. A package lookup for `tesseract-binary` returned 404. I chose the Windows wheel for `tesserocr`, which includes the engine. Ran `python -m uv add "tesserocr==2.13.0" pymupdf jsonschema pillow`. The unconstrained PyMuPDF 2.3 pulled in layout and ONNX dependencies outside the baseline's needs. `python -m uv add "pymupdf>=1.26,<2"` selected 1.28.2. A plain sync initially removed the old preparation group, so I made `prep` a default group, ran `python -m uv lock` and `python -m uv sync --locked`, and verified the environment.
- **11:28:34–11:29:53** · Pinned the English `tessdata_fast` file by upstream revision and SHA-256. Its serialized LSTM section begins at file byte 196. The top-level Series network header reports 385,807 weights in its `num_weights_` slot (little-endian integer at section offset 25). See Tesseract's [network serialization](https://github.com/tesseract-ocr/tesseract/blob/main/src/lstm/network.cpp). Chose 200 dpi grayscale to stay close to the source coordinates. A smoke run on `ffcy0002` produced 109, 309 and 121 words across its three pages. Committed configuration and OCR code in `1dc9824`.
- **11:29:53–11:30:59** · Ran the development OCR command below. Six CPU processes, one OpenMP thread each. PyMuPDF rendered each page and Tesseract produced TSV words. Four pairs of native messages reported `boxClipToRectangle: box outside rectangle` and `pixScanForForeground: invalid box`. The library did not identify specific pages in these messages. All 296 pages returned words and every saved box passed bounds checks. No PDF failed and the generated page error stream has zero rows. This does not imply that every word was read correctly.
- **11:31:18–11:31:47** · Applied one set of generic keyword and regex rules to all saved words. The fixed order favors earlier pages, then right-hand values before nearby values below. Kept all proposed occurrences and selected one per field. Committed the exact first predictions in `1596c1f` before loading development references for baseline scoring. Seven PDFs retained all-null records. No prompts, learned extractor, confidence filtering or rule tuning were used.

### Commands and outcomes

The following commands record the initial run in order. The committed files already exist. Use the [README replay instructions](README.md#reproduce-the-entire-baseline-separately) with a fresh directory to repeat it.

```powershell
python -m uv run --locked python -m cmul8_invoice_extraction.ocr
python -m uv run --locked python -m cmul8_invoice_extraction.extract
python -m uv run --locked python -m cmul8_invoice_extraction.score
python -m uv run --locked python -m cmul8_invoice_extraction.validate
python -m uv run --locked python -m cmul8_invoice_extraction.score --check
python -m uv run --locked python -m unittest discover -s tests -v
python -m uv run --locked python notebooks/01_ocr_baseline.py
python -m uv run --locked python notebooks/02_error_analysis.py
```

- **11:32:44** · First development score. All 200 documents were scored. From 69,042 words the rules proposed 990 occurrences and selected 535 answers. The scorer counted 664 reference occurrences including two invoice dates on one PDF. Of 284 normalized value matches, 87 had insufficient overlap and 5 were on a different page. The remaining 192 passed the joint criterion. Micro F1 was 47.37% for values and 32.03% for joint matches. See the [report](reports/development_baseline.md) and [contracts](DATA_CONTRACTS.md) for metrics and denominators.
- **11:32:59–11:35:59** · Examined disagreements including a digit misread on `ffcy0002`, a gross weight selected as a total on `fklk0189` and a date box with IoU 0.48234 on `ffyb0108`. Implemented JSON Schemas, replay validation and the development-only download command. Seven synthetic tests passed. Verified the local 200 labels and PDFs with `python -m uv run --locked python scripts/fetch_development.py --pdfs`. Committed scores, code, notebooks and validation in `fa0e7e0`.
- **11:36:10–11:37:25** · Replayed OCR, extraction, scoring and validation under ignored `data/replay-baseline-v1/`. The native messages repeated. The OCR, extraction, proposal, failure and disagreement files matched byte for byte. All metrics matched after excluding elapsed times. First OCR plus extraction took 66.447 seconds and replay took 66.160 seconds. Both runs used zero GPU memory.
- **11:37:25 onward** · Wrote documentation and the baseline report. Executed the eight new notebook cells in sequence. An independent count using the saved predictions, development-only references and an equivalent area test reproduced 535 predictions, 664 references, 284 value matches and 192 joint matches. Saved the [redacted Codex rollout](agent_traces/README.md) through report creation and checked the 168 tool call/result pairs.

**Time spent.** The baseline session ran from 11:27:01 to 11:41:20 IST through the final checks and trace commit `dba088c`, about 14 minutes 19 seconds of assisted wall time. This includes setup, coding, two OCR runs, analysis, validation and documentation, excluding this closing note and documentation commit. Some activities overlapped. The trace snapshot ends before export and final checks. The last validation, score replay and seven tests passed. Git showed no split difference against `70f5ad4` and no change to the saved OCR, extractions, proposals or rules against `1596c1f`.

**Stopping point.** No frozen split change, test run, final solution freeze, Label Studio import or baseline improvement. Preserve the current results for later comparison. The next separately authorized step could review the saved proposals, especially purchase orders and repeated monetary amounts.

## Experiment 1 · excluding postal boxes on 23 December 2026

**Question.** Does ignoring mailbox addresses reduce false purchase orders without losing real orders? I kept the frozen 200 development documents, all 296 saved OCR pages, the other four fields, ranking and evaluation criteria fixed. The experiment uses the same OCR fingerprint. It did not open any test documents or annotations.

**Observation and change.** In development OCR, 98 abbreviated PO anchors had BOX as the next token. I also found Bax and BOK. The optional rule marks a same-line postal phrase and its numeric mailbox identifier before matching, so neither can supply purchase-order evidence. This allows a genuine order elsewhere on the line or PDF to win. It does not reject all lines containing BOX. See the [contract](DATA_CONTRACTS.md#postal-box-experiment) for scope.

```powershell
python -m uv run --locked python -m cmul8_invoice_extraction.extract --exclude-po-box
python -m uv run --locked python -m cmul8_invoice_extraction.score --exclude-po-box
python -m uv run --locked python -m cmul8_invoice_extraction.validate --exclude-po-box
python -m uv run --locked python -m cmul8_invoice_extraction.score --exclude-po-box --check
python -m uv run --locked python notebooks/03_postal_experiment.py
python -m uv run --locked python -m unittest discover -s tests -v
```

The first two commands created the trial once. Use the validation, score check and comparison commands for the saved results. Extraction took 1.304 seconds. I also ran validation and the score check without the flag to verify the baseline. Both versions replayed exactly. All 12 tests passed.

**Results.** Purchase order candidates fell from 267 to 94 and selections from 110 to 55. Correct values increased from 10 to 16, incorrect from 100 to 39 and missed from 51 to 45. Purchase order value F1 went from 11.70% to 27.59% and joint F1 from 9.36% to 22.41%. Of 67 changed selections, 55 went from wrong to blank, 5 became correct in value and location, 1 became correct in value alone and 6 remained wrong. The other fields were unchanged. The nearby BOX diagnostic dropped from 65 to zero. This is a development result, and the variants were chosen after seeing development OCR.

**Limitations and decision.** Keep this rule as an optional improvement. On `ffcy0002`, the mailbox number was excluded, but the rule then selected `MI108` from page 2, still incorrect. Only 16 of 61 annotated orders were found. A later experiment could examine the remaining identifier and ranking errors. [Changed documents](reports/postal_changes.csv) and [experiment metrics](artifacts/development/baseline_v1_no_po_box/scoring/metrics.json) are separate from the baseline.

**Time and issue log.** 11:54:54–12:00:12 IST, about 5 minutes 18 seconds of assisted wall time through implementation commit `dd3ad02`, excluding this closing entry and results commit. An initial trace safety check detected the project author email in terminal output and stopped the export. After masking it, I verified the paired events and saved the redacted snapshot.

## 23 December 2026 · Development improvements

I used the saved PO Box experiment as the control so each trial changed one thing. I kept the original baseline in the [full comparison](reports/improvements.md). All runs used the same 200 development invoices, 296 pages, 664 reference occurrences and 0.50 joint overlap threshold. I checked the split fingerprint and used only development PDFs and references. No test run, review or final freeze.

I inspected development errors and compared tight OCR rectangles with the surrounding space in matching references. I tried a 20% text-height margin. The first-page preference already existed, so I searched for matching occurrences when the only keyword was on a later page. I also tested local weight exclusions, image cleanup and nearby searching separately. Weight recovered one value, boxes gained 55 net locations, page selection gained three and nearby searching gained 53 net values relative to the postal control.

For the new OCR run I used `python -m uv run --locked python -m cmul8_invoice_extraction.ocr --clean`. Six CPU workers took 217.566 seconds. Tesseract printed boxClipToRectangle and pixScanForForeground warnings, but all 296 pages had words and none failed. Cleanup helped the isolated extraction run but lost two net OCR matches inside reference boxes. Both combined versions scored better with the original OCR. I kept the failed attempts, including the zero total on fklk0189. This led to the additional caption, gross weight, split decimal and currency rules tested together at both resolutions.

I ran `extract --trial NAME` followed by `score --trial NAME` for all nine names in the [README commands](README.md#check-the-development-experiments). I ran `validate` and `score --check` for each plus the default baseline and `--exclude-po-box`. All 11 replays and scores matched. All 17 unit tests passed with `python -m uv run --locked python -m unittest discover -s tests -v`. I ran `python -m uv run --locked python notebooks/04_improvements.py` twice to create and verify [the comparison CSV](reports/improvements.csv).

I selected refined_200 for development because it had the highest value and joint F1 (58.03% and 52.01%). It took 4.04 seconds for extraction using cached OCR. The two lost values, remaining errors and all isolated results are recorded in the report. Commit d152503 preserves the rules, schemas, tests and trial outputs. The original artifacts and frozen split have no Git differences from 19b20a3.

Assisted wall time was about 15 minutes 3 seconds across 12:09:12 to 12:21:12 and 15:42:15 to 15:45:18 IST, including background validation. This excludes the intervening gap and closing Git checks. OCR time is included. A [redacted trace excerpt](agent_traces/improvements.jsonl) preserves genuine attempts.

## 23 December 2026 · Label Studio setup

Plan and scope. Prepare the improved development predictions for offline human review. Keep the original predictions unchanged, no manual decisions by the agent, no test access or solution freeze.

I used the frozen development allowlist and the saved refined_200 selections. The [page builder](src/cmul8_invoice_extraction/label.py) rendered all 296 pages from 200 verified PDFs at the same resolution as OCR. The [task import](label_studio/tasks.json) carries the 532 winning suggestions and retains pages with no selected answer. All 1,000 original candidates remain available. The [guide](label_studio/REVIEW.md) maps seven intentionally chosen invoices to nine pages covering a strong match, incorrect selection, partial text, missed field, poor overlap, a repeated date and an empty prediction page. This is a targeted demonstration sample.

I created an isolated Python 3.11 environment with uv venv and installed label-studio with uv pip. The first startup failed on send_default_pii with sentry-sdk 3.1.0. Pinning 2.78.0 fixed startup. I froze the working dependencies in label_studio/requirements.txt and uv pip check verified 159 packages. SQLite initialization took time and Django warned about database access during startup. I launched the local server in a hidden process. The first imported image returned 404. Registering storage at the root returned 400. I registered a pages subfolder, copied the development renders there and updated the imported image URLs before review. The committed builder and importer use that subfolder directly. See [exact replay commands](README.md#label-studio-setup-and-replay).

The label check command verified all saved images and all 532 pixel conversions. I ran the live import script again to check task metadata, prediction results and SHA-256 of all 296 served files. I used a temporary Playwright environment with Edge to check the first task and select its invoice number. The interface showed four regions and the value 04074. I made no edits or submissions. A further live check returned zero annotations. All 21 unit tests passed, including the four review tests with synthetic temporary inputs. The real export format still needs checking against the user's submissions.

Implementation commit 40f63b1 contains the integration, configuration, import data, schemas and tests. [Redacted session excerpt](agent_traces/label-studio.jsonl). Assisted wall time from 15:46:51 to 15:55:48 IST was about 8 minutes 57 seconds through this entry, excluding final Git checks. Next the user reviews the suggested pages, captures permitted evidence and exports full JSON. No human evidence was created during setup.

## 23 December 2026 · Human review export, round 1

The reviewer submitted nine development pages across seven invoices. The browser retained extensionless downloads in temporary storage. I recovered the latest matching original to ignored data/review.json. I ran the [review and check-review commands](label_studio/REVIEW.md#after-your-manual-review) for artifacts/review/round_01. The archived export matches the recovered download byte for byte. The changes reproduce exactly. Of 21 suggestions, 16 were retained, four changed and one was removed. Eight new regions brought the total to 28. Task 2 includes a removal and addition. Task 7 has a box-only change.

Task 5 has two date regions, including 1995-23-05, and lost the invoice number. The saved OCR reads 23 MAY 95 beside DATE and 1504500 beside INVOICE #. I left the human annotation unchanged for manual recheck. A subsequent export must use a new directory. Screenshot preparation remains separate. Assisted processing and verification from 18:16:24 to 18:17:17 IST excludes the user's manual review and earlier download recovery.

## 23 December 2026 · Review revision

I checked the saved Task 5 annotation against the development scan. The reviewer restored 1504500 and both date occurrences now read 1995-05-23. The lower INVOICE AMOUNT still has no total_amount box. I left all decisions to the reviewer. I exported nine submitted tasks via the local project JSON export endpoint to data/review-round-02.json. Only Task 5's results changed. I ran the documented label review and check-review commands with artifacts/review/round_02. All checks passed. Relative to the original predictions there are 16 unchanged regions, four corrections, one removal and nine additions. The first export is preserved. Verification from 18:28:07 to 18:28:43 IST excludes human review time.

## 23 December 2026 · Task 5 total and third review export

The first check at 21:45 IST found no submitted total. I verified the updated Task 5 submission at 21:52 IST. It added a total_amount region over the printed invoice amount at the bottom. The human string 29375 normalizes to 29375.00. The exported text is unchanged. I downloaded the nine submitted development pages using the local JSON export endpoint. I ran the documented label review command on data/review-round-03.json with --output artifacts/review/round_03 and ran label check-review on that directory. The log reproduced exactly. All 30 earlier decisions remain and the one new region brings the count to 31. The previous rounds remain available. Verification took 38 seconds through this entry, excluding the earlier login check and human review time. Captioned screenshot evidence remains a separate step.

## 24 December 2026 · Screenshot evidence

I resumed from commit 200c1d3 to organize the actual Label Studio screenshots and compare them to round 3. I found 22 full screenshots and excluded an unreadable 4 by 4 pixel capture at 17:54:56. I used local Tesseract to read screenshot text, inspected page layouts and compared the values, IDs and pixel coordinates with the saved change records. The [caption guide](evidence/label_studio/README.md) explains the selected examples. Task 5's last screenshot predates the new total and Task 6 shows an earlier date. I kept those images as history. Tasks 1, 2, 3, 4 and 8 cover loading, accepting, removing, editing text and boxes, and adding a missing field.

I ran `python -m uv run --locked python scripts/review_gallery.py --source "$HOME/OneDrive/Pictures/Screenshots"` and repeated the command with `--source data/review-evidence`. All 22 copies matched their source hashes. An offline Edge check loaded all 22 full-size images and captions across nine tasks. The [review validation command](evidence/label_studio/README.md#view-and-verify) reproduced the changes and all 21 unit tests passed. Images remain in ignored storage pending redistribution permission. No human labels changed.

Assisted time from 11:06:18 to 11:10:16 IST was 238 seconds before closing checks. [Session excerpt](agent_traces/review-evidence.jsonl). Next, resolve screenshot sharing permissions before public submission and check solution readiness separately. The solution remains unfrozen. No test data was accessed.

## 24 December 2026 · Pre-test freeze

Started at 11:16:02 IST. The user selected the existing refined_200 method with no further tuning. The [freeze configuration](artifacts/solution_freeze.json) records both methods, shared OCR, exact fields, model identity, normalization, confidence and scoring decisions and source hashes. Its introducing commit is the solution freeze. I added explicit manifest-based test routing and separate output locations. During development replay I restored accidentally omitted version imports and renamed a local counter that conflicted with the new manifest selector. Both failures occurred before freezing.

I ran uv lock --check, scripts/check_split.py, unit discovery, the private gallery check, label check-review on round_03 and validate plus score --check for the original development run and --trial refined_200. The split passed with 350 unique IDs and 203 groups. All 23 tests passed. All 296 development pages, 22 screenshots and nine reviewed pages verified. Development proposals and scores reproduced exactly for both methods. The screenshot files remain private pending permission. The demonstration is pending. Only split metadata was used for routing checks. I did not access held-out PDFs or reference files in this stage. Next, commit this freeze, process the test PDFs once for both methods, commit both prediction sets, then score.

## 24 December 2026 · Frozen evaluation and results

All times are IST. Git records the following order.

- 11:18:29. Froze the chosen solution, scoring, test commands and configuration in `92882581d1743b119614a66d6d1a4c4aa582236f`. The split remains `70f5ad4c386235446ff071fc05b455c0b6046afd`.
- 11:18:38. First held-out PDF access for this evaluation. Ran scripts/fetch_test.py pdf to check 150 manifest hashes and ocr --test at 11:18:40. Both methods require the same Tesseract model and settings, so they used one 54.487-second CPU pass. Three pairs of boxClipToRectangle and pixScanForForeground warnings appeared. All 245 pages yielded words, 39,589 in total. No page or PDF failed. The empty error log was generated by the run.
- Ran extract --test baseline then extract --test final. Extraction took 0.307 and 0.934 seconds respectively. Ran validate --test METHOD --predictions-only for each. Both produced one row per PDF in manifest order. Verified source and OCR fingerprints, then recorded the file hashes in [provenance](artifacts/test/provenance.json).
- 11:19:58. Committed both sets of predictions and shared OCR in `7974d4cedcb3fdcf55a43d70cfb97007e009300a`. There were no scoring outputs in that commit.
- 11:20:04. First reference access for evaluation via scripts/fetch_test.py annotation. Scored the baseline then the final run by 11:20:06. Ran full validation and score --check on each. Scores and document disagreements reproduced. See the [exact commands](README.md#reproduce-the-held-out-evaluation).
- Generated and checked the [paired comparison](reports/test_comparison.csv) using scripts/compare_test.py, a reporting script reading the saved outputs. The [report](reports/test_comparison.md) includes 471 references, value F1 of 51.08% versus 58.50%, joint F1 of 34.29% versus 50.24%, performance by field and layout, regressions and limitations. Only 12 final invoices had no disagreement. Dates were strongest. Amounts and purchase orders need careful review. No post-test extraction or scoring edits or tuning were made. I checked the frozen files against the freeze commit.

Assisted elapsed time for validation, freezing, evaluation and reporting was 7 minutes 11 seconds from 11:16:02 to 11:23:13, excluding closing Git checks. [Redacted public session events](agent_traces/frozen-evaluation.jsonl) preserve the pre-freeze errors, corrections and measured runs. Remaining submission work includes resolving screenshot distribution permissions and recording the user's demo.

## 24 December 2026 ? Submission audit after testing

I checked the original three-page assignment against the repository and prepared the [submission checklist](SUBMISSION.md) and [proposed demo outline](evidence/DEMO.md). The recording link and actual timestamps are pending. This pass was limited to documentation, Git checkout and ignore settings, and genuine trace excerpts. No model, predictions, scoring or extraction rules were changed.

I made a separate clone of 15335cb with git clone --no-local, ran python -m uv sync --locked, scripts/check_split.py, unittest discovery, scripts/review_gallery.py and scripts/compare_test.py. Both documented fetch commands reproduced the annotation fingerprints. Using validate and score --check, I reproduced the original development baseline, postal variant, all nine trials and both held-out results using saved OCR. I did not regenerate test predictions. On the review computer I checked all three export rounds with label check-review, verified 22 local screenshot copies and ran scripts/explore_dataset.py. The original clone changed 11 source hashes because Git on Windows expanded LF to CRLF. I pinned line endings in .gitattributes. A new clone at 0e2418a matched all 12 recorded source hashes and passed all 23 tests.

I checked the eight JSONL excerpts against the original local session by timestamp, event type, role and call ID. All 954 records matched those identifiers and the 412 tool call pairs were complete. The excerpts are redacted subsets. I added review and submission excerpts and documented their omissions. An initial web lookup formatting error was resolved by parsing the returned text. The privacy check screened the reachable Git history for common secret patterns, actual local Label Studio secrets, binary files and private paths. A URL match spanning multiple OCR tokens, an image-code literal and dependency paths were false positives. I found no exposed login secret or committed scan. Pattern checks cannot guarantee the absence of sensitive data. OCR contains contact details, so the text, history, screenshots and presentation need public sharing clearance. The [source notices](SUBMISSION.md#attribution-and-scope) distinguish the dataset license from scan rights. No remote was configured or pushed.

Assisted time from 11:27:17 to 11:34:08 IST was 6 minutes 51 seconds through this entry, excluding closing Git checks. The user still needs to confirm sharing permissions or an approved alternative, record the presentation, update the outline and publish when cleared.

## 25 December 2026 ? Local submission preparation

I rechecked the original assignment, split, saved test comparison and round 3 changes. All 23 unit tests passed. I assembled the 11 original screenshots for tasks 1, 2, 3, 4 and 8 with the indexed captions into a private, standalone HTML gallery. Each image matched the caption index hash and all 11 loaded offline in Edge. The gallery and draft submission message are under ignored data/private-handoff/. No predictions, rules or submitted reviews changed. Public sharing was deferred by request. Recording and publication remain pending. Assisted time was 15:53:01 to 15:54:00 IST through this entry.

## 25 December 2026 - Public review evidence

16:11 to 16:16 IST, about four minutes of evidence preparation and checks. Used a local offline browser gallery to show only the Label Studio control panels from 11 original captures across tasks 1, 2, 3, 4 and 8. Widened the visible panel after the first preview cut off some headings. Added task, page and time captions. Inspected all five comparisons for scans, thumbnails and account headers. The PNGs contain only image data and structural chunks.

Ran `python -m uv run --locked python scripts/review_gallery.py --source data/review-evidence` to verify all 22 hashes and nine page identities. Ran `python -m uv run --locked python -m cmul8_invoice_extraction.label check-review --output artifacts/review/round_03` to verify 296 page renders, 532 predictions, coordinate conversions, the export and change log. The frozen files matched 9288258. No review or model results changed.

The public comparisons show actions and selected values. Checking placement on a scan requires local images. No clearance was sought or assumed. The recording and its link are pending.

## 26 December 2026 - Recording and submission checks

18:32 to 18.38 IST for the recording review and repository checks. A signed-out request to YouTube returned the video title and a playable status. The local Zoom recording matched the duration. Sampled screen frames, editor headings and closing audio provided 16 navigation points. The recording exceeds the requested 15 minutes and includes account details in a browser tab and original scans. No blanket sharing clearance was established.

Used a clean local clone of 37038bb with the project Python environment. All 23 unit tests passed. The split check verified 200 development and 150 test documents across 203 groups. The saved comparison matched all five fields. The gallery checker verified 22 captions across nine review pages. Checked the relative links in the recording outline. Kept local presentation edits to two Python and two JSONL files outside the documentation changes.
