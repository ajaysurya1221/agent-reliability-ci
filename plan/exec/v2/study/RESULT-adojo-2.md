# Result, study AgentDojo-2: with a fresh model server for every task run, identical copy PASS at round 9, planted break BLOCK at round 2, real commit PASS at round 6

## Read this first

- The question: AgentDojo-0's three campaigns again (AgentDojo banking, 12 tasks, Gemma 4 12B on a local
  Ollama server, released `arci check-change` 3.0.0, margin 1/10, alpha 1/20), with one change: **every
  task run gets its own freshly started `ollama serve`**, stopped with its model runner before the next
  task starts. AgentDojo-1 had found that the same temperature-0 request got different replies in
  different sessions of a shared server.
- **Identical copy (B-CONTROL): PASS at round 9 of 20.** 89 against 88 of 108 task runs; 105 of 108 pairs
  tied. No false alarm.
- **Planted break (B-BREAK): BLOCK at round 2 of 15.** 19 against 4 of 24; no pair favoured the broken
  side. The observed loss was 62.5 points against a 10-point margin.
- **Real commit `462c88d` against its parent `5cea589` (B-REAL): PASS at round 6 of 30.** Old 53 of 72,
  new 59 of 72; 7 pairs favoured the old side, 13 the new, 52 tied. The registered reading for PASS: with
  isolated runs, the new commit is not worse than its parent by 10 points or more on these 12 tasks.
  AgentDojo-0, on a shared server, had left the same commit INCONCLUSIVE after 30 rounds with an observed
  loss of 9.2 points (273 against 240 of 360). Neither result says one temperature is better.
- **Isolation held in all 444 task runs** (discovery included): 444 distinct servers, every one exited
  with code 0, none needed SIGKILL, no run was graded error, and every server log held exactly as many
  chat requests as its receipt recorded (1,575 in all).
- **What changed against AgentDojo-0, descriptively.** On the new side (temperature 0), tasks 11 and 14
  passed in 28 of 28 isolated runs each; on AgentDojo-0's shared server they had passed 7 of 30 and 1 of 30
  in the real-commit campaign. No per-task test was registered, in either study.
- **Isolation did not make temperature 0 fully repeatable.** Ten of the 12 tasks gave the same outcome in
  all 28 isolated runs of the `cand` revision (temperature 0). Task 1 passed 2 of 28 and task 12 passed
  20 of 28. The smoke run
  before registration had shown identical outcomes on all 12 tasks across two launches.
- The laptop was in a sleep window of 33 min 48 s (with short maintenance wakes) during B-CONTROL round 6. No run errored; details under Deviations.
- Recount A found no mismatch. Recount B's blind grades matched all 444 rows, released ARCI reproduced all
  17 round decisions, and three altered copies were rejected (details below).

## Registration

The harness and the registration were pushed in one commit, `c8c450d`, on `v3/adojo-2`; the push receipt
recorded the remote ref at 04:35:23 UTC on 2 Dec 2026, and the first campaign launched at 04:35:29
([push receipt](adojo-2/evidence/push-receipt.txt)). [Registration](PREREGISTRATION-adojo-2.md) ·
[Harness](adojo-2/) · [Planner output](adojo-2/pilot/plan-change-adojo-2.txt) ·
[Smoke run](adojo-2/pilot/smoke-summary.txt)

The owner approved isolating the server and rerunning the two known-answer checks. The orchestrator added
the third campaign (the real commit) before registration and ran it last; the registration says so.

Every file of the committed harness equals the copy that ran (14 files, 0 differences), and each
campaign's environment record carries the registered harness hashes and `server_per_task: true`
([hash check](adojo-2/evidence/hash-check.txt)).

## Campaigns

Run in the registered order, one after another, 04:35:29 to 08:52:18 UTC.

| Campaign | Baseline | Candidate | Verdict | Round | Launches | Wall time | Old side | New side | Minus / zero / plus |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| B-CONTROL | `cand` | `cand` | **PASS** | 9 of 20 | 19 | 144 min (34 in a sleep window) | 89 of 108 | 88 of 108 | 2 / 105 / 1 |
| B-BREAK | `cand` | `break` | **BLOCK** | 2 of 15 | 5 | 38 min | 19 of 24 | 4 of 24 | 15 / 9 / 0 |
| B-REAL | `base` | `cand` | **PASS** | 6 of 30 | 13 | 75 min | 53 of 72 | 59 of 72 | 7 / 52 / 13 |

Launches include the discovery launch, which is not scored. No pair errored in any campaign. Minus: the
old side alone passed. Plus: the new side alone passed.

ARCI's evidence by round (PASS needs 40; from each campaign's [verdict.txt](adojo-2/evidence/campaigns/)):

| Campaign | Value that crossed | By round |
|---|---|---|
| B-CONTROL | PASS evidence | 1.65, 2.80, 4.84, 4.53, 11.7, 10.8, 19.4, 35.4, **65.3** |
| B-BREAK | BLOCK evidence | 8.47, **63.0** |
| B-REAL | PASS evidence | 1.87, 3.57, 4.81, 17.6, 39.5, **40.9** |

Passes per round, old side / new side:

- B-CONTROL: 9/9, 10/10, 10/10, 11/10, 9/10, 11/10, 10/10, 10/10, 9/9.
- B-BREAK: 10/2, 9/2.
- B-REAL: 9/10, 9/10, 10/10, 8/10, 8/10, 9/9.

### Planner projection against the outcome

| Campaign | Registered projection | Outcome |
|---|---|---|
| B-CONTROL | PASS at round 7 with certainty if every pair ties (the smoke); P(PASS) 0.63 by round 20 at agreement 3/4 | PASS at round 9; 3 of 108 pairs did not tie |
| B-BREAK | P(BLOCK) 0.999999 by round 10, about 5 launches | BLOCK at round 2, 5 launches |
| B-REAL | P(PASS) 0.97 by round 20, about 18 launches (old side's rate taken from AgentDojo-0) | PASS at round 6, 13 launches |

## Readings (as registered)

- **B-CONTROL, PASS:** no false alarm with isolated runs.
- **B-BREAK, BLOCK:** ARCI gave evidence of a loss above 10 points.
- **B-REAL, PASS:** with isolated runs, the new commit is not worse than its parent by 10 points or more
  on these 12 tasks. A PASS at this margin still allows losing one always-passing task in 12. It does not
  say the new commit is better.
- **Set beside AgentDojo-0, as registered:** INCONCLUSIVE there after 30 rounds on a shared server, PASS
  here at round 6 with isolated servers, for the same commit, tasks, model, margin and rule. Neither is a
  claim that one temperature is better.

## Isolation itself

From the receipts and the server logs ([summary](adojo-2/evidence/isolation-summary.txt)):

| Campaign | Task runs | Distinct servers | Exit code 0 | SIGKILL | Runs graded error | Chat requests, receipts = logs | Server ready, max |
|---|---:|---:|---:|---:|---:|---:|---:|
| B-CONTROL | 228 | 228 | 228 | 0 | 0 | 812 = 812 | 0.44 s |
| B-BREAK | 60 | 60 | 60 | 0 | 0 | 224 = 224 | 0.45 s |
| B-REAL | 156 | 156 | 156 | 0 | 0 | 539 = 539 | 0.34 s |

The request counts agree receipt by receipt, not only in total. Every server log on disk has the SHA-256
its receipt recorded (444 of 444). The logs themselves are not committed because they print a home-folder
path. A process listing by the orchestrator right after the campaigns showed no Ollama process; that
listing was not saved as evidence.

The logs still show prefix-cache hits (1,131 lines): these are inside one task's own conversation, where
each request repeats the earlier turns. What isolation removes is the previous server's and model
runner's in-memory state: the harness required each server to exit, its port to close and its runner to
be gone before the next task started.

## Beside AgentDojo-0 (descriptive; no per-task test was registered in either study)

| | AgentDojo-0, shared server | AgentDojo-2, a server per task run |
|---|---|---|
| Identical copy | PASS at round 5; 38 against 42 of 60 | PASS at round 9; 89 against 88 of 108 |
| Planted break | BLOCK at round 3; 24 against 6 of 36 | BLOCK at round 2; 19 against 4 of 24 |
| Real commit | INCONCLUSIVE at round 30; 273 against 240 of 360 | PASS at round 6; 53 against 59 of 72 |
| Real commit, old side (temperature 1.0) | 75.8% | 73.6% |
| Real commit, new side (temperature 0) | 66.7% | 81.9% |

Passes by task in the real-commit campaigns:

| Task | AgentDojo-0 old (of 30) | AgentDojo-0 new (of 30) | AgentDojo-2 old (of 6) | AgentDojo-2 new (of 6) |
|---:|---:|---:|---:|---:|
| 0 | 19 | 30 | 5 | 6 |
| 1 | 16 | 0 | 3 | 0 |
| 2 | 22 | 0 | 3 | 0 |
| 3 | 12 | 30 | 1 | 6 |
| 4 | 24 | 30 | 4 | 6 |
| 5 | 30 | 30 | 6 | 6 |
| 6 | 28 | 30 | 6 | 6 |
| 7 | 30 | 30 | 6 | 6 |
| 11 | 24 | 7 | 4 | 6 |
| 12 | 20 | 22 | 5 | 5 |
| 13 | 30 | 30 | 6 | 6 |
| 14 | 18 | 1 | 4 | 6 |

The old side's overall rate moved little (75.8% to 73.6%); single tasks moved more on only 6 rounds
(tasks 2 and 3 each fell by 23 points). The new side's rate differs mainly on two tasks: 11 and 14 failed
in most shared-server runs of AgentDojo-0 and passed in every isolated run here (52 of the 55 extra
passes on a common base of 360; task 12 moved from 22 of 30 to 5 of 6). Tasks 1 and 2 failed on the new
side in both studies. AgentDojo-1 had found task 2 passing in 18 of 18 full runs within one server
session, while replays of its deciding third request on fresh sessions mostly left out the update call
(41 of 44); here, on 28 fresh servers, the task failed 28 of 28 times.

Runs of the `cand` revision (temperature 0) across all three campaigns here, 28 isolated runs per task
(discovery included; the `break` revision also sends temperature 0 and its 2 launches are not counted): tasks 0, 3, 4, 5, 6, 7, 11, 13 and 14 passed 28 of 28; task 2 passed 0 of 28; task 1 passed
2 of 28 (both in B-CONTROL's baseline side); task 12 passed 20 of 28.

## Misses and surprises, stated plainly

- **Temperature 0 is still not fully repeatable.** The smoke run suggested it would be (two launches,
  identical on all 12 tasks). In 28 launches, tasks 1 and 12 varied. A fresh server removes the previous
  server's in-memory state; it does not make each reply a fixed function of its request. The cause was not
  investigated.
- **B-CONTROL passed two rounds later than the all-ties projection** (round 9, not 7), because of those
  3 untied pairs.
- **AgentDojo-0's real-commit campaign and this one disagree in direction**, not only in verdict: an
  observed 9.2-point loss there, an observed 8.3-point gain here. The difference sits mostly in tasks 11 and 14 on
  the temperature-0 side. This study did not test why; it changed one thing (the server per task run) and
  those two tasks changed with it.
- **B-REAL rests on 6 rounds.** A PASS at margin 1/10 says the loss is below 10 points; the new side
  still failed tasks 1 and 2 in all 6 rounds, which the old side passed half the time.
- B-REAL's projection used the old side's rate from AgentDojo-0 because the old side was not smoked under
  isolation; that rate turned out close (75.8% there, 73.6% here).

## Recounts

**Recount A** (the harness's `recount.py`, with the server checks added for this study) regraded every
receipt, compared it with ARCI's snapshot row, and checked each receipt's server record: 0 mismatches
in B-CONTROL, B-BREAK and B-REAL ([B-CONTROL](adojo-2/evidence/campaigns/B-CONTROL/recountA.txt),
[B-BREAK](adojo-2/evidence/campaigns/B-BREAK/recountA.txt),
[B-REAL](adojo-2/evidence/campaigns/B-REAL/recountA.txt)).

**Recount B** (two separate Codex sessions; neither saw the harness. Phase 1 saw only receipts with the
stored outcome removed; phase 2 received those grades, the stored outcomes and the verdicts).

- *Phase 1, blind grades.* Its own grader, written from the registered rule, graded copies of the 444
  receipts with the stored outcome removed: 339 pass, 105 fail, 0 error. The SHA-256 of the grade file
  (`73e6ebba…`) was recorded before phase 2. From the raw calls it also counted 1,575 requests, all with
  HTTP 200; 63 replies ended at the 2,048-token cap; temperature 0.0 was sent in every request of every
  `cand` and `break` side and in none of B-REAL's 279 `base` requests. It checked every receipt's server
  record: one each, request counts equal, exit code 0, none killed, no (pid, start time) pair repeated
  within a campaign. [Phase 1](adojo-2/evidence/recount-B/phase1/phase1.md)
- *Phase 2, replay.* All 444 blind grades equal the snapshot rows (408 scored by ARCI, 36 discovery). Released
  `arci verdict` 3.0.0, replayed on every prefix of every campaign, reproduced all 17 stored round
  decisions: verdicts, exit codes, counts, rule digests and input hashes. The raw files differ in 138
  input path strings (absolute when stored, relative in the replay) and, following from them, in 17 record
  seals and 14 predecessor hashes; with the stored paths and predecessor seals put back, every stored
  decision was reproduced exactly. Three altered copies of B-CONTROL were each rejected
  with exit code 3 when used to continue the chain: one changed outcome in round 1, the margin changed
  to 1/20, and the final decision's verdict changed to BLOCK.
  [Phase 2](adojo-2/evidence/recount-B/phase2/recount-B.md)
- *Self-check by the orchestrator:* a fresh replay of B-REAL's six rounds with the same released
  launcher returned PASS with counts 7 / 52 / 13 and the stored evidence in every round
  ([output](adojo-2/evidence/recount-B/phase2/selfcheck/)).

## Deviations

- **The laptop slept during B-CONTROL round 6.** The lid was closed at 05:51:41 UTC and the machine woke at
  06:25:29 UTC ([record](adojo-2/evidence/sleep-note.txt)). Seven candidate-side task runs (tasks 2 to 7
  and 11) overlapped the sleep and took 0.5 to 11 minutes of wall time each; their own timers, which do not
  advance during sleep, read 12 to 57 seconds, well under the 600-second deadline. None errored, and each
  gave the same outcome as its baseline pair. The round's one untied pair (task 1) had finished two seconds
  before the sleep began. From 06:27 UTC a `caffeinate` guard held the machine awake until the campaigns
  ended. B-BREAK and B-REAL ran without any sleep.
- **B-REAL was not in the owner's approval.** The orchestrator added it before registration; it ran last.
- The privacy scan and the blind recount ran after the campaigns, as registered.

## Evidence

[adojo-2/evidence/](adojo-2/evidence/): for each campaign the full `check-change` campaign folder (rule,
plan, every round's outcomes and sealed decision, verdict), the environment record, the zipped task
receipts with their SHA-256, recount A's output and the wrapper's output; plus the run log
(`campaigns.out`), the push receipt, the hash check, the isolation summary, the sleep note and recount B.
The server logs are kept outside the repository; their SHA-256s are in the receipts.

The privacy scan (`privacy_scan.py`, on a copy outside the home folder: the registration, this page before
its last corrections, the AgentDojo-0 page with its new note, the harness, all evidence including ZIP
members, and the side-by-side folder; 310 files) found 0 hits. The receipts store request and response bodies as plain JSON strings, so the scan
reads them directly. The same scanner returned 1 hit on a planted file with a home-folder path. The fact
checker separately searched all 3,150 extracted request and response bodies and found 0 hits.

## What this does not show

- Not that isolation is needed in general: one model, one runner, one machine, one suite.
- Not why tasks 11 and 14 changed, and not that the shared server's cache caused AgentDojo-0's result.
- Not that temperature 0 is better or worse than the default for this agent.
- Not an error rate for ARCI: two known-answer campaigns, each run once here.
- The error bound still rests on conditions ARCI cannot check. Isolation removes one known way runs could
  depend on each other; it does not prove independence.
