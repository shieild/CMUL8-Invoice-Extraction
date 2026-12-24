# Held-out INV-CDIP evaluation

The final rules found 28 more correct values and 64 more correct values with acceptable locations than the original baseline. **Human review remains necessary.** Only 12 of 150 invoices had no recorded disagreement with the final method, up from six. Seven final records had no selected answer at all.

## What was measured

The [split](../splits/manifest.csv) was fixed in `70f5ad4`. The [solution](../artifacts/solution_freeze.json) was frozen in `9288258` at 11:18:29 IST on 24 December 2026. Both [prediction sets and their fingerprints](../artifacts/test/provenance.json) were committed in `7974d4c` at 11:19:58 IST. The test evaluation first opened references at 11:20:04 IST. No extraction, normalization, ranking or scoring rules changed after the freeze.

Both methods processed all 150 PDFs and 245 pages. The same 39,589 OCR words fed the original keyword baseline and the development-selected refined_200 rules. No review edits were applied. The baseline produced 764 candidates and chose 363. The final method produced 748 and chose 353. Each record retains five fields with nulls for missing answers.

The frozen scorer counts 471 reference occurrences. A wrong prediction on a populated field counts as both incorrect and missed. Joint credit requires the correct normalized value on the same page with intersection over union of at least 0.50. Scores below pool counts across fields before division.

| Method | Measure | Correct | Incorrect | Missed | Precision | Recall | F1 |
|---|---|---:|---:|---:|---:|---:|---:|
| Baseline | Value | 213 | 150 | 258 | 58.68% | 45.22% | 51.08% |
| Final | Value | 241 | 112 | 230 | 68.27% | 51.17% | 58.50% |
| Baseline | Joint | 143 | 220 | 328 | 39.39% | 30.36% | 34.29% |
| Final | Joint | 207 | 146 | 264 | 58.64% | 43.95% | 50.24% |

Value F1 gained 7.42 percentage points. Joint F1 gained 15.95 points. Comparing the same invoice and field across runs gives 29 value gains and one loss, plus 71 joint gains and seven losses. The final method reduced cases with correct text but poor box overlap from 68 to 33 and wrong-page matches from two to one.

## F1 by field and document group

| Field | References | Baseline value | Final value | Baseline joint | Final joint |
|---|---:|---:|---:|---:|---:|
| Invoice date | 147 | 64.20% | 70.97% | 47.74% | 66.13% |
| Invoice number | 147 | 60.08% | 63.74% | 42.59% | 56.41% |
| Total amount | 94 | 44.03% | 46.43% | 17.61% | 28.57% |
| Amount due | 59 | 39.02% | 45.24% | 29.27% | 40.48% |
| Purchase order | 24 | 11.49% | 31.37% | 6.90% | 27.45% |

Dates are the most useful suggestions. Purchase orders improved most in F1, but only 8 of 27 proposed orders matched. With just 24 references this result is sensitive to a few cases. Total amount precision fell from 53.85% to 52.70% even as recall rose. Reviewers should verify the printed amount and its label before relying on it for payment.

| Group | PDFs | Baseline value | Final value | Baseline joint | Final joint |
|---|---:|---:|---:|---:|---:|
| Single page | 121 | 52.13% | 58.84% | 34.76% | 51.52% |
| Multiple pages | 29 | 47.19% | 57.14% | 32.58% | 45.24% |
| Linked by visual similarity | 85 | 56.42% | 63.97% | 40.00% | 57.14% |
| Singleton | 65 | 44.01% | 51.27% | 26.74% | 41.13% |

Page count and similarity are two separate ways to group the same PDFs. The 83 visual groups are a layout proxy. The manifest lacks verified vendor identities. Repeated layouts within the test set can influence the aggregate, so these results do not establish performance on unseen vendors.

## Examples and limitations

- On `fflb0108` both runs selected the same date words. The original rectangle scored 0.35064 overlap. The expanded rectangle passed. On `fhkc0141` the final date still scored only 0.35117.
- On `thgp0041` the final rules chose 767.00 for amount due, losing the baseline's correct 864.05. On `rqkh0042` the correct total 44.40 came from page 2 and lost location credit.
- On `fhfy0085` the OCR at the reference read 9900002-1N for 9900001-IN. On `fhhh0144` the OCR contained August 10, 1984 but no invoice date was selected. The final diagnostics include 131 possible recognition or segmentation errors, 80 missed readable values, 19 wrong selections and 37 predictions without a matching field label. These categories depend on which words fall inside each annotation.
- INV-CDIP provides page-one reference boxes here. Later pages were processed, but their other text has unknown coverage. Treating missing field labels as absent may penalize genuine unannotated answers. The test compares the complete frozen methods. Individual rule effects were investigated only on [development data](improvements.md).

## Compute and records

Both runs attempted, completed and scored 150 documents with zero failures. Shared CPU OCR took 54.487 seconds. Extraction took 0.307 seconds for the baseline and 0.934 seconds for the final method. Including OCR once per independent run gives 54.794 and 55.421 seconds. These times exclude scoring and validation. Peak GPU memory was 0 MiB. Three pairs of native image warnings appeared. All 245 pages returned nonempty word lists and the [page error log](../artifacts/test/ocr/errors.jsonl) is empty.

See the [per-field counts and metrics](test_comparison.csv), [baseline scores](../artifacts/test/baseline/scoring/metrics.json), [baseline disagreements](../artifacts/test/baseline/scoring/disagreements.jsonl), [final scores](../artifacts/test/final/scoring/metrics.json), [final disagreements](../artifacts/test/final/scoring/disagreements.jsonl) and [replay instructions](../README.md#reproduce-the-held-out-evaluation).

## Future work

In a separate development experiment, I would compare the current amount rules with a method that matches captions to amounts in the same table column. I would track false positives on documents with repeated totals and check that improved recall does not reduce precision. The frozen results above would stay unchanged. An independent evaluation would require fresh held-out data.
