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
| Outstanding evidence | [Recording and planned timeline](evidence/DEMO.md), [screenshot sharing status](evidence/label_studio/README.md) |

## Public sharing decision

The assignment asks for a public repository, including screenshots, while requiring permission to redistribute scans. The local gallery includes actual scans. Captions and hashes alone do not fulfill the screenshot requirement.

1. Confirm with CMUL8 which material may be public and obtain permission from the appropriate rights holders where needed. Cover the screenshots, any scans visible in the recording, derived text and review examples. If public screenshot use is not cleared, request an accepted alternative, such as reviewer-only access to a permitted demonstration. Record what was approved. An interviewer's acceptance of an alternative does not grant third-party rights.
2. Review what a public push includes. The repository already contains OCR text with names, addresses, phone numbers and email-like strings. There are also invoice identifiers, financial values, local placeholder accounts and project-specific excerpts in the exports and traces. The public source of a document does not settle permission to republish it. Inspect the entire history, including previous versions. If material must be removed from history, pause publication and agree on an approach that preserves the freeze evidence. Removing a file in a later commit leaves the earlier copy available.
3. If authorized, include only the necessary screenshot pairs. Tasks 1, 2, 3, 4 and 8 in the [evidence guide](evidence/label_studio/README.md) cover all required actions. Check the entire screenshot for personal details, adjacent thumbnails and browser information. Keep the private originals. Label any authorized redactions clearly and retain the original manifest separately. Put cleared copies in `evidence/label_studio/approved/` and link each to a caption giving task, document, page, field and action. Update the sharing status. Never stage the entire local gallery.
4. Record the Zoom demonstration with camera and shared screen visible, speaking in your own words. Update [DEMO.md](evidence/DEMO.md) with the accessible link and actual times. Verify viewer access and remove the pending marker. Keep the video file out of Git. Check that any public link respects your presentation privacy and the permissions above.

### Attribution and scope

INV-CDIP by Gao et al., *Field Extraction from Forms with Unlabeled Data* (2022), is distributed by Salesforce under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). See the [pinned release](https://github.com/salesforce/inv-cdip/tree/80a7c2cfb6838f4a02d04257444b528837d6fda9) and [license notice](https://github.com/salesforce/inv-cdip#license). This project selected five labels, grouped the documents, normalized reference values, rescaled boxes and generated OCR, predictions, reviews and comparison records. The source scans come from UCSF's Industry Documents Library. [UCSF's copyright guidance](https://www.industrydocuments.ucsf.edu/help/copyright/) explains that creators may retain rights. A blanket permission to post the scans was not established.

## Publish from Windows PowerShell

Run these steps **after** clearing public sharing and completing the evidence. This repository already has a local main branch and a commit history that reviewers need. Use that history. Avoid uploading a ZIP or initializing another Git repository.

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

2. Stage only the files you finished. Update the README status and add the date, activities and time spent to PROCESS.md. Images are ignored by default. For each authorized image, stage its exact filename separately. If using an approved alternative, document it and omit the image command.

```powershell
git add -- README.md PROCESS.md SUBMISSION.md evidence/DEMO.md evidence/label_studio/README.md
# Only for a cleared file, replacing the example filename
git add -f -- "evidence/label_studio/approved/01_loaded.png"
git diff --cached --name-status
git diff --cached --check
git diff --cached --stat
git commit -m "Add approved review evidence and recorded demonstration"
git status --short
```

3. Sign in to [GitHub](https://github.com/new). Create an empty **Public** repository named `CMUL8-Invoice-Extraction`. Leave README, license and .gitignore unselected. Copy its HTTPS URL. The following commands assume no existing origin. If one appears, inspect it before proceeding. Follow the Git sign-in prompt and never put a password or token into the URL.

```powershell
$owner = Read-Host "GitHub owner or organization"
git remote add origin "https://github.com/$owner/CMUL8-Invoice-Extraction.git"
git remote -v
git push -u origin main
git rev-parse HEAD
git ls-remote origin refs/heads/main
```

4. Confirm the two commit hashes match. Open the repository signed out, follow the evidence links and verify the split, freeze and prediction commits are visible. Check the recording using the intended reviewer access. Send the repository URL, full submission commit hash and recording link through the requested submission channel.

See [GitHub's instructions for publishing an existing repository](https://docs.github.com/en/migrations/importing-source-code/using-the-command-line-to-import-source-code/adding-locally-hosted-code-to-github).
