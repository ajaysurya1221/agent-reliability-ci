# Forward 0 independent recount

All 6,085 registered comparison values matched. The recount ran at the registered sizes using Python 3.14.6 and NumPy 2.5.1. It saved its results before the comparison script first opened the reference JSON.

| Part | Coverage | Compared | Differing |
|---|---|---:|---:|
| Plans and cutoffs | Size, marked flag and two cutoffs for each of nine plans | 36 | 0 |
| Audit | 360 directional verdict counts and nine qualification flags | 369 | 0 |
| Evaluation | 5,040 verdict counts and stopping-round sums, plus 630 ARCI near-threshold look counts | 5,670 | 0 |
| Outcomes | Nine head-to-head labels and the overall label | 10 | 0 |

The recount used full-precision calibrated cutoffs for decisions and rounded them to nine decimal places for reporting. It counted each ARCI near-threshold look once per stream and round through that method’s stopping round. The supplied clarifications left no unresolved ambiguity affecting these comparisons.

A registered rerun took 24.03 seconds wall time, peaked at 378.1 MiB resident memory and reproduced the first saved JSON byte for byte. Each evaluation verdict tally summed to 20,000, and each stopping-round sum respected the plan cap and the full charge for inconclusive streams. An in-memory check introduced one difference per comparison part, including a missing field. The comparator identified all four.
