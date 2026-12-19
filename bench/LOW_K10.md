# Single-look K10 and the low-disagreement diagnostics

Raw K10 is the comparison against **agentstats 0.14.0**. Each arm runs
ten times, for 20 launches. Only those first ten runs per arm reach the
comparator. An inconclusive result stays inconclusive. Missing outcomes
follow the existing infrastructure-error adapter in `apex_oof.comparator`.

The six additional legs measure sensitivity to changing K10's directional
error rates. They are experimental, fixed-look comparators. None provides
anytime validity. Their error rates are fitted on simulated boundary laws,
and even the fitted laws can exceed the targets on fresh draws.

## How to read the comparisons

- `uniform` changes PASS alone to target 1/40 for both panel sizes.
- `contract` changes PASS alone to target 1/40 at 100 tasks and 1/72 at 200.
- `both` uses the same PASS value as `contract` and targets BLOCK at
  1/40 and 1/50 respectively. This can **increase** BLOCK frequency.
- `_law` grants the diagnostic the identity of D or B. This is an oracle
  comparison. `_shared` uses one pair of thresholds per task count and
  margin. Each threshold is the larger of the two law-specific thresholds,
  so each law separately meets its corresponding empirical constraint.

Only diffuse `loss_curve` settings for D and B have these diagnostics. The
concentrated variants test how raw K10 behaves at the same mean under a
different nuisance law. They move all of the lost probability onto the
first tasks, zeroing each candidate probability in turn and subtracting any
remaining fraction from the next. The baseline is unchanged. Independent
integer uniforms use rates in ten-thousandths. The tape repeats raw K10 in
inapplicable diagnostic columns. Those entries must be excluded from
attribution. A gap change between legs is sensitivity to the stated
threshold substitution. It cannot establish a unique cause or a bound on
all valid alternatives.

## Calibration and replay

Run `python -B -m bench.low_k10` in the isolated numerical validator to
rebuild in memory and compare with `low_calibration.json` and its pinned
digest. The initial `--calibrate` mode refuses to overwrite a receipt.
The canonical SHA-256 over compact sorted-key JSON is
`9cccfd0e775b7fdca8c95f3357f39cb96e3104e1264fd8520c1af05114de402d`.

Each of the eight laws has 200,000 independent campaigns in batches of
2,000. PCG64 takes the big-endian integer SHA-256 of compact ASCII JSON
`["low-disagreement/1/calibration","D/100/2","boundary"]`, substituting
the row's population, task count and margin in points. Each batch draws
baseline then candidate arrays of unsigned 16-bit integers with shape
`[2000,10,n]`. The draw digest concatenates their NumPy `packbits` bytes
in the same order. No policy, panel, alternative or evaluation draw enters
the fit.

For margin `m` in points, the following integer thresholds implement exact
mean loss `m/100` in expectation. A draw below the threshold is a pass.

| Law | Task share | Denominator | Baseline | Candidate |
|---|---:|---:|---:|---:|
| D | First 80% | 10000 | 9969 | 9969 − 125m |
| B | First 80% | 164 | 164 | 164 − 2m |
| B | Last 4% | 164 | 82 | 82 − m |
| Either | Remaining | Same | 0 | 0 |

Each critical value is the smallest normal-equivalent z on
`0.001, 0.002, …, 6.000` whose empirical tail count meets the specified
fraction. PASS includes equality and BLOCK excludes it. This grid permits
values below the default 95% two-sided critical value. The second pass
regenerates the same fitting draws, verifies both scopes and checks that
each law's immediately preceding grid value fails in that direction.
This is a reproducibility check. Independent confirmation is separate.

## Fitting counts and law-specific critical values

The raw counts below are **in sample**. At the exact margin, both PASS
and BLOCK are errors. Each row has 200,000 draws. The shared values can
be read by taking column maxima over each pair of D and B rows.

| Population | Tasks | Margin, points | Raw PASS | Raw BLOCK | PASS 1/40 z | PASS contract z | BLOCK contract z |
|---|---:|---:|---:|---:|---:|---:|---:|
| D | 100 | 2 | 7975 | 2633 | 2.197 | 2.197 | 1.740 |
| B | 100 | 2 | 5991 | 3479 | 2.049 | 2.049 | 1.825 |
| D | 100 | 3 | 7461 | 2782 | 2.150 | 2.150 | 1.752 |
| B | 100 | 3 | 6005 | 3473 | 2.047 | 2.047 | 1.826 |
| D | 200 | 2 | 6565 | 3136 | 2.097 | 2.384 | 1.872 |
| B | 200 | 2 | 5588 | 3781 | 2.014 | 2.267 | 1.938 |
| D | 200 | 3 | 6376 | 3261 | 2.082 | 2.355 | 1.882 |
| B | 200 | 3 | 5440 | 3820 | 2.005 | 2.266 | 1.941 |

## Parity and failure handling

`low_k10` reuses `apex_review_resim.parts` and `scores` for the fixed-case
and Welch branches, including six-decimal endpoint rounding. Constant
arms have zero predicted variance. Their pretest can depend on floating
point rounding, so the installed package computes a lookup for every
possible number of passing tasks. Rare paths, flagged pretest ties and
endpoints within 1e−8 in z of a threshold go through the installed gate.
A special path during the initial score ordering aborts calibration.

Each accelerated batch checks the first raw decision against `night_k10`,
which itself checks the installed gate. During the calibration recount,
the last example of every tenth batch also checks each distinct fitted
or predecessor pair against the installed gate. The gate adapter skips
only the unused bootstrap reliability table. For asymmetric thresholds,
it asks for PASS at the first confidence level and otherwise checks for
BLOCK at the second. `score` additionally checks every supplied raw code.
Any parity failure aborts. The unit tests exercise the installed comparator
on explicit fixed, rare, Welch and near-threshold cases, including a
change to the ten rounds that K10 must ignore.
