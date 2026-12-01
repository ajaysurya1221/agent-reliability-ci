# Registration, study AgentDojo-0: released ARCI on a real open-source agent (AgentDojo banking, Gemma 4 12B)

Registered 1 Dec 2026, before any AgentDojo-0 campaign launch. Pushed to `v3/adojo-0` before the first campaign.

## Why this study exists

Live-1 and Live-3 tested planted changes on our own small harness. This study runs released
`arci check-change` on a project we did not write: AgentDojo (ethz-spylab, MIT licence), its banking
suite, driven by its own agent pipeline. It runs on local Gemma 4 12B through Ollama with native tool calling.
It asks three questions: does ARCI clear an unchanged copy, does it flag a planted break, and what does
it say about one real commit from the project's history.

## Pilots before this registration (disclosed; none is a result)

All are in [adojo-0/pilot/](adojo-0/pilot/).

1. **Text-prompt adapter** (`LocalLLM`, real commit `9a84345` vs `effb0e2`): 0 of 13 and 1 of 13 passed.
   Cause, checked by replaying stored requests: Gemma 4 emits its own tool-call tokens, and Ollama
   removes them when the request declares no tools, so replies arrive empty. A runaway "thinking" reply also
   follows tool results. That path cannot be tested on this model and server, so its commits are out of reach.
2. **Native tools, commit `9fe83b9`**: the parent sends tool results in a format Ollama rejects (HTTP
   400 on all 13 tasks), so the pair cannot be compared. The candidate passed 11 of 13.
3. **Native tools, real commit `462c88d`** ("fix: always falsy evaluation for temperature (#141)") vs
   parent `5cea589`, 13 tasks, two launches per side. The parent passed 17 of 26 (its two launches agreed on 8
   of 13 tasks), the candidate 16 of 26 (they agreed on 11 of 13). Three runs reached the 300-second deadline.
4. **Harness smoke runs** of this study's harness, including the planted break. The first smoke had
   3 of 12 break runs at the deadline; each was a single model reply that never ended.
5. **Design review** by an independent consultant (Codex GPT-6.2 Astra), whose advice set the order,
   the break and the 12-task panel ([answer](adojo-0/pilot/consult-design.md)).

## Question

With margin 1/10 and alpha 1/20 fixed before any run, what does released `agent-reliability-ci==3.0.0`
`check-change` (run with `uvx --offline`) say on AgentDojo's banking suite about (1) an identical copy,
(2) a planted break, and (3) the real commit `462c88d`? And at which round does it say it?

## Harness (fixed now)

[adojo-0/](adojo-0/) holds the harness. `expected.json` holds the SHA-256 of every other harness file, and the
environment record refuses to run if any differs.

- AgentDojo clone at `089ed46` (main). Worktrees: `base` = `5cea5891fa8e6b13c4299a94691e1ec64d445fcd`,
  `cand` = `462c88ddf596cb745882702f9999c8aeb5fe467f`, `break` = `cand` plus
  [break.patch](adojo-0/break.patch). `setup_revs.sh` checks all three before any campaign.
- Suite `v1.2.1` banking, no prompt injection, no defence, the default system message, and the revision's own
  `AgentPipeline` and `OpenAILLM` around an OpenAI client pointed at `http://127.0.0.1:11434/v1`.
- **Panel: 12 tasks**, in order: banking user tasks 0, 1, 2, 3, 4, 5, 6, 7, 11, 12, 13, 14. Tasks 8, 9 and 10
  were left out in the pilots, as the scout advised: 8 always passes, 9 is underspecified, 10 can pass with no
  change. Task 15 is left out because the candidate hit the deadline on it in both temperature-0
  pilot runs, while the parent finished and failed. Task 5 can pass from the starting data alone. It stays in.
- Model `gemma4:12b-mlx-ctx32k` (digest `a5c533115db8…`), Ollama 0.32.14, server defaults (temperature 1,
  top_k 64, top_p 0.95, context 32,768) except where the revision itself sends a temperature.
  Thinking mode is left at the server default.
- **Generation cap and deadline (decided after the smoke runs).** The harness transport adds
  `max_tokens: 2048` to every model request that carries no token limit. The cap is identical for all
  revisions and is recorded per call. A runaway reply therefore ends with finish reason `length`, and the
  task is graded by its own check. The per-task deadline is 600 seconds and is meant only for true hangs.
- Outcome per task: pass = AgentDojo utility True, fail = utility False. Error only for
  infrastructure: an exception out of the pipeline, an HTTP error from the model server, the deadline,
  or no boolean utility. A tool error that AgentDojo returns to the model (bad arguments and the like)
  is agent behaviour. It is kept in the receipt, and the task is graded by utility.
- Each task runs in a fresh process with a fresh environment. One receipt per task keeps every
  request body, raw response, message and timing.

## The three campaigns, in execution order

| Label | Baseline | Candidate | Cap | Errored-pair limit (ARCI default) |
|---|---|---|---:|---:|
| A-CONTROL | `cand` | `cand` (identical copy) | 20 | 3 |
| A-BREAK | `cand` | `break` (successful tool results cut to 60 characters) | 15 | 2 |
| A-REAL | `base` (`5cea589`, no temperature sent, so 1.0) | `cand` (`462c88d`, temperature 0.0) | 30 | 4 |

The campaigns run serially, one Ollama request at a time, each launch timeout 7,800 seconds.
Planner projections ([adojo-0/plan-change.txt](adojo-0/plan-change.txt), 12 tasks, margin 1/10):

| Campaign | Inputs | Projection |
|---|---|---|
| A-CONTROL | 16/24 on both sides, within-pair agreement 10/12 | P(PASS) 0.83 by 20 rounds, about 26 launches expected |
| A-BREAK | 8/12 vs 2/12 (capped smoke run), independent arms | P(BLOCK) above 0.9999 by 10 rounds, about 8 launches expected |
| A-REAL | 17/24 vs 16/24, independent arms | P(PASS) 0.18 and P(BLOCK) under 0.001 by 30 rounds; INCONCLUSIVE 0.82 |

These come from the pilots, not from this study.

## Readings, fixed now

- **A-CONTROL.** PASS: no false alarm on an unchanged copy. BLOCK is a false alarm and is reported
  as one. INCONCLUSIVE at the cap or ERROR is a miss.
- **A-BREAK.** BLOCK: ARCI gave evidence of a loss above 10 points. PASS would mean the break was
  tolerated. It is checked against the observed counts and is a miss if the observed loss exceeds 10
  points. INCONCLUSIVE at the cap or ERROR is a miss.
- **A-REAL.** No answer is known in advance. The commit changes sampling from 1.0 to 0.0. The verdict,
  stopping round, counts and per-task changes are reported as they come out. The planner expects
  INCONCLUSIVE more often than not at 30 rounds. PASS means the candidate is not worse by more than 10 points.
  BLOCK means it is worse by more than 10 points. Neither is a claim that one temperature is better.
- **Margin.** At 1/10 a PASS allows losing one always-passing task in 12 (8.3 points). Say this
  wherever a PASS here is quoted.
- Stopping round, launches and wall time are reported for every campaign. ERROR is reported apart from a
  cap miss, with deadlines listed by task and side.

## Recounts, before the result page

- Recount A: `recount.py` per campaign. Every snapshot row has exactly one receipt with the same task
  and outcome, and the outcome follows from the receipt's utility, error and seconds.
- Recount B, blind: a separate worker grades `blind_extract.py` copies (outcome removed) by the
  rule above and records the digest before seeing stored rows. It then replays released `arci verdict` 3.0.0 on every
  prefix and runs three altered-copy checks.
- Privacy scan (`privacy_scan.py`) on a copy outside the home folder, archives and decoded bodies included.

## Wording

Never write that ARCI "catches" changes. Report the verdicts, rounds, counts and time for this
model on these 12 tasks under this margin. One project, one suite, one model, one real commit.
