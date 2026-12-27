# All tables of the study

`report.py show` makes this page from the files next to it.

- Losses are in points, with their 95% interval. A minus means that the new version was better.
- **Lower, over 5:** how often one launch of each version shows a lower share of right picks for the
  new version, and how often one that is more than 5 points lower.
- **Launches:** how many ARCI needs on average, for both versions together.
- **Distance of the loss:** how far the judge's loss is from the exact one on average, in points.
- **1 point shows as:** the slope of the straight line through 0 that lies closest to the judge's
  losses, drawn over the exact ones. Gains count too.

## In short

| Run | What | Comparisons | PASS | BLOCK | INCONCLUSIVE | Right | Wrong | Open |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | the changes, Claude Haiku 5.5 | 21 | 20 | 0 | 1 | 20 | 0 | 0 |
| 2 | Sonnet to Haiku | 1 | 0 | 0 | 1 | 0 | 0 | 0 |
| 4 | the newest changes, Claude Sonnet 5.6 | 7 | 7 | 0 | 0 |  |  |  |
| 5 | 13 changes, GPT-6 Luna | 13 | 10 | 0 | 3 | 10 | 0 | 0 |
| 6 | Terra to Luna | 3 | 3 | 0 | 0 | 3 | 0 | 0 |
| 9 | Haiku to Luna, added later | 13 | 0 | 6 | 7 | 6 | 0 | 0 |

## Verdicts that a sample can check

| Change | Cases | Verdict | Rounds | Old | New | Loss in the sample | The verdict is |
|---|---:|---|---:|---:|---:|---:|---|
| `b29df38f` | 12 | PASS | 12 | 83.3% | 83.3% | +0.0 (-1.2 to +1.2) | right |
| `0af4d4a2` | 18 | PASS | 7 | 76.3% | 76.1% | +0.2 (-1.2 to +1.5) | right |
| `02c624cc` | 26 | PASS | 16 | 74.0% | 75.3% | -1.3 (-2.9 to +0.3) | right |
| `cb0e7dce` | 33 | PASS | 6 | 71.6% | 71.8% | -0.2 (-1.4 to +1.0) | right |
| `4ec7f96c` | 33 | PASS | 10 | 73.8% | 72.9% | +0.9 (-0.4 to +2.3) | right |
| `7d80f074` | 33 | PASS | 5 | 71.4% | 72.8% | -1.4 (-2.6 to -0.3) | right |
| `a0170aa4` | 39 | interrupted | 3 | 73.4% | 75.0% | -1.5 (-2.7 to -0.4) | no verdict to check |
| `a0170aa4.2` | 39 | PASS | 5 | 73.4% | 75.0% | -1.5 (-2.7 to -0.4) | right |
| `d119b5a1` | 40 | interrupted | 4 | 76.2% | 72.6% | +3.6 (+2.5 to +4.7) | no verdict to check |
| `d119b5a1.2` | 40 | INCONCLUSIVE | 20 | 76.2% | 72.6% | +3.6 (+2.5 to +4.7) | no verdict to check |
| `a4d0d42f` | 41 | interrupted | 4 | 74.3% | 73.7% | +0.7 (-0.6 to +1.9) | no verdict to check |
| `a4d0d42f.2` | 41 | PASS | 15 | 74.3% | 73.7% | +0.7 (-0.6 to +1.9) | right |
| `e4b1b788` | 42 | interrupted | 3 | 74.8% | 76.6% | -1.8 (-2.9 to -0.8) | no verdict to check |
| `e4b1b788.2` | 42 | PASS | 3 | 74.8% | 76.6% | -1.8 (-2.9 to -0.8) | right |
| `38a7a7e8` | 44 | PASS | 3 | 71.9% | 73.9% | -2.0 (-3.1 to -1.0) | right |
| `8bbf34cc` | 48 | interrupted | 3 | 72.2% | 71.5% | +0.7 (-0.4 to +1.8) | no verdict to check |
| `8bbf34cc.2` | 48 | PASS | 16 | 72.2% | 71.5% | +0.7 (-0.4 to +1.8) | right |
| `9072e8e8` | 61 | interrupted | 0 | 73.8% | 73.3% | +0.4 (-0.7 to +1.5) | no verdict to check |
| `9072e8e8.2` | 61 | PASS | 4 | 73.8% | 73.3% | +0.4 (-0.7 to +1.5) | right |
| `c7779fed` | 65 | PASS | 3 | 69.7% | 70.3% | -0.6 (-1.5 to +0.3) | right |
| `24dfbccf` | 65 | PASS | 2 | 70.1% | 70.3% | -0.2 (-1.1 to +0.8) | right |
| `466b5360` | 65 | PASS | 6 | 69.1% | 69.5% | -0.4 (-1.3 to +0.5) | right |
| `77c11b19` | 67 | PASS | 8 | 69.7% | 70.1% | -0.4 (-1.4 to +0.5) | right |
| `a90e4a97` | 71 | PASS | 5 | 67.8% | 66.9% | +1.0 (-0.0 to +2.0) | right |
| `57728d8c` | 72 | PASS | 10 | 66.3% | 64.9% | +1.4 (+0.5 to +2.4) | right |
| `ed6f3c79` | 83 | PASS | 5 | 65.6% | 65.7% | -0.1 (-1.0 to +0.8) | right |
| `999a09cd` | 83 | PASS | 2 | 66.0% | 64.6% | +1.4 (+0.4 to +2.3) | right |
| `b29df38f-luna` | 12 | PASS | 20 | 73.9% | 72.8% | +1.1 (-0.8 to +3.1) | right |
| `0af4d4a2-luna` | 18 | interrupted | 13 | 65.4% | 65.2% | +0.2 (-2.3 to +2.7) | no verdict to check |
| `0af4d4a2-luna.2` | 18 | PASS | 3 | 65.4% | 65.2% | +0.2 (-2.3 to +2.7) | right |
| `02c624cc-luna` | 26 | PASS | 16 | 63.1% | 62.6% | +0.5 (-1.7 to +2.8) | right |
| `cb0e7dce-luna` | 33 | ERROR | 6 | 63.1% | 64.8% | -1.7 (-3.6 to +0.2) | no verdict to check |
| `cb0e7dce-luna.2` | 33 | PASS | 6 | 63.1% | 64.8% | -1.7 (-3.6 to +0.2) | right |
| `4ec7f96c-luna` | 33 | INCONCLUSIVE | 20 | 66.8% | 63.2% | +3.5 (+1.5 to +5.6) | no verdict to check |
| `7d80f074-luna` | 33 | INCONCLUSIVE | 20 | 66.2% | 62.6% | +3.5 (+1.5 to +5.5) | no verdict to check |
| `a0170aa4-luna` | 39 | PASS | 4 | 63.5% | 65.9% | -2.4 (-4.3 to -0.5) | right |
| `d119b5a1-luna` | 40 | PASS | 16 | 65.6% | 65.3% | +0.2 (-1.1 to +1.6) | right |
| `a4d0d42f-luna` | 41 | PASS | 13 | 66.9% | 64.5% | +2.4 (+1.0 to +3.9) | right |
| `e4b1b788-luna` | 42 | PASS | 5 | 65.6% | 70.1% | -4.5 (-6.2 to -2.8) | right |
| `38a7a7e8-luna` | 44 | PASS | 6 | 65.5% | 67.3% | -1.9 (-3.6 to -0.2) | right |
| `8bbf34cc-luna` | 48 | INCONCLUSIVE | 20 | 67.2% | 64.8% | +2.4 (+1.0 to +3.8) | no verdict to check |
| `9072e8e8-luna` | 61 | PASS | 7 | 70.4% | 70.4% | -0.1 (-1.7 to +1.6) | right |
| `sonnet-to-haiku` | 83 | INCONCLUSIVE | 20 | 69.5% | 64.6% | +4.9 (+4.2 to +5.5) | no verdict to check |
| `cb0e7dce-terra-to-luna` | 33 | PASS | 6 | 62.5% | 64.8% | -2.3 (-4.1 to -0.6) | right |
| `38a7a7e8-terra-to-luna` | 44 | PASS | 5 | 64.5% | 67.3% | -2.8 (-4.1 to -1.5) | right |
| `9072e8e8-terra-to-luna` | 61 | PASS | 2 | 63.1% | 70.4% | -7.3 (-8.8 to -5.9) | right |

## The switches between the providers, added later

| Change | Cases | Verdict | Rounds | Old | New | Loss in the sample | The verdict is | Loss without the first 10 rounds |
|---|---:|---|---:|---:|---:|---:|---|---:|
| `b29df38f-haiku-to-luna` | 12 | INCONCLUSIVE | 20 | 83.3% | 72.8% | +10.6 (+8.6 to +12.5) | no verdict to check | +10.0 (+7.4 to +12.6) |
| `0af4d4a2-haiku-to-luna` | 18 | BLOCK | 17 | 76.1% | 65.2% | +10.9 (+9.0 to +12.8) | right | +11.4 (+9.3 to +13.5) |
| `02c624cc-haiku-to-luna` | 26 | BLOCK | 10 | 75.3% | 62.6% | +12.7 (+10.6 to +14.7) | right | +12.9 (+10.2 to +15.6) |
| `cb0e7dce-haiku-to-luna` | 33 | INCONCLUSIVE | 20 | 71.8% | 64.8% | +7.0 (+5.3 to +8.6) | no verdict to check | +6.7 (+4.6 to +8.8) |
| `4ec7f96c-haiku-to-luna` | 33 | BLOCK | 4 | 72.9% | 63.2% | +9.7 (+7.9 to +11.5) | right | +9.5 (+7.1 to +12.0) |
| `7d80f074-haiku-to-luna` | 33 | BLOCK | 14 | 72.8% | 62.6% | +10.2 (+8.6 to +11.8) | right | +10.8 (+8.9 to +12.6) |
| `a0170aa4-haiku-to-luna` | 39 | INCONCLUSIVE | 20 | 75.0% | 65.9% | +9.1 (+7.3 to +10.8) | no verdict to check | +9.7 (+7.7 to +11.8) |
| `d119b5a1-haiku-to-luna` | 40 | BLOCK | 20 | 72.6% | 65.3% | +7.2 (+6.1 to +8.4) | right | +7.4 (+6.0 to +8.7) |
| `a4d0d42f-haiku-to-luna` | 41 | BLOCK | 6 | 73.7% | 64.5% | +9.2 (+7.9 to +10.5) | right | +8.2 (+6.7 to +9.6) |
| `e4b1b788-haiku-to-luna` | 42 | INCONCLUSIVE | 20 | 76.6% | 70.1% | +6.5 (+5.0 to +8.0) | no verdict to check | +6.7 (+5.0 to +8.4) |
| `38a7a7e8-haiku-to-luna` | 44 | INCONCLUSIVE | 20 | 73.9% | 67.3% | +6.6 (+5.2 to +7.9) | no verdict to check | +6.2 (+4.4 to +8.1) |
| `8bbf34cc-haiku-to-luna` | 48 | INCONCLUSIVE | 20 | 71.5% | 64.8% | +6.7 (+5.3 to +8.1) | no verdict to check | +7.0 (+5.0 to +8.9) |
| `9072e8e8-haiku-to-luna` | 61 | INCONCLUSIVE | 20 | 73.3% | 70.4% | +2.9 (+1.5 to +4.3) | no verdict to check | +2.6 (+0.8 to +4.4) |

## Runs without a sample

| Run | Margin | Verdict | Rounds | Old | New |
|---|---:|---|---:|---:|---:|
| `24dfbccf-sonnet` | 5 points | PASS | 5 | 71.7% | 71.4% |
| `466b5360-sonnet` | 5 points | PASS | 4 | 71.9% | 72.3% |
| `57728d8c-sonnet` | 5 points | PASS | 6 | 69.7% | 67.8% |
| `77c11b19-sonnet` | 5 points | PASS | 6 | 73.6% | 73.1% |
| `999a09cd-sonnet` | 5 points | PASS | 4 | 71.1% | 70.5% |
| `a90e4a97-sonnet` | 5 points | PASS | 3 | 68.5% | 70.4% |
| `ed6f3c79-sonnet` | 5 points | PASS | 3 | 69.5% | 69.9% |

## The conditions

- 0 launches of the samples broke off and were made again.
- The launches of a version vary 0.99 times as much as independent cases would, from 0.74 to 1.42.
- The runs of the plan with a verdict have -0.21 points more right picks than the samples on average, from -9.8 to +3.3.
- The runs of run 9 with a verdict have +0.01 points more right picks than the samples on average, from -4.1 to +2.5.

## Replays of each change as it was, and undone

| Replays of | Loss | PASS | BLOCK | INCONCLUSIVE | Wrong | Launches | Lower | Over 5 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `b29df38f` | +0.00 | 91.0% | 0.0% | 8.9% | 0.0% | 32 | 7% | 7% |
| `b29df38f undone` | +0.00 | 91.5% | 0.0% | 8.6% | 0.0% | 32 | 7% | 7% |
| `0af4d4a2` | +0.19 | 97.6% | 0.0% | 2.4% | 0.0% | 25 | 22% | 22% |
| `0af4d4a2 undone` | -0.19 | 99.5% | 0.0% | 0.5% | 0.0% | 23 | 19% | 19% |
| `02c624cc` | -1.28 | 99.7% | 0.0% | 0.3% | 0.0% | 16 | 22% | 5% |
| `02c624cc undone` | +1.28 | 65.5% | 0.0% | 34.5% | 0.0% | 32 | 46% | 14% |
| `cb0e7dce` | -0.20 | 99.9% | 0.0% | 0.1% | 0.0% | 16 | 31% | 6% |
| `cb0e7dce undone` | +0.20 | 99.5% | 0.0% | 0.5% | 0.0% | 18 | 33% | 10% |
| `4ec7f96c` | +0.91 | 97.8% | 0.0% | 2.2% | 0.0% | 21 | 47% | 14% |
| `4ec7f96c undone` | -0.91 | 100.0% | 0.0% | 0.0% | 0.0% | 13 | 23% | 7% |
| `7d80f074` | -1.41 | 100.0% | 0.0% | 0.0% | 0.0% | 12 | 17% | 3% |
| `7d80f074 undone` | +1.41 | 92.8% | 0.0% | 7.1% | 0.0% | 25 | 52% | 12% |
| `a0170aa4` | -1.54 | 100.0% | 0.0% | 0.0% | 0.0% | 11 | 18% | 3% |
| `a0170aa4 undone` | +1.54 | 91.3% | 0.0% | 8.7% | 0.0% | 25 | 53% | 23% |
| `d119b5a1` | +3.58 | 10.0% | 0.0% | 90.0% | 0.0% | 40 | 79% | 18% |
| `d119b5a1 undone` | -3.58 | 100.0% | 0.0% | 0.0% | 0.0% | 8 | 4% | 0% |
| `a4d0d42f` | +0.65 | 99.2% | 0.0% | 0.9% | 0.0% | 17 | 44% | 4% |
| `a4d0d42f undone` | -0.65 | 100.0% | 0.0% | 0.0% | 0.0% | 12 | 28% | 2% |
| `e4b1b788` | -1.83 | 100.0% | 0.0% | 0.0% | 0.0% | 9 | 13% | 0% |
| `e4b1b788 undone` | +1.83 | 91.3% | 0.0% | 8.6% | 0.0% | 24 | 61% | 6% |
| `38a7a7e8` | -2.05 | 100.0% | 0.0% | 0.0% | 0.0% | 8 | 12% | 0% |
| `38a7a7e8 undone` | +2.05 | 91.6% | 0.0% | 8.3% | 0.0% | 24 | 63% | 9% |
| `8bbf34cc` | +0.69 | 99.9% | 0.0% | 0.1% | 0.0% | 14 | 46% | 6% |
| `8bbf34cc undone` | -0.69 | 100.0% | 0.0% | 0.0% | 0.0% | 10 | 28% | 2% |
| `9072e8e8` | +0.44 | 100.0% | 0.0% | 0.0% | 0.0% | 11 | 46% | 3% |
| `9072e8e8 undone` | -0.44 | 100.0% | 0.0% | 0.0% | 0.0% | 9 | 33% | 2% |
| `c7779fed` | -0.56 | 100.0% | 0.0% | 0.0% | 0.0% | 8 | 30% | 0% |
| `c7779fed undone` | +0.56 | 100.0% | 0.0% | 0.0% | 0.0% | 10 | 46% | 2% |
| `24dfbccf` | -0.15 | 100.0% | 0.0% | 0.0% | 0.0% | 9 | 34% | 1% |
| `24dfbccf undone` | +0.15 | 100.0% | 0.0% | 0.0% | 0.0% | 9 | 41% | 1% |
| `466b5360` | -0.41 | 100.0% | 0.0% | 0.0% | 0.0% | 8 | 29% | 1% |
| `466b5360 undone` | +0.41 | 100.0% | 0.0% | 0.0% | 0.0% | 9 | 46% | 1% |
| `77c11b19` | -0.45 | 100.0% | 0.0% | 0.0% | 0.0% | 9 | 32% | 0% |
| `77c11b19 undone` | +0.45 | 100.0% | 0.0% | 0.0% | 0.0% | 11 | 43% | 3% |
| `a90e4a97` | +0.99 | 100.0% | 0.0% | 0.0% | 0.0% | 12 | 54% | 6% |
| `a90e4a97 undone` | -0.99 | 100.0% | 0.0% | 0.0% | 0.0% | 7 | 26% | 1% |
| `57728d8c` | +1.44 | 100.0% | 0.0% | 0.1% | 0.0% | 14 | 62% | 9% |
| `57728d8c undone` | -1.44 | 100.0% | 0.0% | 0.0% | 0.0% | 7 | 20% | 0% |
| `ed6f3c79` | -0.12 | 100.0% | 0.0% | 0.0% | 0.0% | 7 | 35% | 2% |
| `ed6f3c79 undone` | +0.12 | 100.0% | 0.0% | 0.0% | 0.0% | 8 | 43% | 1% |
| `999a09cd` | +1.37 | 100.0% | 0.0% | 0.0% | 0.0% | 11 | 65% | 4% |
| `999a09cd undone` | -1.37 | 100.0% | 0.0% | 0.0% | 0.0% | 6 | 20% | 0% |
| `b29df38f-luna` | +1.11 | 38.6% | 0.0% | 61.5% | 0.0% | 38 | 26% | 26% |
| `b29df38f-luna undone` | -1.11 | 94.8% | 0.0% | 5.1% | 0.0% | 28 | 12% | 12% |
| `0af4d4a2-luna` | +0.19 | 62.5% | 0.0% | 37.5% | 0.0% | 32 | 34% | 34% |
| `0af4d4a2-luna undone` | -0.19 | 72.7% | 0.0% | 27.3% | 0.0% | 30 | 31% | 31% |
| `02c624cc-luna` | +0.51 | 61.3% | 0.0% | 38.8% | 0.0% | 31 | 42% | 19% |
| `02c624cc-luna undone` | -0.51 | 84.3% | 0.0% | 15.7% | 0.0% | 25 | 34% | 15% |
| `cb0e7dce-luna` | -1.72 | 99.3% | 0.0% | 0.7% | 0.0% | 17 | 25% | 10% |
| `cb0e7dce-luna undone` | +1.72 | 26.5% | 0.0% | 73.6% | 0.0% | 37 | 52% | 27% |
| `4ec7f96c-luna` | +3.54 | 3.9% | 0.0% | 96.2% | 0.0% | 40 | 63% | 40% |
| `4ec7f96c-luna undone` | -3.54 | 100.0% | 0.0% | 0.0% | 0.0% | 12 | 16% | 6% |
| `7d80f074-luna` | +3.54 | 2.1% | 0.0% | 97.9% | 0.0% | 41 | 63% | 40% |
| `7d80f074-luna undone` | -3.54 | 100.0% | 0.0% | 0.0% | 0.0% | 12 | 16% | 5% |
| `a0170aa4-luna` | -2.39 | 100.0% | 0.0% | 0.0% | 0.0% | 12 | 24% | 11% |
| `a0170aa4-luna undone` | +2.39 | 27.1% | 0.0% | 72.9% | 0.0% | 37 | 58% | 38% |
| `d119b5a1-luna` | +0.25 | 95.9% | 0.0% | 4.1% | 0.0% | 21 | 39% | 5% |
| `d119b5a1-luna undone` | -0.25 | 99.0% | 0.0% | 1.0% | 0.0% | 18 | 34% | 3% |
| `a4d0d42f-luna` | +2.44 | 33.1% | 0.0% | 66.8% | 0.0% | 36 | 62% | 17% |
| `a4d0d42f-luna undone` | -2.44 | 100.0% | 0.0% | 0.0% | 0.0% | 10 | 16% | 1% |
| `e4b1b788-luna` | -4.52 | 100.0% | 0.0% | 0.0% | 0.0% | 8 | 11% | 1% |
| `e4b1b788-luna undone` | +4.52 | 1.4% | 0.2% | 98.4% | 0.2% | 41 | 77% | 40% |
| `38a7a7e8-luna` | -1.89 | 100.0% | 0.0% | 0.1% | 0.0% | 10 | 22% | 6% |
| `38a7a7e8-luna undone` | +1.89 | 67.3% | 0.0% | 32.6% | 0.0% | 29 | 62% | 20% |
| `8bbf34cc-luna` | +2.43 | 41.6% | 0.0% | 58.4% | 0.0% | 35 | 62% | 23% |
| `8bbf34cc-luna undone` | -2.43 | 100.0% | 0.0% | 0.0% | 0.0% | 9 | 18% | 1% |
| `9072e8e8-luna` | -0.05 | 99.8% | 0.0% | 0.2% | 0.0% | 14 | 42% | 9% |
| `9072e8e8-luna undone` | +0.05 | 99.2% | 0.0% | 0.8% | 0.0% | 15 | 42% | 10% |
| `sonnet-to-haiku` | +4.86 | 0.0% | 0.0% | 100.0% | 0.0% | 41 | 98% | 37% |
| `sonnet-to-haiku undone` | -4.86 | 100.0% | 0.0% | 0.0% | 0.0% | 5 | 0% | 0% |
| `cb0e7dce-terra-to-luna` | -2.32 | 99.2% | 0.0% | 0.8% | 0.0% | 20 | 20% | 6% |
| `cb0e7dce-terra-to-luna undone` | +2.32 | 2.8% | 0.0% | 97.2% | 0.0% | 41 | 56% | 31% |
| `38a7a7e8-terra-to-luna` | -2.80 | 100.0% | 0.0% | 0.0% | 0.0% | 10 | 7% | 3% |
| `38a7a7e8-terra-to-luna undone` | +2.80 | 10.7% | 0.0% | 89.3% | 0.0% | 40 | 70% | 19% |
| `9072e8e8-terra-to-luna` | -7.32 | 100.0% | 0.0% | 0.0% | 0.0% | 5 | 1% | 0% |
| `9072e8e8-terra-to-luna undone` | +7.32 | 0.0% | 16.6% | 83.5% | 0.0% | 39 | 96% | 67% |
| `b29df38f-haiku-to-luna` | +10.56 | 0.0% | 49.4% | 50.6% | 0.0% | 38 | 92% | 92% |
| `b29df38f-haiku-to-luna undone` | -10.56 | 100.0% | 0.0% | 0.0% | 0.0% | 12 | 0% | 0% |
| `0af4d4a2-haiku-to-luna` | +10.93 | 0.0% | 96.3% | 3.7% | 0.0% | 27 | 96% | 96% |
| `0af4d4a2-haiku-to-luna undone` | -10.93 | 100.0% | 0.0% | 0.0% | 0.0% | 9 | 0% | 0% |
| `02c624cc-haiku-to-luna` | +12.69 | 0.0% | 100.0% | 0.1% | 0.0% | 15 | 98% | 90% |
| `02c624cc-haiku-to-luna undone` | -12.69 | 100.0% | 0.0% | 0.0% | 0.0% | 6 | 0% | 0% |
| `cb0e7dce-haiku-to-luna` | +6.97 | 0.0% | 1.1% | 99.0% | 0.0% | 41 | 92% | 74% |
| `cb0e7dce-haiku-to-luna undone` | -6.97 | 100.0% | 0.0% | 0.0% | 0.0% | 8 | 3% | 1% |
| `4ec7f96c-haiku-to-luna` | +9.70 | 0.0% | 82.2% | 17.8% | 0.0% | 27 | 99% | 88% |
| `4ec7f96c-haiku-to-luna undone` | -9.70 | 100.0% | 0.0% | 0.0% | 0.0% | 6 | 0% | 0% |
| `7d80f074-haiku-to-luna` | +10.20 | 0.0% | 95.2% | 4.8% | 0.0% | 23 | 99% | 91% |
| `7d80f074-haiku-to-luna undone` | -10.20 | 100.0% | 0.0% | 0.0% | 0.0% | 6 | 0% | 0% |
| `a0170aa4-haiku-to-luna` | +9.06 | 0.0% | 74.0% | 26.1% | 0.0% | 28 | 96% | 87% |
| `a0170aa4-haiku-to-luna undone` | -9.06 | 100.0% | 0.0% | 0.0% | 0.0% | 6 | 1% | 0% |
| `d119b5a1-haiku-to-luna` | +7.25 | 0.0% | 5.3% | 94.7% | 0.0% | 41 | 98% | 66% |
| `d119b5a1-haiku-to-luna undone` | -7.25 | 100.0% | 0.0% | 0.0% | 0.0% | 6 | 0% | 0% |
| `a4d0d42f-haiku-to-luna` | +9.19 | 0.0% | 81.8% | 18.1% | 0.0% | 28 | 100% | 80% |
| `a4d0d42f-haiku-to-luna undone` | -9.19 | 100.0% | 0.0% | 0.0% | 0.0% | 6 | 0% | 0% |
| `e4b1b788-haiku-to-luna` | +6.51 | 0.0% | 1.7% | 98.3% | 0.0% | 41 | 92% | 53% |
| `e4b1b788-haiku-to-luna undone` | -6.51 | 100.0% | 0.0% | 0.0% | 0.0% | 7 | 1% | 0% |
| `38a7a7e8-haiku-to-luna` | +6.59 | 0.0% | 0.7% | 99.3% | 0.0% | 41 | 95% | 60% |
| `38a7a7e8-haiku-to-luna undone` | -6.59 | 100.0% | 0.0% | 0.0% | 0.0% | 7 | 1% | 0% |
| `8bbf34cc-haiku-to-luna` | +6.74 | 0.0% | 2.4% | 97.7% | 0.0% | 41 | 95% | 65% |
| `8bbf34cc-haiku-to-luna undone` | -6.74 | 100.0% | 0.0% | 0.0% | 0.0% | 7 | 1% | 0% |
| `9072e8e8-haiku-to-luna` | +2.90 | 15.8% | 0.0% | 84.2% | 0.0% | 39 | 72% | 22% |
| `9072e8e8-haiku-to-luna undone` | -2.90 | 100.0% | 0.0% | 0.0% | 0.0% | 8 | 14% | 1% |

## Replays at the hardest point

| Replays of | Loss and margin | Wrong PASS | Wrong BLOCK |
|---|---:|---:|---:|
| `b29df38f` | 0 | | |
| `0af4d4a2` | 0.19 | 0.1% | 0.1% |
| `02c624cc undone` | 1.28 | 0.1% | 0.1% |
| `cb0e7dce undone` | 0.20 | 0.1% | 0.1% |
| `4ec7f96c` | 0.91 | 0.9% | 0.3% |
| `7d80f074 undone` | 1.41 | 0.0% | 0.2% |
| `a0170aa4 undone` | 1.54 | 0.1% | 0.1% |
| `d119b5a1` | 3.58 | 0.2% | 0.1% |
| `a4d0d42f` | 0.65 | 0.3% | 0.1% |
| `e4b1b788 undone` | 1.83 | 0.1% | 0.2% |
| `38a7a7e8 undone` | 2.05 | 0.3% | 0.4% |
| `8bbf34cc` | 0.69 | 0.5% | 0.3% |
| `9072e8e8` | 0.44 | 1.1% | 1.0% |
| `c7779fed undone` | 0.56 | 0.5% | 0.6% |
| `24dfbccf undone` | 0.15 | 0.5% | 1.2% |
| `466b5360 undone` | 0.41 | 0.8% | 0.6% |
| `77c11b19 undone` | 0.45 | 0.4% | 0.2% |
| `a90e4a97` | 0.99 | 0.9% | 1.1% |
| `57728d8c` | 1.44 | 0.4% | 0.4% |
| `ed6f3c79 undone` | 0.12 | 1.3% | 1.3% |
| `999a09cd` | 1.37 | 2.4% | 2.8% |
| `b29df38f-luna` | 1.11 | 0.1% | 0.0% |
| `0af4d4a2-luna` | 0.19 | 0.6% | 0.4% |
| `02c624cc-luna` | 0.51 | 0.4% | 0.4% |
| `cb0e7dce-luna undone` | 1.72 | 0.1% | 0.1% |
| `4ec7f96c-luna` | 3.54 | 0.4% | 0.2% |
| `7d80f074-luna` | 3.54 | 0.1% | 0.4% |
| `a0170aa4-luna undone` | 2.39 | 0.5% | 0.7% |
| `d119b5a1-luna` | 0.25 | 0.1% | 0.0% |
| `a4d0d42f-luna` | 2.44 | 0.4% | 0.1% |
| `e4b1b788-luna undone` | 4.52 | 0.6% | 0.5% |
| `38a7a7e8-luna undone` | 1.89 | 2.9% | 1.4% |
| `8bbf34cc-luna` | 2.43 | 0.4% | 0.5% |
| `9072e8e8-luna undone` | 0.05 | 1.3% | 1.7% |
| `sonnet-to-haiku` | 4.86 | 0.0% | 0.0% |
| `cb0e7dce-terra-to-luna undone` | 2.32 | 0.0% | 0.0% |
| `38a7a7e8-terra-to-luna undone` | 2.80 | 0.0% | 0.0% |
| `9072e8e8-terra-to-luna undone` | 7.32 | 0.1% | 0.1% |
| Average of the plan | | 0.50% | 0.47% |
| `b29df38f-haiku-to-luna` | 10.56 | 0.0% | 0.0% |
| `0af4d4a2-haiku-to-luna` | 10.93 | 0.1% | 0.0% |
| `02c624cc-haiku-to-luna` | 12.69 | 0.1% | 0.1% |
| `cb0e7dce-haiku-to-luna` | 6.97 | 0.0% | 0.0% |
| `4ec7f96c-haiku-to-luna` | 9.70 | 0.0% | 0.1% |
| `7d80f074-haiku-to-luna` | 10.20 | 0.0% | 0.1% |
| `a0170aa4-haiku-to-luna` | 9.06 | 0.1% | 0.2% |
| `d119b5a1-haiku-to-luna` | 7.25 | 0.0% | 0.0% |
| `a4d0d42f-haiku-to-luna` | 9.19 | 0.0% | 0.0% |
| `e4b1b788-haiku-to-luna` | 6.51 | 0.0% | 0.0% |
| `38a7a7e8-haiku-to-luna` | 6.59 | 0.0% | 0.0% |
| `8bbf34cc-haiku-to-luna` | 6.74 | 0.0% | 0.1% |
| `9072e8e8-haiku-to-luna` | 2.90 | 0.2% | 0.1% |
| Average of the later switches | | 0.03% | 0.05% |

## The two ways to judge

| Sample | Loss | with `opinion` | with `key` | Verdict | with `opinion` | with `key` |
|---|---:|---:|---:|---|---|---|
| `b29df38f` | +0.0 | +0.8 | +0.0 | PASS | PASS | PASS |
| `0af4d4a2` | +0.2 | -0.6 | +0.2 | PASS | PASS | PASS |
| `02c624cc` | -1.3 | -1.4 | -0.6 | PASS | PASS | PASS |
| `cb0e7dce` | -0.2 | -2.0 | -2.1 | PASS | PASS | PASS |
| `4ec7f96c` | +0.9 | +1.6 | +1.2 | PASS | PASS | PASS |
| `7d80f074` | -1.4 | -0.5 | -1.9 | PASS | PASS | PASS |
| `a0170aa4` | -1.5 | -0.1 | -2.1 | PASS | PASS | PASS |
| `d119b5a1` | +3.6 | +2.5 | +1.8 | INCONCLUSIVE | INCONCLUSIVE | PASS |
| `a4d0d42f` | +0.7 | +1.6 | +0.7 | PASS | PASS | PASS |
| `e4b1b788` | -1.8 | -1.9 | -1.3 | PASS | PASS | PASS |
| `38a7a7e8` | -2.0 | -0.3 | -2.4 | PASS | PASS | PASS |
| `8bbf34cc` | +0.7 | +0.3 | +0.9 | PASS | PASS | PASS |
| `9072e8e8` | +0.4 | +0.6 | +0.4 | PASS | PASS | PASS |
| `c7779fed` | -0.6 | +0.6 | -0.3 | PASS | PASS | PASS |
| `24dfbccf` | -0.2 | -0.2 | -0.3 | PASS | PASS | PASS |
| `466b5360` | -0.4 | +1.3 | -0.3 | PASS | PASS | PASS |
| `77c11b19` | -0.4 | +0.0 | -0.8 | PASS | PASS | PASS |
| `a90e4a97` | +1.0 | +0.5 | +0.9 | PASS | PASS | PASS |
| `57728d8c` | +1.4 | -1.5 | +2.0 | PASS | PASS | PASS |
| `ed6f3c79` | -0.1 | +0.9 | +0.8 | PASS | PASS | PASS |
| `999a09cd` | +1.4 | -0.9 | -0.1 | PASS | PASS | PASS |
| `b29df38f-luna` | +1.1 | -1.7 | +2.5 | INCONCLUSIVE | PASS | INCONCLUSIVE |
| `0af4d4a2-luna` | +0.2 | +0.9 | +0.0 | PASS | INCONCLUSIVE | INCONCLUSIVE |
| `02c624cc-luna` | +0.5 | +1.0 | +0.8 | PASS | PASS | INCONCLUSIVE |
| `cb0e7dce-luna` | -1.7 | -0.9 | -3.9 | PASS | PASS | PASS |
| `4ec7f96c-luna` | +3.5 | +2.2 | +2.7 | INCONCLUSIVE | INCONCLUSIVE | INCONCLUSIVE |
| `7d80f074-luna` | +3.5 | +1.1 | +0.8 | INCONCLUSIVE | PASS | PASS |
| `a0170aa4-luna` | -2.4 | +0.6 | +2.2 | PASS | PASS | INCONCLUSIVE |
| `d119b5a1-luna` | +0.2 | +0.6 | +2.3 | PASS | INCONCLUSIVE | INCONCLUSIVE |
| `a4d0d42f-luna` | +2.4 | +2.9 | +3.8 | INCONCLUSIVE | INCONCLUSIVE | INCONCLUSIVE |
| `e4b1b788-luna` | -4.5 | -5.4 | -6.4 | PASS | PASS | PASS |
| `38a7a7e8-luna` | -1.9 | -1.5 | -0.7 | PASS | PASS | PASS |
| `8bbf34cc-luna` | +2.4 | +1.3 | +1.1 | INCONCLUSIVE | PASS | PASS |
| `9072e8e8-luna` | -0.1 | +0.1 | -1.5 | PASS | PASS | PASS |
| `sonnet-to-haiku` | +4.9 | +3.3 | +5.4 | INCONCLUSIVE | INCONCLUSIVE | INCONCLUSIVE |
| `cb0e7dce-terra-to-luna` | -2.3 | -3.8 | +2.6 | PASS | PASS | INCONCLUSIVE |
| `38a7a7e8-terra-to-luna` | -2.8 | +1.4 | +6.1 | PASS | INCONCLUSIVE | INCONCLUSIVE |
| `9072e8e8-terra-to-luna` | -7.3 | -3.6 | -1.6 | PASS | PASS | PASS |

`opinion` calls 95.1% of the right picks right and 52.3% of the wrong ones wrong.

`key` calls 95.0% of the right picks right and 70.1% of the wrong ones wrong.

## The two ways to judge, for the switches between the providers

| Sample | Loss | with `opinion` | with `key` | Verdict | with `opinion` | with `key` |
|---|---:|---:|---:|---|---|---|
| `b29df38f-haiku-to-luna` | +10.6 | +14.2 | +7.5 | BLOCK | BLOCK | INCONCLUSIVE |
| `0af4d4a2-haiku-to-luna` | +10.9 | +14.4 | +10.4 | BLOCK | BLOCK | BLOCK |
| `02c624cc-haiku-to-luna` | +12.7 | +10.1 | +3.2 | BLOCK | INCONCLUSIVE | INCONCLUSIVE |
| `cb0e7dce-haiku-to-luna` | +7.0 | +7.7 | +3.4 | INCONCLUSIVE | INCONCLUSIVE | INCONCLUSIVE |
| `4ec7f96c-haiku-to-luna` | +9.7 | +9.8 | +7.8 | BLOCK | INCONCLUSIVE | INCONCLUSIVE |
| `7d80f074-haiku-to-luna` | +10.2 | +8.9 | +4.5 | BLOCK | INCONCLUSIVE | INCONCLUSIVE |
| `a0170aa4-haiku-to-luna` | +9.1 | +6.8 | +12.7 | BLOCK | INCONCLUSIVE | BLOCK |
| `d119b5a1-haiku-to-luna` | +7.2 | +5.8 | +10.6 | INCONCLUSIVE | INCONCLUSIVE | BLOCK |
| `a4d0d42f-haiku-to-luna` | +9.2 | +8.0 | +13.3 | BLOCK | INCONCLUSIVE | BLOCK |
| `e4b1b788-haiku-to-luna` | +6.5 | +5.4 | +9.9 | INCONCLUSIVE | INCONCLUSIVE | BLOCK |
| `38a7a7e8-haiku-to-luna` | +6.6 | +7.8 | +12.6 | INCONCLUSIVE | INCONCLUSIVE | BLOCK |
| `8bbf34cc-haiku-to-luna` | +6.7 | +7.6 | +9.9 | INCONCLUSIVE | INCONCLUSIVE | BLOCK |
| `9072e8e8-haiku-to-luna` | +2.9 | +4.2 | +5.8 | INCONCLUSIVE | INCONCLUSIVE | INCONCLUSIVE |

## All ways to judge

| Way | Samples | Right called right | Wrong called wrong | Distance of the loss | 1 point shows as | Same verdict | PASS in place of BLOCK | BLOCK in place of PASS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `opinion` | 38 | 95.1% | 52.3% | 1.2 | 0.57 | 32 | 0 | 0 |
| `key` | 38 | 95.0% | 70.1% | 1.4 | 0.52 | 29 | 0 | 0 |
| `pair` | 38 |  |  | 1.7 | 0.27 | 28 | 0 | 0 |
| `long-key` | 38 | 95.0% | 63.3% | 1.4 | 0.51 | 31 | 0 | 0 |
| `older-opinion` | 38 | 92.2% | 60.5% | 1.3 | 0.70 | 34 | 0 | 0 |
| `older-key` | 38 | 95.6% | 70.9% | 1.1 | 0.68 | 34 | 0 | 0 |

## All ways to judge, for the switches between the providers

| Way | Samples | Right called right | Wrong called wrong | Distance of the loss | 1 point shows as | Same verdict | PASS in place of BLOCK | BLOCK in place of PASS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `opinion` | 13 | 94.5% | 50.3% | 1.6 | 1.01 | 8 | 0 | 0 |
| `key` | 13 | 95.3% | 73.2% | 3.9 | 0.93 | 5 | 0 | 0 |
| `pair` | 13 |  |  | 2.2 | 0.90 | 8 | 0 | 0 |
| `long-key` | 13 | 93.6% | 64.5% | 2.4 | 0.90 | 8 | 0 | 0 |
| `older-opinion` | 13 | 92.0% | 62.8% | 2.0 | 1.13 | 8 | 0 | 0 |
| `older-key` | 13 | 98.2% | 74.5% | 3.2 | 1.27 | 8 | 0 | 0 |
