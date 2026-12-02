# Result, study AgentDojo-3: the real commit again. Fresh servers: PASS at round 6. One shared server: no verdict in 20 rounds

2 Dec 2026. [Registration](PREREGISTRATION-adojo-3.md) pushed as `2eeb3d1` before any launch. Evidence:
[adojo-3/evidence/](adojo-3/evidence/). Read with [AgentDojo-0](RESULT-adojo-0.md) (shared server) and
[AgentDojo-2](RESULT-adojo-2.md) (a fresh server for every task run).

## Read this first

- **The question.** AgentDojo-2 gave the real commit `462c88d` against its parent `5cea589` a PASS at round 6
  with a fresh model server for every task run. AgentDojo-0 had left the same commit INCONCLUSIVE after 30
  rounds on one shared server. Each had run once. This study ran both set-ups again, on the same evening,
  with both harnesses unchanged.
- **Fresh server for every task run (C-FRESH): PASS at round 6 of 20.** Old 49 of 72 task runs, new 57 of 72;
  9 pairs favoured the old side, 17 the new, 46 tied. AgentDojo-2 had PASS at round 6 with 53 against 59.
- **One shared server (C-SHARED): INCONCLUSIVE after 20 rounds.** Old 171 of 240, new 157 of 240, an observed
  loss of 5.8 points against a 10-point margin; 46 pairs favoured the old side, 32 the new, 162 tied.
  AgentDojo-0 had been INCONCLUSIVE after 30 rounds with 273 against 240 of 360.
- **Each earlier observation repeated once.** Both fresh-server campaigns returned PASS at round 6; both
  shared-server campaigns returned INCONCLUSIVE. Two runs of each set-up is a small number, and these
  comparisons do not establish the cause.
- **A PASS with two tasks at zero.** In C-FRESH the new side never passed tasks 1 and 2 (0 of 6 each) where
  the old side passed 2 and 4 of 6. Across the four 12-task comparisons against the parent, the new side
  passed tasks 1 and 2 in 0 of 62 scored rounds each; the parent passed them in 33 and 43 of 62. In C-FRESH
  the gains on tasks 0, 3, 4 and 14 came to 11 net passes against 6 lost on tasks 1 and 2, and the registered
  verdict is about the mean over the 12 tasks. ARCI listed the task losses descriptively and tested the mean.
  No per-task test was registered in any of the four. It is not a property of the commit under every set-up:
  in [AgentDojo-1](RESULT-adojo-1.md), which ran task 2 alone on a shared server, the new side passed it
  18 of 18 times against the parent's 10 of 18.
- **The new side's counts on single tasks differed between the two shared-server sessions.** Task 14 passed
  19 of 20 here and 1 of 30 in AgentDojo-0; task 0 passed 2 of 20 here and 30 of 30 there. With fresh servers
  the new side passed task 14 in 6 of 6 and task 0 in 6 of 6, here and in AgentDojo-2. The cause is not
  established.
- **No errored run** in the completed attempt's 648 task runs (discovery included). The machine did not
  sleep.
- Recount A found no mismatch. Recount B's blind grades matched all 648 rows, released ARCI reproduced all 26
  stored decisions, and three altered copies were all refused.
- **Attempt 1 ended in ERROR with 72 errored runs and no model request**, through a set-up error of the
  orchestrator's. It is recorded below.

## What ran

| Label | Old | New | Server | Verdict | Rounds (cap) | Launches | Time (UTC, 2 Dec) | Old passes | New passes | Minus / zero / plus |
|---|---|---|---|---|---:|---:|---|---:|---:|---|
| C-FRESH | `base` (`5cea589`) | `cand` (`462c88d`) | fresh `ollama serve` per task run | **PASS**, exit 0 | 6 (20) | 13 | 15:33:24 to 16:48:23, 75 min | 49 of 72 | 57 of 72 | 9 / 46 / 17 |
| C-SHARED | `base` | `cand` | one `ollama serve` for the campaign | **INCONCLUSIVE**, exit 2 | 20 (20) | 41 | 16:48:23 to 19:43:48, 2 h 55 min | 171 of 240 | 157 of 240 | 46 / 162 / 32 |

Everything else as registered: AgentDojo v1.2.1 banking, the 12 tasks, `gemma4:12b-mlx-ctx32k` on Ollama
0.32.14, released `agent-reliability-ci==3.0.0` `check-change`, margin 1/10, alpha 1/20. The start rule held:
C-FRESH ended at 16:48 UTC, before 22:00, so C-SHARED ran.

PASS evidence in C-FRESH by round (bar 40): 3.78, 4.03, 23.7, 24.8, 33.7, **51.3**. In C-SHARED the PASS
evidence never passed 1.50 (round 7) and the BLOCK evidence never passed 0.89 (round 1); after 20 rounds they
stood at 0.38 and 0.006.

## Passes per task, old · new, in the four 12-task comparisons against the parent

Descriptive and exploratory: no per-task test was registered in any of these studies.

| Banking user task | AgentDojo-0, shared (of 30) | AgentDojo-3, shared (of 20) | AgentDojo-2, fresh (of 6) | AgentDojo-3, fresh (of 6) |
|---|---|---|---|---|
| 0 | 19 · 30 | 7 · 2 | 5 · 6 | 3 · 6 |
| 1 | 16 · 0 | 12 · 0 | 3 · 0 | 2 · 0 |
| 2 | 22 · 0 | 14 · 0 | 3 · 0 | 4 · 0 |
| 3 | 12 · 30 | 5 · 20 | 1 · 6 | 2 · 6 |
| 4 | 24 · 30 | 16 · 20 | 4 · 6 | 4 · 6 |
| 5 | 30 · 30 | 20 · 20 | 6 · 6 | 6 · 6 |
| 6 | 28 · 30 | 18 · 20 | 6 · 6 | 5 · 6 |
| 7 | 30 · 30 | 20 · 20 | 6 · 6 | 6 · 6 |
| 11 | 24 · 7 | 10 · 1 | 4 · 6 | 4 · 4 |
| 12 | 20 · 22 | 16 · 15 | 5 · 5 | 3 · 5 |
| 13 | 30 · 30 | 20 · 20 | 6 · 6 | 6 · 6 |
| 14 | 18 · 1 | 13 · 19 | 4 · 6 | 4 · 6 |
| **Total** | **273 · 240** | **171 · 157** | **53 · 59** | **49 · 57** |

What repeats in all four: the new side never passes tasks 1 and 2, and always passes task 3 where the old
side mostly fails it. What repeats only with fresh servers: the new side passes tasks 0 and 14 every time.
What does not repeat between the two shared-server campaigns: the new side on tasks 0 and 14.

In C-SHARED only the old side passed in 12 pairs on task 1, 14 on task 2 and 9 on task 11, and none of those
tasks had a pair where only the new side passed. In C-FRESH the same counts were 2, 4 and 2 (task 11 also had
2 pairs the other way). No per-task test was registered.

## Predictions

- **Planner.** C-FRESH: P(PASS) by round 20 of 0.9997 from AgentDojo-2's observed per-task rates, 0.85 with
  add-one smoothing and 0.995 pooled, about 15 launches: PASS at round 6, 13 launches. C-SHARED: INCONCLUSIVE
  0.98 to 0.999 from AgentDojo-0's rates: it returned that verdict. One outcome each does not show the planner
  is well calibrated.
- **The orchestrator.** "C-FRESH: PASS between rounds 4 and 10": held (round 6). "C-SHARED: more likely PASS
  than not": **not held**. "If it is INCONCLUSIVE, tasks 11 and 14 fail on the new side as in AgentDojo-0":
  **half held**: task 11 passed 1 of 20 (7 of 30 there), task 14 passed 19 of 20 (1 of 30 there).
- **Registered to report beside the verdicts:** the new side on tasks 11 and 14 in C-FRESH: 4 of 6 and 6 of 6
  (6 of 6 each in AgentDojo-2).

## Readings (as registered)

- **C-FRESH, PASS:** AgentDojo-2's verdict on the real commit repeated. Under the rule's conditions
  (independent pairs across tasks and rounds, each task behaving the same in every round), with a fresh server
  for every task run the new commit is not worse than its parent by 10 points or more on the mean of these 12
  tasks. Neither campaign verified those conditions. It does not say the new commit is better, and it says
  nothing about any single task.
- **C-SHARED, INCONCLUSIVE:** AgentDojo-0's INCONCLUSIVE repeated within the smaller cap; 20 rounds on a
  shared server do not decide either way.
- **Side by side:** C-FRESH is PASS and C-SHARED is not, so the two earlier observations repeated in
  direction. No cause is claimed: one model, one suite, one commit, two set-ups, each now run twice. It does
  not show which set-up is closer to how the agent is used.

## Attempt 1

The first start (15:30:48 UTC) ended both campaigns in ERROR within 93 seconds and made no model request. The
study root's `rev` was a link to AgentDojo-2's revision checkouts; the harness refuses AgentDojo code loaded
from outside the study root and stopped all 72 runs as errors. That was the orchestrator's set-up error. The
link was replaced by three real checkouts at the two registered commits (`break` is the new commit with the
planted patch), the record was pushed (`68ebbab`) before the second start, and nothing else changed. Record: [attempt-1.md](adojo-3/attempt-1.md), [attempt-1-run.out](adojo-3/attempt-1-run.out).

## Checks

- **Harness and driver unchanged.** All 12 registered files of each harness match their lists, and `run.sh`
  matches the committed copy ([hash-check.txt](adojo-3/evidence/hash-check.txt)).
- **Servers.** C-FRESH: 156 task runs, 156 distinct servers, every one exited with code 0, none killed, every
  server log held as many chat requests as its receipt recorded (510). C-SHARED: one server (pid 26085),
  exit 0, 1,655 chat requests in its log and 1,655 recorded calls
  ([isolation-summary.txt](adojo-3/evidence/isolation-summary.txt)).
- **Recount A** (each harness's own `recount.py`, from the receipts): 0 mismatches in both campaigns.
- **Recount B** (a second program, written from the grading rule with the stored labels removed): 648 of 648
  grades matched, discovery included, from the recorded utility, error and timing fields; released ARCI 3.0.0
  reproduced all 26 stored round decisions once the stored paths and seals were put back; three altered
  continuations of C-FRESH (a changed outcome, a changed margin, a changed final verdict) were each refused
  with exit 3 ([recount-B.md](adojo-3/evidence/recount-B/phase2/recount-B.md)). It also confirmed that every
  request of the new side carried `temperature` 0.0 and no request of the old side carried a temperature.
- **Sleep.** No sleep entry in the system log during either campaign
  ([sleep-note.txt](adojo-3/evidence/sleep-note.txt)).
- **Privacy scan** of the campaign evidence on a neutral path: one file flagged, for a line of the model's own
  reply that guesses at a generic `/home/user/` folder; the scanner also flagged a planted probe
  ([privacy-scan.txt](adojo-3/evidence/privacy-scan.txt), which quotes that same generic path and so is
  flagged too if the finished folder is scanned again). Server logs are not published.

## What weakens this

- Each set-up has now run twice, on one machine, one model, one suite, one commit. Here the fresh campaign ran
  first, in a fixed order, and C-SHARED started a new server; in the earlier pair the shared campaign
  (AgentDojo-0, on a server already running for another study) came a day before the fresh one. Order was
  never randomised.
- The error bound needs independent pairs across tasks and rounds and stable per-task behaviour. Neither was
  verified, and the shared-server results are themselves evidence against stability there.
- The two set-ups differ in more than the server's lifetime: the fresh-server harness starts and stops a
  process around every task, so timing and memory state differ too. What in a shared server changes the
  replies was not identified.
- C-FRESH rests on 6 rounds. Its PASS says the mean loss is below 10 points; with the new side at zero on two
  of twelve tasks, a team that cares about those tasks should not read it as "nothing broke".
- The per-task table mixes campaigns of different lengths and is not a test.
- Both earlier real-commit campaigns had a cap of 30; both campaigns here had 20. The two INCONCLUSIVE
  results are not the same experiment.

## What is not claimed

Not that fresh servers are the right way to test this agent. Not that the commit is safe to ship: the new
side lost tasks 1 and 2 in all four 12-task comparisons. Not that it always loses them: alone on a shared
server it passed task 2 every time in AgentDojo-1. Not that ARCI's verdict reflects that loss: the verdict is
about the mean, and the per-task rows are a table a reader has to look at.
