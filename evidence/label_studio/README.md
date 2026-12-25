# Label Studio review evidence

On 23 December 2026 the reviewer checked nine pages from seven development invoices. The [caption index](captures.csv) lists 22 original screenshots, task and page IDs, review stages and SHA-256 file fingerprints. The [original tasks](../../label_studio/tasks.json), [reviewed export](../../artifacts/review/round_03/export.json) and [change log](../../artifacts/review/round_03/changes.jsonl) show exactly which regions changed. Each time below is the local time in the screenshot filename.

## Five review examples

These comparisons show the field and region panels from 11 original screenshots. The gallery adds the headings, task IDs, document IDs, page numbers and capture times (IST). It excludes scans, thumbnails, account details and browser controls. Click an image to enlarge it. The captions combine what is visible with the saved region records. The original captures and the public comparisons have different file hashes.

### Task 1 · lfdl0024 p1 - Load and accept

16:26:25 → 16:30:44

The Regions list shows four suggestions. The submitted view shows 04074. All four region IDs, values and boxes remain unchanged.

![Task 1 · lfdl0024 p1 - Load and accept](panels/task-1.png)

### Task 2 · kgpj0035 p1 - Reject and replace

16:34:50 → 16:36:18 → 16:41:16

The reviewer removes 408 and then boxes 171200 under Invoice No. The middle image shows the removal before submission. The new box has its own ID.

![Task 2 · kgpj0035 p1 - Reject and replace](panels/task-2.png)

### Task 3 · hzpn0004 p1 - Correct text and size

16:46:29 → 16:51:02

The reviewer expands the box to include the missing prefix and changes 96-01 to CBH 96-01. The region ID stays the same.

![Task 3 · hzpn0004 p1 - Correct text and size](panels/task-3.png)

### Task 4 · gmfh0118 p1 - Add a missed field

16:59:32 → 17:01:58

Two suggestions become three when the reviewer draws a new total box and enters 2851.75.

![Task 4 · gmfh0118 p1 - Add a missed field](panels/task-4.png)

### Task 8 · fsyl0189 p1 - Move the box and correct the total

17:57:10 → 18:02:04

The selected amount moves from 0.10 in the table to 45715.00 lower down. The same box ID now starts at (1370, 1522) instead of (1258, 1084).

![Task 8 · fsyl0189 p1 - Move the box and correct the total](panels/task-8.png)

## Additional evidence and limitations

- **Task 7, pnnp0115 p2.** At 17:49:57 only the date is marked. At 17:55:23 the number and total have been added. The log records a four-pixel upward shift of the date box with its text unchanged. This small shift is best checked in the coordinates.
- **Task 9, fsyl0189 p2.** At 18:06:54 the Regions panel is empty. At 18:09:15 the submitted page has three added fields. They are separate occurrences from page 1.
- **Task 5, mkhn0043 p1.** The five images are intermediate edits. The 18:23:13 number reads 154500. The latest capture at 18:27:42 predates the manual total. The final export contains 1504500 and the added total 29375. See [round 1](../../artifacts/review/round_01/) and [round 2](../../artifacts/review/round_02/) for the revision history.
- **Task 6, pnnp0115 p1.** The 17:36:27 view shows 1985-01-07. The reviewer subsequently saved 1985-07-01. Use the export for the submitted value.

The nine tasks covered 21 original suggestions. The reviewer retained 16, corrected four, rejected one and added ten regions. That gives 31 logged decisions and 30 retained regions. These deliberately selected examples illustrate reviewer actions. They cannot estimate performance across the dataset.

## View and verify

The public panels alone cannot show whether a rectangle covers the right text on the scan. For local verification, follow [Label Studio setup and replay](../../README.md#label-studio-setup-and-replay) using the development images. Match the document and page above, then compare the proposed rectangle with the saved coordinates in the change log. On the original review computer, open `data/review-evidence/index.html` to see the full screenshots. Keep that gallery private.

From the repository root, run the first command to check task identities without the images. The second requires the original files with their recorded names in the given folder. It verifies file contents and rebuilds the gallery. The third verifies the saved export and change records using the local page renders.

```powershell
python -m uv run --locked python scripts/review_gallery.py
python -m uv run --locked python scripts/review_gallery.py --source data/review-evidence
python -m uv run --locked python -m cmul8_invoice_extraction.label check-review --output artifacts/review/round_03
```
