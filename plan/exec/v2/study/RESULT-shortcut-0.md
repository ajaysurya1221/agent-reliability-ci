# Result, count Shortcut-0: on 28 identical-configuration campaigns, the opening round showed a drop of at least 10 points in 7 and a rise of at least 10 points in 8; no main comparison blocked an identical configuration; on the variable model, released 3.0.0 returned 2 PASS and 10 INCONCLUSIVE

## Summary

- **The question.** How often do two specified pass-rate rules report a gap on configurations
  that were not changed, and how do their readings sit next to ARCI's verdicts on the same
  records? The rules were fixed in advance: the **ten-point rule** ("drop" if the new pass rate
  is at least 10 points lower, "rise" if at least 10 points higher, otherwise "within ten
  points") and the **any-drop rule** ("observed drop" if it is lower at all), each on windows
  of one round and of three rounds per side. One round runs the whole task list once per
  version. The records say nothing about how often teams use such rules.
- **Identical configurations, opening window (28 campaigns, 3 studies).** One round per side:
  a drop of at least 10 points in **7**, a rise of at least 10 points in **8**, within ten
  points in 13; the any-drop rule saw a drop in 11. Three rounds per side: 2 drops, 5 rises,
  21 within; any drop in 7.
- **The part whose outcomes were unseen at registration: 12 identical copies of Qwen 3.5 4B**
  (`Q4-NULL`). Over all their windows, **57 of 114 one-round windows (50.00%)** read a drop or a
  rise of at least 10 points (28 drops, 29 rises), inside the registered range of 35% to 65%;
  **7 of 34 three-round windows (20.59%)**, inside 15% to 40%. In the opening round, 4 of the
  12 dropped by at least 10 points and 4 rose by at least 10 points.
- **Next to ARCI, the same 28 identical configurations:** no main (relative-loss) comparison
  blocked, so **no false regression alarm**; 10 PASS and 17 INCONCLUSIVE. On the 12 Q4 copies,
  released 3.0.0 returned 2 PASS and 10 INCONCLUSIVE at its 10-round cap: no false alarm, and
  in most campaigns no decision either. The 28th, Q9-FLOOR, used the 3.5.0 release candidate;
  its floor component returned BLOCK (each side recorded 1 pass in 80), which is a statement
  about the absolute pass rate, not a regression call.
- **The built-in change** (G-PLANTED, three tasks broken): every window read a drop (10 of 10
  one-round, 3 of 3 three-round), and released 3.0.0 blocked it at round 10. The loss was built
  to be easy to see.
- These are counts on these records. They cannot rank the two approaches at equal cost: ARCI's
  windows come from campaigns it stopped when it decided, and a rule that reads one round costs
  one round.

## Registration and disclosure

Registered before the count ran on any record: [PREREGISTRATION-shortcut-0.md](PREREGISTRATION-shortcut-0.md).
The remote head was observed at `33f1f96` at 12:35:50 UTC on 1 December 2026
([push receipt](shortcut-0/push-receipts.txt)). The Size-0 and Live-1 parts are recounts of
published numbers. All 15 Live-2 campaigns had finished before the push. Before it, the
registrant had seen G-PLANTED's BLOCK at round 10 and its 15 · 12 totals in every round,
Q9-FLOOR's BLOCK and last round number (5), the count of finished campaigns and the driver's
exit code, and recount B's grader totals pooled over all fifteen campaigns including discovery
(1,990 pass, 2,793 fail, 1 error of 4,784 receipts). Q9-FLOOR's round totals, G-MIXED-CRIT's
outcome and every Q4-specific outcome had not been inspected. The Q4 outcomes therefore existed
but were unseen at the push, which is weaker than registering before the runs.

The count code ([shortcut.py](shortcut-0/shortcut.py), 30 synthetic tests) reads the records
through Live-2's pinned dependence-count reader. It was run twice, as registered: a restricted
run on the Live-1 and Size-0 records after the push ([output](shortcut-0/out/shortcut-live1-size0.md))
and a run on all 33 campaigns after Live-2's runs and recounts ([output](shortcut-0/out/shortcut-all.md),
[JSON](shortcut-0/out/shortcut-all.json)); the second is the result.

**Checks.** The restricted run reproduced Same-0's published Size-0 numbers exactly (one round:
30 of 135 windows down and 34 up by at least ten points; three rounds: 3 of 41 down and 4 up).
A separate worker recounted everything from the reader's paired outcomes with its own code,
before opening the result file, and found no difference in any of the 478 window records or
any grouped count ([recount](shortcut-0/recount/)).

**How windows are built.** Consecutive, non-overlapping windows from round 1; an incomplete
trailing window is discarded. Each gap uses the pairs where both sides returned a grade. All
12 Q4 campaigns had a non-void final verdict (the registered minimum for scoring the ranges was
8). Pooled shares weight campaigns by the complete windows they reached before ARCI stopped.

## 1. Opening window: the run-once and run-three-times question

| Condition | Campaigns | One round: drop · rise · within | Any drop | Three rounds: drop · rise · within | Any drop |
|---|---:|---|---:|---|---:|
| Identical configuration | 28 | 7 · 8 · 13 | 11 | 2 · 5 · 21 | 7 |
| of which Q4-NULL (unseen at registration) | 12 | 4 · 4 · 4 | 7 | 2 · 2 · 8 | 3 |
| Built-in change (G-PLANTED) | 1 | 1 · 0 · 0 | 1 | 1 · 0 · 0 | 1 |
| Other changes | 4 | 2 · 0 · 2 | 3 | 2 · 0 · 2 | 3 |

Every campaign reached a complete opening window of both widths. Per-campaign readings and
gaps are in the [output](shortcut-0/out/shortcut-all.md).

## 2. All windows

Counts of windows; drops and rises are kept apart. Pooled counts weight campaigns by the rounds
they reached, which ARCI's stopping made depend on the outcomes; they are descriptive, with no
interval.

| Condition | w | Windows | Drop | Rise | Within ten points | Observed drop |
|---|---:|---:|---:|---:|---:|---:|
| Identical configuration | 1 | 260 | 58 | 63 | 139 | 81 |
| Identical configuration | 3 | 78 | 8 | 6 | 64 | 27 |
| Built-in change | 1 | 10 | 10 | 0 | 0 | 10 |
| Built-in change | 3 | 3 | 3 | 0 | 0 | 3 |
| Other changes | 1 | 97 | 70 | 10 | 17 | 75 |
| Other changes | 3 | 30 | 21 | 0 | 9 | 25 |

Among identical configurations, by study: Size-0 (14 runs, four local models, 8 tasks) 30
drops and 34 rises in 135 one-round windows, 3 and 4 in 41 three-round windows; Live-2 Q4-NULL
28 and 29 in 114, 5 and 2 in 34; Live-1 G-CONTROL and Live-2 Q9-FLOOR none (11 one-round and 3
three-round windows between them). Gemma 4 12B produced no ten-point reading in any of its
three identical-configuration campaigns (G-CONTROL and the two Size-0 Gemma runs). By task
set, by study and by campaign: [JSON](shortcut-0/out/shortcut-all.json).

## 3. Next to ARCI

| Condition | ARCI verdict (deciding component) | Campaigns | Rounds used | One-round windows: drop · rise · within | Three-round: drop · rise · within | Observed drop, w = 1 / w = 3 |
|---|---|---:|---|---|---|---|
| Identical configuration | PASS (main) | 10 | 4×1, 6×2, 9×1, 10×6 | 6 · 22 · 57 | 0 · 4 · 22 | 9 / 1 |
| Identical configuration | INCONCLUSIVE | 17 | 10×17 | 52 · 41 · 77 | 8 · 2 · 41 | 71 / 25 |
| Identical configuration | BLOCK (floor, release candidate) | 1 | 5 | 0 · 0 · 5 | 0 · 0 · 1 | 1 / 1 |
| Built-in change | BLOCK (main) | 1 | 10 | 10 · 0 · 0 | 3 · 0 · 0 | 10 / 3 |
| Other changes | PASS (main) | 2 | 11, 23 | 7 · 10 · 17 | 1 · 0 · 9 | 12 / 5 |
| Other changes | INCONCLUSIVE | 1 | 50 | 50 · 0 · 0 | 16 · 0 · 0 | 50 / 16 |
| Other changes | BLOCK (critical `live1-1010`, release candidate) | 1 | 13 | 13 · 0 · 0 | 4 · 0 · 0 | 13 / 4 |

Each campaign's window counts, stopping round, verdict and deciding component appear together
in [shortcut-all.json](shortcut-0/out/shortcut-all.json), under `campaigns[].windows` and
`campaigns[].disposition`.

- **False regression alarms** (identical configurations blocked by the main comparison):
  **none of 28.**
- The one identical-configuration BLOCK, Q9-FLOOR, came from the release candidate's floor
  component: an absolute statement that the new version's pass rate is under 80%. It is not a
  regression call.
- A window and a verdict answer different questions: ARCI uses all paired evidence up to its
  stop and may stay INCONCLUSIVE, so these rows cannot show which approach is more accurate at
  equal cost.
- **G-MIXED and G-MIXED-CRIT** (the same guidance change, different runs): every eligible
  window showed a drop of at least ten points; the observed losses were 100 of 798 and 26 of
  207 pairs. G-MIXED ended INCONCLUSIVE at round 50 under released 3.0.0; the release
  candidate's critical component blocked G-MIXED-CRIT at round 13.

## Registered expectations

| Expectation | Registered | Observed | Result |
|---|---|---|---|
| Q4-NULL windows reading drop or rise, one round | 35% to 65% | 57 of 114, 50.00% | inside the range |
| Q4-NULL windows reading drop or rise, three rounds | 15% to 40% | 7 of 34, 20.59% | inside the range |
| No main-comparison BLOCK on Q4-NULL (Live-2's E4) | none | none (2 PASS, 10 INCONCLUSIVE) | as expected |
| G-PLANTED, a drop in every window | every window | 10 of 10, 3 of 3 | as expected (seen before the push; not a test) |

Live-2's E4 was assessable (12 of 12 final verdicts), so the ranges were scored.

## What this cannot show

The windows are cut from campaigns ARCI stopped when it decided, so long campaigns give more
windows. One laptop, small local models, one task world, plus one hosted plugin comparison. It
shows what two specified rules would have read on these records, not how often teams use them,
not what any team decided, and not how other models vary. The ranges were forecasts under
independent binomial draws at a pass rate of 1/4; Q4's observed rate was 34.6%, at which fully
independent draws would give 57.7% (one round) and 33.4% (three rounds).
