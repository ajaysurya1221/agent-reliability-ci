# Audit saved evaluations

Install the command with Python 3.11 or newer.

```sh
python -m pip install agent-reliability-ci==3.16.0
```

The timing example uses [files shipped with v3.16.0](https://github.com/ajaysurya1221/agent-reliability-ci/tree/v3.16.0/examples). The two-file example uses synthetic data from the same release, linked below. Run from the repository root or substitute your own saved files. The CLI works locally and makes no requests to agents or APIs.

## Try a synthetic timing problem

```sh
arci audit examples/audit/attempt-drift.csv --margin 1/10
```

The [30 synthetic trials](../../examples/audit/attempt-drift.csv) cover the same
ten tasks three times. All ten pass on the first attempt and fail on the second.
The third has six errors. Twelve consecutive timeouts receive three different
grades, and one task changes checksum. The example deliberately mixes these
problems. They trigger all four round and timing checks after Holm adjustment.

Start by checking the task revision and the timeout grading policy. Then look at
the order of collection. Of the 18 within-task pairs with two grades, 14 disagree
(77.8%). On a grid this small, the default paired rule could not establish a
ten-point margin even if all pairs tied. This is a planning observation. The
audit never decides whether to release a change.

## Compare two recorded evaluations

**How often do repeats disagree?** Use these synthetic support runs or your own exports with stable task IDs, unchanged graders and numbered attempts. Keep missing and errored grades visible. The OpenHands [coverage example](https://arcievals.com/case-studies/evaluation-coverage/) has no repeated attempts for this analysis.

From an empty directory, save the [baseline](https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/compare/fixture/support/baseline.jsonl) and [candidate](https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/compare/fixture/support/candidate.jsonl) as `baseline.jsonl` and `candidate.jsonl`. From a current checkout, change into [the fixture directory](../../compare/fixture/support/) instead. Use fresh report filenames.

```sh
arci audit --baseline baseline.jsonl --candidate candidate.jsonl \
  --margin 1/20 --json audit.json --html audit.html
```

Both versions passed 388 of 445 attempts. Still, 20 task scores differ (exploratory p = 0.998). The total absolute difference is 36 successes (p = 0.961). Neither measure provides evidence of a difference beyond the expected repeat noise under the comparison assumptions. This does not establish equivalence.

**Check the pairing.** Matching by recorded round gives 36 discordant pairs out of 445. Reordering attempts within tasks can give between 36 and 96. This sensitivity triggers an alignment flag. Verify how rounds were assigned. Never rearrange attempts to obtain a preferred result.

Within each version, **19.8%** of Support A’s and **17.5%** of Support B’s 890 twice-graded within-task pairs disagree. Each task contributes ten ways to pair five attempts. Those pairs share attempts. These percentages describe variation within a version and cannot predict disagreement between two different versions.

For a same-build check, repeat one unchanged setup under the conditions you plan
to use. Inspect changes in grading, timing and errors before interpreting a noisy
score. Then [compare budgets under different agreement assumptions](plan-change.md#how-many-runs-do-i-need).
Keep the audit separate from the decision on fresh results.

## Inputs and outputs

Provide one regular file (or `--input FILE`) or two arms. Save piped input to a file first. Use a local directory for a Harbor job. Input errors identify the affected arm and suggest a fix without quoting private records. The HTML has no scripts or external assets. Each optional report path must be new, outside input directories. Report files are created separately. An I/O failure can leave the first report in place. Success returns 0 even for flagged or insufficient results. An invalid invocation, unreadable input or failed write returns 3. Never use status 0 as a CI gate.

| Input | Selection |
|---|---|
| JSONL or CSV | `task_id`, `outcome` (pass, fail, error), and `round` starting at 1 for repeats. Extension inferred or use `--from jsonl` or `--from csv`. |
| Harbor | `--from harbor JOB_DIR`. Uses Harbor reader grading and attempt ordering. |
| Inspect | `--from inspect --score match LOG.json`. Select a nested result with `--score-key` and a numeric threshold with `--pass-at-least 1/2` when needed. For Zstandard .eval archives use Python 3.14+ or export JSON. |
| promptfoo | `--from promptfoo RESULTS.json`. Use `--prompt 0` or `--provider NAME` when required by the reader. |
| Waza | After 3.16.0. `--from waza RESULTS.json`. For a file from `--baseline`, write one side with `arci convert --from waza --arm with` and audit that. |

Selections apply to both arms. Paired Inspect logs must agree on scorer selection and shared sample ID types. Paired promptfoo exports must contain matching assertions and thresholds for shared tasks. Matching metadata cannot verify the underlying grader code. Save the invocation privately with the originals. The `arci-audit/1` JSON stores source digests, a hash of text selectors, numeric options, counts, diagnostics, method and seed. It omits paths, task names and private logs. Hashes and rare counts may still be identifying. Review before sharing.

Neutral files can include `task_checksum`, `started_at` (date-time with explicit UTC offset) and `exception`. An absent exception field means unknown. A present, empty field denotes no recorded exception. The timeout check tracks `AgentTimeoutError` and reports how those trials were graded. Review any recorded successes and failures against the evaluation policy. The audit never changes a grade. A missing combination in the observed task-by-round grid is a hole. An entirely absent task or trailing round cannot be inferred from a file.

## Reading the checks

- **Repeat disagreement** counts pass/fail pairs within each task divided by all twice-graded pairs. More graded attempts give a task more weight. Omitting one task at a time shows sensitivity to the inventory. This range has no confidence level.
- **Round and timing checks** shuffle labels within each task at fixed slots. Graded round uses variance across round pass fractions with the error locations fixed. Error round uses variance across error fractions. Lag checks use the absolute sum of successive products after subtracting within-task means from graded success or timeout indicators. They need distinct start times. A time trend, task scheduling and server state can all affect these diagnostics.
- **Multiplicity** uses Holm at 5% across the available slot tests in this invocation. Up to 10,000 labelings are enumerated exactly. Larger spaces use 9,999 seeded shuffles and count ties, with one added to numerator and denominator. These checks assume the indicated label permutations are valid. Changing files or running more audits starts another family. A small p-value does not identify the cause. A large one can reflect weak power.
- **Comparison** uses common tasks with equal, contiguous grids, no errors and no conflicting known checksums. Unknown versions are counted separately and retained. A partial task with the same recorded prefix in both arms cannot reveal missing future trials. Check the registration. Counts disclose exclusions. For each task pool both arms' grades, allocate half uniformly to each arm and convolve the exact hypergeometric counts across tasks. Both tails (changed task count and total absolute difference) are exploratory and unadjusted. The comparison flag uses the latter at 5%. Positive tails too small for a float are null in numeric fields and retained in decimal text. The comparison assumes exchangeable labels within tasks and independence across tasks. Separate-day runs, paired seeds or adaptive stopping may violate this. Alignment bounds are descriptive.
- **Limits** include 100,000 rows per arm, 64 MiB per neutral or promptfoo file, importer-specific limits elsewhere, 5,000 slots per permutation test, and 50 repeats per task and 2,000 matched pairs for the conditional comparison. Missing metadata, too few repeats and bounded-out calculations appear as insufficient evidence.
- **Planning** checks whether the default paired rule could establish the requested margin on all ties, and also with the full error allowance if every other pair improved. The audit checks complete arm grids separately. Use `--margin` with a reduced fraction, for example `1/50` for two points. Omitting it skips this check. Reachability alone says nothing about power. Pick a tolerable loss before collecting fresh observations and use the planner to check power. A saved result chosen after inspection carries no prospective guarantee.

The paper uses a separate, pinned permutation family across submissions, with additional raw-outcome and timestamp sensitivity analyses. Its p-values need not equal a single invocation. Use [the reproduction commands](../../research/audit/README.md) for the study.
