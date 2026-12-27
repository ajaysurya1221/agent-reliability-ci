# Compare two saved Inspect AI runs

On `task-01`, the baseline passed all three attempts and the candidate failed all three.
On `task-03`, the candidate also recorded zero passes, but one attempt had an infrastructure
error. Here's how to tell those cases apart in a local report.

## Set up once

In a new private directory, use Python 3.11 or newer in a virtual environment.

```sh
python -m pip install agent-reliability-ci==3.14.0
```

Save [baseline.json](https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/v3.14.0/tests/unit/outcomes/real/inspect/baseline.json)
and [candidate.json](https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/v3.14.0/tests/unit/outcomes/real/inspect/candidate.json)
in that directory with the names shown. If you already have the repository, copy those files
from [the fixture directory](../../tests/unit/outcomes/real/inspect/) instead.
Inspect AI 0.3.289 wrote these logs using a scripted mock model. They demonstrate the
workflow without measuring real model performance.

Everything below runs offline. You need neither Inspect itself nor a model key.
The logs have two scorers. Use `match` on both sides. The baseline sample IDs define
the task list for this descriptive example.

```sh
arci verdict-rule --tasks baseline.json --score match --out inspect-rule.yaml
```

## Compare

Expect **descriptive INCONCLUSIVE, exit 2**. Run this command separately if your shell stops
on a nonzero exit. It prints a summary and writes `comparison.md` with all nine task rows.

```sh
arci verdict inspect-rule.yaml --baseline baseline.json --candidate candidate.json --markdown comparison.md
```

```text
Descriptive verdict: the rule file declares it was written after outcomes existed. The error bound is not claimed.
VERDICT: INCONCLUSIVE (exit 2)

no test crossed

3 of 45 registered rounds supplied
```

## Read the evidence

ARCI pairs each sample ID with the same ID in the same epoch, even if the rows are in
a different order. These **9 tasks × 3 epochs = 27 paired attempts** cover both complete
files. The terminal groups the ten unchanged pairs under `Zero`. Splitting them by the
original `match` grades gives the following counts.

| Baseline | Candidate | Attempts |
| --- | --- | ---: |
| pass | fail | 15 |
| fail | pass | 1 |
| pass | pass | 9 |
| fail | fail | 1 |
| pass | error | 1 |

The 15 losses are attempts across eight tasks. Start with `task-01` (3/3 → 0/3).
For `task-03`, check epoch 2 in the candidate log. The simulated infrastructure failure
accounts for one `Errored` pair alongside two losses. Never turn it into a third loss
or drop the pair.

Why no BLOCK? The rule examines the average loss across the suite at complete round ends.
With these three rounds neither evidence threshold was reached. The default tolerance is
ten percentage points. A suite can PASS while one task breaks. Check critical tasks separately.
The rule was chosen after the runs, so even a decisive result here would carry no prospective
error guarantee. A verdict report stops counting at the decision round, which can be earlier
than the last round in other files.

## Try another change

1. In a fresh directory, use your own complete JSON logs in place of the two example files.
   Check that the inputs, targets, stable sample IDs and grading criteria match. Replace
   `match` with the shared scorer. Preserve the original epoch order. Duplicate pairs,
   unknown IDs and summary-only logs are refused. A missing grade counts as an errored
   pair. Too many errors stop the comparison with ERROR (exit 3).
2. If you're exploring existing results, repeat the two ARCI commands. Keep logs and reports
   private. For `.eval` archives, object-valued scores or several logs per version, use the
   [conversion recipe](../../docs/recipes/inspect.md#logs-you-already-have).
   If you registered a rule before both runs, use [that original rule](../../docs/recipes/verdict.md#to-claim-the-error-bound)
   and preserve its provenance.
3. For a release decision, [estimate the launch budget](../../docs/recipes/plan-change.md)
   and [run fresh pairs with Inspect](../../docs/recipes/inspect.md). Fix the margin,
   task list, grader and schedule before evaluated outcomes. Disable replay and caching.
   Follow the [independence, stability and stopping conditions](../../docs/recipes/check-change.md#when-the-error-bound-applies).
   A fresh check on only the tasks you investigated answers a narrower question.
