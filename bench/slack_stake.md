# A predictable stake for small effects

This [challenger](slack_stake.py) tests whether varying the fraction
at risk helps when the decision threshold is still far away. It leaves
the actual threshold, evidence updates and error allowances unchanged.
The [study protocol](SLACK_PROTOCOL.md) defines who competes and how
the winner is scored. This policy runs only in the research suite.

## How it works

After each completed round, calculate the distance to 40 separately
for PASS and BLOCK. Consider spending the remaining rounds at an
approximately constant evidence variance. With `n` tasks, `r` rounds
left and residual variance `v/1000` per difference, a stake of `a/64`
would contribute roughly `n r (v/1000) (a/64)^2` over those rounds.
Equating half that quantity to the log-distance gives a starting stake.
This heuristic affects power. The error proof uses only predictability,
support and the original conditional assumptions.

The distance code `z` is the clipped ceiling of 32 times the base-two
logarithm of threshold divided by current wealth. In these units the
squared stake multiplier is approximately
`2 log(2) · 64² · 1000 / 32 = 177446`. Replace `z` by
`z² / (z + tail)` to reduce the bet near the threshold. Blend the
result with a growth stake based on margin and estimated variance.
Use integer square roots, caps and precommitted scales. The first
two rounds use separate opening bets before enough history exists
to estimate variance.

Each completed prefix provides a forecast of which tasks have
persistent, one-sided changes. Project it to exact zero sum for
each direction, preserving a factor floor of 3/64. The full
[conditional guarantee](NIGHT_PROTOCOL.md#conditional-guarantee)
applies independently of forecast accuracy. The six continuation
looks use 60 integer features, including repeat changes and isolated
failures on otherwise stable tasks. Negative scores retire the
campaign without issuing a direction. An evidence crossing on
the same round takes priority.

## Reproduction

The [exploratory sweep](slack_stake_train.py) and [preliminary fits](slack_stake_fit.py)
informed a two-profile shortlist per design. Exploratory scores
do not enter paired selection. A new deterministic [fit](slack_stake_lock.py)
uses its own simulation streams and a differentiable continuation
objective followed by integer coordinate updates. It gives extra weight
to unchanged, diffuse and intermittent cases. For stability, evaluate
a small set of intercept offsets on three additional batches using the
mixed layout for stress. These are training checks. The [selector](slack_select.py)
sees only the final profiles in the [lock](slack_stake_lock.json)
on its own fresh development stream.

To reconstruct the shortlist and the exact selected profiles, use
the isolated validator with the registered numerical versions and
one thread per numerical library. Choose a new directory.

```powershell
$env:PYTHONPATH = "src;.;.venv/Lib/site-packages"
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
$py = ".venv/validator/Scripts/python.exe"
$out = "runs/hedge-reconstruction"
& $py -B -m bench.slack_stake_lock train $out
& $py -B -m bench.slack_stake_lock calibrate $out
& $py -B -m bench.slack_stake_lock seal $out --out "$out/lock.json"
```

Compare the printed canonical SHA-256 with `EXPECTED` in the policy.
Differences in numerical fitting across environments can affect integer
rounding. The registered comparison always uses the pinned coefficients.
It never trains during scoring.
