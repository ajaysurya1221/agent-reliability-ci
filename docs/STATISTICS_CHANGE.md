# Statistical contract for check-change rule v2

A campaign registers its task list with one unscored baseline discovery launch.
Before either evaluated arm runs, it writes the rule to `rule.yaml`, records its
canonical digest in `rule.sha256` and `plan.json`, and fixes the launch order.
Each evaluated round runs both arms once on the whole list. Only complete round
ends are decision points.

An explicit `--cluster none|round`, `--floor F`, repeated `--critical TASK_ID`,
or `--critical-margin R` selects `arci-change/2`. Without a v2 option the
released rule and campaign format apply. The v2 rule includes the v1 fields,
`fixed_before_runs: true`, the cluster mode (default `none`), the optional
floor, the sorted critical task IDs, and their common margin (default zero).
Unknown fields are refused. The floor must satisfy (0 < F < 1). The critical
margin must satisfy (0 ≤ R < 1) and requires a critical task. At most 32
distinct discovered IDs can be critical. An unknown ID ends the campaign
before either evaluated arm launches.

## What is measured

For a registered task, let A and B be the old and new binary passes under the
common grading procedure. They may be dependent within their pair. Write
d = B − A and c = B. The main test concerns the **unweighted mean** of E[d]
across the registered tasks. The floor concerns the unweighted mean of E[c].
Each critical test concerns only its named task's E[d]. All three estimands
use the complete outcomes that would have been observed without errors.

With pair units (`none`), enter each task's d and c as D and C. With round
units (`round`), enter one D and one C, the means across all registered tasks in
that round. A critical task always contributes one difference per round.

If either arm is missing or errored, use d = −1 and c = 0 for PASS components
and d = +1 and c = 1 for BLOCK components, including a critical BLOCK.
Apply these substitutions before averaging a round. Keep the full denominator,
even if one arm of an errored pair has a known pass. The reported absolute
success totals still count that known pass.

## Exact wealths and stopping

Let δ be the main margin, f the floor, and δc the critical margin. For each
stake q in {1/4, 1/2}, start a product at 1. Multiply by the following factor
at every unit belonging to the component.

| Component | Factor | Null hypothesis |
| --- | --- | --- |
| Main PASS | 1 + q(D + δ)/(1 − δ) | Mean difference ≤ −δ |
| Main BLOCK | 1 − q(D + δ)/(1 + δ) | Mean difference ≥ −δ |
| Floor PASS | 1 + q(C − f)/f | Mean candidate pass rate ≤ f |
| Floor BLOCK | 1 − q(C − f)/(1 − f) | Mean candidate pass rate ≥ f |
| Critical BLOCK for t | 1 − q(dₜ + δc)/(1 + δc) | Task t's mean difference ≥ −δc |

The wealth is the arithmetic mean of the two **whole products**. Every factor
is at least 1 − q. Products and comparisons use exact integers or rationals.
History displays truncate wealth to six significant digits. Each crossing flag
remembers whether its component reached its threshold at any evaluated round
end, even if the displayed wealth has since fallen.

At α = 1/20, every PASS threshold is 2/α = 40. With m equal to one plus the
number of critical tasks plus one when a floor is registered, **every** BLOCK
threshold is 2m/α = 40m. Each round ends with the first applicable result.

1. **ERROR (3)** for structural failures or more cumulative errored pairs
   than the registered tolerance. Invalid inputs, failed launches and broken
   seals take precedence over statistical claims.
2. **BLOCK (1)** when any BLOCK component has crossed. Name every crossed
   claim. A floor crossing alone supports a below-floor pass rate.
3. **PASS (0)** when the main PASS and every registered floor PASS have
   crossed. They may cross on different rounds.
4. **INCONCLUSIVE (2)** at the cap if neither verdict was reached. Identify
   the outstanding PASS component(s). Before the cap, continue.

Registering extra BLOCK components raises the threshold for the main BLOCK
as well. Identical data may BLOCK under the main rule alone and PASS or finish
INCONCLUSIVE under the larger family. A critical test can veto slowly. With
one critical task, no floor and δc = 0, twelve consecutive losses yield
about 72.149 and thirteen exceed 80. A cap or an earlier PASS can end the
campaign before a veto is possible. The report lists each critical task's
observed losses. Absence of a veto gives no evidence that it avoided regression.

## Conditions and error probabilities

The conditions on registration, task stationarity, fixed pairing and ordering,
common grading, fixed protocol and error labelling are those of
[the imported-outcomes contract](STATISTICS_OUTCOMES.md). Both versions must
produce fresh answers, launch order must have no effect and no round may be
omitted or replaced. The experimental unit determines the independence condition.

- Pair mode requires joint independence across tasks and rounds. For each
  main or floor stake, the conditional expected round multiplier is the product
  of the expected task factors. Under its null their arithmetic mean is at
  most one. By AM–GM their product is at most one, even for heterogeneous tasks.
- Round mode permits arbitrary dependence within a round and requires
  independence across rounds. The conditional expected round mean equals the
  registered mean. Each factor is affine in that mean, so its conditional
  expectation under the null is at most one.
- Each critical factor uses one task from each independent round. Its
  conditional expectation under that task's null is at most one in either mode.

Thus each complete-data stake product and its equal mixture are nonnegative
supermartingales at round ends under the corresponding null. Ville's inequality
bounds the chance of ever reaching threshold h by 1/h. Conservative
substitution can only decrease a component's wealth for each possible completion
of the missing data. Its observed crossing probability obeys the same bound.

PASS asserts every PASS claim. If any such claim is false, its own crossing is
necessary for PASS, so wrong PASS has probability at most α/2. For BLOCK, the
union bound over the true component nulls gives probability at most
m × α/(2m) = α/2 of naming any false component. Both results allow arbitrary
stopping at the registered looks. For example, if both versions pass only 30%
of tasks in expectation, a floor of 80% bounds wrong PASS at 2.5% under the
conditions above. PASS itself makes no claim about unregistered tasks.

A shared cache, a provider change, or an incident persisting across rounds can
invalidate the bound in either mode. The report flags each evaluated round with
more than three times the campaign median number of errored pairs. That count
alone cannot establish dependence. Within-tolerance errors receive the
conservative scores above.

## Registration, replay and planning

At the default main margin 1/10, after u ties the main PASS wealth is
((37/36)ᵘ + (19/18)ᵘ)/2. It first reaches 40 at 79 units. With 20 tasks this
takes four rounds in pair mode and 79 rounds in round mode. With a floor, an
all-ties projection must also specify the new outcomes. The earliest possible
all-ties PASS uses ties where both arms pass.

The default round cap is the larger of ceil(400/N) and the number of whole
rounds sufficient for the main all-ties crossing at the registered margin.
There are N units per round in pair mode and one in round mode. Registration
retains the 100000-pair limit and the default error tolerance ceil(NK/100) for
cap K. Feasibility and the printed earliest verdicts use the selected unit.
The extrema in a plan describe attainable outcome patterns, not probabilities.

Each evaluated prefix produces a sealed `arci-change-decision/2` with input
hashes, normalized outcome digests, evaluated history, per-task counts and the
predecessor seal when supplied. Replaying `arci verdict RULE --baseline FILE...
--candidate FILE...` on the scored snapshots uses the rule's schema and
recomputes each complete look through the first stop. With `--previous`,
the supplied predecessor must have a valid seal and agree with the recomputed
rule, prefix outcomes, history and task counts. Seals check integrity. They
cannot establish the truth of a recorded outcome or prove independence.
Extreme-size run time, wealth formatting and full-prefix replay at the largest
allowed denominators require a separate release check (record 0025 item 10).

In scenario mode, `arci plan change --cluster round` or `--floor F` estimates
verdict probabilities by seeded Monte Carlo. The default is 20000 campaigns
(seed 25). Use `--simulations` and `--seed` to specify the count and seed. The
plan admits at most 200 million simulated task pairs across scenarios. It
draws a joint old/new outcome for each task and round independently. Within a
pair, arms are independent by default, or the supplied agreement fixes the joint
law. A simulated campaign uses the same round-end tests and stopping order as
an observed campaign. Multiple listed caps can read the same simulated paths.
The projection describes an independent, error-free scenario even when the
registered round test would allow a shared shock.

Each estimated probability includes a 95% Wilson interval. A target is met if
the lower endpoint reaches it, missed if the upper endpoint is below it, and
undetermined if the interval straddles it. An undetermined smaller cap prevents
naming a smallest meeting cap. Expected launches include discovery and two
launches per evaluated round. Pilot projection for a v2 rule and projections
with critical tasks are refused.
