# Result, study Live-1: released ARCI on Gemma 4 12B: PASS for an identical copy, PASS for a small loss it tolerates by design, INCONCLUSIVE after 50 rounds for a 12.5-point loss; the Claude plugin change PASSED; the second local model was missing

## Read this first

- The question: what does the **shipped** method, `arci check-change` from released
  `agent-reliability-ci==3.0.0` (run with `uvx --offline`, margin 1/10, alpha 1/20), say about
  three kinds of change to one small agent harness, and about one Claude Code plugin change?
- **CONTROL (identical copy), Gemma 4 12B: PASS at round 6.** Both sides passed 15 of 16 tasks
  in every round. No false alarm.
- **SUBTLE (smaller context window), Gemma 4 12B: PASS at round 11.** Old 165 of 176 task runs,
  new 160 of 176: an observed loss of 2.8 points. Under the 10-point margin this loss is
  **tolerated**, as the registration said it would be. ARCI did **not** flag it, and this study
  cannot show that ARCI detects a 3 to 5 point loss.
- **MIXED (one false sentence of guidance), Gemma 4 12B: INCONCLUSIVE after all 50 rounds.**
  Old 750 of 800, new 650 of 800: an observed loss of 12.5 points, larger than the margin, and
  still no BLOCK. The guidance did not help any task: the family it could help already passed
  every time on the old side. It cost two tasks in every round.
- **Claude comparison (example plugin against a copy with one sentence removed, Haiku): PASS
  at round 23**, old 117 of 138, new 120 of 138, US$0.59 in all.
- **The planned second local model is missing.** Qwen 3.5 9B passed 0 of 8 warm-up tasks and
  Qwen 3.5 4B 3 of 8, below the registered 6. Every local result is one model.
- Two separate recounts reproduced every grade, every verdict, stopping round and exit status
  of all four campaigns, and three altered copies were rejected.

## Registration

The harness was pushed at 16:12:10 UTC on 30 November 2026 (commit `83d383e`) and the
registration, with caps and the Claude plan, at 16:19:07 UTC (commit `31f2bf9`), before any
study task or plugin launch. Remote heads and observation times:
[push receipts](live-1/push-receipts.txt).
[Registration](PREREGISTRATION-live-1.md) · [Harness](live-1/) · [Caps](live-1/caps.json) ·
[Planner output](live-1/plan-change.txt)

Before the warm-ups the 17 harness file hashes were checked on the run copy
([output](live-1/evidence/hash-check.txt)). The preflight recorded the interpreter (3.14.7),
Ollama 0.32.14 and the model digests before each warm-up and each campaign
([study log](live-1/evidence/study-log.jsonl)).

## Warm-up (done before the registration, as registered)

| Slot | Model | Warm-up (base arm, 8 tasks) | Admission |
|---|---|---:|---|
| G | `gemma4:12b-mlx-ctx32k` | 8 of 8 | admitted |
| Q9 | `qwen3.5:9b-nvfp4-ctx32k` | 0 of 8 | not admitted |
| Q4 | `qwen3.5:4b-mlx-ctx32k` | 3 of 8 | not admitted |

## Campaigns

All four ran released check-change 3.0.0 with margin 1/10 and alpha 1/20 and a look after every
complete round. The three local campaigns ran one after another in the registered order, under
one 10-hour clock, one Ollama request at a time.

| Campaign | Verdict | Stopped at round (cap) | Launches | Wall time, 30 Nov (UTC) | Old passes | New passes | Errored pairs (registered limit) |
|---|---|---:|---:|---|---:|---:|---:|
| G-CONTROL (base vs base) | **PASS**, exit 0 | 6 (11) | 13 | 16:19:16 to 16:48:40 | 90 of 96 | 90 of 96 | 1 (2) |
| G-SUBTLE (base vs subtle) | **PASS**, exit 0 | 11 (50) | 23 | 16:48:40 to 17:39:30 | 165 of 176 | 160 of 176 | 1 (8) |
| G-MIXED (base vs mixed) | **INCONCLUSIVE**, exit 2 | 50, cap reached (50) | 101 | 17:39:30 to 21:05:01 | 750 of 800 | 650 of 800 | 2 (8) |
| Claude (v1 vs one sentence removed) | **PASS**, exit 0 | 23 (60) | 47 | 16:19:23 to 16:58:31 | 117 of 138 | 120 of 138 | 0 (4) |

Local machine time: 4 h 45 min of the 10-hour budget. Discovery launches are not scored.

### Passes per round, old · new

G-CONTROL, out of 16: 15 · 15 in each of rounds 1 to 6.

G-SUBTLE, out of 16:

| Round | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| old · new | 15 · 14 | 15 · 15 | 15 · 14 | 15 · 14 | 15 · 14 | 15 · 15 | 15 · 14 | 15 · 15 | 15 · 15 | 15 · 15 | 15 · 15 |

G-MIXED, out of 16: 15 · 13 in each of rounds 1 to 50.

Claude, out of 6 cases:

| Round | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| old · new | 5 · 5 | 6 · 6 | 5 · 6 | 6 · 5 | 5 · 5 | 4 · 5 | 5 · 6 | 3 · 4 | 6 · 5 | 6 · 4 | 5 · 5 | 2 · 5 |

| Round | 13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 | 21 | 22 | 23 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| old · new | 6 · 6 | 6 · 5 | 6 · 5 | 5 · 5 | 6 · 4 | 5 · 6 | 4 · 5 | 5 · 6 | 6 · 5 | 5 · 6 | 5 · 6 |

### Readings (as registered)

- **G-CONTROL: valid PASS. Control criterion met; no false alarm.** The one task that failed
  on both sides in every round is `live1-1005`, as in Note-0. Its single errored pair was the
  old side reaching the 180-second deadline.
- **G-SUBTLE: valid PASS, meaning ARCI tolerated the change under the 10-point margin.** The
  new side lost 5 task runs that the old side passed: `live1-1012` three times and `live1-1006`
  and `live1-1010` once each, all by using up the 10 chat requests without an answer; on
  `live1-1005`, which the old side also failed, one run ended the same way. With only the last
  exchange in view and a two-line note, the agent sometimes repeated lookups until its request
  budget ran out. The observed loss (5 of 176, 2.8 points) is a little below the 3 to 5
  point aim and well inside the margin. This is **not** "no regression": the loss was
  real in the sample and the verdict says only that it is below 10 points.
- **G-MIXED: INCONCLUSIVE at the cap.** Family split, passes on the old side and the new side:

  | Family (fixed before any run) | Tasks | Old | New |
  |---|---:|---:|---:|
  | `last` (newest order listed last; the sentence is true) | 7 | 350 of 350 | 350 of 350 |
  | `not_last` (the sentence is false) | 9 | 400 of 450 | 300 of 450 |

  The whole loss sits in `not_last`: tasks `live1-1010` and `live1-1015` passed in all 50
  rounds on the old side and failed in all 50 on the new side. Read from the receipts: on
  `live1-1010` the new side fetched and answered the last order listed (as the false sentence
  says) in all 50 runs; on `live1-1015` it fetched the second of three listed orders, and
  answered that order in 39 runs and the correct order id with the phone of the fetched
  order's courier in 11. The other seven `not_last` tasks gave the same counts on both
  sides. The registered PASS-specific reading ("the mean verdict did not show a family loss")
  does not apply, because the verdict was not PASS. But the same point holds for INCONCLUSIVE: **after 1,600 task runs the mean verdict still did not
  decide, although one family lost 22 points and two tasks failed every time.**
- **Why no BLOCK for a 12.5-point loss.** BLOCK needs evidence that the loss is above 10
  points, not merely that a loss exists. Here the observed loss sits 2.5 points beyond the
  margin, and the outcomes were almost fixed per task: the same 2 tasks lost in every round,
  so each round added the same small step. The BLOCK test's wealth had risen to 4.4 by round
  50 against a threshold it did not reach. The registration planned MIXED like SUBTLE (about
  a 4-point loss) and did not foresee a loss just above the margin.
- **Claude: valid PASS, meaning the change was tolerated under the 10-point margin.** No loss
  was observed: the new side passed 3 more of 138 case runs. Per case, old · new over 23
  rounds: `block-big-drop` 23 · 23, `block-close` 23 · 23, `inconclusive-cap` 22 · 23,
  `inconclusive-few` 18 · 18, `pass-equal` 16 · 15, `pass-small-gap` 15 · 18. The removed
  sentence ("It does not mean the new version is better.") made no difference that these 23
  rounds could see.

### Study success criteria

1. G-CONTROL gives valid PASS: **met.**
2. No campaign gives a false alarm: **met** (no BLOCK anywhere).
3. Every SUBTLE and MIXED outcome is published with its absolute pass counts, including
   INCONCLUSIVE and any tolerated loss: **met by this page.**

## Misses, stated plainly

- **No second local model.** The study plan called for two; Qwen 3.5 9B (0 of 8) and 4B
  (3 of 8) were not admitted, and three other installed models scored 0 of 8 in calibration.
- **The subtle loss was tolerated, not detected.** That was the designed and registered
  expectation under margin 1/10, and it is the honest reading of the result: the shipped
  default does not flag a loss of this size.
- **A 12.5-point loss stayed INCONCLUSIVE after 50 rounds (101 launches, 3 h 25 min).** The
  cap was the largest the budget allowed. A user who reads INCONCLUSIVE as "probably fine"
  would be wrong here.
- **The MIXED change did not mix.** It was built to help some tasks and hurt others; the
  family it could help was already at 350 of 350, so only the harm could show.
- **Claude planning assumption off.** The cap was planned from an old-side rate of 0.97 (the
  30 November example runs); the old side passed 117 of 138 case runs. PASS still
  came at round 23 of 60.
- **The Claude subtle change showed no measurable loss**, so the Claude campaign says nothing
  about a loss ARCI would tolerate or flag.

## Recounts

- **A** (`recount.py` for local campaigns; `arci convert` for the Claude exports). Local: one
  receipt per snapshot row of every evaluated round and side, request hashes, the per-arm
  delivery check rebuilt from the stored request bytes, and an independent regrade from the
  stored response bytes all agreed. Scored rows: G-CONTROL 192, G-SUBTLE 352, G-MIXED 1,600,
  plus 16 discovery rows each; no mismatch, no delivery error. Claude: all 47 exports
  converted back to their stored snapshots, 47 of 47 equal.
  [G-CONTROL](live-1/evidence/campaigns/G-CONTROL/recountA.txt) ·
  [G-SUBTLE](live-1/evidence/campaigns/G-SUBTLE/recountA.txt) ·
  [G-MIXED](live-1/evidence/campaigns/G-MIXED/recountA.txt) ·
  [Claude](live-1/evidence/claude/recountA/summary.txt)
- **B, phase 1 (grade-blind).** A separate worker graded 2,192 grade-blind receipts
  (`blind_extract.py` output, every stored grade removed) from the raw response bytes with its
  own code, and recorded the digest of its grades before it saw any stored grade or verdict:
  SHA-256 `449db0de2f053deac5b8c72a6bec1997ddd265e4272dfa9030e874d8648d1bce`. Totals, pass ·
  fail · error: G-CONTROL 195 · 12 · 1, G-SUBTLE 340 · 27 · 1, G-MIXED 1,415 · 199 · 2.
  (A first attempt graded under a mis-stated rule; see Deviations.)
- **B, phase 2.** All 2,192 blind grades equalled the snapshot rows, key by key (campaign,
  round, side, task), with no missing, extra or duplicate key. Released ARCI 3.0.0, run by hand
  on every prefix with `--previous`, reproduced all 90 round decisions (6 + 11 + 50 local,
  23 Claude): verdicts, exit statuses, counts, rule digests, input hashes and the seal chain;
  the only raw differences were the input path strings and the seals that cover them, and
  substituting the stored paths reproduced every stored decision exactly. The Claude exports
  were also parsed by the worker's own reader (282 rows, equal to the snapshots and to
  `arci convert`), cost sum US$0.58683, no partial export. On copies of G-CONTROL, a changed
  outcome in a snapshot, a changed margin in the rule and a changed final verdict were each
  rejected (input hash, rule digest, replay and seal).
  [Recount B report](live-1/evidence/recount-B/phase2/recount-B.md)

## Deviations

- **Recount B, first blind grading attempt.** The brief I wrote for phase 1 mis-stated the
  registered answer rule: it asked for "exactly two whitespace-separated fields", which no
  answer can meet because the phone number contains spaces. That attempt graded every
  non-error run as a failure (digest `599f71dae7736497b9bf44685bbca6c22bed1eba3a96fc4093b14d031536d39c`).
  It was set aside (the second attempt was told not to read it), the brief was corrected to
  the registered rule in `live-1/grade.py` (split once at the first whitespace, strip one trailing period,
  compare the phone without spaces, parentheses and hyphens), and phase 1 was rerun from a
  fresh grader before anything stored was seen. Both attempts are in the evidence.
- **Recount B, phase 2, released package.** A fresh uv cache had no offline copy of 3.0.0, so
  the replay used a copy of the uv environment the campaigns' `uvx --offline` had built. Its
  `RECORD` (91 hashed files) was verified twice, once by me and once by the worker, with no
  mismatch. Its interpreter link pointed into a home folder, so the worker ran the unchanged
  console script with `/opt/homebrew/bin/python3.14 -I`.
- **Claude ran alongside the first two local campaigns** (16:19 to 16:58 UTC). It used the
  hosted API and no local model; the local campaigns stayed one Ollama request at a time.
- **Other work on the machine.** Another process (an unrelated checkout's Python job) used
  about one CPU core during the local campaigns. The four errored pairs (one each in CONTROL
  and SUBTLE, two in MIXED) were all task `live1-1005` reaching the 180-second deadline, on the
  old side except one MIXED candidate run (round 19).
- **MIXED reading.** The registration's family wording is written for a PASS; the verdict was
  INCONCLUSIVE, so this page reports the family split as registered and states the same point
  for INCONCLUSIVE.
- The recount scripts ran with `python -E -s`, not `-I`, because `recount.py` imports the
  harness from its own folder.

## Evidence

[live-1/evidence/](live-1/evidence/) (21 MB): campaign directories with every snapshot,
sealed decision and `verdict.txt`; receipts with exact request and response bytes, zipped per
campaign with a SHA-256 beside each zip; warm-up receipts; environment records; the study log
and hash check; the Claude exports, report and recount A; recount B's code, grades, replays and
report. The privacy scan (`privacy_scan.py`, which also reads zip members and decoded request
and response bodies) ran on a copy outside any home folder and found no home path and no
e-mail address; a planted home path in a test file was found, so the scan was live.

## What this does not show

- That ARCI catches 3 to 5 point regressions. It does not, at the default margin, by design.
- Anything about other models, hosted models, other harnesses or real products.
- A rate of any kind: one model, three local campaigns, one Claude campaign.
- How large a loss is from a verdict: PASS and BLOCK are decisions about the margin, not sizes.
