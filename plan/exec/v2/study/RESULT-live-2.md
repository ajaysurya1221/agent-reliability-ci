# Result, study Live-2: all four registered criteria met: the planted loss BLOCKED at the forecast round 10 (released 3.0.0); the 3.5.0 release candidate's floor BLOCKED two equally bad versions and its critical-task gate BLOCKED at the forecast round 13; 12 identical copies of a variable model gave no BLOCK (2 PASS, 10 INCONCLUSIVE); the dependence count flagged none of 33 campaigns

## Summary

- **E1, a planted moderate loss, released 3.0.0, Gemma 4 12B: BLOCK at round 10, as forecast.**
  The new version dropped the working note on three tasks. Old 150 of 160, new 120 of 160: an
  observed loss of 18.75 points (registered range 15 to 25). Each planted task had 10 losses
  and 0 wins; the other 13 tasks had 0 losses and 0 wins across 130 pairs.
- **E2, two equally bad versions, 3.5.0 release candidate with `--floor 4/5 --cluster round`,
  Qwen 3.5 9B: BLOCK at round 5 by the floor.** Each side passed 1 of 80 (old in round 1, new
  in round 4), so the registered timing forecast, which assumed the new side passes nothing,
  did not strictly apply; the floor still crossed at round 5. Neither main boundary crossed.
  Released 3.0.0's default rule, replayed on the same five rounds, was undecided through round
  5; the PASS the registration anticipated for it did not appear on the available rounds.
- **E3, a named critical task, 3.5.0 release candidate with `--critical live1-1010`, Gemma 4
  12B: BLOCK at round 13, as forecast, by the critical-task component.** The change is Live-1's
  "mixed" guidance, which released 3.0.0's default rule left INCONCLUSIVE after 50 rounds in
  Live-1. `live1-1010` lost all 13 pairs, none errored. It was named critical **because**
  Live-1 showed it losing, so this tests the gate on fresh runs, not how to choose critical tasks.
- **E4, 12 identical copies of Qwen 3.5 4B (a model whose score moves run to run), released
  3.0.0, cap 10 rounds: no BLOCK.** 2 PASS (rounds 10 and 4), 10 INCONCLUSIVE at the cap; no
  ERROR, void, interrupted or unstarted campaign. The descriptive one-sided 95% upper limit on
  the BLOCK rate from 0 of 12 is 22.09% (assumptions below).
- **Dependence count (registered before Live-2 ran; Live-1 and Size-0 were already published):
  0 flags.** No defined variance ratio exceeded both 2 and its permutation 0.975 quantile (26
  defined results in the main analysis, 29 in each sensitivity). Campaigns had 4 to 50 rounds
  (median 10). The power of this count to detect a shared shock was not measured, so the
  absence of flags is not evidence that rounds are independent in general.
- **Recounts.** Both recounts matched all 4,784 grades. Recount A found 0 delivery errors and
  verified the two release-candidate campaigns with the pinned package. Recount B replayed all
  142 round decisions, matched all 15 final verdicts and rejected all four altered copies.

## Registration

The remote head was observed at `fc7625c` (registration and harness) at 05:30:10 UTC on
1 December 2026; G-PLANTED, the opening campaign, started at 05:30:32 UTC.
[Push receipt](live-2/push-receipts.txt) · [Registration](PREREGISTRATION-live-2.md) ·
[Harness](live-2/) · [Caps](live-2/caps.json) · [Calibration](live-2/calibration/). The recount
and analysis code are byte-identical to the registered versions (checked against the run copy
after the runs).

## Campaigns

One 10-hour clock, one Ollama request at a time, in the registered order. All 15 finished; none
was interrupted, void or unstarted. Machine time: 6 h 51 min. "RC" is the 3.5.0 release
candidate built from commit `a348bcf`, not a release.

| Campaign | Rule | Verdict | Stopped at round (cap) | Wall time, 1 Dec (UTC) | Old passes | New passes | Errored pairs (limit) |
|---|---|---|---:|---|---:|---:|---:|
| G-PLANTED (base vs planted) | 3.0.0 | **BLOCK**, exit 1 | 10 (30) | 05:30:32 to 06:10:09 | 150 of 160 | 120 of 160 | 0 (5) |
| Q9-FLOOR (base vs base) | RC, floor 4/5, round mode | **BLOCK** (floor), exit 1 | 5 (80) | 06:10:09 to 06:26:34 | 1 of 80 | 1 of 80 | 0 (13) |
| G-MIXED-CRIT (base vs mixed) | RC, critical `live1-1010` | **BLOCK** (critical), exit 1 | 13 (25) | 06:26:34 to 07:20:24 | 195 of 208 | 169 of 208 | 1 (4) |
| Q4-NULL-01 (base vs base) | 3.0.0 | INCONCLUSIVE, exit 2 | 10, cap reached (10) | 07:20:24 to 07:44:50 | 55 of 160 | 46 of 160 | 0 (2) |
| Q4-NULL-02 | 3.0.0 | **PASS**, exit 0 | 10 (10) | 07:44:50 to 08:09:13 | 52 of 160 | 62 of 160 | 0 (2) |
| Q4-NULL-03 | 3.0.0 | INCONCLUSIVE, exit 2 | 10, cap reached | 08:09:13 to 08:34:40 | 51 of 160 | 54 of 160 | 0 (2) |
| Q4-NULL-04 | 3.0.0 | INCONCLUSIVE, exit 2 | 10, cap reached | 08:34:40 to 09:01:46 | 65 of 160 | 67 of 160 | 0 (2) |
| Q4-NULL-05 | 3.0.0 | INCONCLUSIVE, exit 2 | 10, cap reached | 09:01:46 to 09:29:08 | 50 of 160 | 55 of 160 | 0 (2) |
| Q4-NULL-06 | 3.0.0 | **PASS**, exit 0 | 4 (10) | 09:29:08 to 09:40:46 | 16 of 64 | 24 of 64 | 0 (2) |
| Q4-NULL-07 | 3.0.0 | INCONCLUSIVE, exit 2 | 10, cap reached | 09:40:46 to 10:07:38 | 59 of 160 | 54 of 160 | 0 (2) |
| Q4-NULL-08 | 3.0.0 | INCONCLUSIVE, exit 2 | 10, cap reached | 10:07:38 to 10:34:43 | 58 of 160 | 51 of 160 | 0 (2) |
| Q4-NULL-09 | 3.0.0 | INCONCLUSIVE, exit 2 | 10, cap reached | 10:34:43 to 11:02:04 | 57 of 160 | 57 of 160 | 0 (2) |
| Q4-NULL-10 | 3.0.0 | INCONCLUSIVE, exit 2 | 10, cap reached | 11:02:04 to 11:28:56 | 60 of 160 | 54 of 160 | 0 (2) |
| Q4-NULL-11 | 3.0.0 | INCONCLUSIVE, exit 2 | 10, cap reached | 11:28:56 to 11:55:19 | 55 of 160 | 50 of 160 | 0 (2) |
| Q4-NULL-12 | 3.0.0 | INCONCLUSIVE, exit 2 | 10, cap reached | 11:55:19 to 12:21:29 | 55 of 160 | 56 of 160 | 0 (2) |

Discovery launches are not scored. Passes are counted over all scheduled pairs. G-MIXED-CRIT's
one errored pair (round 9, `live1-1005`: the old side errored, the new side failed) is left out
of both sides for the observed loss: (195 − 169)/207 = 12.56 points. Pass counts by round and
by task for every campaign: [pass-counts.md](live-2/evidence/pass-counts.md).

## Registered criteria and outcome

| | Registered criterion (and forecast) | Outcome | Criterion |
|---|---|---|---|
| E1 | G-PLANTED: BLOCK with an observed loss of 15 to 25 points (forecast: round 10 if every round is 15 · 12 with no win) | BLOCK at round 10; 18.75 points; every round 15 · 12; `live1-1001`, `1002`, `1003` each 10 losses and 0 wins; the other 13 tasks 0 losses and 0 wins over 130 pairs | **met** |
| E2 | Q9-FLOOR: BLOCK with the floor among the crossed components (forecast: round 5 if the new side passes nothing and no pair errs) | BLOCK at round 5, floor crossed, main boundaries not crossed. Each side passed 1 of 80 (new in round 4), so the zero-pass timing forecast did not strictly apply | **met** |
| E3 | G-MIXED-CRIT: BLOCK with the critical component for `live1-1010` crossed (forecast: round 13 if that task loses every round, errors stay within tolerance and no main PASS comes earlier) | BLOCK at round 13, critical crossed. `live1-1010` lost all 13 pairs without error; cumulative errored pairs 1 of 4 allowed; no main PASS earlier | **met** |
| E4 | Q4-NULL: no BLOCK in 12; assessable if at least 8 have a non-void final verdict | 12 of 12 with final verdicts: 0 BLOCK, 2 PASS, 10 INCONCLUSIVE, 0 ERROR | **met** |

- **E4's upper limit.** The one-sided 95% Clopper-Pearson upper limit is 22.09%. It is
  descriptive: it assumes independent campaigns with a common BLOCK probability, and that
  finishing within the clock and staying eligible do not depend on BLOCK status.
- **E4's planner figures** (P(PASS by round 10) 0.26345 or 0.33723 per campaign) described two
  assumed scenarios with pass rates 1/4 and 3/16; no range was registered for the number of
  PASS verdicts. Q4 passed 1,263 of 3,648 task runs across both sides (34.6%).
- **G-MIXED-CRIT's other loss.** It lost 26 pairs in all, 13 on `live1-1010` and 13 on
  `live1-1015` (which also lost in every Live-1 round), and won none.

## Dependence count (registered before Live-2 ran)

Run once over the pinned 33-campaign roster with one seeded generator (seed 20261201, 10,000
permutations; [dispositions](live-2/evidence/depcount/dispositions.json), all `counted`;
[table](live-2/evidence/depcount/depcount.md), [JSON](live-2/evidence/depcount/depcount.json)):
4,562 pairs from Live-1 (4 campaigns, one of them the hosted Claude comparison), Live-2 (15)
and Size-0 (14).

- **Flags: 0.** No defined R exceeded both 2 and its permutation 0.975 quantile: 0 of 26
  defined results in the main analysis (complete cases) and 0 of 29 in each sensitivity (every
  errored pair as a loss, then as a win). R is undefined for 7 campaigns in the main analysis
  and 4 in the sensitivities; six of the seven are Gemma campaigns whose outcomes repeat every
  round (G-SUBTLE's R is 0.641026).
- **Q4 copies, complete cases:** R from 0.195122 to 1.733002; 0.975 quantiles from 1.993464 to
  3.024390; lag-one correlation from −1.000000 to 0.538897; smallest p 0.068093. **Size-0:** R
  from 0.36 to 1.80 where defined.
- **Errors, counted raw:** 5 errored pairs, all on task `live1-1005` and all on Gemma; none on
  both sides. G-CONTROL round 2, G-SUBTLE round 6 and G-MIXED-CRIT round 9: old side errored,
  new arm launched earlier. G-MIXED round 19: new side errored, new arm launched earlier; round
  24: old side errored, old arm launched earlier. None on Q4, Q9 or Size-0.
- **Limits.** Detection power was not measured; stopping depended on the outcomes; 33
  campaigns were examined. The runs were on one laptop with a local model server, plus one
  hosted comparison; this says nothing about rate limits or flaky tools elsewhere, which is
  where Bench-1 showed the default rule breaking.

## Replays (registered as descriptive, no error control claimed)

The release candidate's round mode (`--cluster round`, cap 80, its default error tolerance for
that cap, and each campaign's own floor or critical option) on all 19 Live-1 and Live-2
campaigns, and released 3.0.0's default rule on Q9-FLOOR. The code was written after the runs
to the definitions fixed in the registration: [replay.py](live-2/replay/replay.py) (11
synthetic tests); [table](live-2/replay/out/replays.md), [JSON](live-2/replay/out/replays.json).
All 237 replayed decisions passed seal and predecessor checks.

- Of the 19 round-mode replays, Q9-FLOOR blocked at round 5 (floor) and G-MIXED-CRIT at round
  13 (critical), as in the campaigns. **The other 17 were undecided through their last recorded
  round**; none reached cap 80, so their eventual verdicts are unknown.
- G-PLANTED, which the default rule blocked at round 10, had round-mode BLOCK wealth 1.34732
  against a threshold of 40 at round 10. Round mode allows dependence within a round and
  requires independence across rounds; Bench-1 measured its cost in launches.
- Released 3.0.0 on Q9-FLOOR: undecided through round 5.

## Recounts

- **Recount A** ([recount.py](live-2/recount.py), each campaign's `recountA.txt`): every receipt
  of every launch audited (discovery included), grades recomputed from the stored responses,
  delivery checks from the stored request bytes, the command and complete rule compared with
  the registered schedule row; for the two release-candidate campaigns the pinned wheel
  verified the manifest and replayed the decisions. All 15 matched; 0 delivery errors.
- **Recount B**, by a separate worker in two phases
  ([phase 1](live-2/evidence/recount-B/phase1/), [phase 2](live-2/evidence/recount-B/phase2/)).
  Phase 1 blindly graded all 4,784 receipts from the raw response bytes with its own code,
  written from the registered rule; its grades were fixed by SHA-256 `71cd6676…3e95de4d`
  before it saw any stored outcome. Phase 2 compared them with the snapshots (no difference),
  replayed all 142 round decisions with copies of the package environments the campaigns used
  (every hashed RECORD entry verified: 265 for 3.0.0, 273 for the candidate), and rejected four
  altered copies (one outcome changed, the margin changed, the final verdict changed, one
  release-candidate outcome changed) by a replay mismatch, a rule digest or a seal check.
- **Privacy scan** ([privacy_scan.py](live-2/privacy_scan.py), which also reads ZIP members and
  decoded request and response bodies) on a copy outside any home folder:
  [0 hits](live-2/evidence/privacy-scan.txt), after the archive change below.

## Deviations and disclosures

- **Receipt archives.** The initial scan reported 2 hits: byte runs inside two compressed
  receipt archives (Q4-NULL-01, Q9-FLOOR) matched the e-mail pattern. Every member of both
  archives scanned clean, so the two archives were rebuilt without compression (same members)
  and the scan rerun: 0 hits. Archive digests are in each `receipts.zip.sha256`.
- **Recount B, initial start.** The phase-1 worker refused to start outside a Git folder and
  was restarted with the flag that allows it; it had produced nothing.
- **Recount B packages.** As in Live-1, the replay used copies of the offline `uvx`
  environments the campaigns had built, verified against their RECORD hashes.
- **Replay code** was written after the runs; the registration fixed the definitions, not code.
- **Shortcut-0**, a separately registered count on these and earlier records, was pushed after
  all 15 campaigns had finished. Before that push the registrant had seen G-PLANTED's BLOCK at
  round 10 and its 15 · 12 totals in every round, Q9-FLOOR's BLOCK and last round number (5),
  the count of finished campaigns and the driver's exit code, and recount B's grader totals
  pooled over all campaigns including discovery (1,990 pass, 2,793 fail, 1 error of 4,784
  receipts). Q9-FLOOR's round totals, G-MIXED-CRIT's outcome and every Q4-specific outcome had
  not been inspected. See [RESULT-shortcut-0.md](RESULT-shortcut-0.md).

## What this study cannot show

One laptop, three small local models, one constructed task world. It gives no rate for other
agents or tasks and no detection rate for losses near the margin. The planted loss was built to
be detectable (three tasks failing every time). The critical task was chosen from Live-1's
results. Twelve replicates give a loose bound on the false-alarm rate (the descriptive upper
limit was 22.09% under the assumptions above), and the round-mode replays and the dependence
count are descriptive.
