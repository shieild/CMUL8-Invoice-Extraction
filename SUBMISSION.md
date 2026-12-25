# Submission checklist

## What a reviewer can verify

| Assignment item | Evidence |
|---|---|
| Split and duplicate policy | [Manifest](splits/manifest.csv), [similarity links](splits/similar_pairs.csv), [selection and timing](PROCESS.md), [independent check](scripts/check_split.py) |
| Five fields and offline compute | [Field rationale](artifacts/chosen_fields.json), [setup](README.md#run-locally), [frozen settings](artifacts/solution_freeze.json) |
| Exploration and failed trials | [Dataset cells](scripts/explore_dataset.py), [experiment cells](notebooks/), [comparison](reports/improvements.md), [development artifacts](artifacts/development/) |
| Data contracts and validation | [File formats](DATA_CONTRACTS.md), [schemas](schemas/), [tests](tests/), [validator](src/cmul8_invoice_extraction/validate.py) |
| Human review | [Interface](label_studio/config.xml), [offline predictions](label_studio/tasks.json), [three export rounds](artifacts/review/), [review changes](artifacts/review/round_03/changes.jsonl), [caption index](evidence/label_studio/captures.csv) |
| Test and findings | [Baseline](artifacts/test/baseline/), [final](artifacts/test/final/), [shared OCR](artifacts/test/ocr/), [findings](reports/test_comparison.md), [replay commands](README.md#reproduce-the-held-out-evaluation) |
| Work history | [Daily log](PROCESS.md), [redacted agent events](agent_traces/README.md), [Git checkpoints](README.md) |
| Demonstration and review | [Recording and planned timeline](evidence/DEMO.md), [five screenshot comparisons](evidence/label_studio/README.md) |

## Public evidence and remaining work

The [public repository](https://github.com/shieild/CMUL8-Invoice-Extraction) includes [five captioned comparisons](evidence/label_studio/README.md#five-review-examples) from 11 genuine Label Studio captures. These show the review actions. The assignment also asks to see proposals on the correct scan. That part can be checked locally only. Acceptance of the scan-free presentation as a substitute is unconfirmed.

Keep full captures, thumbnails and source pages out of Git and the shared recording. The existing OCR and review files include identifiers, contact details and financial values. Limit the demonstration to the necessary examples. No new rights clearance has been obtained.

Record the Zoom demonstration with camera and shared screen visible. Use the [demo outline](evidence/DEMO.md), add the accessible video link and actual timestamps after recording, and check playback signed out. Keep the video file outside Git.

## Attribution and scope

INV-CDIP by Gao et al., *Field Extraction from Forms with Unlabeled Data* (2022), is distributed by Salesforce under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). See the [pinned release](https://github.com/salesforce/inv-cdip/tree/80a7c2cfb6838f4a02d04257444b528837d6fda9) and [license notice](https://github.com/salesforce/inv-cdip#license). This project selected five labels, grouped the documents, normalized reference values, rescaled boxes and generated OCR, predictions, reviews and comparison records. The source scans come from UCSF's Industry Documents Library. [UCSF's copyright guidance](https://www.industrydocuments.ucsf.edu/help/copyright/) explains that creators may retain rights. A blanket permission to post the scans was not established.

## Verify and update the existing repository

1. From the project root, run the checks below. The local review validation requires the existing ignored page renders. Review the files listed by Git.

```powershell
git status --short --branch
git remote -v
git diff --exit-code 9288258 HEAD -- src schemas splits pyproject.toml uv.lock artifacts/chosen_fields.json artifacts/solution_freeze.json
python -m uv sync --locked
python -m uv run --locked python -m unittest discover -s tests
python -m uv run --locked python scripts/check_split.py
python -m uv run --locked python scripts/compare_test.py
python -m uv run --locked python -m cmul8_invoice_extraction.label check-review --output artifacts/review/round_03
```

2. After recording, document the actual time spent in PROCESS.md. Stage the documentation only and check the diff before publishing.

```powershell
git add -- evidence/DEMO.md PROCESS.md
git diff --cached --check
git diff --cached
git commit -m "Link the recorded demonstration and actual timestamps"
git push origin main
git rev-parse HEAD
git ls-remote origin refs/heads/main
```

3. Confirm both hashes match. Submit the repository URL, final commit hash and accessible video link through the assignment channel.
