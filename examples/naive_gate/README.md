# A pass-rate threshold misses a regression that ARCI blocks

A common release gate says "ship if the new version passes 80% or more of the evals". It asks
the wrong question (it never compares against the old version) and answers it from one noisy run.

[`simulate.py`](simulate.py) builds a synthetic regression: 50 tasks, the old version passes each
with probability 0.99, the new version breaks 10 of them (0.14). The true loss is 17 points, but
the new version's true pass rate is 82%, above the threshold.

```sh
python examples/naive_gate/simulate.py naive-gate-labels
arci verdict-rule --tasks naive-gate-labels/baseline.csv --max-rounds 12 --out naive-gate-labels/rule.yaml
arci verdict naive-gate-labels/rule.yaml --baseline naive-gate-labels/baseline.csv --candidate naive-gate-labels/candidate.csv
```

```text
Threshold gate (80% or more on one run): the 17-point regression ships in 906 of 1000 simulated runs.
...
VERDICT: BLOCK (exit 1)

BLOCK threshold crossed
```

ARCI pairs each task's old and new outcomes, stops at round 4 of 12 with BLOCK against the
10-point margin, and lists the tasks that got worse (`task-00` lost in all 4 rounds).

The labels are synthetic and the seed is fixed (2026; it was not chosen for its result). The
verdict is descriptive because the rule is written after the labels exist; in real use, write
the rule first. If those labels come from a model judge, check the judge first:
[check-judge](../../docs/recipes/check-judge.md).
