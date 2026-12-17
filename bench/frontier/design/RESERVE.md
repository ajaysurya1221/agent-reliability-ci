# Keeping evidence after a near miss

**Status** • Mathematical research only. This is a separate analytical
follow-up using [working distributions](../../low_train.py) and exact
one-round certificates. It does not use any selection or confirmation draws,
change the locked controller or qualify an alternative. No new release
candidate has been chosen.

## A bet that can continue

Suppose capital in a single direction is W, the threshold is 40 and
w = W/40 lies strictly between zero and one. Select an event A using only
the paid prefix. A hit should bring normalized capital to one. A miss need
not wipe it out. Use the [one-round reduction](../PAYOFF.md) under its
conditional independence and conditional null assumptions.

Represent the hit region with an integer boundary by gain count. At G
gains let the threshold be b[G]. PASS hits on L < b[G], BLOCK on
L ≥ b[G]. In both cases require 0 ≤ b[G] ≤ n−G+1 and
b[G+1] ≥ min(b[G],n−G). This gives the appropriate monotonicity on
the shrinking support. Optionally choose a larger nested region B that
pays a continuation amount c in [0,1) even if A misses.

For T = I(A) + c I(B outside A), compute its least majorant M by backward
recursion. At each state take the maximum of T, the average of the two
one-step successors and the diagonal successor. Omit nonexistent terms.
The common denominator is the denominator of c multiplied by 2^n.
The same induction as for a binary event proves monotonicity. Each successor
constraint gives a necessary lower bound for any feasible majorant, hence
the recursion attains the least one. The independent Payoff constructor
also checks both inequalities and monotonicity over the full lattice.

Let C be the maximum null expectation of M, computed exactly over all
shifted binomials in the proof. Decline the purchase unless C ≤ w. Set

~~~
t = (w − C)/(1 − C)
next normalized wealth = t + (1 − t) M(L,G)
round factor = next normalized wealth / w
~~~

The factor is nonnegative and its maximum conditional null expectation is
one, since t + (1−t) C = w. It reaches one unit of normalized wealth on
A and can leave positive wealth elsewhere. For a single binary target,
t is the largest guaranteed floor for a certified payoff paying one on A.
Indeed an admissible payoff with floor s and value at least one on A must
dominate s + (1−s) M by the same recursion. Its null price is at least
s + (1−s) C. For a tiered target the analogous optimality applies to the
affinely raised target s + (1−s) T. A different objective could favor another
allocation. Both the event and its price must be fixed **before** seeing the
round. The initial capitals and separate directional limits are unchanged.

[The exact primitive](reserve.py) accepts arbitrary monotone boundaries.
[Enumeration](../../../tests/unit/frontier/test_reserve.py) compares every
nonzero nested three-task target with a rational recursion and independent
extremal prices. It also compares the 200-task score shapes and product
factors to the existing scalar implementations.

## What the calculations show

For 200 tasks and a two-point margin, fix a direction, a stationary
independent working law and a fixed number of remaining pairs. Use 0.75×
for PASS and 1.25× for BLOCK. Quiet and noisy are the two working models.
The working laws already truncate and renormalize counts on a 56 by 32
array. The subsequent numerical mass check covers only additional filtering
of states with negligible weight inside that array.
The analyst knows the distribution in this calculation. Neither model
constitutes a prospective workload or a distribution-free power claim.

In [the two-round experiment](two_rounds.py), the first action is optimized
over the 63 common stakes plus holding. The final action is optimized over
the same set plus the certified directional event menu, including all
four loss-only PASS events. The second column
of policies additionally permits buying M on the first round, with surplus
returned as the floor. The third permits a second tier with a six-unit
increase in the score cutoff and reserves of 1/16, 1/8, 1/4 or 1/2.
Crossing prices round up and available funds round down on a 2^24 grid.
The working masses rank purchases. They have no role in certification.

At half the required capital, the added action improved modeled crossing
by 4.674 and 2.940 points on quiet and noisy PASS, and by 1.048 and
1.388 points on quiet and noisy BLOCK. No improvement was visible at the
other six ratios tested, and the extra tier added nothing at the displayed
precision. See [all 28 comparisons](analytic.txt).

[The longer calculation](horizon.py) starts at 1/72 or 1/50 of the threshold
for PASS or BLOCK. The two policies use identical final menus. On earlier
rounds both may hold or choose a common stake. Only the second may buy a
binary majorant with the evidence floor. The value recursion interpolates
in log wealth with a cutoff at 15 bits below the threshold. It uses FFT
convolution for product actions and sparse transitions for purchases.
This is an approximation of power. No decision uses the grids.

| Model | Rounds | Products with final menu | Also allow the earlier purchase | Gain in points |
|---|---:|---:|---:|---:|
| Quiet PASS | 9 | 15.498% | 16.092% | +0.594 |
| Noisy PASS | 9 | 8.480% | 8.691% | +0.211 |
| Quiet BLOCK | 9 | 14.214% | 14.750% | +0.536 |
| Noisy BLOCK | 9 | 9.263% | 9.580% | +0.317 |

An initial sensitivity check omitted loss-only final PASS events in both
arms. It gave a quiet PASS gain of 0.689 points at nine rounds. The table
and archived outputs include the full final menu. The registered screen
used the full menu throughout.

The table uses 256 bins per bit. [All grid sensitivities](horizon.txt)
include 32 and 128 bins and 2, 9, 10 and 20 rounds. A nine-pair campaign
costs at most 19 launches including discovery. Longer horizons require
savings. This calculation omits other-direction stopping, simultaneous
crossings, vetoes, service failures, history routing, retirement, drift
and the launch ledger. Adding its gain to any observed selection score
would be invalid. A separate prospective proposal would need to evaluate
both directions jointly, including these effects. The single-direction
numbers support studying earlier purchases before spending time on tiers.

~~~sh
python -B -m bench.frontier.design.two_rounds
python -B -m bench.frontier.design.horizon
python -B -m pytest -q -o addopts= -p no:cacheprovider tests/unit/frontier/test_reserve.py tests/unit/frontier/test_grid.py
~~~
