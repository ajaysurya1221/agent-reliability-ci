# Paired development replay at 89 tasks and five rounds

**Keep the incumbent.** C1 and simplex improved on the released rule in the
homogeneous simulation. Both lost unchanged-case PASS probability on both
heterogeneous profiles while spending more launches. Every paired interval
for simplex minus C1 included zero. Simplex also requires the full five rounds
and a single terminal read. This exploratory comparison provides no held-out
evidence, production qualification or live authorization.

## How the panels were constructed

Each row uses 2,048 independent synthetic campaigns with a five-point margin.
All methods in a row see the same potential five-round panel. An anytime rule
uses its prefix through the first stop. The [original generator](development.py)
and seeds reproduce every count and launch total for all six methods in
[development.json](development.json), including the sparse boundary. The
[paired receipt](paired.json) retains all six on those four laws.

The two [ForgeCode examples](../../examples/terminal_bench/README.md) supply
separate *profiles*. For each file and task, take its observed pass count
divided by five as the baseline probability p. Both profiles have mean
μ = 364/445. At loss L of 0, .05 or .10 use candidate probability
p × (1 − L/μ). The mean loss is exactly L. Generate fresh independent
Bernoulli draws for each arm, round and task with exact rational thresholds.
Keep the same pilot disagreement .18 and C1/simplex stake 9/32 in every case.
No parameters were selected using these draws.

The unchanged profiles imply average disagreement 5.39% for Opus and 7.55%
for GPT, well below the fixed pilot. The five-trial estimates set some
probabilities to exactly zero or one. This construction ignores estimation
uncertainty and shared shocks. It simulates changes within each profile,
without inferring which original submission performs better. These examples
were already explored and cannot support independent confirmation.

## Decisions and launch costs

Entries are PASS / BLOCK counts. At exactly five points of loss both
directions are errors. At zero loss the target is PASS and at ten points the
target is BLOCK. All remaining campaigns were inconclusive. No double hits
or errors occurred in the execution model. Launches count one discovery plus
two starts per scored round. The common maximum is 11. Simplex always uses
all 11. Early stops reduce realized mean cost for the two anytime rules.
No live commands ran.

| Profile | Loss in points | Released | C1 | Simplex | Mean launches released / C1 / simplex |
|---|---:|---:|---:|---:|---:|
| Homogeneous | 0 | 738 / 0 | 878 / 0 | 893 / 0 | 9.848 / 9.867 / 11 |
| Homogeneous | 5 | 10 / 13 | 13 / 15 | 12 / 8 | 10.948 / 10.959 / 11 |
| Homogeneous | 10 | 0 / 527 | 0 / 673 | 0 / 667 | 10.147 / 10.146 / 11 |
| Sparse | 5 | 0 / 0 | 0 / 0 | 0 / 0 | 11 / 11 / 11 |
| Opus profile | 0 | 1893 / 0 | 1823 / 0 | 1822 / 0 | 7.502 / 8.737 / 11 |
| Opus profile | 5 | 7 / 10 | 4 / 6 | 5 / 5 | 10.979 / 10.995 / 11 |
| Opus profile | 10 | 0 / 1168 | 0 / 1137 | 0 / 1115 | 9.173 / 9.689 / 11 |
| GPT profile | 0 | 1667 / 0 | 1636 / 0 | 1624 / 0 | 8.208 / 9.029 / 11 |
| GPT profile | 5 | 12 / 14 | 5 / 7 | 4 / 6 | 10.951 / 10.984 / 11 |
| GPT profile | 10 | 0 / 985 | 0 / 1003 | 0 / 993 | 9.487 / 9.847 / 11 |

## Where the decisions differ

The first two columns of counts below show campaigns reaching the target
under only the first or only the second rule. The difference, Monte Carlo
standard error and pointwise 95% interval are in percentage points.
The receipt includes both directional comparisons even at the boundary.

| Profile, target | First − second | First only | Second only | Difference | MCSE | 95% interval |
|---|---|---:|---:|---:|---:|---:|
| Homogeneous, PASS | C1 − released | 153 | 13 | +6.84 | .61 | [5.06, 8.58] |
| | Simplex − released | 198 | 43 | +7.57 | .74 | [5.32, 9.79] |
| | Simplex − C1 | 62 | 47 | +0.73 | .51 | [−.92, 2.38] |
| Homogeneous, BLOCK | C1 − released | 163 | 17 | +7.13 | .64 | [5.26, 8.97] |
| | Simplex − released | 186 | 46 | +6.84 | .73 | [4.60, 9.04] |
| | Simplex − C1 | 56 | 62 | −0.29 | .53 | [−2.01, 1.42] |
| Opus, PASS | C1 − released | 0 | 70 | −3.42 | .40 | [−4.44, −2.35] |
| | Simplex − released | 1 | 72 | −3.47 | .41 | [−4.55, −2.34] |
| | Simplex − C1 | 3 | 4 | −0.05 | .13 | [−.53, .44] |
| Opus, BLOCK | C1 − released | 23 | 54 | −1.51 | .43 | [−2.89, −.13] |
| | Simplex − released | 35 | 88 | −2.59 | .54 | [−4.29, −.88] |
| | Simplex − C1 | 12 | 34 | −1.07 | .33 | [−2.15, .01] |
| GPT, PASS | C1 − released | 13 | 44 | −1.51 | .37 | [−2.69, −.33] |
| | Simplex − released | 20 | 63 | −2.10 | .44 | [−3.50, −.69] |
| | Simplex − C1 | 12 | 24 | −0.59 | .29 | [−1.56, .40] |
| GPT, BLOCK | C1 − released | 56 | 38 | +0.88 | .47 | [−.67, 2.41] |
| | Simplex − released | 76 | 68 | +0.39 | .59 | [−1.50, 2.27] |
| | Simplex − C1 | 29 | 39 | −0.49 | .40 | [−1.81, .84] |

For n campaigns and discordances a and b, the difference is
100(a − b)/n. The paired standard error is
100√{[n(a + b) − (a − b)²] / [n²(n − 1)]}. Each discordant count has a
binomial marginal. Invert its exact tails at 1/80 each, round the limits
outward to 0.01 percentage point, then subtract opposite endpoints. A union
bound on the four tails gives at least 95% coverage for one difference,
including when no discordances occur. Intervals concern Monte Carlo
uncertainty conditional on the specified laws. There is no adjustment across
the many exploratory contrasts. The [validity arguments](README.md) are
separate from these finite simulations.

## Reproduce

Run `python -B -m bench.audit_exact.paired` from the checkout root. The script
prints JSON and checks the original tallies, designs and public source hashes.
Panel digests hash the differences offset by one, one byte each, in campaign,
round and task order. Profile tasks are sorted by ID. Each profile seed is the
literal `plugin_seed`, filename and condition joined by slashes. The receipt
has SHA-256 `1a5d0dbf28e3b6a03b7ce5e877e687a2e28491d918f40b159ac277b268751f95`
with LF line endings.
