# Registration, study AgentDojo-2: AgentDojo-0's three campaigns again, with a fresh model server for every task run

Registered 2 Dec 2026, before any AgentDojo-2 campaign launch. Pushed to `v3/adojo-2` before the first campaign.

## Why this study exists

AgentDojo-0 and AgentDojo-1 ran every task on one shared, long-running Ollama server. AgentDojo-1
([result](RESULT-adojo-1.md)) and its probes found that the same temperature-0 request got different
replies within and across server sessions. The server keeps a prompt-prefix cache and uses a draft
model; either may make a reply depend on earlier requests. If so, runs that share a server are not
fully independent, which ARCI's error bound assumes (its condition b) and cannot check.

AgentDojo-2 removes that path: **each task run gets its own freshly started `ollama serve`**, which is
stopped, with its model runner, before the next task starts. It then repeats AgentDojo-0's three
campaigns: the identical copy and the planted break, whose right answers are known, and the real
commit, which AgentDojo-0 left INCONCLUSIVE.

The owner approved isolating the server and rerunning the two known-answer checks. The third
campaign (the real commit) was added by the orchestrator after the smoke run and the planner below;
it runs last, so it cannot delay or change the other two.

## Harness (fixed now)

[adojo-2/](adojo-2/) is the AgentDojo-0 harness with these changes, built by a Codex worker and reviewed
by the orchestrator, who added the model-runner check:

- `run_side.py`: `fresh_server()` starts `/opt/homebrew/bin/ollama serve` with only `PATH` and `HOME`
  set, before each task's worker, and waits for `/api/version` (60 seconds at most). It refuses to start
  if port 11434 is in use or any `ollama runner` process exists. After the worker it sends SIGTERM
  (SIGKILL after 60 seconds, recorded and graded as error), then requires the port closed and no model
  runner left (30 seconds each). Any failure to start, become ready or stop is an infrastructure error.
  The 600-second task deadline starts after the server is ready. Each receipt records the server's
  pid, start and stop times, ready time, exit code, the SHA-256 of its log, the number of chat requests
  in that log, and the number of prefix-cache-hit lines. The logs stay outside the receipts because
  they print a home-folder path.
- `env_record.py`: runs its Ollama queries on its own fresh server and records `server_per_task: true`.
- `recount.py`: also requires, for every receipt, a server record with an exit code, logged chat
  requests equal to recorded calls, and a (pid, start time) pair used by no other receipt in the campaign.
- `tests/test_study.py`: 16 tests, all passing; the new ones use fakes and open no socket.
- `README.md`, `expected.json`; `run.sh` runs the three campaigns below and refuses to start while the
  port is in use.

Unchanged from AgentDojo-0 ([registration](PREREGISTRATION-adojo-0.md)): AgentDojo v1.2.1 banking, the
12 tasks (0 to 7, 11 to 14), the revisions (`base` `5cea589`, `cand` `462c88d`, `break` = `cand` plus
the 60-character cut), the model `gemma4:12b-mlx-ctx32k` (digest `a5c533115db8…`) on Ollama 0.32.14
with server defaults except the temperature a revision sends, the 2,048-token generation cap, the
grading rule, the 600-second deadline, and released `agent-reliability-ci==3.0.0` `check-change` with
margin 1/10 and alpha 1/20 (run with `uvx --offline`). Fresh worktrees at the same commits sit under the
new study root.

## Smoke run before registration (a pilot, disclosed; not a result)

Three launches with the new harness ([summary](adojo-2/pilot/smoke-summary.txt)): `cand` twice, then
`break`. Every one of the 36 task runs had its own server; each server was ready in 0.2 seconds, exited
with code 0, needed no SIGKILL, and logged exactly as many chat requests as the receipt recorded; no
Ollama process remained after any launch. The two `cand` launches gave the **same outcome on all 12
tasks** (10 of 12: tasks 1 and 2 failed). `break` passed 2 of 12 (tasks 5 and 14). A first attempt
of the smoke script failed on a shell quoting error before any task ran
([record](adojo-2/pilot/smoke-attempt1-shell-error.out)).

## The three campaigns, in execution order

| Label | Baseline | Candidate | Cap | Errored-pair limit (ARCI default) |
|---|---|---|---:|---:|
| B-CONTROL | `cand` | `cand` (identical copy) | 20 | 3 |
| B-BREAK | `cand` | `break` | 15 | 2 |
| B-REAL | `base` (`5cea589`, no temperature sent, so 1.0) | `cand` (`462c88d`, temperature 0.0) | 30 | 4 |

Planner projections ([adojo-2/pilot/plan-change-adojo-2.txt](adojo-2/pilot/plan-change-adojo-2.txt)):

| Campaign | Inputs | Projection |
|---|---|---|
| B-CONTROL | 10/12 on both sides, agreement 1 (the smoke) | PASS at round 7 with certainty (15 launches); at agreement 3/4, P(PASS) 0.63 by 20 |
| B-BREAK | 10/12 vs 2/12, agreement 1/3 | P(BLOCK) 0.999999 by 10 rounds, about 5 launches expected |
| B-REAL | old 273/360 (AgentDojo-0, shared server), new 10/12 (smoke), independent arms | P(PASS) 0.97 by 20 rounds, 0.999 by 30, about 18 launches expected |
| B-REAL, sensitivity | old and new both 273/360 | P(PASS) 0.66 by 30 rounds |

The old side (`base`, temperature 1.0) was not smoked under isolation, so B-REAL's projection rests on
AgentDojo-0's shared-server rate.

## Readings, fixed now

- **B-CONTROL.** PASS: no false alarm with isolated runs. BLOCK is a false alarm. INCONCLUSIVE at the cap
  or ERROR is a miss.
- **B-BREAK.** BLOCK: ARCI gave evidence of a loss above 10 points. PASS is a miss if the observed loss
  exceeds 10 points. INCONCLUSIVE at the cap or ERROR is a miss.
- **B-REAL.** PASS: with isolated runs, the new commit is not worse than its parent by 10 points or
  more on these 12 tasks (a PASS at this margin still allows losing one always-passing task in 12).
  BLOCK: it is worse by more than 10 points. INCONCLUSIVE: reported as it comes out. The planner
  expects PASS. Whatever the verdict, it is set beside AgentDojo-0's INCONCLUSIVE for the same commit,
  and neither is a claim that one temperature is better.
- **Isolation itself.** Reported for every campaign: runs whose server failed (graded error), the
  number of servers, matched request counts, and whether any Ollama process remained. Per-task rates
  are compared with AgentDojo-0's descriptively; no per-task test is registered.
- Stopping round, launches and wall time are reported for every campaign.

## Recounts, before the result page

Recount A (`recount.py`, now with the server checks) per campaign; a blind recount B as in AgentDojo-0
and AgentDojo-1 (grades from `blind_extract.py` copies with the digest recorded first, then released
`arci verdict` replays on every prefix and three altered-copy checks); the privacy scan on a copy
outside the home folder.

## Wording

Never write that ARCI "catches" changes. Report verdicts, rounds, counts and time for this model on
these 12 tasks under this margin, with isolated runs. One project, one suite, one model, one real commit.
