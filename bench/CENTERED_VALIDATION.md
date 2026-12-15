# Centered release checks

## Decision

Keep v7 experimental and opt-in. It met the [locked comparison](CENTERED.md)
on all four pooled endpoints. It lost one individual cell, exceeded the
budget in seven additional historical settings and relies on conditional
task independence. The randomized runner remains a separate experiment
whose completed verdicts cannot turn CI green. The running-average
alternative has no decision interface. Existing rules remain available.

## Evidence from actual changes

The [seven-change replay](real_changes_results.json) uses two tool suites
with 500 tasks and five agent comparisons with 96 tasks each. There were
32 chronological rounds per comparison. The loader verifies 448 change
blobs against a separate SHA-256 manifest and uses the original Gate 2
baseline. The one missing candidate label on an agent task remains in the
bounds. No padding or resampling was used here.

| Tool change | Observed loss in points | Always loss / gain | Repeated loss / gain | Four subset decisions |
|---|---:|---:|---:|---|
| an-tool-effort | +0.175 | 0 / 0 | 2 / 0 | All PASS |
| oa-tool-swap | +5.394 | 3 / 1 | 42 / 25 | All inconclusive |

Always means the same signed difference on all 32 rounds. Repeated means
at least eight occurrences in each half. Positive loss favors the baseline.
All three methods agreed across the eight comparisons at 100 and 200 tasks
and two margins. Centered and Sparse each averaged 14.75 launches versus
20 for K10. Two ARCI campaigns needed 21 and 31 launches. The subsets
overlap and the true underlying losses are unknown. These results give no
evidence of an accuracy advantage on real changes. The larger changes in
the 96-task suites are descriptive only.

## Reproduction and software parity

| Check | Result |
|---|---|
| Earlier Bellman and Sparse confirmations | All summary fields reproduced across 560,000 and 440,000 paired draws |
| Legacy 20- and 50-task guardrail | 20,000 v1 verdicts and stop rounds reproduced across 40 archived settings |
| [V4 budget audit](ladder_reproduction.json) | All 63 settings matched including 42 power cells. Largest mean on the power cells was 19.692 |
| [Original centered oracle](center_oracle_results.json) | 12,000 ordered triples of verdict, round and held status agreed with the researcher's exact function |
| [Vectorized audit](centered_verify.json) | All 32 supplied power cells matched, including aggregate comparator results and 12,000 extra exact centered paths |
| [Registered policy audit](registration_results.json) | 2,048 additional native decisions and costs matched the accelerated evaluator with the final stopping limits |
| [Independent boundary](centered_boundary.json) | 800,000 draws, highest observed directional rates 1.669% PASS and 1.667% BLOCK |

The 63 V4 settings cover 100 tasks at two points only. That reproduction
uses the original approximate wealth calculation and omits the baseline
monitor. The receipt also includes synthetic reruns thinning at the realized
pass rate, correcting the source's assumed 0.8 denominator. No V4 threshold
is used in the registered policy. The two original centered oracle checks
exercise the earlier shrinkage rule. The native registration check exercises
the selected persistent-task variant. Their evidence is distinct.

The [fixed-stake running-average alternative](average_loss.py) resolved
90.72% correctly on the extra software-check streams at 18.50 mean launches.
The registered policy scored 93.36% at 14.22. This comparison is exploratory.
The mixture tracks raw directional crossings and answers a different
question under changing conditions. See [the proof](../docs/STATISTICS_CENTERED.md).

## Random assignment and spending

The [incident reproduction](../docs/PAIRED_CHANGE.md) matched the supplied
complete-label simulation on 1,696,000 campaigns. The benefit depended on
how the incident reached the slots. The design cannot correct arbitrary
candidate-only faults or certify performance in a clean environment.

The [offline A/A rehearsal](paired_rehearsal_results.json) uses a perfect
local grader and public test coins. Every clean label starts as a success.
In 40 shocked rounds, independently remove each exposed pass with probability
0.4. The mean absolute arm imbalance fell from 39.725 to 3.1125 points.
The paired signed mean was −0.4875 points. This tests the schedule and
scoring only. It cannot measure actual provider interference or timing.
For N tasks, the ideal root mean square imbalance on this fixture is
100 sqrt(0.4² + 0.4 × 0.6/N) points under a shared arm coin and
100 sqrt(0.4/N) with independent pair coins.

The [funding and readiness plan](PAIRED_PILOT.md) allows up to $2 for
connectivity and $18 for A/A after all checks pass. The SQLite rehearsal
simulates 32,804 reservations across 3,079 waves and retains the entire
worst-case charge for ambiguous calls. No external request or payment was
made. Never reuse the public rehearsal coins for live assignments.
The native POSIX process tests, live evaluator and broker audits, public-ID
review, current funding and price evidence remain open. Stop before any
top-up.

## Recheck locally

Use the existing isolated validator environment with the repository and
`src` on its import path. Supply the original experiment ZIP as data to
the ladder and vectorized audits. Use fresh output paths. No internet
connection is required. The main [scorecard](CENTERED.md) lists the
development and confirmation commands.

```sh
python -m bench.bellman_compare --input runs/bellman-confirm --stage confirm --lock bench/bellman_lock.json --jobs 2 --out runs/bellman-check-new.json
python -m bench.sparse_compare --input runs/sparse-confirm --stage confirm --jobs 2 --out runs/sparse-check-new.json
python -m bench.registration_check --small-guard runs/tuned-guard
python -m bench.ladder_audit --archive ARCI-research-experiments.zip --out runs/ladder-check-new.json
python -m bench.center_oracle
python -m bench.registration_check --out runs/registration-check-new.json
python -m bench.real_changes
python -m bench.paired_incident --jobs 2 --out runs/incident-check-new.json
python -m bench.paired_rehearsal --out runs/paired-check-new.json
python -m bench.paired_reservations rehearse runs/check-new.sqlite
python -m bench.paired_reservations status runs/check-new.sqlite
python -m bench.paired_pilot
```

The last command returns 2 when readiness evidence is absent. A successful
dry run cannot authorize an external call. Use the POSIX tests in
[the pilot plan](PAIRED_PILOT.md) before considering a paid experiment.

### Windows verification

From the checkout in PowerShell, with Git Bash installed, the following
commands run the study, portable regression selection and separate Action
suite. The isolated validator supplies the optional scientific packages.
The application environment keeps its existing dependencies. This
selection omits 16 private provider-ledger tests from the original run.

```powershell
$env:PYTHONPATH = "$PWD\src;$PWD;$PWD\.venv\Lib\site-packages"
$env:PATH = "C:\Program Files\Git\bin;$PWD\.venv\Scripts;$env:PATH"
$env:PYTHONUTF8 = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$study = @(
  'tests/unit/centered_bench', 'tests/unit/real_changes',
  'tests/unit/paired_change', 'tests/unit/tuned_bench',
  'tests/unit/change/test_centered_integration.py',
  'tests/unit/change/test_centered_kernel.py',
  'tests/unit/change/test_average_loss.py',
  'tests/unit/action/test_centered_inputs.py'
)
.venv/validator/Scripts/python.exe -B -m pytest -q -o addopts= --tb=short -p no:cacheprovider @study
$portable = @(Get-ChildItem tests/unit/change/test_*.py |
  Where-Object Name -Match '^test_(average_loss|centered_|bellman_|sparse_|tuned_|interval_plan|interval_replay)' |
  ForEach-Object FullName)
$portable += @(
  'tests/unit/tuned_bench', 'tests/unit/tuned_history',
  'tests/unit/centered_bench', 'tests/unit/paired_change', 'tests/unit/real_changes',
  'tests/unit/action/test_centered_inputs.py', 'tests/unit/planning/test_plan_change_v2.py',
  'tests/unit/docs/test_interval_status_docs.py', 'tests/acceptance/test_suite_gate.py',
  'tests/acceptance/test_suite_schedule.py', 'tests/acceptance/test_suite_schema.py',
  'tests/acceptance/test_suite_stats.py', 'tests/acceptance/test_newcombe.py'
)
.venv/Scripts/python.exe -m pytest -q -o addopts= --tb=short @portable
.venv/Scripts/python.exe -m pytest -q -o addopts= --tb=short tests/unit/action/test_interval_inputs.py
```

The validator returned **175 passed, 2 skipped**. The portable selection
returned **1,220 passed, 32 skipped** in 85.44 seconds when run alone.
The 5,000-round acceptance timing test took 5.09 seconds against a
five-second limit during a concurrent run and passed in the serial run.
The two selections overlap. All 39 changed Python
files passed Ruff formatting, lint and strict basedpyright. All 99 frozen
entries matched, allowing for checkout line endings.

The separate Action suite returned **25 failed, 49 passed**. Windows
does not supply the POSIX signal mask required by the campaign supervisor.
Some tests also need Unix permissions, symlink privileges and filenames
containing literal wildcard characters. The centered Action input tests
passed with Git Bash. They exercise argument validation and forwarding,
without exercising a native POSIX campaign. Keep the full Action and
runner tests as release gates.
