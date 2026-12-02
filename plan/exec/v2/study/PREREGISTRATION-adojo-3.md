# Registration, study AgentDojo-3: the real commit again, with fresh servers and with a shared server

Registered 2 Dec 2026, before any AgentDojo-3 launch. Pushed to `v3/adojo-3` before the first campaign.

## Why this study exists

[AgentDojo-2](RESULT-adojo-2.md) gave real commit `462c88d` against its parent `5cea589` a PASS at round 6
when every task run had its own freshly started model server. [AgentDojo-0](RESULT-adojo-0.md) had left the
same commit INCONCLUSIVE after 30 rounds on a shared server. Each ran once. This study runs both set-ups
again, one after the other, to see whether each observation repeats. It changes nothing in either harness.

## What is run, in this order

| Label | Baseline | Candidate | Server | Harness | Cap | Errored-pair limit (ARCI default) |
|---|---|---|---|---|---:|---:|
| C-FRESH | `base` (`5cea589`) | `cand` (`462c88d`) | a fresh `ollama serve` for every task run | AgentDojo-2's, unchanged | 20 | 3 |
| C-SHARED | `base` | `cand` | one `ollama serve` started for the campaign and shared by all its runs | AgentDojo-0's, unchanged | 20 | 3 |

Everything else is as in those two studies: AgentDojo v1.2.1 banking, the 12 tasks, the model
`gemma4:12b-mlx-ctx32k` on Ollama 0.32.14, the grading rule, the 600-second deadline, and released
`agent-reliability-ci==3.0.0` `check-change` with margin 1/10 and alpha 1/20 (`uvx --offline`). The study
root holds byte-identical copies of the two harnesses; their file hashes are
[expected-fresh-harness.json](adojo-3/expected-fresh-harness.json) and
[expected-shared-harness.json](adojo-3/expected-shared-harness.json), the same lists as in
[adojo-2/](adojo-2/) and [adojo-0/](adojo-0/). The revisions are the worktrees AgentDojo-2 used.
[run.sh](adojo-3/run.sh) is the driver.

The cap is 20, not 30, so that both campaigns end before the morning of 3 Dec: 41 launches take at most
about 3.9 hours with fresh servers and 2.9 hours with a shared one. **Start rule:** C-SHARED starts only if
C-FRESH has ended before 22:00 UTC on 2 Dec 2026; otherwise it is not run and the result says so.

## Planner projections

`arci plan change --pilot` on the two earlier campaigns
([fresh](adojo-3/plan-change-fresh.txt), [shared](adojo-3/plan-change-shared.txt)):

| Campaign | Pilot | P(PASS) by round 20 | Expected launches |
|---|---|---|---:|
| C-FRESH | AgentDojo-2's B-REAL (6 rounds) | 0.9997 from the observed per-task rates; 0.85 with add-one smoothing; 0.995 pooled | about 15 |
| C-SHARED | AgentDojo-0's A-REAL (30 rounds) | 0.001 to 0.016; INCONCLUSIVE 0.98 to 0.999 | 41 |

The shared projection assumes this server session behaves like AgentDojo-0's.
[AgentDojo-1](RESULT-adojo-1.md) found that two server sessions can behave differently, so it may not.

## Readings, fixed now

- **C-FRESH.** PASS: AgentDojo-2's verdict on the real commit repeated. INCONCLUSIVE at round 20: it did
  not repeat within the cap. BLOCK: it was contradicted. Beside the verdict: the new side's passes on tasks
  11 and 14 (6 of 6 each in AgentDojo-2), and the pairs that did not tie.
- **C-SHARED.** Reported as it comes out. PASS: AgentDojo-0's INCONCLUSIVE did not repeat in a new server
  session. INCONCLUSIVE: it repeated within the smaller cap. BLOCK: reported with its per-task table.
  Beside the verdict: the new side's passes on tasks 11 and 14 (7 and 1 of 30 in AgentDojo-0).
- **Side by side.** If C-FRESH is PASS and C-SHARED is not, the two earlier observations repeated in
  direction. If both are PASS, what remains from the earlier studies is that shared-server results differ
  between sessions. If C-FRESH is not PASS, AgentDojo-2's result is not established.
- No cause is claimed whatever happens: one model, one suite, one commit, two set-ups, each now run twice.
- Stopping round, launches, wall time, and the isolation record (as in AgentDojo-2) are reported.

## Recounts, before the result page

Recount A with each harness's own `recount.py`; a blind recount B (grades from copies with the outcome
removed, then released `arci verdict` replays on every prefix and altered-copy checks); the privacy scan on
a copy outside the home folder.

## Predictions (the orchestrator's)

C-FRESH: PASS between rounds 4 and 10. C-SHARED: more likely PASS than not (a new session started cold
may behave like the fresh servers, as AgentDojo-1's did on task 2); if it is INCONCLUSIVE, tasks 11 and 14
fail on the new side as in AgentDojo-0.

## Wording

Never write that ARCI "catches" changes. Report verdicts, rounds, counts and time.
