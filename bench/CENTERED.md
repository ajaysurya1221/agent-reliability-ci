# Centered policy study

For the four registered tests, the centered policy got **93.56%** of decisions
right versus **90.61%** for agentstats 0.14.0 at ten fresh runs per arm.
It used 14.25 launches on average versus 20. The main gain over ARCI sparse/1
came when a release improved some tasks and broke as many others.

These are conditional simulations on two archived panels. The results support
the comparison on this design. They do not establish a universal cost bound
or certify statistical validity in the presence of correlated failures.
See the [anytime argument](../docs/STATISTICS_CENTERED.md) and the
[release checks and real-change replay](CENTERED_VALIDATION.md).

## Locked comparison

The [development lock](centered_lock.json) fixes the registration for each
task count and margin, the 32 primary cells, and the decision criteria.
The [confirmation receipt](centered_results.json) covers 20,000 new draws per
cell. Every method sees the same campaigns. Unresolved outcomes count as
misses. The table gives the fraction returning the correct decision, and
the gain and its simultaneous one-sided 95% lower bound in percentage points.

| Workload | Correct | Centered | K10 | Gain | Lower | Sparse/1 | K7 | Tango |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Unchanged | PASS | 96.21% | 94.96% | +1.25 | +0.51 | 96.37% | 90.30% | 96.70% |
| Equal gains and losses | PASS | 93.27% | 89.44% | +3.83 | +3.09 | 61.52% | 80.05% | 84.55% |
| Diffuse loss of 2m | BLOCK | 90.66% | 85.57% | +5.08 | +4.34 | 91.54% | 74.65% | 92.26% |
| Concentrated loss of 2m | BLOCK | 94.12% | 92.48% | +1.64 | +0.90 | 93.23% | 86.14% | 93.69% |
| Mean launches | | 14.25 | 20.00 | | | 17.25 | 14.00 | 15.38 |

All four paired lower bounds exceed zero. The 31.75-point gain on swaps
over sparse/1 exceeds the 15-point requirement. The unchanged and diffuse
loss point estimates are 0.16 and 0.89 points below sparse/1, inside the
1.5-point tolerance. Individually, 21 cells beat K10, 10 tied, and one
lost by 0.285 points (an-tool, 100 tasks, two points, concentrated loss).

ARCI pays one discovery launch plus two per round. K10 and K7 pay two
per fresh pair, with one look at 10 or 7. Each primary cell averaged at most
19.7395 launches for the selected policy. **17.93%** of individual campaigns
exceeded 20 launches. The largest cell p95 and the observed maximum were 41.
The release criterion applies to the observed mean per primary cell.

For each workload, the paired correctness differences lie in [-1,1].
Subtracting `sqrt(2 log(4 / 0.05) / 160000)` from the average gives the
Hoeffding lower bound with Bonferroni correction over four workloads.
This covers resampling variation conditional on the archive. The inference
does not account for how representative the underlying 32 rounds are.

Tango uses the research attachment's design-specific, empirically calibrated
score thresholds and pays two launches per look round. It beats centered
on the unchanged and diffuse endpoints. These cutoffs have no exact
anytime validity guarantee and are included for context. K7 gives another
comparison near the pooled mean cost.

## How the policies were selected

Each of the two Gate 2 tool panels contributes its first 100 or 200 tasks
in the archived SHA-256 rank order. The 100-task panel is nested. Each
design uses both two- and three-point margins m. Each simulated round draws
a whole archived pair with replacement and randomly swaps its arms. This
preserves within-round dependence and the task identities across rounds.
The unchanged shape leaves both arms as drawn. A swap flips 2m of tasks
that always passed and 2m that always failed on every candidate round.
Concentrated loss keeps only the flips of stable passes. Diffuse loss
thins each candidate success independently with probability 2m divided
by the panel pass rate. Each draw uses a separate stream per design,
workload and stage. The simulation never reads future outcomes when
choosing actions.

The [initial four variants](centered_dev_initial.json) failed the pooled
objective under the development budget. They used shrinkage toward zero
with prior weight four, first on the sparse tables, then on an eleven-model
ladder, then with a discount for persistent signs, and finally with twice
the decision prices. The same 3,000 draws per cell were used to explore
when to activate centering, how far to shift, which disagreements to
remove from model selection and when to stop for futility. The final
five-variant grid retains the initial results. Only the development data
informed the new variant.

The selected policy uses a nonzero task prediction once at least 2m of
the tasks have disagreed in a consistent direction in **every** completed
round. It uses one third of the signed difference after one round and
three quarters thereafter. Starting after two rounds, these recurring
differences are discounted when estimating residual disagreement for the
sparse tables. The raw margin still drives the futility bands. A further
futility check applies after three rounds for 100 tasks at two points.
All policies use predictable shifts with zero sum, common directional
stakes on a 1/64 grid and a 1/2 factor floor.

For each design and variant, development chose the largest round cap
from 9 through 20 for which the observed mean was at most 19.5 across
every source and workload separately. Equivalent shorter caps preserving
all correct decisions took priority. The final search maximized the
smallest pooled gain over K10 across the four endpoints, breaking ties by
total gain, lower worst-design p95 and simpler variants. The selected
variant is `stable` in all four registrations.

| Tasks | 2 points | 3 points |
|---|---:|---:|
| 100 | 20 rounds | 16 rounds |
| 200 | 20 rounds | 19 rounds |

## Independent checks and limits

* [Boundary](centered_boundary.json) covers 800,000 independent-task draws
  with baseline pass probability 0.80, net loss m and no-change noise
  d of 1% or 6%. Loss probability is m+d/2 and gain probability is d/2.
  The largest side-specific rates were 1.669% PASS and 1.667% BLOCK.
  The largest Bonferroni-adjusted one-sided 95% Wilson upper limits across
  16 comparisons were 1.784% and 1.782%. These are diagnostics. The
  anytime guarantee comes from the predictable product under its assumptions.
* [Transfer](centered_transfer.json) uses 4,000 draws per cell and the
  unchanged lock. On the archived CLINC150 panel, centered scored
  90.43% versus K10's 87.07%, with mean launches of 15.84 and a worst-cell
  mean of 19.36. Gate 2 ranks 201–400 gave 93.38% versus 90.68% and ranks
  401–500 gave 91.43% versus 86.31%. Ranks 201–300 supply the nested
  100-task design, while ranks 401–500 support only 100 tasks. **Seven
  of 48** held-out Gate 2 cells exceeded 20 mean launches, reaching 21.882.
  These are diagnostic resamples of previously collected data.
* [Stress](centered_stress.json) includes 2,000 draws per cell on eight
  additional shapes. With 20% chance per round of thinning successes on
  one random arm by 40%, centered returned BLOCK on **27.46%** of draws
  despite a zero mean change. With the incident confined to candidates,
  **36.78%** returned PASS despite a harmful mean change. A shared incident
  breaks the task-product assumption. Do not use this mode to certify such
  workloads. At half-margin loss, a cell averaged 25.16 launches. The other
  shapes cover mixed gains and losses, symmetric outages, a swap plus
  thinning, and boundary losses.
* The [archive replay](centered_verify.json) matched all 32 supplied
  5,000-draw cells for sparse/1, the original centered variant with a
  1/2 floor, and K10, including decision counts, launch totals and counts
  above 20. The vectorized original centered variant also matched 12,000
  exact-kernel replays. The primary study audited 640 selected, 641 sparse,
  640 K7 and 640 K10 campaigns. The first package replay per primary cell
  and comparator includes the full bootstrap. Agents use complete labels
  throughout this study. Floating-point log arithmetic is confined to the
  simulator, with exact replay near decision and distance boundaries.

## Offline reproduction

Use a local clone with the archived Git objects listed in
[the inventory loader](tuned_history.py) and a validator Python environment
with the repo, NumPy 2.5.5, SciPy 1.18.1 and agentstats 0.14.0.
These study-only packages stay out of runtime dependencies. From the
repo root, choose fresh paths for every output. The CLI refuses to
overwrite existing receipts.

```sh
python -m bench.centered_dev --jobs 4 --out dev-lock.json
python -m bench.centered_compare --stage confirm --lock dev-lock.json --out confirmation.json
python -m bench.centered_compare --stage boundary --lock dev-lock.json --out boundary.json
python -m bench.centered_compare --stage transfer --lock dev-lock.json --out transfer.json
python -m bench.centered_compare --stage stress --lock dev-lock.json --out stress.json
python -m bench.centered_verify --experiments ARCI-research-experiments.zip --out replay.json
python -m pytest tests/unit/centered_bench
```

Only the verifier requires the research ZIP. It reads one pinned JSON
member as data. The registration and confirmation share a SHA-256 digest
of the lock bytes. Line endings can affect that digest across platforms.
Each reported cell includes a SHA-256 digest of its task-wise binary draws.
The PCG64 seed comes from the first 16 SHA-256 bytes of the version, stage,
design and workload. Preserve the batch size of 2,000 when replaying these
streams. No provider or network access is used.
