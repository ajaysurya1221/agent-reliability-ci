# Centered successor comparison

**Research only.** This experiment uses opened panels. It cannot authorize
a preview, live provider access or a release. The [PR review](CENTERED_REVIEW.md)
and [qualification requirements](CENTERED_QUALIFICATION.md) still apply.

## Decision

Can a campaign with a fixed rule, an expected cost target of 20 launches
per workload and a maximum of 41 outperform agentstats K10? Pay one launch
for discovery and two per completed paired round. K10 uses ten launches
on each side. Use the same underlying draws. Every unresolved campaign
counts as a miss on a power endpoint. Publish costs for every comparator,
including the two original Centered schedules and uncapped Tango.

Compare 100 and 200 tasks with margins of two and three percentage points.
Keep the 20/50-task archived regression check unchanged. Distinguish

- mean accuracy over four primary endpoints on the two original panels
- all transfer settings and the unchanged transfer subset
- balanced intermittent swaps at 50%, 75%, 90% and 95%
- two additional regressions with simultaneous gains
- independent synthetic effects and the exact decision boundary
- near-margin costs on empirical paired laws with varied dependence.

The four ordinary endpoints are unchanged, balanced permanent swaps,
uniform loss of twice the margin and concentrated permanent loss of twice
the margin. Require a positive simultaneous paired lower bound versus K10
on **each** endpoint for a four-endpoint lead. Apply that criterion to
primary and transfer separately. Report the four intermittent comparisons
and raw Tango separately. Report pooled and individual results even when
a gate fails. The independent-panel preview standard also requires the
one-point noninferiority guard against K10 and both original Centered
schedules in each panel cell. These familiar panels can reveal failures.
They cannot qualify a release.

## Alternatives

Three separate research implementations reuse the exact integer product
and completion logic. No provider name, panel ID, workload label, realized
target, future outcomes or cost rank is an input to a running campaign.

- [Continuation values](night_stop_model.py) change the actions from
  historical tables and use decisions at completed looks to stop
  unpromising paths. The working model uses dispersion, recurrence and
  directional wealth. See the [training code](night_stop_fit.py).
- [Posterior shrinkage](night_shrink.py) uses a working model of ordinary
  noise versus intermittent or persistent changes to predict signed
  differences. It limits stake size when the upper constraint would
  erase a useful shift. The model probabilities only determine actions.
- [Time-varying stakes](night_stake.py) estimate variation in the paired
  differences. They interpolate an inverse-variance stake and a stake
  proportional to the square root of log distance divided by remaining
  variance. The first two rounds have separate fixed stakes. Project
  the signed strict-majority predictions onto the support below. After
  3, 5, 7, 10, 14 and 17 rounds a negative integer score retires both
  directions. A [smooth surrogate](night_stake_soft.py) fits all looks
  together. [Integer coordinate search](night_stake_train.py) then
  optimizes the deterministic stopping rule. No sampled continuation
  coin enters inference.

The [stake exploration](night_stake_screen.py) examined 180 profiles per
design. Its optimistic screening proxy can use an unattainable separate
cut per known cell. Never quote that proxy as power. Subsequent exploratory
screens compared ten profiles per design with nine predictors, ten with
sixteen predictors and four with jointly fitted continuation. Profile
choice included engineering judgment. The [calibration comparison](night_stake_calibrate.py)
uses fixed profiles with 24 predictors, with and without supplemental
budget examples. One supplemental run reached all 41 launches on a
concentrated boundary. Another preliminary check found excessive cost
on intermittent thinning of balanced swaps. The [expanded fit](night_stake_joint.py)
therefore adds uniform and balanced-swap effects near the margin for
both independent task resampling and whole-round resampling. Development
draws, including any inspected mixtures, are spent for future confirmation.

## Conditional guarantee

Fix the ordered tasks, horizon, margin, rule, pairing and analysis
before the campaign. Use the [Centered v2 assumptions](../docs/STATISTICS_CENTERED_V2.md).
The latent differences must be conditionally independent across tasks
given the entire pre-round information, including prior missingness,
arm order and any assignments. Within-pair dependence is allowed.
For every reached round the conditional mean task loss must lie on the
tested null side. A campaign-wide time average is insufficient.

For sign s = +1 on PASS and −1 on BLOCK, margin m, stake a/64 and
zero-sum shifts δ, the factor is

    Fᵢ = 1 + s (a/64) (Dᵢ + m − δᵢ) / (1 − s m).

All stakes and shifts are fixed before revealing the round. The stake
is common to tasks in its direction. A zero stake gives factor one.
Continuation and shrinkage keep the 1/2 floor of the original product.
The time-varying family instead predeclares integer floor units f.
For positive a ≤ 64 − f its projection imposes

    s δᵢ ≤ (1 − s m) ((64 − f)/a − 1).

At the worst possible difference s Dᵢ = −1 this gives Fᵢ ≥ f/64 > 0.
Pinning a group at the upper constraint redistributes the residual among
the remaining groups. Rounding shifts separately would endanger the exact
zero sum. The [support tests](../tests/unit/night_stake/test_stake.py)
exercise the faces of that projection. The stake family uses f = 16, 8,
4, 16 respectively in design order 100/2, 100/3, 200/2, 200/3.

Under the corresponding directional null the arithmetic mean of the
conditional factor expectations is at most one. Independence makes the
conditional expectation of the round product the product of those
expectations. The arithmetic–geometric mean inequality bounds it by one.
For missing arms, take the worst compatible difference in each direction.
By monotonicity this only reduces the product for the same action and
past. No comparison between different imputed histories is needed.

The resulting nonnegative wealth is a supermartingale. The threshold
remains 40. By Ville's inequality the probability of ever making a
wrong directional call is bounded by the corresponding initial wealth
divided by 40.

| Tasks | Initial PASS | Initial BLOCK | False PASS | False BLOCK |
|---:|---:|---:|---:|---:|
| 100 | 1 | 1 | 1/40 | 1/40 |
| 200 | 5/9 | 4/5 | 1/72 | 1/50 |

A simultaneous crossing forces a hold. A sole BLOCK precedes the
missing-arm error check. A baseline or missingness veto can withhold a
PASS. No diagnostic turns an inconclusive path into a claim.
The [independent rational replay](night_oracle.py) checks the full wealth,
floor, partial-label bound, first crossing, terminal verdict and horizon.
The simulator sends ambiguous floating-point comparisons back to the
integer path. Both roles use a single preselected rule per campaign.

An outage shared by tasks can violate the guarantee. The whole-round
and partially shared simulations measure sensitivity under that possibility.
Do not switch methods after looking at data. For dependent tasks use
a separately registered [round model](centered_round.py) when its own
assumptions hold, or withhold inference.

## Selection and fresh evaluation

### Comparator correction

The first post-selection run stopped at an agentstats audit disagreement
before a main report existed. The fast check compared unrounded limits.
Agentstats 0.14.0 rounds to six decimals before comparing the lower bound
with `>=` and the upper bound with `<`. Both directions can change at the
margin. The [corrected K10 evaluator](night_k10.py) delegates the full
rounding interval, the shock-selection boundary, rare events and arms with
zero predicted variance to the installed package. Each batch also checks
one full decision against the package. See [the regression cases](../tests/unit/night_selection/test_gate.py).
The original scored checkpoints are excluded. Repeat all development
draws with the correction, keep policies and ranking criteria fixed,
register again and use a fresh scoring seed. The correction applies to
both successor studies and to their independent confirmation runner.
Earlier archived comparisons retain their original scoring code.
The [additional comparator audit](night_k10_audit.py) checks every
decision on a separate sample of 4,096, including rare and invariant
arms and shared shocks. All matched the [installed gate](night_k10_audit.json).

### Registration

The [main harness](night_eval.py) registers each candidate, all method
settings, actual source hashes, runtime versions, panel hashes, sample
counts, scoring order and uncertainty allocations. Its 508 settings
contain 32 primary, 64 transfer, 48 challenge, 360 independent and four
heterogeneous boundary settings. The [stress harness](night_stress.py)
adds 576 settings. It crosses 24 historical designs with initial
uniform or balanced-swap conditions, losses of 0.5, 0.75, 1 and 1.25
times the margin and three resampling designs. The last three designs
draw taskwise, by a shared round and by a fair mixture of those laws.
The same taskwise marginal pair laws apply across layouts.

Use the [development selector](night_select.py) once on these two
development reports. First prefer no observed main mean over 20 and
no supported stress overrun. Next minimize excess over 20 main or
20.35 stress in the screening estimates. The extra 0.35 in screening
allows for noise in the smaller diagnostic. It never changes the
final 20-launch requirement. Among ties maximize a weighted mean of
paired gains versus K10. Primary, transfer, challenge, unchanged
transfer, intermittent and independent endpoint weights are 3, 2,
1, 2, 1 and 1. The score subtracts 0.35 times root mean squared
negative panel gaps and 0.01 times root mean squared excess stress
cost. Remaining ties favor lower peak main cost and then name.
The four choices depend only on task count and margin.

Freeze this choice in [the research dispatcher](night_best.py).
Register the resulting rule and the stress study before generating
a new random seed with the operating system. Use distinct draw domains
and common draws across methods. The local order is reproducible
from the receipts but lacks independent proof of chronology. No
selection or refitting is allowed on those scored results.

The [intervals](night_eval_stats.py) quantify simulation noise conditional
on the draws' laws. Each study separately allocates 0.015 to paired power,
0.015 to costs and 0.02 to directional checks, using Bonferroni over
its registered comparisons. Within a cell, power uses the better of
Hoeffding and empirical Bernstein with equal shares. Grouped power
uses independent bounded differences because the cells have different
laws. Cost uses the tightest of three simultaneous upper limits with
equal shares, from Hoeffding, empirical Bernstein and summing exact
one-sided binomial bounds over each launch tail. Stress also computes
lower cost limits by reflection, splitting its allocation between directions.
An upper limit above 20 fails to establish affordability. Only a lower
limit above 20 supports excess cost. The two studies' cost families
together have error probability at most 0.03 by union bound. Error checks
use exact binomial upper limits. The analytic conditional proof is
essential regardless of how many draws pass.

The endpoint summaries weight draws equally within each group and keep
inconclusive paths in the denominator. Do not interpret whole-round
resampling as a new independent client sample. The three required
external panels, independent registration, Linux evidence, operational
validation and live pilot remain separate gates.
