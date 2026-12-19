# Replaying the next_predict development search

This offline replay creates a new policy file and selection report from development draws.
Every screen influenced the design. The rates and launch means are in-sample estimates.
Shared rounds can also violate conditional task independence. These results cannot
establish a benchmark win, a cost guarantee or release eligibility.

## Run from the repository root

Use a full local clone with the Gate 2 objects pinned by `bench.tuned_history`,
`bench/sparse_clinc_panel.json` and `bench/night_stake_lock.json`. The last file supplies
the inherited stakes and 24-feature stopping policy. No prior search outputs or scored
reports are inputs. The original Windows validator used Python 3.12.16, NumPy 2.5.5 and
SciPy 1.18.1. Use one process and a new output directory.

```powershell
$env:PYTHONPATH = "$((Resolve-Path src).Path);$((Get-Location).Path);$((Resolve-Path .venv/Lib/site-packages).Path)"
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
$env:NUMEXPR_NUM_THREADS = "1"
.venv/validator/Scripts/python.exe -m bench.next_predict_train --out runs/next-predict-replay
```

The command writes `first.json`, four `train1-*.json`, four `screen1-*.json`,
`next_predict_lock.json` and `next_predict_development.json`. It checks the final
policy's SHA-256 against `bench.next_predict.EXPECTED` using sorted compact ASCII JSON
without the final newline. Numerical libraries and CPU differences can change rounding
and optimizer trajectories. A mismatch exits unsuccessfully and preserves all outputs.
Use `--skip-screen` to start at the recorded human choice.

## Draws and choices

Each cell resets NumPy `default_rng` to the unsigned big-endian SHA-256 of
`dump([domain, stage, layout, design.name, shape])` with the same JSON encoding.
All alternatives within a stage share draws. The draw laws and order come from
`night_eval_cells.cells`, `night_stress.grid` and `next_predict_train_paths.paired`.

| Domain | Cells | Draws per cell |
| --- | --- | --- |
| `next-predict-dev-screen-1` | 112 historical cells across 100×2, 100×3 and 200×2 | 420 |
| `next-predict-dev-joint-01` | 144 historical, 364 synthetic including 4 heterogeneous, 384 supplemental | 1,600 / 700 / 640 |
| `next-predict-dev-choice-01` | 144 historical, 364 synthetic, 576 supplemental | 2,400 / 1,050 / 1,000 |

Fit and selection include 200×3. Supplemental cells cover `taskwise` and `whole_round`.
Selection adds `mixture50`. The search uses floating-point trajectories through crossing
or 20 pairs, then applies each retirement rule. It omits the scorer's exact edge fallback.
One discovery plus twice the number of pairs counts toward cost.

**Forecast screen.** With inherited cuts, `candidates` evaluates the original predictor,
seven prior and activation rules, and 23 variations around mode 2. They vary the variance
hedge, repeat threshold, null odds, first shift, signal strength and stake activation,
including four conservation caps. The exact values and order are in `next_predict_train.py`.
After inspecting this screen I retained `Model()` for all four designs. Mode 2 uses repeat
evidence to enable a flip prior and excess candidate variability to distinguish intermittent
from stable flips. The null odds are 6, the stable atom is 80%, the first shift is 38% and
the repeat threshold is 40 in `regimes` units. The inherited stake activation stays fixed.

**Continuation fit.** Six looks at 3, 5, 7, 10, 14 and 17 pairs use 24 inherited features
plus six from `next_predict_paths.augment`. `stock` zero-pads the inherited coefficients,
`polished` refines them, and `smooth` and `fresh` optimize from inherited and four-term
starts respectively before refinement. Each cell's cost target is 18.98. Normalized
success weights are 6 for identical and 8 for swap50, reversed for fresh, 2 for swap75,
1 for other transfer, 0.08 for synthetic and 1.25 otherwise. Untargeted cells contribute
only cost. The L-BFGS-B phases use up to 28 steps each at (slope, penalty) pairs
(2, .002), (4, .006), (8, .015), with squared displacement penalty .000002.
Multiply by six and round. Each integer refinement resets `default_rng(83)` and sweeps
coefficients from −48 through 48 over five cycles with penalties .0007, .003, .014,
.055, .055. `next_predict_train_fit.py` gives the objectives and tie penalties.

**Selection.** For each design `select` compares four schedules times seven intercept
offsets clipped to ±48. `measure` weights primary, unchanged transfer, swap50, all transfer,
challenge and swap75 by 2, 1.5, 1.3, .65, .5 and .35. It penalizes shortfalls from the
three design-specific targets listed there and charges 1.2 per launch of peak cell mean
above 19.20. Ties keep the first schedule in alphabetical order and first listed offset.
The summary weights transfer designs by 5, 5, 3, 3 panels and other rates equally.

The forecast architecture, search ranges, thresholds, weights and decision to carry
mode 2 forward were judgment calls informed by earlier development summaries and the
screen. Replay fixes those choices. It cannot reproduce the human assessment. A separate
port parity spot check used `next-predict-dev-port-parity-01` with 24 draws per sampled
case. It did not select the policy and is outside this replay.
