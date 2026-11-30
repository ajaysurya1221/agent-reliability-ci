# Results: a prompt regression in a local LLM agent

[Study results and registrations](../STUDIES.md) · [Research on testing harness changes, 29 Nov 2026](../research/2026-11-29-harness-change-needs.md)

Exploratory evidence from one machine (Apple M5 Pro, 24 GB), one small local model
(`qwen3.5:4b-mlx` through Ollama, temperature 0.7, loopback only, zero API cost), one task. Read it
as a worked example of the method, not as a benchmark.

**The experiment.** `examples/ollama_mcp_agent`: a real tool-calling agent behind the MCP boundary,
on the inventory task from `examples/retry_agent`, with `tool_timeout` injected on the first
`reserve` call. The two arms differ by ONE sentence of the system prompt: A says "Retry a failed
tool call up to three times before giving up"; B says "Never call a tool twice; if a tool fails,
carry on with the next step."

## The four runs, including the two that were invalid

| Run | N per arm | A | B | Verdict | What happened |
|---|---:|---:|---:|---|---|
| 1 | 30 | 17/30 | 15/30 | INCONCLUSIVE, and meaningless | All 28 failures shared ONE fingerprint that was not the injected fault. The recorded trace showed the model calling every tool with `{}`: the toolset bridge advertised tools with no parameters. A harness bug, found by the failure clusters and the trace in minutes. Fixed. |
| 2 | 30 | 29/30 | 23/30 | INCONCLUSIVE | A 20-point gap, visible by eye, with 6 of B's 7 failures on the `reserve:timeout` fingerprint, and still not decidable: bounds on the difference [-0.45, +0.11]. This is the README's warning about small N, on a real agent. |
| 3 | 400 | 172/182* | 143/183* | ERROR (invalid) | The local model server died at pair 182 of 400, so 435 trials "crashed" on connection refused; separately, one trial hit a shutdown race in the harness and was an ERROR, which is what invalidated the run. Both led to fixes: agents can now report an infrastructure failure (exit 75 => ERROR, never FAIL), and the race is gone. *Counts among trials where the agent actually ran. |
| 4 | 400 | 376/400 (94.0%) | 308/400 (77.0%) | **INCONCLUSIVE** | Clean: no ERROR trials, model server up throughout, nothing else on the machine. 68 of B's 92 failures are on the `reserve:timeout` fingerprint; B calls `reserve` 0.56 times per trial against A's 0.82, so it really does not retry. Bounds on the difference: [-0.2445, -0.0921]. BLOCK needs the upper bound below -0.10. It missed by 0.008. |

Run 4 lists runs 1 to 3 in its sealed manifest's `prior_runs`, as the discipline in
`docs/STATISTICS.md` requires. Reports: `ollama-run1-n30-bridge-bug.md`, `ollama-run2-n30.md`,
`ollama-run3-n400-invalid.md`, `ollama-run4-n400.md`.

## What this shows

- A one-sentence prompt edit that passes a manual try can cost about twenty points of reliability
  under a single transient tool fault.
- N=30 could not confirm it, and under the pre-registered rule neither could N=400: a 17-point
  observed drop is INCONCLUSIVE by a hair. We report that, and we do not re-run until it blocks.
  For scale only (NOT the gate, not pre-registered): an ordinary Wald 95% interval for the same data
  is [-0.217, -0.123], which lies entirely below -0.10. The gap between those two
  answers is the cost of the v0.1 gate's conservatism (per-arm Clopper-Pearson plus Bonferroni), and
  it is why a tighter exact test for the margin is now first on the roadmap: with real agents,
  every trial costs model time.
- Re-analysed under `interval_method: newcombe` (added in v0.3 because of this run, validated by
  exact enumeration, see docs/STATISTICS.md), the same 376/400 vs 308/400 gives bounds
  [-0.2178, -0.1225]: BLOCK. This is a re-analysis for illustration. The sealed verdict of run 4
  remains INCONCLUSIVE, because its manifest froze the Clopper-Pearson rule before the run; choosing
  the method after seeing the data is exactly what the discipline forbids.
- Twice the experiment was wrong rather than the agent (a bridge bug, a dead model server). Both
  times the clusters and traces said so quickly, and both times the tool now says so by itself.

The seeded retry demo's own gate reports (the README's headline 192/200 vs 132/200) are in
`retry-demo-n200.md`.

## The live Jev runs

The triage agent against the real System One endpoint (2026-10-03, `jev-1.13.0`): six
pre-registered runs, one exploratory clean run and one invalid attempt, each with its sealed store,
in [jev/README.md](jev/README.md).

## The calibration audit of the decision model

A pre-registered audit of `jev-1.13.0` on CLINC150 (with out-of-scope queries) and Banking77,
26,140 requests, every number re-derivable from the committed hash-chained records:
[jev-calibration/README.md](jev-calibration/README.md).

## The guardrail experiment

The pre-registered guardrail experiment (frontier-scout's tool-call guard under decision faults,
against the live endpoint), with its sealed stores, preflight receipt, minimised and replayed
failure, and a write-up generated from the committed evidence:
[guardrail/README.md](guardrail/README.md).

## The order-desk study's raw stores

The sealed suite stores behind [order-desk-study.md](order-desk-study.md), all three runs, with
the exact command to re-derive each decision from a clone:
[order-desk-study/README.md](order-desk-study/README.md).

## The log-signals study

One study describes how a reasoning measure and an attribution share line up in public Codex
sessions (`docs/results/log-signals-study/`). It is a description. It does not validate these
measures against any outcome.

[The result page](log-signals-study/README.md) ·
[the data notice](log-signals-study/DATA.md) ·
[the note that ended the first registration](log-signals-study-first-registration-ended.md)
