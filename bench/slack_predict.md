# Forecasting intermittent and dispersed changes

This is an offline research candidate. It uses no provider, network, external label or CI integration. Reusing historical panels for development gives no independent field evidence.

## What the policy sees

A design fixes the number of tasks and margin before outcomes arrive. Every forecast, stake and futility decision uses only completed pairs. Neither task identity nor the workload, panel, simulator layout, injected loss or target is a policy input.

Let \(t\) count completed rounds, \(h_i\) sum candidate minus baseline successes on paired task \(i\), and \(D\) count all observed discordances. The sum \(\sum_i h_i^2-D\) measures recurrence across rounds. Under repeated draws with a fixed law, dividing by \(t(t-1)\) estimates the sum of squared task effects. The increase in Bernoulli variation in the candidate arm helps distinguish intermittent from persistent effects. Perfectly directional tasks favor a separate group for concentrated effects, split by how balanced the two directions are. Before a second observation is available, only overall disagreement determines the group.

The fixed empirical table pools development draws across all four designs. Keys use the group, the round and a task summary. The summary retains the signed change count for a task whose baseline has been constant and showed a change. Otherwise it uses the smaller of the cumulative success and failure counts across both arms. The table learns the next difference's first and second moments using 500 pseudo-observations per key from the previous prior. It stores a mean and variance rounded in units of 1/256. Training can use future responses as labels. Scoring has no access to those labels. For stake \(a\) and direction \(s\) the raw shift is \(\widehat\mu_i-s(a/64)\widehat V_i\). The variance adjustment is a first-order correction for expected log growth.

The common stake adapts to remaining threshold distance, remaining rounds and empirical residual variation. The fitted continuation rule may stop without a claim after 3, 5, 7, 10, 14 or 17 pairs. At a look, a crossing takes precedence over futility. One discovery launch and at most 20 paired rounds cost at most 41 launches. The 20-launch mean is an empirical design constraint.

## Why forecasting leaves the error contract intact

Let \(m\) be the margin as a fraction, \(s=1\) for PASS and \(s=-1\) for BLOCK. Integer projection ensures \(\sum_i z_i=0\) and
\(s z_i\le (1-sm)((64-f)/a-1)\) with a positive floor parameter \(f\). For either extreme of \(X_i\), the actual candidate-minus-baseline outcome, the factor

\[
1+\frac{s a}{64(1-sm)}(X_i+m-z_i)
\]

is at least \(f/64\). Under the relevant null, \(s(\sum_i E[X_i\mid\mathcal F]/n+m)\le0\), the conditional mean of the factors averaged across tasks is at most one. Conditional independence of the tasks and the arithmetic-geometric mean inequality then bound the conditional expectation of the product by one. Adverse completions of missing arms can only decrease evidence relative to the corresponding latent complete path. Prediction accuracy does not enter the bound.

The exact scalar path uses the original integer products, initial capitals, threshold 40 and operational vetoes. The directional crossing bounds remain 1/40 each at 100 tasks and 1/72 and 1/50 at 200 tasks. The vector path accepts complete binary arrays, recomputes numerical edge cases exactly and checks requested campaigns against the scalar path. Whole-round and mixed resampling can violate task independence. Those simulations are diagnostics only.

## Development replay

From the repository root in PowerShell use the isolated validator with the existing packages and pinned historical objects. Pick a new output directory. The fit and adjustment run separately by design. The bundle command writes only into the replay directory.

```powershell
$env:PYTHONPATH = "src;.;.venv/Lib/site-packages"
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
$env:NUMEXPR_NUM_THREADS = "1"
$python = ".venv/validator/Scripts/python.exe"
$out = "runs/slack_predict_rebuild"
& $python -m bench.slack_predict_train --out $out --mode learn
foreach ($n in 100, 200) {
    foreach ($m in 2, 3) {
        & $python -m bench.slack_predict_train --out $out --mode fit --design $n $m
        & $python -m bench.slack_predict_train --out $out --mode adjust --design $n $m
    }
}
& $python -m bench.slack_predict_train --out $out --mode bundle
foreach ($n in 100, 200) {
    foreach ($m in 2, 3) {
        & $python -m bench.slack_predict_train --out $out --mode audit --design $n $m
    }
}
```

Each cell resets PCG64 using `next_predict_train_paths.paired`, hashing its domain, stage, layout, design and shape. All domains start with `next-predict-dev-slack-predict-`. Each tuple below gives draws per historical, independent or heterogeneous, and supplementary near-margin cell respectively.

| Suffix | Draws | Use |
|---|---|---|
| `moments-01` | 350, 0, 120 | pooled forecasts |
| `pilot-01` | 720, 300, 420 | optional early fit with `--mode pilot` |
| `fit-01` | 1580, 400, 580 | integer continuation scores |
| `adjust-01` | 2650, 1300, 1800 | residual variation, recurrence and leading-side intercepts |
| `audit-01` | 3200, 1600, 2200 | separate development smoke and cost check |

The final fitting objective rewards all directional stress alternatives, with additional penalties for historical shortfalls relative to the better of K10 and the preceding dispatcher. The cost penalty includes every cell, including boundary cases. Integer refinement uses seeds 1331 and 79. The report arrays give candidate power, K10 power, candidate mean launches, candidate power with no early retirement and the preceding dispatcher's power. Only historical cells have the last comparison. No direction is scored as correct at a boundary.

The design constants in `CONFIG` are human choices from exploratory screens. An orientation run used `orient-01` with 330 draws per historical and stress cell. A 50-setting one-factor screen used `screen-01` with 100 per historical and directional taskwise or whole-round stress cell. The screen varied warm-up, leverage, smoothing, first shifts, persistence and variance correction around the previous analytic prior. After fitting the empirical prior and pilot, `act-diagnostic-01` used 146 per such cell and coordinate search with seed \(604+n+\text{points}\). Three cycles varied early stakes, time, recurrence, directional and effect adjustments, variance smoothing and caps. The screen rounded stakes to even units and used provisional, optimistic cell-specific cost thresholds to compare settings.

Additional exploratory checks used `focus-01` with 950 draws on selected historical cells and `focus-02` with 5500 on three oa-tool workloads. For 200 tasks at two points, `branch-01` used 3000 historical, 520 independent or heterogeneous and 700 supplementary draws. Ten variants of a further adjustment for movement in constant tasks gave no useful gain across near-margin and intermittent alternatives. One sample mean reached 20.02 launches in that exploratory screen, above the target. It was a reason to recheck costs on fresh streams.

These exploratory diagnostics guided selection and are outside the deterministic replay. The locked rule uses no cell-specific thresholds. Optimizer floating-point differences can affect a rebuilt profile. The optional audit checks that the rebuilt bundle matches the checked-in lock. It is a development check and does not replace a separately registered validation.

