# Low-disagreement frontier

**Scope** • [PR #96](https://github.com/ajaysurya1221/agent-reliability-ci/pull/96)
is a research extension of [PR #95](../LOW_RESULTS.md). Nothing here changes
`check-change`, the default rule, the missing-outcome contract or the 20K + 60
pathwise guarantee. See the [editable checklist](TODO.md).

## Decision record

**Decision — reject hybrid.** [The registered screen](evidence/selection_result.json)
covered 1,002,496 campaigns. On B/200/2 at 1.25×, hybrid correctly blocked
2,170 of 14,400 changes. Ledger Apex blocked 2,348. The shortfall was 178
decisions (1.2361 percentage points), beyond the permitted 144. All other
point checks passed. Retain released pair-mode v2 in production. PR #95 is the research reference.
It trailed ledger Apex by 2.04 points on the guarded cell. Do not retune on these observations,
rerun for a different decision, start confirmation, enable a CLI rule or use API
credits on this proposal.

| Fresh screen | Hybrid | PR #95 | Ledger Apex | Released | Raw K10 | Hybrid launches |
|---|---:|---:|---:|---:|---:|---:|
| Dedicated | 43.404% | 42.730% | 37.563% | 24.466% | 42.351% | 19.359 |
| Single design | 42.495% | 41.500% | 37.499% | 24.920% | 42.282% | 19.010 |
| Embedded | 38.981% | 37.549% | 37.533% | 25.195% | 41.764% | 16.104 |
| Dedicated 0.75× | 27.891% | 26.488% | 20.719% | 10.598% | 29.854% | 20.745 |
| D/200/2 at 0.75× | 31.326% | 28.979% | 21.424% | 13.299% | 36.431% | 22.348 |
| B/200/2 at 0.75× | 16.993% | 15.326% | 13.424% | 7.694% | 22.063% | 18.770 |
| B/200/2 at 1.25× | 15.069% | 14.264% | 16.306% | 7.201% | 16.403% | 15.663 |

Rates are correct directional decisions per eligible campaign, including
inconclusive outcomes in the denominator. The embedded row reports power
on 6,144 target exposures and launches across 60,416 admissions. Each of
the final four rows is a subgroup of the dedicated stream. The ledger allows
subgroups to spend savings from other positions. The largest debit was 41,
the largest prefix excess was zero and the largest window excess was 60.
These are selection observations without a confirmatory interval. K10's raw
lead at 0.75× remained 1.963 points. Winning the dedicated average did not
establish leadership on the embedded or 0.75× workloads.

The hybrid arm spent 18,706,282 launches across all nine panels (18.6597
per campaign). A second run using four workers in place of six reproduced
all nine tape digests and the entire result byte for byte. Its SHA-256 is
`9212f64f46021866b0a49827fc9660996e92d70e2a062283945a5ae59509f2dc`.
An independent sum of the archived position counts agreed with the decision.
Replaying identical code establishes reproducibility. The next proposal
still needs independent implementation review.

Two separate analyses inform [future research](design/README.md). A fixed
lottery among the recorded ARCI policies has at most 0.116 points of joint
slack on the two development targets. A [cash-plus-event mixture](design/RESERVE.md)
can preserve evidence on a miss. Its estimated nine-round benefit is 0.21 to
0.59 points on known single-direction working models. Neither result can
rescue this proposal.

The [prospective selection protocol](SELECTION.md) froze one candidate and a
retain-incumbent option. The [registration](evidence/selection_lock.json)
was [pushed](evidence/selection_activity.json) at 18:15:33 UTC on December 17,
2026, 147 seconds before default drand round 6736682. The [full response](evidence/selection_beacon.json)
matched on api.drand.sh and api2.drand.sh. A [retrospective BLS verification](beacon/round-6736682.json)
archives both raw replies and the two negative controls. The original session had
no archived verifier transcript. This check cannot authenticate publication time. We also
verified both historical signatures and recorded the [publication chronology](activity.json)
for PR #95. GitHub activity is an external corroboration, not a signed timestamp.

## What changed

- [Bounds](BOUNDS.md) put spending and error on the same basis. For a homogeneous
  stream at 9.5 mean rounds, the adaptive witness permits at most 36.7946%
  and 24.9597% PASS on D and B respectively at 200 tasks, two points and
  0.75×. Both are upper bounds. Either subgroup of a mixed stream may spend
  a different amount. [K10 on the same witness](bounds_k10.json) makes the
  distinction between nominal and effective error measurable.
- [Certified wagers](PAYOFF.md) use both gains and losses in the screened
  final-round event menu only. Soft PASS tables are unused. At the end of
  a campaign, a predictable choice among priced events can reach the decision
  threshold with exactly the evidence required. All 301 prices are recomputed
  with integer or rational arithmetic. Small suites are checked by enumeration.
- [The controller](control.py) uses remaining affordable rounds, disagreement,
  distance to both thresholds and a retirement price. [The reference](online.py)
  carries both capitals through handoff, handles adverse completions separately
  for each direction and compares exact integers. Quantization changes which
  wager is offered. It never makes a rounded crossing binding.
- History consists of the last 16 observable compatibility flags and 56
  stability flags. Both possible opening paths must reach a paid second round.
  Missing or censored data give no positive vote. Compatibility requires at
  most 4% baseline flips, at most 0.16 changes per task across both rounds,
  and at most 1% repeated differences. Stability also requires identical
  baseline outcomes. After eight admissions, a three-quarter compatibility
  vote enables the direct route. Otherwise the first two campaigns or a
  history with two compatible and five stable flags enable the local route.
  Local starts with two Apex rounds and switches only on a quiet prefix.
  The other campaigns stay on Apex. No future row, workload label or modeled
  truth enters this routing.
- Each campaign gets at most its opening credit plus 20 launches, subject to
  the smaller campaign cap. Unspent allowance accumulates up to 60. Summing
  the credit inequality gives at most 20K + 60 in any K consecutive admissions,
  and 20K from an empty start. This does not give a 20-launch expectation for
  an arbitrary subgroup. A credit balance alone cannot reconstruct a route.

## Development record

These scores come from 1,476,672 simulated campaigns across ten sections.
Index 3 is post-selection. The original receipts for indices 1 and 2 and the
complete sweep logs were not archived. The tuning history cannot be fully audited. See the [dedicated results](evidence/f_mixed.json),
[separate designs](evidence/f_strata.json), [contexts](evidence/f_contexts.json)
and [legacy roster](evidence/f_guard.json). All results below are point estimates.

| Development panel | Hybrid | PR #95 | Raw K10 | Released | Mean launches |
|---|---:|---:|---:|---:|---:|
| Dedicated | 43.296% | 42.644% | 42.311% | 24.360% | 19.357 |
| Single design | 42.641% | 41.641% | 42.403% | 24.929% | 19.013 |
| Embedded | 39.757% | 38.267% | 42.882% | 25.420% | 16.133 |

The embedded score includes 24 target positions per stream. Its cost includes
all 236 admissions. At 0.75× dedicated, hybrid reached 27.954% versus 26.620%
for PR #95 and 30.045% for raw K10. In the 200-task, two-point cells, D
reached 31.286% and B 17.107%. Raw K10 reached 36.397% and 22.381%. The B
1.25× guard had little slack at −0.913 points versus ledger Apex.

Development exposed two failures. At index 1 a preliminary version missed the
B guard at −1.059 points. We changed the small-suite mix, noisy scale and BLOCK
bonus. At index 2 a permissive local path raised mean launches at stress position
364 to 26.357 in 112 streams. Adding five prior stability votes reduced that
estimate to 18.825 on index 3. The local-only ablation remained stronger on
the embedded target but weaker under stress. Any leadership claim must account
for the eligible ablations. We never use the screen to tune these choices.

The [rival replay](evidence/rivals.json) regenerated the three primary tapes,
reproducing the raw K10 counts. The independent [predictable betting policy](competitor.py)
achieved 28.47%, 28.82% and 29.50% respectively. The fixed-look comparator
with law-specific PASS-only calibration reached 37.86%, 37.94% and 38.47%.
Calibrating both directions on those laws gave 38.92%, 38.99% and 39.60%.
Calibration on known laws does not certify anytime validity on every law.
Raw K10 produced false PASS of 3.316% on D and 2.784% on B at the same tilted
exact-margin witnesses, versus the 1/72 ARCI limit in these 200-task cells.

### Cost follow-up

Ten legacy positions had sample means above 20 in 240 streams. The largest
was 20.567 launches. [A separate probe](evidence/cost_probe.json) used 800
independent two-round prefixes at each of 1,084 positions and 24,000 independent
campaigns at each of those ten positions plus stress 364. The largest upper
bound across those eleven was 19.9534 launches, rounded up. This is a targeted
development check. Qualification still requires all 1,084 simultaneous bounds.

For each of three rosters, estimate mean compatible and stable prefix
probabilities including censored prefixes. Upper bound each using a one-sided
Hoeffding radius with tail 0.05/17. For a focal position at uniform ordinal
t in a permutation of N, expose predecessors backwards. Even after exclusion
of the focal position and earlier exposures, the probability of a compatible
prefix in the last 16 is at most min(1, Nq/(N−16)) for roster upper bound q.
Use the analogous Ns/(N−56) for stability. Binomial tail domination averaged
over t bounds direct activation H and local activation J. For J include the
two cold starts and ignore the requirement for two compatible votes.

Let A be the natural Apex charge on a fresh independent focal draw. A prior
or non-switching local path costs at most A, accounting for the ledger deadline.
Other paths cost at most 41. History events are independent of the new focal
draw, and their dependence on opening credit need not be modeled. Thus mean
cost is bounded by E[A + J·I(quiet)·(41−A)] + 38H. The term inside the
expectation lies in [3,41]. On the independent focal simulations use eleven
more one-sided Hoeffding bounds at 0.05/17, conditional on the prefix study.
The union bound covers the six rate and eleven cost inequalities together.

## Reproduction

Use a full clone with the pinned Gate 2 commit and the isolated numerical
validator. The [workflow](../../.github/workflows/low-research.yml) specifies
Python, wheel hashes and test commands. On Linux, in that environment, run

~~~sh
export PYTHONPATH=src:. OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m bench.frontier.payoff
python -m bench.frontier.tables
python -m bench.frontier.bounds --check bench/frontier/bounds.json
python -m bench.frontier.bounds_k10 --check bench/frontier/bounds_k10.json
python -m bench.frontier.report bench/frontier/evidence/f_*.json
python -m bench.frontier.beacon.publication
python -m bench.frontier.selection audit
~~~

Audit checks the published summary. Read the [signature instructions](beacon/README.md)
and verify the expected round 6736682 before a numerical replay. Use a new
empty directory and keep the published artifacts read-only.

~~~sh
dest=$(mktemp -d)
cp bench/frontier/evidence/selection_{lock,beacon}.json "$dest/"
status=0
python -m bench.frontier.selection run --workers 4 --root "$dest" || status=$?
test "$status" -eq 0 || test "$status" -eq 4 || exit "$status"
cmp "$dest/selection_result.json" bench/frontier/evidence/selection_result.json
~~~

Code 4 means a valid screen that rejected the proposal. A matching file
checks numerical reproduction including every tape hash. It cannot prove
the scientific assumptions or independence of the implementations.

To regenerate development evidence separately, use another empty directory.

~~~sh
out=$(mktemp -d)
python -m bench.frontier.study --index 3 --streams 1400 --sections mixed --output "$out/f_mixed.json"
python -m bench.frontier.study --index 3 --streams 84 --sections single homogeneous --output "$out/f_strata.json"
python -m bench.frontier.study --index 3 --streams 288 --sections outside transfer transition boundary --output "$out/f_contexts.json"
python -m bench.frontier.study --index 3 --streams 240 --sections stress historical other --output "$out/f_guard.json"
python -m bench.frontier.rivals "$out"/f_*.json --output "$out/rivals.json"
python -m bench.frontier.cost_probe --out "$out/cost_probe.json"
~~~

See [the pilot design](SHADOW.md) for the evidence and controlled runner
needed before any API spending. Keep API credentials, task fixtures,
private provider logs and seeds out of this repository.


## Other changes in this research stack

The diff also includes historical scorecard test maintenance, Python compatibility
fixtures, CI configuration, a planning regression test and an exploratory Apex
cost-script portability fix. These changes supply no evidence for hybrid.
The pinned validator runs on pushes to both research branches and on PRs
targeting them, and fails on skipped research tests. The immutable screen
must replay as a completed miss (exit 4). Exit 3 signals invalid evidence.
