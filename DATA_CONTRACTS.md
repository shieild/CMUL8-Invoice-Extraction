# Invoice extraction data contracts

The development baseline paths are relative to [the saved run](artifacts/development/baseline_v1/). JSONL is UTF-8, one complete object per line, no enclosing array or trailing commas. The validator checks each object using JSON Schema Draft 2020-12 and then checks relationships across files.

```powershell
python -m uv run --locked python -m cmul8_invoice_extraction.validate
python -m uv run --locked python -m cmul8_invoice_extraction.score --check
```

Validation needs only saved outputs and project files. Scoring additionally needs the 200 original development JSONs. See [setup](README.md) for the development-only fetch command. Neither command performs recognition.

## Inputs and identity

- [Frozen manifest](splits/manifest.csv) commit `70f5ad4c386235446ff071fc05b455c0b6046afd`, SHA-256 `0c679e408e4a6b3f776eb64ea143fb1de6cb61b65de3297e5ef50a24ab815c35`. Each ID is four lowercase letters and four digits. The SHA check pins the complete ID set, split, PDF hashes and page counts. Only rows from the requested split can supply input paths. Development is the default.
- [Field mapping](artifacts/chosen_fields.json) · [schema](schemas/chosen_fields.schema.json). Five fixed names, corresponding case-sensitive dataset labels and reasons. A missing prediction is JSON `null`. A zero amount is a string value, never a missing prediction.
- [Run metadata](artifacts/development/baseline_v1/run.json) · [schema](schemas/run.schema.json). Source and model fingerprints, versions, UTC start time, rendering settings, CPU worker count, processing seconds and document counts. [Prediction metadata](artifacts/development/baseline_v1/predictions.json) · [schema](schemas/predictions.schema.json) holds extraction duration, counts and output hashes. The writers use exclusive creation to protect prior results.

## Page OCR

[ocr.jsonl](artifacts/development/baseline_v1/ocr.jsonl) · [schema](schemas/ocr_page.schema.json)

One row per page in manifest order, keyed by `(id, page)`. Page numbering starts at 1. PyMuPDF renders a grayscale bitmap at 200 dpi. Tesseract uses English LSTM only, automatic page segmentation and no orientation detection. Each successful page contains width, height, a null error and ordered words. Join words with spaces and start a new line when the block.paragraph.line identifier changes. No PDF text layer or reference text is used as OCR input.

Each word carries its exact trimmed text, line identifier, box and Tesseract confidence rounded to two decimals on a 0–100 scale. Confidence is descriptive. There is no confidence threshold or calibrated proposal probability. A page with no readable words can have an empty list. If a PDF cannot open, all of its expected pages receive errors. A page exception produces an error row for that page. [errors.jsonl](artifacts/development/baseline_v1/errors.jsonl) repeats only failed rows and has zero lines in this run. Any page error makes the PDF a failed document. Remaining readable pages still contribute and the extraction row is retained.

## Document output

[extractions.jsonl](artifacts/development/baseline_v1/extractions.jsonl) · [schema](schemas/extraction.schema.json)

Exactly one object per development PDF with all five keys. This real first record shows that a proposed answer can be wrong.

```json
{"id":"ffcy0002","filename":"ffcy0002.pdf","fileurl":"https://ucsf-idl-dataset.s3.us-east-1.amazonaws.com/f/f/c/y/ffcy0002/ffcy0002.pdf","fields":{"invoice_date":null,"invoice_number":null,"total_amount":"15726.56","amount_due":null,"purchase_order":"11000"}}
```

## Grounded proposals

[proposals.jsonl](artifacts/development/baseline_v1/proposals.jsonl) · [schema](schemas/proposal.schema.json)

One row per proposed occurrence, including rejected alternatives. The first real proposal corresponds to the purchase order above.

```json
{"proposal_id":"ffcy0002-p1-purchase_order-56-57","id":"ffcy0002","field":"purchase_order","value":"11000","raw":"11000","page":1,"box":[307,449,361,473],"width":1600,"height":2100,"word_span":[56,57],"keyword":"PO","rule":"right","distance":1,"version":"tesseract-rules-v1","selected":true}
```

- A proposal ID combines document ID, page, field and word span. `word_span` uses zero-based indices on that page, including the first and excluding the last index. Here the evidence is word 56. `raw` is the matched text after token-edge cleanup. The word records retain the original OCR punctuation.
- Regexes identify dates in one or three words, amounts with two decimal places and identifiers containing a digit. For each keyword, candidates come from the next six tokens in the same line or the area immediately below the label, within 4.5% of page height and 13% of page width from its left edge.
- A right-hand candidate's distance counts intervening words. Below uses 6 plus the vertical gap divided by page height and absolute horizontal offset divided by width. Lower wins. Multiple keywords supporting the same field and span collapse to the closest one. Repeated values at different positions stay separate.
- Choose the earliest page that has a candidate, then the smallest distance, then earliest word span. This intentionally simple rule can favor a wrong early answer. Exactly one occurrence per non-null document field has `selected=true`. The scorer never substitutes a better alternative using reference data.

### Postal-box experiment

The optional version `tesseract-rules-v1-no-po-box` writes records, proposals, prediction metadata and scoring results under the sibling directory [baseline_v1_no_po_box](artifacts/development/baseline_v1_no_po_box/). Its required `ocr_sha256` links to the unchanged baseline OCR and run metadata. Reported OCR seconds describe the shared source run. The new extraction itself took 1.304 seconds. Proposal IDs are unique within a run. Use version plus proposal ID when comparing across runs.

Before pairing purchase-order keywords and values, the rule marks a postal phrase and its optional numeric mailbox ID on the same OCR line. It handles punctuation, case, `P.O.`, `Post Office`, and OCR variants such as `B0X`, `Bax` and `BOK`. Only marked words are excluded for this field. Other matches on the line or on later pages remain eligible. It does not handle all street addresses or postal phrases split across OCR lines.

[postal_changes.csv](reports/postal_changes.csv) contains changed selected proposal IDs only. Each row identifies the document and the before/after proposal, normalized value and scoring outcome. Empty cells mean no selection. Outcomes are `blank`, `wrong`, `value_only` and `joint`. The [comparison notebook](notebooks/03_postal_experiment.py) verifies the rows against both saved runs.

### Coordinates

All OCR and proposal boxes use integer image pixels `[x1, y1, x2, y2]` from the top left, increasing right and down. Right and bottom are exclusive. Take the smallest rectangle enclosing the supporting words. Require positive area within the declared page dimensions.

The supplied reference `image_dims` string encodes `[height, width, channels]`. For scoring, multiply both reference x coordinates by rendered width / reference width and both y coordinates by rendered height / reference height. Keep floating-point precision through comparison. A future Label Studio rectangle on the same image would use percentages `x=100*x1/width`, `y=100*y1/height`, `width=100*(x2-x1)/width` and `height=100*(y2-y1)/height`, with zero rotation. Task imports and human review are outside this baseline.

## Normalization and scoring

[metrics.json](artifacts/development/baseline_v1/scoring/metrics.json) · [schema](schemas/metrics.schema.json) · [disagreements.jsonl](artifacts/development/baseline_v1/scoring/disagreements.jsonl) · [schema](schemas/disagreements.schema.json)

Apply the same normalization to each supplied answer and matched candidate. Strip surrounding whitespace and uppercase text. Identifiers lose whitespace and leading number signs while retaining internal slashes, hyphens and leading zeros. Money loses dollar signs, commas and whitespace. Parse a decimal number and format to two places. Dates accept US month/day/year, ISO year/month/day and selected English month names. Numeric two-digit years follow Python's `%y` convention (00–68 map to 2000–2068). Successful dates use `YYYY-MM-DD`. Unparsed dates or amounts keep trimmed uppercase text. See [the exact formats](src/cmul8_invoice_extraction/extract.py).

- Score the saved, selected answer against the same document and field. A normalized equality earns one value match. Joint credit also requires the correct page and intersection area divided by union area (IoU) of at least 0.50. Among equal references choose the best overlap on the correct page. No prediction or reference receives credit twice within a metric. The two separate invoice date annotations on one PDF both count, so 663 populated document-field combinations yield 664 reference occurrences.
- A present answer with no matching reference counts as incorrect. Every unmatched reference counts as missed. A wrong answer to a present field therefore costs both. Missing output with no reference earns no credit or penalty. Metrics use precision = correct / predictions, recall = correct / references, F1 = twice correct / (predictions + references). A zero denominator yields zero. Micro scores pool counts before division.
- The benchmark treats an omitted chosen label in a supplied annotation as absent for **document-level scoring**. This can penalize a genuine unannotated value. Missing reference files or blank tagged answers stop scoring. Page 2 onward has unknown page-level coverage. No extra negative references are invented for those pages. An answer from a later page can earn value credit against page one, but cannot earn joint credit. Failed PDFs remain in the denominator.
- Disagreement records include every document, with an empty list when fully matched. A failed field includes the selected proposal ID or null, predicted value, page, box, scaled references, OCR text inside the reference boxes, same-page matched-value IoU and a diagnostic reason. The text diagnostic uses word centers. It helps distinguish selection failures from possible OCR or segmentation problems. It does not influence the predictions or metrics.

## Development trial extensions

The baseline definitions above still apply except for these explicit changes. Each [trial](artifacts/development/baseline_v1_trials/) has a separate directory, a `rules-v2-<trial>` version and a predictions file linking to its OCR by SHA-256. The [feature list](src/cmul8_invoice_extraction/common.py) maps trial names to rules. All include postal exclusion. The clean, combined and refined runs read `clean_ocr` at 300 dpi after Gaussian smoothing and Otsu thresholding. Others read the original 200 dpi OCR. Coordinates always refer to the source raster, so compare rectangles only after scaling.

- With boxes enabled, expand the union of the source words on all sides by max(1, round(0.20 ? union height)) pixels. Clip the result to the page. Validation recomputes it.
- A `nearby` proposal uses physical alignment, label specificity and distance. Old right/below candidates remain fallbacks with one added to their cost. The cheapest candidate per field and span survives. Lower page numbers still rank first. Distances are ranking costs, not probabilities.
- A `repeat` on page 1 carries the later keyword and a `source_proposal_id` pointing to its later match. The box and half-open word span come from page 1. A normalized match is required. An absent match leaves the later answer in place.
- In the refined runs, raw candidate text can join two consecutive same-line words across a decimal break. The span includes both original words. The [rules](src/cmul8_invoice_extraction/improvements.py) run without annotations. Full replay checks proposals and selections. Scoring, page coverage and missing-value conventions stay unchanged.

## Label Studio development review

The [task array](label_studio/tasks.json) uses the [task schema](schemas/label_task.schema.json) per item. The stable key is the actual document ID plus `-p` and its one-based page. The server assigns numeric task IDs separately. Data includes page dimensions, the PNG hash, a local image URL, title and review queue. Images use the exact 200 dpi grayscale PyMuPDF render and the PDF hashes from the frozen development allowlist. Each task has zero or one prediction group. Only selected occurrences appear in the interface. A page with no prediction is still a real task. No reference answers are imported.

For image size W ? H and pixel box [x1,y1,x2,y2], percentages are 100 times [x1/W, y1/H, (x2?x1)/W, (y2?y1)/H]. The top left is the origin. Export adds percentage widths and heights before scaling and rounding each edge to the nearest pixel. Rotation is unsupported. One rectangle and one per-region text result share the proposal ID. Field names match the extraction, including normalized string values. The `label check` command in [README](README.md#label-studio-setup-and-replay) verifies every page, image hash, selection and pixel round trip.

The [full JSON export schema](schemas/review_export.schema.json) applies per task. The [processor](src/cmul8_invoice_extraction/label.py) requires original task metadata, unique task IDs and page keys. Unsubmitted and cancelled pages do not contribute. More than one active annotation, incomplete regions and unmatched metadata stop processing. A submitted empty result explicitly removes all suggestions. A blank page with no originals can have zero decisions. Completed keys are recorded in review.json with input hashes and the number of changes.

Each [change row](schemas/review_change.schema.json) in changes.jsonl links a numeric task and annotation to a document, page, region ID and original proposal ID. Each non-null before/after state includes field, text and pixel box. The action is inferred from the final submission, not an individual button click. The same region ID with identical content is accepted. A changed label, text or box is corrected. A removed region is rejected with null after. A new region is added with null proposal ID and before. Redrawing or moving between page tasks yields removal and addition. Review data stays page-specific and never replaces extraction JSONL.

[Export instructions](label_studio/REVIEW.md#after-your-manual-review) preserve the downloaded bytes as export.json in a fresh review directory. The check-review command replays changes and verifies the summary. [Round 3](artifacts/review/round_03/) contains the latest real submissions. The [screenshot index](evidence/label_studio/captures.csv) links original filenames and SHA-256 hashes to task, document, one-based page, stage and caption. Intermediate edits may differ from the submitted annotation. Text includes any trailing line breaks entered during review. Structural validation does not establish that dates or field assignments are correct. The [temporary synthetic tests](tests/test_label.py) only exercise code paths.

## Frozen test evaluation

The test path uses the same five fields, one-based pages, pixels, normalization, ranking and one-to-one scoring conventions described above. [Frozen configuration](artifacts/solution_freeze.json) records model settings and source hashes. [Test provenance](artifacts/test/provenance.json) links the solution and split commits and the hashes of both prediction sets and their common input. Source fingerprints use original working-tree bytes. Git checkouts with different line endings can give different source hashes. JSON and JSONL files are pinned to LF.

- `artifacts/test/ocr/` holds the shared run, words and page errors. The run version identifies the baseline OCR pipeline. Its split is test. 150 ordered test IDs and the declared pages are required. The validator replays selection and geometry rules without reading labels.
- `artifacts/test/{baseline,final}/` each contain predictions.json, extractions.jsonl, proposals.jsonl and scoring/{metrics.json,disagreements.jsonl}. The final prediction metadata also references the shared OCR hash. Both methods use the existing [schemas](schemas/). The scorer checks the partition, version and file hashes for both methods before reading test references.
- `reports/test_comparison.csv` has one row per field or pooled micro result and measure. Gains and losses count document-field pairs switching match status. F1 deltas are percentage points calculated from stored six-place scores. All other rate columns are fractions. The [reporting script](scripts/compare_test.py) reads the committed results only.
- [Test restoration](scripts/fetch_test.py) uses the pinned release from scripts/download.py and verifies PDF hashes individually. For this evaluation the SHA-256 of raw annotation files concatenated in manifest test order is `9c3a24d985010b3375e6dcec8000d31e317d3f2e537c8ee29864761f1b7672aa`. Compare it to the printed digest before reproducing scores. Original annotations and scans stay under ignored data/inv-cdip/.
