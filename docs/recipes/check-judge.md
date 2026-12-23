# Check that your judge agrees with itself

A model judge can give two different labels to the same answer, even at temperature 0. If your
`check-change` grades with such a judge, some of the losses and wins it counts come from the
judge, not from your change.

`arci check-judge` asks one question before you gate on a judge: **is the share of tasks whose
labels disagree across repeated grading of the same outputs below a limit you choose?**

The command, and `arci check-change --judge-check`, are in `agent-reliability-ci` 3.7.0 and
later (`pip install agent-reliability-ci`).

## 1 · Freeze the outputs

Run your agent once and save every answer. From here on, nothing calls the agent.

## 2 · Grade the frozen outputs at least three times

Use the exact judge you will gate with (same model id, prompt, rubric, temperature), with any
cache turned off. Write one label file per run, in the row format of `arci verdict`:

```json
{"task_id": "refund-policy-03", "outcome": "pass"}
```

`outcome` is `pass`, `fail`, or `error` when the judge call failed. Every run must grade the
same task ids. CSV with `task_id,outcome` and JUnit XML also work.

Any judge works with a short loop:

```python
import json

for run in (1, 2, 3):
    with open(f"judge-run{run}.jsonl", "w") as out:
        for case in frozen_cases:  # your saved inputs and answers
            try:
                ok = judge(case.input, case.answer)  # your judge call, cache off
                outcome = "pass" if ok else "fail"
            except Exception:
                outcome = "error"
            out.write(json.dumps({"task_id": case.id, "outcome": outcome}) + "\n")
```

With DeepEval, put the saved answer in `actual_output` of each `LLMTestCase`, keep the metric
fixed, and run the same test file three times with `--junitxml=judge-run{N}.xml`. pytest records
an exception inside a test as a failure, which ARCI reads as `fail`, so catch judge-call errors
and call `pytest.skip(...)`: a skipped test is read as `error`. A judge that is down on the same
tasks in every run still gets PASS. ARCI prints a warning when a fail label came from an
exception. ARCI's tests do not run this DeepEval sketch.

## 3 · Ask ARCI

```sh
arci check-judge judge-run1.jsonl judge-run2.jsonl judge-run3.jsonl
```

Try it offline with the bundled labels. They are in this repository and not in the PyPI
package, so run these from the root of a clone:

```sh
arci check-judge examples/judge_stability/steady/run*.jsonl   # PASS, exit 0
arci check-judge examples/judge_stability/flaky/run*.jsonl    # BLOCK, exit 1
```

The bundled labels are synthetic. In the flaky set, 8 of 40 tasks have one run that disagrees
with the other two. For that set ARCI prints, in full:

```text
arci check-judge: BLOCK
  the unstable share is above 5%: lower bound 10.36% at confidence 95%

  40 tasks x 3 judge runs: 8 unstable, 0 with an errored label (allowed 1); limit 5%, alpha 1/20

  Tasks whose labels disagreed or errored (pass/fail/error):
    case-00  1/2/0
    case-01  2/1/0
    case-02  2/1/0
    case-03  2/1/0
    case-04  2/1/0
    case-05  2/1/0
    case-06  2/1/0
    case-07  1/2/0

  The share judged is over these tasks and these frozen outputs, graded by this judge configuration.
  A task that agreed in every run can still flip in a later run; more runs find more of them.
  Stability is not correctness: a judge can agree with itself and still be wrong.
  ARCI read the labels and ran nothing. It did not verify that the outputs were frozen, that the runs happened, or that this is the judge your comparison uses.
```

It exits 1. A judge that flips this often is not safe to gate on. `case-00  1/2/0` means one
run said pass, two said fail and none errored.

| Answer | Meaning | Exit |
|---|---|---|
| PASS | the unstable share is below the limit, at 95% confidence | 0 |
| BLOCK | the unstable share is above the limit, at 95% confidence | 1 |
| INCONCLUSIVE | the interval contains the limit; grade more tasks | 2 |
| ERROR | more tasks with an errored label than allowed, or the files cannot be read or do not match | 3 |

The output lists up to 10 tasks whose labels disagreed or errored, with their pass/fail/error
counts; `--json` lists every one. Those are the rubric items to fix first.

## Gate a change only on a stable judge

```sh
arci check-change --format jsonl \
  --baseline 'python eval.py --version old --out {out}' \
  --candidate 'python eval.py --version new --out {out}' \
  --judge-check judge-run1.jsonl judge-run2.jsonl judge-run3.jsonl
```

ARCI checks its own arguments, then the judge labels you give it. Unless the judge check answers
PASS, no run starts and `check-change` exits 2 (INCONCLUSIVE) or 3 (ERROR). The judge report goes
to stderr; the usual `VERDICT:` or `ERROR:` line goes to stdout.

This guards only as well as its inputs. ARCI cannot check that these labels came from the judge
your `--baseline` and `--candidate` commands use, or that the outputs were frozen. A judge-check
PASS bounds the unstable share below the limit at 95% confidence; it does not mean the judge
never flips. `--judge-check` may be given only once, and it always uses the defaults:
`--max-unstable 1/20`, `--alpha 1/20`, the default `--max-errored`, and the file extension to
pick the format. For other settings, run `arci check-judge` yourself before `check-change`.

## How it decides

- A task is **unstable** when its pass and fail labels disagree across the runs.
- An errored task counts as unstable for PASS and as stable for BLOCK, so an error never helps
  either answer.
- The decision uses exact one-sided binomial tests against `--max-unstable`, default 1/20, at
  `--alpha`, default 1/20:
  - PASS when P(X ≤ unstable + errored) ≤ alpha;
  - BLOCK when P(X ≥ unstable) ≤ alpha.
- The printed bounds are the matching Clopper–Pearson limits.
- `--max-errored` counts tasks with at least one errored label and defaults to 1% of the
  tasks, rounded up.
- With the defaults, the smallest PASS is 59 tasks with no disagreement and no errored label.
  Fewer tasks can only BLOCK or stay INCONCLUSIVE. Larger sets can PASS with a few unstable
  tasks: 200 tasks with 3 unstable pass, with an upper bound of 3.83%.

## What it does not say

- Stability is not correctness: a judge can agree with itself and still be wrong.
- A task that agreed in three runs can flip in the fourth. More runs find more unstable tasks.
- The share is over these tasks and these outputs. It is a statement about a wider set only if
  these tasks were drawn from it.
- ARCI reads labels and runs nothing. It cannot see whether the outputs were really frozen, or
  whether these labels came from the judge your comparison uses.
