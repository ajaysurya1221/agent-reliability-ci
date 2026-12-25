# Roadmap

v0.1 proved one thing: a measured regression becomes an executable, reduced failure case, for
Python agents. v0.2 extends that to any program that speaks MCP over stdio. v0.5 adds System One
decisions made by command agents, and v0.6 makes the documented Jev workflow ready for day one, and
v0.7.0 runs it against Jev and publishes an intent-routing calibration audit, and v0.8.0 ships
the onboarding path (PyPI, `arci demo`, `arci.yaml` and `arci init`) whose target, a first
experiment in ten minutes, is measured by `docs/measurement/ttfv-protocol.md` and not yet
established by cold-reader receipts. v1.0.0 adds `trace-check` and `triage`. v2.0.0 adds
multi-task suites with a sequential decision rule and the LangChain adapter, v2.1.0 adds
tool outcomes in suite reports and a clean model swap in the quickstart, and v2.2.0 adds
a verdict from pass/fail outcomes another tool produced. v2.3.0 adds a result from local
Claude Code and Codex session logs through `arci logs` and `realornoise`.

## Done in v0.2

The out-of-process boundary: command agents (any subprocess) behind a harness-owned stdio MCP
boundary, with record, replay, budgets and fault injection; a bridge that serves any python toolset
as an MCP server; a real local-LLM example. See docs/REAL_AGENTS.md and
docs/design/0002-out-of-process-boundary.md.

## Done in v0.3 and v0.4

`interval_method: newcombe`, and pre-registered `looks` with equal Bonferroni spending.
For v1 experiments, alpha-spending functions or confidence sequences are not planned unless the
Bonferroni cost proves too high in practice; v2.0.0 suites use a separate sequential rule (see
below).

## Done in v0.5

The command-agent boundary also serves `POST /v1/systemone`, keeps the real TypeSafe key out of the
agent, and records, perturbs, minimises and replays decisions. It supports seeded fixtures for CI
and a real Jev upstream. See docs/DECISIONS.md and docs/design/0003-decision-boundary.md.

## Done in v0.6

Day-one readiness: gateway path prefixes, tolerant vendor-shaped responses, preflight receipts,
parent-paced live runs, token/cost reporting, raw upstream snapshots, a pinned JavaScript SDK agent,
and release/write-up guidance. These behaviours were initially fixture-tested from vendor
documentation.

## Done in v0.7.0

The pre-registered day one ran against the direct Jev endpoint on 2026-10-03; see
[the committed results](results/jev/README.md). A pre-registered intent-routing calibration audit of
the decision model is published in [results/jev-calibration](results/jev-calibration/README.md)
(protocol: `bench/jev_calibration/PROTOCOL.md`). The gateway route, provider rate limits under load
and billed spend remain unverified.

## Done in v0.8.0

The onboarding release: the PyPI package and `uvx --from agent-reliability-ci arci demo`, the
`arci.yaml` descriptor with its generated JSON Schema, `arci init`, the smoke-design notice, the
current directory on the child import path, the CI install matrix and release workflow, the
measurement protocol, and the README's first screen. Also released: `arci plan`, opt-in
`arci report --pass-k` and the platform-portability fixes that had been on `main` since v0.7.0.
See [CHANGELOG.md](../CHANGELOG.md).

## Done in v1.0.0

`arci trace-check` compares selected recorded views across compatible native
stores. `arci triage` selects representative paired candidate failures from one
native store and shows containing-event/tool context without manual JSONL
inspection. Triage retains the complete statistical gate and its exit code;
trace drift does not redefine success or replay. See the [triage recipe](recipes/triage.md)
and [cross-run comparison recipe](recipes/trace-check.md).

Both commands are new in v1.0.0; v0.8.0 does not contain them. Independent agent
QA is distinct from human adoption and retention, which remain unmeasured.
Importers and snapshot-update workflows remain proposals.

## Done in v2.0.0

Suite experiments (`arci-suite/1`): a grid of tasks by fault conditions, run in balanced
rounds, decided by two one-sided betting tests in exact arithmetic
([STATISTICS_SUITE.md](STATISTICS_SUITE.md), design record 0011). The LangChain
`create_agent` adapter behind the optional extra `agent-reliability-ci[langchain]`, with
`arci init --langchain` and the [LangChain recipe](recipes/langchain.md) (design record
0012). Fault accounting in reports, `arci report --format html`, an optional pull-request
comment from the Action, and an exact calibration bench for the suite rule. One pre-registered
study on two local models, which ended in BLOCK at round 1 (run 1 of the order-desk study).
Every v1 record, command and exit code is unchanged. See [CHANGELOG.md](../CHANGELOG.md) and design record
0013.

## Done in v2.1.0

Tool outcomes in suite reports. A model comparison in the quickstart that changes only the
model ([model-swap recipe](recipes/model-swap.md)). The second pre-registered run of the
order-desk study, and a write-up of both runs with the correction to run 1's first write-up
([results/order-desk-study.md](results/order-desk-study.md)). See design record 0014.

## Done in v2.2.0

A verdict from pass/fail outcomes another tool already produced: `arci verdict`,
`arci verdict-rule` and `arci verdict --example`, reading Inspect AI JSON logs, pytest JUnit
XML, and CSV/JSONL, with `--previous` to add rounds later and a `fixed_before_runs`
declaration that labels a verdict descriptive or bound-claiming
([verdict recipe](recipes/verdict.md), design record 0015). The suite decision loop was
extracted into `walk_rounds`, shared with suites, no behaviour change. Not in 2.2.0: reading
an Inspect `.eval` file directly, promptfoo, the GitHub Action's verdict mode, and HTML
output for imported outcomes.

## Done in v2.3.0

`arci logs` and the `realornoise` distribution read existing Claude Code and Codex logs
and return REAL DROP, NO DROP or CANNOT TELL for recorded daily measures. The method,
`arci-logs/1`, is observational and separate from trial verdicts. It includes a generated
example, Markdown/JSON/HTML output, a Claude Code plugin and a Codex skill.
[The recipe](recipes/logs.md), [statistics](STATISTICS_LOGS.md),
[record 0016](design/0016-logs.md) and [self-check](results/logs-selfcheck.md) give the
assumptions and measured limits under correlated days.

## Done in v2.4.0

`arci-logs/2` compares the setting used most after the split, can keep daily counts beyond
vendor retention, gives a best-case test date for short histories, lists bounded client
versions and prints the worst wrong-REAL-DROP rate measured in the self-check
([record 0017](design/0017-logs-2.md), [recipe](recipes/logs.md)).

## Done in v2.4.1

Fixes, a changed plugin skill, updated Action pins and documents: no new command, option,
record field or exit code. The tool server for Python
toolsets replaces `state.json` whole; at the end of a command trial the boundary waits for
its MCP tool server when waiting can change what is graded; and a run with `--keep` reads a
kept table again when another run put it in place during the read. The Claude Code
plugin's skill is an instruction to Claude, in plugin version 2.4.1. See
[CHANGELOG.md](../CHANGELOG.md) and [record 0018](design/0018-v2.4.1-release.md).

## Done in v2.5.0

`arci check-change` registers a rule before running two test commands in fresh paired rounds.
Use `--format promptfoo` for fresh promptfoo runs or `arci convert --from promptfoo` for saved JSON.
The [recipes](recipes/eval-tools.md) cover promptfoo, DeepEval, Opik, MLflow and Langfuse.
See [CHANGELOG.md](../CHANGELOG.md) and [record 0021](design/0021-v2.5.0-release.md).

This list ends here. For 3.0.0 and later, see [CHANGELOG.md](../CHANGELOG.md).

## Next

Nothing is scheduled. Since v2.1.0, the maintainer takes up an item when someone who would use
it asks for it or a recorded run shows the need. In 2.5.0, the maintainer made an exception
and chose `check-change` and the five evaluation-tool routes before any outside request.
`arci compare` is a second exception, made on 25 December 2026. Nobody had asked for it.

Design record 0014 lists what is not in 2.1.0: interrupts and human-in-the-loop steps (one
reader asked; the adapter still rejects them), async agents, compound fault conditions,
stronger bets near the margin, and every item design record 0013 lists as not built for
suites (`minimize`, `bundle`, `replay` and `trace-check` for suite stores, JUnit for suites,
tools with injected arguments, MCP clients other than ARCI's own revision, and command-agent
suites beyond what the schema already allows, which are untested end to end). There is one
framework adapter, for LangChain. For imported outcomes, design record 0015 deferred reading an
Inspect `.eval` file directly, promptfoo, the GitHub Action's verdict mode, and HTML output.
Conversion of promptfoo JSON to JSONL shipped in 2.5.0, and `arci convert` reads `.eval` files since
3.8.0.

Record 0017 leaves open one pre-stated streak check in place of the three variants reported
by the self-check, an unknown split date and repeated daily looks with a stated error rate.
It also leaves out scans over split dates, comparisons of two models, a range for the change,
other coding agents, OpenTelemetry input, a public tracker, real-machine Windows checks,
older log formats, usage-limit and cost measures, and sending data anywhere. Keeping days
is now built; the streak check itself is unchanged.

On compound fault conditions: a condition can already list several faults (`faults:` in
`arci.yaml`, applied together in order), in v1 and in suites. What 2.1.0 does not have is a
suite example or a study that registers one; the quickstart's conditions hold at most one
fault each.

## Earlier candidates (last revised for v0.8.0, October 2026; none is scheduled)

1. **Per-request pacing through parent IPC**, replacing the documented divide-by-k trial-start
   approximation for agents that make several decisions per trial.
2. **Counterfactual replay of recorded decisions**, if agent-path dependence can be represented
   without overstating what a re-perturbed recording proves.
3. **Extend the published intent-routing calibration audit** to labelled coding-agent permission
   decisions, with a separate protocol and explicit limits.
4. **System One emulator over a local model via `system-one-adapter`**.
5. **Streamable HTTP transport** and several MCP servers per trial.
6. **Importers**, split into analysis-only and replay-capable, built only from authentic versioned
   fixtures: OTLP GenAI spans, Claude Code `stream-json`, Codex `--json`.
7. **Cohort localisation** (spectrum-based scoring of step signatures across all passing and
   failing trials), and minimisation of injected context and recorded history.
8. **Task-clustered aggregation** across many tasks (average within task, then within family).
   v2.0.0 suites took a different route: balanced rounds over a grid of tasks by conditions.
9. SQLite index and resumable runs, and a growing perturbation library (reordered results,
   misleading tool output, latency, crash-after-checkpoint). The HTML report on this list
   shipped in v2.0.0.

## Known limits of v0.1

The section ["What it does not do"](REFERENCE.md#what-it-does-not-do) of the reference describes the
project's limits. Design records
0013 and 0014 cover suites, and the [3.0.0 release record](design/0024-v3.0.0-release.md)
covers the plugin-eval route and change planning. The four limits below have held since v0.1.

- The tool boundary only sees what goes through it. An agent that touches the filesystem or the
  network directly is outside the contract; a fresh working directory is not a sandbox.
- Deterministic replay is guaranteed for seeded, fixture-backed agents. A live model is not
  replayable token for token; what replays is the tool boundary.
- Hashes are integrity checks, not signatures.
- Trace divergence shows where two runs part ways. It is evidence for a cause, not proof of one.
