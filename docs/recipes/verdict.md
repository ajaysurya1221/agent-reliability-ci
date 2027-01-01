# Compare saved evaluation results

**Which tasks got worse?** In the [Inspect AI example](#inspect-ai), `task-01` went
from 3/3 passes to 0/3. Another task also had zero passes, but one grade was missing
because the infrastructure failed. You can reproduce the comparison locally without
cloning the repository or running a model.

Start with [Inspect AI](#inspect-ai), [CSV or JSONL](#csv-or-jsonl) or
[pytest JUnit XML](#pytest-junit-xml). `arci verdict` reads existing grades, checks
task IDs and rounds, and applies a rule. A rule chosen after either run gives a
**descriptive** verdict with no error guarantee. For a release decision, see
[fresh paired runs](check-change.md) or [a rule fixed in advance](#to-claim-the-error-bound).

## Try it in one command

This separate order-desk example returns **descriptive BLOCK, exit 1**. To follow the
two saved Inspect logs instead, [start with the downloads](#inspect-ai).

```sh
arci verdict --example
```

```text
Descriptive verdict: the rule file declares it was written after outcomes existed. The error bound is not claimed.
VERDICT: BLOCK (exit 1)

BLOCK threshold crossed

1 of 5 registered rounds supplied
```

The example is round 1 of the [order-desk study](../results/order-desk-study.md), exported from
its store: 96 task ids, the candidate worse on 26 of them.

## Two kinds of verdict

- **Descriptive.** You already have result files and write the rule afterwards. The arithmetic
  is the same, but the rule did not come before the data, so the output starts with
  "Descriptive verdict" and the error bound is not claimed. `arci verdict-rule` always writes
  this kind (`fixed_before_runs: false`), because it reads files that already exist.
- **With the error bound.** You fix the rule file first, then run both arms, then run
  `arci verdict`. See "To claim the error bound" below.

## On results you already have (descriptive)

### Inspect AI

Use Python 3.11+ and `python -m pip install agent-reliability-ci==3.17.0`.
In an empty directory, save [baseline.json](https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/v3.17.0/tests/unit/outcomes/real/inspect/baseline.json)
and [candidate.json](https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/v3.17.0/tests/unit/outcomes/real/inspect/candidate.json)
under those names. These public Inspect AI logs use a scripted mock model.
After setup, both commands run offline. Choose the `match` scorer for both logs.

```sh
arci verdict-rule --tasks baseline.json --score match --out inspect-rule.yaml
```

Compare the runs and save the task table. Expect **descriptive INCONCLUSIVE, exit 2**.

```sh
arci verdict inspect-rule.yaml --baseline baseline.json --candidate candidate.json --markdown comparison.md
```

```text
Descriptive verdict: the rule file declares it was written after outcomes existed. The error bound is not claimed.
VERDICT: INCONCLUSIVE (exit 2)

no test crossed

3 of 45 registered rounds supplied

if every further pair is a non-errored tie, PASS is reached after 30 more complete rounds (270 more pairs)
```

Open `comparison.md`. ARCI pairs by sample ID and epoch. Across 9 tasks and 3 epochs,
15 of the 27 paired attempts went from pass to fail. On `task-03` the candidate failed
twice and had a simulated infrastructure error in epoch 2. Neither threshold was reached
in the three rounds. The line about future ties is hypothetical.

See the [complete breakdown and how to use your own logs](../../examples/inspect/README.md).
For `.eval` archives, object scores or several single-epoch logs per side, follow the
[Inspect conversion recipe](inspect.md#logs-you-already-have) first.

### CSV or JSONL

Three fields: `task_id`, `outcome` (`pass`, `fail` or `error`) and optionally `round`. Without
`round`, give one file per repetition and the order of the files is the order of the rounds.
Run this example from the repository root.

```sh
arci verdict examples/outcomes/order-desk/run-2/rule.yaml --baseline examples/outcomes/order-desk/run-2/baseline.csv --candidate examples/outcomes/order-desk/run-2/candidate.csv
```

```text
Descriptive verdict: the rule file declares it was written after outcomes existed. The error bound is not claimed.
VERDICT: INCONCLUSIVE (exit 2)

no test crossed

5 of 5 registered rounds supplied

if every further pair is a non-errored tie, PASS is not reached inside the registered rounds
```

### pytest JUnit XML

One XML file per repetition for each arm, given in the order they were run. The id is
`classname::name`. A failed assertion is `fail`; a set-up error or a skipped test is an errored
pair, so deselect tests at the source (`pytest --deselect`), not in the rule. Not run here:

```sh
arci verdict-rule --tasks base-1.xml --out rule.yaml
arci verdict rule.yaml --baseline base-1.xml base-2.xml base-3.xml --candidate cand-1.xml cand-2.xml cand-3.xml
```

#### If the judge can break

pytest records an exception inside a test as a failure, so ARCI reads a judge that is down as a
wrong answer. That can hide a worse agent: down for both versions looks like a tie, and down for
the old version alone looks like a win for the new one wherever the new one passes. Skip the test
when the judge fails. Keep only the judge call inside `try`, so that an error of your agent is not
skipped, and do the check after the `except` block:

```python
def test_refund(task):
    answer = agent(task)
    try:
        grade = judge(answer)
    except Exception as error:  # the judge broke, so there is no grade
        pytest.skip(f"no grade: {error}")
    assert grade.passed
```

If a service that your agent calls is down, the same happens. Skip the test then too, but catch only the
errors of the connection. A real fault of your agent has to count as a failure.

ARCI then counts the pair as errored. More errored pairs than the rule allows (4 by default for
100 tasks and 4 rounds) give ERROR, exit 3: the comparison has to be run again, from the start.
The random-cases rule [has more limits for that](check-change.md#lost-runs-and-pairs).

If ARCI sees that a failure still ended in an exception, it prints a warning with the verdict,
unless that is ERROR, and says whether a PASS or a BLOCK depends on it. With `--rule case-history`
and `--rule random-order` it only says how many there are, and with `--rule random-cases` there is no
such warning. The verdict and the exit code stay the same, so a pipeline that reads only the exit code
will not notice. ARCI 3.11.0 and earlier do not print this warning.

If your checks raise an exception class of your own, those failures get the warning as well, even if
the class is based on `AssertionError`: the file does not say what a class is based on.

ARCI cannot see a judge client that turns an error into `False`, or into `None` when the test only
does `assert grade`. It also cannot see a test that records a score and asserts nothing: pytest
calls that test passed, whatever the score. Assert on every grade. See
[record 0041](../design/0041-crash-warning.md). If most tasks of a launch failed in this way, ARCI still
[names the launch](check-change.md#launches-in-which-far-fewer-tasks-passed).

## To claim the error bound

1. Before either evaluated run, register the task list, margin, round cap, pairing, order
   and grading protocol. An earlier discovery run can supply IDs but is excluded from scoring.
2. Preserve the original registration and its timing. `fixed_before_runs: true` records
   that history. ARCI cannot verify the declaration. Changing it after a run cannot create
   a guarantee.
3. Use the original rule with fresh, complete paired rounds. Stop at the first decision or
   the cap. If you supply later rounds too, ARCI validates them but only reports counts
   through the stopping round. See the [import contract](../STATISTICS_OUTCOMES.md) and
   [design record](../design/0015-imported-outcomes.md).
4. With an `arci-change/10` rule file, from the [random-order rule](check-change.md#random-order-rule), two
   more things must be true. ARCI cannot check them here.
   - Every round was run in the order that the file gives. `plan.json` of the campaign lists that order.
     The result files do not show which version ran first.
   - ARCI drew the `order_seed` in the file, the random digits behind the order, for this comparison
     alone. Do not edit or choose it, and do not use the file for a second comparison. [Why](check-change.md#the-seed)

   `arci verdict` refuses an `arci-change/11` rule file, from the [random-cases
   rule](check-change.md#random-cases-rule). With that rule, ARCI must draw and start each run itself, so it
   cannot judge saved results. `arci change-report DIR` checks such a campaign.

The output then starts with the verdict line and states the bound: a wrong PASS and a wrong
BLOCK each have probability at most 2.5% at the default alpha, under the assumptions in
[STATISTICS_SUITE.md](../STATISTICS_SUITE.md) and six conditions ARCI cannot check:

1. the rule and its task list were fixed before either arm ran;
2. outcomes are independent across tasks and rounds, with no response cache shared between them;
3. each task behaves the same in every round;
4. pairing and round order were fixed in advance, and no round was left out or replaced;
5. infrastructure failures are labelled `error`, not `fail`;
6. the protocol was fixed before execution and both arms were graded by the same criterion.

PASS supports a loss in average pass probability below the registered margin (ten percentage
points by default). A single task can still be broken. BLOCK supports a loss beyond the
margin. INCONCLUSIVE means insufficient evidence for either decision.

## How many repetitions

One run of a small suite decides almost nothing. Model projections, not measurements
(independent tasks, the same in every round, no errors, baseline pass rate 9/10, defaults):

| Tasks | Rounds | PASS when the candidate is also 9/10 | BLOCK when the candidate is 7/10 |
|---:|---:|---:|---:|
| 50 | 1 | 0.040 | 0.022 |
| 50 | 3 | 0.504 | 0.292 |
| 50 | 8 | 0.962 | 0.800 |
| 100 | 1 | 0.263 | 0.138 |
| 200 | 2 | 0.954 | 0.767 |

After INCONCLUSIVE, continue only if registered rounds remain. Keep all earlier rounds and
the same rule. Once the cap is reached, report the uncertainty. A changed rule needs fresh
runs of both arms. Never restart an unchanged comparison to chase a PASS.

## Adding rounds later

```sh
arci verdict rule.yaml --baseline b1.csv b2.csv b3.csv --candidate c1.csv c2.csv c3.csv --previous decision.json
```

`--previous` takes the `--json` output of the earlier call. It refuses the new call when the
rule differs or when an earlier round's outcomes have changed. It does not show that any run
happened or that the rule came before the data.

## In CI

Not run here. Exit codes: 0 PASS, 1 BLOCK, 2 INCONCLUSIVE, 3 ERROR (an input was refused, or
too many pairs had an error).

```yaml
- run: |
    code=0
    arci verdict rule.yaml --baseline base-*.xml --candidate cand-*.xml --markdown verdict.md || code=$?
    cat verdict.md >> "$GITHUB_STEP_SUMMARY"
    exit "$code"
```

Shell globs sort by name, so number the files with leading zeros if there are ten or more.

## Choosing stakes in a verdict rule

A stake is the fraction of accumulated evidence a test risks on each pair of outcomes.
Use the default `1/4, 1/2` unless you have a reason to change it. `arci check-change`
uses the default. For `arci verdict`, edit these lines in `rule.yaml` before running either arm.
This applies to rules with `schema_version: arci-outcomes/1`, the kind `arci verdict-rule` writes.
A rule in the 3.5 campaign format (`arci-change/2`) fixes its stakes, and `arci verdict` exits 3
if they are edited. A plain `arci verdict` reads whatever rule file it is given, so stakes changed
after a result was read no longer carry the error bound. `arci verdict --previous` and
`arci change-report` refuse a rule that differs from the one already registered.
Choose one to eight fractions in lowest terms, strictly between 0 and 1, in increasing order. Fix them before
the first result is read. Never choose stakes after seeing the outcomes.

```yaml
stakes:
- 1/4
- 1/2
```

Stakes 0 simulated independent pairs drawn from the same distribution, with 12 tasks, a
margin of 1/10 and a cap of 30 rounds. The noisy identical copy had 15% losses and 15% wins.
Both columns come from the exploratory simulation. No real agents ran. [Stakes 0 result](https://github.com/ajaysurya1221/agent-reliability-ci/blob/87db53f/plan/exec/v2/study/stakes-0/RESULT.md)

| Stakes | First PASS when every pair tied | Streams that passed for the noisy copy |
|---|---|---|
| `1/4, 1/2` (default) | round 7 | 76.2% |
| `1/4, 1/2, 3/4` | round 5 | 71.9% |

## What `arci verdict` does not read

`.eval` archives, more than one Inspect log per side, and promptfoo exports. Run
[`arci convert`](eval-tools.md) on them first. It takes no score column in CSV or JSONL, writes no
HTML, and has no mode in the GitHub Action.

Since 2.5.0, promptfoo JSON can be converted to JSONL with `arci convert --from promptfoo` (see the [promptfoo recipe](promptfoo.md)) before `arci verdict-rule` and `arci verdict`. The converted rows do not show that a judge broke, so `arci verdict` cannot warn about it. `arci convert` prints how many such rows there are.
