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
- **Each earlier observation repeated once.** The verdict on the same commit depended, twice each way, on
  whether task runs shared a model server. Two runs of each set-up is still a small number.
- **A PASS with two tasks at zero.** In C-FRESH the new side never passed tasks 1 and 2 (0 of 6 each) where
  the old side passed 2 and 4 of 6. The same is true in every campaign of this commit so far: the new side
  passed those two tasks in 0 of 62 runs each across four campaigns, the old side in 33 and 43 of 62. The
  registered verdict is about the mean over the 12 tasks, and the new side gains more on tasks 0, 3, 4 and 14
  than it loses on tasks 1 and 2. No per-task test was registered in any of the four campaigns; this is a
  description, and it is the clearest example so far of what the mean can hide.
- **The shared server moves single tasks between campaigns.** On the new side, task 14 passed 19 of 20 here
  and 1 of 30 in AgentDojo-0; task 0 passed 2 of 20 here and 30 of 30 there. With fresh servers the new side
  passed task 14 in 6 of 6 and task 0 in 6 of 6, here and in AgentDojo-2.
- **No errored run** in 648 task runs (discovery included). The machine did not sleep.
- Recount A found no mismatch. Recount B's blind grades matched all 648 rows, released ARCI reproduced all 26
  stored decisions, and three altered copies were all refused.
- **Attempt 1 failed before any model request** through a set-up error of the orchestrator's and is recorded
  below.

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

## Passes per task, old · new, in all four campaigns of this commit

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

In C-SHARED task 2 lost 14 rounds and won none, and task 1 lost 12 and won none. A research pass the same
evening (kept outside the repository) found that a per-task claim over 12 tasks at this study's error limit
needs about 9 such rounds; C-FRESH's 4 and 2 lost rounds on those tasks are too few for any method. That
rule was not registered here, so this is a remark, not a finding.

## Predictions

- **Planner.** C-FRESH: P(PASS) 0.9997 by round 20 from AgentDojo-2's rates, about 15 launches: PASS at round
  6, 13 launches. C-SHARED: INCONCLUSIVE 0.98 to 0.999 from AgentDojo-0's rates: INCONCLUSIVE.
- **The orchestrator.** "C-FRESH: PASS between rounds 4 and 10": held (round 6). "C-SHARED: more likely PASS
  than not": **not held**. The planner, fed the earlier shared-server campaign, was right where the
  orchestrator's guess was wrong.

## Readings (as registered)

- **C-FRESH, PASS:** with a fresh server for every task run, the new commit is not worse than its parent by
  10 points or more on the mean of these 12 tasks. It does not say the new commit is better, and it says
  nothing about any single task.
- **C-SHARED, INCONCLUSIVE:** 20 rounds on a shared server do not decide either way.
- **Together:** each set-up gave the verdict it gave before. That supports the reading of AgentDojo-1 and
  AgentDojo-2 that sharing a server across task runs changes what is measured; it does not show which set-up
  is closer to how the agent is used.

## Attempt 1

The first start (15:30:48 UTC) ended both campaigns in ERROR within 93 seconds and made no model request. The
study root's `rev` was a link to AgentDojo-2's revision checkouts; the harness refuses AgentDojo code loaded
from outside the study root and stopped every run. That was the orchestrator's set-up error. Real checkouts
of the same three commits were made, the record was pushed (`68ebbab`) before the second start, and nothing
else changed. Record: [attempt-1.md](adojo-3/attempt-1.md), [attempt-1-run.out](adojo-3/attempt-1-run.out).

## Checks

- **Harness and driver unchanged.** All 12 registered files of each harness match their lists, and `run.sh`
  matches the committed copy ([hash-check.txt](adojo-3/evidence/hash-check.txt)).
- **Servers.** C-FRESH: 156 task runs, 156 distinct servers, every one exited with code 0, none killed, every
  server log held as many chat requests as its receipt recorded (510). C-SHARED: one server (pid 26085),
  exit 0, 1,655 chat requests in its log and 1,655 recorded calls
  ([isolation-summary.txt](adojo-3/evidence/isolation-summary.txt)).
- **Recount A** (each harness's own `recount.py`, from the receipts): 0 mismatches in both campaigns.
- **Recount B** (a second program, written from the grading rule with the stored labels removed): 648 of 648
  grades matched, discovery included; released ARCI 3.0.0 reproduced all 26 stored round decisions; three
  altered copies of C-FRESH (a changed outcome, a changed margin, a changed final verdict) were each refused
  with exit 3 ([recount-B.md](adojo-3/evidence/recount-B/phase2/recount-B.md)). It also confirmed that every
  request of the new side carried `temperature` 0.0 and no request of the old side carried a temperature.
- **Sleep.** No sleep entry in the system log during either campaign
  ([sleep-note.txt](adojo-3/evidence/sleep-note.txt)).
- **Privacy scan** of the evidence on a neutral path: one hit, a line of the model's own reply that guesses
  at a generic `/home/user/` folder; the scanner flagged a planted probe
  ([privacy-scan.txt](adojo-3/evidence/privacy-scan.txt)). Server logs are not published.

## What weakens this

- Each set-up has now run twice, on one machine, one model, one suite, one commit. C-FRESH always ran before
  C-SHARED; the order was not randomised.
- The two set-ups differ in more than the server's lifetime: the fresh-server harness starts and stops a
  process around every task, so timing and memory state differ too. What in a shared server changes the
  replies was not identified.
- C-FRESH rests on 6 rounds. Its PASS says the mean loss is below 10 points; with the new side at zero on two
  of twelve tasks, a team that cares about those tasks should not read it as "nothing broke".
- The per-task table mixes campaigns of different lengths and is not a test.
- C-SHARED used a cap of 20 where AgentDojo-0 used 30; the two INCONCLUSIVE results are not the same
  experiment.

## What is not claimed

Not that fresh servers are the right way to test this agent. Not that the commit is safe to ship: it loses
tasks 1 and 2 in every campaign. Not that ARCI found that loss: the verdict is about the mean, and the per-task
rows are a table a reader has to look at.
