# Development experiments on 200 invoices

Use **refined_200** for the next development run. It has the highest value and joint F1 of these runs and reuses the original OCR. The original baseline remains available with no flags. All trials include the earlier PO Box exclusion. Compare each of the first five experiments to **postal** to isolate the effect of one change. Comparing directly with **baseline** includes the postal change too.

All runs cover the same 296 pages. The scorer uses 664 annotated occurrences on page 1. Value scoring checks normalized text. Joint scoring also requires the same page and at least 50% overlap measured by intersection divided by union. F1 balances precision (how often predictions were right) and recall (how many references were found).

| Run | Correct values | Value F1 | Correct with location | Joint F1 |
|---|---:|---:|---:|---:|
| Original baseline | 284 | 47.37% | 192 | 32.03% |
| Postal control | 290 | 50.70% | 197 | 34.44% |
| weight | 291 | 50.87% | 197 | 34.44% |
| clean | 302 | 52.89% | 211 | 36.95% |
| boxes | 290 | 50.70% | 252 | 44.06% |
| page | 290 | 50.70% | 200 | 34.97% |
| nearby | 343 | 57.45% | 236 | 39.53% |
| combined | 335 | 56.83% | 304 | 51.57% |
| combined_200 | 344 | 57.62% | 309 | 51.76% |
| refined | 339 | 57.46% | 305 | 51.69% |
| **refined_200** | **347** | **58.03%** | **311** | **52.01%** |

## What changed and why

- **Keep the weight check.** On fklk0189 it dropped 11864.00 KGS and selected 62000.00. This alone fixed just one value. Its tight box still missed the threshold. A nearby unit or weight label matters only for the associated number. This preserves prices elsewhere on a weight row.
- **Keep the box margin.** The development boxes often included space around letters. Expanding by one fifth of the text height on each side helped 59 locations and hurt four without changing text. Low overlap fell from 88 to 33. The date on ffyb0108 now passes.
- **Keep the page check.** When a later page supplied the answer, we searched page 1 for the same normalized value. Four of five wrong-page cases moved to the correct page, including fflw0037. Three passed the overlap threshold. A repeated number can still refer to something else.
- **Keep nearby search.** Check physical positions to the right and below even when OCR separates a row into blocks. Prefer specific labels over headings. This recovered 852.80 on fsgb0114. Readable misses fell from 110 to 83. Value gains and losses were 57 and four, respectively.
- **Archive image cleanup.** We rendered at 300 dpi, softened speckles and used Otsu's method to separate dark text from the background. This helped in isolation. Yet it cost 217.566 seconds versus 65.873 and reduced both F1 scores with the other rules. In a separate diagnostic, we compared the normalized words centered inside each annotated box to its reference. Matches went from 424 to 422 of 664, with 65 gains and 67 losses. This diagnostic includes word splitting and box alignment. It cannot measure character accuracy alone. On ffcy0002 the cleaned OCR correctly read 17795 instead of 47795. Only the refined 300 dpi rules also captured that answer.

## Interactions and remaining errors

The first combination used all five changes. Its 200 dpi counterpart omitted cleanup. Both picked 0.00 on fklk0189. The 300 dpi OCR also corrupted KGS to EGS and broke the decimal into separate words. We tried a follow-up bundle on both OCR versions, tolerating damaged invoice captions and gross weight labels, joining nearby split cents, filtering some percentage candidates and favoring dollar context. The 200 dpi follow-up recovered the correct total and location. At 300 dpi the wrong zero still ranked first. Only the bundle's effect was measured for these smaller refinements.

The recommended run selected 532 of 1,000 possible document fields. Value precision and recall were 65.23% and 52.26%. Joint precision and recall were 58.46% and 46.84%. Compared with postal it gained 59 correct values and lost two. On fpym0047 it picked 279.95 instead of 316.77. On fqxk0189 it replaced ATT/0170 with 1992. It gained 120 joint matches and lost six. Of the 347 correct values, 35 had low overlap and one date on pnnp0115 came from the wrong page. There were still 82 readable misses and 206 possible OCR or segmentation failures.

All five fields improved on both F1 measures relative to postal. These are development results used to choose rules, so they may overstate performance on unseen invoices. No final solution has been frozen.

See the [full counts and metrics](improvements.csv), [comparison cells](../notebooks/04_improvements.py), [trial outputs](../artifacts/development/baseline_v1_trials/) and [recommended per-field scores](../artifacts/development/baseline_v1_trials/refined_200/scoring/metrics.json).
