# PR 89 engineering review

**Research only.** Centered v2 passed a historical development screen. We
withdraw the preview recommendation. The study fitted two primary panels,
used all 96 power settings for cost screening, and included manual policy
choices. Four transfer sources reuse the primary observation rounds. New
seeds quantify Monte Carlo uncertainty on these panels. They cannot
establish performance on new clients. No paid calls were made.

## Decision evidence

The [four-design replication](COMBINED_RESULTS.md) reached 93.62% versus
K10's 90.62% on primary and 92.22% versus 88.62% on transfer. It met the
historical cost and noninferiority criteria. Ten individual estimates
favored K10. K10 also led by 3.20 points near the margin. The [first two
studies](NIGHT_RESULTS.md) and [smallest design follow-up](EDGE_RESULTS.md)
document earlier misses, selection and comparisons with other methods.
The results below preserve the original review context.

On the [16 unchanged transfer cells](v8_transfer.json), v2 scored 93.69%,
original Centered 96.31% and agentstats K10 94.96%. Across all transfer
shapes the scores were 91.25%, 92.16% and 88.65%. The original [scorecard](V8_SCORECARD.md)
remains available for its 32 primary settings. Removing the deterministic
balanced changes reverses the pooled lead over raw Tango. The 100-task
three-point design also gives original Centered only 16 rounds.

### Centered v2.1 development comparison

The [paired comparison](v21_results.json) uses 3,000 replications on each
of 144 historical settings and 1,000 on each of 360 independent synthetic
settings. Each method sees the same 792,000 campaigns. The primary endpoint
gives equal weight to unchanged, balanced, diffuse and concentrated changes.
Only the intended decision counts as correct. A discovery launch costs one,
each evaluated pair of launches costs two. K10 uses ten fresh runs per arm.

| Method | Primary correct | Mean launches | Transfer correct | Extra challenges correct | Means above 20, all 504 |
|---|---:|---:|---:|---:|---:|
| Centered v2.1 | 91.36% | 13.48 | 88.94% | 87.93% | 1 |
| Initial v2.1 schedule | 90.19% | 13.33 | 86.88% | 88.18% | 0 |
| Centered v2 | 94.08% | 13.86 | 91.25% | 87.83% | 205 |
| Centered | 93.58% | 14.30 | 92.25% | 88.28% | 201 |
| Centered at 20 rounds | 93.96% | 14.32 | 92.66% | 89.11% | 207 |
| agentstats K10 | 90.52% | 20.00 | 88.68% | 89.22% | 0 |
| Raw Tango | 91.74% | 15.42 | 89.04% | 88.05% | 235 |
| Calibrated Tango10 | 78.35% | 12.96 | 72.73% | 68.50% | 0 |

| Endpoint | v2.1 | v2 | Original Centered | K10 | Raw Tango |
|---|---:|---:|---:|---:|---:|
| Primary, unchanged | 94.55% | 96.03% | 96.26% | 94.83% | 96.78% |
| Primary, balanced | 92.30% | 94.41% | 93.27% | 89.62% | 84.35% |
| Primary, diffuse | 86.45% | 91.03% | 90.70% | 85.21% | 92.10% |
| Primary, concentrated | 92.15% | 94.83% | 94.09% | 92.42% | 93.75% |
| Transfer, unchanged | 93.06% | 93.60% | 96.29% | 94.91% | 96.06% |
| Transfer, diffuse | 82.73% | 87.35% | 88.34% | 81.62% | 89.76% |
| Challenge, net loss with one gain | 91.65% | 92.33% | 93.73% | 91.22% | 91.26% |
| Challenge, net loss with two gains | 91.15% | 90.66% | 94.79% | 90.04% | 87.90% |
| Challenge, flip probability 0.50 | 81.83% | 86.79% | 87.12% | 88.87% | 91.29% |
| Challenge, flip probability 0.75 | 84.47% | 81.62% | 80.40% | 87.78% | 87.47% |
| Challenge, flip probability 0.90 | 88.52% | 84.92% | 84.30% | 88.45% | 85.59% |
| Challenge, flip probability 0.95 | 89.94% | 90.67% | 89.33% | 88.97% | 84.79% |

On OA with 100 tasks and a two-point margin, six losses plus two gains
produced 51.77% BLOCK versus 31.03% for v2 and 47.40% for K10.
At 90% swap probability, PASS reached 51.10%, 34.60% and 45.93%.
The 40 independent synthetic boundary cells averaged 14.18 launches
versus 24.61 for v2. The largest observed mean was 20.044 on OA ranks
401–500, 100 tasks, two points, balanced changes. Maximum cost was 41.
The 119 nominal cost upper bounds above 20 preclude any budget claim.
The primary average and transfer average conceal losses on unchanged
transfer and the extra challenges. The candidate stays in research.

We repeated the [11 settings at or above 19.4](v21_cost.json) on 30,000
fresh draws apiece. All 11 observed means were below 20. Three nominal
upper limits still exceeded 20 when using the 504-cell allowance. They
were 20.195 for balanced changes and 20.063 for concentrated losses on
OA ranks 401–500, and 20.163 at 6% disagreement and one-quarter margin
loss with 200 tasks at two points. A [separate 100,000-draw replay](v21_followup.json)
estimated the balanced mean at 19.695 with a single-setting upper bound
of 19.869. Both follow-ups are retrospective. Keep the original overrun.

These data are development evidence. [Initial results](v21_initial.json)
were examined before refinement. The same draws were replayed to measure
the effect of changing the policy. The [readiness audit](centered_readiness.json)
lists material losses and nominal cost upper bounds. Those bounds omit
selection and cannot qualify a release.

### Why the stopping rule changed

The [candidate](v21.py) uses a signed strict majority of completed
differences to predict intermittent effects. It compares persistent losses
minus gains with the margin before entering the balanced-change regime.
At 100 tasks and two points it replaces the hand-set distance-177
retirement discontinuity with interpolation across four half-point
disagreement bands. Forecast categories remain discrete. A retired side
stays retired. From six completed rounds onward the decision to continue
uses the observed distance to the margin and the number of gains outside
perfectly persistent improvements. All of these inputs are in the past.

The search used historical simulation and inspected targets. The first
schedule screen compared 558 alternatives per design and the refinement
screen examined 3,780. These screens do not prove optimality. Compare
the initial candidate against the refinement on the same draws. The
[historical ablation](v8_ablation_results.json) separately isolates forecasts.
The matched-horizon column gives the earlier Centered policy all 20 rounds.

## Validity and dependence

The task-level [proof](../docs/STATISTICS_CENTERED_V2.md) carries over to
predictable forecasts and stopping decisions. It assumes independent
latent differences across tasks conditional on the complete pre-round
history, including all past missingness and assignment information. The
conditional mean must remain on the null side at each reached round.
The claim concerns equal-weight mean loss. A deterministic balanced swap
can pass despite some tasks getting worse.

Each direction uses one common stake, zero-sum projected shifts, a factor
floor of 1/2 and threshold 40. The anytime error bound at 100 tasks is
1/40 per direction. At 200 tasks it is 1/72 for PASS and 1/50 for BLOCK.
Conservative arm completions use the actions actually chosen from the
observed past. A blocked result takes precedence over an error-rate alert.
Simultaneous crossing produces a hold. The replay records arm-specific
missing counts separately and operational failures prevent a green exit.

The [rational oracle](centered_oracle.py) multiplies each conservative
factor directly, including partial labels. It checks zero sums, floors,
wealth and crossings on 512 campaigns through 3,497 complete rounds with
1,816 shifted directions. It also tests 39,984 two-point round-level laws.
See its [receipt](centered_oracle_results.json).

In [eight boundary scenarios](centered_dependence_results.json), each
based on 4,000 paired draws, the first four laws use heterogeneous
independent tasks. In the second group every task in each eight-task
wave shares its draw. The latter violate task independence. Activation
counts rounds with any nonzero shift in 128 replayed paths per cell.

| Tasks, margin | Shared | Shifted rounds | v2.1 PASS / BLOCK | v2 PASS / BLOCK | K10 PASS / BLOCK |
|---|---|---:|---:|---:|---:|
| 100, 2 pp | No | 125 / 713 | 0.95% / 0.85% | 0.95% / 0.82% | 0.00% / 0.00% |
| 100, 3 pp | No | 38 / 903 | 0.55% / 0.85% | 0.85% / 1.00% | 0.03% / 0.00% |
| 200, 2 pp | No | 11 / 877 | 0.53% / 0.68% | 0.60% / 0.80% | 0.00% / 0.00% |
| 200, 3 pp | No | 131 / 799 | 0.20% / 0.55% | 0.20% / 0.57% | 0.00% / 0.00% |
| 100, 2 pp | Yes | 41 / 519 | 27.88% / 28.82% | 28.62% / 32.15% | 0.03% / 0.00% |
| 100, 3 pp | Yes | 10 / 651 | 23.57% / 29.10% | 27.60% / 32.58% | 0.10% / 0.03% |
| 200, 2 pp | Yes | 16 / 604 | 26.07% / 28.93% | 30.43% / 33.30% | 0.03% / 0.03% |
| 200, 3 pp | Yes | 62 / 529 | 27.32% / 29.40% | 29.27% / 31.27% | 0.03% / 0.05% |

In the historical whole-round stress replay, OA 200 tasks at two points
yielded 81 PASS results in 4,000 boundary campaigns, 2.03% against a
task-independent ceiling of 1/72. A shared shock can invalidate the
product argument. No independence diagnostic can certify the contract.

### Round-level alternative

[Round mode](centered_round.py) scores one bounded loss X per complete
round, allowing arbitrary dependence inside it. For sign s = 1 for PASS
and −1 for BLOCK and each q in {1, 1/2, 1/4, 1/8}, multiply wealth by

    1 + q s (m − X) / (1 − s m).

The minimum factor is 1 − q. For a missing arm take the largest feasible
X for PASS and the smallest for BLOCK. Under the respective conditional
null, each factor has expectation at most one given the past. The fixed
equal mixture of the four wealth paths starts at one. Crossing 40 therefore
has probability at most 1/40 per direction, regardless of task count.

For this mixture the all-tie PASS minima are 246 and 163 rounds at two
and three points. Shorter plans are refused. Even for a different procedure,
a valid boundary law can give all tasks identical ties with probability
1 − m and identical losses otherwise. An all-tie record through 20 rounds
then occurs with probability (1 − m)^20. A deterministic 2.5% test cannot
pass every such record. No 20-launch claim applies in round mode. Abstain
without a defensible conditional mean model and never switch modes after
inspecting evidence.

## Shared incidents in the CI layout

In the [random-arm archive](v8_incidents_results.json), a shock suppresses
40% of passes for a randomly chosen arm on 20% of rounds. At a clean
margin m the actual mean loss is 0.96m. Centered v2 BLOCKed 42.16% and
K10 BLOCKed 0.89%. At twice the clean margin, v2 PASSed 22.76% and K10
PASSed 0.10%. At this latter setting K10 was inconclusive 84.59% of the
time. The fixed-look gate's overdispersion fallback matters. With
candidate-only full outages at average loss m, PASS rates reached 80.95%
for v2 and 68.95% for K10.

The [new experiment](centered_incident_digest.json) instead exposes the
second launch using the actual digest-derived schedule for each rule.
Each row uses eight designs with 500 draws each, with its K10 comparison
on precisely the same labels. The interval rule uses BLOCK above m minus
0.005 and PASS below m. The conditional target varies by launch position.
These are descriptive decisions at the stated pre-incident losses. They
cannot be interpreted as clean-null error estimates.

| Schedule | At m, ARCI PASS / BLOCK | At m, K10 PASS / BLOCK | At 2m, ARCI PASS / INC | At 2m, K10 PASS / INC |
|---|---:|---:|---:|---:|
| Default | 44.88% / 51.50% | 0.60% / 1.05% | 28.73% / 3.72% | 0.05% / 83.28% |
| Interval | 49.28% / 45.02% | 1.00% / 0.97% | 31.45% / 3.82% | 0.15% / 84.92% |
| Tuned | 57.88% / 34.02% | 1.23% / 0.30% | 36.75% / 11.85% | 0.18% / 88.42% |
| Bellman | 39.98% / 43.05% | 0.57% / 0.73% | 27.20% / 14.35% | 0.03% / 84.23% |
| Sparse | 39.17% / 37.80% | 0.53% / 0.95% | 30.78% / 8.25% | 0.00% / 83.90% |
| Centered | 49.12% / 26.45% | 2.05% / 0.22% | 34.02% / 14.80% | 0.25% / 88.90% |
| Centered v2 | 37.57% / 42.68% | 0.53% / 0.73% | 25.12% / 11.77% | 0.05% / 84.55% |

Shared outages also affect the released default and interval paths.
Investigate those independently of this PR. The paired supervisor records
operational holds, while separate quota slots, matched solo controls and
native timing checks remain necessary. Candidate-induced slowing of the
baseline can bias outcomes toward PASS.

## Reproduce offline

Use the repository interpreter, with the checkout on PYTHONPATH. The
Windows environment uses `.venv/Scripts/python.exe`. On POSIX use
`.venv/bin/python`. The CLI and Action retain the public 3.10.0 rules.

```sh
python -m bench.research plan change --rule centered-v2 --tasks 100 --margin .02 --max-rounds 20 --differ .04 --simulations 100 --seed 25
python -m bench.research verdict --help
python -m bench.research change-report --help
python -m bench.centered_round registration.json
python -m bench.centered_round registration.json --registered-sha256 "$PIN" --observations grades.jsonl
python -m bench.centered_oracle
python -m bench.centered_readiness
```

Replay requires a registration with `dependence` set to `independent` or
`round`, a list of ordered unique `tasks`, integer `points` and `horizon`,
and true declarations for `fixed_before_runs` and `conditional_null_contract`.
Commit the returned digest before data collection. Each JSONL line carries
the next one-based `round`, the same ordered `tasks` and `pairs` of baseline
and candidate labels (0, 1 or null). A successful plan exits 0. Research
verdicts and the readiness hold exit 2. Invalid evidence and operational
failure exit 3. No outer report permits CI. A content digest gives integrity
relative to its trusted pin and cannot authenticate the collector.

For reconstruction use the isolated [validator environment](centered_environment.json),
the pinned historical Git objects and absolute paths to the checkout,
`src` and the project site-packages directory on PYTHONPATH. Set
OPENBLAS_NUM_THREADS, OMP_NUM_THREADS and MKL_NUM_THREADS to 1 first.
Choose fresh output paths. The cold rebuild checks the historical lock
and exact table bytes and never consumes cached development banks.

```sh
python -m bench.centered_rebuild runs/rebuild
python -m bench.v21_search
python -m bench.v21_refine
python -m bench.v21_compare --out runs/development.json
python -m bench.v21_cost --out runs/cost.json
python -m bench.v21_followup --out runs/peak.json
python -m bench.centered_incident --out runs/digest.json
python -m bench.centered_dependence --out runs/waves.json
python -m bench.registration_check --small-guard runs/tuned-guard
```

The last command requires the separate archived guardrail. Portable checks
include the new tests under `tests/unit/centered_review` and `tests/unit/v21`.
Run `python -m bench.v8_native --out runs/native.json` on POSIX for a native
receipt independent of the historical statistical screen.

## Review findings

| Finding | Engineering disposition |
|---|---|
| F1 | Withdraw the original preview conclusion. Publish the unchanged transfer deficit. |
| F2 | Restore the Action, public documentation and public rule choices. Research entry points stay offline. |
| F3 | Correct Markdown formatting and restore both help regressions. Linux matrix verification is pending. |
| F4 | State the complete conditional contract, test shared waves and provide explicit round-level replay. |
| F5 | Separate deterministic endpoints from stochastic swaps at 50%, 75%, 90% and 95%. |
| F6 | Distinguish net persistent loss from balanced change. Add mixed regressions with one and two gains. |
| F7 | Replace the moderate-noise cutoff and test the 3.5% and 5.5% transitions. |
| F8 | Score original Centered at its registered horizon and at 20 rounds. |
| F9 | Include the complete 0 to 2m curve and maximum launch count in cost review. |
| F10 | Treat historical timestamps as provenance only. Require a separately verified external commitment for confirmation. |
| F11 | Publish development selection programs and policy fingerprints. Retire all inspected panels from confirmation. |
| F12 | Separate statistical verdict, process status and CI eligibility in research reports. Remove public paired dispatch. |
| F13 | Preserve every historical hash. Keep readiness outside the sealed policy. |
| F14 | Retain worst-case completion and expose arm-specific operational failures separately. |
| F15 | Prewarm the common evaluator. A default-parameter native fixture blocks sign-off until verified. |
| F16 | Rehearse a signed collector, interference controls and correlated wave faults. Live evidence is pending. |
| F17 | Report baseline interference bias toward PASS and compare co-run against solo controls. |
| F18 | Separate native, statistical, independent and operational evidence. Earlier Linux results cover an older build. |
| F19 | Publish the full digest-order rows, random-arm rates, K10 and unresolved counts. |
| F20 | Exercise persistent heterogeneous boundary laws and record shift activation. |
| F21 | Disclose the whole-round violation of the 200-task task-independent bound. |
| F22 | Retain official K10 with fallback, raw Tango and separately calibrated Tango10. Coupled and independent boundaries differ. |
| F23 | Keep panel provenance adjacent to reported accuracy and disclose shared observations. |
| F24 | Keep the positive real-change and clean comparisons alongside failures. |
| F25 | Restrict the historical centering claim to the two deterministic settings. |
| F26 | Rebuild from historical inputs in a fresh directory and compare the lock and generated module. |
| F27 | Verify complete products with an independent rational oracle and check numerical edges by exact replay. |
| F28 | Include the full Linux checks and portable Windows replay in CI. Do not count native skips as passes. |
| F29 | Bind signed wave records and explicit slot timing. Independent provenance and isolation remain external requirements. |
| F30 | State the equal-weight target and retain the per-task warning. |
| F31 | Include past missingness and assignment randomness in the conditioning history. |
| F32 | Retain the simultaneous crossing guard defensively. |
| F33 | Report the two distinct 200-task directional bounds. |
| F34 | Distinguish effective horizon, launch budget, policy stop and futility. |
| F35 | Preserve BLOCK precedence and an independent operational status. |
| F36 | Use explicit clock units in the pilot, document deadline completion, distinguish historical data commit from scoring code, and give portable reproduction commands. |

See [the confirmation and rollout protocol](CENTERED_QUALIFICATION.md)
for the separate conditions on a future opt-in preview.
