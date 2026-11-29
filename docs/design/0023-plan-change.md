# 0023: `arci plan change`, what a check-change budget can and cannot decide

Record by the orchestrator, 2026-11-30. Decision D-43 in `plan/exec/v2/DECISIONS.md` on the
branch `v2/phase0`. This record adds a planner for 0019 (`arci check-change`). It changes no
statistic: the rule, the wealths, the looks and the exact projection are those of
`docs/STATISTICS_OUTCOMES.md` and `src/arci/suite_stats.py`, and the work limits are those of
the suite planner (`src/arci/planning.py`, `suite_plan`).

## Why

Agent runs are noisy: in 2026 work a single run of one setup moved SWE-Bench-Verified pass@1 by
2.2 to 6.0 points, and a power analysis there needed about 9 runs per arm for a 2-point effect
and 36 for 1 point (arXiv 2602.07150). Every check-change launch costs model time or money. A
user should learn before the first launch whether the budget they can afford can decide the
question at all, and how likely PASS, BLOCK and INCONCLUSIVE are under a stated scenario. The
default margin of `check-change` is 1/10: a 3-point loss is inside it, and the planner must make
that visible rather than let a PASS be read as "no loss".

## Decision

### Command

```text
arci plan change --tasks N --baseline-rate P --candidate-rate Q [--agreement A]
                 [--margin R] [--max-rounds K[,K,...]] ...
arci plan change --pilot CAMPAIGN_DIR [--margin R] [--max-rounds K[,K,...]] ...
   ... [--target-verdict PASS|BLOCK] [--target-probability P]
                 [--target-verdict PASS|BLOCK] [--target-probability P]
                 [--format markdown|json]
```

- **Dispatch.** `main()` routes an argument list whose first two items are exactly `plan` and
  `change` to this planner's own parser, before the existing `plan` probe runs (that probe uses
  `Path.is_file()` and would otherwise send `change` to the version-1 float parser), **unless**
  a file named `change` exists in the current directory: then the call goes to the existing
  `plan` exactly as in 2.5.0 (a released invocation such as `arci plan change --format json`
  with a sealed suite manifest named `change` keeps working), and the new planner is reached
  with `arci plan change` from another directory. Everything else goes to the existing `plan`
  unchanged: `arci plan --help`, `./change`, `-- change`, an option value that happens to be
  `change`. `arci plan change --help` prints this planner's help. Every existing `arci plan`
  call prints byte-identical output and keeps its exit status.
- **Rule.** Exactly the rule `check-change` would register for N tasks (`change.py` `_run`):
  alpha 1/20, margin `--margin` (a rational, default 1/10, with check-change's margin checks:
  0 < margin < 1 and PASS reachable with all ties within 100000 pairs), stakes {1/4, 1/2},
  max_errored_pairs at its default, and max_rounds each value of `--max-rounds`; without
  `--max-rounds` the one cap is check-change's default
  `max(ceil(400/N), ceil(min_pairs/N))`, where `min_pairs` is the all-ties PASS floor of the
  margin; `N >= 1` is checked first. Each cap must satisfy `1 <= K` and `N*K <= 100000`, and `check_rule_plan` must accept
  the rule; a cap it refuses is reported in its row as refused with its message (the other rows
  still print). Up to 8 cap values; each gives one row.
- **Scenario mode** (`--baseline-rate P --candidate-rate Q`, rationals or decimals in [0, 1]):
  every task has the same joint law. Without `--agreement` the arms are independent per task
  (minus = P(1 - Q), plus = (1 - P)Q, the model of STATISTICS_OUTCOMES "Operating
  characteristics"); with `--agreement A` the law is `homogeneous_suite_law(P, Q, A)`.
  Rates, agreement and target probability are parsed exactly; spellings longer than 4000 characters in any form are refused with exit 3 and `rate spelling exceeds 4000 characters`.
  `--candidate-rate` may be repeated (up to 4 values); each value gives one block of rows.
- **Pilot mode** (`--pilot CAMPAIGN_DIR`): a finished check-change campaign directory.
  - **Verification**, each failure a refusal: `plan.json`, `rule.yaml` and `rule.sha256` exist
    and agree (the rule digest of the rule file equals `rule.sha256` and `plan.json`), and the
    rule has `fixed_before_runs: true`. Round directories `round-001` to `round-NNN` are
    selected by their number and must be contiguous from 1; discovery is excluded. Snapshot
    paths are derived from the supplied campaign directory (`round-NNN/baseline.*` and
    `round-NNN/candidate.*` of the format in `plan.json`), never taken from a decision, so a
    decision copied from another campaign cannot point back at its donor. For each round in
    order, its decision verifies with `validate_seal`, names the registered rule digest,
    evaluates exactly the rounds 1 to that round, and equals a replay with `decide_outcomes` on
    the derived snapshots with its actual predecessor (`previous_sha256` matches the previous
    round's decision). The campaign must be finished: the last decision is PASS or BLOCK, or
    INCONCLUSIVE at the registered cap, with at least two evaluated rounds, and `verdict.txt`
    ends that campaign with the same `VERDICT:` line and contains no `VERDICT: ERROR`.
    Cancellation matches only the complete line `ERROR: the campaign was cancelled, so there is no verdict.` on its own.
    After that verdict the transcript must end with the complete released
    assumptions block and the `Files in` index, including the final newline. A `--plan-only` campaign is refused.
    The index must exactly match the files currently present in released writer order, and all required launch files must exist.
    `check-change` signal handling is that of 2.5.0 (record 0024): a signal during or after the
    file index may leave no cancellation line. The pilot is refused whenever the index is
    incomplete; a campaign interrupted after its complete index is accepted, and its sealed
    evidence is then complete.
    Pilot verification refuses duplicate JSON keys at any depth in every JSON document and JSONL row it reads.
    A rule-loader refusal reports a fixed reason and a schema field or root location, with unknown names and input values redacted.
  - **Laws.** For task t with counts c = (minus, zero, plus) from the last decision's `tasks[]`
    and s = minus + zero + plus (errored pairs are not in c; each task's errored count and s
    are printed), three blocks of rows are printed:
    1. **plug-in**: c / s per task; refused when any task has s = 0;
    2. **add-one**: (c + 1) / (s + 3) per task, componentwise;
    3. **pooled**: every task gets sum(c) / sum(s), labelled "observed-pair-weighted
       homogeneous scenario".
  - **Printed with the pilot blocks, always:** "Every projection assumes future pairs that are
    error-free, independent and drawn from the same per-task laws in every round. Add-one
    smoothing pulls each task toward one third each; pooling removes the differences between
    tasks. Neither measures the uncertainty of a small pilot, nor the selection in a pilot that
    stopped at a verdict. The pilot campaign cannot itself become the decision: a decision needs
    fresh runs under a rule fixed before them."
  - N is the pilot's task count; `--tasks`, if given, must equal it.
- Planner output is ASCII; unavailable Markdown table entries use `n/a`.
- **Output per row:** cap K; the probabilities of PASS, BLOCK and INCONCLUSIVE (exact fractions
  in JSON, six truncated decimals in Markdown, as `render_suite_plan` does); expected launches
  `1 + 2 * expected_pairs / N` and the largest launch count `1 + 2K` (one unscored baseline
  discovery launch, then two fresh launches per evaluated round); the floors
  `earliest_pass_round`, `earliest_block_round`, `never_differs_pass_round`. A row whose
  enumeration is over the work limit has null probabilities and expected launches, keeps
  `max_launches = 1 + 2K`, its floors, and its `status` message. When a derived law alone exceeds the
  8192-bit denominator budget, JSON reports `laws: null`.
  Measure each law by the bit length of the least common multiple of its three denominators.
  The input rates and agreement still
  identify the law. A cap whose rule is refused
  (structurally unregistrable) is listed separately under `refused_caps` with the message.
- **Target.** `--target-verdict V` with `--target-probability T`, T in (0, 1], default 4/5.
  For each scenario separately, comparing exact fractions, over the registrable caps:
  `reached` with the smallest cap whose P(V) >= T when every smaller registrable cap was
  enumerated; `undetermined` when a cap that was not enumerated (over the work limit) lies
  below the first reaching cap, or when no enumerated cap reaches T and any registrable cap was
  not enumerated; `not reached` only when every registrable cap was enumerated and none
  reaches T, printed exactly as "No listed cap reaches P(V) >= T under this scenario; the
  largest tried needs at most L launches." The planner never extrapolates beyond the listed
  caps.
- **Margin line**, always printed: "PASS under this rule supports a mean loss in pass
  probability strictly below M percentage points across the registered tasks, at the stated
  error rate. A loss of exactly M or more counts as a wrong PASS. A smaller loss can end in
  PASS." with M the margin in percentage points.
- **Work limits.** The admission estimate of `suite_plan` (denominator bits at most 8192,
  packed bit-operations at most 10^11, boundary states at most 10^8) is factored into one
  function used by both planners and applied before any enumeration.
- **Refused, exit 3** (the exit status of every existing `plan` refusal): rates outside [0, 1];
  an agreement the two rates make impossible; `--pilot` together with any rate option; neither
  mode; `--tasks` missing in scenario mode; a cap below 1, more than 8 caps, more than 4
  candidate rates; a target probability outside (0, 1]; a margin check-change would refuse; a
  pilot directory that fails verification.
- **Exit status:** 0 when the plan printed (even when no cap reaches the target or a row is
  over the work limit), 3 on refusal, 2 on an argparse usage error. No other status.
- **JSON schema** `arci.plan.change.v1`: `rule` (alpha, margin, stakes, n_tasks, caps),
  `mode` (`scenario` or `pilot`), `scenarios[]` each with its label and `rows[]` each with `cap`,
  `PASS`, `BLOCK`, `INCONCLUSIVE`, `expected_launches`, `max_launches`, `floors`, `status`,
  plus `target` and `assumptions` (the sentence of `suite_plan`, with "cells" read as tasks).

### Recipes

`docs/recipes/plan-change.md`, and the first step of `check-change.md` and
`claude-plugin-eval.md`: run `arci plan change` before the first launch, with the user's task
count and an honest guess of the pass rates, then pick the cap.

## Acceptance items

1. For four of the five rows of STATISTICS_OUTCOMES "Operating characteristics" (50 x 3,
   50 x 8, 100 x 1, 200 x 2; scenario mode, independent arms, P = 9/10 and Q = 9/10 or 7/10)
   the planner's exact fractions equal those of `operating_characteristics` called directly,
   and rounded to three decimals they equal the documented values. The 50 x 1 cap is reported
   as refused by `check_rule_plan` (that table row is the first look of a longer registration,
   as the document says).
2. Pilot mode on a stored fixture campaign gives plug-in laws that equal a separate recount of
   the decision's task counts; add-one and pooled laws equal their formulas; a task with s = 0
   refuses the plug-in block.
3. Target status `reached`, `not reached` and `undetermined` are each tested, including a grid
   with a skipped cap, an all-skipped grid, and exact equality P(V) = T.
4. Rows over a work limit print floors and the limit message; a test shows the limit is
   enforced before any enumeration.
5. Every refusal is tested once and exits 3.
6. Every existing `arci plan` invocation in the test suite prints byte-identical output and
   keeps its exit status; `arci plan --help`, `arci plan ./change` (a suite file) and
   `arci plan -- change` reach the existing planner; the suite planner's refactor of the
   admission estimate changes no output.
7. The margin line is printed in every Markdown output and present in JSON.
8. Pilot refusals, each tested: an altered decision file, a broken predecessor chain, a
   snapshot whose digest differs, a decision transplanted from another campaign, a
   `--plan-only` campaign, an ERROR campaign, an unfinished campaign with a later round
   directory, a pilot with one evaluated round.
9. Launch formula: six all-tie tasks at cap 67 give 84 evaluated pairs, expected launches 29
   and largest launch count 135.
10. The default cap equals check-change's default for the same N and margin (tested at N = 6
    with margins 1/10 and 1/100; the latter gives 142 rounds).

## What may and must not be said

- May: "Before spending, `arci plan change` shows how likely PASS, BLOCK and INCONCLUSIVE are
  for a budget, under a scenario you state or from a pilot."
- Must not: that the plan is a guarantee or a measurement; that a PASS shows no loss (it
  supports a loss strictly below the margin, at the stated error rate); that the planner
  predicts a real agent.

## Not in this record

Planning for an unequal number of runs per arm, costs in money, and choosing the margin for the
user.
