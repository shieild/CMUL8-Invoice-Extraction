# First OCR baseline · development only

The system found 284 correct values among 535 selected predictions. Requiring the right location reduced that to 192. Invoice dates had the highest F1. Purchase orders were the weakest field, with only 10 correct values out of 110 selections. The results support human checking, especially for identifiers and amounts.

## Run

All 200 attempted documents completed and were scored. There were zero failed documents or blank OCR pages. Tesseract returned 69,042 words on 296 pages. The rules proposed 990 occurrences on all pages combined, including 175 on later pages. Of 535 selected answers, 20 came from later pages. Seven documents had no selected answer and still have records.

Windows CPU, six workers, zero GPU memory used. The initial run spent 65.873 seconds on OCR and 0.574 seconds on extraction (66.447 seconds combined). These timings exclude setup, validation and scoring. A separate replay took 65.590 and 0.570 seconds respectively and reproduced the same predictions and scores. See [run settings](../artifacts/development/baseline_v1/run.json) and [prediction hashes](../artifacts/development/baseline_v1/predictions.json).

## Normalized value

| Field | Correct | Incorrect | Missed | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| invoice_date | 97 | 26 | 99 | 78.86% | 49.49% | 60.81% |
| invoice_number | 99 | 67 | 91 | 59.64% | 52.11% | 55.62% |
| total_amount | 42 | 45 | 87 | 48.28% | 32.56% | 38.89% |
| amount_due | 36 | 13 | 52 | 73.47% | 40.91% | 52.55% |
| purchase_order | 10 | 100 | 51 | 9.09% | 16.39% | 11.70% |
| **Micro** | **284** | **251** | **380** | **53.08%** | **42.77%** | **47.37%** |

## Correct value, page and box IoU ≥ 0.50

| Field | Correct | Incorrect | Missed | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| invoice_date | 72 | 51 | 124 | 58.54% | 36.73% | 45.14% |
| invoice_number | 65 | 101 | 125 | 39.16% | 34.21% | 36.52% |
| total_amount | 20 | 67 | 109 | 22.99% | 15.50% | 18.52% |
| amount_due | 27 | 22 | 61 | 55.10% | 30.68% | 39.42% |
| purchase_order | 8 | 102 | 53 | 7.27% | 13.11% | 9.36% |
| **Micro** | **192** | **343** | **472** | **35.89%** | **28.92%** | **32.03%** |

The 664 references include both dates on one invoice. A wrong answer can be an incorrect prediction and leave a reference missed. See [scoring rules](../DATA_CONTRACTS.md#normalization-and-scoring) and [machine-readable metrics](../artifacts/development/baseline_v1/scoring/metrics.json).

## Where it failed

The [disagreements](../artifacts/development/baseline_v1/scoring/disagreements.jsonl) contain 571 document-field issues in 198 PDFs. The categories below assign one reason per affected field. They are diagnostics, separate from the metric counts.

| Cases | What happened | Evidence |
| ---: | --- | --- |
| 216 | Possible OCR or segmentation problem | On `ffcy0002`, Tesseract read `47795` in the box for invoice `17795`. This category also catches formatting differences and words whose centers fall outside the box. |
| 108 | Readable answer missed by the rules | On `ffcy0002`, OCR read `$15,726.56`. The line says `TOTAL. DUE` and the rules left amount due empty. |
| 55 | Wrong answer chosen despite readable text | On `fklk0189`, the rule selected `11864.00` next to `TOTAL GROSS WT` and `KGS`. The annotated total is `62000.00`. |
| 100 | Predicted a field with no supplied reference | 61 of these predictions were purchase orders. The benchmark treats them as false positives. A missing label does not establish whether a value appears elsewhere in the PDF. |
| 87 | Correct value and page but insufficient box overlap | On `ffyb0108` the correct date was read. The OCR box `[1161,354,1308,375]` sits inside `[1153,347,1313,387]` but covers only 48.23% of it. Across 26 cases IoU was zero, consistent with selecting a different occurrence. |
| 5 | Correct value on a different page | On `fflw0037`, invoice number `309445389` was selected on page 2. The reference is on page 1. |

Another clear ambiguity is `PO BOX 11000` on `ffcy0002`. The purchase order rule returned the mailbox number. In a check of four preceding words through one following word, 65 of the 110 selected purchase orders had the substring `BOX` nearby. This is a warning sign, not a count of confirmed address mistakes.

## Document breakdown

| Slice | Documents | Value F1 | Joint F1 |
| --- | ---: | ---: | ---: |
| Single page | 155 | 46.14% | 33.08% |
| Multiple pages | 45 | 51.43% | 28.57% |
| Visually linked to another PDF | 105 | 48.03% | 32.61% |
| Singleton | 95 | 46.48% | 31.25% |

The page-count and visual-group comparisons overlap. The release does not supply verified vendor labels. Image similarity gives only a rough view of layout repetition. No rules were adjusted after scoring.
