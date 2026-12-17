# Kernel oracle on the 72 no-swap taskwise alternatives (`apex-kernel/1`)

**Headline.** With the cell law known, ARCI's betting kernel reaches 32.24% correct at a mean of 20 launches, against 29.16% for K10 and 26.02% for slack. Shifts and mixtures add 0.06 points on top of a single common stake. At 200 tasks and 0.75m the oracle itself stays about 2 points below K10 under the 1/72 bound.

All figures are equal-weight means over cells, in percent correct. "Oracle" means best rule found for one cell with its law known; it is not a proof of a limit and no single policy attains all 72.

## Files (only these three were created; nothing else edited)

- `/home/user/agent-reliability-ci/bench/apex_kernel.py` (945 lines)
- `/home/user/agent-reliability-ci/bench/apex_kernel.json` (374 KB, sha256 `45557eaf…a7b942`)
- `/home/user/agent-reliability-ci/tests/unit/apex_kernel/test_kernel.py` (20 tests)

## Reproduce

```
cd /home/user/agent-reliability-ci
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=src:.
.venv/validator/bin/python -B -m bench.apex_kernel --out NEW.json            # 10m48s user CPU
.venv/validator/bin/python -B -m bench.apex_kernel --check bench/apex_kernel.json   # "72 cells reproduce", 11m47s
.venv/validator/bin/python -B -m pytest tests/unit/apex_kernel/test_kernel.py -q    # 20 passed
.venv/bin/ruff format --check bench/apex_kernel.py tests/unit/apex_kernel/test_kernel.py   # 2 files already formatted
.venv/bin/ruff check  bench/apex_kernel.py tests/unit/apex_kernel/test_kernel.py           # All checks passed!
.venv/bin/basedpyright bench/apex_kernel.py tests/unit/apex_kernel/test_kernel.py          # 0 errors, 0 warnings, 0 notes
```

- Two independent full runs agree on every shared figure, and `--check` reproduces the stored file exactly.
- The module opens no random stream. It needs NumPy and SciPy (SciPy only for the K10 confidence limits).
- Without NumPy, `.venv/bin/python -m pytest tests/unit/apex_kernel` gives 1 passed, 19 skipped.
- Bare `.venv/bin/pytest tests/unit/apex_kernel` alone fails on `import bench`, exactly as the other bench test directories without `__init__.py` do (for example `tests/unit/edge_predict`). It works in a suite run or with `python -m pytest`.

## What was built

- **State and law.** d = 32·log2(40/W), started from `arci.sparse.INITIAL`, 20 rounds, correct side only. The per-task loss and gain probabilities come from `margin_information.task_law` on the hash-pinned profiles and are checked against each cell's registered thinning, loss and target.
- **Round law for (a).** The joint law of (L, G) is computed exactly by convolution over tasks. Tails totalling at most 1e-12 are dropped and the rest renormalized; the dropped mass is stored per cell (largest 1.0e-12).
- **DP.** The value is kept on a grid of step 0.5 up to 512 with linear interpolation. The crossing probability from every grid point is exact for the round law. Backward and forward passes are exact adjoints; nothing is simulated.
- **Price search, a change from the brief.** I replaced bisection with a tangent search on the convex dual g(c) = max over rules of [credit − c·rounds] + 9.5c. It lands exactly on the smallest feasible price.
  - `power` and `rounds` belong to the rule at that price.
  - `level` = power + c·(9.5 − rounds) is the value of one coin between the two rules meeting there. It is the optimum at a mean of exactly 9.5 rounds on the grid.
  - The rule at the smallest price can leave budget unused (lowest rounds 9.40; level − power is at most 0.50 points, above 0.1 points in 2 cells). **All comparisons use `level`.**
- **Stake 0** is excluded; it wastes a round and is dominated.

| Name in JSON | Variant |
|---|---|
| `a` | (a) one stake 1..63, zero shifts, exact (L, G) law |
| `b` | (b) oracle mean shifts through `next_predict.project`, round law by FFT convolution (32,768-point lattice per stake) |
| `c` | (c) adds (1−π)+π·product for π in 1/4, 1/2, 3/4 and 15 stakes |
| `all` | added: union of a, b, c and mixtures of the shifted bets, chosen per state |
| `coin` | (d) committed-coin credit min(1, 2^(−d/32)) at any stop |
| `initial_one` | (e) 200-task cells with initial wealth 1 |
| `forced` | (f) exactly 9 or 10 rounds with no futility stop, plus the horizon mixture that spends a mean of 9.5 |
| `looks` | added: futility stops only at slack's looks 2, 3, 4, 5, 7, 9, 12, 16 |
| `free` | added: no price, 20-round cap only |
| `equal_cost` | added: variant a at slack's own mean rounds in the cell |

The JSON also holds per-round profiles for `a` and for slack, K10 one-sided Clopper-Pearson limits (5% family error over 72 cells), and summaries by design, shape, design×shape and panel.

## Results

### All 72 cells

Slack 26.02, K10 29.16, slack mean launches 17.42.

| Figure | Mean | − K10 | − slack | Cells with K10 above (supported) |
|---|---:|---:|---:|---:|
| a | 32.24 | +3.08 | **+6.22** | 13 (11) |
| b | 32.29 | +3.13 | +6.27 | 13 (11) |
| c | 32.24 | +3.08 | +6.22 | 13 (11) |
| all | 32.30 | +3.14 | +6.28 | 13 (11) |
| looks | 32.02 | +2.86 | +6.00 | 13 (12) |
| coin (secondary) | 34.17 | +5.01 | +8.15 | 6 (5) |
| equal_cost (8.21 rounds) | 30.55 | +1.39 | +4.53 | 23 (18) |
| forced 9 / 10 rounds | 18.09 / 20.19 | −11.07 / −8.97 | −7.93 / −5.84 | 72 (72) / 72 (71) |
| forced, mean 9.5 | 21.12 | −8.04 | −4.91 | 70 (70) |
| free | 37.21 | +8.05 | +11.19 | 4 (2) |
| initial_one (30 cells) | 44.29 | +6.53 | +11.29 | 0 (0) |

- "Supported" means K10's simultaneous lower limit exceeds the oracle.
- Slack exceeds oracle `a` in 0 of 72 cells.
- On the 30 cells at 200 tasks, `a` is 39.19 and K10 is 37.76.

### By design and shape

| Design / shape | Cells | Slack | K10 | a | a − K10 | K10 > a (supported) | coin − K10 | equal_cost − slack | initial_one − K10 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 100:2 half_m | 7 | 30.76 | 33.82 | 39.24 | +5.42 | 0 | +7.27 | +6.37 | – |
| 100:2 near_below | 7 | 8.30 | 11.47 | 12.73 | +1.26 | 1 (0) | +3.21 | +3.53 | – |
| 100:2 near_above | 7 | 7.79 | 7.76 | 11.19 | +3.43 | 0 | +5.45 | +2.88 | – |
| 100:3 half_m | 7 | 51.75 | 55.28 | 62.67 | +7.38 | 0 | +8.79 | +7.49 | – |
| 100:3 near_below | 7 | 14.18 | 17.72 | 20.27 | +2.55 | 0 | +4.75 | +4.07 | – |
| 100:3 near_above | 7 | 13.44 | 12.04 | 17.53 | +5.50 | 0 | +7.81 | +3.30 | – |
| 200:2 half_m | 5 | 49.29 | 57.98 | 58.78 | +0.80 | 2 (2) | +2.31 | +6.28 | +8.75 |
| 200:2 near_below | 5 | 11.09 | 18.72 | 16.53 | **−2.19** | 5 (5) | −0.01 | +3.64 | +3.35 |
| 200:2 near_above | 5 | 13.24 | 13.82 | 17.21 | +3.39 | 0 | +5.72 | +3.21 | +5.50 |
| 200:3 half_m | 5 | 78.22 | 82.31 | 85.14 | +2.83 | 0 | +3.63 | +4.80 | +8.17 |
| 200:3 near_below | 5 | 22.84 | 30.71 | 28.93 | **−1.78** | 5 (4) | +0.41 | +4.49 | +5.21 |
| 200:3 near_above | 5 | 23.31 | 23.05 | 28.57 | +5.53 | 0 | +7.87 | +4.09 | +8.17 |

| Design | slack − K10 | a − K10 | equal_cost − K10 | a − slack | forced (mean 9.5) | free | looks − a | Mean price per round |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 100:2 | −2.07 | +3.37 | +2.20 | 5.44 | 12.32 | 24.39 | −0.18 | 0.0101 |
| 100:3 | −1.89 | +5.14 | +3.06 | 7.03 | 21.88 | 38.73 | −0.24 | 0.0186 |
| 200:2 | −5.63 | +0.66 | −1.26 | 6.30 | 19.06 | 35.99 | −0.22 | 0.0181 |
| 200:3 | −3.89 | +2.19 | +0.56 | 6.09 | 34.41 | 54.24 | −0.25 | 0.0221 |

| Shape | slack − K10 | a − K10 |
|---|---:|---:|
| half_m | −4.58 | +4.49 |
| near_below | −5.18 | +0.28 (K10 above in 11 of 24, 9 supported) |
| near_above | +0.35 | +4.46 |

By task count: at 100 tasks a − K10 is +4.26 (K10 above in 1 of 42 cells, unsupported); at 200 tasks it is +1.43 (K10 above in 12 of 30, 11 supported).

### Round profiles: probability that round t is played (72-cell mean)

| Round | 2 | 3 | 4 | 5 | 6 | 8 | 10 | 12 | 14 | 16 | 18 | 20 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Oracle a | .997 | .948 | .864 | .781 | .704 | .570 | .454 | .351 | .257 | .172 | .097 | .040 |
| Slack | 1.000 | .979 | .903 | .770 | .593 | .431 | .298 | .249 | .144 | .114 | .048 | .036 |

- The oracle retires with no verdict at a smooth rate: 0.3% after round 1, then 4.9, 8.1, 7.7, 6.5, 5.4% after rounds 2 to 6, falling to about 1.5% per round late on, with 3.3% unresolved at round 20.
- Its crossings are spread at 2.0–2.5% per round over rounds 6–17.
- Its opening stake is 16–33 at 100 tasks and 13–25 at 200 tasks (out of 64).

## Findings

1. **The bet family is saturated.**
   - Oracle shifts add +0.05 points on average (range −0.06 to +0.30).
   - Mixtures with cash add +0.0002 (largest +0.0075 points).
   - The union adds +0.06, and a mixture is never the opening bet.
   - Scratch runs on 4 cells agree: half-and-half mixtures of two stakes gained at most 1e-6, and shift scales −1, 0.5, 2 and 4 stayed between −0.95 and +0.08 points of zero shift.
   - So in no-swap taskwise cells the room is in stake size and stopping, not in new round factors.
2. **Policy headroom is about 6 points.** Oracle `a` is +6.22 over slack. At slack's own cost it is still +4.53, so about 1.7 points is unspent budget (slack averages 17.4 launches here) and about 4.5 is staking and stopping efficiency. All of this is headroom against a rule that knows the law.
3. **Futility stopping is worth about 11 points.** At the same mean of 9.5 rounds the kernel reaches 21.12 without it and 32.24 with it. Without it the kernel is 8–9 points below K10. Slack's look schedule is not the bottleneck: restricting the oracle to those looks costs 0.22 points on average (largest 0.39).
4. **A hard spot at 200 tasks, 0.75m, under the 1/72 bound.** The oracle that knows the law is below K10 in 10 of 10 cells (9 supported), by −2.19 at 200:2 and −1.78 at 200:3. Slack is −7.6 and −7.9 there. No rule in the searched families closes that gap under the contract.
   - The committed coin brings it to −0.01 and +0.41.
   - Initial wealth 1 (the 1/40 sensitivity) brings it to +3.35 and +5.21, and puts the oracle above K10 in all 30 cells at 200 tasks.
5. **Against the protocol goals** (taskwise layout only, law-knowing oracle as the yardstick):
   - 100 tasks at −0.5 needs about 28% of the slack-to-oracle headroom at 100:2 (1.57 of 5.44) and about 20% at 100:3 (1.39 of 7.03); parity needs about 38% and 27%.
   - Halving the 200-task gaps needs about 45% at 200:2 and 32% at 200:3.
   - Parity at 200:2 would need about 89% of the oracle headroom. I would treat that as out of reach without the coin or the 1/40 variant.
6. **Deficits are on the PASS side.** Slack − K10 is −4.58 at half_m and −5.18 at near_below, but +0.35 at near_above.

## Checks

- **Grid step** (all 72 cells): the level of `a` moves by at most 0.021 points at step 1.0 and 0.012 at step 0.25 (mean absolute 0.004 and 0.003).
- **Grid top** 1024 instead of 512 (12 cells): no change at six decimals.
- **Interpolation-free bracket** (12 cells, first panel of each design, step 1/32): the lower end is a rule that rounds wealth down to the grid, which real wealth can follow; the upper end rounds wealth up. All 12 interpolated levels lie inside. The widest bracket is 0.13 points (level − low at most 0.07, high − level at most 0.09). On two cells the ends converge linearly in the step towards the interpolated level.
- **Convolution path** with zero shifts against the exact law (72 cells): largest −0.008 points, mean −0.003. `b` and `all` carry this small downward bias.
- **Unit tests** (20):
  - (L, G) law against full enumeration and the multinomial closed form;
  - kernel factors against `arci.centered.factor`, with and without projected shifts;
  - the two-point toy, where the last-round stake is the smallest sufficient one at every grid point;
  - the grid recursion against a plain integer enumeration, and against a direct `numpy.interp` recursion;
  - forward/backward adjointness;
  - level increasing and concave in the budget, with price equal to its slope;
  - a 400,000-campaign simulation of the rounded-down rule (domain `apex-limits/1/kernel-test/simulation`);
  - the stored receipt, including recomputing one cell.
- **Scratch checks, not in the repo** (`/tmp/claude-0/s/647859284058/scratchpad/kernel/`):
  - `direct.py`: the full-scale direct recursion equals the FFT tables to 1e-16 on 2 real cells.
  - `sim2.py`: Monte Carlo of the rounded-down rule on 3 real cells at 1M campaigns gave power z-scores of −2.7, −0.4 and −0.1. `sim3.py` repeated the −2.7 cell with 4M fresh campaigns at two steps and got −0.2 and +0.3, so I read the first as chance.
  - Against the other agent's untracked `bench/apex_limits.json` (read only, may still change): `a` and `coin` are below its any-valid-test ceiling in all 72 cells. The smallest gap is 0.03 points; `a` reaches 75–95% of the ceiling by design and shape.

## Limitations

- **Oracle scope.** One alternative at a time, law known. It ignores the opposite direction, the error and baseline monitors, and the cost of learning. Each of these could only lower the figures.
- **Not a proof.** `b` fixes the shifts (mean-centred and projected, scores rounded to 1/UNIT); the shift vector is n-dimensional and I did not search it. The families tried are not exhaustive.
- **Interpolation.** The levels are interpolated estimates, not bounds. They are certified by brackets on 12 cells only; the other 60 rest on step sensitivity.
- **Tabulated rules lose a little.** A step-0.5 table applied by nearest lookup lost about 0.1 points in simulation on 100-task cells. Rounding down costs about 0.9 points at step 0.5, 0.24 at 1/8 and 0.06 at 1/32. A tabulated controller should use a fine grid.
- **Coverage.** Taskwise layout without swaps only. With-swap cells and the mixture50 and whole-round layouts are not covered. Shifts matter with swaps, and that case needs the convolution path throughout.
- **Comparators.** K10 and slack rates carry Monte Carlo error of about 0.1–0.2 points per cell (60,000 draws). Nothing was tuned on the scored pack.
- **Platforms.** Output is rounded to six decimals (prices to nine) and was reproduced twice here, but not on a second platform.

## Not done

- A law-agnostic oracle (one policy for a whole design under the per-cell budget). That is the controller problem.
- A rigorous upper limit for the architecture over all predictable shifts.
- An oracle for the swap cells or the dependent layouts.

No frozen file looked wrong and no git state was changed.
