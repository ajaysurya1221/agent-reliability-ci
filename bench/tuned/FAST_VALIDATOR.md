# Paired arrays for the four clean primary settings

Run the worker from the repository root in a separate environment containing
agentstats 0.14.0, NumPy and SciPy. The development run used NumPy 2.5.5 and
SciPy 1.18.1. The worker runs locally and makes no model calls.

```powershell
$python = ".venv/validator/Scripts/python.exe"
& $python -m unittest tests.unit.tuned_bench.test_fast_validator tests.unit.tuned_bench.test_confirm_arrays
& $python -m bench.tuned.fast_validator runs/tuned-dev runs/tuned-as
& $python -m bench.tuned.confirm_arrays generate --stage dev2 --out runs/bellman-dev2 --reps 10000 --jobs 4
& $python -m bench.tuned.confirm_arrays verify --stage dev2 --out runs/bellman-dev2
```

The audit takes an original [draw archive and matched agentstats results](README.md).
It checks the original manifest, file and draw hashes, replicate indices, and
fresh ten-run gate verdicts. All 6,000 original decisions agreed. The new
arrays have independent streams and reuse the same task probabilities.
Generation requires a new output directory. Use the verify command on an
existing directory.

## What the worker computes

The batched comparator consumes two complete binary arrays of shape
`(replicates, 10, tasks)`, each with 100 or 200 tasks, and a 2- or 3-point
margin. It reproduces the fresh curated `no_regression` requirement and
rejects missing observations and other designs. Each output is a comparison
after the ten runs of each arm, costing 20 launches.

For one arm let c be the vector of task pass counts, y the vector of run pass
counts, and t the total number of passes. Define

```text
O = 10 sum(y²) − t²
P = sum(c (10 − c))
```

The observed and predicted run-rate variances are O and P respectively
divided by 90 times the task count squared. The overdispersion check uses
9O/P against the 95th percentile of a chi-square distribution on 9 degrees
of freedom. P = 0 implies O = 0 for complete labels. When either arm triggers
the check, the comparison uses Welch's t on the ten run rates of each arm.
The degrees of freedom are 9(Oa + Ob)² / (Oa² + Ob²).

In units of total successes, the Welch standard error is sqrt((Oa + Ob)/9).
Otherwise the fixed-case standard error is sqrt(sum(c (20 − c))/19), where
c now pools both arms. The worker uses the 97.5th percentile of the relevant
t or standard normal distribution. PASS includes equality at the lower-bound
cutoff, while BLOCK requires the upper bound strictly below the margin.
Rare event paths and numerical comparisons within the implementation's
roundoff guard go through the installed package. The batched calculation
is a reproduction of the comparator's floating-point rule. Agreement on
saved data and edge tests does not prove agreement for every possible draw.

## Draws and provenance

One uniform float64 variate per task pair goes through the primary cutoffs
in `World.tables[0]`. The generator uses PCG64 with the big-endian integer
SHA-256 of UTF-8 `arci-bellman-1|STAGE|SCENARIO_NAME`. The order is
replicate, round, task. The draw digest covers those pairs as one byte each,
baseline bit plus twice the candidate bit. Both gates see the same first
ten rounds when the ARCI cap permits them. The paired archive holds 20
rounds to allow earlier stops and longer registered ARCI horizons, with
the unscored discovery launch accounted for by the ARCI evaluator.

Each scenario file is a NumPy archive with uint8 arrays `losses`, `gains`,
and `baseline_successes` of shape `(replicates, 20)`, plus an int8
`comparator` vector. The vector encodes PASS as +1, BLOCK as −1 and
INCONCLUSIVE as zero. Load using `numpy.load(path, allow_pickle=False)`.
The generated manifest records source digests, package versions, seeds,
array-file digests and draw digests. The first three draws per scenario
are checked against the installed unmodified gate including its bootstrap
when the cell has at least three draws. Verification checks the file
digests and stage against the saved manifest. For independent verification
of the label digests, regenerate from the same seeds in a fresh directory
and compare manifests. A manifest does not authenticate the producer.

The second development run had 120,000 paired draws across 12 cells, 36
unmodified gate checks, and manifest digest
`9b20b999f8677ee2158d3f338e6439f34490d1bc6e7dc33a4e4befeffa593715`.
Reserve `--stage confirm` for a single frozen candidate and analysis
plan. It disallows `--reps`, generates 20,000 draws per power cell and
100,000 per margin-boundary cell, and uses a separate seed namespace.
The generator only produces common draws and comparator decisions.
Policy locking, ARCI scoring, power comparisons and cost checks belong to
the analysis that consumes those draws.
