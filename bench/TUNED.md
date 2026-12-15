# Small-suite development results

**Follow-up.** This page records the original pilot. The later
[Bellman comparison](BELLMAN.md) closed the gap on the four primary
settings and passed held-out confirmation. The new rule is opt-in.

**Keep the current default.** On fresh independent evaluations at the chosen
power budget, agentstats 0.14.0 led all four settings in both directions.
None of the three new policies earned a full confirmation run. The
[fixed rule](../docs/STATISTICS_TUNED.md) is available by explicit selection
in this checkout. The two adaptive pair policies and the adaptive round
policy are confined to simulation. No package or Action release was made.

## What counted as a win

The primary comparison uses 100 or 200 tasks, margins of 2 or 3 percentage
points and an equally weighted average over those four settings. It asks
how often the gate passes an unchanged version and how often it blocks
a loss of twice the margin. A competitive win would require both gains
to reach 2 percentage points, both simultaneous 95% lower bounds to
exceed zero, and no setting to lose more than 3 points. Each power
scenario must average at most 20 launches, including discovery, with
an absolute cap of 41. Boundary costs are reported separately. These
are empirical cost checks. Actual runs can exceed the mean.

The comparator is the installed agentstats 0.14.0 curated
`no_regression` gate on ten fresh runs of each arm. Its FAIL maps to
BLOCK. It sees the same initial pairs as ARCI. No stored baseline, rerun
or advice policy enters the primary comparison. The worker skips an
unused reliability bootstrap and checked the full unmodified decision and
gate rows on one draw from each primary scenario. All 12 checks agreed.

We ran 500 paired draws at each of three truths per setting, 6,000 total.
The primary generator uses independent arms, heterogeneous task difficulties,
no shared shock and no errors. See [the scenario generator](tuned/worlds.py).
For each ARCI method and setting we picked one cap from 8, 9, 10, 11, 12,
14, 16 and 20. It maximizes the mean of the two success rates subject to
the launch limits on both. The same cap applies to all three truths.
These are **development results**, using the same draws for selection
and reporting. No independent confirmatory inference follows from them.

## Head-to-head results

Policy C was the only challenger with a feasible cap in all four settings.
The two launch numbers are its mean costs on unchanged and regressed runs.
Agentstats always used 20. Each probability is the fraction of all 500
campaigns in that setting, including inconclusive and error outcomes.

| Tasks | Margin | C cap | C launches | C PASS | agentstats PASS | C BLOCK | agentstats BLOCK |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 100 | 2 pts | 9 | 18.18 / 18.28 | 17.6% | 26.8% | 15.8% | 21.8% |
| 100 | 3 pts | 10 | 19.05 / 19.66 | 36.0% | 46.4% | 28.4% | 44.6% |
| 200 | 2 pts | 10 | 19.20 / 19.44 | 35.0% | 46.4% | 32.8% | 44.2% |
| 200 | 3 pts | 12 | 19.13 / 19.93 | 76.8% | 80.2% | 71.4% | 72.4% |
| **Mean** | | | | **41.35%** | **49.95%** | **37.10%** | **45.75%** |

On unchanged versions C alone succeeded in 43 draws and agentstats alone
in 215. On regressions the counts were 65 and 238. That gives differences
of −8.60 and −8.65 points. The final setting was the closest. At the
boundary, C averaged 18.79, 20.88, 20.88 and 24.88 launches in table order.
Its observed wrong PASS rates were 3.2%, 1.2%, 1.2% and 2.0% and wrong
BLOCK rates were 2.0%, 1.4%, 1.2% and 0.8%. A 500-draw check is noisy.

### What changed inside ARCI

At K = 10 the following pairs are unchanged PASS and regression BLOCK
percentages. This compares the same registered cap. Mean costs differ.

| Tasks | Margin | Default v1 | Fixed A | Predictable B |
|---:|---:|---:|---:|---:|
| 100 | 2 pts | 10.8 / 8.6 | 14.2 / 12.8 | 18.2 / 16.4 |
| 100 | 3 pts | 22.2 / 17.8 | 30.0 / 24.8 | 37.0 / 28.8 |
| 200 | 2 pts | 13.0 / 10.8 | 27.8 / 25.2 | 35.0 / 33.6 |
| 200 | 3 pts | 37.0 / 30.2 | 62.8 / 54.0 | 67.8 / 63.6 |
| **Mean** | | **20.75 / 16.85** | **33.70 / 29.20** | **39.50 / 35.60** |

A is the user-facing tuned rule. It fixes the horizon stake before data.
B adjusts it using the remaining pairs and the log distance of the leading
product from 40, computed from previous complete rounds. At 100 tasks
and 2 points neither could pass an all-ties campaign below ten rounds.
Both averaged 20.19 launches on regressions at ten rounds. The interval
rule has a different BLOCK hypothesis and is excluded from the win claim.

C uses a finite-horizon probability table for each direction. Before a
campaign, [the solver](tuned_policy.py) uses an assumed disagreement of 20%,
no loss for the PASS model, and a loss of twice the margin for the BLOCK
model. It integrates a trinomial count law, drops tiny tail masses, and
interpolates transitions on a quarter-bit grid clipped at 16 bits below
threshold. At each step it maximizes modeled crossing probability over
stakes 1/64 through 32/64. Exact prior wealth chooses the leading direction
and distance bin. A shared rational stake then applies for the whole round.
The approximation affects power. The same exact integer comparison decides
all crossings. All 46,500 C results in the development sweep reproduced
with the optimized integer lookup, including stopping times.

## Other checks

- **20 and 50 tasks.** On 32 nonboundary ten-point scenarios with 500
  draws each, each challenger lost over 2 points to v1 in three settings
  at equal caps. Matching lower mean costs by interpolating earlier stops
  gave 12 such losses for A, 14 for B and 20 for C. This exploratory
  adjustment keeps the original stakes and can disadvantage a slower rule.
  The small-suite guardrail failed even at equal caps.
- **Shared round shocks.** With 79 rounds available, a ten-point margin
  and no true change, fixed round mode increased PASS from 42.6% to 74.4%
  on 20 tasks and from 43.2% to 84.8% on 50. Mean launches fell from
  153.66 to 83.51 and from 155.44 to 81.43, respectively. Neither round
  rule crossed in either direction in 500 boundary draws per size. These
  longer campaigns are outside the primary launch budget.
- **Errors and additional looks.** A smaller reconstruction ran 100 draws
  per scenario across the 97 reference settings, including separate
  agentstats follow-up policies. With 1% independent errors per arm,
  no change and a ten-point margin, A passed 82/100 and 81/100 at 20 and
  50 tasks. Default v1 passed 40/100 and 41/100. These counts are rough.
  The earlier validator's 4.3%–12.1% repeated-look range applies only to
  uncoupled, shock-free settings. It cannot be assigned to coupled runs,
  shocks or the fixed-look comparison here.
- **Archived evaluations.** The [historical replay](tuned_history_result.json)
  resampled 32 paired rounds per setup from Gate 2, yielding 24,000
  campaigns across the designs. Across eight low-disagreement tool designs
  with 100 or 200 tasks at K = 10, unchanged PASS was 88.05% for v1 and
  77.28% for A. Mean launches were 10.65 and 16.61. With planted losses
  of twice the margin, BLOCK was 72.53% and 58.55%. During a simulated
  candidate-only incident, wrong PASS reached 38.33% and 16.95%. A shared
  incident can violate pair independence. Monitors cannot certify that a
  run is safe. Reusing archived rounds makes this a descriptive comparison.

## Independent check of fixed A at the margin

This check directly exercised the production kernel on the planner's
homogeneous model, K = 10, D = 20%, L = m, without errors, 100,000
campaigns per row. Both directions count as wrong at equality.
The check omits baseline shift detection, which can only withhold PASS.

| Tasks | Margin | Seed | Wrong PASS | Wrong BLOCK |
|---:|---:|---:|---:|---:|
| 100 | 2 pts | 11002 | 940 | 845 |
| 100 | 3 pts | 11003 | 980 | 842 |
| 200 | 2 pts | 12002 | 885 | 758 |
| 200 | 3 pts | 12003 | 826 | 806 |

The [complete-round argument](../docs/STATISTICS_TUNED.md#why-complete-round-stopping-preserves-the-error-bound)
establishes the error guarantee under its assumptions. These simulation
counts are a regression check. They do not establish the guarantee or
validate C, a live provider or a particular task suite.

## Reproduction and release decision

Follow the [benchmark instructions](tuned/README.md). The original
development runs evaluated v1, v3, A and B together, then C on the same
draws with `--paired-source`. A final combined run reproduced all summary
rows across 229,500 ARCI decisions using the same 6,000 paired draws.
For the reference pass use `--grid reference --reps 100` with v1,v3,A,B
and add `--followups` to the validator command. For the guardrail use
`--grid reference --family core --family margin5 --reps 500` with all five
pair methods. For the shock comparison use `--grid reference --family shock
--reps 500` with v1,A,B,C,round-old,round,round-adaptive.
Run `python -m bench.tuned_history` with the pinned git objects available.
The following Python reproduces the fixed-rule boundary check.

```python
from fractions import Fraction as F
from arci.change_tuned import build_rule
from arci.plan_change_interval import pair_law
from arci.plan_change_tuned import estimate

for n in (100, 200):
    for points in (2, 3):
        m = F(points, 100)
        rule = build_rule("calibration", tuple(map(str, range(n))), 10, margin=str(m))
        rule.check_plan()
        result = estimate(rule, pair_law(F(1, 5), m), F(0), 100_000, 10_000 + 10 * n + points)
        print(n, m, result.counts)
```

The pilot missed the power target and the small-suite guardrail. We stopped
before the 560,000-draw held-out head-to-head, the full 704,000-draw
reconstruction and the separate live study.
No live data were sent and no API balances were spent.

## Verification

The focused Windows run used Python 3.12 with UTF-8 enabled and finished
with `1025 passed, 6 skipped`. The six skips require a POSIX child-process
observer. The public selection omits 16 private provider-ledger tests.

```powershell
$env:PYTHONUTF8 = "1"
$paths = @(
    "tests/unit/change/test_tuned_campaign.py", "tests/unit/change/test_tuned_kernel.py",
    "tests/unit/change/test_tuned_replay.py", "tests/unit/change/test_tuned_plan.py",
    "tests/unit/change/test_tuned_policy.py", "tests/unit/tuned_bench",
    "tests/unit/tuned_history", "tests/unit/change/test_interval_plan.py",
    "tests/unit/change/test_interval_replay.py", "tests/unit/planning/test_plan_change_v2.py",
    "tests/unit/docs/test_interval_status_docs.py", "tests/acceptance/test_suite_gate.py",
    "tests/acceptance/test_suite_schedule.py", "tests/acceptance/test_suite_schema.py",
    "tests/acceptance/test_suite_stats.py", "tests/acceptance/test_newcombe.py"
)
.venv/Scripts/python.exe -m pytest -q -o addopts= --tb=short @paths
```

The Linux checks ran in an isolated Alpine guest with no network interface.
The first command finished with `27 passed, 56 deselected`, including
the six campaign tests. The second finished with `123 passed`. On native
Windows the imported-outcome file had 34 failures involving Windows path
rendering. Running the unchanged code from the original commit against the
same test file also yielded 34 failures and 89 passes.

```sh
python3 -m pytest -o addopts= -q tests/unit/change/test_tuned_campaign.py \
  tests/unit/action/test_interval_inputs.py tests/unit/change/test_interval_status.py \
  -k 'tuned or three_inputs or help_carry or requires_max_rounds or unset_inputs'
python3 -m pytest -o addopts= -q tests/acceptance/test_outcomes.py
```

Ruff formatting and lint passed on the 31 changed Python files, and
basedpyright reported zero errors, warnings or notes. All 99 files in
`FROZEN.sha256` matched after normalizing the checkout's CRLF endings to LF.
