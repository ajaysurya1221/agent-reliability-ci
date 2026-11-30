# 0022: a verdict on a plugin or skill change from `claude plugin eval`

Record by the orchestrator, 2026-11-30. Decision D-43 in `plan/exec/v2/DECISIONS.md` on the
branch `v2/phase0`. This record extends 0019 (`arci check-change`) and 0020 (convert, never
rename) without changing either. Facts about `claude plugin eval` come from its real output in
`tests/unit/integrations/real/claude_plugin_eval/` (README there), made on 2026-11-29 with
Claude Code 2.1.322, and from its help text and documentation page
(https://code.claude.com/docs/en/plugin-evals, read 2026-11-29).

## Why

`claude plugin eval` runs a plugin's eval cases (prompts plus graders) with fresh Claude runs
and scores them. It compares a plugin only with no plugin (`--ablation with-without`), and its
exit status depends on an absolute per-case threshold; the with-minus-without delta never
changes it. A plugin or skill author who edits a skill wants a different question answered:
is version 2 worse than version 1 on the same cases, by more than a loss agreed beforehand?
ARCI answers that question with fresh paired rounds and a rule fixed before them. This record
makes `claude plugin eval` a test command of `check-change` and an input of `convert`.

Neighbours, stated on every page that describes this route: Anthropic's skill-creator has a
version comparison judged by a model; eval-bench (npm) compares a plugin's git refs with
repeated samples and a fixed delta threshold; MLflow 3.18 has an experimental paired
comparison of two runs. None of them is named as lacking anything.

## Decision

### The reader (`src/arci/importers/claude_plugin_eval.py`, new, READER `claude-plugin-eval/1`)

Input: the JSON written by `claude plugin eval --json PATH`.

- **Top level.** Must be a JSON object with `schemaVersion` the integer 1, `partial` the boolean
  false, `claudeVersion` a non-empty string, `startedAt` a non-empty string, `suite` an object
  and `cases` a non-empty list. JSON is parsed as in 0020 (duplicate keys and lone surrogates
  refused). Unknown extra fields are accepted (the page says fields may be added).
- **Suite.** `suite.plugins` must be a list of exactly one object with a non-empty string
  `name`; its `version` is read when it is a string. A plugin entry whose `problem` is
  `manifest_invalid`, `disabled_by_default` or `will_not_load` is refused: the plugin did not
  load.
  Only `identity_unverified` and `archive_not_probed` produce a notice with the code; every other non-null value produces only "plugin reported a problem ARCI does not recognise" in terminal and campaign reporting.
  `suite.ablation`, `suite.modelOverride`,
  `suite.judgeModel` and `suite.threshold` are read for the checks below.
- **Case definition digest.** For every case the reader computes
  `hash_record({name, promptMarkdown, timeoutSeconds, maxTurns, graders})`, where `graders` is
  the case's grader definitions as written in the file (`name`, `type`, `weight`, `config`,
  `graderMarkdown` and `arm` when present), in file order. Decimal numbers enter the digest as
  exact JSON numbers. Equal decimal values share one spelling in the digest, preserving every significant digit.
  The reader returns a map from case name to
  this digest. The digest covers only what the file exports: it changes when a prompt, a
  grader, a weight, a criterion or a limit changes, even under the same case name, but not when
  the contents of a file a grader refers to change (a `baseline` grader's `baseline_file`).
- **Arm selection.** A case's runs are `cases[].arms.with` or `cases[].arms.without`. The reader
  reads one arm, given by the caller: `with` (default) or `without`. A file whose cases hold a
  non-empty `without` arm is refused unless the caller names the arm (convert only).
- **Task id.** `cases[].name`, a non-empty string, exact. Two cases with the same name are
  refused.
- **Types, refused when wrong:** a run is an object; `error` is a string or null;
  `skippedPaidGraders` is a boolean; `aborted` is absent or an object whose `server`, `tool`
  and `reason` are strings (an explicit null is refused); `passed` is a boolean; `graders` is a
  list of objects each with a string `name`, boolean `passed`, boolean `scored` and, when
  present, a string `explanation`; `judgeVotes`, when present, is a list of booleans.
- **Grader inventory.** For each run, the scored grader results must match the case's grader
  definitions exactly once each by `name`, with equal `weight` and with `scored` as the
  definition allows (a grader excluded as with-only is `scored: false`). An unknown or
  duplicated grader name is refused. In a with-without export, only the without arm excludes
  a grader declared `arm: with-only` or a `tool_used` grader configured for `tool: Skill`.
  Only the top-level grader definition declares the arm. An `arm` key in `config` has no effect.
  Each case must have runs in its with arm; suite.ablation must be `none` for with alone and `with-without` when without also has runs.
  One-arm exports score all graders. A result's optional `withOnly` must agree with its definition.
- **Outcome of one run** (one element of the arm's list), in this order:
  1. `error` when `error` is a non-null string, when `aborted` is an object, when
     `skippedPaidGraders` is true (a skipped paid judge can show `scored: true` and no votes),
     or when no grader has `scored` true;
  2. `error` when any scored grader's `explanation` begins with `grader threw:` (Claude Code
     2.1.322 records a grader exception, for example a failed judge call, as `passed: false`
     with that explanation, no votes and no run error; counting it as a failure would let a
     judge outage on one side pass for a loss). This is checked before any vote rule;
  3. for every other scored `llm` or `baseline` grader, `judgeVotes` must be present with
     three booleans (Claude Code 2.1.322 asks the judge three times), refused otherwise; the
     run is `error` when the grader's `passed` differs from the majority of its votes;
  4. otherwise `pass` when every scored grader has `passed` true, and `fail` when any has
     `passed` false.
  - Consistency, refused on mismatch: for a run whose outcome is `pass` or `fail`, the run's own
    `passed` must equal (outcome is `pass`). `score` is not read.
  - A run that is `error` is a row with outcome `error`, not a refusal; ARCI's errored-pair rule
    then applies (0015).
- **Round.** Without repeats (every case's selected arm has exactly one run) rows carry no
  `round`. With repeats every case must have the same number of runs N, and the run at list
  position i carries `round = i + 1`. Unequal run counts are refused.
- **Recount.** `aggregates.casesTotal`, when present, must equal the number of cases. The run
  count is the length of the arm's list; the case field `runsPerCase` is the case's own setting
  and is not the count (`--runs 1` files show `runsPerCase: 3`).
- **Types.** `partial` must be a JSON boolean; `schemaVersion` an integer (a boolean is not an
  integer); `suite.threshold` is a JSON number. Compare thresholds and weights as exact decimal
  values.
- **Refused, with a fixed message naming the reason:** each item above; an empty `cases`; a case
  without the selected arm or with an empty one.
- Every `startedAt` uses `YYYY-MM-DDThh:mm:ss` (T or t), optional fractional seconds, and Z, z or ±HH:MM[:SS] (HH ≤ 23, MM and SS ≤ 59).
  Run instants and trace
  identities must each be unique across both arms of an export. Path identities use lexical
  normalization and equate the macOS `/private/tmp/` and `/private/var/` prefixes with `/tmp/`
  and `/var/`.
  Path-like traces must be absolute; compare both lexical and `os.path.realpath` identities after alias normalization and `str.casefold()`. Other identifiers, including `trace://` identifiers, compare verbatim.
  Trace identities catch accidental reuse. A deliberately respelled path (other case, a link, another mount) can escape this check, as 0019 says of check-change in general.
- **Also returned** for `check-change`: tool version (`claudeVersion`), run time (`startedAt`),
  the `startedAt` and `tracePath` of every run, plugin name and version, the suite digest,
  `suite.ablation`, `suite.modelOverride`, `suite.judgeModel`, `suite.threshold`.
- **Output rows** as in 0020: `task_id`, `outcome`, `round` where stated, `source_sha256`,
  `reader`, one canonical JSON line per row, in case order then run order. The rows contain no
  prompt, path, explanation or model name.
- Tested tool versions: 2.1.322. Another version is read, and the caller prints one notice line.

### `arci convert --from claude-plugin-eval` (extends 0020)

```text
arci convert --from claude-plugin-eval SOURCE.json --out OUT.jsonl [--arm with|without]
```

Same rules as 0020 (one source, one exclusive output, exit 0 or 3, the fixed sentence about
existing results). `--prompt` and `--provider` are refused with this source; `--arm` is
refused with `--from promptfoo`. Repeats give `round` fields. A with-without file is split by
running `convert` twice, once per arm; the printed lines say that both arms then come from one
run of `claude plugin eval` and that the pairing is by case and run position.
Print the pairing notice only when every case has both arms with the same number of runs.

### `check-change --format claude-plugin-eval` (extends 0019)

- `{out}` is replaced by a path ending in `.json`. The original is kept as
  `round-NNN/{arm}.json` (`discovery/baseline.json`); the snapshot is the conversion of the
  captured bytes, `round-NNN/{arm}.snapshot.jsonl`, sealed as `jsonl`, exactly as for promptfoo
  in 0020. `arci convert --from claude-plugin-eval` on a kept original reproduces its snapshot
  byte for byte.
- **Exit status.** Accepted: 0 only; then the whole file is validated. ARCI does not set
  `--threshold`; the file must show `suite.threshold` equal to the number 0. With threshold 0
  the case-score test cannot fail, so a failing run is a counted `fail` inside a launch that
  exits 0. Harness and API failures still make `claude plugin eval` exit 1. A file with another
  threshold ends the campaign with ERROR and the message names `--threshold 0`. Child status 1,
  2 (partial run: cost ceiling or rejected credential), 130, 143 and termination by a signal end
  the campaign with ERROR, as in 0019; the raw status is recorded. Cancellation of ARCI itself
  keeps 0019's behaviour.
- **Each of these ends the campaign with ERROR and starts no further launch:** a file with
  repeats (use `--runs 1`); `suite.ablation` other than `none` (use `--ablation none`; the
  baseline is the other version, not "no plugin"); `suite.modelOverride` or `suite.judgeModel`
  null or empty (use `--model` and `--judge-model`, so a model roll-out cannot pass for a plugin
  change), or different from what discovery saw; a tool version different from discovery's; a
  case whose definition digest differs from discovery's for the same case name (the prompts,
  graders, weights and limits must be the same on both sides and in every round); a case name
  discovery did not register (a structural error); a suite holding a `baseline` grader (its
  reference file is outside what the file shows, so the two sides could grade against
  different references; `convert` accepts it); a plugin name or version on one side different
  from that side's first file; a file-level `startedAt`, or any run's `startedAt` or `tracePath`,
  that denotes the same instant or path as any earlier file of the campaign on either side
  (discovery included; this also catches a candidate file that is a re-serialised copy of a
  baseline file); a file whose bytes equal any earlier file of the campaign; any reader
  refusal.
- A registered case missing from a valid file counts as one errored pair, as any missing task
  does in 0019. `suite.modelOverride` and `suite.judgeModel` are compared as the strings the
  file shows: equal aliases such as `haiku` show equal requests, not the same model build; the
  recipe says to pin a dated model id where the user has one.
- These checks catch reuse that the file shows. A file regenerated with fresh metadata, or
  answers served from a cache outside `claude plugin eval`, can escape them; the recipe says so.
- The plugin name may differ between the arms (a fork is a valid baseline).
- **Registration (0019 unchanged).** `plan.json` is complete and immutable before the first
  evaluated launch. For this format it gains `reader` (`claude-plugin-eval/1`), `scored_format`
  (`jsonl`), `tool_version`, `model`, `judge_model`, `case_digests` (case name to definition
  digest) and `baseline_plugin`
  (`[name, version]`), all from discovery. The candidate has not run at registration: its
  plugin name and version are written in its first launch record and must stay the same
  thereafter. For the other formats `plan.json` is unchanged.
- Acceptance tests cover candidate-first launch order (0019's registered arm order), `--plan-only`
  (no candidate launch, `plan.json` final), and `plan.json` bytes before and after round 1.
- After the released verdict block one line is printed: "Results from claude plugin eval
  VERSION, read by claude-plugin-eval/1. To check one: arci convert --from claude-plugin-eval
  round-001/baseline.json --out check.jsonl". An untested version adds the notice line.

### One table of foreign readers in `change.py`

The promptfoo branches of 0020 become one table keyed by format, each entry giving the file
suffix, the accepted exit statuses, the snapshot function and the per-file checks. promptfoo's
behaviour, messages and files stay byte-identical; every existing test passes unmodified.
Promptfoo and JUnit use the 2.5.0 timestamp comparison, including its normalization of offset overflow.

### The recipe (`docs/recipes/claude-plugin-eval.md`)

The three live `inconclusive-few` examples show 16 tasks and a final INCONCLUSIVE at the registered cap of nine rounds.

The worked example is `examples/plugin_eval/verdict-explainer-v1/`, `-v2/` and `-v3/`: one
skill that explains a pasted ARCI verdict, six eval cases (two each for PASS, BLOCK and
INCONCLUSIVE), regex graders and one model-judged grader. Version 2 adds one line to the skill
("Keep the whole reply under 15 words."), the kind of change the 23 Apr 2026 postmortem
describes; in the real runs of 29 Nov 2026 it passed every case in three rounds. Version 3
trims the skill by deleting its INCONCLUSIVE rule; in three real rounds it failed both
INCONCLUSIVE cases every time. The page shows, in order: `arci plan change` (0023) first, then

```text
arci check-change --format claude-plugin-eval \
  --baseline "claude plugin eval ./verdict-explainer-v1 --runs 1 --ablation none --threshold 0 --model haiku --judge-model haiku --no-publish --trust-plugin --max-cost-usd 0.5 --json {out}" \
  --candidate "claude plugin eval ./verdict-explainer-v2 --runs 1 --ablation none --threshold 0 --model haiku --judge-model haiku --no-publish --trust-plugin --max-cost-usd 0.5 --json {out}"
```

and says: each launch runs Claude on the user's own account and costs money; `--no-publish`
keeps the report off claude.ai; `--trust-plugin` is for plugins the user wrote; the eval cases
and graders must be the same in both folders (the suite-digest check refuses anything else).
Spend: the planner's largest launch count (with 6 cases and check-change's default cap, 1 +
2 x 67 = 135 launches) times the `costUsd` one launch printed is an estimate, not a ceiling.
`--max-cost-usd` applies to each launch separately and `claude plugin eval` checks it before
starting each run, so a run in flight can overrun it. The page shows passing the planner's
chosen cap to `check-change` with `--max-rounds`.

## Acceptance items

1. On every real file the reader's rows equal a separate recount from the raw JSON. Rows are
   pinned by `(case, position, outcome)` for every real file, including all 18 rows of the
   three-repeat file and both six-row arms of the with-without file. Each row's
   `source_sha256` equals a separately computed SHA-256 of the original bytes and its `reader`
   is `claude-plugin-eval/1`.
2. Each refusal of the reader is tested one by one on an edited real file, including: schema
   version 2, `partial` true, two plugins, a plugin `problem`, a duplicate case name, a run whose
   `passed` contradicts its graders, unequal run counts, each wrong type of the Types item.
   Each `error` mapping is tested as a successful conversion with an `error` row: run error,
   abort object, skipped paid graders (with a scored judge and no votes), no scored grader, a
   vote-less `grader threw:`, judge votes against `passed`; a genuine majority FAIL gives
   `fail`; `scored: false` beside a genuine scored pass gives `pass`; an explicit
   `aborted: null` and a scored judge without votes (no exception, not skipped) are refused. Synthetic edits are
   labelled as such, apart from the scrubbed real files.
3. Golden vector: one real file's snapshot bytes are pinned in a test.
4. `convert` writes the same bytes every time; each refusal exits 3 and writes nothing; `--arm`
   splits a real with-without file into two files with equal ids. `convert.py`'s neutral JSONL
   writer takes the reader name as a parameter (it is promptfoo's today).
5. `check-change --format claude-plugin-eval` with stub commands that copy real files: decisions
   name `*.snapshot.jsonl` and seal them as `jsonl`; `arci verdict` by hand on the snapshots
   reproduces counts, stopping round and exit status; `convert` on each kept original equals its
   snapshot. One real threshold-0 file with a failed scored run is kept as `fail` from a launch
   that exited 0.
6. Each ERROR condition of the check-change section is tested once (threshold not 0, threshold
   `false`, repeats, ablation not none, model or judge missing or changed, tool version changed,
   suite digest changed by one grader's criteria under the same case name, a grader removed,
   a case added that discovery did not register, a suite with a `baseline` grader, a registered
  case missing from a file (errored pair, not ERROR), plugin identity changed on one side, repeated file `startedAt` on the same side and across
   sides, a re-serialised baseline copy as candidate, repeated run `startedAt` or `tracePath`,
   repeated bytes, child exit 1, 2 and a signal) and starts no further launch.
7. promptfoo behaviour is unchanged: the existing promptfoo and check-change tests pass
   unmodified; `plan.json` for `junit`, `csv`, `jsonl` and `promptfoo` is byte-identical to
   2.5.0 for the same inputs.
8. End to end once with real `claude plugin eval` runs of the example plugin (orchestrator,
   outside CI, cost ceiling per launch), transcript kept private; CI uses the stored files only.
9. The committed real files contain no home path, user name, e-mail address, trace path or
   prompt text beyond the example's own (a test greps for them).

## What may and must not be said

- May: "ARCI reads `claude plugin eval` results and gives a verdict on version 1 against
  version 2 of a plugin on the same cases, from fresh paired rounds and a rule fixed
  beforehand."
- Must not: that ARCI tests plugins (the user's cases and graders do); that `claude plugin
  eval` lacks statistics or comparison (it has a with-without delta); that ARCI is the only or
  first tool comparing plugin versions (skill-creator and eval-bench do).
- A model-judged grader makes the label depend on the judge; the page says to pin
  `--judge-model` and that the verdict is about the whole pipeline (0015 condition (f)).

## Not in this record

The `without` arm as a check-change baseline, a provenance record, a GitHub Action mode, and a
skill that runs this for an agent (D-43: later).
