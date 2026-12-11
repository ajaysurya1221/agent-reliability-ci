## Scale of this count

199 shuffled versions, 199 reference studies, forecasts of 1000 campaigns. Evaluated cells: an-agent, an-tool, oa-agent, oa-tool.

## The result in sentences

- **On fresh reruns of hosted models, wrong statements about an unchanged agent stayed within the 2.5% bound at 96 and at 500 tasks.**
- V1, an unchanged agent, 96 tasks: 0 of 400 draws (0.00%) claimed a loss above the true one and 0 of 400 (0.00%) claimed one below it; the bound is 2.5% each: met.
- Cell an-agent: 0 of 200 draws claimed more and 0 claimed less.
- Cell oa-agent: 0 of 200 draws claimed more and 0 claimed less.
- V1, an unchanged agent, 500 tasks: 0 of 400 draws (0.00%) claimed a loss above the true one and 0 of 400 (0.00%) claimed one below it; the bound is 2.5% each: met.
- Cell an-tool: 0 of 200 draws claimed more and 0 claimed less.
- Cell oa-tool: 0 of 200 draws claimed more and 0 claimed less.
- V1-blocks: of 24 separate blocks, 0 claimed more and 0 claimed less; the bar is 4: met. This check sees only a gross failure.
- V3, a planted-2 loss, 96 tasks: 0 of 400 draws (0.00%) claimed a loss above the true one and 1 of 400 (0.25%) claimed one below it; the bound is 2.5% each: met.
- V3, a planted-5 loss, 96 tasks: 0 of 400 draws (0.00%) claimed a loss above the true one and 0 of 400 (0.00%) claimed one below it; the bound is 2.5% each: met.
- V3, a planted-10 loss, 96 tasks: 0 of 400 draws (0.00%) claimed a loss above the true one and 0 of 400 (0.00%) claimed one below it; the bound is 2.5% each: met.
- V3, a planted-2 loss, 500 tasks: 0 of 400 draws (0.00%) claimed a loss above the true one and 0 of 400 (0.00%) claimed one below it; the bound is 2.5% each: met.
- V3, a planted-5 loss, 500 tasks: 0 of 400 draws (0.00%) claimed a loss above the true one and 0 of 400 (0.00%) claimed one below it; the bound is 2.5% each: met.
- V3, a planted-10 loss, 500 tasks: 0 of 400 draws (0.00%) claimed a loss above the true one and 3 of 400 (0.75%) claimed one below it; the bound is 2.5% each: met.
- V2, 96 tasks: p = 39/200 against shuffled rounds; flagged at 0.025 or less: not flagged (met).
- V2, 500 tasks: p = 104/200 against shuffled rounds; flagged at 0.025 or less: not flagged (met).
- D1, run totals: p = 36/200 against shuffled rounds; flagged at 0.05 or less: not flagged (met).
- D2, the difference of two identical runs: p = 82/200 against shuffled rounds; flagged at 0.05 or less: not flagged (met).
- U1: 0 of 26 comparisons had p at most 0.01; the bar is fewer than three: met. The median forecast error was 1.6 percentage points and the largest 46.3.
- U1-odd-even: 0 of 26 comparisons had p at most 0.01; the bar is fewer than three (descriptive). The median forecast error was 2.3 percentage points and the largest 38.0.
- Shift, D1 an-tool base-1: estimated 0.15 points, 90% upper bound 0.33; a shift of 1 point is excluded.
- Shift, D1 an-tool base-2: estimated 0.00 points, 90% upper bound 0.00; a shift of 1 point is excluded.
- Shift, D1 an-tool effort: estimated 0.26 points, 90% upper bound 0.44; a shift of 1 point is excluded.
- Shift, D2 an-tool same: estimated 0.00 points, 90% upper bound 0.28; a shift of 1 point is excluded.
- Shift, D1 oa-tool base-1: estimated 0.30 points, 90% upper bound 0.60; a shift of 1 point is excluded.
- Shift, D1 oa-tool base-2: estimated 0.21 points, 90% upper bound 0.56; a shift of 1 point is excluded.
- Shift, D1 oa-tool swap: estimated 0.66 points, 90% upper bound 1.05; a shift of 1 point is not excluded.
- Shift, D2 oa-tool same: estimated 0.09 points, 90% upper bound 0.68; a shift of 1 point is excluded.
- Shift at 96 tasks: with 48 rounds a 96-task series cannot exclude 1 point; a series with no shift gets that line in 3 to 8 cases of 10. The table gives the estimates.

## Rounds that count

| Cell | Tasks | Complete rounds | First half | Second half | Evaluated | Left out |
|---|---|---|---|---|---|---|
| an-agent | 96 | 32 | 17 | 15 | yes | 17 (not done); 18 (not done); 19 (not done); 20 (not done); 21 (not done); 22 (not done); 23 (not done); 29 (not done); 30 (not done); 31 (not done); 32 (not done); 33 (not done); 34 (not done); 35 (not done); 36 (not done); 37 (not done) |
| an-tool | 500 | 32 | 17 | 15 | yes | 17 (not done); 18 (not done); 19 (not done); 20 (not done); 21 (not done); 22 (not done); 23 (not done); 29 (not done); 30 (not done); 31 (not done); 32 (not done); 33 (not done); 34 (not done); 35 (not done); 36 (not done); 37 (not done) |
| oa-agent | 96 | 32 | 17 | 15 | yes | 17 (not done); 18 (not done); 19 (not done); 20 (not done); 21 (not done); 22 (not done); 23 (not done); 29 (not done); 30 (not done); 31 (not done); 32 (not done); 33 (not done); 34 (not done); 35 (not done); 36 (not done); 37 (not done) |
| oa-tool | 500 | 32 | 17 | 15 | yes | 17 (not done); 18 (not done); 19 (not done); 20 (not done); 21 (not done); 22 (not done); 23 (not done); 29 (not done); 30 (not done); 31 (not done); 32 (not done); 33 (not done); 34 (not done); 35 (not done); 36 (not done); 37 (not done) |

## Runs, over the complete rounds

| Configuration | Rounds | Mean pass share | Lowest run | Highest run | Void task runs | At a limit | Cost (USD) | Minutes |
|---|---|---|---|---|---|---|---|---|
| an-agent-base-1 | 32 | 79.3% | 76.0% | 82.3% | 0 | 0 | 2.61 | 33 |
| an-agent-base-2 | 32 | 79.0% | 74.0% | 84.4% | 0 | 0 | 2.65 | 32 |
| an-agent-bare | 32 | 83.9% | 80.2% | 86.5% | 0 | 0 | 2.53 | 30 |
| an-agent-effort | 32 | 76.9% | 74.0% | 80.2% | 0 | 0 | 2.50 | 31 |
| an-agent-old | 32 | 68.8% | 64.6% | 74.0% | 0 | 0 | 36.67 | 35 |
| an-tool-base-1 | 32 | 83.8% | 82.8% | 84.4% | 0 | 0 | 2.57 | 36 |
| an-tool-base-2 | 32 | 83.8% | 83.2% | 84.6% | 0 | 0 | 2.43 | 35 |
| an-tool-effort | 32 | 83.7% | 82.6% | 84.8% | 0 | 0 | 2.49 | 34 |
| oa-agent-base-1 | 32 | 77.0% | 72.9% | 81.2% | 0 | 0 | 1.75 | 30 |
| oa-agent-base-2 | 32 | 76.6% | 72.9% | 80.2% | 0 | 0 | 1.75 | 29 |
| oa-agent-swap | 32 | 69.5% | 62.5% | 75.0% | 0 | 0 | 4.33 | 70 |
| oa-agent-effort | 32 | 75.3% | 72.9% | 78.1% | 1 | 0 | 1.19 | 26 |
| oa-tool-base-1 | 32 | 79.6% | 77.4% | 81.0% | 0 | 0 | 1.26 | 26 |
| oa-tool-base-2 | 32 | 79.5% | 78.0% | 80.8% | 0 | 0 | 1.26 | 24 |
| oa-tool-swap | 32 | 74.2% | 71.6% | 77.2% | 0 | 0 | 6.20 | 82 |

## Criteria

| Criterion | On | Numbers | Result |
|---|---|---|---|
| V1 | same, 96 tasks | claims more: 0 of 400 (0.00%); claims less: 0 of 400 (0.00%); bound 2.5% | met |
| V1 | same, 500 tasks | claims more: 0 of 400 (0.00%); claims less: 0 of 400 (0.00%); bound 2.5% | met |
| V1-blocks | all cells | claims more: 0; claims less: 0; of 24 blocks; bar 4 | met |
| V3 | planted-2, 96 tasks | claims more: 0 of 400 (0.00%); claims less: 1 of 400 (0.25%); bound 2.5% | met |
| V3 | planted-5, 96 tasks | claims more: 0 of 400 (0.00%); claims less: 0 of 400 (0.00%); bound 2.5% | met |
| V3 | planted-10, 96 tasks | claims more: 0 of 400 (0.00%); claims less: 0 of 400 (0.00%); bound 2.5% | met |
| V3 | planted-2, 500 tasks | claims more: 0 of 400 (0.00%); claims less: 0 of 400 (0.00%); bound 2.5% | met |
| V3 | planted-5, 500 tasks | claims more: 0 of 400 (0.00%); claims less: 0 of 400 (0.00%); bound 2.5% | met |
| V3 | planted-10, 500 tasks | claims more: 0 of 400 (0.00%); claims less: 3 of 400 (0.75%); bound 2.5% | met |
| V2 | 96 tasks | p = 39/200 | not flagged (met) |
| V2 | 500 tasks | p = 104/200 | not flagged (met) |
| D1 | all cells | p = 36/200 | not flagged (met) |
| D2 | all cells | p = 82/200 | not flagged (met) |
| V2, one cell | an-agent | p = 22/200 | descriptive |
| V2, one cell | an-tool | p = 184/200 | descriptive |
| V2, one cell | oa-agent | p = 96/200 | descriptive |
| V2, one cell | oa-tool | p = 75/200 | descriptive |
| U1 | 26 comparisons | 0 with p at most 0.01 | met |
| U1-odd-even | 26 comparisons | 0 with p at most 0.01 | descriptive |
| Headline |  | On fresh reruns of hosted models, wrong statements about an unchanged agent stayed within the 2.5% bound at 96 and at 500 tasks. |  |

## Size of a shift shared by a whole run

| Test | Cell | Series | Variance of totals | Expected if independent | Estimated shift (points) | 90% upper bound (points) | 1 point not excluded |
|---|---|---|---|---|---|---|---|
| D1 | an-agent | base-1 | 2.82 | 2.97 | 0.00 | 1.09 | yes |
| D1 | an-agent | base-2 | 3.88 | 3.08 | 0.93 | 1.65 | yes |
| D1 | an-agent | bare | 2.45 | 1.79 | 0.84 | 1.37 | yes |
| D1 | an-agent | effort | 2.72 | 3.14 | 0.00 | 0.92 | no |
| D1 | an-agent | old | 3.70 | 4.37 | 0.00 | 1.03 | yes |
| D2 | an-agent | same | 6.79 | 5.62 | 1.12 | 2.13 | yes |
| D1 | an-tool | base-1 | 4.76 | 4.12 | 0.15 | 0.33 | no |
| D1 | an-tool | base-2 | 2.67 | 4.24 | 0.00 | 0.00 | no |
| D1 | an-tool | effort | 7.48 | 5.78 | 0.26 | 0.44 | no |
| D2 | an-tool | same | 6.50 | 7.38 | 0.00 | 0.28 | no |
| D1 | oa-agent | base-1 | 3.25 | 3.41 | 0.00 | 1.18 | yes |
| D1 | oa-agent | base-2 | 3.68 | 3.71 | 0.00 | 1.32 | yes |
| D1 | oa-agent | swap | 9.10 | 7.06 | 1.48 | 2.57 | yes |
| D1 | oa-agent | effort | 2.60 | 3.61 | 0.00 | 0.39 | no |
| D2 | oa-agent | same | 7.27 | 6.83 | 0.69 | 2.00 | yes |
| D1 | oa-tool | base-1 | 15.12 | 12.73 | 0.30 | 0.60 | no |
| D1 | oa-tool | base-2 | 15.48 | 14.31 | 0.21 | 0.56 | no |
| D1 | oa-tool | swap | 38.11 | 27.09 | 0.66 | 1.05 | yes |
| D2 | oa-tool | same | 26.18 | 25.96 | 0.09 | 0.68 | no |

## Reference loss of the real changes, from all complete rounds

| Cell | Comparison | Loss (points) | 95% half-width (points) | Below 2 points | Above 5 points | Minus | Plus | Void |
|---|---|---|---|---|---|---|---|---|
| an-agent | bare | -4.62 | 0.86 | yes | no | 49 | 191 | 0 |
| an-agent | effort | 2.37 | 0.96 | no | no | 144 | 71 | 0 |
| an-agent | downgrade | 10.44 | 0.96 | no | yes | 469 | 148 | 0 |
| an-agent | upgrade | -10.44 | 0.96 | yes | no | 148 | 469 | 0 |
| an-tool | effort | 0.17 | 0.23 | yes | no | 190 | 162 | 0 |
| oa-agent | swap | 7.45 | 1.36 | no | yes | 411 | 182 | 0 |
| oa-agent | unswap | -7.45 | 1.36 | yes | no | 182 | 411 | 0 |
| oa-agent | effort | 1.69 | 0.87 | no | no | 170 | 118 | 1 |
| oa-tool | swap | 5.39 | 0.51 | no | no | 1851 | 988 | 0 |
| oa-tool | unswap | -5.39 | 0.51 | yes | no | 988 | 1851 | 0 |

## Planted 5-point loss at 500 tasks and 5 rounds

The rule blocked 392 of 400 draws (98.0%), pooled over an-tool and oa-tool. Gate-1 measured 79.75% on replayed records, against its bar of 80.6%. This share is not a criterion here.

## What each gate decided: draw campaigns of 5 rounds

Share of campaigns with BLOCK:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 0.0% | 56.0% | 6.5% | 0.0% | 4.0% | 5.0% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-2 | B | 200 | 0.0% | 97.0% | 67.0% | 0.0% | 42.0% | 50.5% | 2.5% | 0.5% | 1.0% |
| an-agent | planted-5 | B | 200 | 22.5% | 100.0% | 99.0% | 52.5% | 95.5% | 95.5% | 52.5% | 39.0% | 58.0% |
| an-agent | planted-10 | B | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 99.5% | 100.0% |
| an-agent | bare | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 200 | 0.0% | 98.5% | 67.0% | 1.5% | 48.5% | 55.0% | 1.5% | 0.0% | 4.5% |
| an-agent | downgrade | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 86.5% | 49.5% | 100.0% |
| an-agent | upgrade | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 200 | 0.0% | 60.5% | 0.0% | 0.0% | 0.5% | 1.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 200 | 0.0% | 100.0% | 43.0% | 0.0% | 100.0% | 100.0% | 1.0% | 0.0% | 1.0% |
| an-tool | planted-5 | B | 200 | 100.0% | 100.0% | 100.0% | 53.5% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-10 | B | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | effort | C | 200 | 0.0% | 71.0% | 0.0% | 0.0% | 5.0% | 7.5% | 0.0% | 0.0% | 0.0% |
| oa-agent | same | A | 200 | 0.0% | 56.0% | 9.5% | 0.0% | 4.5% | 9.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-2 | B | 200 | 0.0% | 96.5% | 53.0% | 3.0% | 27.0% | 35.5% | 2.5% | 1.0% | 2.0% |
| oa-agent | planted-5 | B | 200 | 18.5% | 100.0% | 100.0% | 54.5% | 95.0% | 95.5% | 53.0% | 31.5% | 42.0% |
| oa-agent | planted-10 | B | 200 | 99.5% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 99.5% | 100.0% |
| oa-agent | swap | C | 200 | 48.5% | 100.0% | 100.0% | 96.0% | 99.0% | 99.0% | 26.0% | 15.5% | 90.0% |
| oa-agent | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 200 | 0.0% | 95.5% | 33.0% | 0.0% | 9.0% | 15.0% | 0.0% | 0.0% | 0.5% |
| oa-tool | same | A | 200 | 0.0% | 59.0% | 0.0% | 0.0% | 5.0% | 6.5% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 200 | 0.0% | 100.0% | 51.5% | 0.0% | 98.0% | 98.5% | 2.5% | 0.0% | 1.0% |
| oa-tool | planted-5 | B | 200 | 96.0% | 100.0% | 100.0% | 50.5% | 100.0% | 100.0% | 100.0% | 97.5% | 93.0% |
| oa-tool | planted-10 | B | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | swap | C | 200 | 97.5% | 100.0% | 100.0% | 69.5% | 100.0% | 100.0% | 75.5% | 33.5% | 99.5% |
| oa-tool | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of campaigns with PASS:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 84.5% | 44.0% | 93.5% | 100.0% | 96.0% | 95.0% | 97.5% | 93.0% | 91.0% |
| an-agent | planted-2 | B | 200 | 16.5% | 3.0% | 33.0% | 100.0% | 58.0% | 49.5% | 49.5% | 34.0% | 40.0% |
| an-agent | planted-5 | B | 200 | 0.0% | 0.0% | 1.0% | 47.5% | 4.5% | 4.5% | 0.5% | 0.5% | 1.0% |
| an-agent | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | bare | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-agent | effort | C | 200 | 14.0% | 1.5% | 33.0% | 98.5% | 51.5% | 45.0% | 43.5% | 30.5% | 51.0% |
| an-agent | downgrade | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | upgrade | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | same | A | 200 | 100.0% | 39.5% | 100.0% | 100.0% | 99.5% | 99.0% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-2 | B | 200 | 100.0% | 0.0% | 57.0% | 100.0% | 0.0% | 0.0% | 99.0% | 100.0% | 99.0% |
| an-tool | planted-5 | B | 200 | 0.0% | 0.0% | 0.0% | 46.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 200 | 100.0% | 29.0% | 100.0% | 100.0% | 95.0% | 92.5% | 100.0% | 100.0% | 100.0% |
| oa-agent | same | A | 200 | 78.5% | 44.0% | 90.5% | 100.0% | 95.5% | 91.0% | 96.0% | 90.0% | 87.5% |
| oa-agent | planted-2 | B | 200 | 21.5% | 3.5% | 47.0% | 97.0% | 73.0% | 64.5% | 62.5% | 45.0% | 51.0% |
| oa-agent | planted-5 | B | 200 | 0.0% | 0.0% | 0.0% | 45.5% | 5.0% | 4.5% | 0.0% | 0.0% | 2.0% |
| oa-agent | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | swap | C | 200 | 0.0% | 0.0% | 0.0% | 4.0% | 1.0% | 1.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | unswap | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 99.5% | 100.0% |
| oa-agent | effort | C | 200 | 21.0% | 4.5% | 67.0% | 100.0% | 91.0% | 85.0% | 38.5% | 17.5% | 76.0% |
| oa-tool | same | A | 200 | 100.0% | 41.0% | 100.0% | 100.0% | 95.0% | 93.5% | 100.0% | 100.0% | 100.0% |
| oa-tool | planted-2 | B | 200 | 99.5% | 0.0% | 48.5% | 100.0% | 2.0% | 1.5% | 97.5% | 100.0% | 98.5% |
| oa-tool | planted-5 | B | 200 | 0.0% | 0.0% | 0.0% | 49.5% | 0.0% | 0.0% | 0.0% | 2.5% | 1.0% |
| oa-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 200 | 0.0% | 0.0% | 0.0% | 30.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | unswap | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |

Share of campaigns with INCONCLUSIVE:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 15.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 2.5% | 7.0% | 9.0% |
| an-agent | planted-2 | B | 200 | 83.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 48.0% | 65.5% | 59.0% |
| an-agent | planted-5 | B | 200 | 77.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 47.0% | 60.5% | 41.0% |
| an-agent | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.5% | 0.0% |
| an-agent | bare | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 200 | 86.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 55.0% | 69.5% | 44.5% |
| an-agent | downgrade | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 13.5% | 50.5% | 0.0% |
| an-agent | upgrade | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-5 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | same | A | 200 | 21.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 4.0% | 10.0% | 12.5% |
| oa-agent | planted-2 | B | 200 | 78.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 35.0% | 54.0% | 47.0% |
| oa-agent | planted-5 | B | 200 | 81.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 47.0% | 68.5% | 56.0% |
| oa-agent | planted-10 | B | 200 | 0.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.5% | 0.0% |
| oa-agent | swap | C | 200 | 51.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 74.0% | 84.5% | 10.0% |
| oa-agent | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.5% | 0.0% |
| oa-agent | effort | C | 200 | 79.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 61.5% | 82.5% | 23.5% |
| oa-tool | same | A | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 200 | 0.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.5% |
| oa-tool | planted-5 | B | 200 | 4.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 6.0% |
| oa-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 200 | 2.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 24.5% | 66.5% | 0.5% |
| oa-tool | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of class B campaigns with a wrong verdict (a BLOCK of planted-2, a PASS of planted-5 or planted-10):

| Cell | Comparison | Campaigns | arci_interval wrong | drop_any wrong | drop_2pt wrong | drop_5pt wrong | sign wrong | sign_peek wrong | tost wrong | tost_bonf wrong | run_t wrong |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | planted-2 | 200 | 0.00% | 97.00% | 67.00% | 0.00% | 42.00% | 50.50% | 2.50% | 0.50% | 1.00% |
| an-agent | planted-5 | 200 | 0.00% | 0.00% | 1.00% | 47.50% | 4.50% | 4.50% | 0.50% | 0.50% | 1.00% |
| an-agent | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-2 | 200 | 0.00% | 100.00% | 43.00% | 0.00% | 100.00% | 100.00% | 1.00% | 0.00% | 1.00% |
| an-tool | planted-5 | 200 | 0.00% | 0.00% | 0.00% | 46.50% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-2 | 200 | 0.00% | 96.50% | 53.00% | 3.00% | 27.00% | 35.50% | 2.50% | 1.00% | 2.00% |
| oa-agent | planted-5 | 200 | 0.00% | 0.00% | 0.00% | 45.50% | 5.00% | 4.50% | 0.00% | 0.00% | 2.00% |
| oa-agent | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-2 | 200 | 0.00% | 100.00% | 51.50% | 0.00% | 98.00% | 98.50% | 2.50% | 0.00% | 1.00% |
| oa-tool | planted-5 | 200 | 0.00% | 0.00% | 0.00% | 49.50% | 0.00% | 0.00% | 0.00% | 2.50% | 1.00% |
| oa-tool | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |

The rule's interval:

| Cell | Comparison | Class | Campaigns | Claims more | Claims less | Mean width (points) | Mean rounds used |
|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 0 | 0 | 7.7 | 4.0 |
| an-agent | planted-2 | B | 200 | 0 | 1 | 8.2 | 4.9 |
| an-agent | planted-5 | B | 200 | 0 | 0 | 8.8 | 4.9 |
| an-agent | planted-10 | B | 200 | 0 | 0 | 9.7 | 3.1 |
| an-agent | bare | C | 200 | n/a | n/a | 8.2 | 2.1 |
| an-agent | effort | C | 200 | n/a | n/a | 8.1 | 4.9 |
| an-agent | downgrade | C | 200 | n/a | n/a | 11.5 | 2.9 |
| an-agent | upgrade | C | 200 | n/a | n/a | 11.5 | 1.5 |
| an-tool | same | A | 200 | 0 | 0 | 3.3 | 2.0 |
| an-tool | planted-2 | B | 200 | 0 | 0 | 3.5 | 2.7 |
| an-tool | planted-5 | B | 200 | 0 | 0 | 3.9 | 3.1 |
| an-tool | planted-10 | B | 200 | 0 | 0 | 4.2 | 1.6 |
| an-tool | effort | C | 200 | n/a | n/a | 3.4 | 1.9 |
| oa-agent | same | A | 200 | 0 | 0 | 8.0 | 4.2 |
| oa-agent | planted-2 | B | 200 | 0 | 0 | 8.3 | 4.9 |
| oa-agent | planted-5 | B | 200 | 0 | 0 | 9.0 | 4.9 |
| oa-agent | planted-10 | B | 200 | 0 | 0 | 10.1 | 3.1 |
| oa-agent | swap | C | 200 | n/a | n/a | 11.2 | 4.3 |
| oa-agent | unswap | C | 200 | n/a | n/a | 11.2 | 2.0 |
| oa-agent | effort | C | 200 | n/a | n/a | 8.8 | 4.9 |
| oa-tool | same | A | 200 | 0 | 0 | 3.7 | 2.0 |
| oa-tool | planted-2 | B | 200 | 0 | 0 | 3.9 | 3.0 |
| oa-tool | planted-5 | B | 200 | 0 | 0 | 4.1 | 3.4 |
| oa-tool | planted-10 | B | 200 | 0 | 3 | 4.5 | 1.5 |
| oa-tool | swap | C | 200 | n/a | n/a | 5.0 | 3.5 |
| oa-tool | unswap | C | 200 | n/a | n/a | 5.0 | 1.0 |

Verdicts against the all-rounds estimate (class C), as counts:

| Cell | Comparison | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | bare | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | effort | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | downgrade | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | upgrade | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-tool | effort | 200 | 0 | 142 | 0 | 0 | 10 | 15 | 0 | 0 | 0 |
| oa-agent | swap | 200 | 0 | 0 | 0 | 8 | 2 | 2 | 0 | 0 | 0 |
| oa-agent | unswap | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | effort | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | swap | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | unswap | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## What each gate decided: draw campaigns of 3 rounds

Share of campaigns with BLOCK:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 0.0% | 54.5% | 11.5% | 0.0% | 2.5% | 4.0% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-2 | B | 200 | 0.0% | 92.5% | 67.0% | 4.0% | 23.5% | 28.5% | 2.0% | 0.5% | 1.5% |
| an-agent | planted-5 | B | 200 | 10.5% | 99.5% | 96.0% | 55.0% | 72.5% | 78.0% | 38.5% | 26.0% | 28.0% |
| an-agent | planted-10 | B | 200 | 84.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 98.0% | 92.0% | 86.0% |
| an-agent | bare | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 200 | 0.0% | 90.0% | 64.5% | 2.5% | 27.5% | 32.5% | 0.0% | 0.0% | 9.0% |
| an-agent | downgrade | C | 200 | 83.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 68.5% | 44.0% | 98.5% |
| an-agent | upgrade | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 200 | 0.0% | 52.5% | 0.0% | 0.0% | 0.5% | 1.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 200 | 0.0% | 100.0% | 39.0% | 0.0% | 98.0% | 98.0% | 1.5% | 1.0% | 2.0% |
| an-tool | planted-5 | B | 200 | 94.5% | 100.0% | 100.0% | 54.0% | 100.0% | 100.0% | 100.0% | 99.0% | 98.0% |
| an-tool | planted-10 | B | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | effort | C | 200 | 0.0% | 66.0% | 0.0% | 0.0% | 2.5% | 3.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | same | A | 200 | 0.0% | 54.5% | 19.5% | 0.5% | 5.0% | 10.0% | 0.0% | 0.0% | 0.5% |
| oa-agent | planted-2 | B | 200 | 0.5% | 90.5% | 56.5% | 7.5% | 20.0% | 27.0% | 3.5% | 5.0% | 1.5% |
| oa-agent | planted-5 | B | 200 | 17.0% | 100.0% | 96.0% | 54.0% | 68.0% | 68.5% | 37.0% | 28.0% | 28.0% |
| oa-agent | planted-10 | B | 200 | 82.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 95.0% | 88.0% | 90.5% |
| oa-agent | swap | C | 200 | 25.0% | 100.0% | 100.0% | 86.5% | 84.0% | 84.5% | 22.5% | 14.0% | 47.0% |
| oa-agent | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 200 | 0.0% | 83.5% | 43.0% | 0.5% | 7.5% | 12.0% | 0.0% | 0.0% | 1.0% |
| oa-tool | same | A | 200 | 0.0% | 59.5% | 0.0% | 0.0% | 1.0% | 2.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 200 | 0.0% | 100.0% | 51.0% | 0.0% | 88.5% | 89.0% | 1.5% | 1.0% | 0.5% |
| oa-tool | planted-5 | B | 200 | 81.5% | 100.0% | 100.0% | 51.0% | 100.0% | 100.0% | 96.0% | 93.5% | 74.5% |
| oa-tool | planted-10 | B | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | swap | C | 200 | 67.5% | 100.0% | 100.0% | 65.0% | 100.0% | 100.0% | 60.0% | 40.5% | 83.5% |
| oa-tool | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of campaigns with PASS:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 51.0% | 45.5% | 88.5% | 100.0% | 97.5% | 96.0% | 90.0% | 84.5% | 63.5% |
| an-agent | planted-2 | B | 200 | 6.5% | 7.5% | 33.0% | 96.0% | 76.5% | 71.5% | 31.5% | 24.0% | 15.0% |
| an-agent | planted-5 | B | 200 | 0.0% | 0.5% | 4.0% | 45.0% | 27.5% | 22.0% | 1.5% | 0.5% | 2.5% |
| an-agent | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | bare | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-agent | effort | C | 200 | 9.0% | 10.0% | 35.5% | 97.5% | 72.5% | 67.5% | 35.5% | 28.5% | 20.0% |
| an-agent | downgrade | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | upgrade | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | same | A | 200 | 100.0% | 47.5% | 100.0% | 100.0% | 99.5% | 99.0% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-2 | B | 200 | 99.0% | 0.0% | 61.0% | 100.0% | 2.0% | 2.0% | 98.5% | 99.0% | 96.0% |
| an-tool | planted-5 | B | 200 | 0.0% | 0.0% | 0.0% | 46.0% | 0.0% | 0.0% | 0.0% | 0.5% | 0.0% |
| an-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 200 | 100.0% | 34.0% | 100.0% | 100.0% | 97.5% | 97.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | same | A | 200 | 44.0% | 45.5% | 80.5% | 99.5% | 95.0% | 90.0% | 79.0% | 70.5% | 57.0% |
| oa-agent | planted-2 | B | 200 | 5.5% | 9.5% | 43.5% | 92.5% | 80.0% | 73.0% | 39.0% | 27.5% | 26.5% |
| oa-agent | planted-5 | B | 200 | 0.0% | 0.0% | 4.0% | 46.0% | 32.0% | 31.5% | 0.0% | 0.0% | 2.5% |
| oa-agent | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | swap | C | 200 | 0.0% | 0.0% | 0.0% | 13.5% | 16.0% | 15.5% | 0.0% | 0.0% | 0.0% |
| oa-agent | unswap | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 98.0% | 100.0% |
| oa-agent | effort | C | 200 | 7.5% | 16.5% | 57.0% | 99.5% | 92.5% | 88.0% | 25.5% | 14.5% | 37.0% |
| oa-tool | same | A | 200 | 100.0% | 40.5% | 100.0% | 100.0% | 99.0% | 98.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | planted-2 | B | 200 | 90.5% | 0.0% | 49.0% | 100.0% | 11.5% | 11.0% | 98.5% | 98.0% | 78.5% |
| oa-tool | planted-5 | B | 200 | 1.0% | 0.0% | 0.0% | 49.0% | 0.0% | 0.0% | 3.0% | 3.0% | 0.0% |
| oa-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 200 | 0.0% | 0.0% | 0.0% | 35.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | unswap | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |

Share of campaigns with INCONCLUSIVE:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 49.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 10.0% | 15.5% | 36.5% |
| an-agent | planted-2 | B | 200 | 93.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 66.5% | 75.5% | 83.5% |
| an-agent | planted-5 | B | 200 | 89.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 60.0% | 73.5% | 69.5% |
| an-agent | planted-10 | B | 200 | 16.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 2.0% | 8.0% | 14.0% |
| an-agent | bare | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 200 | 91.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 64.5% | 71.5% | 71.0% |
| an-agent | downgrade | C | 200 | 17.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 31.5% | 56.0% | 1.5% |
| an-agent | upgrade | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 200 | 1.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 2.0% |
| an-tool | planted-5 | B | 200 | 5.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.5% | 2.0% |
| an-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | same | A | 200 | 56.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 21.0% | 29.5% | 42.5% |
| oa-agent | planted-2 | B | 200 | 94.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 57.5% | 67.5% | 72.0% |
| oa-agent | planted-5 | B | 200 | 83.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 63.0% | 72.0% | 69.5% |
| oa-agent | planted-10 | B | 200 | 18.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 5.0% | 12.0% | 9.5% |
| oa-agent | swap | C | 200 | 75.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 77.5% | 86.0% | 53.0% |
| oa-agent | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 2.0% | 0.0% |
| oa-agent | effort | C | 200 | 92.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 74.5% | 85.5% | 62.0% |
| oa-tool | same | A | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 200 | 9.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 1.0% | 21.0% |
| oa-tool | planted-5 | B | 200 | 17.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 1.0% | 3.5% | 25.5% |
| oa-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 200 | 32.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 40.0% | 59.5% | 16.5% |
| oa-tool | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of class B campaigns with a wrong verdict (a BLOCK of planted-2, a PASS of planted-5 or planted-10):

| Cell | Comparison | Campaigns | arci_interval wrong | drop_any wrong | drop_2pt wrong | drop_5pt wrong | sign wrong | sign_peek wrong | tost wrong | tost_bonf wrong | run_t wrong |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | planted-2 | 200 | 0.00% | 92.50% | 67.00% | 4.00% | 23.50% | 28.50% | 2.00% | 0.50% | 1.50% |
| an-agent | planted-5 | 200 | 0.00% | 0.50% | 4.00% | 45.00% | 27.50% | 22.00% | 1.50% | 0.50% | 2.50% |
| an-agent | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-2 | 200 | 0.00% | 100.00% | 39.00% | 0.00% | 98.00% | 98.00% | 1.50% | 1.00% | 2.00% |
| an-tool | planted-5 | 200 | 0.00% | 0.00% | 0.00% | 46.00% | 0.00% | 0.00% | 0.00% | 0.50% | 0.00% |
| an-tool | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-2 | 200 | 0.50% | 90.50% | 56.50% | 7.50% | 20.00% | 27.00% | 3.50% | 5.00% | 1.50% |
| oa-agent | planted-5 | 200 | 0.00% | 0.00% | 4.00% | 46.00% | 32.00% | 31.50% | 0.00% | 0.00% | 2.50% |
| oa-agent | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-2 | 200 | 0.00% | 100.00% | 51.00% | 0.00% | 88.50% | 89.00% | 1.50% | 1.00% | 0.50% |
| oa-tool | planted-5 | 200 | 1.00% | 0.00% | 0.00% | 49.00% | 0.00% | 0.00% | 3.00% | 3.00% | 0.00% |
| oa-tool | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |

The rule's interval:

| Cell | Comparison | Class | Campaigns | Claims more | Claims less | Mean width (points) | Mean rounds used |
|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 0 | 0 | 9.7 | 2.9 |
| an-agent | planted-2 | B | 200 | 0 | 0 | 10.5 | 3.0 |
| an-agent | planted-5 | B | 200 | 0 | 0 | 11.3 | 3.0 |
| an-agent | planted-10 | B | 200 | 0 | 0 | 12.7 | 2.4 |
| an-agent | bare | C | 200 | n/a | n/a | 10.4 | 1.9 |
| an-agent | effort | C | 200 | n/a | n/a | 10.2 | 3.0 |
| an-agent | downgrade | C | 200 | n/a | n/a | 14.8 | 2.5 |
| an-agent | upgrade | C | 200 | n/a | n/a | 14.8 | 1.4 |
| an-tool | same | A | 200 | 0 | 0 | 3.8 | 1.3 |
| an-tool | planted-2 | B | 200 | 0 | 0 | 4.1 | 2.1 |
| an-tool | planted-5 | B | 200 | 0 | 0 | 4.6 | 2.4 |
| an-tool | planted-10 | B | 200 | 4 | 0 | 5.2 | 1.1 |
| an-tool | effort | C | 200 | n/a | n/a | 3.9 | 1.4 |
| oa-agent | same | A | 200 | 1 | 0 | 10.3 | 2.9 |
| oa-agent | planted-2 | B | 200 | 1 | 0 | 10.8 | 3.0 |
| oa-agent | planted-5 | B | 200 | 4 | 0 | 11.7 | 2.9 |
| oa-agent | planted-10 | B | 200 | 4 | 0 | 13.2 | 2.4 |
| oa-agent | swap | C | 200 | n/a | n/a | 14.5 | 2.9 |
| oa-agent | unswap | C | 200 | n/a | n/a | 14.5 | 1.7 |
| oa-agent | effort | C | 200 | n/a | n/a | 11.2 | 3.0 |
| oa-tool | same | A | 200 | 0 | 0 | 4.4 | 1.5 |
| oa-tool | planted-2 | B | 200 | 0 | 0 | 4.7 | 2.4 |
| oa-tool | planted-5 | B | 200 | 1 | 2 | 5.0 | 2.5 |
| oa-tool | planted-10 | B | 200 | 3 | 0 | 5.6 | 1.1 |
| oa-tool | swap | C | 200 | n/a | n/a | 6.3 | 2.6 |
| oa-tool | unswap | C | 200 | n/a | n/a | 6.3 | 1.0 |

Verdicts against the all-rounds estimate (class C), as counts:

| Cell | Comparison | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | bare | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | effort | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | downgrade | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | upgrade | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-tool | effort | 200 | 0 | 132 | 0 | 0 | 5 | 6 | 0 | 0 | 0 |
| oa-agent | swap | 200 | 0 | 0 | 0 | 27 | 32 | 31 | 0 | 0 | 0 |
| oa-agent | unswap | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | effort | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | swap | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | unswap | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## What each gate decided: draw campaigns of 10 rounds

Share of campaigns with BLOCK:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 0.0% | 62.0% | 1.5% | 0.0% | 4.0% | 8.5% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-2 | B | 200 | 0.0% | 100.0% | 65.0% | 0.0% | 72.0% | 84.5% | 2.5% | 0.0% | 5.5% |
| an-agent | planted-5 | B | 200 | 53.0% | 100.0% | 100.0% | 50.0% | 100.0% | 100.0% | 81.0% | 55.0% | 87.5% |
| an-agent | planted-10 | B | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-agent | bare | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 200 | 0.0% | 100.0% | 70.5% | 0.0% | 79.5% | 84.5% | 0.0% | 0.0% | 6.0% |
| an-agent | downgrade | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 97.5% | 42.0% | 100.0% |
| an-agent | upgrade | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 200 | 0.0% | 57.5% | 0.0% | 0.0% | 0.5% | 4.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 200 | 0.0% | 100.0% | 34.5% | 0.0% | 100.0% | 100.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-5 | B | 200 | 100.0% | 100.0% | 100.0% | 61.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-10 | B | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | effort | C | 200 | 0.0% | 81.0% | 0.0% | 0.0% | 7.5% | 8.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | same | A | 200 | 0.0% | 66.5% | 2.5% | 0.0% | 4.5% | 10.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-2 | B | 200 | 0.0% | 99.0% | 52.0% | 0.0% | 55.0% | 70.0% | 0.5% | 0.0% | 2.0% |
| oa-agent | planted-5 | B | 200 | 55.5% | 100.0% | 100.0% | 63.5% | 100.0% | 100.0% | 89.5% | 58.0% | 91.0% |
| oa-agent | planted-10 | B | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | swap | C | 200 | 96.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 27.0% | 6.5% | 100.0% |
| oa-agent | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 200 | 0.0% | 99.5% | 26.5% | 0.0% | 27.0% | 39.5% | 0.0% | 0.0% | 0.0% |
| oa-tool | same | A | 200 | 0.0% | 63.0% | 0.0% | 0.0% | 2.5% | 5.5% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 200 | 0.0% | 100.0% | 56.0% | 0.0% | 100.0% | 100.0% | 0.5% | 0.0% | 0.0% |
| oa-tool | planted-5 | B | 200 | 100.0% | 100.0% | 100.0% | 50.5% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | planted-10 | B | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | swap | C | 200 | 100.0% | 100.0% | 100.0% | 86.0% | 100.0% | 100.0% | 95.0% | 19.5% | 100.0% |
| oa-tool | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of campaigns with PASS:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 100.0% | 38.0% | 98.5% | 100.0% | 96.0% | 91.5% | 100.0% | 100.0% | 100.0% |
| an-agent | planted-2 | B | 200 | 42.5% | 0.0% | 35.0% | 100.0% | 28.0% | 15.5% | 82.0% | 55.5% | 84.0% |
| an-agent | planted-5 | B | 200 | 0.0% | 0.0% | 0.0% | 50.0% | 0.0% | 0.0% | 0.5% | 0.0% | 1.5% |
| an-agent | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | bare | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-agent | effort | C | 200 | 49.5% | 0.0% | 29.5% | 100.0% | 20.5% | 15.5% | 64.5% | 39.5% | 91.5% |
| an-agent | downgrade | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | upgrade | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | same | A | 200 | 100.0% | 42.5% | 100.0% | 100.0% | 99.5% | 96.0% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-2 | B | 200 | 100.0% | 0.0% | 65.5% | 100.0% | 0.0% | 0.0% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-5 | B | 200 | 0.0% | 0.0% | 0.0% | 39.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 200 | 100.0% | 19.0% | 100.0% | 100.0% | 92.5% | 92.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | same | A | 200 | 100.0% | 33.5% | 97.5% | 100.0% | 95.5% | 90.0% | 100.0% | 99.5% | 100.0% |
| oa-agent | planted-2 | B | 200 | 60.0% | 1.0% | 48.0% | 100.0% | 45.0% | 30.0% | 87.0% | 74.5% | 84.5% |
| oa-agent | planted-5 | B | 200 | 0.0% | 0.0% | 0.0% | 36.5% | 0.0% | 0.0% | 0.5% | 0.0% | 0.5% |
| oa-agent | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | swap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | unswap | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | effort | C | 200 | 75.0% | 0.5% | 73.5% | 100.0% | 73.0% | 60.5% | 56.5% | 10.0% | 100.0% |
| oa-tool | same | A | 200 | 100.0% | 37.0% | 100.0% | 100.0% | 97.5% | 94.5% | 100.0% | 100.0% | 100.0% |
| oa-tool | planted-2 | B | 200 | 100.0% | 0.0% | 44.0% | 100.0% | 0.0% | 0.0% | 99.5% | 100.0% | 100.0% |
| oa-tool | planted-5 | B | 200 | 0.0% | 0.0% | 0.0% | 49.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 200 | 0.0% | 0.0% | 0.0% | 14.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | unswap | C | 200 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |

Share of campaigns with INCONCLUSIVE:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-2 | B | 200 | 57.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 15.5% | 44.5% | 10.5% |
| an-agent | planted-5 | B | 200 | 47.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 18.5% | 45.0% | 11.0% |
| an-agent | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | bare | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 200 | 50.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 35.5% | 60.5% | 2.5% |
| an-agent | downgrade | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 2.5% | 58.0% | 0.0% |
| an-agent | upgrade | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-5 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | same | A | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.5% | 0.0% |
| oa-agent | planted-2 | B | 200 | 40.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 12.5% | 25.5% | 13.5% |
| oa-agent | planted-5 | B | 200 | 44.5% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 10.0% | 42.0% | 8.5% |
| oa-agent | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | swap | C | 200 | 4.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 73.0% | 93.5% | 0.0% |
| oa-agent | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 200 | 25.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 43.5% | 90.0% | 0.0% |
| oa-tool | same | A | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-5 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-10 | B | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 5.0% | 80.5% | 0.0% |
| oa-tool | unswap | C | 200 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of class B campaigns with a wrong verdict (a BLOCK of planted-2, a PASS of planted-5 or planted-10):

| Cell | Comparison | Campaigns | arci_interval wrong | drop_any wrong | drop_2pt wrong | drop_5pt wrong | sign wrong | sign_peek wrong | tost wrong | tost_bonf wrong | run_t wrong |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | planted-2 | 200 | 0.00% | 100.00% | 65.00% | 0.00% | 72.00% | 84.50% | 2.50% | 0.00% | 5.50% |
| an-agent | planted-5 | 200 | 0.00% | 0.00% | 0.00% | 50.00% | 0.00% | 0.00% | 0.50% | 0.00% | 1.50% |
| an-agent | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-2 | 200 | 0.00% | 100.00% | 34.50% | 0.00% | 100.00% | 100.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-5 | 200 | 0.00% | 0.00% | 0.00% | 39.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-2 | 200 | 0.00% | 99.00% | 52.00% | 0.00% | 55.00% | 70.00% | 0.50% | 0.00% | 2.00% |
| oa-agent | planted-5 | 200 | 0.00% | 0.00% | 0.00% | 36.50% | 0.00% | 0.00% | 0.50% | 0.00% | 0.50% |
| oa-agent | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-2 | 200 | 0.00% | 100.00% | 56.00% | 0.00% | 100.00% | 100.00% | 0.50% | 0.00% | 0.00% |
| oa-tool | planted-5 | 200 | 0.00% | 0.00% | 0.00% | 49.50% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-10 | 200 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |

The rule's interval:

| Cell | Comparison | Class | Campaigns | Claims more | Claims less | Mean width (points) | Mean rounds used |
|---|---|---|---|---|---|---|---|
| an-agent | same | A | 200 | 0 | 0 | 5.6 | 5.4 |
| an-agent | planted-2 | B | 200 | 0 | 0 | 5.9 | 9.2 |
| an-agent | planted-5 | B | 200 | 0 | 0 | 6.3 | 8.6 |
| an-agent | planted-10 | B | 200 | 0 | 0 | 6.8 | 4.0 |
| an-agent | bare | C | 200 | n/a | n/a | 5.9 | 2.9 |
| an-agent | effort | C | 200 | n/a | n/a | 5.8 | 8.9 |
| an-agent | downgrade | C | 200 | n/a | n/a | 8.2 | 3.5 |
| an-agent | upgrade | C | 200 | n/a | n/a | 8.2 | 2.0 |
| an-tool | same | A | 200 | 0 | 0 | 2.5 | 2.1 |
| an-tool | planted-2 | B | 200 | 0 | 0 | 2.6 | 3.4 |
| an-tool | planted-5 | B | 200 | 0 | 0 | 2.8 | 4.0 |
| an-tool | planted-10 | B | 200 | 0 | 0 | 3.1 | 2.0 |
| an-tool | effort | C | 200 | n/a | n/a | 2.5 | 2.3 |
| oa-agent | same | A | 200 | 0 | 0 | 5.8 | 5.7 |
| oa-agent | planted-2 | B | 200 | 0 | 0 | 6.0 | 8.9 |
| oa-agent | planted-5 | B | 200 | 1 | 0 | 6.5 | 8.8 |
| oa-agent | planted-10 | B | 200 | 1 | 0 | 7.2 | 3.7 |
| oa-agent | swap | C | 200 | n/a | n/a | 7.9 | 5.8 |
| oa-agent | unswap | C | 200 | n/a | n/a | 7.9 | 2.2 |
| oa-agent | effort | C | 200 | n/a | n/a | 6.3 | 8.5 |
| oa-tool | same | A | 200 | 0 | 0 | 2.7 | 2.4 |
| oa-tool | planted-2 | B | 200 | 0 | 0 | 2.8 | 3.9 |
| oa-tool | planted-5 | B | 200 | 0 | 0 | 3.0 | 4.0 |
| oa-tool | planted-10 | B | 200 | 0 | 2 | 3.2 | 1.9 |
| oa-tool | swap | C | 200 | n/a | n/a | 3.6 | 4.2 |
| oa-tool | unswap | C | 200 | n/a | n/a | 3.6 | 1.6 |

Verdicts against the all-rounds estimate (class C), as counts:

| Cell | Comparison | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | bare | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | effort | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | downgrade | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | upgrade | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-tool | effort | 200 | 0 | 162 | 0 | 0 | 15 | 16 | 0 | 0 | 0 |
| oa-agent | swap | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | unswap | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | effort | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | swap | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | unswap | 200 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## What each gate decided: block campaigns of 5 rounds

Share of campaigns with BLOCK:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 6 | 0.0% | 66.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-2 | B | 6 | 0.0% | 83.3% | 66.7% | 0.0% | 66.7% | 66.7% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-5 | B | 6 | 33.3% | 100.0% | 100.0% | 66.7% | 66.7% | 66.7% | 66.7% | 33.3% | 66.7% |
| an-agent | planted-10 | B | 6 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-agent | bare | C | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 6 | 0.0% | 83.3% | 50.0% | 0.0% | 50.0% | 50.0% | 0.0% | 0.0% | 16.7% |
| an-agent | downgrade | C | 6 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 83.3% | 33.3% | 100.0% |
| an-agent | upgrade | C | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 6 | 0.0% | 50.0% | 0.0% | 0.0% | 16.7% | 16.7% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 6 | 0.0% | 100.0% | 50.0% | 0.0% | 100.0% | 100.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-5 | B | 6 | 100.0% | 100.0% | 100.0% | 50.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-10 | B | 6 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | effort | C | 6 | 0.0% | 66.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | same | A | 6 | 0.0% | 50.0% | 16.7% | 0.0% | 0.0% | 16.7% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-2 | B | 6 | 0.0% | 100.0% | 50.0% | 0.0% | 33.3% | 50.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-5 | B | 6 | 16.7% | 100.0% | 100.0% | 66.7% | 100.0% | 100.0% | 33.3% | 50.0% | 33.3% |
| oa-agent | planted-10 | B | 6 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | swap | C | 6 | 50.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 16.7% | 16.7% | 83.3% |
| oa-agent | unswap | C | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 6 | 0.0% | 100.0% | 33.3% | 0.0% | 16.7% | 33.3% | 0.0% | 0.0% | 0.0% |
| oa-tool | same | A | 6 | 0.0% | 50.0% | 0.0% | 0.0% | 0.0% | 16.7% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 6 | 0.0% | 100.0% | 50.0% | 0.0% | 100.0% | 100.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-5 | B | 6 | 100.0% | 100.0% | 100.0% | 50.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | planted-10 | B | 6 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | swap | C | 6 | 100.0% | 100.0% | 100.0% | 66.7% | 100.0% | 100.0% | 66.7% | 33.3% | 100.0% |
| oa-tool | unswap | C | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of campaigns with PASS:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 6 | 83.3% | 33.3% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 83.3% | 83.3% |
| an-agent | planted-2 | B | 6 | 16.7% | 16.7% | 33.3% | 100.0% | 33.3% | 33.3% | 33.3% | 16.7% | 33.3% |
| an-agent | planted-5 | B | 6 | 0.0% | 0.0% | 0.0% | 33.3% | 33.3% | 33.3% | 0.0% | 0.0% | 33.3% |
| an-agent | planted-10 | B | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | bare | C | 6 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-agent | effort | C | 6 | 16.7% | 16.7% | 50.0% | 100.0% | 50.0% | 50.0% | 50.0% | 16.7% | 50.0% |
| an-agent | downgrade | C | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | upgrade | C | 6 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | same | A | 6 | 100.0% | 50.0% | 100.0% | 100.0% | 83.3% | 83.3% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-2 | B | 6 | 100.0% | 0.0% | 50.0% | 100.0% | 0.0% | 0.0% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-5 | B | 6 | 0.0% | 0.0% | 0.0% | 50.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-10 | B | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 6 | 100.0% | 33.3% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | same | A | 6 | 50.0% | 50.0% | 83.3% | 100.0% | 100.0% | 83.3% | 100.0% | 83.3% | 83.3% |
| oa-agent | planted-2 | B | 6 | 16.7% | 0.0% | 50.0% | 100.0% | 66.7% | 50.0% | 50.0% | 33.3% | 50.0% |
| oa-agent | planted-5 | B | 6 | 0.0% | 0.0% | 0.0% | 33.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-10 | B | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | swap | C | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | unswap | C | 6 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | effort | C | 6 | 16.7% | 0.0% | 66.7% | 100.0% | 83.3% | 66.7% | 50.0% | 33.3% | 66.7% |
| oa-tool | same | A | 6 | 100.0% | 50.0% | 100.0% | 100.0% | 100.0% | 83.3% | 100.0% | 100.0% | 100.0% |
| oa-tool | planted-2 | B | 6 | 100.0% | 0.0% | 50.0% | 100.0% | 0.0% | 0.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | planted-5 | B | 6 | 0.0% | 0.0% | 0.0% | 50.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-10 | B | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 6 | 0.0% | 0.0% | 0.0% | 33.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | unswap | C | 6 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |

Share of campaigns with INCONCLUSIVE:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 6 | 16.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 16.7% | 16.7% |
| an-agent | planted-2 | B | 6 | 83.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 66.7% | 83.3% | 66.7% |
| an-agent | planted-5 | B | 6 | 66.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 33.3% | 66.7% | 0.0% |
| an-agent | planted-10 | B | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | bare | C | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 6 | 83.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 50.0% | 83.3% | 33.3% |
| an-agent | downgrade | C | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 16.7% | 66.7% | 0.0% |
| an-agent | upgrade | C | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-5 | B | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-10 | B | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | same | A | 6 | 50.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 16.7% | 16.7% |
| oa-agent | planted-2 | B | 6 | 83.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 50.0% | 66.7% | 50.0% |
| oa-agent | planted-5 | B | 6 | 83.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 66.7% | 50.0% | 66.7% |
| oa-agent | planted-10 | B | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | swap | C | 6 | 50.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 83.3% | 83.3% | 16.7% |
| oa-agent | unswap | C | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 6 | 83.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 50.0% | 66.7% | 33.3% |
| oa-tool | same | A | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-5 | B | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-10 | B | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 33.3% | 66.7% | 0.0% |
| oa-tool | unswap | C | 6 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of class B campaigns with a wrong verdict (a BLOCK of planted-2, a PASS of planted-5 or planted-10):

| Cell | Comparison | Campaigns | arci_interval wrong | drop_any wrong | drop_2pt wrong | drop_5pt wrong | sign wrong | sign_peek wrong | tost wrong | tost_bonf wrong | run_t wrong |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | planted-2 | 6 | 0.00% | 83.33% | 66.67% | 0.00% | 66.67% | 66.67% | 0.00% | 0.00% | 0.00% |
| an-agent | planted-5 | 6 | 0.00% | 0.00% | 0.00% | 33.33% | 33.33% | 33.33% | 0.00% | 0.00% | 33.33% |
| an-agent | planted-10 | 6 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-2 | 6 | 0.00% | 100.00% | 50.00% | 0.00% | 100.00% | 100.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-5 | 6 | 0.00% | 0.00% | 0.00% | 50.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-10 | 6 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-2 | 6 | 0.00% | 100.00% | 50.00% | 0.00% | 33.33% | 50.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-5 | 6 | 0.00% | 0.00% | 0.00% | 33.33% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-10 | 6 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-2 | 6 | 0.00% | 100.00% | 50.00% | 0.00% | 100.00% | 100.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-5 | 6 | 0.00% | 0.00% | 0.00% | 50.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-10 | 6 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |

The rule's interval:

| Cell | Comparison | Class | Campaigns | Claims more | Claims less | Mean width (points) | Mean rounds used |
|---|---|---|---|---|---|---|---|
| an-agent | same | A | 6 | 0 | 0 | 7.6 | 3.8 |
| an-agent | planted-2 | B | 6 | 0 | 0 | 8.2 | 4.5 |
| an-agent | planted-5 | B | 6 | 0 | 0 | 8.8 | 5.0 |
| an-agent | planted-10 | B | 6 | 0 | 0 | 9.5 | 3.3 |
| an-agent | bare | C | 6 | n/a | n/a | 8.1 | 2.2 |
| an-agent | effort | C | 6 | n/a | n/a | 7.9 | 4.8 |
| an-agent | downgrade | C | 6 | n/a | n/a | 11.4 | 3.2 |
| an-agent | upgrade | C | 6 | n/a | n/a | 11.4 | 1.3 |
| an-tool | same | A | 6 | 0 | 0 | 3.3 | 2.0 |
| an-tool | planted-2 | B | 6 | 0 | 0 | 3.5 | 3.0 |
| an-tool | planted-5 | B | 6 | 0 | 0 | 3.8 | 2.8 |
| an-tool | planted-10 | B | 6 | 1 | 0 | 4.3 | 1.3 |
| an-tool | effort | C | 6 | n/a | n/a | 3.3 | 2.0 |
| oa-agent | same | A | 6 | 0 | 0 | 7.8 | 4.2 |
| oa-agent | planted-2 | B | 6 | 0 | 0 | 8.2 | 4.8 |
| oa-agent | planted-5 | B | 6 | 0 | 0 | 8.7 | 5.0 |
| oa-agent | planted-10 | B | 6 | 0 | 0 | 9.7 | 2.7 |
| oa-agent | swap | C | 6 | n/a | n/a | 11.2 | 4.7 |
| oa-agent | unswap | C | 6 | n/a | n/a | 11.2 | 1.8 |
| oa-agent | effort | C | 6 | n/a | n/a | 8.8 | 5.0 |
| oa-tool | same | A | 6 | 0 | 0 | 3.8 | 2.0 |
| oa-tool | planted-2 | B | 6 | 0 | 0 | 3.9 | 2.7 |
| oa-tool | planted-5 | B | 6 | 0 | 0 | 4.1 | 3.7 |
| oa-tool | planted-10 | B | 6 | 0 | 0 | 4.5 | 1.5 |
| oa-tool | swap | C | 6 | n/a | n/a | 5.0 | 3.3 |
| oa-tool | unswap | C | 6 | n/a | n/a | 5.0 | 1.0 |

Verdicts against the all-rounds estimate (class C), as counts:

| Cell | Comparison | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | bare | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | effort | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | downgrade | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | upgrade | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-tool | effort | 6 | 0 | 4 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | swap | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | unswap | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | effort | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | swap | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | unswap | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## What each gate decided: block campaigns of 3 rounds

Share of campaigns with BLOCK:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 10 | 0.0% | 60.0% | 10.0% | 0.0% | 0.0% | 10.0% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-2 | B | 10 | 0.0% | 90.0% | 70.0% | 0.0% | 20.0% | 30.0% | 0.0% | 0.0% | 10.0% |
| an-agent | planted-5 | B | 10 | 10.0% | 100.0% | 90.0% | 50.0% | 70.0% | 70.0% | 30.0% | 30.0% | 10.0% |
| an-agent | planted-10 | B | 10 | 80.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 90.0% | 80.0% |
| an-agent | bare | C | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 10 | 0.0% | 100.0% | 50.0% | 10.0% | 30.0% | 30.0% | 0.0% | 0.0% | 10.0% |
| an-agent | downgrade | C | 10 | 90.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 70.0% | 50.0% | 100.0% |
| an-agent | upgrade | C | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 10 | 0.0% | 70.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 10 | 0.0% | 100.0% | 30.0% | 0.0% | 100.0% | 100.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-5 | B | 10 | 100.0% | 100.0% | 100.0% | 50.0% | 100.0% | 100.0% | 100.0% | 100.0% | 90.0% |
| an-tool | planted-10 | B | 10 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | effort | C | 10 | 0.0% | 80.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | same | A | 10 | 0.0% | 50.0% | 10.0% | 0.0% | 0.0% | 10.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-2 | B | 10 | 0.0% | 100.0% | 70.0% | 0.0% | 20.0% | 40.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-5 | B | 10 | 10.0% | 100.0% | 100.0% | 50.0% | 80.0% | 80.0% | 30.0% | 20.0% | 20.0% |
| oa-agent | planted-10 | B | 10 | 90.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 90.0% |
| oa-agent | swap | C | 10 | 10.0% | 100.0% | 100.0% | 90.0% | 90.0% | 90.0% | 10.0% | 20.0% | 40.0% |
| oa-agent | unswap | C | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 10 | 0.0% | 80.0% | 30.0% | 0.0% | 10.0% | 10.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | same | A | 10 | 0.0% | 40.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 10 | 0.0% | 100.0% | 50.0% | 0.0% | 80.0% | 90.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-5 | B | 10 | 70.0% | 100.0% | 100.0% | 50.0% | 100.0% | 100.0% | 90.0% | 90.0% | 50.0% |
| oa-tool | planted-10 | B | 10 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | swap | C | 10 | 70.0% | 100.0% | 100.0% | 70.0% | 100.0% | 100.0% | 60.0% | 40.0% | 90.0% |
| oa-tool | unswap | C | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of campaigns with PASS:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 10 | 40.0% | 40.0% | 90.0% | 100.0% | 100.0% | 90.0% | 80.0% | 60.0% | 60.0% |
| an-agent | planted-2 | B | 10 | 10.0% | 10.0% | 30.0% | 100.0% | 80.0% | 70.0% | 20.0% | 10.0% | 10.0% |
| an-agent | planted-5 | B | 10 | 0.0% | 0.0% | 10.0% | 50.0% | 30.0% | 30.0% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-10 | B | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | bare | C | 10 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-agent | effort | C | 10 | 0.0% | 0.0% | 50.0% | 90.0% | 70.0% | 70.0% | 50.0% | 40.0% | 40.0% |
| an-agent | downgrade | C | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | upgrade | C | 10 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | same | A | 10 | 100.0% | 30.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-2 | B | 10 | 100.0% | 0.0% | 70.0% | 100.0% | 0.0% | 0.0% | 100.0% | 100.0% | 90.0% |
| an-tool | planted-5 | B | 10 | 0.0% | 0.0% | 0.0% | 50.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-10 | B | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 10 | 100.0% | 20.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | same | A | 10 | 40.0% | 50.0% | 90.0% | 100.0% | 100.0% | 90.0% | 80.0% | 70.0% | 70.0% |
| oa-agent | planted-2 | B | 10 | 10.0% | 0.0% | 30.0% | 100.0% | 80.0% | 60.0% | 30.0% | 30.0% | 30.0% |
| oa-agent | planted-5 | B | 10 | 0.0% | 0.0% | 0.0% | 50.0% | 20.0% | 20.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-10 | B | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | swap | C | 10 | 0.0% | 0.0% | 0.0% | 10.0% | 10.0% | 10.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | unswap | C | 10 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | effort | C | 10 | 10.0% | 20.0% | 70.0% | 100.0% | 90.0% | 90.0% | 20.0% | 20.0% | 40.0% |
| oa-tool | same | A | 10 | 100.0% | 60.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | planted-2 | B | 10 | 80.0% | 0.0% | 50.0% | 100.0% | 20.0% | 10.0% | 100.0% | 100.0% | 80.0% |
| oa-tool | planted-5 | B | 10 | 0.0% | 0.0% | 0.0% | 50.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-10 | B | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 10 | 0.0% | 0.0% | 0.0% | 30.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | unswap | C | 10 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |

Share of campaigns with INCONCLUSIVE:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 10 | 60.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 20.0% | 40.0% | 40.0% |
| an-agent | planted-2 | B | 10 | 90.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 80.0% | 90.0% | 80.0% |
| an-agent | planted-5 | B | 10 | 90.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 70.0% | 70.0% | 90.0% |
| an-agent | planted-10 | B | 10 | 20.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 10.0% | 20.0% |
| an-agent | bare | C | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 10 | 100.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 50.0% | 60.0% | 50.0% |
| an-agent | downgrade | C | 10 | 10.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 30.0% | 50.0% | 0.0% |
| an-agent | upgrade | C | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 10.0% |
| an-tool | planted-5 | B | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 10.0% |
| an-tool | planted-10 | B | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | same | A | 10 | 60.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 20.0% | 30.0% | 30.0% |
| oa-agent | planted-2 | B | 10 | 90.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 70.0% | 70.0% | 70.0% |
| oa-agent | planted-5 | B | 10 | 90.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 70.0% | 80.0% | 80.0% |
| oa-agent | planted-10 | B | 10 | 10.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 10.0% |
| oa-agent | swap | C | 10 | 90.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 90.0% | 80.0% | 60.0% |
| oa-agent | unswap | C | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 10 | 90.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 80.0% | 80.0% | 60.0% |
| oa-tool | same | A | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 10 | 20.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 20.0% |
| oa-tool | planted-5 | B | 10 | 30.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 10.0% | 10.0% | 50.0% |
| oa-tool | planted-10 | B | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 10 | 30.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 40.0% | 60.0% | 10.0% |
| oa-tool | unswap | C | 10 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of class B campaigns with a wrong verdict (a BLOCK of planted-2, a PASS of planted-5 or planted-10):

| Cell | Comparison | Campaigns | arci_interval wrong | drop_any wrong | drop_2pt wrong | drop_5pt wrong | sign wrong | sign_peek wrong | tost wrong | tost_bonf wrong | run_t wrong |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | planted-2 | 10 | 0.00% | 90.00% | 70.00% | 0.00% | 20.00% | 30.00% | 0.00% | 0.00% | 10.00% |
| an-agent | planted-5 | 10 | 0.00% | 0.00% | 10.00% | 50.00% | 30.00% | 30.00% | 0.00% | 0.00% | 0.00% |
| an-agent | planted-10 | 10 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-2 | 10 | 0.00% | 100.00% | 30.00% | 0.00% | 100.00% | 100.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-5 | 10 | 0.00% | 0.00% | 0.00% | 50.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-10 | 10 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-2 | 10 | 0.00% | 100.00% | 70.00% | 0.00% | 20.00% | 40.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-5 | 10 | 0.00% | 0.00% | 0.00% | 50.00% | 20.00% | 20.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-10 | 10 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-2 | 10 | 0.00% | 100.00% | 50.00% | 0.00% | 80.00% | 90.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-5 | 10 | 0.00% | 0.00% | 0.00% | 50.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-10 | 10 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |

The rule's interval:

| Cell | Comparison | Class | Campaigns | Claims more | Claims less | Mean width (points) | Mean rounds used |
|---|---|---|---|---|---|---|---|
| an-agent | same | A | 10 | 0 | 0 | 9.7 | 2.8 |
| an-agent | planted-2 | B | 10 | 0 | 0 | 10.6 | 3.0 |
| an-agent | planted-5 | B | 10 | 0 | 0 | 11.5 | 3.0 |
| an-agent | planted-10 | B | 10 | 0 | 0 | 12.7 | 2.3 |
| an-agent | bare | C | 10 | n/a | n/a | 10.4 | 1.8 |
| an-agent | effort | C | 10 | n/a | n/a | 10.3 | 3.0 |
| an-agent | downgrade | C | 10 | n/a | n/a | 14.9 | 2.3 |
| an-agent | upgrade | C | 10 | n/a | n/a | 14.9 | 1.2 |
| an-tool | same | A | 10 | 0 | 0 | 3.9 | 1.2 |
| an-tool | planted-2 | B | 10 | 0 | 0 | 4.0 | 2.2 |
| an-tool | planted-5 | B | 10 | 0 | 0 | 4.6 | 2.4 |
| an-tool | planted-10 | B | 10 | 0 | 0 | 5.0 | 1.0 |
| an-tool | effort | C | 10 | n/a | n/a | 4.0 | 1.5 |
| oa-agent | same | A | 10 | 0 | 0 | 10.2 | 2.8 |
| oa-agent | planted-2 | B | 10 | 0 | 0 | 10.7 | 2.9 |
| oa-agent | planted-5 | B | 10 | 0 | 0 | 11.3 | 3.0 |
| oa-agent | planted-10 | B | 10 | 0 | 0 | 12.8 | 2.3 |
| oa-agent | swap | C | 10 | n/a | n/a | 14.6 | 2.8 |
| oa-agent | unswap | C | 10 | n/a | n/a | 14.6 | 1.7 |
| oa-agent | effort | C | 10 | n/a | n/a | 11.2 | 3.0 |
| oa-tool | same | A | 10 | 0 | 0 | 4.5 | 1.2 |
| oa-tool | planted-2 | B | 10 | 0 | 0 | 4.7 | 2.4 |
| oa-tool | planted-5 | B | 10 | 0 | 0 | 5.0 | 2.6 |
| oa-tool | planted-10 | B | 10 | 0 | 0 | 5.7 | 1.1 |
| oa-tool | swap | C | 10 | n/a | n/a | 6.3 | 2.5 |
| oa-tool | unswap | C | 10 | n/a | n/a | 6.3 | 1.0 |

Verdicts against the all-rounds estimate (class C), as counts:

| Cell | Comparison | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | bare | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | effort | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | downgrade | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | upgrade | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-tool | effort | 10 | 0 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | swap | 10 | 0 | 0 | 0 | 1 | 1 | 1 | 0 | 0 | 0 |
| oa-agent | unswap | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | effort | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | swap | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | unswap | 10 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## What each gate decided: block campaigns of 10 rounds

Share of campaigns with BLOCK:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 3 | 0.0% | 66.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-2 | B | 3 | 0.0% | 100.0% | 66.7% | 0.0% | 66.7% | 66.7% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-5 | B | 3 | 66.7% | 100.0% | 100.0% | 33.3% | 100.0% | 100.0% | 66.7% | 66.7% | 66.7% |
| an-agent | planted-10 | B | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-agent | bare | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 3 | 0.0% | 100.0% | 66.7% | 0.0% | 66.7% | 66.7% | 0.0% | 0.0% | 33.3% |
| an-agent | downgrade | C | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 33.3% | 100.0% |
| an-agent | upgrade | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 3 | 0.0% | 66.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 3 | 0.0% | 100.0% | 0.0% | 0.0% | 100.0% | 100.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-5 | B | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-10 | B | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | effort | C | 3 | 0.0% | 66.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | same | A | 3 | 0.0% | 33.3% | 0.0% | 0.0% | 0.0% | 33.3% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-2 | B | 3 | 0.0% | 100.0% | 33.3% | 0.0% | 33.3% | 100.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-5 | B | 3 | 100.0% | 100.0% | 100.0% | 66.7% | 100.0% | 100.0% | 100.0% | 66.7% | 100.0% |
| oa-agent | planted-10 | B | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | swap | C | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 33.3% | 33.3% | 100.0% |
| oa-agent | unswap | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 3 | 0.0% | 100.0% | 33.3% | 0.0% | 33.3% | 33.3% | 0.0% | 0.0% | 0.0% |
| oa-tool | same | A | 3 | 0.0% | 33.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 3 | 0.0% | 100.0% | 66.7% | 0.0% | 100.0% | 100.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-5 | B | 3 | 100.0% | 100.0% | 100.0% | 0.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | planted-10 | B | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | swap | C | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 0.0% | 100.0% |
| oa-tool | unswap | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of campaigns with PASS:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 3 | 100.0% | 33.3% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-agent | planted-2 | B | 3 | 33.3% | 0.0% | 33.3% | 100.0% | 33.3% | 33.3% | 66.7% | 33.3% | 100.0% |
| an-agent | planted-5 | B | 3 | 0.0% | 0.0% | 0.0% | 66.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-10 | B | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | bare | C | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-agent | effort | C | 3 | 66.7% | 0.0% | 33.3% | 100.0% | 33.3% | 33.3% | 66.7% | 33.3% | 66.7% |
| an-agent | downgrade | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | upgrade | C | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | same | A | 3 | 100.0% | 33.3% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-2 | B | 3 | 100.0% | 0.0% | 100.0% | 100.0% | 0.0% | 0.0% | 100.0% | 100.0% | 100.0% |
| an-tool | planted-5 | B | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-10 | B | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 3 | 100.0% | 33.3% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | same | A | 3 | 100.0% | 66.7% | 100.0% | 100.0% | 100.0% | 66.7% | 100.0% | 100.0% | 100.0% |
| oa-agent | planted-2 | B | 3 | 66.7% | 0.0% | 66.7% | 100.0% | 66.7% | 0.0% | 66.7% | 66.7% | 66.7% |
| oa-agent | planted-5 | B | 3 | 0.0% | 0.0% | 0.0% | 33.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-10 | B | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | swap | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | unswap | C | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-agent | effort | C | 3 | 66.7% | 0.0% | 66.7% | 100.0% | 66.7% | 66.7% | 66.7% | 33.3% | 100.0% |
| oa-tool | same | A | 3 | 100.0% | 66.7% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | planted-2 | B | 3 | 100.0% | 0.0% | 33.3% | 100.0% | 0.0% | 0.0% | 100.0% | 100.0% | 100.0% |
| oa-tool | planted-5 | B | 3 | 0.0% | 0.0% | 0.0% | 100.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-10 | B | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | unswap | C | 3 | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% |

Share of campaigns with INCONCLUSIVE:

| Cell | Comparison | Class | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | planted-2 | B | 3 | 66.7% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 33.3% | 66.7% | 0.0% |
| an-agent | planted-5 | B | 3 | 33.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 33.3% | 33.3% | 33.3% |
| an-agent | planted-10 | B | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | bare | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-agent | effort | C | 3 | 33.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 33.3% | 66.7% | 0.0% |
| an-agent | downgrade | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 66.7% | 0.0% |
| an-agent | upgrade | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | same | A | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-2 | B | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-5 | B | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | planted-10 | B | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| an-tool | effort | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | same | A | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | planted-2 | B | 3 | 33.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 33.3% | 33.3% | 33.3% |
| oa-agent | planted-5 | B | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 33.3% | 0.0% |
| oa-agent | planted-10 | B | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | swap | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 66.7% | 66.7% | 0.0% |
| oa-agent | unswap | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-agent | effort | C | 3 | 33.3% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 33.3% | 66.7% | 0.0% |
| oa-tool | same | A | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-2 | B | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-5 | B | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | planted-10 | B | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| oa-tool | swap | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 100.0% | 0.0% |
| oa-tool | unswap | C | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

Share of class B campaigns with a wrong verdict (a BLOCK of planted-2, a PASS of planted-5 or planted-10):

| Cell | Comparison | Campaigns | arci_interval wrong | drop_any wrong | drop_2pt wrong | drop_5pt wrong | sign wrong | sign_peek wrong | tost wrong | tost_bonf wrong | run_t wrong |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | planted-2 | 3 | 0.00% | 100.00% | 66.67% | 0.00% | 66.67% | 66.67% | 0.00% | 0.00% | 0.00% |
| an-agent | planted-5 | 3 | 0.00% | 0.00% | 0.00% | 66.67% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-agent | planted-10 | 3 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-2 | 3 | 0.00% | 100.00% | 0.00% | 0.00% | 100.00% | 100.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-5 | 3 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| an-tool | planted-10 | 3 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-2 | 3 | 0.00% | 100.00% | 33.33% | 0.00% | 33.33% | 100.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-5 | 3 | 0.00% | 0.00% | 0.00% | 33.33% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-agent | planted-10 | 3 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-2 | 3 | 0.00% | 100.00% | 66.67% | 0.00% | 100.00% | 100.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-5 | 3 | 0.00% | 0.00% | 0.00% | 100.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |
| oa-tool | planted-10 | 3 | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% | 0.00% |

The rule's interval:

| Cell | Comparison | Class | Campaigns | Claims more | Claims less | Mean width (points) | Mean rounds used |
|---|---|---|---|---|---|---|---|
| an-agent | same | A | 3 | 0 | 0 | 5.3 | 5.0 |
| an-agent | planted-2 | B | 3 | 0 | 0 | 6.0 | 8.0 |
| an-agent | planted-5 | B | 3 | 0 | 0 | 6.0 | 7.0 |
| an-agent | planted-10 | B | 3 | 0 | 0 | 6.7 | 4.7 |
| an-agent | bare | C | 3 | n/a | n/a | 5.8 | 2.7 |
| an-agent | effort | C | 3 | n/a | n/a | 5.7 | 8.3 |
| an-agent | downgrade | C | 3 | n/a | n/a | 8.2 | 4.7 |
| an-agent | upgrade | C | 3 | n/a | n/a | 8.2 | 2.0 |
| an-tool | same | A | 3 | 0 | 0 | 2.3 | 2.0 |
| an-tool | planted-2 | B | 3 | 0 | 0 | 2.5 | 3.3 |
| an-tool | planted-5 | B | 3 | 0 | 0 | 3.0 | 3.7 |
| an-tool | planted-10 | B | 3 | 0 | 0 | 3.0 | 2.0 |
| an-tool | effort | C | 3 | n/a | n/a | 2.7 | 2.7 |
| oa-agent | same | A | 3 | 0 | 0 | 5.8 | 6.7 |
| oa-agent | planted-2 | B | 3 | 0 | 0 | 6.0 | 9.3 |
| oa-agent | planted-5 | B | 3 | 0 | 0 | 6.2 | 9.0 |
| oa-agent | planted-10 | B | 3 | 0 | 0 | 7.0 | 3.3 |
| oa-agent | swap | C | 3 | n/a | n/a | 8.2 | 5.7 |
| oa-agent | unswap | C | 3 | n/a | n/a | 8.2 | 2.3 |
| oa-agent | effort | C | 3 | n/a | n/a | 6.3 | 8.0 |
| oa-tool | same | A | 3 | 0 | 0 | 2.8 | 2.0 |
| oa-tool | planted-2 | B | 3 | 0 | 0 | 3.0 | 3.7 |
| oa-tool | planted-5 | B | 3 | 0 | 0 | 3.0 | 3.7 |
| oa-tool | planted-10 | B | 3 | 0 | 0 | 3.2 | 1.7 |
| oa-tool | swap | C | 3 | n/a | n/a | 3.8 | 4.3 |
| oa-tool | unswap | C | 3 | n/a | n/a | 3.8 | 2.0 |

Verdicts against the all-rounds estimate (class C), as counts:

| Cell | Comparison | Campaigns | arci_interval | drop_any | drop_2pt | drop_5pt | sign | sign_peek | tost | tost_bonf | run_t |
|---|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | bare | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | effort | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | downgrade | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-agent | upgrade | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| an-tool | effort | 3 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | swap | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | unswap | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-agent | effort | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | swap | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| oa-tool | unswap | 3 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## Forecasts

| Cell | Comparison | Class | Split | Loss rate | Gain rate | Forecast B / P / I | Observed B / P / I | Error (points) | p |  |
|---|---|---|---|---|---|---|---|---|---|---|
| an-agent | same | A | halves | 2.82% | 2.70% | 0.0% / 89.1% / 10.9% | 0.0% / 83.0% / 17.0% | 6.1 | 130/200 |  |
| an-agent | same | A | odd-even | 3.19% | 2.64% | 0.0% / 79.6% / 20.4% | 0.0% / 93.5% / 6.5% | 13.9 | 108/200 |  |
| an-agent | planted-2 | B | halves | 4.84% | 2.63% | 0.1% / 23.0% / 76.9% | 0.0% / 7.5% / 92.5% | 15.6 | 95/200 |  |
| an-agent | planted-2 | B | odd-even | 5.35% | 2.57% | 0.6% / 11.3% / 88.1% | 0.0% / 25.5% / 74.5% | 14.2 | 79/200 |  |
| an-agent | planted-5 | B | halves | 7.35% | 2.51% | 17.6% / 0.5% / 81.9% | 15.0% / 0.0% / 85.0% | 3.1 | 182/200 |  |
| an-agent | planted-5 | B | odd-even | 7.50% | 2.43% | 23.8% / 0.0% / 76.2% | 10.0% / 0.0% / 90.0% | 13.8 | 116/200 |  |
| an-agent | planted-10 | B | halves | 11.58% | 2.45% | 94.1% / 0.0% / 5.9% | 100.0% / 0.0% / 0.0% | 5.9 | 82/200 |  |
| an-agent | planted-10 | B | odd-even | 12.85% | 2.36% | 99.2% / 0.0% / 0.8% | 99.0% / 0.0% / 1.0% | 0.2 | 170/200 |  |
| an-agent | bare | C | halves | 1.41% | 5.94% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| an-agent | bare | C | odd-even | 1.88% | 6.39% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| an-agent | effort | C | halves | 4.90% | 2.57% | 0.4% / 19.9% / 79.7% | 0.0% / 18.0% / 82.0% | 2.3 | 186/200 |  |
| an-agent | effort | C | odd-even | 5.35% | 2.43% | 1.1% / 9.0% / 89.9% | 0.0% / 30.5% / 69.5% | 21.5 | 35/200 |  |
| an-agent | downgrade | C | halves | 14.95% | 4.41% | 96.3% / 0.0% / 3.7% | 100.0% / 0.0% / 0.0% | 3.7 | 102/200 |  |
| an-agent | downgrade | C | odd-even | 15.00% | 4.65% | 95.2% / 0.0% / 4.8% | 100.0% / 0.0% / 0.0% | 4.8 | 114/200 |  |
| an-agent | upgrade | C | halves | 4.41% | 14.95% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| an-agent | upgrade | C | odd-even | 4.65% | 15.00% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| an-tool | same | A | halves | 0.80% | 0.71% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| an-tool | same | A | odd-even | 0.77% | 0.75% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| an-tool | planted-2 | B | halves | 2.49% | 0.69% | 0.0% / 99.9% / 0.1% | 0.0% / 100.0% / 0.0% | 0.1 | 10/200 |  |
| an-tool | planted-2 | B | odd-even | 2.55% | 0.73% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| an-tool | planted-5 | B | halves | 5.72% | 0.67% | 99.9% / 0.0% / 0.1% | 100.0% / 0.0% / 0.0% | 0.1 | 151/200 |  |
| an-tool | planted-5 | B | odd-even | 5.52% | 0.72% | 99.7% / 0.0% / 0.3% | 100.0% / 0.0% / 0.0% | 0.3 | 160/200 |  |
| an-tool | planted-10 | B | halves | 10.60% | 0.62% | 100.0% / 0.0% / 0.0% | 100.0% / 0.0% / 0.0% | 0.0 | 200/200 |  |
| an-tool | planted-10 | B | odd-even | 10.21% | 0.67% | 100.0% / 0.0% / 0.0% | 100.0% / 0.0% / 0.0% | 0.0 | 200/200 |  |
| an-tool | effort | C | halves | 1.14% | 1.11% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| an-tool | effort | C | odd-even | 1.00% | 0.93% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| oa-agent | same | A | halves | 3.68% | 3.06% | 0.0% / 73.0% / 27.0% | 0.0% / 82.5% / 17.5% | 9.5 | 140/200 |  |
| oa-agent | same | A | odd-even | 3.68% | 3.54% | 0.0% / 82.0% / 18.0% | 0.0% / 66.5% / 33.5% | 15.5 | 103/200 |  |
| oa-agent | planted-2 | B | halves | 5.39% | 2.88% | 0.5% / 16.1% / 83.4% | 0.0% / 22.5% / 77.5% | 6.4 | 145/200 |  |
| oa-agent | planted-2 | B | odd-even | 4.93% | 3.47% | 0.0% / 41.0% / 59.0% | 0.0% / 3.0% / 97.0% | 38.0 | 36/200 |  |
| oa-agent | planted-5 | B | halves | 7.78% | 2.76% | 20.4% / 0.3% / 79.3% | 22.5% / 0.0% / 77.5% | 2.1 | 190/200 |  |
| oa-agent | planted-5 | B | odd-even | 7.64% | 3.26% | 10.7% / 1.5% / 87.8% | 39.5% / 0.0% / 60.5% | 28.8 | 19/200 |  |
| oa-agent | planted-10 | B | halves | 12.81% | 2.57% | 98.9% / 0.0% / 1.1% | 100.0% / 0.0% / 0.0% | 1.1 | 133/200 |  |
| oa-agent | planted-10 | B | odd-even | 12.36% | 2.92% | 95.4% / 0.0% / 4.6% | 100.0% / 0.0% / 0.0% | 4.6 | 116/200 |  |
| oa-agent | swap | C | halves | 13.97% | 5.64% | 73.8% / 0.0% / 26.2% | 27.5% / 0.0% / 72.5% | 46.3 | 18/200 |  |
| oa-agent | swap | C | odd-even | 13.96% | 5.97% | 63.9% / 0.0% / 36.1% | 41.5% / 0.0% / 58.5% | 22.4 | 94/200 |  |
| oa-agent | unswap | C | halves | 5.64% | 13.97% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| oa-agent | unswap | C | odd-even | 5.97% | 13.96% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| oa-agent | effort | C | halves | 5.58% | 3.74% | 0.1% / 28.0% / 71.9% | 0.0% / 16.5% / 83.5% | 11.6 | 136/200 |  |
| oa-agent | effort | C | odd-even | 5.97% | 4.03% | 0.1% / 24.4% / 75.5% | 0.0% / 31.5% / 68.5% | 7.1 | 159/200 |  |
| oa-tool | same | A | halves | 2.71% | 2.54% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| oa-tool | same | A | odd-even | 2.60% | 2.75% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| oa-tool | planted-2 | B | halves | 4.49% | 2.47% | 0.0% / 99.2% / 0.8% | 0.0% / 98.5% / 1.5% | 0.7 | 110/200 |  |
| oa-tool | planted-2 | B | odd-even | 4.43% | 2.65% | 0.0% / 99.7% / 0.3% | 0.0% / 97.5% / 2.5% | 2.2 | 24/200 |  |
| oa-tool | planted-5 | B | halves | 7.42% | 2.36% | 97.3% / 0.2% / 2.5% | 95.0% / 0.0% / 5.0% | 2.5 | 102/200 |  |
| oa-tool | planted-5 | B | odd-even | 7.29% | 2.55% | 92.1% / 0.8% / 7.1% | 98.0% / 0.0% / 2.0% | 5.9 | 125/200 |  |
| oa-tool | planted-10 | B | halves | 12.13% | 2.21% | 100.0% / 0.0% / 0.0% | 100.0% / 0.0% / 0.0% | 0.0 | 200/200 |  |
| oa-tool | planted-10 | B | odd-even | 11.96% | 2.29% | 100.0% / 0.0% / 0.0% | 100.0% / 0.0% / 0.0% | 0.0 | 200/200 |  |
| oa-tool | swap | C | halves | 11.68% | 6.36% | 89.1% / 0.3% / 10.6% | 99.0% / 0.0% / 1.0% | 9.9 | 80/200 |  |
| oa-tool | swap | C | odd-even | 11.93% | 6.17% | 95.9% / 0.1% / 4.0% | 93.5% / 0.0% / 6.5% | 2.5 | 127/200 |  |
| oa-tool | unswap | C | halves | 6.36% | 11.68% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |
| oa-tool | unswap | C | odd-even | 6.17% | 11.93% | 0.0% / 100.0% / 0.0% | 0.0% / 100.0% / 0.0% | 0.0 | 200/200 |  |

