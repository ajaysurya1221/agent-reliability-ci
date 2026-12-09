# Gate-1: how the headline stake rule is chosen (written before any simulation was run)

Gate-1 asks whether stakes that are a fixed function of suite size raise the decision rate
of ARCI's two-margin rule while its error bound stays at 2.5% per side.

**Candidates** ([core.py](core.py)). A stake is `a/64`, `a` in 1 to 32. For `n` tasks, a
planned number of rounds `K` and a multiple `c`, `a` is the largest value with
`(a/64)² · n · K · c ≤ 37`, capped at 32. (37 stands for `2·ln 40 / v0` with a guessed
flip share `v0 = 1/5`.) The three candidates mix, with equal weights, the stakes for:

| Name | Multiples `c` |
|---|---|
| `scaled_1` | 1 |
| `scaled_2` | 1/2, 1 |
| `scaled_3` | 1/2, 1, 2 |

`K` is the budget of the comparison: the number of rounds the user plans. The interval
stays valid at any number of looks; `K` only sets the stakes.

**Simulation.** Hand-made pass rates only. No real data is used to choose, and that
includes the Gate-0 records. Patterns: the Gate-0 pattern, a low one (mean near 0.2), a
high one (near 0.65), a very flaky one and a nearly deterministic one. Sizes 50, 200 and
500 tasks; planned rounds 1 to 10; planted losses 0, 2, 5 and 10 points, spread evenly
and also concentrated on a tenth of the tasks.

**The rule.** A candidate is eligible if, in every simulated cell:

1. each wrong-statement share of its interval is at most 1.0% (same agent, and planted
   losses on their boundary); and
2. on 50 tasks with five planned rounds it blocks at least as many 10-point losses as the
   shipped stakes, minus 3 points.

Among eligible candidates the headline is the one with the highest minimum, over the
patterns, of the share of evenly spread 5-point losses blocked at 500 tasks with five
planned rounds. A tie within one point goes to the candidate with fewer stakes. If no
candidate is eligible, that is reported and the study stops before any real data is read.

The bar for the registered usefulness criterion is then set from a simulation of whole
studies of the registered size: the 10th percentile of the headline's block share.
