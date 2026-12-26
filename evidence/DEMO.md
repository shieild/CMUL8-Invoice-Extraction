# CMUL8 invoice extraction demonstration

[Watch the Zoom recording on YouTube](https://youtu.be/Kb6n6Hsh8vo) ? 26 December 2026 ? approximately 27 minutes 39 seconds

The links jump to examples in the recording. Times are rounded to sampled moments within each section.

| Jump to | Topic and related files |
|---|---|
| [00:05](https://youtu.be/Kb6n6Hsh8vo?t=5s) | Assignment brief and invoice understanding task |
| [01:20](https://youtu.be/Kb6n6Hsh8vo?t=80s) | Example PDFs and layouts, including a multipage invoice |
| [05:05](https://youtu.be/Kb6n6Hsh8vo?t=305s) | GitHub view of [similarity pairs](../splits/similar_pairs.csv) and the [split manifest](../splits/manifest.csv) |
| [06:20](https://youtu.be/Kb6n6Hsh8vo?t=380s) | Manifest in VS Code, with [similarity groups](../scripts/check_split.py) and pair records at 07:20 |
| [08:50](https://youtu.be/Kb6n6Hsh8vo?t=530s) | [Five selected fields](../artifacts/chosen_fields.json) and development coverage |
| [11:20](https://youtu.be/Kb6n6Hsh8vo?t=680s) | [Rendering and Tesseract recognition](../src/cmul8_invoice_extraction/ocr.py#L41) |
| [12:35](https://youtu.be/Kb6n6Hsh8vo?t=755s) | [OCR output](../artifacts/development/baseline_v1/ocr.jsonl) for the development baseline |
| [13:35](https://youtu.be/Kb6n6Hsh8vo?t=815s) | [Choosing field values](../src/cmul8_invoice_extraction/extract.py#L138) |
| [14:35](https://youtu.be/Kb6n6Hsh8vo?t=875s) | [Baseline extraction records](../artifacts/development/baseline_v1/extractions.jsonl) and source example at 15:50 |
| [18:35](https://youtu.be/Kb6n6Hsh8vo?t=1115s) | [Refined development trial](../artifacts/development/baseline_v1_trials/refined/extractions.jsonl) in the editor |
| [20:35](https://youtu.be/Kb6n6Hsh8vo?t=1235s) | [Label Studio review](label_studio/README.md) with side-by-side views for lfdl0024 and then hzpn0004 |
| [21:50](https://youtu.be/Kb6n6Hsh8vo?t=1310s) | Label Studio task list and reviewed pages |
| [22:35](https://youtu.be/Kb6n6Hsh8vo?t=1355s) | Development output and Git history in VS Code |
| [25:30](https://youtu.be/Kb6n6Hsh8vo?t=1530s) | [Comparing trials](../reports/improvements.md), freezing the solution and saving predictions for 150 test invoices |
| [26:00](https://youtu.be/Kb6n6Hsh8vo?t=1560s) | Test comparison and [verification](../reports/test_comparison.md) |
| [26:30](https://youtu.be/Kb6n6Hsh8vo?t=1590s) | [Codex assistance](../agent_traces/README.md), personal decisions and manual corrections |

## Results and reproducibility

The editor shows a development trial named `refined`. The [frozen solution](../artifacts/solution_freeze.json) uses `refined_200`. The repository preserves one JSON object per line even where an example is expanded in the editor.

The freeze commit was `9288258`. Both prediction sets were committed in `7974d4c` before scoring in `15335cb`. On the held-out data, value F1 rose from 51.08% to 58.50% and joint F1 from 34.29% to 50.24%. See the [full comparison](../reports/test_comparison.md) for errors and limitations, and the [data contracts](../DATA_CONTRACTS.md) for the output formats.
