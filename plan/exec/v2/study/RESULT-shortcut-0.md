# Result, count Shortcut-0: on 28 identical-copy campaigns, one run per side showed a 10-point drop 7 times and a 10-point rise 8 times; ARCI gave no false regression alarm, but on the variable model it mostly could not decide within 10 rounds

## Read this first

- **The question.** Teams often compare an agent's pass rate before and after a change from one
  run (or a few) per version, and treat a gap of 10 points or more as a real change. How often
  does that reading move by 10 points when **nothing** was changed, and how do its readings sit
  next to ARCI's verdicts on the same records? Two rules were fixed in advance: the **ten-point
  rule** (drop / rise / within ten points) and the **any-drop rule** (observed drop / no observed
  drop), each on windows of one round and of three rounds.
- **Identical copies, first window (28 campaigns, 3 studies).** One round per side: **7 drops
  and 8 rises of 10 points or more**, 13 within ten points; the any-drop rule saw a drop in 11.
  Three rounds per side: 2 drops, 5 rises, 21 within; any drop in 7.
- **The part whose outcomes were unseen at registration: 12 identical copies of Qwen 3.5 4B**
  (`Q4-NULL`). Across all their windows, **57 of 114 one-round windows (50.00%)** read a drop
  or rise of at least 10 points (28 drops, 29 rises), inside the registered range of 35% to 65%;
  **7 of 34 three-round windows (20.59%)**, inside 15% to 40%. Run once, 4 of the 12 would have
  shown a 10-point drop and 4 a 10-point rise.
- **ARCI on the same 28 identical copies:** no BLOCK from the main (relative-loss) comparison,
  so **no false regression alarm**; 10 PASS and 17 INCONCLUSIVE. The 28th, Q9-FLOOR, was a BLOCK
  by the **absolute floor**, which it was built to give (both sides passed 1 of 80; see
  [RESULT-live-2.md](RESULT-live-2.md)). On the 12 Q4 copies ARCI said PASS twice and INCONCLUSIVE
  ten times at the 10-round cap: **it avoided false alarms mostly by not deciding.**
- **The built-in change** (G-PLANTED, three tasks broken): every window read a drop (10 of 10
  one-round, 3 of 3 three-round). ARCI blocked it at round 10. Both saw it; this loss was built
  to be easy to see.
- These are counts on these records. They do not show how often teams use such rules or what
  teams decided, and they cannot rank the two approaches at equal cost: ARCI's windows come from
  campaigns it stopped when it decided, and a rule that reads one round costs one round.

## Registration and disclosure

Registered before the count ran on any record: [PREREGISTRATION-shortcut-0.md](PREREGISTRATION-shortcut-0.md),
pushed at 12:35:50 UTC on 1 December 2026 (commit `33f1f96`,
[push receipt](shortcut-0/push-receipts.txt)). The Size-0 and Live-1 parts are recounts of
published numbers; the registration lists what of Live-2 had been seen before the push
(G-PLANTED's verdict and totals, Q9-FLOOR's exit status and last round number, and one line of
pooled grader totals). The Q4-NULL outcomes existed at the push but had not been looked at.
This is weaker than registering before the runs.

The count code ([shortcut.py](shortcut-0/shortcut.py), 30 synthetic tests) reads the records
through Live-2's pinned dependence-count reader. It was run twice, as registered: once on the
Live-1 and Size-0 records after the push ([output](shortcut-0/out/shortcut-live1-size0.md)) and
once on all 33 campaigns after Live-2's runs and recounts ([output](shortcut-0/out/shortcut-all.md),
[JSON](shortcut-0/out/shortcut-all.json)). The second is the result. **Check:** the first run
reproduced Same-0's published Size-0 numbers exactly (one round: 30 of 135 windows down and 34
up by at least ten points; three rounds: 3 of 41 down and 4 up).

## 1. First window: the run-once and run-three-times question

| Condition | Campaigns | One round: drop · rise · within | Any drop | Three rounds: drop · rise · within | Any drop |
|---|---:|---|---:|---|---:|
| Identical configuration | 28 | 7 · 8 · 13 | 11 | 2 · 5 · 21 | 7 |
| of which Q4-NULL (unseen at registration) | 12 | 4 · 4 · 4 | 7 | 2 · 2 · 8 | 3 |
| Built-in change (G-PLANTED) | 1 | 1 · 0 · 0 | 1 | 1 · 0 · 0 | 1 |
| Other changes | 4 | 2 · 0 · 2 | 3 | 2 · 0 · 2 | 3 |

Every campaign reached a complete first window of both widths. Per-campaign readings and gaps
are in the [output](shortcut-0/out/shortcut-all.md).

## 2. All windows

Counts of windows (one round per side, or three); drops and rises are kept apart. Pooled
counts weight campaigns by the rounds they reached, which ARCI's stopping made depend on the
outcomes; they are descriptive, with no interval.

| Condition | w | Windows | Drop | Rise | Within ten points | Observed drop |
|---|---:|---:|---:|---:|---:|---:|
| Identical configuration | 1 | 260 | 58 | 63 | 139 | 81 |
| Identical configuration | 3 | 78 | 8 | 6 | 64 | 27 |
| Built-in change | 1 | 10 | 10 | 0 | 0 | 10 |
| Built-in change | 3 | 3 | 3 | 0 | 0 | 3 |
| Other changes | 1 | 97 | 70 | 10 | 17 | 75 |
| Other changes | 3 | 30 | 21 | 0 | 9 | 25 |

By study, identical copies only: Size-0 (14 runs, four small models, 8 tasks) 30 drops and 34
rises in 135 one-round windows, 3 and 4 in 41 three-round windows; Live-2 Q4-NULL 28 and 29 in
114, 5 and 2 in 34; Live-1 G-CONTROL and Live-2 Q9-FLOOR none (11 one-round and 3 three-round
windows between them). Gemma 4 12B, which gives nearly the same answer every run, produced no
ten-point reading on any of its three identical-copy campaigns (G-CONTROL and the two Size-0
Gemma runs).
By task set, by study and by campaign: [JSON](shortcut-0/out/shortcut-all.json).

## 3. Next to ARCI

| Condition | ARCI verdict (deciding part) | Campaigns | One-round windows: drop · rise · within | Three-round: drop · rise · within |
|---|---|---:|---|---|
| Identical configuration | PASS (main) | 10 | 6 · 22 · 57 | 0 · 4 · 22 |
| Identical configuration | INCONCLUSIVE | 17 | 52 · 41 · 77 | 8 · 2 · 41 |
| Identical configuration | BLOCK (floor) | 1 | 0 · 0 · 5 | 0 · 0 · 1 |
| Built-in change | BLOCK (main) | 1 | 10 · 0 · 0 | 3 · 0 · 0 |
| Other changes | PASS (main) | 2 | 7 · 10 · 17 | 1 · 0 · 9 |
| Other changes | INCONCLUSIVE | 1 | 50 · 0 · 0 | 16 · 0 · 0 |
| Other changes | BLOCK (critical `live1-1010`) | 1 | 13 · 0 · 0 | 4 · 0 · 0 |

- **False regression alarms** (identical copies blocked by the main comparison): **none of 28.**
- The one identical-copy BLOCK, Q9-FLOOR, came from the floor: an absolute statement (the new
  version passes under 80%), true for both copies. It is not a regression call.
- A window and a verdict answer different questions: ARCI uses all paired evidence up to its
  stop and may stay INCONCLUSIVE, so these rows cannot show which approach is more accurate at
  equal cost.
- The two "other changes" with every window reading drop are Live-1's G-MIXED (a 12.5-point
  loss ARCI left INCONCLUSIVE after 50 rounds) and Live-2's G-MIXED-CRIT (the same change,
  blocked at round 13 by the critical-task gate). On that change, the ten-point rule's reading
  was right in every window and the default ARCI rule did not decide; the critical-task gate did.

## Expectations (registered)

| Expectation | Registered | Observed | Result |
|---|---|---|---|
| Q4-NULL windows reading drop or rise, one round | 35% to 65% | 57 of 114, 50.00% | inside the range |
| Q4-NULL windows reading drop or rise, three rounds | 15% to 40% | 7 of 34, 20.59% | inside the range |
| ARCI main-comparison BLOCK on Q4-NULL (Live-2's E4) | none | none (2 PASS, 10 INCONCLUSIVE) | as expected |
| G-PLANTED, a drop in every window | every window | 10 of 10, 3 of 3 | as expected (seen before the push; not a test) |

Live-2's E4 was assessable (12 of 12 final verdicts), so the ranges were scored.

## What this cannot show

The windows are cut from campaigns ARCI stopped when it decided, so long campaigns give more
windows. One laptop, small local models, one task world, plus one hosted plugin comparison. It
shows what two specified rules would have read on these records, not how often teams use them,
not what any team decided, and not how other models vary. The ranges were forecasts under
independent binomial draws at a pass rate of 1/4; Q4's observed rate was 34.6%.
