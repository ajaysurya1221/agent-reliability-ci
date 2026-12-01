# Result, study Live-2: all four registered expectations met: the planted loss BLOCKED at the forecast round 10, the floor BLOCKED two equally bad versions at round 5, the critical task BLOCKED at round 13, and 12 identical copies of a variable model gave no BLOCK (2 PASS, 10 INCONCLUSIVE); the dependence count flagged none of 33 campaigns

## Read this first

- **E1, a planted moderate loss, released 3.0.0, Gemma 4 12B: BLOCK at round 10, as forecast.**
  The new version dropped the working note on three tasks. Old 150 of 160, new 120 of 160: an
  observed loss of 18.75 points (registered range 15 to 25). The three planted tasks lost in
  all 30 of their pairs; the other thirteen had no loss and no win.
- **E2, two equally bad versions, 3.5.0 release candidate with `--floor 4/5 --cluster round`,
  Qwen 3.5 9B: BLOCK at round 5, as forecast, by the floor.** Both sides passed 1 of 80. The
  main comparison could not object (the versions are equal); the floor did. Released 3.0.0's
  default rule, replayed on the same five rounds, was still undecided.
- **E3, a named critical task, release candidate with `--critical live1-1010`, Gemma 4 12B:
  BLOCK at round 13, as forecast, by the critical-task gate.** The change is Live-1's "mixed"
  guidance, which the default rule left INCONCLUSIVE after 50 rounds in Live-1. `live1-1010`
  lost in all 13 rounds. It was named critical **because** Live-1 showed it losing, so this
  tests the gate on fresh runs, not how to choose critical tasks.
- **E4, 12 identical copies of Qwen 3.5 4B (a model whose score moves run to run), released
  3.0.0, cap 10 rounds: no BLOCK in 12.** 2 PASS (rounds 10 and 4) and 10 INCONCLUSIVE at the
  cap. The one-sided 95% upper limit on the false-BLOCK rate from 0 of 12 is 22.09%: twelve
  replicates bound it only loosely.
- **Dependence count (33 real campaigns, registered before any run): none flagged** for
  within-round dependence, under all three error treatments. With about 10 rounds per
  campaign this count can only see strong shared shocks; it is not evidence that rounds are
  independent in general.
- Both recounts reproduced every grade (4,784 receipts), all 142 round decisions and all 15
  verdicts; every altered copy was rejected. No delivery error. Release-candidate results are
  labelled as such: it is a candidate built from commit `a348bcf`, not a release.

## Registration

Registration and harness pushed at 05:30:10 UTC on 1 December 2026 (commit `fc7625c`), before
any campaign; [push receipt](live-2/push-receipts.txt). The first campaign started at 05:30:32.
[Registration](PREREGISTRATION-live-2.md) · [Harness](live-2/) · [Caps](live-2/caps.json) ·
[Calibration](live-2/calibration/). The recount and analysis code are byte-identical to the
registered versions (checked against the run copy after the runs).

## Campaigns

One 10-hour clock, one Ollama request at a time, in the registered order. All 15 finished; none
was interrupted, void or unstarted. Machine time: 6 h 51 min.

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

Discovery launches are not scored. Pass counts by round and by task for every campaign:
[pass-counts.md](live-2/evidence/pass-counts.md). G-MIXED-CRIT's errored pair is excluded from
both sides in the rule; the totals above count it as a fail on the side that errored.

## Expectations (registered) and outcome

| | Registered expectation | Outcome | |
|---|---|---|---|
| E1 | G-PLANTED: BLOCK, observed loss 15 to 25 points; BLOCK at round 10 if every round is 15 · 12 with no win | BLOCK at round 10; 18.75 points; every round 15 · 12; 30 losses on the three planted tasks, none elsewhere | **met** |
| E2 | Q9-FLOOR: BLOCK naming a floor crossing; round 5 if the new side passes nothing | BLOCK at round 5, floor crossed (each side passed 1 of 80: old in round 1, new in round 4) | **met** |
| E3 | G-MIXED-CRIT: BLOCK naming a critical crossing for `live1-1010`; round 13 if it loses every round | BLOCK at round 13, critical crossed; `live1-1010` 13 of 13 old, 0 of 13 new; 1 errored pair (limit 4) | **met** |
| E4 | Q4-NULL: no BLOCK in 12; most INCONCLUSIVE at the cap; P(PASS by round 10) about 0.26 to 0.34 each | 0 BLOCK, 2 PASS, 10 INCONCLUSIVE; 12 of 12 with a final verdict (assessable) | **met** |

E4's PASS forecast assumed pass rates of 1/4 or 3/16; Q4 passed about 35% of its runs
(1,263 of 3,648 task runs across both sides, 34.6%). Two PASS in 12 is within what the forecast allows. G-MIXED-CRIT's
loss on its other tasks: it lost 26 pairs in all (13 on `live1-1010`, 13 on `live1-1015`,
which also lost in every Live-1 round) and won none; observed loss 12.56 points.

## Dependence count (registered before any run)

Run once over the pinned 33-campaign roster with one seeded generator
([dispositions](live-2/evidence/depcount/dispositions.json) all `counted`;
[output](live-2/evidence/depcount/depcount.md), [JSON](live-2/evidence/depcount/depcount.json)):
4,562 pairs from Live-1 (4 campaigns), Live-2 (15) and Size-0 (14).

- **Flags: 0 of 33** in the main analysis (complete cases) and in both sensitivities (every
  errored pair as a loss, then as a win). The variance ratio R is undefined for 7 campaigns in
  the main analysis (4 in the sensitivities), almost all Gemma campaigns whose outcomes are the
  same every round.
- **The variable models:** on the 12 Q4 copies R ran from 0.20 to 1.73 (permutation 0.975
  quantiles about 2.0 to 3.0; smallest p 0.068); on Size-0's runs from 0.36 to 1.80. No sign of
  a round-wide shared shock at this resolution.
- **Errors, by side:** 5 errored pairs in all, all on Gemma: G-CONTROL 1 (old), G-SUBTLE 1
  (old), G-MIXED 2 (one old, one new), G-MIXED-CRIT 1 (old). None on Q4, Q9 or Size-0.
- **What it can and cannot say:** ten rounds give a permutation test little power, stopping
  depended on outcomes, and 33 campaigns were examined. "No flag" means no strong shared shock
  inside a round on one quiet laptop with a local server; it says nothing about hosted APIs,
  rate limits or flaky tools, which is where Bench-1 showed the default rule breaking.

## Replays (registered as descriptive, no error control claimed)

The release candidate's round mode (`--cluster round`, cap 80, its default error tolerance,
each campaign's own floor or critical option) on every Live-1 and Live-2 campaign, and released
3.0.0's default rule on Q9-FLOOR. Code written after the runs to the registered definitions:
[replay.py](live-2/replay/replay.py) (11 synthetic tests); [table](live-2/replay/out/replays.md).
All 237 replayed decisions passed seal and predecessor checks.

- **Round mode decided only where a floor or critical task was set:** Q9-FLOOR (floor BLOCK at
  round 5) and G-MIXED-CRIT (critical BLOCK at round 13), as in the campaigns.
- **Everywhere else round mode was still undecided when the recorded rounds ended**,
  including G-PLANTED, which the default rule blocked at round 10 (round mode's BLOCK evidence
  was 1.35 of the 40 needed). This is the cost Bench-1 measured: counting per round protects
  against shocks shared inside a round and needs far more rounds to decide.
- **Released 3.0.0 on Q9-FLOOR's five rounds: undecided through round 5.** The registration
  expected a PASS "as a tie at zero"; five rounds of two equally bad versions were not enough
  for it, so this replay neither confirms nor contradicts that expectation.

## Recounts

- **Recount A** ([recount.py](live-2/recount.py), each campaign's `recountA.txt`): every
  receipt of every launch audited (discovery included), grades recomputed from the stored
  responses, delivery checks from the stored request bytes, the command and complete rule
  compared with the registered schedule row; for release-candidate campaigns the pinned wheel
  verified the manifest and replayed decisions. All 15 matched; 0 delivery errors.
- **Recount B**, by a separate worker in two phases
  ([phase 1](live-2/evidence/recount-B/phase1/), [phase 2](live-2/evidence/recount-B/phase2/)):
  first a blind grade of all 4,784 receipts from the raw response bytes, written from the
  registered rule (grades fixed by SHA-256 `71cd6676…3e95de4d` before the worker saw any stored
  outcome); then a comparison with the snapshots (no difference), a replay of all 142 round
  decisions with copies of the exact package environments the campaigns used (every hashed
  RECORD entry verified: 265 for 3.0.0, 273 for the candidate), and four altered copies (one
  outcome changed, the margin changed, the final verdict changed, one release-candidate outcome
  changed), each rejected by a replay mismatch, a rule digest or a seal check.
- **Privacy scan** ([privacy_scan.py](live-2/privacy_scan.py), which also reads ZIP members and
  decoded request and response bodies) on a copy outside any home folder:
  [0 hits](live-2/evidence/privacy-scan.txt) after one change described below.

## Deviations

- **Receipt archives.** The first scan reported 2 hits: random byte runs inside two compressed
  receipt archives (Q4-NULL-01, Q9-FLOOR) happened to match the e-mail pattern. Every member of
  both archives scanned clean, so the two archives were rebuilt without compression (same
  members) and the scan rerun: 0 hits. Archive digests are in each `receipts.zip.sha256`.
- **Recount B, first start.** The phase-1 worker refused to start outside a Git folder and was
  restarted with the flag that allows it; it had produced nothing.
- **Recount B packages.** As in Live-1, the replay used copies of the offline `uvx`
  environments the campaigns had built, verified against their RECORD hashes.
- **Replay code** was written after the runs, to the replay definitions fixed in the
  registration; the registration did not pin replay code.
- **Shortcut-0**, a separately registered count on these and earlier records, was registered
  after these runs finished but before their outcomes were read; see
  [RESULT-shortcut-0.md](RESULT-shortcut-0.md) for what was seen before its push.

## What this study cannot show

One laptop, three small local models, one constructed task world. It gives no rate for other
agents or tasks and no detection rate for losses near the margin. The planted loss was built to
be detectable (three tasks failing every time). The critical task was chosen from Live-1's
results. Twelve replicates bound a false-alarm rate only loosely (upper limit 22.09%), and the
round-mode replays and the dependence count are descriptive.
