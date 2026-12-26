# CMUL8 invoice understanding and extraction

**Held-out results.** Across all 150 test invoices, normalized value F1 improved from 51.08% to 58.50%. Joint value and location F1 improved from 34.29% to 50.24%. The [comparison report](reports/test_comparison.md) covers failures, runtime and layout groups. See [per-field metrics](reports/test_comparison.csv) and [reproduction commands](#reproduce-the-held-out-evaluation).

| Checkpoint | Git commit | Contents |
|---|---|---|
| Frozen split | `70f5ad4c386235446ff071fc05b455c0b6046afd` | [Manifest](splits/manifest.csv) |
| Frozen solution | `92882581d1743b119614a66d6d1a4c4aa582236f` | [Settings and code hashes](artifacts/solution_freeze.json) |
| Test predictions before scoring | `7974d4cedcb3fdcf55a43d70cfb97007e009300a` | [Provenance and file hashes](artifacts/test/provenance.json) |

| Test method | Saved outputs | Evaluation |
|---|---|---|
| Original baseline | [Extractions](artifacts/test/baseline/extractions.jsonl), [boxes](artifacts/test/baseline/proposals.jsonl) | [Scores](artifacts/test/baseline/scoring/metrics.json), [disagreements](artifacts/test/baseline/scoring/disagreements.jsonl) |
| Frozen refined_200 | [Extractions](artifacts/test/final/extractions.jsonl), [boxes](artifacts/test/final/proposals.jsonl) | [Scores](artifacts/test/final/scoring/metrics.json), [disagreements](artifacts/test/final/scoring/disagreements.jsonl) |

The [process log](PROCESS.md) records the sequence of work. The [Zoom demonstration and timestamped outline](evidence/DEMO.md) cover the workflow and manual review. The [five review comparisons](evidence/label_studio/README.md#five-review-examples) show Label Studio panels without scans. See [submission and sharing limits](SUBMISSION.md).

**Human review, round 3.** The [captioned review guide](evidence/label_studio/README.md) maps 22 private screenshots to nine pages from seven development invoices. The [export](artifacts/review/round_03/export.json), [changes](artifacts/review/round_03/changes.jsonl) and [summary](artifacts/review/round_03/review.json) record 16 accepted proposals, four corrections, one rejection and ten additions. The reviewer added the Task 5 total after [round 2](artifacts/review/round_02/). [Round 1](artifacts/review/round_01/) and the original proposals remain available. Open `data/review-evidence/index.html` on the review computer.

**Recommended development run** — [refined_200](artifacts/development/baseline_v1_trials/refined_200/) reached 58.03% value F1 and 52.01% joint F1. It keeps the PO Box filter, rejects weights, searches by position, checks repeated answers on page 1 and expands tight rectangles. The [comparison report](reports/improvements.md) explains why we kept the 200 dpi OCR. The first baseline remains the default for reproducing earlier work.

## Check the development experiments

Run from the repository root after setup. Validation uses saved artifacts. Scoring and the comparison also need the local development annotations.

```powershell
python -m uv run --locked python -m cmul8_invoice_extraction.validate --trial refined_200
python -m uv run --locked python -m cmul8_invoice_extraction.score --check --trial refined_200
python -m uv run --locked python notebooks/04_improvements.py
python -m uv run --locked python -m unittest discover -s tests -v
```

To regenerate all nine new experiments from local development PDFs, use a fresh output path. The following commands save the two OCR inputs once and reuse them. Omit the first OCR command if that fresh workspace already contains baseline OCR. Writers refuse to replace existing files.

```powershell
$env:CMUL8_RUN_DIR = 'data/replay_v2'
python -m uv run --locked python -m cmul8_invoice_extraction.ocr
python -m uv run --locked python -m cmul8_invoice_extraction.ocr --clean
foreach ($trial in 'weight','clean','boxes','page','nearby','combined','combined_200','refined','refined_200') {
    python -m uv run --locked python -m cmul8_invoice_extraction.extract --trial $trial
    python -m uv run --locked python -m cmul8_invoice_extraction.score --trial $trial
    python -m uv run --locked python -m cmul8_invoice_extraction.validate --trial $trial
    python -m uv run --locked python -m cmul8_invoice_extraction.score --check --trial $trial
}
Remove-Item Env:CMUL8_RUN_DIR
```

## Original baseline

This is the first local OCR baseline for [Salesforce INV-CDIP](https://github.com/salesforce/inv-cdip). It reads every page with Tesseract, finds plausible answers near printed keywords and saves the words that support each answer. No external inference service is used.

The first development predictions were committed in `1596c1f` before scoring. The [postal address experiment](#postal-address-experiment) and subsequent development trials are separate from the test results.

## Development results

All 200 PDFs completed, covering 296 pages. The rules selected 535 answers from 990 proposed occurrences. Whole-run micro scores pool the counts across the five fields.

| Measure | Precision | Recall | F1 |
| --- | ---: | ---: | ---: |
| Normalized value | 53.08% | 42.77% | 47.37% |
| Value, page and box IoU ≥ 0.50 | 35.89% | 28.92% | 32.03% |

See the [baseline report](reports/development_baseline.md) for per-field scores, limitations and concrete errors. These are development measurements. They do not estimate held-out accuracy.

## Postal address experiment

The optional `--exclude-po-box` switch prevents postal boxes from supplying a purchase order keyword or mailbox number. It reuses the same 296 OCR pages and scoring rules. All other field selections are unchanged.

| Purchase order result | Original | Excluding postal boxes |
| --- | ---: | ---: |
| Correct / incorrect / missed | 10 / 100 / 51 | 16 / 39 / 45 |
| Value precision | 9.09% | 29.09% |
| Value recall | 16.39% | 26.23% |
| Value F1 | 11.70% | 27.59% |
| Joint precision | 7.27% | 23.64% |
| Joint recall | 13.11% | 21.31% |
| Joint F1 | 9.36% | 22.41% |

Across all five fields, micro value F1 rose from 47.37% to 50.70% and joint F1 from 32.03% to 34.44%. The filter retained all ten correct purchase orders and recovered six. Most of the benefit came from leaving 55 incorrect answers blank. On `mfmj0110`, mailbox number `25065` gave way to the correct order `329E`. On `ffcy0002`, removing `11000` exposed another wrong answer on page 2. Only 16 of 55 selected orders were correct, so review is still important.

After setup, check the [saved experiment](artifacts/development/baseline_v1_no_po_box/), [metrics](artifacts/development/baseline_v1_no_po_box/scoring/metrics.json) and [67 changed selections](reports/postal_changes.csv) with the [comparison cells](notebooks/03_postal_experiment.py). Scoring requires the local development annotations.

```powershell
python -m uv run --locked python -m cmul8_invoice_extraction.validate --exclude-po-box
python -m uv run --locked python -m cmul8_invoice_extraction.score --exclude-po-box --check
python -m uv run --locked python notebooks/03_postal_experiment.py
```

To regenerate in a fresh directory, first follow the full replay below. Before clearing `CMUL8_RUN_DIR`, rerun the extraction, scoring and validation commands with `--exclude-po-box` appended. Omit `--check` for the first scoring pass. The original commands still give the baseline.

## What the system looks for

I chose the five fields with the most annotated development invoices. The [field list](artifacts/chosen_fields.json) maps each output name to the original annotation label.

| Field | PDFs with a reference | Reason |
| --- | ---: | --- |
| `invoice_date` | 195 | Common date used to place invoices in an accounting period |
| `invoice_number` | 190 | Identifies the invoice and tests preservation of letters and leading zeros |
| `total_amount` | 129 | Records the full invoice charge |
| `amount_due` | 88 | Records the remaining payment, which can differ from the total |
| `purchase_order` | 61 | Links an invoice to an order and has more examples than tax or due date |

## Reproduce the exploration

The [development field exploration](scripts/explore_dataset.py) expects first-page PNGs from the original grouping pass. On a clean checkout, after the setup below, restore the development inputs and recreate just those 200 first pages using the frozen allowlist. This never regenerates the manifest. The later comparison cells need the saved outputs and development annotations. Run the following from the project root.

```powershell
python -m uv run --locked python scripts/fetch_development.py --pdfs
python -m uv run --locked python -c "import sys; sys.path.insert(0,'scripts'); from prepare import DATA, fingerprints; from cmul8_invoice_extraction.common import DEV; (DATA/'first_page').mkdir(exist_ok=True); print(sum(1 for doc in DEV if fingerprints(doc)))"
python -m uv run --locked python scripts/explore_dataset.py
```

## Run locally

I used Windows x64, Python 3.11.18 (project pin 3.11), uv 0.14.0, an Intel i7-13700H and 16 GB RAM. Six worker processes run on CPU. No GPU, API key or separate Tesseract executable was needed. The tested Windows wheel for tesserocr 2.13.0 bundles Tesseract 5.5.4 and Leptonica. Other systems may require native Tesseract and Leptonica development libraries if a wheel is unavailable. PyMuPDF 1.28.2 renders the scans. Dependencies are in [pyproject.toml](pyproject.toml) and [uv.lock](uv.lock).

Run these PowerShell commands from the repository root. On a machine with `uv` on PATH, `uv sync --locked` and `uv run` also work in place of `python -m uv`.

```powershell
python -m uv sync --locked
python -m uv run --locked python scripts/check_split.py
python -m uv run --locked python -m unittest discover -s tests -v
python -m uv run --locked python -m cmul8_invoice_extraction.validate
```

The validator works from the committed files with no scans, model or annotations. It checks the schemas, coverage, provenance, coordinates and selected values, and replays the keyword rules on saved words.

### Reproduce the scores without OCR

```powershell
python -m uv run --locked python scripts/fetch_development.py
python -m uv run --locked python -m cmul8_invoice_extraction.score --check
```

The first command obtains only missing development annotations and verifies their combined fingerprint. The second recomputes the scores and checks the saved results and every disagreement. It does not write predictions.

### Reproduce the entire baseline separately

Use a fresh output directory. The writers refuse to replace existing output files. The original results stay in Git.

```powershell
python -m uv run --locked python scripts/fetch_development.py --pdfs
$env:CMUL8_RUN_DIR = 'data/my-baseline-run'
python -m uv run --locked python -m cmul8_invoice_extraction.ocr
python -m uv run --locked python -m cmul8_invoice_extraction.extract
python -m uv run --locked python -m cmul8_invoice_extraction.score
python -m uv run --locked python -m cmul8_invoice_extraction.validate
Remove-Item Env:CMUL8_RUN_DIR
```

The first OCR run downloads the pinned [English fast model](https://github.com/tesseract-ocr/tessdata_fast/tree/87416418657359cb625c412a48b6e1d6d41c29bd) into ignored `data/tessdata/` and verifies its SHA-256. Once inputs are cached, processing is offline. The model identifies itself as `4.00.00alpha:eng:synth20170629` and uses [Apache 2.0](https://github.com/tesseract-ocr/tessdata_fast/blob/main/LICENSE). Its top-level serialized LSTM network reports 385,807 weights. The keyword and regex rules have no learned parameters. See [run metadata](artifacts/development/baseline_v1/run.json) for exact versions and checksums.

## Split and safeguards

The [manifest](splits/manifest.csv) and [similar pairs](splits/similar_pairs.csv) were frozen in `70f5ad4` before OCR. The source labeled list covers 350 IDs. I grouped visually similar first pages, ordered groups using the fixed seed `CMUL8-INV-CDIP-v1` and took a whole-group combination totaling 200 development PDFs. The remaining 150 are held out. The intent was to sample varied layouts and scan quality without using field values. There are no verified vendor or quality strata. [PROCESS.md](PROCESS.md) records decisions, timings and two borderline similarities found in a later check.

[common.py](src/cmul8_invoice_extraction/common.py) checks the manifest fingerprint, sizes, uniqueness and disjointness before building separate allowlists. Commands default to development. Explicit test options accept only the two frozen methods. No arbitrary IDs are accepted. The earlier full-corpus preparation scripts are outside this workflow. Keep PDFs, original references and images under ignored `data/`. Salesforce states [CC BY-NC 4.0](https://github.com/salesforce/inv-cdip#license) for INV-CDIP and points to [UCSF guidance](https://www.industrydocuments.ucsf.edu/help/copyright/) for underlying documents. Treat OCR text and traces as sensitive when considering redistribution. The repository is public. Full screenshot originals and page renders remain local.

## Repository guide

- [Dataset exploration](scripts/explore_dataset.py), [OCR inspection](notebooks/01_ocr_baseline.py) and [failure analysis](notebooks/02_error_analysis.py) use Python `# %%` cells. Run top to bottom in the project environment. The first uses the earlier local first-page PNGs. The other two use committed results only.
- [OCR](src/cmul8_invoice_extraction/ocr.py), [extraction](src/cmul8_invoice_extraction/extract.py), [scoring](src/cmul8_invoice_extraction/score.py), [validation](src/cmul8_invoice_extraction/validate.py) and [regression tests](tests/test_baseline.py) are separate.
- [Data contracts](DATA_CONTRACTS.md) describe the [schemas](schemas/), selection, normalization, coordinate conventions and scoring rules.
- [Saved words](artifacts/development/baseline_v1/ocr.jsonl), [error log](artifacts/development/baseline_v1/errors.jsonl), [document extractions](artifacts/development/baseline_v1/extractions.jsonl), [grounded proposals](artifacts/development/baseline_v1/proposals.jsonl) and [prediction fingerprints](artifacts/development/baseline_v1/predictions.json) belong to this baseline.
- [Scores](artifacts/development/baseline_v1/scoring/metrics.json) and [document disagreements](artifacts/development/baseline_v1/scoring/disagreements.jsonl) are separated from predictions. Original development references remain in `data/inv-cdip/annotation/`.
- [Agent traces](agent_traces/) contain redacted local session excerpts. [Review artifacts](artifacts/review/) and [screenshot captions](evidence/label_studio/captures.csv) are separate from predictions.

## Label Studio setup and replay

The [page builder and review processor](src/cmul8_invoice_extraction/label.py) use the locked project environment. The [configuration](label_studio/config.xml) connects each rectangle to one editable value. [Import JSON](label_studio/tasks.json) contains all 296 development pages and the 532 selected suggestions. The [original 1,000 candidates](artifacts/development/baseline_v1_trials/refined_200/proposals.jsonl) remain unchanged. Images, credentials and the SQLite database live only under ignored `data/`.

Use the existing setup instructions for the main Python 3.11 environment and development PDFs. On a new Windows checkout, run these commands from the repository root. Label Studio 1.23.2 uses its own [pinned environment](label_studio/requirements.txt) to avoid changing the extraction dependencies.

```powershell
python -m uv sync --locked
python -m uv run --locked python -m cmul8_invoice_extraction.label build
python -m uv run --locked python -m cmul8_invoice_extraction.label check
python -m uv venv --python 3.11 data/ls-env
python -m uv pip install --python data/ls-env/Scripts/python.exe -r label_studio/requirements.txt
.\data\ls-env\Scripts\python.exe label_studio/start.py
```

The [launcher](label_studio/start.py) starts a loopback-only server on port 8091. After a reboot run only the last line to reopen the saved database. Keep the terminal running. Once the login page responds, run the [import and live check](label_studio/import_project.py) in a second terminal.

```powershell
.\data\ls-env\Scripts\python.exe label_studio/import_project.py
```

The script creates a project and registers the image subdirectory. It only imports into an empty project and checks every saved prediction and image hash on repeat runs. Do not sync image storage or reimport tasks manually. Read the [contracts](DATA_CONTRACTS.md#label-studio-development-review) and [review guide](label_studio/REVIEW.md). Save revisions under a new round directory. Authorized screenshot evidence belongs in `evidence/label_studio/`.

## Reproduce the held-out evaluation

[Solution freeze](artifacts/solution_freeze.json) | [split manifest](splits/manifest.csv) | [shared OCR](artifacts/test/ocr/) | [baseline predictions](artifacts/test/baseline/) | [final predictions](artifacts/test/final/) | [comparison](reports/test_comparison.md)

Use the project environment and repository root. To check the saved predictions without downloading any invoices, run the two validation commands below. These check saved OCR, replay the rules and verify schemas and links to scores. To recompute scores, fetch only the 150 reference files from the pinned source and use `--check`. This does not run OCR or overwrite the reported scores.

```powershell
python -m uv run --locked python -m cmul8_invoice_extraction.validate --test baseline
python -m uv run --locked python -m cmul8_invoice_extraction.validate --test final
python -m uv run --locked python scripts/fetch_test.py annotation
python -m uv run --locked python -m cmul8_invoice_extraction.score --test baseline --check
python -m uv run --locked python -m cmul8_invoice_extraction.score --test final --check
```

For a full replay, choose a new ignored directory in PowerShell. Both methods use the same page images, OCR settings and model, so the 200 dpi OCR pass is shared. Save and validate both prediction sets before accessing labels. The following writes separate replay artifacts. Stop if a command fails. The checked-in test results are write-protected by exclusive file creation.

```powershell
$env:CMUL8_TEST_DIR = 'data/test-replay-01'
python -m uv run --locked python scripts/fetch_test.py pdf
python -m uv run --locked python -m cmul8_invoice_extraction.ocr --test
foreach ($method in 'baseline','final') {
    python -m uv run --locked python -m cmul8_invoice_extraction.extract --test $method
    python -m uv run --locked python -m cmul8_invoice_extraction.validate --test $method --predictions-only
}
python -m uv run --locked python scripts/fetch_test.py annotation
foreach ($method in 'baseline','final') {
    python -m uv run --locked python -m cmul8_invoice_extraction.score --test $method
    python -m uv run --locked python -m cmul8_invoice_extraction.validate --test $method
}
Remove-Item Env:CMUL8_TEST_DIR
```

Run `python -m uv run --locked python scripts/compare_test.py` to verify the [comparison CSV](reports/test_comparison.csv) against the committed outputs without running OCR or loading annotations. See [data contracts](DATA_CONTRACTS.md#frozen-test-evaluation) for fingerprints.
