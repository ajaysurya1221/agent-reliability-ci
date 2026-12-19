# Low-disagreement head-to-head

**Sparse passed the registered historical comparison.** It caught 91.70%
of planted regressions versus 85.66% for agentstats 0.14.0 and passed
96.38% of unchanged versions versus 94.93%. On average it used **13.53
launches**, 32.35% fewer than the comparator's 20. Results are conditional
on two archived tool setups. See the [design](SPARSE_PROTOCOL.md),
[statistical contract](../docs/STATISTICS_SPARSE.md), [policy lock](sparse_lock.json)
and [complete results](sparse_results.json).

**Use only on independent task pairs.** A candidate-only shared incident
raised wrong PASS to 36.07% in a stress test. The new rule stays opt-in.
The default and the prior higher-disagreement Bellman rule are unchanged.

## What the gain buys

| Correct decision | Sparse | agentstats | Gain in points | Simultaneous lower bound | Sparse mean launches |
|---|---:|---:|---:|---:|---:|
| PASS unchanged | 96.384% | 94.927% | +1.457 | +0.778 | 11.66 |
| BLOCK loss of twice the margin | 91.696% | 85.664% | +6.031 | +5.352 | 15.40 |

Across 160,000 paired campaigns per endpoint, Sparse passed 3,418
unchanged versions that agentstats did not, while 1,087 went the other
way. Sparse alone caught 11,213 regressions, versus 1,563 caught only
by agentstats. This amounts to **42.1% fewer missed regressions** and
**28.7% fewer missed unchanged versions**. Misses include unresolved
comparisons. Sparse incorrectly passed two of the 160,000 planted
regressions. Agentstats incorrectly passed none.

The [earlier Bellman rule](BELLMAN.md) on these same draws reached
97.59% PASS and 92.61% BLOCK but averaged 22.95 and 24.84 launches.
The new rule switches between tables for 1% and 6% disagreement using
only previous complete rounds. It also stops with INCONCLUSIVE when an
estimate stays close to the margin late in a campaign. The
[implementation](../src/arci/sparse.py) uses exact wealth comparisons and
does not depend on the provider name or the true loss.

## All 16 power settings

Each rate uses 20,000 paired resamples. Launch columns give the arithmetic
mean for Sparse. Agentstats always used 20 launches.

| Panel | Tasks | Margin | Sparse PASS | agentstats PASS | Launches | Sparse BLOCK | agentstats BLOCK | Launches |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| oa-tool | 100 | 2 pts | 73.505% | 68.430% | 19.50 | 56.065% | 49.015% | 19.56 |
| oa-tool | 100 | 3 pts | 99.180% | 96.540% | 16.07 | 90.915% | 78.805% | 19.57 |
| oa-tool | 200 | 2 pts | 98.415% | 94.515% | 16.52 | 93.280% | 81.430% | 19.01 |
| oa-tool | 200 | 3 pts | 99.970% | 99.930% | 8.26 | 99.315% | 97.305% | 12.72 |
| an-tool | 100 | 2 pts | 100% | 100% | 11.03 | 95.285% | 83.660% | 18.90 |
| an-tool | 100 | 3 pts | 100% | 100% | 8.39 | 99.125% | 96.535% | 13.10 |
| an-tool | 200 | 2 pts | 100% | 100% | 8.12 | 99.610% | 98.615% | 11.93 |
| an-tool | 200 | 3 pts | 100% | 100% | 5.41 | 99.970% | 99.950% | 8.38 |

Sparse led in 12 settings and tied in four where both methods passed
every unchanged campaign. The largest improvement was **12.11 percentage
points** in BLOCK on oa-tool with 100 tasks and a three-point margin.
Individual differences as small as 0.020 points are descriptive.
Only the two endpoint averages have simultaneous confidence bounds.

The largest empirical mean across all 32 settings, including diagnostics,
was 19.5727 launches. Across power scenarios, 17.62% of Sparse campaigns
exceeded 20 launches. The observed maximum was 41 and cell-level 95th
percentiles reached 37. A single campaign may require more than the mean.

## What the data establish

The [archived loader](tuned_history.py) checks 32 paired rounds per setup
against a pinned Git inventory. We rank IDs by SHA-256, use the first
100 or 200 tasks, resample whole rounds with replacement and randomly swap
arms. Unchanged disagreement ranged from 0.78% to 6.50%. For a planted
regression each candidate pass is flipped with probability twice the
margin divided by that panel's pooled pass rate. This specifies an
expected loss across the resampling distribution. It does not represent
a measured degradation in a deployed model.

The [generator](sparse_arrays.py) uses separate development and confirmation
PCG64 streams. The [confirmation manifest](sparse_manifest.json)
contains seeds and draw hashes. We used 256,000 development draws before
the 440,000 confirmation draws. Within each design the different truths
use common random numbers. The [analysis](sparse_compare.py) gives each
design equal weight and compares paired success indicators in [−1,1].
A Bonferroni correction over the two one-sided Hoeffding bounds subtracts
√(2 ln(40) / 160,000) from each average gain. This quantifies resampling
uncertainty conditional on the archived data. It cannot measure uncertainty
from new workloads, task selection or provider changes. The low-disagreement
protocol requires positive simultaneous lower bounds. Under the earlier
synthetic study's extra two-point improvement threshold, PASS would fall
short.

Both ARCI rules used their production state machines with a charged
discovery launch and two launches per evaluated round. The comparator
used a fixed look after ten fresh runs of each arm on the same initial
data, with no stored baseline or extra looks. Its [batch implementation](tuned/FAST_VALIDATOR.md)
uses the installed agentstats 0.14.0 gate for numerical edge cases.
All 96 unmodified package checks and 8,000 additional installed-gate
checks agreed. The additional checks skip the unrelated reliability
bootstrap. They do not establish equivalence on every possible input.

## Guardrails and failures

- **Real historical order.** On the first 20 archived rounds without
  resampling or planted losses, both gates passed all eight unchanged
  checks. Sparse used 11.25 launches on average, ranging from 5 to 21.
  The nested settings overlap. See [chronological results](sparse_guard_results.json).
- **At the margin.** Across 80,000 historical resamples at equality,
  Sparse wrong PASS and BLOCK averaged 1.01% and 1.11%, with a maximum
  directional rate of 1.84%. Agentstats averaged 2.60% and 1.62%.
  Historical within-round dependence can affect both methods.
- **Independent synthetic check.** Across 160,000 boundary campaigns
  with 1% or 6% reference disagreement, the largest raw directional
  crossing rate was 1.765%. The largest of 16 Bonferroni-adjusted
  one-sided Wilson upper bounds was 2.039% rounded up. These checks
  support an implementation audit. The [proof](../docs/STATISTICS_SPARSE.md#why-anytime-validity-is-retained)
  supplies the exact 2.5% per-direction guarantee under its assumptions.
- **Prior synthetic workload.** Rescoring all 560,000 earlier paired draws
  under the original Bellman rule reproduced every statistical output
  including verdicts and cost histograms. See [the guard script](sparse_guard.py).
  Sparse rejects 20- and 50-task designs. There is no claimed improvement
  on those sizes.
- **Shared incidents.** Across 40,000 simulations, 20% of rounds had a
  candidate-only incident that independently flipped 40% of its passes.
  Wrong PASS averaged **36.07% for Sparse, 15.44% for Bellman and 10.20%
  for agentstats**. The common event breaks conditional independence
  across tasks. Sparse often sees enough clean rounds to pass before a
  disruption arrives. Consider [round mode](../docs/STATISTICS_TUNED.md)
  if a common disruption is plausible. Do not infer independence from
  the absence of a warning.

A simple limit explains the last result. Suppose unchanged data have
average baseline pass rate p. In a second world, an independent incident
each round turns every candidate success into a failure with probability
m/p. This puts the second world exactly at the loss margin m. If no
incident occurs in 20 rounds, the observations match the unchanged
world. A gate valid even for this dependence must have unchanged PASS
probability at most 0.025 / (1 − m/p)²⁰. At p = 0.8 and m = 0.02 that
is about 4.15%. No rule with that stronger guarantee can deliver the
high clean-suite power reported above on this horizon.

## Independent task IDs

On [32,000 additional paired draws](sparse_disjoint_results.json) using
ranks 201–300 or 201–400, Sparse again led in 12 settings and tied in
four. PASS gained 0.69 points and BLOCK gained 6.24. Mean launches
were 12.46 and 16.44 respectively. The an-tool 100-task regression
with a two-point margin averaged **20.208** launches. This misses the
per-setting budget on the extra panel. These task IDs are distinct,
but they use the same historical rounds. Keep this diagnostic separate
from the registered comparison.

A separate [60,000-draw sensitivity analysis](sparse_cap_results.json)
used new streams at 100 tasks and two points, including previously unused
ranks 401–500. The uncapped rule averaged 20.32 launches on regressions.
A uniform `--max-launches 31` reduced the regression mean to 19.58.
It brought the earlier problem setting down to 19.57, but both new
401–500 regression settings still exceeded 20. The cap also reduced
unchanged PASS to 85.86% against 86.87% for agentstats. I kept the
original policy. A cap of 31 is no general fix.

## Fresh model runs

The [CLINC150 replication](SPARSE_CLINC.md) used the same pinned
GPT-4.1 mini configuration for both arms, with a separate request for
every item. We collected 8,000 predictions covering 20 complete rounds
and 200 tasks per arm. No requests failed. The nested 100- and 200-task
panels had 5.15% and 4.125% disagreement. We then applied predeclared
deterministic losses relative to the observed candidate. These are
planted changes. No real model degradation is asserted.

| Comparison | Both gates | Sparse mean launches | agentstats launches |
|---|---|---:|---:|
| Identical configuration | 4 PASS | 7.0 | 20 |
| Planted regression of twice the margin | 3 BLOCK, 1 INCONCLUSIVE | 19.5 | 20 |
| Planted change at the margin | 4 INCONCLUSIVE | 19.5 | 20 |

The two gates agreed in all 12 replays. The unresolved regression was
100 tasks and two points. Sparse used 29 and 23 launches in two
regression cases. Across the eight power comparisons, Sparse averaged
13.25 launches, a 33.75% saving. This is a cost win with tied verdicts
on a single collection. The nested replays share outputs and cannot
establish population power. We collected every round to enable offline
replay, so the savings are estimated stopping costs. See the
[receipt audit](sparse_clinc_results.json) and
[portable scored panel](sparse_clinc_panel.json).

An earlier [Banking77 collection](sparse_live_results.json) stopped
after two transport timeouts in 2,000 attempts. Only three full paired
rounds preceded the first error. The registered ten-round minimum was
unmet. No performance comparisons use Banking77 and no request was
retried. CLINC150 was registered separately after those timeouts with
a longer wait and explicit handling of missing labels.

Including four disjoint pilot requests per dataset, returned token
counts across both studies correspond to **$2.62** at the
[standard GPT-4.1 mini rates](https://developers.openai.com/api/docs/models/gpt-4.1-mini)
of $0.40 per million input and $1.60 per million output tokens.
The local ledger additionally reserves $0.41904 per timed-out request,
for **$3.46** including those reservations. These figures do not verify
an invoice. No Anthropic or TypeSafe credits were used.

### Exploratory resampling of the live panel

After the chronological replay, we applied the historical method to the
[CLINC150 panel](sparse_panel_results.json) with 2,000 draws per power
setting. Each draw sampled whole paired rounds with replacement and
random arm swaps. Planted regressions used independent candidate thinning
with expected loss of twice the margin. This answers a different question
from deterministic thinning on the actual timeline.

| Endpoint | Sparse | agentstats | Gain in points | Sparse mean launches |
|---|---:|---:|---:|---:|
| Unchanged PASS | 94.80% | 93.16% | +1.64 | 13.96 |
| Planted BLOCK | 87.95% | 80.90% | +7.05 | 17.02 |

Sparse led in seven settings and tied in one. The largest mean launch
count was 19.307. These 16,000 draws reuse the original 20 rounds.
They are exploratory, separate from the predeclared comparison and
not additional live executions.

## Run the comparisons offline

Use PowerShell in the repository root with fresh output paths. The
isolated validator used agentstats 0.14.0, NumPy 2.5.5 and SciPy 1.18.1.
The historical checks require the [pinned Git objects](tuned_history.py).
The first command after environment setup reproduces all 12 CLINC150
comparisons from the portable labels without credentials.

```powershell
$env:PYTHONUTF8 = '1'
$env:PYTHONPATH = 'src;.;.venv/Lib/site-packages'
$py = '.venv/validator/Scripts/python.exe'
& $py -m bench.sparse_panel --out runs/clinc-resample-copy.json
& $py -m bench.sparse_arrays generate --stage confirm --out runs/sparse-copy --jobs 5
& $py -m bench.sparse_arrays audit --stage confirm --out runs/sparse-copy --jobs 4 --count 250
& $py -m bench.sparse_compare --stage confirm --input runs/sparse-copy --jobs 5 --out runs/sparse-copy.json
& $py -m bench.sparse_disjoint --jobs 3 --out runs/disjoint-copy.json
& $py -m bench.sparse_cap --jobs 3 --out runs/cap-copy.json
& $py -m bench.sparse_guard --jobs 4 --out runs/guard-copy.json
& $py -m pytest -q -o addopts= --tb=short tests/unit/tuned_bench
```

The guard command uses the original `runs/bellman-confirm` arrays.
If absent, follow the [earlier generation instructions](BELLMAN.md#reproduction)
and supply the directory with `--primary`. Development used
`--stage dev` in the arrays and comparison commands with a separate
output directory. For the two local ledgers, when original receipts
are available, run the following verification commands. These only
read records and write new summaries.

```powershell
& $py -m bench.sparse_live_replay --input runs/sparse-live --out runs/banking-check.json
& $py -m bench.sparse_live_replay --input runs/sparse-clinc --out runs/clinc-check.json
```

## Verification

The focused Windows test selection in a fresh shell was the
[earlier selection](BELLMAN.md#verification) plus the two sparse
campaign and kernel test files. The public selection omits 16 private
provider-ledger tests from the original run.

```powershell
$env:PYTHONUTF8 = '1'
$paths = @(
    'tests/unit/change/test_sparse_campaign.py'
    'tests/unit/change/test_sparse_kernel.py'
    'tests/unit/change/test_bellman_campaign.py'
    'tests/unit/change/test_bellman_kernel.py'
    'tests/unit/change/test_bellman_replay.py'
    'tests/unit/change/test_tuned_campaign.py'
    'tests/unit/change/test_tuned_kernel.py'
    'tests/unit/change/test_tuned_replay.py'
    'tests/unit/change/test_tuned_plan.py'
    'tests/unit/change/test_tuned_policy.py'
    'tests/unit/tuned_bench'
    'tests/unit/tuned_history'
    'tests/unit/change/test_interval_plan.py'
    'tests/unit/change/test_interval_replay.py'
    'tests/unit/planning/test_plan_change_v2.py'
    'tests/unit/docs/test_interval_status_docs.py'
    'tests/acceptance/test_suite_gate.py'
    'tests/acceptance/test_suite_schedule.py'
    'tests/acceptance/test_suite_schema.py'
    'tests/acceptance/test_suite_stats.py'
    'tests/acceptance/test_newcombe.py'
)
.venv/Scripts/python.exe -m pytest -q -o addopts= --tb=short @paths
```

The final run finished with `1108 passed, 22 skipped`. Twelve cases
require a POSIX observer and ten need the isolated validator packages.
The validator suite finished with `55 passed`. All 19 Git Bash Action
validation cases passed. The Windows adapter exercised real launches
and replay. Native POSIX process cleanup remains unverified on this host.
Ruff format and lint checks and strict basedpyright passed. No package
or Action release was published.
