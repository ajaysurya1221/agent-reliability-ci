# Result, study Live-3: released ARCI on Gemma 4 12B with a 5-point margin: BLOCK at round 11 for the 12.5-point loss that Live-1 left undecided, PASS at round 12 for an identical copy, PASS at round 19 for a 1.3-point loss

## Read this first

- The question: with margin 1/20 and alpha 1/20 fixed before any run, what does the **shipped**
  method, `arci check-change` from released `agent-reliability-ci==3.0.0` (run with
  `uvx --offline`), say about the same three Live-1 changes on Gemma 4 12B, and at which round?
- **MIXED (one false sentence of guidance): BLOCK at round 11 of 40, in 44 minutes.** Old 165 of
  176 task runs, new 143 of 176: an observed loss of 12.5 points. Live-1, under the default
  10-point margin, left the same change INCONCLUSIVE after 50 rounds and 3 h 25 min.
- **CONTROL (identical copy): PASS at round 12 of 30, in 60 minutes.** Old 179 of 192, new 180
  of 192. No false alarm. Live-1 reached PASS at round 6; the tighter margin doubled the rounds.
- **SUBTLE (smaller context window): PASS at round 19 of 60, in 91 minutes.** Old 285 of 304,
  new 281 of 304: an observed loss of 1.3 points, under the 5-point margin, so the loss was
  **tolerated**. The registration called INCONCLUSIVE at the cap the expected outcome.
- All three verdicts fall where the registration said they should. One model, 16 tasks, one
  margin: this is not a rate and not a claim about other agents.
- A smaller margin trades speed on large losses for more rounds on near-identical changes.
  Here: 11 rounds instead of an undecided 50 for the big loss, 12 rounds instead of 6 for the
  identical copy.
- Two separate recounts reproduced every grade and every verdict (details below).

## Registration

The harness and the registration were pushed in one commit, `bb3a3b3`, on `v3/live-3` before the
warm-up and the campaigns. [Registration](PREREGISTRATION-live-3.md) · [Harness](live-3/) ·
[Caps](live-3/caps.json) · [Planner output](live-3/plan-change.txt)

The harness is the Live-1 harness as registered at `31f2bf9`, with exactly five files changed
(`run-campaign.sh` passes `--margin 1/20`; `caps.json`; `tests/test_operations.py`; `README.md`
title and margin sentence; `expected.json`). The run copy matched the commit file for file, and
each campaign's recorded harness hashes matched `expected.json`
([hash check](live-3/evidence/hash-check.txt)). Each campaign recorded interpreter 3.14.7 and
Ollama 0.32.14 ([study log](live-3/evidence/study-log.jsonl)).

## Warm-up (unchanged driver, as registered)

| Slot | Model | Warm-up (base arm, 8 tasks) | Admission |
|---|---|---:|---|
| G | `gemma4:12b-mlx-ctx32k` | 8 of 8 (59 s) | admitted |
| Q9 | `qwen3.5:9b-nvfp4-ctx32k` | 0 of 8 | not admitted (not scheduled) |
| Q4 | `qwen3.5:4b-mlx-ctx32k` | 3 of 8 | not admitted (not scheduled) |

## Campaigns

All three ran released check-change 3.0.0 with margin 1/20 and alpha 1/20 and a look after every
complete round, one after another in the registered order, one Ollama request at a time, under
one 36,000-second clock. Discovery launches are not scored.

| Campaign | Verdict | Stopped at round (cap) | Launches | Wall time, 1 Dec (UTC) | Old passes | New passes | Errored pairs |
|---|---|---:|---:|---|---:|---:|---:|
| G-MIXED (base vs mixed) | **BLOCK**, exit 1 | 11 (40) | 23 | 14:21:48 to 15:05:37 | 165 of 176 | 143 of 176 | 0 |
| G-CONTROL (base vs base) | **PASS**, exit 0 | 12 (30) | 25 | 15:05:37 to 16:05:53 | 179 of 192 | 180 of 192 | 1 |
| G-SUBTLE (base vs subtle) | **PASS**, exit 0 | 19 (60) | 39 | 16:05:53 to 17:36:32 | 285 of 304 | 281 of 304 | 1 |

Local machine time: 3 h 15 min of the 10-hour clock.

### Planner projection against the outcome

| Campaign | Projection at margin 1/20 (from Live-1 rates) | Outcome |
|---|---|---|
| G-MIXED | P(BLOCK) 0.97 by 20 rounds; about 24 launches expected | BLOCK at round 11, 23 launches |
| G-CONTROL | P(PASS) 0.85 by 15 rounds, 0.98 by 20 | PASS at round 12 |
| G-SUBTLE | P(PASS) 0.14 by 20 rounds | PASS at round 19 |

G-SUBTLE beat its projection because the new side lost fewer runs than in Live-1: 4 of 304
(1.3 points) here, 5 of 176 (2.8 points) there. The projection used the Live-1 rates.

### Passes per round, old · new (out of 16)

G-MIXED: 15 · 13 in each of rounds 1 to 11.

G-CONTROL: 15 · 15 in every round except round 4, 14 · 15 (one old-side run reached the deadline).

G-SUBTLE:

| Round | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| old · new | 15 · 15 | 15 · 15 | 15 · 14 | 15 · 15 | 15 · 15 | 15 · 15 | 15 · 14 | 15 · 14 | 15 · 15 | 15 · 15 |

| Round | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 |
|---|---|---|---|---|---|---|---|---|---|
| old · new | 15 · 15 | 15 · 15 | 15 · 14 | 15 · 15 | 15 · 15 | 15 · 15 | 15 · 15 | 15 · 15 | 15 · 15 |

### Readings (as registered)

- **G-MIXED: BLOCK, the main question answered.** Under this rule ARCI gave evidence of a loss
  greater than 5 points. The loss is the same as in Live-1: tasks `live1-1010` and `live1-1015`
  passed in all 11 rounds on the old side and failed in all 11 on the new side (wrong answer
  text each time). Family split, old · new: `last` (the false sentence happens to be true)
  77 · 77; `not_last` 88 · 66. The other 14 tasks gave the same counts on both sides.
- **G-CONTROL: PASS, no false alarm.** `live1-1005` failed on both sides in every round, as in
  Live-1 and Note-0. The one errored pair was the old side of `live1-1016` in round 4 reaching
  the 180-second deadline.
- **G-SUBTLE: PASS, meaning the loss was tolerated under the 5-point margin.** The new side lost
  4 runs the old side passed (`live1-1012` three times, `live1-1007` once), each by using up the
  10-request budget without an answer, the same failure as in Live-1. The observed loss
  (1.3 points) is small and the verdict says only that the loss is below 5 points. This is
  **not** "no regression". The errored pair was the old side of `live1-1005` in round 9 reaching
  the deadline; that task failed on both sides in every other round.

### Next to Live-1 (separate studies, not pooled)

| Change | Live-1, margin 1/10 | Live-3, margin 1/20 |
|---|---|---|
| MIXED, about 12.5-point loss | INCONCLUSIVE after 50 rounds, 3 h 25 min | **BLOCK** at round 11, 44 min |
| CONTROL, identical copy | PASS at round 6, 29 min | PASS at round 12, 60 min |
| SUBTLE, small loss | PASS at round 11 (2.8-point loss) | PASS at round 19 (1.3-point loss) |

The exploratory replay of Live-1 data at margin 1/20 (disclosed in the registration) also gave
BLOCK at round 11 for MIXED. It chose the margin after seeing the data and is not counted here.

## Misses, stated plainly

- **None of the registered readings was missed.** MIXED gave BLOCK, CONTROL gave PASS, SUBTLE
  gave PASS (a registered, non-miss outcome).
- **The tighter margin costs rounds where nothing changed.** The identical copy needed 12 rounds
  (25 launches, 60 minutes) instead of Live-1's 6. A user who picks 1/20 pays that on every
  harmless change.
- **SUBTLE did not test what it was built to test.** It was designed as a 3 to 5 point loss.
  This time it lost 1.3 points, so Live-3 says nothing about how a 5-point margin treats a loss
  of 3 to 5 points.
- **Still one model.** Q9 and Q4 again failed warm-up admission (0 and 3 of 8) and were not
  scheduled, as registered.

## Recounts

- **A** (`recount.py`). One receipt per snapshot row of every evaluated round and side, request
  hashes, the per-arm delivery check rebuilt from the stored request bytes, and a regrade from
  the stored response bytes all agreed. Scored rows: G-MIXED 352, G-CONTROL 384, G-SUBTLE 608,
  plus 16 discovery rows each. No mismatch, no delivery error.
  [G-MIXED](live-3/evidence/campaigns/G-MIXED/recountA.txt) ·
  [G-CONTROL](live-3/evidence/campaigns/G-CONTROL/recountA.txt) ·
  [G-SUBTLE](live-3/evidence/campaigns/G-SUBTLE/recountA.txt)
- **B, phase 1 (grade-blind).** A separate worker graded 1,392 grade-blind receipts
  (`blind_extract.py` output, every stored grade and terminal summary removed) from the raw
  response bytes with its own code, under the registered answer rule, and recorded the digest of
  its grades before it saw any stored grade or verdict: SHA-256
  `0bfa606ccecb881aacfda23713a64a51a48f35ad418348dd1ec4c06121f6b637`. Totals, pass · fail ·
  error: G-MIXED 323 · 45 · 0, G-CONTROL 374 · 25 · 1, G-SUBTLE 581 · 42 · 1.
- **B, phase 2.** All 1,392 blind grades equalled the snapshot rows, key by key (campaign,
  round, side, task), with no missing, extra or duplicate key. Released ARCI 3.0.0 (RECORD: 91
  hashed files, no mismatch), run on every prefix with `--previous`, reproduced all 42 round
  decisions (11 + 12 + 19): verdicts, exit statuses, counts, rule digests, input hashes and the
  seal chain. The only raw differences were the input path strings and the seals that cover
  them; substituting the stored paths reproduced every stored decision exactly. On copies of
  G-CONTROL, a changed outcome in a snapshot, the margin changed back to 1/10 in the rule, and a
  final verdict changed from PASS to BLOCK were each rejected by released ARCI (exit 3: "round 1
  differs from the previous decision", "the previous decision was made under another rule",
  "seal invalid"). I also replayed G-MIXED's 11 rounds myself with the same launcher: BLOCK, exit 1.
  [Recount B report](live-3/evidence/recount-B/phase2/recount-B.md)

## Deviations

- **First launch stopped before any task.** At 14:18:47 UTC the run's preflight found no Ollama
  server answering ("environment differs from the registration; stop", warm-up exit 3), so no
  warm-up task and no campaign ran. I started the server (`ollama serve`, default settings,
  same 0.32.14 install), confirmed the preflight passed, moved that attempt aside and relaunched
  the same script at 14:19:24. The record is in
  [attempt-1-no-server](live-3/evidence/attempt-1-no-server/).
- **Other work on the machine.** A read-only Codex scout (web search, `git clone`, no model, no
  Ollama contact) ran during the campaigns for a later study. The next study's build worker
  started only after the last campaign ended.
- **Recount B, phase 2, ran twice.** The first pass verified grades and the stored decision chain
  statically but did not run released `arci verdict`, because the copied ARCI environment's
  interpreter link points into a home folder, which the brief forbids. The second pass used the
  same launcher as Live-1 recount B (the unchanged console script run by
  `/opt/homebrew/bin/python3.14 -IBS` with the copied packages). The first pass's report is kept
  in the evidence.
- **Privacy scan, one false hit.** The first zip of the G-CONTROL receipts held a seven-byte run
  shaped like an e-mail address inside the deflated data of one member; the unzipped receipts scanned
  clean. That zip was rebuilt at deflate level 5 and the whole evidence folder then scanned
  clean. The published `receipts.zip.sha256` is for the rebuilt zip.

## Evidence

[live-3/evidence/](live-3/evidence/) (9 MB): campaign directories with every snapshot, sealed
decision and `verdict.txt`; receipts with exact request and response bytes, zipped per campaign
with a SHA-256 beside each zip; warm-up receipts; environment records; the study log, hash check
and the stopped first attempt; recount A per campaign; recount B's code, grades, replays and
report. The privacy scan (`privacy_scan.py`, which also reads zip members and decoded request and
response bodies) ran on a copy of everything committed here (this page included), outside any home folder,
and found no home path and no e-mail address; a planted home path in a test file was found, so
the scan was live.

## What this does not show

- Anything beyond this setup: one model, one small harness, 16 tasks, one margin, three changes.
- How a 5-point margin treats a 3 to 5 point loss: SUBTLE lost only 1.3 points.
- Anything about other models, hosted models, other harnesses or real products.
- How large a loss is from a verdict: PASS and BLOCK are decisions about the margin, not sizes.
