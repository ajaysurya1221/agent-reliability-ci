# Stable-baseline follow-up

The [first comparison](NIGHT_PROTOCOL.md) tests the locked three-family
selection. Its **development** stream exposed a remaining weakness when
loss and gain swaps occur with probability one half. The follow-up uses
a separate development stream, selection and post-selection simulation.
Keep both comparisons visible. The original scored draws are excluded
from the follow-up search. The studies reuse historical panels, so neither
qualifies as independent confirmation.

## Hypothesis and decision

A task can have an unchanging baseline with occasional candidate flips.
To predict the next difference, distinguish that pattern from background
variation in both arms. A sign repeated on a stable baseline is stronger
evidence of a persistent change. Earlier forecasts based on a majority of
all rounds can miss that signal.

Compare the following fixed policies at each of 100 or 200 tasks and
each of 2 or 3 percentage points.

- [Original selected policy](night_best.py), which remains eligible to win
  this development contest.
- [Posterior prediction](next_predict.py), using a working probability
  model to estimate the size and direction of a shift.
- [Stable-baseline stopping](next_stop.py), using estimates from the
  original Centered schedules and completed paths.

The working model cannot issue a verdict. The same conditional
supermartingale argument, initial wealths, threshold, partial-label
completions, terminal precedence and 41-launch cap apply. See the
[conditional proof](NIGHT_PROTOCOL.md#conditional-guarantee). The
posterior forecaster uses the time-varying stake family's support floors.
The new stopping controller uses a 1/2 floor.

The [selection program](next_choice.py) uses all 1,084 settings. First
prefer zero observed cost overruns. Then minimize the largest estimated
excess over 20 across both grids. Within ties, maximize a fixed score.
The weighted average of accuracy improvements over K10 gives 30% to
primary, 15% to transfer, 20% to unchanged transfer, 15% to the combined
intermittent conditions, 15% to 50% intermittent swaps, and 5% to the
mixed changes. Overlap is intentional. Subtract one quarter of the root
mean square negative panel gap and 0.015 per launch above a peak of
19.65. Remaining ties favor lower peak cost and then name. No cost
threshold in this heuristic replaces a simultaneous upper limit.
The [dispatcher](next_best.py) receives only task count and margin.

Lock the development report, model hashes and decisions before generating
a distinct seed. Compare the selected follow-up with the first selection
and K10 on identical fresh draws. Include both Centered horizons, raw
Tango and Tango10. The follow-up has its own family of comparisons,
including all main and supplemental cells. Do not pick a reported winner
by choosing between the two post-selection estimates.

## Uncertainty

For each paired contrast, X is the difference of correct-decision
indicators on the same draws. The average gives equal weight to draws
within the registered group. The paired tables also give the exact sum
of X² as wins plus losses. A zero means the methods agree about correctness,
possibly with different incorrect verdicts.

For independent but nonidentically distributed draws, the average
variance is bounded by the average second moment. With tail budget d for
the Bernstein calculation, use t = log(2/d). A one-sided Hoeffding bound
for X² gives

    U = min(1, (wins + losses)/n + sqrt(t/(2n))).

One-sided Bernstein for the independent centered X, each bounded in
absolute value by two, then gives the following lower bound on the
average expectation

    mean(X) − 2t/(3n) − sqrt((2t/(3n))² + 2Ut/n).

First apply Bernstein using the true deterministic variance. Except on
the separate second-moment failure event, replacing it by U only widens
the interval. The union of failures therefore costs at most d. Split
the comparison's budget between this bound and ordinary Hoeffding before
taking the better lower limit. This protects pooled comparisons when
the panels have very different accuracies. Shared tasks within a
resampled round can still violate the **inference** model even when
the simulation replications are independent.

Require the simultaneous lower bound against K10 above zero separately
on each of the four primary endpoints for a four-endpoint lead. Check
unchanged transfer, the pooled intermittent set, the 50% subset and
the remaining individual settings explicitly. Require upper mean cost
at most 20 in every workload. Retain the per-cell one-point guard
versus K10 and both original Centered schedules, the directional
checks on independent draws and the external gates. An aggregate win
cannot clear an individual failure.
