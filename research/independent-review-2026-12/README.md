# Independent review, research and strategy for ARCI (19 December 2026)

The report is [REPORT.md](REPORT.md). This folder holds everything needed to re-run its original
experiments. None of them calls a model, spends money or contacts anyone.

| Path | What it is |
|---|---|
| `REPORT.md` | The report: review, original research, the recommended move, ranked recommendations, proposed contract changes, what could invalidate it, and a 90-day engineering plan |
| `experiments/tb2_extract.py` | Builds `data/tb2_trials.csv.gz` (one row per trial) from the public Terminal-Bench 2.0 leaderboard dataset |
| `experiments/tb2_analysis.py` | Data hygiene, per-task structure and null discordance, round-exchangeability and time-clustering tests, error drift and broken-task dilution, the README's tied pair, ARCI's own rule replayed on all 2,556 submission pairs, and the trials needed to separate adjacent entries |
| `experiments/tb2_aa.py` | A/A test of ARCI's default rule on 72 third-party agents compared with themselves |
| `experiments/oc_levers.py` | Exact operating characteristics (ARCI's own kernel) on real task laws: default stakes, coupled arms, an eight-stake grid, and a one-look paired z-test |
| `experiments/fixed_z_boundary.py` | Boundary error check for the z-test comparator |
| `experiments/ceiling_check.py` | Independent cross-check of the oracle power bounds in `bench/low_limits.json` |
| `experiments/stake_growth.py` | Expected log-growth of the default stakes versus the best constant stake, and the all-tie information floor, by pass rate and margin |
| `experiments/figures.py` | The two figures |
| `data/tb2_trials.csv.gz` | 32,803 trials, derived from `harborframework/terminal-bench-2-leaderboard` at git revision `572b2614be2c0cb2527e14f5b1e4026f1072e6c1` (Apache-2.0; ARCI ran none of these trials) |
| `results/*.json`, `results/*.txt` | Outputs as committed |
| `figures/*.png` | Report figures |

## Reproduce

The scripts need Python 3.11+, `numpy`, `scipy`, `pandas`, `matplotlib`, and ARCI's runtime
dependencies (`pydantic`, `pyyaml`). They import ARCI from this checkout's `src/`, so every
verdict and operating characteristic comes from ARCI's own exact kernel. Use a separate
environment so the project's locked one stays untouched:

```bash
python -m venv /tmp/arci-review && /tmp/arci-review/bin/pip install numpy scipy pandas matplotlib "pydantic>=2.7,<3" "pyyaml>=6,<7"
```

```bash
cd research/independent-review-2026-12
/tmp/arci-review/bin/python experiments/tb2_analysis.py      # about 20 s
/tmp/arci-review/bin/python experiments/tb2_aa.py            # about 10 s
/tmp/arci-review/bin/python experiments/oc_levers.py         # about 10 min (exact enumeration)
/tmp/arci-review/bin/python experiments/fixed_z_boundary.py  # about 5 min
/tmp/arci-review/bin/python experiments/ceiling_check.py
/tmp/arci-review/bin/python experiments/stake_growth.py
/tmp/arci-review/bin/python experiments/figures.py
```

To rebuild the trial table from upstream instead of using the committed copy, follow the
`git sparse-checkout` recipe in the docstring of `experiments/tb2_extract.py` (about 316 MB of
JSON, fetched in seconds), then run `experiments/tb2_extract.py <clone> data/tb2_trials.csv.gz`.
The extraction reproduces ARCI's own harbor converter exactly on the two ForgeCode submissions
committed in `examples/terminal_bench/` (0 mismatches over 890 trial outcomes, including round
assignment).

Seeds are fixed in each script. Permutation p-values use 2,000 permutations; the z-test
comparator uses 20,000 simulated campaigns per law (40,000 for its boundary check).
