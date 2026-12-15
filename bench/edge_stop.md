# Early retirement for 100 tasks at a two-point margin

The selected offline controller made **78.74% correct directional calls** across
40 historical development conditions. K10 made 73.31% and the earlier
`next_stop` made 76.60%. Each condition had 12,500 paired draws. Abstentions
counted as misses. K10 used 20 launches per comparison. The new rule averaged
18.31 including discovery and can use up to 41 on a single path.

The controller had a higher observed success rate than K10 in 39 conditions.
On unchanged `an-tool`, both made 12,500 correct calls. Against `next_stop`
it improved 37 conditions and tied three. These panels informed design and
selection. Several differences were small. On `oa-tool` with 50% intermittent
swaps, the controller made 6,439 correct calls against K10's 6,333. An
independently registered comparison is needed to assess the differences.

| Historical group | Conditions | Correct calls | K10 | Earlier controller | Mean launches |
| --- | ---: | ---: | ---: | ---: | ---: |
| Primary | 8 | 79.96% | 75.47% | 79.04% | 17.34 |
| Challenge | 12 | 77.00% | 71.75% | 75.10% | 18.73 |
| Transfer | 20 | 79.30% | 73.38% | 76.53% | 18.46 |
| Unchanged subset of transfer | 5 | 88.55% | 85.84% | 87.47% | 17.00 |
| Intermittent subset of challenge | 8 | 75.27% | 70.65% | 72.93% | 18.93 |

The maximum observed cell mean was 19.33008 launches across the 299
historical, synthetic, heterogeneous-boundary and stress conditions. It was
19.33935 or less on 108 additional coupling conditions. Near the decision
margin, the mean correct-call rate was only **11.00%** across the nonboundary
stress conditions. The comparison against K10 covers the historical rows
only. This study measures sampling behavior under reused panel laws and
provides no evidence of performance on new panels or in production.

## How the controller works

For repeated, stable changes, the rule retains the earlier projected
forecasts. Otherwise, after two rounds, it assigns a lower signed offset to
tasks that have seen both baseline labels. Projection restores a zero sum
and enforces the original half-factor floor. All bet inputs come from
completed rounds. Both starting capitals remain one and both crossing
thresholds remain 40. The directional anytime error bound of 1/40 relies on
the original conditional product law. Shared-round shocks can violate it.

Retirement is available after 2, 3, 4, 5, 7, 9, 12 and 16 rounds and can
only end a campaign inconclusively. The fitter works backwards through
uncensored development paths, charging each condition a separate cost for
continuing. A second stage adjusts these cuts using observable prefix
statistics. It penalizes shortfalls relative to K10 on historical conditions
and costs above the selected development targets. The final cuts use integer
arithmetic. The score path checks ambiguous comparisons with exact replay.

## Reproduce the selected fit

The original isolated validator used Python 3.12.16, NumPy 2.5.5, SciPy 1.18.1
and agentstats 0.14.0. From the repository root, use new output names on
each run. These commands reproduce the selected calibration, screen and
implementation checks. The earlier exploratory profile search was manual.

```powershell
$env:PYTHONPATH = 'src;.venv/Lib/site-packages'
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:NUMEXPR_NUM_THREADS = '1'
New-Item -ItemType Directory -Path 'runs/edge_stop' -Force | Out-Null
.venv/validator/Scripts/python.exe -m bench.edge_stop_train --out runs/edge_stop/rebuilt.json
.venv/validator/Scripts/python.exe -m bench.edge_stop_train --screen bench/edge_stop_lock.json --out runs/edge_stop/screen.json
.venv/validator/Scripts/python.exe -m bench.edge_stop_verify --out runs/edge_stop/replay.json
```

A cold retrain reproduced the locked file byte for byte. Check the printed
canonical SHA-256 against `bench.edge_stop.FINGERPRINT`. The full development
screen contained 1,102,260 paths. Its SHA-256 after replacing CRLF with LF
was `65b4dc152f21b780014cb2c0bc093ed6c8c9c35f4b64bec5c00272725240e0b9`.
The separate [replay record](edge_stop_verify.json) covers 1,628 complete
paths across those 407 conditions and 256 additional corner cases.
