# What can a deterministic cone controller recover?

**Offline development only.** These calculations use the existing D and B working laws
at 200 tasks and a two-point margin. The oracle knows the alternative and optimizes
one direction at a time. No draws, evaluation seeds, empirical panels or paid calls
enter this study. No change to the production rule or pricing is authorized.

## Results

Each entry gives modeled correct decisions in percent, followed by mean launches
including discovery. PASS uses 0.75× and BLOCK uses 1.25×. The planning budget is
9.5 mean pairs with a 20-pair horizon. The price search does not mix policies to
fill unused budget. These policies have **no ledger** in this calculation.

| Cell | Deterministic without LP | Deterministic | Terminal coin | Terminal coin and wealth lotteries |
|---|---:|---:|---:|---:|
| D PASS | 31.36 / 19.991 | 32.47 / 20.000 | 33.56 / 19.991 | 34.66 / 19.991 |
| B PASS | 19.47 / 19.994 | 20.73 / 19.951 | 22.40 / 19.997 | 23.16 / 19.998 |
| D BLOCK | 29.18 / 19.996 | 30.22 / 19.529 | 32.16 / 19.875 | 33.23 / 19.458 |
| B BLOCK | 19.68 / 19.993 | 21.02 / 19.998 | 22.79 / 19.996 | 23.77 / 19.990 |

At resolution 256, adding the 36 LP actions raised deterministic PASS power by
1.11 points on D and 1.25 on B. A terminal coin added another 1.09 and 1.67
points respectively. All lotteries together added 2.18 and 2.43 over the
deterministic LP model. These are differences between computed policies. They
include discretization, action choice and residual spend differences. In particular,
the D BLOCK methods differ by up to 0.47 launches. They do not isolate a causal
effect of coins or measure a gain in ARCI under its full contract.

With an empty ledger and a hard deadline of nine pairs, the same three LP menus
give the following fixed-deadline results. Early retirement and crossing can
shorten actual spend.

| Cell | Deterministic | Terminal coin | Terminal coin and wealth lotteries |
|---|---:|---:|---:|
| D PASS | 16.16 / 15.028 | 19.04 / 16.482 | 19.39 / 16.531 |
| B PASS | 9.43 / 13.537 | 12.21 / 15.819 | 12.42 / 15.890 |
| D BLOCK | 15.70 / 15.111 | 20.21 / 17.086 | 20.53 / 17.006 |
| B BLOCK | 10.40 / 13.999 | 13.71 / 16.436 | 13.93 / 16.447 |

### Resolution sensitivity

| Grid | D PASS deterministic, terminal, both | B PASS deterministic, terminal, both |
|---|---:|---:|
| 128 | 32.10, 33.14, 34.62 | 20.46, 22.07, 23.12 |
| 256 | 32.47, 33.56, 34.66 | 20.73, 22.40, 23.16 |
| 512 | 32.64, 33.75, 34.66 | 20.81, 22.57, 23.16 |

The finer B deterministic row spends 19.794 launches. Discrete policy switches
can leave budget unused. There is no confidence interval on these numerical
integrations and no bound on the unrestricted deterministic optimum.

## Construction and safeguards

1. Generate 36 actions per law from twelve wealth levels and three piecewise-linear
   utility proxies. The LP covers losses 0–21 and gains 0–9. Extend by a plateau
   on the favorable axis and zero on the adverse axis. Reserve a relative
   0.00001 budget cushion in each LP. Reject nonfinite or materially defective
   tables, round to dyadic numerators, restore directional monotonicity, then
   take the backward integer majorant over **every** feasible count pair.
   Verify the two cone inequalities and all 785 shifted-binomial prices using
   [the independent checker](../frontier/payoff.py). Reject excess cost. Scale
   each certified table by its exact price to obtain a reusable factor.
2. Add those actions to 32 odd common stakes and the existing certified terminal
   event menu. The Bellman programme selects among all 100 PASS or 116 BLOCK
   actions and retirement at each remaining horizon and wealth. This is a
   finite-action prototype. The LP proxies propose actions. The Bellman
   objective uses the actual modeled rewards, including the step at one for
   deterministic decisions. Removing the LP actions gives the first column.
3. Use grid base b = 1 + 1/grid and capitals b^(-i) for i from 0 to 8 × grid.
   Round starting wealth 1/72 or 1/50 down. Bracket the exact rational
   multiplier between two powers of b with integer comparisons. Deterministic
   and terminal-only modes take the **lower** multiplier. Wealth below the grid
   is forfeited, and wealth at or above one crosses. There is no interpolation
   of continuation value in either mode. The deterministic terminal reward
   is zero below one. The terminal-coin variant pays the normalized wealth
   in expectation on stopping.
4. Only the full-lottery calculation may split intermediate wealth between
   adjacent grid points and take the concave hull before continuing.
   The weights preserve wealth in expectation before capping and forfeiture.
   Coins are integrated analytically. A future implementation would require
   fresh independent randomness revealed only after irrevocably sealing
   actions and outcomes. Neither randomized variant is release eligible.
5. Compute working-model expectations by padded FFT convolution. Reject excess
   support truncation beyond 1e-10 within the already truncated
   [working model](../low_train.py). Tests compare deterministic and terminal
   transitions to a direct recursively enumerated example, forbid hidden
   hull calls and exercise exact ties. The optimizer and reported powers are
   numerical. The LP prices and deterministic grid brackets are rational.

There are no two-sided vetoes, missing data, campaign history, routing, shared
credit or transfer effects in the oracle. A candidate must still preserve all
of these, pass scalar equivalence and clear independent registered gates.
The archive at af4b860f provided the hypotheses. Its 'det' solver permits
intermediate lotteries, which rules it out as a deterministic comparator.

## Exact RESERVE

[reserve.py](reserve.py) constructs multi-slope staircases, clipped affine
products and paired precommitments. The backward majorant uses exact averages
with n bits of spare precision. For a normalized wealth w and table M of price
C ≤ w < 1, purchase t + (1−t)M with t = (w−C)/(1−C). Its maximum null
expectation equals w. A zero balance can only hold. The immutable plan carries
both purchases before the evaluated pair, uses separate pessimistic completions
for PASS and BLOCK and returns normalized capital to the caller. Its caller
remains responsible for the existing health checks, veto and joint crossing
ordering. Tests independently enumerate the three-task rational null grid.
This module is separate from the above LP ablation.

## How much might alternative pricing buy?

[cone_edge.py](cone_edge.py) gives a rational enclosure for the true one-round
price of a specific monotone event under conditionally independent tasks.
Keep it offline. A searched maximum is unsafe as a price.

For PASS the event is 3L−2G ≤ b. For BLOCK it is 4G−3L ≤ b. At a positive
integer margin count μ the null supremum is attained on the boundary.
For PASS shift a suitable fraction of each task law to a deterministic gain.
For BLOCK shift to a deterministic loss. Monotonicity only raises the event
probability. For each task at fixed expected net loss, expectation is affine
in its three probabilities. Move to an endpoint where at least one category
has zero probability. Of these maximizers choose one with the fewest
nondeterministic tasks. Holding the other tasks fixed, two tasks on the same
edge have symmetric, separately affine expected payoff. At fixed sum of
their edge probabilities the variable term is a coefficient times their
product. Positive coefficient forces equal probabilities, otherwise an
endpoint would reduce the number of nondeterministic tasks. Thus every edge
has just one free probability.

Enumerate all six counts of deterministic losses, gains, ties and tasks on
loss/tie, gain/tie and loss/gain edges. Reorient the three free coordinates
toward adverse outcomes and scale them by the corresponding edge counts
(twice the count for loss/gain). Their sum is fixed on the boundary.
Intersect boxes with that plane. A feasible point on each box diagonal gives
a lower bound. The favorable corner gives an upper bound by monotonicity.
Bisect the widest axis of the largest remaining upper bound. Preserve the
enclosure when the split budget runs out. All arithmetic uses fractions.

For μ = 2 and PASS b = 0, the eight-task supremum lies in
[0.163080, 0.164077] versus a cone price of 17739/65536 ≈ 0.270676.
Tests exhaust the full four-task sixths grid, including laws with all three
categories. The enclosure code deliberately refuses n > 8. At 200 tasks
we can refute the archived searched prices with four exact rational
witnesses, whose null factors average 1.061 to 1.294. For b = 0 one
certain loss and 24 loss/gain tasks with loss probability 9/16 have
expected net loss four. Their PASS probability 0.050408 exceeds the
searched price 0.046004. No 200-task alternative price is certified.

## Replay

Use the isolated frontier validator with one numerical thread, NumPy 2.5.5,
SciPy 1.18.1 and Python 3.12. The development values above were computed on
Windows. Recheck them on the independently provisioned Linux validator before
using them to plan registered comparisons.

~~~sh
python -B -m bench.v4.cone --grid 256
python -B -m bench.v4.cone --grid 256 --no-lp
python -B -m bench.v4.cone --grid 128
python -B -m bench.v4.cone --grid 512 --side pass
python -B -m bench.v4.cone_edge
python -B -m pytest -q -o addopts= -p no:cacheprovider tests/unit/v4/test_cone.py tests/unit/v4/test_cone_edge.py tests/unit/v4/test_reserve.py
~~~
