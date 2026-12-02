# Registration, study AgentDojo-1: a one-task follow-up to AgentDojo-0 (banking user task 2, real commit `462c88d` vs `5cea589`, margin 1/10)

Registered 2 Dec 2026, before any AgentDojo-1 campaign launch. Pushed to `v3/adojo-1` before the campaign.

## Why this study exists, and how its question was chosen (disclosed)

- AgentDojo-0 ([result](RESULT-adojo-0.md)) left real commit `462c88d` INCONCLUSIVE on the 12-task
  average after 30 rounds (old 273 of 360, new 240 of 360). Its per-task table is exploratory: no
  per-task test was registered. In that table, banking user task 2 fell from 22 of 30 to 0 of 30, the
  largest drop of the 12 tasks.
- **This study was chosen after seeing that table.** It asks one narrower question on fresh runs:
  task 2 alone. It tests exactly one task, so it has one verdict and no multiple-comparison problem.
  It keeps AgentDojo-0's margin (1/10). AgentDojo-0's runs are not reused or pooled.
- A follow-up on all 12 tasks at margin 1/20 was considered and dropped before any run. Released
  ARCI's planner gave P(BLOCK) 0.12 by 30 rounds. A simulation from AgentDojo-0's per-task rates,
  scored by released `arci verdict`, gave BLOCK in 9 of 200 campaigns by round 30 and in 60 of 200
  by round 120 ([simulation](adojo-1/pilot/sim_margin.py), [output](adojo-1/pilot/sim-results.txt)).
  Choosing a margin after seeing a 9.2-point loss would also have changed the question.
- An independent consultant (Codex GPT-6.2 Astra) ranked this one-task test first among the next
  AgentDojo studies ([question](adojo-1/pilot/consult-question.md), [answer](adojo-1/pilot/consult-answer.md)).

## Question

With margin 1/10 and alpha 1/20 fixed before any run, what does released `agent-reliability-ci==3.0.0`
`check-change` (run with `uvx --offline`) say about real commit `462c88d` against its parent `5cea589`
on AgentDojo banking user task 2 alone, on fresh runs? And at which round does it say it?

## Harness (fixed now)

[adojo-1/](adojo-1/) is the AgentDojo-0 harness with five files changed: `run_side.py` runs task 2
only (`TASKS = (2,)`), `tests/test_study.py` pins that list (its recount test now alters a snapshot by
flipping an outcome, since duplicating the only row cannot create a mismatch), and `README.md`,
`plan-change.txt` and `expected.json` are updated. `run.sh` runs one campaign. Everything else is as
registered for AgentDojo-0 ([registration](PREREGISTRATION-adojo-0.md)):

- AgentDojo v1.2.1 banking suite, no injection, no defence, the default system message, the revision's
  own `AgentPipeline` and `OpenAILLM`, Ollama `/v1` with native tools.
- Model `gemma4:12b-mlx-ctx32k` (digest `a5c533115db8…`), Ollama 0.32.14, server defaults except where
  the revision sends a temperature. The parent sends none (server default 1.0); the candidate sends 0.0.
- The transport adds `max_tokens: 2048` to any request without a token limit; deadline 600 seconds.
- Pass = AgentDojo utility True, fail = False. Error only for infrastructure (an exception out of the
  pipeline, an HTTP error, the deadline, no boolean utility). A tool error returned to the model is
  graded by utility.
- Fresh worktrees at the same commits under the new study root; `setup_revs.sh` checks them. The
  `break` worktree is checked but not used.
- Preflight (environment record, no task run) passed before this registration: Ollama 0.32.14,
  model digest as above, commits as above. The harness tests passed (8 of 8).

## The campaign

| Label | Baseline | Candidate | Tasks | Cap | Errored-pair limit (ARCI default) |
|---|---|---|---|---:|---:|
| T2-REAL | `base` (`5cea589`) | `cand` (`462c88d`) | banking user task 2 | 90 | 1 |

One Ollama request at a time, launch timeout 7,800 seconds. The cap is 90 because released ARCI
refuses shorter caps for one task: an identical candidate could not reach PASS in fewer than 79
rounds.

Planner projections ([adojo-1/plan-change.txt](adojo-1/plan-change.txt), one task, margin 1/10):

| Inputs | P(BLOCK) by 90 rounds | Expected launches | Earliest BLOCK |
|---|---:|---:|---:|
| old 22/30, new 0/30 (AgentDojo-0, task 2) | 0.999999 | about 38 | round 13 |
| old 1/2, new 0/30 (sensitivity) | 0.999999 | about 61 | round 13 |

## Readings, fixed now

- **BLOCK.** On fresh runs, ARCI gave evidence that on task 2 the new commit's pass probability is
  lower than the old one's by more than 10 points. It confirms the AgentDojo-0 task-2 observation under
  this registration. It says nothing about the other 11 tasks or the 12-task average, and nothing
  about which temperature is better.
- **PASS.** The drop did not repeat: evidence that the loss on task 2 is below 10 points. Reported as a
  failed replication of an exploratory observation.
- **INCONCLUSIVE at the cap.** A miss. The planner gives it under one in a million at AgentDojo-0's rates.
- **ERROR.** A miss, reported apart from a cap miss, with every errored run listed. One errored pair is
  the ARCI default for 90 one-task rounds; AgentDojo-0 had no errored run in 948 task runs.
- The stopping round, launches and wall time are reported.

## Recounts, before the result page

As in AgentDojo-0: recount A (`recount.py`); a blind recount B by a separate worker (grades from
`blind_extract.py` copies with the digest recorded first, then released `arci verdict` replays on
every prefix and three altered-copy checks); the privacy scan on a copy outside the home folder.

## Wording

Never write that ARCI "catches" changes. Report the verdict, round, counts and time for this model on
this one task under this margin. One project, one task, one model, one real commit.
