# CMUL8 Zoom demonstration

**Recording link pending.** No video has been recorded or shared yet.

## Proposed 15-minute outline

Replace these planned times with the actual recording timestamps before submission. Use the live project and explain decisions in your own words. Keep the camera and shared screen visible together.

| Time | Show | Explain |
|---|---|---|
| 00:00–01:00 | [Project overview](../README.md) and [chosen fields](../artifacts/chosen_fields.json) | What a reviewer needs from an invoice and why these five fields were chosen. |
| 01:00–02:30 | [Split](../splits/manifest.csv), [similar pairs](../splits/similar_pairs.csv) and [split check](../scripts/check_split.py) | How grouping kept visually similar invoices together and how the split was frozen. |
| 02:30–04:00 | [Baseline exploration](../notebooks/01_ocr_baseline.py), [OCR](../src/cmul8_invoice_extraction/ocr.py) and [extraction](../src/cmul8_invoice_extraction/extract.py) | Follow one document from page rendering to OCR words, rectangles and a selected value. |
| 04:00–05:45 | [Failure analysis](../notebooks/02_error_analysis.py), [rules](../src/cmul8_invoice_extraction/improvements.py) and [development trials](../reports/improvements.md) | Explain a postal-box error, keyword search, padding and why the slower cleaned OCR was dropped. |
| 05:45–07:00 | [Contracts](../DATA_CONTRACTS.md), [schemas](../schemas/) and [import tasks](../label_studio/tasks.json) | Show one JSONL record, an unselected candidate, a missing value and a pixel-to-percentage conversion. |
| 07:00–10:00 | [Review guide](label_studio/README.md), the five scan-free comparisons and [changes](../artifacts/review/round_03/changes.jsonl) | Walk through acceptance, rejection, replacing a region, correcting text and a rectangle, and adding a missed total. Compare original and saved IDs. |
| 10:00–12:00 | [Freeze](../artifacts/solution_freeze.json), Git history, [prediction fingerprints](../artifacts/test/provenance.json), [scorer](../src/cmul8_invoice_extraction/score.py) | Show that prediction saving preceded scoring. Explain normalized matching, page checks, IoU and one-to-one matching. Run the saved comparison. |
| 12:00–13:45 | [Held-out results](../reports/test_comparison.md) and [per-field metrics](../reports/test_comparison.csv) | Compare both methods, one regression, the limits of first-page labels and where humans must still verify proposals. |
| 13:45–15:00 | [Work log](../PROCESS.md) and [Codex session evidence](../agent_traces/README.md) | Explain AI assistance, personal decisions, verification, remaining limitations and a future experiment. |

## Before sharing

For the review segment, enlarge each public panel comparison. Explain that scan alignment is verified locally. Keep the full screenshot gallery closed.

Check that the recording shows both video and screen throughout. Close notifications and private tabs. Sign in before recording. Keep passwords, terminal history, personal folders and any material without sharing permission out of view. Test playback and access as a reviewer without your account. Replace the pending line above with the authorized recording link.
