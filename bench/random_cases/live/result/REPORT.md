# The live test of Random Case Draw: every number

`python -m bench.random_cases.live.report` writes this page. See [the plan](../PLAN.md).

Halves in this report: anthropic and openai.

## The marks

Part 1 decides. The last two columns count both parts together.

Repeats of part 2 with a result: 102 of 190 (anthropic), 190 of 190 (openai).

| Mark | Part 1 | Reached | Both parts | Reached |
|---|---|---|---|---|
| Wrong verdicts | 0 of 84 clear campaigns | yes | 1 of 409 clear campaigns | yes |
| Right verdicts | 84 of 84 clear campaigns | yes | 408 of 409 clear campaigns | yes |
| Fewer runs | in apify, deepagents, mapbox | yes | in apify, deepagents, mapbox | yes |
| Clean records | 84 of 84 campaigns | yes | 436 of 436 campaigns | yes |
| One task alone | apart in no project | yes | apart in no project | yes |

## Wrong verdicts

| Campaign | Verdict | Right verdict | Measured loss |
|---|---|---|---:|
| campaign-mapbox-gpt-6-luna-worse-8 | PASS | BLOCK | +13.8 |

## The losses, from the full runs, and the verdicts

The verdicts of both parts, with the repeats.

| Project | Model | Comparison | Old passed | New passed | Loss | Error | Right verdict | PASS | BLOCK | No verdict |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| apify | claude-haiku-5-5 | change | 96.6% | 97.5% | -0.9 | 0.7 | PASS | 13 | 0 | 0 |
| apify | claude-haiku-5-5 | worse | 96.6% | 81.2% | +15.3 | 0.8 | BLOCK | 0 | 13 | 0 |
| apify | claude-haiku-5-5 | same | 97.5% | 97.5% | 0.0 | exact | PASS | 12 | 0 | 0 |
| deepagents | claude-haiku-5-5 | change | 95.2% | 96.1% | -0.9 | 0.5 | PASS | 9 | 0 | 0 |
| deepagents | claude-haiku-5-5 | worse | 95.3% | 54.5% | +40.8 | 1.1 | BLOCK | 0 | 9 | 0 |
| deepagents | claude-haiku-5-5 | same | 95.3% | 95.3% | 0.0 | exact | PASS | 10 | 0 | 0 |
| mapbox | claude-haiku-5-5 | change | 76.1% | 84.9% | -8.8 | 1.9 | PASS | 8 | 0 | 0 |
| mapbox | claude-haiku-5-5 | worse | 89.2% | 71.8% | +17.5 | 1.1 | BLOCK | 0 | 9 | 0 |
| mapbox | claude-haiku-5-5 | same | 89.2% | 89.2% | 0.0 | exact | PASS | 9 | 0 | 0 |
| apify | claude-sonnet-5-6 | change | 97.0% | 97.0% | 0.0 | 0.5 | PASS | 5 | 0 | 0 |
| apify | claude-sonnet-5-6 | worse | 97.3% | 68.2% | +29.2 | 1.0 | BLOCK | 0 | 5 | 0 |
| apify | claude-haiku-5-5 | later (part 2) | 97.5% | 96.6% | +0.9 | 0.6 | PASS | 13 | 0 | 0 |
| apify | claude-haiku-5-5 | close (part 2) | 96.6% | 88.2% | +8.3 | 0.9 | not clear | 1 | 0 | 12 |
| deepagents | claude-haiku-5-5 | later (part 2) | 96.1% | 95.3% | +0.8 | 0.6 | PASS | 9 | 0 | 0 |
| deepagents | claude-haiku-5-5 | commit (part 2) | 95.3% | 95.6% | -0.3 | 0.5 | PASS | 9 | 0 | 0 |
| mapbox | claude-haiku-5-5 | wording (part 2) | 80.2% | 89.2% | -9.1 | 1.3 | PASS | 9 | 0 | 0 |
| mapbox | claude-haiku-5-5 | tools (part 2) | 88.4% | 89.2% | -0.9 | 1.2 | PASS | 9 | 0 | 0 |
| apify | claude-sonnet-5-6 | later (part 2) | 97.0% | 97.3% | -0.3 | 0.6 | PASS | 5 | 0 | 0 |
| apify | claude-sonnet-5-6 | same (part 2) | 97.0% | 97.0% | 0.0 | exact | PASS | 5 | 0 | 0 |
| apify | gpt-6-luna | change | 90.2% | 89.0% | +1.2 | 0.9 | PASS | 14 | 0 | 0 |
| apify | gpt-6-luna | worse | 91.7% | 67.3% | +24.4 | 1.1 | BLOCK | 0 | 14 | 0 |
| apify | gpt-6-luna | same | 89.0% | 89.0% | 0.0 | exact | PASS | 14 | 0 | 0 |
| deepagents | gpt-6-luna | change | 88.5% | 88.4% | +0.1 | 1.1 | PASS | 14 | 0 | 0 |
| deepagents | gpt-6-luna | worse | 90.9% | 17.0% | +74.0 | 1.1 | BLOCK | 0 | 14 | 0 |
| deepagents | gpt-6-luna | same | 90.9% | 90.9% | 0.0 | exact | PASS | 14 | 0 | 0 |
| mapbox | gpt-6-luna | change | 84.6% | 91.2% | -6.6 | 1.9 | PASS | 14 | 0 | 0 |
| mapbox | gpt-6-luna | worse | 94.8% | 81.0% | +13.8 | 1.5 | BLOCK | 1 | 13 | 0 |
| mapbox | gpt-6-luna | same | 94.8% | 94.8% | 0.0 | exact | PASS | 14 | 0 | 0 |
| apify | gpt-6.1-terra | change | 94.6% | 95.5% | -0.9 | 0.7 | PASS | 13 | 0 | 0 |
| apify | gpt-6.1-terra | worse | 96.4% | 72.9% | +23.5 | 1.0 | BLOCK | 0 | 13 | 0 |
| apify | gpt-6-luna | later (part 2) | 89.0% | 91.7% | -2.7 | 0.8 | PASS | 14 | 0 | 0 |
| apify | gpt-6-luna | close (part 2) | 91.7% | 83.0% | +8.6 | 0.9 | not clear | 0 | 0 | 14 |
| deepagents | gpt-6-luna | later (part 2) | 88.4% | 90.9% | -2.5 | 0.8 | PASS | 14 | 0 | 0 |
| deepagents | gpt-6-luna | commit (part 2) | 89.8% | 89.8% | 0.0 | 0.7 | PASS | 14 | 0 | 0 |
| mapbox | gpt-6-luna | wording (part 2) | 75.4% | 94.8% | -19.4 | 1.8 | PASS | 14 | 0 | 0 |
| mapbox | gpt-6-luna | tools (part 2) | 95.7% | 94.8% | +0.9 | 1.5 | PASS | 14 | 0 | 0 |
| apify | gpt-6.1-terra | later (part 2) | 95.5% | 96.4% | -0.9 | 0.7 | PASS | 13 | 0 | 0 |
| apify | gpt-6.1-terra | same (part 2) | 95.5% | 95.5% | 0.0 | exact | PASS | 13 | 0 | 0 |

## Every campaign

| Part | Project | Model | Comparison | No. | Verdict | Pairs | Lost | Runs | Cost | Minutes | Checked |
|---|---|---|---|---|---|---:|---:|---:|---:|---:|---:|
| 1 | apify | claude-haiku-5-5 | change | 1 | PASS | 34 | 0 | 152 | $0.05 | 2 | yes |
| 1 | apify | claude-haiku-5-5 | change | 2 | PASS | 71 | 0 | 226 | $0.09 | 4 | yes |
| 1 | apify | claude-haiku-5-5 | change | 3 | PASS | 39 | 0 | 162 | $0.07 | 2 | yes |
| 1 | apify | claude-haiku-5-5 | change | 4 | PASS | 35 | 0 | 154 | $0.04 | 2 | yes |
| 2 | apify | claude-haiku-5-5 | change | 5 | PASS | 61 | 0 | 206 | $0.05 | 3 | yes |
| 2 | apify | claude-haiku-5-5 | change | 6 | PASS | 51 | 0 | 186 | $0.06 | 2 | yes |
| 2 | apify | claude-haiku-5-5 | change | 7 | PASS | 75 | 0 | 234 | $0.07 | 4 | yes |
| 2 | apify | claude-haiku-5-5 | change | 8 | PASS | 32 | 0 | 148 | $0.04 | 2 | yes |
| 2 | apify | claude-haiku-5-5 | change | 9 | PASS | 31 | 0 | 146 | $0.04 | 2 | yes |
| 2 | apify | claude-haiku-5-5 | change | 10 | PASS | 97 | 0 | 278 | $0.07 | 4 | yes |
| 2 | apify | claude-haiku-5-5 | change | 11 | PASS | 39 | 0 | 162 | $0.04 | 2 | yes |
| 2 | apify | claude-haiku-5-5 | change | 12 | PASS | 44 | 0 | 172 | $0.06 | 2 | yes |
| 2 | apify | claude-haiku-5-5 | change | 13 | PASS | 49 | 0 | 182 | $0.05 | 2 | yes |
| 1 | apify | claude-haiku-5-5 | worse | 1 | BLOCK | 420 | 0 | 924 | $0.24 | 22 | yes |
| 1 | apify | claude-haiku-5-5 | worse | 2 | BLOCK | 78 | 0 | 240 | $0.09 | 4 | yes |
| 1 | apify | claude-haiku-5-5 | worse | 3 | BLOCK | 140 | 0 | 364 | $0.11 | 6 | yes |
| 1 | apify | claude-haiku-5-5 | worse | 4 | BLOCK | 377 | 0 | 838 | $0.21 | 19 | yes |
| 2 | apify | claude-haiku-5-5 | worse | 5 | BLOCK | 126 | 0 | 336 | $0.09 | 6 | yes |
| 2 | apify | claude-haiku-5-5 | worse | 6 | BLOCK | 83 | 0 | 250 | $0.08 | 4 | yes |
| 2 | apify | claude-haiku-5-5 | worse | 7 | BLOCK | 854 | 0 | 1,792 | $0.49 | 39 | yes |
| 2 | apify | claude-haiku-5-5 | worse | 8 | BLOCK | 244 | 0 | 572 | $0.18 | 11 | yes |
| 2 | apify | claude-haiku-5-5 | worse | 9 | BLOCK | 126 | 0 | 336 | $0.12 | 6 | yes |
| 2 | apify | claude-haiku-5-5 | worse | 10 | BLOCK | 180 | 0 | 444 | $0.14 | 8 | yes |
| 2 | apify | claude-haiku-5-5 | worse | 11 | BLOCK | 392 | 0 | 868 | $0.24 | 18 | yes |
| 2 | apify | claude-haiku-5-5 | worse | 12 | BLOCK | 115 | 0 | 314 | $0.09 | 6 | yes |
| 2 | apify | claude-haiku-5-5 | worse | 13 | BLOCK | 149 | 0 | 382 | $0.11 | 7 | yes |
| 1 | apify | claude-haiku-5-5 | same | 1 | PASS | 36 | 0 | 156 | $0.04 | 2 | yes |
| 1 | apify | claude-haiku-5-5 | same | 2 | PASS | 68 | 0 | 220 | $0.05 | 4 | yes |
| 1 | apify | claude-haiku-5-5 | same | 3 | PASS | 30 | 0 | 144 | $0.06 | 2 | yes |
| 1 | apify | claude-haiku-5-5 | same | 4 | PASS | 35 | 0 | 154 | $0.04 | 2 | yes |
| 2 | apify | claude-haiku-5-5 | same | 5 | PASS | 34 | 0 | 152 | $0.05 | 2 | yes |
| 2 | apify | claude-haiku-5-5 | same | 6 | PASS | 31 | 0 | 146 | $0.06 | 2 | yes |
| 2 | apify | claude-haiku-5-5 | same | 7 | PASS | 68 | 0 | 220 | $0.08 | 3 | yes |
| 2 | apify | claude-haiku-5-5 | same | 8 | PASS | 80 | 0 | 244 | $0.09 | 4 | yes |
| 2 | apify | claude-haiku-5-5 | same | 9 | PASS | 38 | 0 | 160 | $0.07 | 2 | yes |
| 2 | apify | claude-haiku-5-5 | same | 10 | PASS | 36 | 0 | 156 | $0.05 | 2 | yes |
| 2 | apify | claude-haiku-5-5 | same | 11 | PASS | 38 | 0 | 160 | $0.05 | 2 | yes |
| 2 | apify | claude-haiku-5-5 | same | 12 | PASS | 76 | 0 | 236 | $0.07 | 3 | yes |
| 1 | deepagents | claude-haiku-5-5 | change | 1 | PASS | 37 | 0 | 194 | $0.12 | 12 | yes |
| 1 | deepagents | claude-haiku-5-5 | change | 2 | PASS | 33 | 0 | 186 | $0.14 | 12 | yes |
| 1 | deepagents | claude-haiku-5-5 | change | 3 | PASS | 37 | 0 | 194 | $0.15 | 14 | yes |
| 1 | deepagents | claude-haiku-5-5 | change | 4 | PASS | 114 | 0 | 348 | $0.21 | 25 | yes |
| 2 | deepagents | claude-haiku-5-5 | change | 5 | PASS | 43 | 0 | 206 | $0.16 | 14 | yes |
| 2 | deepagents | claude-haiku-5-5 | change | 6 | PASS | 42 | 0 | 204 | $0.15 | 13 | yes |
| 2 | deepagents | claude-haiku-5-5 | change | 7 | PASS | 37 | 0 | 194 | $0.14 | 13 | yes |
| 2 | deepagents | claude-haiku-5-5 | change | 8 | PASS | 41 | 0 | 202 | $0.14 | 14 | yes |
| 2 | deepagents | claude-haiku-5-5 | change | 9 | PASS | 36 | 0 | 192 | $0.12 | 12 | yes |
| 1 | deepagents | claude-haiku-5-5 | worse | 1 | BLOCK | 41 | 0 | 202 | $0.14 | 15 | yes |
| 1 | deepagents | claude-haiku-5-5 | worse | 2 | BLOCK | 27 | 0 | 174 | $0.09 | 10 | yes |
| 1 | deepagents | claude-haiku-5-5 | worse | 3 | BLOCK | 24 | 0 | 168 | $0.10 | 10 | yes |
| 1 | deepagents | claude-haiku-5-5 | worse | 4 | BLOCK | 18 | 0 | 156 | $0.10 | 10 | yes |
| 2 | deepagents | claude-haiku-5-5 | worse | 5 | BLOCK | 13 | 0 | 146 | $0.09 | 8 | yes |
| 2 | deepagents | claude-haiku-5-5 | worse | 6 | BLOCK | 27 | 0 | 174 | $0.09 | 10 | yes |
| 2 | deepagents | claude-haiku-5-5 | worse | 7 | BLOCK | 20 | 0 | 160 | $0.09 | 9 | yes |
| 2 | deepagents | claude-haiku-5-5 | worse | 8 | BLOCK | 18 | 0 | 156 | $0.09 | 9 | yes |
| 2 | deepagents | claude-haiku-5-5 | worse | 9 | BLOCK | 12 | 0 | 144 | $0.09 | 8 | yes |
| 1 | deepagents | claude-haiku-5-5 | same | 1 | PASS | 30 | 0 | 180 | $0.09 | 11 | yes |
| 1 | deepagents | claude-haiku-5-5 | same | 2 | PASS | 39 | 0 | 198 | $0.12 | 13 | yes |
| 1 | deepagents | claude-haiku-5-5 | same | 3 | PASS | 27 | 0 | 174 | $0.10 | 12 | yes |
| 1 | deepagents | claude-haiku-5-5 | same | 4 | PASS | 52 | 0 | 224 | $0.12 | 18 | yes |
| 2 | deepagents | claude-haiku-5-5 | same | 5 | PASS | 40 | 0 | 200 | $0.13 | 14 | yes |
| 2 | deepagents | claude-haiku-5-5 | same | 6 | PASS | 41 | 0 | 202 | $0.10 | 13 | yes |
| 2 | deepagents | claude-haiku-5-5 | same | 7 | PASS | 74 | 0 | 268 | $0.15 | 20 | yes |
| 2 | deepagents | claude-haiku-5-5 | same | 8 | PASS | 66 | 0 | 252 | $0.16 | 20 | yes |
| 2 | deepagents | claude-haiku-5-5 | same | 9 | PASS | 52 | 0 | 224 | $0.13 | 16 | yes |
| 2 | deepagents | claude-haiku-5-5 | same | 10 | PASS | 57 | 0 | 234 | $0.15 | 17 | yes |
| 1 | mapbox | claude-haiku-5-5 | change | 1 | PASS | 46 | 0 | 126 | $0.16 | 10 | yes |
| 1 | mapbox | claude-haiku-5-5 | change | 2 | PASS | 96 | 0 | 226 | $0.25 | 21 | yes |
| 1 | mapbox | claude-haiku-5-5 | change | 3 | PASS | 34 | 0 | 102 | $0.12 | 8 | yes |
| 1 | mapbox | claude-haiku-5-5 | change | 4 | PASS | 47 | 0 | 128 | $0.15 | 9 | yes |
| 2 | mapbox | claude-haiku-5-5 | change | 5 | PASS | 67 | 0 | 168 | $0.18 | 12 | yes |
| 2 | mapbox | claude-haiku-5-5 | change | 6 | PASS | 77 | 0 | 188 | $0.21 | 13 | yes |
| 2 | mapbox | claude-haiku-5-5 | change | 7 | PASS | 51 | 0 | 136 | $0.16 | 10 | yes |
| 2 | mapbox | claude-haiku-5-5 | change | 8 | PASS | 74 | 0 | 182 | $0.21 | 15 | yes |
| 1 | mapbox | claude-haiku-5-5 | worse | 1 | BLOCK | 173 | 0 | 404 | $0.63 | 44 | yes |
| 1 | mapbox | claude-haiku-5-5 | worse | 2 | BLOCK | 250 | 0 | 558 | $0.85 | 62 | yes |
| 1 | mapbox | claude-haiku-5-5 | worse | 3 | BLOCK | 261 | 0 | 580 | $0.92 | 67 | yes |
| 1 | mapbox | claude-haiku-5-5 | worse | 4 | BLOCK | 106 | 0 | 270 | $0.47 | 32 | yes |
| 2 | mapbox | claude-haiku-5-5 | worse | 5 | BLOCK | 118 | 0 | 294 | $0.43 | 25 | yes |
| 2 | mapbox | claude-haiku-5-5 | worse | 6 | BLOCK | 247 | 0 | 552 | $0.97 | 58 | yes |
| 2 | mapbox | claude-haiku-5-5 | worse | 7 | BLOCK | 371 | 0 | 800 | $1.31 | 93 | yes |
| 2 | mapbox | claude-haiku-5-5 | worse | 8 | BLOCK | 198 | 0 | 454 | $0.81 | 47 | yes |
| 2 | mapbox | claude-haiku-5-5 | worse | 9 | BLOCK | 171 | 0 | 400 | $0.72 | 46 | yes |
| 1 | mapbox | claude-haiku-5-5 | same | 1 | PASS | 50 | 0 | 158 | $0.24 | 15 | yes |
| 1 | mapbox | claude-haiku-5-5 | same | 2 | PASS | 69 | 0 | 196 | $0.30 | 22 | yes |
| 1 | mapbox | claude-haiku-5-5 | same | 3 | PASS | 79 | 0 | 216 | $0.32 | 16 | yes |
| 1 | mapbox | claude-haiku-5-5 | same | 4 | PASS | 91 | 0 | 240 | $0.38 | 26 | yes |
| 2 | mapbox | claude-haiku-5-5 | same | 5 | PASS | 115 | 0 | 288 | $0.46 | 27 | yes |
| 2 | mapbox | claude-haiku-5-5 | same | 6 | PASS | 39 | 0 | 136 | $0.23 | 9 | yes |
| 2 | mapbox | claude-haiku-5-5 | same | 7 | PASS | 55 | 0 | 168 | $0.25 | 13 | yes |
| 2 | mapbox | claude-haiku-5-5 | same | 8 | PASS | 88 | 0 | 234 | $0.44 | 21 | yes |
| 2 | mapbox | claude-haiku-5-5 | same | 9 | PASS | 64 | 0 | 186 | $0.28 | 14 | yes |
| 1 | apify | claude-sonnet-5-6 | change | 1 | PASS | 37 | 0 | 158 | $1.11 | 2 | yes |
| 1 | apify | claude-sonnet-5-6 | change | 2 | PASS | 35 | 0 | 154 | $0.54 | 2 | yes |
| 1 | apify | claude-sonnet-5-6 | change | 3 | PASS | 41 | 0 | 166 | $1.11 | 3 | yes |
| 2 | apify | claude-sonnet-5-6 | change | 4 | PASS | 30 | 0 | 144 | $1.04 | 2 | yes |
| 2 | apify | claude-sonnet-5-6 | change | 5 | PASS | 39 | 0 | 162 | $0.84 | 2 | yes |
| 1 | apify | claude-sonnet-5-6 | worse | 1 | BLOCK | 28 | 0 | 140 | $0.99 | 2 | yes |
| 1 | apify | claude-sonnet-5-6 | worse | 2 | BLOCK | 40 | 0 | 164 | $0.90 | 3 | yes |
| 1 | apify | claude-sonnet-5-6 | worse | 3 | BLOCK | 33 | 0 | 150 | $1.16 | 3 | yes |
| 2 | apify | claude-sonnet-5-6 | worse | 4 | BLOCK | 30 | 0 | 144 | $0.86 | 2 | yes |
| 2 | apify | claude-sonnet-5-6 | worse | 5 | BLOCK | 57 | 0 | 198 | $1.41 | 4 | yes |
| 2 | apify | claude-haiku-5-5 | later | 1 | PASS | 34 | 0 | 152 | $0.05 | 2 | yes |
| 2 | apify | claude-haiku-5-5 | later | 2 | PASS | 34 | 0 | 152 | $0.04 | 2 | yes |
| 2 | apify | claude-haiku-5-5 | later | 3 | PASS | 35 | 0 | 154 | $0.05 | 2 | yes |
| 2 | apify | claude-haiku-5-5 | later | 4 | PASS | 28 | 0 | 140 | $0.05 | 2 | yes |
| 2 | apify | claude-haiku-5-5 | later | 5 | PASS | 77 | 0 | 238 | $0.07 | 4 | yes |
| 2 | apify | claude-haiku-5-5 | later | 6 | PASS | 62 | 0 | 208 | $0.06 | 3 | yes |
| 2 | apify | claude-haiku-5-5 | later | 7 | PASS | 65 | 0 | 214 | $0.07 | 3 | yes |
| 2 | apify | claude-haiku-5-5 | later | 8 | PASS | 49 | 0 | 182 | $0.08 | 2 | yes |
| 2 | apify | claude-haiku-5-5 | later | 9 | PASS | 40 | 0 | 164 | $0.07 | 2 | yes |
| 2 | apify | claude-haiku-5-5 | later | 10 | PASS | 45 | 0 | 174 | $0.05 | 2 | yes |
| 2 | apify | claude-haiku-5-5 | later | 11 | PASS | 40 | 0 | 164 | $0.04 | 2 | yes |
| 2 | apify | claude-haiku-5-5 | later | 12 | PASS | 53 | 0 | 190 | $0.06 | 2 | yes |
| 2 | apify | claude-haiku-5-5 | later | 13 | PASS | 28 | 0 | 140 | $0.04 | 2 | yes |
| 2 | apify | claude-haiku-5-5 | close | 1 | INCONCLUSIVE | 1000 | 0 | 2,084 | $0.53 | 46 | yes |
| 2 | apify | claude-haiku-5-5 | close | 2 | INCONCLUSIVE | 1000 | 0 | 2,084 | $0.47 | 46 | yes |
| 2 | apify | claude-haiku-5-5 | close | 3 | INCONCLUSIVE | 1000 | 0 | 2,084 | $0.49 | 46 | yes |
| 2 | apify | claude-haiku-5-5 | close | 4 | INCONCLUSIVE | 1000 | 0 | 2,084 | $0.47 | 44 | yes |
| 2 | apify | claude-haiku-5-5 | close | 5 | INCONCLUSIVE | 1000 | 0 | 2,084 | $0.48 | 45 | yes |
| 2 | apify | claude-haiku-5-5 | close | 6 | INCONCLUSIVE | 1000 | 0 | 2,084 | $0.55 | 44 | yes |
| 2 | apify | claude-haiku-5-5 | close | 7 | INCONCLUSIVE | 1000 | 0 | 2,084 | $0.55 | 48 | yes |
| 2 | apify | claude-haiku-5-5 | close | 8 | PASS | 30 | 0 | 144 | $0.04 | 2 | yes |
| 2 | apify | claude-haiku-5-5 | close | 9 | INCONCLUSIVE | 1000 | 0 | 2,084 | $0.58 | 45 | yes |
| 2 | apify | claude-haiku-5-5 | close | 10 | INCONCLUSIVE | 1000 | 0 | 2,084 | $0.53 | 42 | yes |
| 2 | apify | claude-haiku-5-5 | close | 11 | INCONCLUSIVE | 1000 | 0 | 2,084 | $0.51 | 43 | yes |
| 2 | apify | claude-haiku-5-5 | close | 12 | INCONCLUSIVE | 1000 | 0 | 2,084 | $0.54 | 43 | yes |
| 2 | apify | claude-haiku-5-5 | close | 13 | INCONCLUSIVE | 1000 | 0 | 2,084 | $0.52 | 42 | yes |
| 2 | deepagents | claude-haiku-5-5 | later | 1 | PASS | 33 | 0 | 186 | $0.11 | 12 | yes |
| 2 | deepagents | claude-haiku-5-5 | later | 2 | PASS | 42 | 0 | 204 | $0.13 | 14 | yes |
| 2 | deepagents | claude-haiku-5-5 | later | 3 | PASS | 71 | 0 | 262 | $0.14 | 20 | yes |
| 2 | deepagents | claude-haiku-5-5 | later | 4 | PASS | 43 | 0 | 206 | $0.14 | 14 | yes |
| 2 | deepagents | claude-haiku-5-5 | later | 5 | PASS | 58 | 0 | 236 | $0.14 | 15 | yes |
| 2 | deepagents | claude-haiku-5-5 | later | 6 | PASS | 43 | 0 | 206 | $0.12 | 12 | yes |
| 2 | deepagents | claude-haiku-5-5 | later | 7 | PASS | 41 | 0 | 202 | $0.12 | 12 | yes |
| 2 | deepagents | claude-haiku-5-5 | later | 8 | PASS | 65 | 0 | 250 | $0.19 | 21 | yes |
| 2 | deepagents | claude-haiku-5-5 | later | 9 | PASS | 35 | 0 | 190 | $0.11 | 12 | yes |
| 2 | deepagents | claude-haiku-5-5 | commit | 1 | PASS | 42 | 0 | 204 | $0.12 | 14 | yes |
| 2 | deepagents | claude-haiku-5-5 | commit | 2 | PASS | 42 | 0 | 204 | $0.13 | 16 | yes |
| 2 | deepagents | claude-haiku-5-5 | commit | 3 | PASS | 43 | 0 | 206 | $0.14 | 16 | yes |
| 2 | deepagents | claude-haiku-5-5 | commit | 4 | PASS | 52 | 0 | 224 | $0.13 | 16 | yes |
| 2 | deepagents | claude-haiku-5-5 | commit | 5 | PASS | 45 | 0 | 210 | $0.12 | 14 | yes |
| 2 | deepagents | claude-haiku-5-5 | commit | 6 | PASS | 39 | 0 | 198 | $0.14 | 14 | yes |
| 2 | deepagents | claude-haiku-5-5 | commit | 7 | PASS | 30 | 0 | 180 | $0.11 | 13 | yes |
| 2 | deepagents | claude-haiku-5-5 | commit | 8 | PASS | 60 | 0 | 240 | $0.16 | 19 | yes |
| 2 | deepagents | claude-haiku-5-5 | commit | 9 | PASS | 35 | 0 | 190 | $0.11 | 13 | yes |
| 2 | mapbox | claude-haiku-5-5 | wording | 1 | PASS | 32 | 0 | 122 | $0.20 | 9 | yes |
| 2 | mapbox | claude-haiku-5-5 | wording | 2 | PASS | 79 | 0 | 216 | $0.41 | 20 | yes |
| 2 | mapbox | claude-haiku-5-5 | wording | 3 | PASS | 46 | 0 | 150 | $0.26 | 12 | yes |
| 2 | mapbox | claude-haiku-5-5 | wording | 4 | PASS | 32 | 0 | 122 | $0.19 | 9 | yes |
| 2 | mapbox | claude-haiku-5-5 | wording | 5 | PASS | 97 | 0 | 252 | $0.45 | 22 | yes |
| 2 | mapbox | claude-haiku-5-5 | wording | 6 | PASS | 79 | 0 | 216 | $0.35 | 16 | yes |
| 2 | mapbox | claude-haiku-5-5 | wording | 7 | PASS | 48 | 0 | 154 | $0.26 | 9 | yes |
| 2 | mapbox | claude-haiku-5-5 | wording | 8 | PASS | 38 | 0 | 134 | $0.27 | 9 | yes |
| 2 | mapbox | claude-haiku-5-5 | wording | 9 | PASS | 69 | 0 | 196 | $0.37 | 16 | yes |
| 2 | mapbox | claude-haiku-5-5 | tools | 1 | PASS | 86 | 0 | 230 | $0.35 | 24 | yes |
| 2 | mapbox | claude-haiku-5-5 | tools | 2 | PASS | 41 | 0 | 140 | $0.21 | 10 | yes |
| 2 | mapbox | claude-haiku-5-5 | tools | 3 | PASS | 123 | 0 | 304 | $0.49 | 35 | yes |
| 2 | mapbox | claude-haiku-5-5 | tools | 4 | PASS | 92 | 0 | 242 | $0.41 | 27 | yes |
| 2 | mapbox | claude-haiku-5-5 | tools | 5 | PASS | 43 | 0 | 144 | $0.25 | 11 | yes |
| 2 | mapbox | claude-haiku-5-5 | tools | 6 | PASS | 51 | 0 | 160 | $0.28 | 12 | yes |
| 2 | mapbox | claude-haiku-5-5 | tools | 7 | PASS | 79 | 0 | 216 | $0.33 | 21 | yes |
| 2 | mapbox | claude-haiku-5-5 | tools | 8 | PASS | 80 | 0 | 218 | $0.36 | 18 | yes |
| 2 | mapbox | claude-haiku-5-5 | tools | 9 | PASS | 55 | 0 | 168 | $0.27 | 11 | yes |
| 2 | apify | claude-sonnet-5-6 | later | 1 | PASS | 61 | 0 | 206 | $1.34 | 4 | yes |
| 2 | apify | claude-sonnet-5-6 | later | 2 | PASS | 32 | 0 | 148 | $1.17 | 2 | yes |
| 2 | apify | claude-sonnet-5-6 | later | 3 | PASS | 33 | 0 | 150 | $0.62 | 2 | yes |
| 2 | apify | claude-sonnet-5-6 | later | 4 | PASS | 32 | 0 | 148 | $1.18 | 2 | yes |
| 2 | apify | claude-sonnet-5-6 | later | 5 | PASS | 40 | 0 | 164 | $1.17 | 2 | yes |
| 2 | apify | claude-sonnet-5-6 | same | 1 | PASS | 34 | 0 | 152 | $0.49 | 2 | yes |
| 2 | apify | claude-sonnet-5-6 | same | 2 | PASS | 39 | 0 | 162 | $0.99 | 2 | yes |
| 2 | apify | claude-sonnet-5-6 | same | 3 | PASS | 39 | 0 | 162 | $1.05 | 3 | yes |
| 2 | apify | claude-sonnet-5-6 | same | 4 | PASS | 40 | 0 | 164 | $0.55 | 2 | yes |
| 2 | apify | claude-sonnet-5-6 | same | 5 | PASS | 38 | 0 | 160 | $1.04 | 2 | yes |
| 1 | apify | gpt-6-luna | change | 1 | PASS | 38 | 0 | 160 | $0.02 | 2 | yes |
| 1 | apify | gpt-6-luna | change | 2 | PASS | 153 | 0 | 390 | $0.05 | 6 | yes |
| 1 | apify | gpt-6-luna | change | 3 | PASS | 73 | 0 | 230 | $0.03 | 3 | yes |
| 1 | apify | gpt-6-luna | change | 4 | PASS | 64 | 0 | 212 | $0.03 | 3 | yes |
| 2 | apify | gpt-6-luna | change | 5 | PASS | 50 | 0 | 184 | $0.03 | 2 | yes |
| 2 | apify | gpt-6-luna | change | 6 | PASS | 67 | 0 | 218 | $0.03 | 3 | yes |
| 2 | apify | gpt-6-luna | change | 7 | PASS | 151 | 0 | 386 | $0.05 | 6 | yes |
| 2 | apify | gpt-6-luna | change | 8 | PASS | 110 | 0 | 304 | $0.05 | 4 | yes |
| 2 | apify | gpt-6-luna | change | 9 | PASS | 118 | 0 | 320 | $0.04 | 4 | yes |
| 2 | apify | gpt-6-luna | change | 10 | PASS | 125 | 0 | 334 | $0.05 | 5 | yes |
| 2 | apify | gpt-6-luna | change | 11 | PASS | 48 | 0 | 180 | $0.02 | 2 | yes |
| 2 | apify | gpt-6-luna | change | 12 | PASS | 27 | 0 | 138 | $0.02 | 2 | yes |
| 2 | apify | gpt-6-luna | change | 13 | PASS | 47 | 0 | 178 | $0.04 | 2 | yes |
| 2 | apify | gpt-6-luna | change | 14 | PASS | 95 | 0 | 274 | $0.04 | 4 | yes |
| 1 | apify | gpt-6-luna | worse | 1 | BLOCK | 67 | 0 | 218 | $0.03 | 4 | yes |
| 1 | apify | gpt-6-luna | worse | 2 | BLOCK | 252 | 0 | 588 | $0.07 | 13 | yes |
| 1 | apify | gpt-6-luna | worse | 3 | BLOCK | 69 | 0 | 222 | $0.04 | 5 | yes |
| 1 | apify | gpt-6-luna | worse | 4 | BLOCK | 81 | 0 | 246 | $0.03 | 4 | yes |
| 2 | apify | gpt-6-luna | worse | 5 | BLOCK | 50 | 0 | 184 | $0.04 | 2 | yes |
| 2 | apify | gpt-6-luna | worse | 6 | BLOCK | 30 | 0 | 144 | $0.02 | 2 | yes |
| 2 | apify | gpt-6-luna | worse | 7 | BLOCK | 193 | 0 | 470 | $0.06 | 9 | yes |
| 2 | apify | gpt-6-luna | worse | 8 | BLOCK | 34 | 0 | 152 | $0.03 | 2 | yes |
| 2 | apify | gpt-6-luna | worse | 9 | BLOCK | 52 | 0 | 188 | $0.03 | 2 | yes |
| 2 | apify | gpt-6-luna | worse | 10 | BLOCK | 75 | 0 | 234 | $0.04 | 3 | yes |
| 2 | apify | gpt-6-luna | worse | 11 | BLOCK | 38 | 0 | 160 | $0.02 | 2 | yes |
| 2 | apify | gpt-6-luna | worse | 12 | BLOCK | 146 | 0 | 376 | $0.05 | 7 | yes |
| 2 | apify | gpt-6-luna | worse | 13 | BLOCK | 87 | 0 | 258 | $0.04 | 4 | yes |
| 2 | apify | gpt-6-luna | worse | 14 | BLOCK | 73 | 0 | 230 | $0.03 | 4 | yes |
| 1 | apify | gpt-6-luna | same | 1 | PASS | 34 | 0 | 152 | $0.02 | 2 | yes |
| 1 | apify | gpt-6-luna | same | 2 | PASS | 52 | 0 | 188 | $0.02 | 3 | yes |
| 1 | apify | gpt-6-luna | same | 3 | PASS | 77 | 0 | 238 | $0.03 | 3 | yes |
| 1 | apify | gpt-6-luna | same | 4 | PASS | 119 | 0 | 322 | $0.04 | 7 | yes |
| 2 | apify | gpt-6-luna | same | 5 | PASS | 92 | 0 | 268 | $0.04 | 4 | yes |
| 2 | apify | gpt-6-luna | same | 6 | PASS | 44 | 0 | 172 | $0.02 | 2 | yes |
| 2 | apify | gpt-6-luna | same | 7 | PASS | 94 | 0 | 272 | $0.04 | 4 | yes |
| 2 | apify | gpt-6-luna | same | 8 | PASS | 60 | 0 | 204 | $0.03 | 2 | yes |
| 2 | apify | gpt-6-luna | same | 9 | PASS | 70 | 0 | 224 | $0.03 | 3 | yes |
| 2 | apify | gpt-6-luna | same | 10 | PASS | 51 | 0 | 186 | $0.02 | 2 | yes |
| 2 | apify | gpt-6-luna | same | 11 | PASS | 37 | 0 | 158 | $0.03 | 2 | yes |
| 2 | apify | gpt-6-luna | same | 12 | PASS | 45 | 0 | 174 | $0.03 | 2 | yes |
| 2 | apify | gpt-6-luna | same | 13 | PASS | 49 | 0 | 182 | $0.03 | 2 | yes |
| 2 | apify | gpt-6-luna | same | 14 | PASS | 60 | 0 | 204 | $0.03 | 3 | yes |
| 1 | deepagents | gpt-6-luna | change | 1 | PASS | 129 | 2 | 378 | $0.11 | 57 | yes |
| 1 | deepagents | gpt-6-luna | change | 2 | PASS | 80 | 0 | 280 | $0.14 | 36 | yes |
| 1 | deepagents | gpt-6-luna | change | 3 | PASS | 59 | 0 | 238 | $0.13 | 33 | yes |
| 1 | deepagents | gpt-6-luna | change | 4 | PASS | 43 | 0 | 206 | $0.06 | 25 | yes |
| 2 | deepagents | gpt-6-luna | change | 5 | PASS | 54 | 0 | 228 | $0.12 | 29 | yes |
| 2 | deepagents | gpt-6-luna | change | 6 | PASS | 77 | 2 | 274 | $0.08 | 37 | yes |
| 2 | deepagents | gpt-6-luna | change | 7 | PASS | 85 | 0 | 290 | $0.15 | 40 | yes |
| 2 | deepagents | gpt-6-luna | change | 8 | PASS | 66 | 0 | 252 | $0.10 | 30 | yes |
| 2 | deepagents | gpt-6-luna | change | 9 | PASS | 73 | 1 | 266 | $0.08 | 38 | yes |
| 2 | deepagents | gpt-6-luna | change | 10 | PASS | 49 | 0 | 218 | $0.12 | 27 | yes |
| 2 | deepagents | gpt-6-luna | change | 11 | PASS | 43 | 0 | 206 | $0.11 | 23 | yes |
| 2 | deepagents | gpt-6-luna | change | 12 | PASS | 67 | 0 | 254 | $0.15 | 39 | yes |
| 2 | deepagents | gpt-6-luna | change | 13 | PASS | 69 | 0 | 258 | $0.13 | 34 | yes |
| 2 | deepagents | gpt-6-luna | change | 14 | PASS | 87 | 1 | 294 | $0.15 | 39 | yes |
| 1 | deepagents | gpt-6-luna | worse | 1 | BLOCK | 15 | 0 | 150 | $0.04 | 15 | yes |
| 1 | deepagents | gpt-6-luna | worse | 2 | BLOCK | 19 | 1 | 158 | $0.04 | 21 | yes |
| 1 | deepagents | gpt-6-luna | worse | 3 | BLOCK | 13 | 0 | 146 | $0.04 | 15 | yes |
| 1 | deepagents | gpt-6-luna | worse | 4 | BLOCK | 16 | 0 | 152 | $0.04 | 21 | yes |
| 2 | deepagents | gpt-6-luna | worse | 5 | BLOCK | 12 | 0 | 144 | $0.04 | 13 | yes |
| 2 | deepagents | gpt-6-luna | worse | 6 | BLOCK | 15 | 0 | 150 | $0.04 | 16 | yes |
| 2 | deepagents | gpt-6-luna | worse | 7 | BLOCK | 15 | 0 | 150 | $0.04 | 15 | yes |
| 2 | deepagents | gpt-6-luna | worse | 8 | BLOCK | 22 | 2 | 164 | $0.04 | 30 | yes |
| 2 | deepagents | gpt-6-luna | worse | 9 | BLOCK | 11 | 0 | 142 | $0.03 | 12 | yes |
| 2 | deepagents | gpt-6-luna | worse | 10 | BLOCK | 10 | 0 | 140 | $0.03 | 17 | yes |
| 2 | deepagents | gpt-6-luna | worse | 11 | BLOCK | 14 | 0 | 148 | $0.04 | 24 | yes |
| 2 | deepagents | gpt-6-luna | worse | 12 | BLOCK | 16 | 0 | 152 | $0.04 | 14 | yes |
| 2 | deepagents | gpt-6-luna | worse | 13 | BLOCK | 16 | 0 | 152 | $0.04 | 26 | yes |
| 2 | deepagents | gpt-6-luna | worse | 14 | BLOCK | 12 | 0 | 144 | $0.04 | 14 | yes |
| 1 | deepagents | gpt-6-luna | same | 1 | PASS | 56 | 0 | 232 | $0.05 | 32 | yes |
| 1 | deepagents | gpt-6-luna | same | 2 | PASS | 42 | 0 | 204 | $0.05 | 22 | yes |
| 1 | deepagents | gpt-6-luna | same | 3 | PASS | 134 | 1 | 388 | $0.09 | 58 | yes |
| 1 | deepagents | gpt-6-luna | same | 4 | PASS | 37 | 0 | 194 | $0.05 | 28 | yes |
| 2 | deepagents | gpt-6-luna | same | 5 | PASS | 47 | 0 | 214 | $0.06 | 36 | yes |
| 2 | deepagents | gpt-6-luna | same | 6 | PASS | 79 | 0 | 278 | $0.08 | 37 | yes |
| 2 | deepagents | gpt-6-luna | same | 7 | PASS | 25 | 0 | 170 | $0.05 | 29 | yes |
| 2 | deepagents | gpt-6-luna | same | 8 | PASS | 49 | 0 | 218 | $0.05 | 24 | yes |
| 2 | deepagents | gpt-6-luna | same | 9 | PASS | 47 | 0 | 214 | $0.05 | 28 | yes |
| 2 | deepagents | gpt-6-luna | same | 10 | PASS | 69 | 0 | 258 | $0.09 | 32 | yes |
| 2 | deepagents | gpt-6-luna | same | 11 | PASS | 77 | 0 | 274 | $0.08 | 34 | yes |
| 2 | deepagents | gpt-6-luna | same | 12 | PASS | 101 | 2 | 322 | $0.09 | 50 | yes |
| 2 | deepagents | gpt-6-luna | same | 13 | PASS | 70 | 1 | 260 | $0.08 | 46 | yes |
| 2 | deepagents | gpt-6-luna | same | 14 | PASS | 47 | 0 | 214 | $0.06 | 31 | yes |
| 1 | mapbox | gpt-6-luna | change | 1 | PASS | 16 | 0 | 49 | $0.03 | 4 | yes |
| 1 | mapbox | gpt-6-luna | change | 2 | PASS | 35 | 0 | 87 | $0.05 | 8 | yes |
| 1 | mapbox | gpt-6-luna | change | 3 | PASS | 34 | 0 | 85 | $0.05 | 8 | yes |
| 1 | mapbox | gpt-6-luna | change | 4 | PASS | 31 | 0 | 79 | $0.05 | 9 | yes |
| 2 | mapbox | gpt-6-luna | change | 5 | PASS | 27 | 0 | 71 | $0.04 | 6 | yes |
| 2 | mapbox | gpt-6-luna | change | 6 | PASS | 36 | 0 | 89 | $0.06 | 8 | yes |
| 2 | mapbox | gpt-6-luna | change | 7 | PASS | 36 | 0 | 89 | $0.05 | 8 | yes |
| 2 | mapbox | gpt-6-luna | change | 8 | PASS | 28 | 0 | 73 | $0.04 | 6 | yes |
| 2 | mapbox | gpt-6-luna | change | 9 | PASS | 42 | 0 | 101 | $0.06 | 9 | yes |
| 2 | mapbox | gpt-6-luna | change | 10 | PASS | 45 | 0 | 107 | $0.06 | 9 | yes |
| 2 | mapbox | gpt-6-luna | change | 11 | PASS | 35 | 0 | 87 | $0.05 | 8 | yes |
| 2 | mapbox | gpt-6-luna | change | 12 | PASS | 38 | 0 | 93 | $0.05 | 8 | yes |
| 2 | mapbox | gpt-6-luna | change | 13 | PASS | 38 | 0 | 93 | $0.06 | 9 | yes |
| 2 | mapbox | gpt-6-luna | change | 14 | PASS | 30 | 0 | 77 | $0.04 | 7 | yes |
| 1 | mapbox | gpt-6-luna | worse | 1 | BLOCK | 336 | 0 | 701 | $0.60 | 90 | yes |
| 1 | mapbox | gpt-6-luna | worse | 2 | BLOCK | 542 | 0 | 1,113 | $1.02 | 138 | yes |
| 1 | mapbox | gpt-6-luna | worse | 3 | BLOCK | 308 | 0 | 645 | $0.59 | 76 | yes |
| 1 | mapbox | gpt-6-luna | worse | 4 | BLOCK | 396 | 0 | 821 | $0.73 | 110 | yes |
| 2 | mapbox | gpt-6-luna | worse | 5 | BLOCK | 171 | 0 | 371 | $0.34 | 42 | yes |
| 2 | mapbox | gpt-6-luna | worse | 6 | BLOCK | 282 | 0 | 593 | $0.58 | 72 | yes |
| 2 | mapbox | gpt-6-luna | worse | 7 | BLOCK | 474 | 0 | 977 | $0.95 | 123 | yes |
| 2 | mapbox | gpt-6-luna | worse | 8 | PASS | 57 | 0 | 143 | $0.13 | 14 | yes |
| 2 | mapbox | gpt-6-luna | worse | 9 | BLOCK | 311 | 0 | 651 | $0.68 | 89 | yes |
| 2 | mapbox | gpt-6-luna | worse | 10 | BLOCK | 115 | 0 | 259 | $0.23 | 36 | yes |
| 2 | mapbox | gpt-6-luna | worse | 11 | BLOCK | 175 | 0 | 379 | $0.35 | 50 | yes |
| 2 | mapbox | gpt-6-luna | worse | 12 | BLOCK | 273 | 0 | 575 | $0.57 | 75 | yes |
| 2 | mapbox | gpt-6-luna | worse | 13 | BLOCK | 503 | 1 | 1,035 | $1.04 | 133 | yes |
| 2 | mapbox | gpt-6-luna | worse | 14 | BLOCK | 247 | 0 | 523 | $0.52 | 69 | yes |
| 1 | mapbox | gpt-6-luna | same | 1 | PASS | 36 | 0 | 101 | $0.11 | 13 | yes |
| 1 | mapbox | gpt-6-luna | same | 2 | PASS | 42 | 0 | 113 | $0.11 | 14 | yes |
| 1 | mapbox | gpt-6-luna | same | 3 | PASS | 75 | 0 | 179 | $0.17 | 22 | yes |
| 1 | mapbox | gpt-6-luna | same | 4 | PASS | 31 | 0 | 91 | $0.10 | 11 | yes |
| 2 | mapbox | gpt-6-luna | same | 5 | PASS | 114 | 0 | 257 | $0.23 | 30 | yes |
| 2 | mapbox | gpt-6-luna | same | 6 | PASS | 53 | 0 | 135 | $0.13 | 16 | yes |
| 2 | mapbox | gpt-6-luna | same | 7 | PASS | 51 | 0 | 131 | $0.11 | 14 | yes |
| 2 | mapbox | gpt-6-luna | same | 8 | PASS | 36 | 0 | 101 | $0.12 | 14 | yes |
| 2 | mapbox | gpt-6-luna | same | 9 | PASS | 50 | 0 | 129 | $0.15 | 20 | yes |
| 2 | mapbox | gpt-6-luna | same | 10 | PASS | 70 | 0 | 169 | $0.14 | 20 | yes |
| 2 | mapbox | gpt-6-luna | same | 11 | PASS | 53 | 0 | 135 | $0.13 | 19 | yes |
| 2 | mapbox | gpt-6-luna | same | 12 | PASS | 23 | 0 | 75 | $0.08 | 10 | yes |
| 2 | mapbox | gpt-6-luna | same | 13 | PASS | 60 | 0 | 149 | $0.18 | 22 | yes |
| 2 | mapbox | gpt-6-luna | same | 14 | PASS | 36 | 0 | 101 | $0.11 | 13 | yes |
| 1 | apify | gpt-6.1-terra | change | 1 | PASS | 35 | 0 | 154 | $0.15 | 3 | yes |
| 1 | apify | gpt-6.1-terra | change | 2 | PASS | 39 | 0 | 162 | $0.22 | 3 | yes |
| 1 | apify | gpt-6.1-terra | change | 3 | PASS | 42 | 0 | 168 | $0.16 | 3 | yes |
| 2 | apify | gpt-6.1-terra | change | 4 | PASS | 55 | 0 | 194 | $0.19 | 4 | yes |
| 2 | apify | gpt-6.1-terra | change | 5 | PASS | 42 | 0 | 168 | $0.16 | 3 | yes |
| 2 | apify | gpt-6.1-terra | change | 6 | PASS | 65 | 0 | 214 | $0.22 | 5 | yes |
| 2 | apify | gpt-6.1-terra | change | 7 | PASS | 26 | 0 | 136 | $0.13 | 2 | yes |
| 2 | apify | gpt-6.1-terra | change | 8 | PASS | 43 | 0 | 170 | $0.15 | 3 | yes |
| 2 | apify | gpt-6.1-terra | change | 9 | PASS | 45 | 0 | 174 | $0.16 | 3 | yes |
| 2 | apify | gpt-6.1-terra | change | 10 | PASS | 53 | 0 | 190 | $0.18 | 4 | yes |
| 2 | apify | gpt-6.1-terra | change | 11 | PASS | 55 | 0 | 194 | $0.18 | 4 | yes |
| 2 | apify | gpt-6.1-terra | change | 12 | PASS | 42 | 0 | 168 | $0.16 | 3 | yes |
| 2 | apify | gpt-6.1-terra | change | 13 | PASS | 67 | 0 | 218 | $0.21 | 5 | yes |
| 1 | apify | gpt-6.1-terra | worse | 1 | BLOCK | 71 | 0 | 226 | $0.20 | 5 | yes |
| 1 | apify | gpt-6.1-terra | worse | 2 | BLOCK | 40 | 0 | 164 | $0.14 | 3 | yes |
| 1 | apify | gpt-6.1-terra | worse | 3 | BLOCK | 109 | 0 | 302 | $0.27 | 8 | yes |
| 2 | apify | gpt-6.1-terra | worse | 4 | BLOCK | 35 | 0 | 154 | $0.18 | 3 | yes |
| 2 | apify | gpt-6.1-terra | worse | 5 | BLOCK | 42 | 0 | 168 | $0.14 | 3 | yes |
| 2 | apify | gpt-6.1-terra | worse | 6 | BLOCK | 91 | 0 | 266 | $0.30 | 6 | yes |
| 2 | apify | gpt-6.1-terra | worse | 7 | BLOCK | 79 | 0 | 242 | $0.22 | 6 | yes |
| 2 | apify | gpt-6.1-terra | worse | 8 | BLOCK | 70 | 0 | 224 | $0.20 | 5 | yes |
| 2 | apify | gpt-6.1-terra | worse | 9 | BLOCK | 45 | 0 | 174 | $0.16 | 3 | yes |
| 2 | apify | gpt-6.1-terra | worse | 10 | BLOCK | 74 | 0 | 232 | $0.21 | 5 | yes |
| 2 | apify | gpt-6.1-terra | worse | 11 | BLOCK | 61 | 0 | 206 | $0.19 | 4 | yes |
| 2 | apify | gpt-6.1-terra | worse | 12 | BLOCK | 62 | 0 | 208 | $0.19 | 5 | yes |
| 2 | apify | gpt-6.1-terra | worse | 13 | BLOCK | 63 | 0 | 210 | $0.18 | 4 | yes |
| 2 | apify | gpt-6-luna | later | 1 | PASS | 48 | 0 | 180 | $0.03 | 2 | yes |
| 2 | apify | gpt-6-luna | later | 2 | PASS | 46 | 0 | 176 | $0.04 | 2 | yes |
| 2 | apify | gpt-6-luna | later | 3 | PASS | 51 | 0 | 186 | $0.02 | 2 | yes |
| 2 | apify | gpt-6-luna | later | 4 | PASS | 33 | 0 | 150 | $0.03 | 2 | yes |
| 2 | apify | gpt-6-luna | later | 5 | PASS | 49 | 0 | 182 | $0.02 | 2 | yes |
| 2 | apify | gpt-6-luna | later | 6 | PASS | 48 | 0 | 180 | $0.02 | 2 | yes |
| 2 | apify | gpt-6-luna | later | 7 | PASS | 35 | 0 | 154 | $0.02 | 2 | yes |
| 2 | apify | gpt-6-luna | later | 8 | PASS | 27 | 0 | 138 | $0.02 | 1 | yes |
| 2 | apify | gpt-6-luna | later | 9 | PASS | 34 | 0 | 152 | $0.02 | 2 | yes |
| 2 | apify | gpt-6-luna | later | 10 | PASS | 38 | 0 | 160 | $0.02 | 2 | yes |
| 2 | apify | gpt-6-luna | later | 11 | PASS | 38 | 0 | 160 | $0.02 | 2 | yes |
| 2 | apify | gpt-6-luna | later | 12 | PASS | 83 | 0 | 250 | $0.03 | 4 | yes |
| 2 | apify | gpt-6-luna | later | 13 | PASS | 52 | 0 | 188 | $0.04 | 2 | yes |
| 2 | apify | gpt-6-luna | later | 14 | PASS | 33 | 0 | 150 | $0.02 | 2 | yes |
| 2 | apify | gpt-6-luna | close | 1 | INCONCLUSIVE | 1000 | 0 | 2,084 | $0.22 | 41 | yes |
| 2 | apify | gpt-6-luna | close | 2 | INCONCLUSIVE | 1000 | 0 | 2,084 | $0.24 | 40 | yes |
| 2 | apify | gpt-6-luna | close | 3 | INCONCLUSIVE | 1000 | 0 | 2,084 | $0.22 | 40 | yes |
| 2 | apify | gpt-6-luna | close | 4 | INCONCLUSIVE | 1000 | 0 | 2,084 | $0.22 | 39 | yes |
| 2 | apify | gpt-6-luna | close | 5 | INCONCLUSIVE | 1000 | 0 | 2,084 | $0.22 | 40 | yes |
| 2 | apify | gpt-6-luna | close | 6 | INCONCLUSIVE | 1000 | 0 | 2,084 | $0.23 | 39 | yes |
| 2 | apify | gpt-6-luna | close | 7 | INCONCLUSIVE | 1000 | 0 | 2,084 | $0.22 | 40 | yes |
| 2 | apify | gpt-6-luna | close | 8 | INCONCLUSIVE | 1000 | 0 | 2,084 | $0.23 | 40 | yes |
| 2 | apify | gpt-6-luna | close | 9 | INCONCLUSIVE | 1000 | 0 | 2,084 | $0.22 | 39 | yes |
| 2 | apify | gpt-6-luna | close | 10 | INCONCLUSIVE | 1000 | 0 | 2,084 | $0.22 | 38 | yes |
| 2 | apify | gpt-6-luna | close | 11 | INCONCLUSIVE | 1000 | 0 | 2,084 | $0.23 | 40 | yes |
| 2 | apify | gpt-6-luna | close | 12 | INCONCLUSIVE | 1000 | 0 | 2,084 | $0.24 | 41 | yes |
| 2 | apify | gpt-6-luna | close | 13 | INCONCLUSIVE | 1000 | 0 | 2,084 | $0.24 | 38 | yes |
| 2 | apify | gpt-6-luna | close | 14 | INCONCLUSIVE | 1000 | 0 | 2,084 | $0.23 | 40 | yes |
| 2 | deepagents | gpt-6-luna | later | 1 | PASS | 40 | 0 | 200 | $0.08 | 29 | yes |
| 2 | deepagents | gpt-6-luna | later | 2 | PASS | 84 | 1 | 288 | $0.08 | 44 | yes |
| 2 | deepagents | gpt-6-luna | later | 3 | PASS | 84 | 0 | 288 | $0.09 | 46 | yes |
| 2 | deepagents | gpt-6-luna | later | 4 | PASS | 47 | 0 | 214 | $0.05 | 34 | yes |
| 2 | deepagents | gpt-6-luna | later | 5 | PASS | 66 | 1 | 252 | $0.06 | 35 | yes |
| 2 | deepagents | gpt-6-luna | later | 6 | PASS | 62 | 0 | 244 | $0.08 | 37 | yes |
| 2 | deepagents | gpt-6-luna | later | 7 | PASS | 75 | 2 | 270 | $0.07 | 34 | yes |
| 2 | deepagents | gpt-6-luna | later | 8 | PASS | 91 | 0 | 302 | $0.11 | 46 | yes |
| 2 | deepagents | gpt-6-luna | later | 9 | PASS | 52 | 0 | 224 | $0.05 | 24 | yes |
| 2 | deepagents | gpt-6-luna | later | 10 | PASS | 79 | 0 | 278 | $0.09 | 34 | yes |
| 2 | deepagents | gpt-6-luna | later | 11 | PASS | 73 | 1 | 266 | $0.10 | 36 | yes |
| 2 | deepagents | gpt-6-luna | later | 12 | PASS | 31 | 0 | 182 | $0.07 | 26 | yes |
| 2 | deepagents | gpt-6-luna | later | 13 | PASS | 56 | 1 | 232 | $0.07 | 47 | yes |
| 2 | deepagents | gpt-6-luna | later | 14 | PASS | 37 | 0 | 194 | $0.08 | 33 | yes |
| 2 | deepagents | gpt-6-luna | commit | 1 | PASS | 49 | 0 | 218 | $0.06 | 25 | yes |
| 2 | deepagents | gpt-6-luna | commit | 2 | PASS | 45 | 0 | 210 | $0.05 | 26 | yes |
| 2 | deepagents | gpt-6-luna | commit | 3 | PASS | 47 | 0 | 214 | $0.06 | 22 | yes |
| 2 | deepagents | gpt-6-luna | commit | 4 | PASS | 58 | 0 | 236 | $0.07 | 30 | yes |
| 2 | deepagents | gpt-6-luna | commit | 5 | PASS | 83 | 1 | 286 | $0.09 | 36 | yes |
| 2 | deepagents | gpt-6-luna | commit | 6 | PASS | 38 | 0 | 196 | $0.07 | 28 | yes |
| 2 | deepagents | gpt-6-luna | commit | 7 | PASS | 59 | 0 | 238 | $0.11 | 35 | yes |
| 2 | deepagents | gpt-6-luna | commit | 8 | PASS | 99 | 2 | 318 | $0.14 | 66 | yes |
| 2 | deepagents | gpt-6-luna | commit | 9 | PASS | 39 | 0 | 198 | $0.07 | 21 | yes |
| 2 | deepagents | gpt-6-luna | commit | 10 | PASS | 56 | 0 | 232 | $0.10 | 27 | yes |
| 2 | deepagents | gpt-6-luna | commit | 11 | PASS | 60 | 0 | 240 | $0.08 | 30 | yes |
| 2 | deepagents | gpt-6-luna | commit | 12 | PASS | 113 | 1 | 346 | $0.12 | 53 | yes |
| 2 | deepagents | gpt-6-luna | commit | 13 | PASS | 80 | 0 | 280 | $0.12 | 35 | yes |
| 2 | deepagents | gpt-6-luna | commit | 14 | PASS | 69 | 1 | 258 | $0.08 | 35 | yes |
| 2 | mapbox | gpt-6-luna | wording | 1 | PASS | 27 | 0 | 83 | $0.08 | 9 | yes |
| 2 | mapbox | gpt-6-luna | wording | 2 | PASS | 47 | 0 | 123 | $0.14 | 18 | yes |
| 2 | mapbox | gpt-6-luna | wording | 3 | PASS | 37 | 0 | 103 | $0.11 | 13 | yes |
| 2 | mapbox | gpt-6-luna | wording | 4 | PASS | 36 | 0 | 101 | $0.11 | 13 | yes |
| 2 | mapbox | gpt-6-luna | wording | 5 | PASS | 22 | 0 | 73 | $0.08 | 9 | yes |
| 2 | mapbox | gpt-6-luna | wording | 6 | PASS | 29 | 0 | 87 | $0.09 | 10 | yes |
| 2 | mapbox | gpt-6-luna | wording | 7 | PASS | 39 | 0 | 107 | $0.11 | 14 | yes |
| 2 | mapbox | gpt-6-luna | wording | 8 | PASS | 25 | 0 | 79 | $0.09 | 11 | yes |
| 2 | mapbox | gpt-6-luna | wording | 9 | PASS | 39 | 0 | 107 | $0.10 | 12 | yes |
| 2 | mapbox | gpt-6-luna | wording | 10 | PASS | 30 | 0 | 89 | $0.11 | 14 | yes |
| 2 | mapbox | gpt-6-luna | wording | 11 | PASS | 35 | 0 | 99 | $0.10 | 13 | yes |
| 2 | mapbox | gpt-6-luna | wording | 12 | PASS | 48 | 0 | 125 | $0.15 | 19 | yes |
| 2 | mapbox | gpt-6-luna | wording | 13 | PASS | 34 | 0 | 97 | $0.10 | 12 | yes |
| 2 | mapbox | gpt-6-luna | wording | 14 | PASS | 36 | 0 | 101 | $0.12 | 14 | yes |
| 2 | mapbox | gpt-6-luna | tools | 1 | PASS | 59 | 0 | 147 | $0.15 | 19 | yes |
| 2 | mapbox | gpt-6-luna | tools | 2 | PASS | 43 | 0 | 115 | $0.13 | 16 | yes |
| 2 | mapbox | gpt-6-luna | tools | 3 | PASS | 41 | 0 | 111 | $0.10 | 14 | yes |
| 2 | mapbox | gpt-6-luna | tools | 4 | PASS | 38 | 0 | 105 | $0.08 | 11 | yes |
| 2 | mapbox | gpt-6-luna | tools | 5 | PASS | 55 | 0 | 139 | $0.14 | 17 | yes |
| 2 | mapbox | gpt-6-luna | tools | 6 | PASS | 136 | 0 | 301 | $0.29 | 39 | yes |
| 2 | mapbox | gpt-6-luna | tools | 7 | PASS | 54 | 0 | 137 | $0.13 | 18 | yes |
| 2 | mapbox | gpt-6-luna | tools | 8 | PASS | 53 | 0 | 135 | $0.12 | 16 | yes |
| 2 | mapbox | gpt-6-luna | tools | 9 | PASS | 49 | 0 | 127 | $0.11 | 14 | yes |
| 2 | mapbox | gpt-6-luna | tools | 10 | PASS | 45 | 0 | 119 | $0.10 | 14 | yes |
| 2 | mapbox | gpt-6-luna | tools | 11 | PASS | 46 | 0 | 121 | $0.10 | 15 | yes |
| 2 | mapbox | gpt-6-luna | tools | 12 | PASS | 88 | 0 | 205 | $0.22 | 28 | yes |
| 2 | mapbox | gpt-6-luna | tools | 13 | PASS | 63 | 0 | 155 | $0.17 | 22 | yes |
| 2 | mapbox | gpt-6-luna | tools | 14 | PASS | 39 | 0 | 107 | $0.09 | 12 | yes |
| 2 | apify | gpt-6.1-terra | later | 1 | PASS | 44 | 0 | 172 | $0.20 | 3 | yes |
| 2 | apify | gpt-6.1-terra | later | 2 | PASS | 44 | 0 | 172 | $0.16 | 3 | yes |
| 2 | apify | gpt-6.1-terra | later | 3 | PASS | 35 | 0 | 154 | $0.14 | 3 | yes |
| 2 | apify | gpt-6.1-terra | later | 4 | PASS | 38 | 0 | 160 | $0.15 | 3 | yes |
| 2 | apify | gpt-6.1-terra | later | 5 | PASS | 39 | 0 | 162 | $0.15 | 3 | yes |
| 2 | apify | gpt-6.1-terra | later | 6 | PASS | 45 | 0 | 174 | $0.34 | 3 | yes |
| 2 | apify | gpt-6.1-terra | later | 7 | PASS | 35 | 0 | 154 | $0.14 | 3 | yes |
| 2 | apify | gpt-6.1-terra | later | 8 | PASS | 41 | 0 | 166 | $0.15 | 3 | yes |
| 2 | apify | gpt-6.1-terra | later | 9 | PASS | 70 | 0 | 224 | $0.21 | 5 | yes |
| 2 | apify | gpt-6.1-terra | later | 10 | PASS | 41 | 0 | 166 | $0.15 | 3 | yes |
| 2 | apify | gpt-6.1-terra | later | 11 | PASS | 45 | 0 | 174 | $0.16 | 3 | yes |
| 2 | apify | gpt-6.1-terra | later | 12 | PASS | 55 | 0 | 194 | $0.18 | 4 | yes |
| 2 | apify | gpt-6.1-terra | later | 13 | PASS | 44 | 0 | 172 | $0.15 | 3 | yes |
| 2 | apify | gpt-6.1-terra | same | 1 | PASS | 75 | 0 | 234 | $0.22 | 5 | yes |
| 2 | apify | gpt-6.1-terra | same | 2 | PASS | 44 | 0 | 172 | $0.16 | 4 | yes |
| 2 | apify | gpt-6.1-terra | same | 3 | PASS | 42 | 0 | 168 | $0.16 | 4 | yes |
| 2 | apify | gpt-6.1-terra | same | 4 | PASS | 45 | 0 | 174 | $0.16 | 3 | yes |
| 2 | apify | gpt-6.1-terra | same | 5 | PASS | 53 | 0 | 190 | $0.17 | 4 | yes |
| 2 | apify | gpt-6.1-terra | same | 6 | PASS | 39 | 0 | 162 | $0.15 | 3 | yes |
| 2 | apify | gpt-6.1-terra | same | 7 | PASS | 61 | 0 | 206 | $0.19 | 4 | yes |
| 2 | apify | gpt-6.1-terra | same | 8 | PASS | 43 | 0 | 170 | $0.15 | 3 | yes |
| 2 | apify | gpt-6.1-terra | same | 9 | PASS | 44 | 0 | 172 | $0.16 | 3 | yes |
| 2 | apify | gpt-6.1-terra | same | 10 | PASS | 36 | 0 | 156 | $0.14 | 3 | yes |
| 2 | apify | gpt-6.1-terra | same | 11 | PASS | 44 | 0 | 172 | $0.16 | 3 | yes |
| 2 | apify | gpt-6.1-terra | same | 12 | PASS | 53 | 0 | 190 | $0.18 | 4 | yes |
| 2 | apify | gpt-6.1-terra | same | 13 | PASS | 32 | 0 | 148 | $0.13 | 2 | yes |

## Single runs, against the other rules on the recorded full runs

In brackets: how often the rule gives the right verdict, if that is clear.

The Live column has the repeats of part 2, and the means say what they count. A campaign
with ERROR counts with 1,000 pairs, because to stop early is no saving. Mark 3 compares
the means of Live and of the default rule.

| Project | Model | Comparison | Live | Default rule | Default rule, 40 rounds | Random Case Draw, replayed |
|---|---|---|---:|---:|---:|---:|
| apify | claude-haiku-5-5 | change | 185 | 317 (100%) | 331 (100%) | 179 (100%) |
| apify | claude-haiku-5-5 | worse | 589 | 902 (34%) | 1,139 (100%) | 511 (99%) |
| apify | claude-haiku-5-5 | same | 179 | 338 (100%) | 334 (100%) | 180 (100%) |
| deepagents | claude-haiku-5-5 | change | 213 | 360 (100%) | 360 (100%) | 210 (100%) |
| deepagents | claude-haiku-5-5 | worse | 164 | 360 (100%) | 360 (100%) | 176 (100%) |
| deepagents | claude-haiku-5-5 | same | 216 | 370 (100%) | 368 (100%) | 228 (100%) |
| mapbox | claude-haiku-5-5 | change | 157 | 176 (100%) | 175 (100%) | 129 (100%) |
| mapbox | claude-haiku-5-5 | worse | 479 | 679 (85%) | 701 (100%) | 372 (100%) |
| mapbox | claude-haiku-5-5 | same | 202 | 306 (100%) | 308 (100%) | 180 (100%) |
| apify | claude-sonnet-5-6 | change | 157 | 295 (100%) | 294 (100%) | 166 (100%) |
| apify | claude-sonnet-5-6 | worse | 159 | 252 (100%) | 252 (100%) | 161 (100%) |
| apify | claude-haiku-5-5 | later (part 2) | 175 | 404 (100%) | 404 (100%) | 220 (100%) |
| apify | claude-haiku-5-5 | close (part 2) | 1,935 | 924 | 6,622 | 1,916 |
| deepagents | claude-haiku-5-5 | later (part 2) | 216 | 378 (100%) | 375 (100%) | 239 (100%) |
| deepagents | claude-haiku-5-5 | commit (part 2) | 206 | 360 (100%) | 360 (100%) | 223 (100%) |
| mapbox | claude-haiku-5-5 | wording (part 2) | 174 | 222 (100%) | 219 (100%) | 144 (100%) |
| mapbox | claude-haiku-5-5 | tools (part 2) | 202 | 300 (100%) | 297 (100%) | 176 (100%) |
| apify | claude-sonnet-5-6 | later (part 2) | 163 | 295 (100%) | 292 (100%) | 163 (100%) |
| apify | claude-sonnet-5-6 | same (part 2) | 160 | 292 (100%) | 295 (100%) | 165 (100%) |
| apify | gpt-6-luna | change | 251 | 403 (100%) | 400 (100%) | 255 (100%) |
| apify | gpt-6-luna | worse | 262 | 369 (100%) | 371 (100%) | 226 (100%) |
| apify | gpt-6-luna | same | 210 | 348 (100%) | 337 (100%) | 196 (100%) |
| deepagents | gpt-6-luna | change | 260 | 444 (100%) | 432 (100%) | 260 (100%) |
| deepagents | gpt-6-luna | worse | 149 | 360 (100%) | 360 (100%) | 148 (100%) |
| deepagents | gpt-6-luna | same | 246 | 389 (100%) | 385 (100%) | 237 (100%) |
| mapbox | gpt-6-luna | change | 84 | 138 (100%) | 138 (100%) | 99 (100%) |
| mapbox | gpt-6-luna | worse | 628 | 834 (5%) | 1,787 (76%) | 528 (98%) |
| mapbox | gpt-6-luna | same | 133 | 241 (100%) | 241 (100%) | 137 (100%) |
| apify | gpt-6.1-terra | change | 178 | 273 (100%) | 276 (100%) | 167 (100%) |
| apify | gpt-6.1-terra | worse | 214 | 359 (100%) | 359 (100%) | 205 (100%) |
| apify | gpt-6-luna | later (part 2) | 172 | 295 (100%) | 296 (100%) | 186 (100%) |
| apify | gpt-6-luna | close (part 2) | 2,084 | 924 | 6,802 | 1,958 |
| deepagents | gpt-6-luna | later (part 2) | 245 | 368 (100%) | 369 (100%) | 220 (100%) |
| deepagents | gpt-6-luna | commit (part 2) | 248 | 384 (100%) | 383 (100%) | 248 (100%) |
| mapbox | gpt-6-luna | wording (part 2) | 98 | 131 (100%) | 131 (100%) | 86 (100%) |
| mapbox | gpt-6-luna | tools (part 2) | 145 | 265 (100%) | 263 (100%) | 151 (100%) |
| apify | gpt-6.1-terra | later (part 2) | 173 | 283 (100%) | 280 (100%) | 165 (100%) |
| apify | gpt-6.1-terra | same (part 2) | 178 | 307 (100%) | 306 (100%) | 173 (100%) |
| **apify** |  | mean, part 1 | **243** | **386** | **409** | **224** |
| **apify** |  | mean, both parts | **412** | **421** | **1,077** | **400** |
| **deepagents** |  | mean, part 1 | **214** | **380** | **378** | **210** |
| **deepagents** |  | mean, both parts | **216** | **377** | **375** | **219** |
| **mapbox** |  | mean, part 1 | **303** | **396** | **558** | **241** |
| **mapbox** |  | mean, both parts | **230** | **329** | **426** | **200** |

## One task alone, or all tasks in one run

| Project | Alone | In a full run | Difference | Error | Both parts | Error | Both parts, every pair |
|---|---:|---:|---:|---:|---:|---:|---:|
| apify | 89.3% | 89.1% | +0.2 | 0.3 | -0.1 | 0.2 | -0.1 |
| deepagents | 83.2% | 83.6% | -0.3 | 0.5 | -0.1 | 0.3 | -0.2 |
| mapbox | 82.0% | 83.0% | -1.0 | 0.7 | -0.1 | 0.4 | -0.2 |

## How much full runs of one version differ

One standard deviation of the share of passed tasks, in points. The error of mark 5 takes
the tasks as independent. That fits if both columns are about the same.

| Project | Model | Version | Full runs | Whole runs | From single tasks |
|---|---|---|---:|---:|---:|
| apify | claude-haiku-5-5 | before-docs | 8 | 1.0 | 1.5 |
| apify | claude-haiku-5-5 | docs | 8 | 0.8 | 1.2 |
| apify | claude-haiku-5-5 | head | 8 | 1.0 | 0.9 |
| apify | claude-haiku-5-5 | head-ask | 8 | 1.1 | 1.9 |
| deepagents | claude-haiku-5-5 | trim-old | 8 | 1.1 | 0.8 |
| deepagents | claude-haiku-5-5 | trim-new | 8 | 1.1 | 0.8 |
| deepagents | claude-haiku-5-5 | head | 8 | 0.9 | 1.2 |
| deepagents | claude-haiku-5-5 | head-short | 8 | 3.0 | 2.5 |
| mapbox | claude-haiku-5-5 | oct13-old | 8 | 3.3 | 4.0 |
| mapbox | claude-haiku-5-5 | oct13-new | 8 | 3.7 | 3.6 |
| mapbox | claude-haiku-5-5 | today | 8 | 1.5 | 2.1 |
| mapbox | claude-haiku-5-5 | no-guidance-ask | 8 | 2.2 | 2.4 |
| apify | claude-sonnet-5-6 | before-docs | 4 | 0.7 | 0.7 |
| apify | claude-sonnet-5-6 | docs | 4 | 0.7 | 0.7 |
| apify | claude-sonnet-5-6 | head | 4 | 0.6 | 0.9 |
| apify | claude-sonnet-5-6 | head-ask-all | 4 | 1.5 | 1.8 |
| apify | claude-haiku-5-5 | head-cut | 8 | 2.3 | 2.2 |
| deepagents | claude-haiku-5-5 | sentence-old | 8 | 1.0 | 1.1 |
| deepagents | claude-haiku-5-5 | sentence-new | 8 | 0.9 | 1.0 |
| mapbox | claude-haiku-5-5 | texts-before-oct13 | 8 | 2.9 | 3.1 |
| mapbox | claude-haiku-5-5 | before-tilesets | 8 | 2.6 | 2.5 |
| apify | gpt-6-luna | before-docs | 8 | 1.5 | 1.7 |
| apify | gpt-6-luna | docs | 8 | 1.9 | 1.8 |
| apify | gpt-6-luna | head | 8 | 1.4 | 1.5 |
| apify | gpt-6-luna | head-ask | 8 | 2.5 | 2.9 |
| deepagents | gpt-6-luna | trim-old | 8 | 2.7 | 1.6 |
| deepagents | gpt-6-luna | trim-new | 8 | 1.7 | 1.5 |
| deepagents | gpt-6-luna | head | 8 | 1.4 | 1.3 |
| deepagents | gpt-6-luna | head-short | 8 | 2.9 | 1.9 |
| mapbox | gpt-6-luna | oct13-old | 8 | 4.4 | 3.8 |
| mapbox | gpt-6-luna | oct13-new | 8 | 3.1 | 3.1 |
| mapbox | gpt-6-luna | today | 8 | 3.2 | 2.7 |
| mapbox | gpt-6-luna | no-guidance-ask | 8 | 1.8 | 2.8 |
| apify | gpt-6.1-terra | before-docs | 4 | 0.7 | 0.7 |
| apify | gpt-6.1-terra | docs | 4 | 1.1 | 0.9 |
| apify | gpt-6.1-terra | head | 4 | 1.0 | 0.8 |
| apify | gpt-6.1-terra | head-ask | 4 | 1.8 | 1.6 |
| apify | gpt-6-luna | head-cut | 8 | 2.2 | 1.8 |
| deepagents | gpt-6-luna | sentence-old | 8 | 1.4 | 1.4 |
| deepagents | gpt-6-luna | sentence-new | 8 | 1.1 | 1.4 |
| mapbox | gpt-6-luna | texts-before-oct13 | 8 | 2.9 | 4.0 |
| mapbox | gpt-6-luna | before-tilesets | 8 | 1.6 | 2.7 |

The 740 jobs in this report cost $109.12. Attempts that started again cost $3.81 more.

## Jobs that started again

| Job | Try | Why | Pairs so far |
|---|---|---|---:|
| campaign-mapbox-claude-haiku-5-5-worse-5 | 1 | interrupted | 94 |
| campaign-deepagents-claude-haiku-5-5-worse-6 | 1 | interrupted | 0 |
| campaign-mapbox-claude-haiku-5-5-worse-6 | 1 | interrupted | 16 |
| campaign-deepagents-claude-haiku-5-5-same-6 | 1 | interrupted | 0 |
| campaign-deepagents-claude-haiku-5-5-worse-7 | 1 | interrupted | 5 |
| campaign-mapbox-claude-haiku-5-5-worse-8 | 1 | interrupted | 16 |
| full-deepagents-gpt-6-luna-head-short-4 | 1 | incomplete | 0 |
| full-deepagents-gpt-6-luna-head-4 | 1 | incomplete | 0 |
| campaign-deepagents-gpt-6-luna-same-3 | 1 | no pair | 0 |
| campaign-deepagents-gpt-6-luna-same-2 | 1 | no pair | 0 |
| full-deepagents-gpt-6-luna-trim-new-8 | 1 | incomplete | 0 |
| campaign-deepagents-gpt-6-luna-same-4 | 1 | no pair | 0 |
| full-deepagents-gpt-6-luna-head-2 | 1 | incomplete | 0 |
| full-deepagents-gpt-6-luna-trim-new-3 | 1 | incomplete | 0 |
| full-deepagents-gpt-6-luna-trim-new-3 | 2 | incomplete | 0 |
| full-deepagents-gpt-6-luna-trim-new-3 | 3 | incomplete | 0 |
| full-deepagents-gpt-6-luna-trim-new-3 | 4 | incomplete | 0 |
| full-deepagents-gpt-6-luna-trim-new-3 | 5 | incomplete | 0 |
| full-deepagents-gpt-6-luna-head-short-6 | 1 | incomplete | 0 |
| full-deepagents-gpt-6-luna-head-short-8 | 1 | incomplete | 0 |
| campaign-mapbox-gpt-6-luna-worse-3 | 1 | interrupted | 53 |
| campaign-deepagents-gpt-6-luna-worse-4 | 1 | interrupted | 3 |
| full-deepagents-gpt-6-luna-trim-new-5 | 1 | interrupted | 0 |
| campaign-deepagents-gpt-6-luna-same-1 | 1 | interrupted | 0 |
| campaign-deepagents-gpt-6-luna-worse-4 | 2 | no pair | 0 |
| campaign-deepagents-gpt-6-luna-same-1 | 2 | no pair | 0 |
| full-deepagents-gpt-6-luna-trim-new-7 | 1 | incomplete | 0 |
| full-deepagents-gpt-6-luna-head-short-3 | 1 | incomplete | 0 |
| full-deepagents-gpt-6-luna-trim-new-7 | 2 | incomplete | 0 |
| full-deepagents-gpt-6-luna-head-short-5 | 1 | incomplete | 0 |
| campaign-mapbox-gpt-6-luna-same-2 | 1 | interrupted | 7 |
| campaign-apify-gpt-6.1-terra-same-3 | 1 | no pair | 0 |
| campaign-apify-gpt-6.1-terra-same-2 | 1 | no pair | 0 |
| campaign-apify-gpt-6.1-terra-later-1 | 1 | no pair | 0 |
| campaign-apify-gpt-6.1-terra-same-3 | 2 | no pair | 0 |
| full-deepagents-gpt-6-luna-sentence-old-6 | 1 | incomplete | 0 |
| full-deepagents-gpt-6-luna-sentence-new-5 | 1 | incomplete | 0 |
| full-deepagents-gpt-6-luna-sentence-new-2 | 1 | incomplete | 0 |
| campaign-deepagents-gpt-6-luna-later-2 | 1 | no pair | 0 |
| campaign-deepagents-gpt-6-luna-commit-2 | 1 | no pair | 0 |
| campaign-deepagents-gpt-6-luna-later-3 | 1 | no pair | 0 |
| campaign-deepagents-gpt-6-luna-later-4 | 1 | no pair | 0 |
| full-deepagents-gpt-6-luna-sentence-new-4 | 1 | incomplete | 0 |
| full-deepagents-gpt-6-luna-sentence-new-4 | 2 | incomplete | 0 |
| campaign-deepagents-gpt-6-luna-commit-5 | 1 | no pair | 0 |
| campaign-deepagents-gpt-6-luna-worse-5 | 1 | no pair | 0 |
| campaign-deepagents-gpt-6-luna-worse-9 | 1 | no pair | 0 |
| campaign-deepagents-gpt-6-luna-later-9 | 1 | no pair | 0 |
| campaign-deepagents-gpt-6-luna-worse-10 | 1 | no pair | 0 |
| campaign-deepagents-gpt-6-luna-worse-10 | 2 | no pair | 0 |
| campaign-deepagents-gpt-6-luna-same-10 | 1 | no pair | 0 |
| campaign-deepagents-gpt-6-luna-same-10 | 2 | no pair | 0 |
| campaign-deepagents-gpt-6-luna-worse-11 | 1 | no pair | 0 |
| campaign-deepagents-gpt-6-luna-same-10 | 3 | no pair | 0 |
| campaign-deepagents-gpt-6-luna-same-11 | 1 | no pair | 0 |
| campaign-deepagents-gpt-6-luna-same-11 | 2 | no pair | 0 |
| campaign-deepagents-gpt-6-luna-later-11 | 1 | no pair | 0 |
| campaign-deepagents-gpt-6-luna-later-11 | 2 | no pair | 0 |
| campaign-deepagents-gpt-6-luna-later-11 | 3 | no pair | 0 |
| campaign-apify-gpt-6-luna-change-9 | 1 | no pair | 0 |
| campaign-deepagents-gpt-6-luna-worse-12 | 1 | no pair | 0 |
| campaign-deepagents-gpt-6-luna-commit-12 | 1 | no pair | 0 |
| campaign-deepagents-gpt-6-luna-same-13 | 1 | no pair | 0 |
| campaign-deepagents-gpt-6-luna-later-13 | 1 | no pair | 0 |
| campaign-deepagents-gpt-6-luna-worse-13 | 1 | no pair | 0 |
| campaign-deepagents-gpt-6-luna-commit-14 | 1 | no pair | 0 |
| campaign-deepagents-gpt-6-luna-worse-14 | 1 | no pair | 0 |
| campaign-mapbox-gpt-6-luna-worse-12 | 1 | interrupted | 17 |
| campaign-mapbox-gpt-6-luna-wording-12 | 1 | interrupted | 0 |


## Tasks without a result

One run of one task with one version counts as one, also if its job started again later.

| Project | Model | Version | Runs | Without a result | Blocked | Time limit |
|---|---|---|---:|---:|---:|---:|
| apify | gpt-6-luna | before-docs | 3,098 | 1 | 0 | 0 |
| apify | gpt-6.1-terra | docs | 5,263 | 31 | 0 | 0 |
| deepagents | gpt-6-luna | head | 9,806 | 34 | 21 | 9 |
| deepagents | gpt-6-luna | head-short | 1,769 | 7 | 5 | 2 |
| deepagents | gpt-6-luna | sentence-new | 2,335 | 7 | 4 | 3 |
| deepagents | gpt-6-luna | sentence-old | 4,135 | 9 | 7 | 2 |
| deepagents | gpt-6-luna | trim-new | 6,418 | 26 | 21 | 2 |
| mapbox | gpt-6-luna | no-guidance-ask | 4,492 | 1 | 0 | 0 |


Blocked means that the AI service answered a request with "Request blocked".
Time limit means that ARCI stopped the run, because its time was up.

The other versions had 140,295 runs, and none without a result.

## When the runner stopped

- no result for the third time: full-deepagents-gpt-6-luna-trim-new-3
- no result for the third time: campaign-deepagents-gpt-6-luna-same-10
- no result for the third time: campaign-deepagents-gpt-6-luna-later-11
