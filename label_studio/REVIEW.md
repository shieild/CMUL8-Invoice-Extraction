# Manual review guide

The [saved review](../artifacts/review/round_03/) is complete. These are replay instructions. Use a separate local project for new edits. The [caption guide](../evidence/label_studio/README.md) documents the actual review.

## Open the prepared project

1. Open [Label Studio](http://127.0.0.1:8091/user/login/) and sign in as `reviewer@invoice.local`. Find the generated password in the local file `data/review-password.txt`. Keep that file private. No signup, import, model backend or storage sync is needed.
2. Open [INV-CDIP development review](http://127.0.0.1:8091/projects/1/data). In Filters, choose the data column **queue**, select equality and enter **review**. Expect nine pages from seven PDFs. You can also open the direct links below after signing in. Task numbers apply to this local project. Use the document and page in the header if you create another project.
3. Start with [task 1](http://127.0.0.1:8091/projects/1/data?task=1). Check the document and page header. Zoom in. Select a box or an entry under **Regions** to see its field and text. The invoice number suggestion should display `04074`. Keep leading zeros.
4. Work in the editable annotation with **Submit** visible. The model tab shows original predictions. If needed, copy the prediction into a new annotation before editing. Check that its regions are present first. An empty submission can record every original box as removed.
5. Check **all** boxes and missing fields on the page before submitting. Use the scan to make each decision. The prompts below are investigation leads from development scoring. No action is required if the evidence disagrees. Skip an unreadable page and note why instead of guessing.

## Where to look

| Local task | Document and page | What to check |
|---|---|---|
| [1](http://127.0.0.1:8091/projects/1/data?task=1) | lfdl0024 p1 | Four proposed fields. Check whether text and rectangles are already correct. |
| [2](http://127.0.0.1:8091/projects/1/data?task=2) | kgpj0035 p1 | Inspect what the proposed invoice number 408 actually labels. If unrelated, remove it and look for a genuine invoice number. |
| [3](http://127.0.0.1:8091/projects/1/data?task=3) | hzpn0004 p1 | Check whether 96-01 misses part of the printed identifier. Edit the existing region if appropriate. |
| [4](http://127.0.0.1:8091/projects/1/data?task=4) | gmfh0118 p1 | Look for a printed total that has no proposal. |
| [5](http://127.0.0.1:8091/projects/1/data?task=5) | mkhn0043 p1 | Inspect the date rectangle. Check that it covers the entire date and excludes unrelated text. |
| [6](http://127.0.0.1:8091/projects/1/data?task=6) and [7](http://127.0.0.1:8091/projects/1/data?task=7) | pnnp0115 pp1–2 | Compare both pages. Check where the invoice date appears and what it means. A repeat can be genuine. |
| [8](http://127.0.0.1:8091/projects/1/data?task=8) and [9](http://127.0.0.1:8091/projects/1/data?task=9) | fsyl0189 pp1–2 | Verify whether 0.10 is really the total. Page 2 starts with no selected suggestions. Check it independently. |

## How to record decisions

- **Accept** by keeping a correct rectangle, field and value unchanged and submitting the page. There is no separate per-box approval needed.
- **Reject** by selecting a spurious region and using Delete or the trash icon. Confirm that the unwanted region disappears. Skipping a task does not reject its boxes.
- **Correct text** by selecting the existing region and editing its text under **Value of selected box**. Confirm the edit and select the region again to check the saved string. Keep the original region so its ID survives.
- **Correct a box** by dragging it or its handles around the value. Exclude captions and neighboring amounts. Avoid rotation. Deleting and redrawing counts as a rejection plus an addition.
- **Add** by choosing one of the five field labels and dragging a rectangle around the visible value. Enter its text and confirm with **Add** or Enter. Verify the text in the region details before submitting.
- Use YYYY-MM-DD for unambiguous dates, two decimal places without currency punctuation for amounts and complete identifiers. Keep amount due separate from the invoice total. A PO Box address is not a purchase order.
- Use **Submit** once per finished page. Reopen and use **Update** for revisions. Leave unsupported fields absent. Only submit an empty page after verifying that no chosen field appears there.

## Capture the assignment evidence

Use Windows + Shift + S. Keep private originals under `data/review-evidence/`. Show the page header, relevant image area, selected label and value, and task ID. Exclude passwords and unrelated private details. Check redistribution permissions before committing any screenshot containing a scan.

| Required view | Suggested capture |
|---|---|
| Loaded | Task 1 with proposals visible on the correct scan before any edits |
| Accepted | Reopen a submitted page showing a verified suggestion unchanged |
| Rejected | Before and after removal, with surrounding text visible so the reason is clear |
| Corrected value | Before and after editing one existing region |
| Corrected rectangle | Zoomed before and after resizing the same region |
| Added | Previously empty area and the newly drawn field with its text after submission |

Capture only actions you actually performed. Use other development examples if necessary. For each permitted image, add a caption in `evidence/label_studio/README.md` identifying task ID, document, page, field, action, before/after and why. Keep the export and change log alongside the evidence in the submission.

## After your manual review

From the project data manager choose **Export → JSON** (full JSON including annotations). Save locally as `data/review.json`. Use a new output directory for each export.

```powershell
python -m uv run --locked python -m cmul8_invoice_extraction.label review data/review.json --output artifacts/review/round_04
python -m uv run --locked python -m cmul8_invoice_extraction.label check-review --output artifacts/review/round_04
```

Inspect the completed page keys and the changes against the screenshots. Keep the original download private and check the export for personal metadata before sharing. Commit the actual reviewed export, change records, summary and permitted captioned screenshots after review. No human export or screenshot is included in the setup commit.
