# ARCI closes the near-margin gap against agentstats K10

**ARCI won the registered near-margin comparison. Keep this version in
research.** On the same 432 alternatives as the
[previous study](COMBINED_RESULTS.md), ARCI made the correct decision
**24.09%** of the time against **20.61%** for agentstats K10. The lead
was **3.48 percentage points**, with a simultaneous one-sided lower
bound of **3.44 points**. The old deficit was 3.20 points. The change
in the measured gap across studies is about 6.68 points.

The win depends on the workload mix. ARCI led by 9.95 points with
balanced swaps. K10 led by 2.99 points without them. One historical
setting also missed its one-point tolerance. Retain the
[previous research baseline](combined_policy.py) for the full historical
criteria. This study changes no public command, version or default.

## What changed

The [selector](slack_select.py) chose [the continuation rule](slack_stop.py)
at all four task counts and margins. Its [four profiles](slack_stop_lock.json)
differ, and each is fixed before the first observation. A profile uses
completed rounds to estimate which tasks repeatedly change in one direction.
This helps separate persistent gains and losses that cancel in the
average from occasional reversals.

The rule adjusts the next stake using variation in paired outcomes, how
far the evidence is from 40 and how many rounds remain. It can retire
without a direction after rounds 2, 3, 4, 5, 7, 9, 12 and 16. Learned
thresholds estimate when another pair of launches is worth the cost.
A correct decision still requires the original evidence crossing. See
[the algorithm and training procedure](slack_stop.md) and
[the conditional proof](SLACK_PROTOCOL.md#exact-evidence-and-retirement).

The [development comparison](slack_development.json.gz) used 10.4 million
paired draws to choose from 256 fixed combinations. K10 scored 20.60%
on the target alternatives there. The incumbent scored 17.42%, the
[forecast challenger](slack_predict.md) 23.46%, the
[adaptive stake challenger](slack_stake.md) 22.99% and the selected
approach 24.06%. The [choice](slack_choice.json) was registered before
generating a fresh scoring seed. No development draw enters the scored
estimates below.

## Fresh head-to-head

The [protocol](SLACK_PROTOCOL.md) fixed the alternatives, weights, error
budgets, sample counts and decision criteria. The two methods received
the same simulated pairs up to each method's stopping time. K10 used
agentstats 0.14.0 at ten runs per arm and a single look. Correct PASS or
BLOCK earns one. Inconclusives earn zero. At the exact margin neither
direction earns credit. Boundary cases contribute to cost and error checks.

The scored comparison used **99,600,000 paired campaigns** across 1,084
settings. Of these, **25,920,000** were the 432 target alternatives.
ARCI made 6,243,376 correct decisions to K10's 5,342,029, a net gain of
**901,347**. ARCI was inconclusive on 75.88% of those campaigns and
issued an incorrect direction on 0.038%. K10 issued an incorrect
direction on 0.084%. These rates describe the simulated alternatives.

Tables give percentages for correct decisions, gaps and simultaneous
lower bounds in percentage points and ARCI mean launches. Positive
gaps favor ARCI. Numbers round independently. Groups overlap.

| Near-margin comparison | ARCI | K10 | Gap | Lower bound | Launches |
|---|---:|---:|---:|---:|---:|
| All 432 alternatives | 24.09 | 20.61 | +3.48 | +3.44 | 17.32 |
| Closest 288, at 0.75 or 1.25 times margin | 12.21 | 10.27 | +1.94 | +1.90 | 16.84 |
| With balanced swaps | 22.13 | 12.18 | +9.95 | +9.90 | 17.26 |
| Without swaps | 26.04 | 29.04 | −2.99 | −3.04 | 17.39 |
| Closest with swaps | 10.62 | 4.45 | +6.17 | +6.12 | 16.72 |
| Closest without swaps | 13.80 | 16.09 | −2.29 | −2.35 | 16.96 |
| Independent task draws | 24.05 | 20.62 | +3.44 | +3.38 | 17.36 |
| Half of rounds shared in expectation | 24.10 | 20.64 | +3.46 | +3.40 | 17.33 |
| Whole rounds shared | 24.10 | 20.57 | +3.53 | +3.48 | 17.29 |

Each design had a positive lower bound. ARCI led on 253 of 432 settings
and had a positive simultaneous lower bound on 240. K10 led on the
other 179 settings. The largest observed deficit was 12.52 points on
the 200-task, two-point primary AN tool panel with a shared round and
loss at 0.75 times the margin.

| Design | ARCI | K10 | Gap | Lower bound | Launches |
|---|---:|---:|---:|---:|---:|
| 100 tasks, 2 points | 13.90 | 11.47 | +2.43 | +2.37 | 17.07 |
| 100 tasks, 3 points | 24.20 | 18.95 | +5.25 | +5.19 | 17.10 |
| 200 tasks, 2 points | 23.19 | 21.70 | +1.49 | +1.41 | 17.24 |
| 200 tasks, 3 points | 39.08 | 34.64 | +4.45 | +4.36 | 18.09 |

### Where the lead comes from

Balanced swaps change which tasks pass while preserving the average
before adding loss. ARCI led on **213 of 216** settings with swaps
and **40 of 216** without them. The registered mix weights the two
groups equally. Holding the composition inside each group fixed, the
observed average gap changes sign at about **23.1%** with swaps.
This descriptive calculation uses the two subgroup estimates. It
does not estimate how often real workloads have this pattern.

| Injected loss | ARCI | K10 | Gap | Lower bound | Launches |
|---|---:|---:|---:|---:|---:|
| Half of margin, without swaps | 50.54 | 54.93 | −4.39 | −4.49 | 18.24 |
| 0.75 times margin, without swaps | 13.69 | 18.71 | −5.02 | −5.10 | 16.28 |
| 1.25 times margin, without swaps | 13.90 | 13.47 | +0.43 | +0.36 | 17.64 |
| Half of margin, with swaps | 45.15 | 27.65 | +17.50 | +17.39 | 18.34 |
| 0.75 times margin, with swaps | 10.58 | 4.72 | +5.86 | +5.79 | 15.74 |
| 1.25 times margin, with swaps | 10.66 | 4.17 | +6.48 | +6.42 | 17.71 |

The most useful next target is PASS power on small diffuse losses
without swaps. The no-swap subset above the decision margin already
has a positive pooled lower gap. Keep the full original mix visible
when evaluating any new policy.

## Budget and anytime validity

ARCI pays one discovery launch plus two per paired round. The largest
observed mean in any setting was **19.2861**. The largest simultaneous
upper bound was **19.4029**, on a different setting, the taskwise
200-task three-point AN transfer slice starting at task 201 with loss
at 1.25 times the margin. All 1,084 upper bounds were at most 20.
The maximum was 41 launches. Among the 432 alternatives, 29.57% of
ARCI campaigns exceeded 20 launches and the 95th percentile was 37.
K10 always used 20.

The selected rule projects each direction's shifts to exactly zero
sum and keeps each individual factor at least 1/64. Both bets are
fixed before the current outcomes. The scalar path uses integer
products, worst compatible missing values and the existing operational
vetoes. The conditional guarantee requires a valid per-round null and
independent latent differences across tasks given the full past.
Dependence within each task's pair is allowed.

| Tasks | False PASS, ever | False BLOCK, ever |
|---|---:|---:|
| 100 | 1/40 | 1/40 |
| 200 | 1/72 | 1/50 |

All **648** applicable directional upper limits passed across the 556
independent or taskwise settings. The largest fraction of its allowance
was 81.67% for false PASS on a 200-task, three-point independent boundary
case. The analytic guarantee comes from the conditional product argument.
Replaying shared rounds can violate independence. Both shared layouts
are sensitivity analyses only. See [the machine-readable results](slack_results.json)
for boundary maxima by layout, both methods' error rates and the
worst cost setting.

## Historical and independent checks

| Group | ARCI | K10 | Gap | Lower bound | Launches |
|---|---:|---:|---:|---:|---:|
| All 144 historical settings | 92.81 | 89.27 | +3.54 | +3.52 | 15.07 |
| Primary | 93.46 | 90.62 | +2.84 | +2.80 | 14.24 |
| Transfer | 92.45 | 88.63 | +3.83 | +3.80 | 15.52 |
| Mixed and intermittent | 92.86 | 89.23 | +3.63 | +3.60 | 15.03 |
| Intermittent only | 91.84 | 88.48 | +3.36 | +3.32 | 15.65 |
| Independent synthetic alternatives | 50.85 | 10.57 | +40.28 | +40.21 | 15.82 |

All **12 pooled historical endpoints** had positive simultaneous
lower bounds. The smallest was +0.63 points on unchanged primary
panels. Among individual historical settings, ARCI led on 108, tied
on 17 and trailed on 19. ARCI had 100 supported leads. All 320
independent synthetic alternatives had positive lower gaps. The
synthetic law and its unusually low K10 decision rate limit how much
that last comparison says about other workloads.

**The historical guard failed on one of 144 settings.** At 100 tasks
and two points on the unchanged `oa-tool-from201` transfer panel, ARCI
scored 72.726% against 73.635% for K10. The observed gap was −0.909
points. The simultaneous lower bound of −1.256 fell below the required
−1.00. This does not establish that the true deficit exceeds one point.
It means the study could not rule it out. This was also the highest
observed mean cost. Keep the registered result and test any revision
with new draws under its own protocol.

The old and new studies reuse historical panels. The simultaneous
bounds address simulation error under these laws. They do not measure
uncertainty on fresh tasks or new agents. [Independent confirmation](CENTERED_QUALIFICATION.md),
native validation and an operational pilot remain open requirements.
No API credit was spent and no live campaign or rollout was authorized
by the result.

## Verification and replay

The [scored pack](slack_scored.json.gz) contains the registration, seed,
cell summaries, paired verdict tables, launch histograms, draw hashes and
analysis. The [summary command](slack_summary.py) verifies the two report
digests and reconstructs selection and statistical checks. The scored
family covers 1,186 paired contrasts, 4,336 cost directions and 2,544
error directions across the methods.

The run logged 49,976 exact ARCI checks and 49,800 K10 checks, including
four complete agentstats bootstrap audits. The batch harness also
replayed the last ARCI path in each batch. A separate serial replay of
540,000 campaigns matched the hashes, counts, paired decisions and cost
histograms in the five distinct settings covering the highest upper
cost per layout and the weakest historical bound. Two criteria picked
the same setting.

The [rational audit](slack_oracle.json) exercised all four candidate
families at all four designs. It checked 2,048 campaigns and 10,404
rounds, including 5,673 with partial observations. The separate
small-suite archive reproduced all 20,000 decisions and stops for
20 and 50 tasks, and 2,048 registered Centered traces matched.

Use the existing isolated validator from the repository root. The run
used Python 3.12.16, NumPy 2.5.5, SciPy 1.18.1 and agentstats 0.14.0.
The following PowerShell commands verify the evidence without retraining.

```powershell
$env:PYTHONPATH = "src;.;.venv/Lib/site-packages"
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
$py = ".venv/validator/Scripts/python.exe"
& $py -B -m bench.slack_summary --spot-check
& $py -B -m bench.slack_eval --check bench/slack_scored.json.gz --dev bench/slack_development.json.gz
& $py -B -m bench.registration_check --small-guard runs/tuned-guard
```

The last command uses the local legacy archive. To reproduce all
draws, use fresh output paths. These seeds reproduce the two recorded
runs and must never serve as new confirmation data. A fresh investigation
requires a new registration and a new seed. The full rerun can take hours.

```powershell
$devSeed = "47481fe6832ec3b313fc167267b1690102eca71f3889cf047a026483435194de"
$scoreSeed = "95b4f52c69a1d79a80077d03976575d6b9568d947fd12f8722ef9e88c1d7aa73"
& $py -B -m bench.slack_eval --register --candidate slack_predict --candidate slack_stop --candidate slack_stake --counts 20000 8000 8000 --out runs/d-reg.json
& $py -B -m bench.slack_oracle --registration runs/d-reg.json --repeats 128 --out runs/d-oracle.json
& $py -B -m bench.slack_eval --registration runs/d-reg.json --seed $devSeed --jobs 8 --checkpoints runs/d-cells --out runs/d.json.gz
& $py -B -m bench.slack_eval --register --dev runs/d.json.gz --counts 300000 60000 60000 --out runs/s-reg.json
& $py -B -m bench.slack_eval --registration runs/s-reg.json --dev runs/d.json.gz --seed $scoreSeed --jobs 8 --checkpoints runs/s-cells --out runs/s.json.gz
& $py -B -m bench.slack_eval --check runs/s.json.gz --dev runs/d.json.gz
```

Compare the printed digests to the two values pinned in
[slack_summary.py](slack_summary.py). For a single offline campaign,
use the [registration and grade format](NIGHT_RESULTS.md#replay-an-offline-campaign)
with the [new replay command](slack_replay.py). Supply the registration
hash from the first command as `$pin` in the second. Replay returns
exit code 2 for a research result, including a directional crossing,
or 3 on operational failure. It cannot give a successful CI signal.

```powershell
$registration = & $py -B -m bench.slack_replay registration.json | ConvertFrom-Json
$pin = $registration.registration_sha256
& $py -B -m bench.slack_replay registration.json --registered-sha256 $pin --observations grades.jsonl
```

### Local checks

The validator passed **299** focused tests. The standard interpreter
passed **254** with **45** skipped. A separate Windows-compatible
selection of regression, integration and acceptance tests passed
**1,457** with **59** skipped. Test selections overlap. Full Windows
collection is limited by the POSIX-only `os.geteuid` call in
`tests/unit/init/test_publish.py`. Linux CI and native validation
remain outstanding.

```powershell
$tests = @(
    "tests/unit/combined", "tests/unit/centered_review", "tests/unit/v21",
    "tests/unit/change/test_research_isolation.py", "tests/unit/v8_validation",
    "tests/unit/paired_change/test_pilot_v3.py"
) + @((Get-ChildItem -Directory tests/unit/night_*,tests/unit/next_*,tests/unit/edge_*,tests/unit/slack_*,tests/unit/margin_information).FullName)
& $py -B -m pytest -q -o addopts= --tb=short -p no:cacheprovider @tests
```
