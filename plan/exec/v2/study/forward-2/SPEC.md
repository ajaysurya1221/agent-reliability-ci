# Forward 2: do the textbook versions of the rivals keep the error limit?

Written 2 Dec 2026 and pushed to `v3/forward-0` **before any of the numbers below were computed**.

## Status: exploratory simulation with a rule fixed in advance

In [Forward 0](../forward-0/RESULT.md) and [Forward 1](../forward-1/RESULT.md) the rival tests were tuned
by simulation, on cases whose true behaviour was known, until they sat just under the 2.5% limit. A team
without that knowledge would use the textbook cutoffs. This page measures what those do to the limit. It
does not compare rounds or right verdicts; it asks one thing.

## What is the same

The setting, the 70 truths, the block scheme and draw rule, the Tango statistic, the three designs (F, P4,
O4) and their look schedules, and the planning rule (the smallest size in 1..150 giving the right verdict
in at least 80% of `plan` streams at μ = 0 and at μ = −0.20 for a guess s_g in {0.05, 0.2, 0.5}), all as
in the [Forward 0 spec](../forward-0/SPEC.md), its [clarifications](../forward-0/CLARIFICATIONS.md) and
[Forward 1](../forward-1/SPEC.md) (R_max = 150). Seed strings start `forward-2|`.

## What changes: no tuning

The cutoffs are the textbook constants for a level of 0.025 in each direction, the same for PASS and
BLOCK (c+ = c−), chosen by the number K of distinct looks a size has:

| Design | K = 1 | K = 2 | K = 3 | K = 4 |
|---|---:|---:|---:|---:|
| F (fixed) | 1.959964 | | | |
| P4 (Pocock constants) | 1.959964 | 2.178 | 2.289 | 2.361 |
| O4 (O'Brien-Fleming constants) | 1.959964 | 1.977 | 2.004 | 2.024 |

(Jennison and Turnbull, *Group Sequential Methods*, 2000, tables for two-sided level 0.05.) There is no
`calibrate` phase. Nine textbook plans result, one per design and guess.

## Audit and reading rule, fixed now

On 200,000 `audit` streams for each of the ten truths with a true change of exactly −10 points, for each
plan: the wrong-PASS and wrong-BLOCK rates, each with a one-sided 95% Clopper-Pearson lower bound and upper
bound at level 0.05/180 (9 plans × 10 truths × 2 directions).

- A plan **breaks the limit** if any of its twenty lower bounds is above 2.5%.
- A plan **keeps the limit on these cases** if all twenty upper bounds are at most 2.5%.
- Otherwise it is **unclear**.

Reported beside each plan: its size, its worst rate in each direction and the truth where it occurs.

## Caveats, fixed now

- Ten cases at the margin, independent pairs with fixed rates. A plan that keeps the limit here is not
  shown to keep it elsewhere; a plan that breaks it here does break it.
- The look times are rounded to whole rounds, so they are not exactly evenly spaced, which the textbook
  constants assume.
- One statistic. Other textbook choices (a continuity correction, an exact conditional test) are not
  tried.

## Predictions, written before running (the orchestrator's)

- Every textbook plan has at least one case above 2.5%, because the tuned cutoffs in Forward 0 and 1 were
  all above the textbook ones (2.02 to 2.09 against 1.96 for the fixed test).
- Worst rates between 2.7% and 3.5%.
- At least six of the nine plans break the limit by the rule above; the rest are unclear; none keeps it.

## Files

`forward2.py`, `tests/`, `run.sh` (needs Python with numpy), `output/`, then `recount/` and `RESULT.md`.
