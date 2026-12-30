# Statements and hypotheses

No additional statistical hypothesis. The frame alone takes two local bet bounds. The plan and campaign data below describe the inputs of the rule.

## Files and units

- [Arci/Rule.lean](Arci/Rule.lean) defines the executable frame. `P` is 2^48 and `S` is 2^14. The margin is a Lean `Rat`, so every rational number strictly between 0 and 1 is available without a denominator bound. The two offsets take floor after applying the sign.
- Each case index belongs to `Fin n`. Each order is a Boolean, true for old first. A true pair is (old grade, new grade), with true for pass. `Round` carries the order, all true pairs and a Boolean mask of lost pairs. `observed` replaces each lost pair by `none`. `seen` gives that pair sign loss on either side. The chooser sees the original two grades for a non-lost tie.
- [Arci/Law.lean](Arci/Law.lean) is copied from the earlier proof. [Arci/Model.lean](Arci/Model.lean) defines the conditions. [Arci/Balance.lean](Arci/Balance.lean), [Arci/Stopping.lean](Arci/Stopping.lean) and [Arci/Known.lean](Arci/Known.lean) prove the frame. [Arci/Trace.lean](Arci/Trace.lean) proves the correspondence of the single-pass trace with replay.

## Formula index

These are all definitions in namespace `Arci`. The executable and the proofs use `menu` in [Arci/Bets.lean](Arci/Bets.lean). Its two fields dispatch on `Bet.count`, `Bet.forecast` or `Bet.slack`. All three checks recompute their inputs from the plan, the side and the bet.

| Page | Where to read |
| --- | --- |
| Signs, observed pairs, two signed offsets | [Rule](Arci/Rule.lean), `grade`, `observed`, `seen`, `offset`. [Draw](Arci/Draw.lean), `order_mean` and `cancellation`. |
| Mix, cash, new balance, cumulative limit and verdicts | [Rule](Arci/Rule.lean), `checked`, `ready`, `mix`, `reserve`, `grow`, `settle` and `judge`. `advance` supplies only `st.history` to `choose`. |
| Rational floor, ceiling, powers and units | [Money](Arci/Money.lean), [Forecast](Arci/Forecast.lean) and the cast theorems in [Rounding](Arci/Rounding.lean). |
| R, h, h′ | [Bounds](Arci/Bounds.lean), `R`, `h` and `slope`. The input of h is signed steps x. The slope takes k and evaluates at −k/S. `binQ` uses exact binomial weights. |
| LOW, HIGH and the largest qualifying indices | [Bounds](Arci/Bounds.lean), `bound`, `straight`, `bracket`, `cut` and `splitIndex`. `bisect` treats the lower endpoint as qualifying and the upper endpoint as excluded. `bracket` sets j = i + 1. |
| Count inputs, W, raw return, cap, ten updates | [Offer](Arci/Offer.lean), `CountBet.legal`, `o`, `size`, `adjust`, `shift`, `center`, `bounds`, `raw`, `offered`, `offer` and `search`. Here `center` is −r′ − g and `bounds` accepts the displacement z. |
| Required ties, protection and signed payment | [Offer](Arci/Offer.lean), `marked`, `protection`, `protect` and `CountBet.pay`. The other order's protection is used for the cap. `protect_floor` in [Protection](Arci/Protection.lean) proves the signed division, including a negative displacement. |
| List and total targets, gap, price constraints, tie bonus and payment | [Forecast](Arci/Forecast.lean), `Forecast.target`, `gap`, `listCurve`, `ceiling`, `OrderBet.legal`, `listPay`, `totalPay` and `OrderBet.pay`. |
| Slack checks, v, x₀, u, misses and payment | [Slack](Arci/Slack.lean), `SlackBet.legal`, `allowance`, `slackCeiling`, `slackPrice`, `misses` and `SlackBet.pay`. |
| Whole campaign and observed prefix | [Rule](Arci/Rule.lean), `run`, `stream`, `replay` and [Trace](Arci/Trace.lean), `trace_exact` and `trace_run`. |

Case zero is the first index of `Fin n`. In the two-order functions, `true` is + and `false` is −. Multiplication precedes division in the mix, reserve and growth steps, with a separate floor at each step. A lost true win, loss or tie is reported as a loss on **both** sides. Nothing in the theorem restricts how these replacements are selected.

### Exact integer arithmetic

[Signed](Arci/Signed.lean) contains additional identities for comparing the executable directly with the printed arithmetic.

- `offset_exact`, `mix_floor`, `reserve_floor` and `grow_floor` identify the two signed offsets and the three money divisions with mathematical floors. `div_floor` works for every positive natural denominator.
- `ceiling_total_signed` shows that both subtractions in the total-forecast ceiling can be read as signed. The second term is always nonnegative, so a negative first term has no effect on the maximum.
- `step_signed` and `search_signed` give exactly the page's stopping test for the signed step. A negative or zero step leaves z unchanged. `cap_signed` handles the signed subtraction in the reflected cap. Its other candidate is nonnegative.
- `protect_floor` uses integer division by a positive number. The signed displacement from P/4 is rounded toward negative infinity, also for a zero offer.

These identities are checked by the kernel along with the proof. They impose no assumptions on the campaign.

## Model and inputs

| Lean parameter or proposition | Meaning and source |
| --- | --- |
| `n`, `p : Plan`, `p.Valid n` | C5 and the domain of the rule. Fixed cases, round cap and fraction. 1 ≤ n, 6 ≤ p.k ≤ 40 and 0 < p.m < 1. The abstract frame works even without these bounds, provided its two local bounds hold. |
| `choose : Strategy n B` | C5 and the check. An arbitrary function of the full chronological list of earlier reports and the side. It may return keep or signed cash and share and one or two bets. It need not return a legal choice. |
| `Ω`, `[Fintype Ω]`, `Q : Law Ω`, `R : Ω → Path n p.k` | Finite campaign model for C1–C5. The weights are arbitrary nonnegative reals summing to one. The path contains a whole round at each registered index. The order, pairs and loss mask can all depend on the sample point. |
| `A : Fin p.k → Type`, `[∀ t, DecidableEq (A t)]`, `H : ∀ t, Ω → A t` | C1–C4 pre-draw information. Labels may have different types in different rounds. Decidable equality permits writing the mass of a fibre, and can always be supplied by classical logic. Only the image of each H is finite. |
| `Draws.knows` | C1, C2 and the check. Equal H at two positive-weight points implies equal orders and reports at every earlier index. H may contain more, including hidden states and unreported grades. No nesting requirement. |
| `Draws.fair` | C1. Conditional on each H of positive probability, each order has probability 1/2. |
| `inOrder` | C2 by construction. Condition the law given H again on the specified order. The two marginals on true pairs give the two laws. There is no independent sampling assumption between orders. |
| `Draws.within` | C3. In each such conditional order law, the joint mass of each vector of true pairs is the product of all its single-pair masses. No independence of the grades within a pair or of the loss indicators is required. |
| `conditionalLoss` | C4. Each order contributes the sum of expectations of new minus old, divided by n. Negate their sum and divide by two. PASS uses only loss ≥ m in every positive-probability fibre. BLOCK uses only loss ≤ m. Equality implies both. |

`Draws Q R H` bundles exactly the three fields listed above. All expectations in the local bounds include arbitrarily chosen losses. The comparison assumes no connection between a deterministic order generator and a fair coin.

## Requested theorems

[Arci/RandomOrder.lean](Arci/RandomOrder.lean) proves the following statements in the namespace `Arci`. [Arci/Example.lean](Arci/Example.lean) gives the concrete witness. There are no unproved local bounds or extra statistical assumptions in the final results.

| Theorem | All inputs and hypotheses | Conclusion |
| --- | --- | --- |
| `random_order` | n, p, Ω, finite enumeration, p.Valid n, A and its equality test, choose, Q, R, H and `h : Draws Q R H` as in the model table. Here `B = Bet n` and the menu is fixed to `menu n`. Each implication separately assumes its indicated half of C4. | PASS probability ≤ 1/40 under loss ≥ m. BLOCK probability ≤ 1/40 under loss ≤ m. |
| `at_margin` | Same common hypotheses and inputs, with C4 equality at each positive-mass H value. | Probability of the union of PASS and BLOCK ≤ 1/20. |
| `not_before_round_six` | n ≥ 1 from the case domain and any fixed plan and chooser as in C5, any stream of observed rounds, any prefix length t. The premise states that the replay verdict is PASS or BLOCK. No law, draw hypotheses, margin bounds or round-cap bounds are needed. | Recorded decision round ≥ 6 and t ≥ 6. `run_not_before_round_six` specializes it to complete paths. |
| `not_empty` | None. All data are given in `Arci.Witness`. | The plan is valid and the strategy passes both sides' checks on every history. C1–C5 hold at the margin. The BLOCK probability is exactly 1/64 and positive. |

All verdict probabilities refer to the rule's actual verdict on `run`. ERROR and INCONCLUSIVE are excluded from both decision events. `local_bounds` proves the frame's two bet hypotheses from `p.Valid n`. The choice of bet can change at each history and can freely mix kinds. No part of the proof assumes that an external bet chooser has been checked or that future choices will be valid.

## Frame theorems

- `Arci.frame` takes `Bounded M p.m` and `FairMenu M p.m`. For every legal bet in menu M, the first says its natural-number payment is at most 2P. The second bounds the expectation of that exact payment on the report by P for a single finite round under the appropriate C1–C4 conditions. Given these two propositions, the chooser, and `Draws`, it proves both C4 implications with probability bound 1/40.
- `Arci.frame_at_margin` uses the same hypotheses and exact equality in C4. It bounds the probability of the union of PASS and BLOCK by 1/20.
- `Arci.frame_not_before_round_six` uses only `Bounded` and the fact that the specified side received its verdict in the replay. It proves the recorded stopping round and the tested prefix length are both at least six. This is deterministic for any stream of reports.
- `strategy_input` identifies the strategy input whenever the rule remains live. `check_bet`, `bad_choice`, `errorLimit_ceil`, `error_first`, `block_next`, `pass_last`, `settle_locked` and `run_terminal` record the checks, priorities, freezing and termination. A valid round updates both balances before the cumulative lost-pair verdict. A failed check leaves both unchanged.

## Campaigns with no draws after stopping

[Arci/WhileOpen.lean](Arci/WhileOpen.lean) also handles records that end at the decision or ERROR. In a length-K path the unused suffix can be filled arbitrarily. The following version gives the guarantee separately for each side.

`Arci.random_order_while_open` has the same n, plan validity, chooser, law, paths, label types, equality tests and H as `random_order`. It takes a side s. In place of `Draws` and the corresponding half of C4 it takes `WhileOpen p (menu n) choose s Q R H`. For each t and each label x of positive mass, this asks the following only if there is at least one positive-weight point w with that label at which play is live immediately before t.

1. Every positive-weight point with this label has the same saved earlier history as w. This is the information requirement of C1–C2 and the bet check. `history_prefix` and `live_history` show this fixes the entire live state. A refused choice consumes no observation, and cannot make a stopped history look like a live one at the same index.
2. On the law conditional on that label, the order is fair (C1). Given each order (C2), the true pairs are jointly independent (C3). The conditional loss obeys the half of C4 for side s. Neither a nested sequence of labels nor any restriction on hidden pairs is needed.

Thus a label with only stopped points on the support requires no hypothesis at all. The conclusion is a probability at most 1/40 for the verdict of s. `Draws.while_open` proves the hypotheses of the requested theorem suffice. The proof of `random_order` uses that implication internally. `WhileOpen` is never an extra premise of `random_order`.

The `stopped` check in [exact.py](exact.py) uses seven planned rounds and 127 paths of unequal masses. The seventh order is deterministic after the six-round BLOCK and fair on every live prefix. It verifies the conditional balances and the exact 1/64 event probability.

## Concrete bets and the forecast theorem

[Arci/Bets.lean](Arci/Bets.lean) combines the bet types into `Bet n` and `menu n`. The menu definitions use signed integer fields for quantities that the legality test can reject. Sets are Boolean masks on the n actual indices, so an out-of-range member is unrepresentable. The executable checks the range of masks while parsing. An invalid choice within the model is a possible value of `Strategy`. Neither an offset, a precomputed limit nor a proposed payment can be supplied in place of a bet.

`Arci.random_order_forecasts` in [Arci/ForecastProof.lean](Arci/ForecastProof.lean) has the domain and model in the table above with the choice type specialized to `OrderBet n`. Both forecasts can independently be a list or a total. The proof derives the signed sum constraint in [Arci/Draw.lean](Arci/Draw.lean) and both local bounds. The variable `Trial` in intermediate inequalities is constructed by `orderTrial` from the actual law. Its factorization field is a consequence of C3. The endpoint bounds imply the desired inequality by linear interpolation. This includes the tie bonus and both floors.

`Arci.not_empty` in [Arci/Example.lean](Arci/Example.lean) has no hypotheses. It proves validity, legality on every history, the common conditions, equality of loss and margin in every positive fibre, and a strictly positive probability of a wrong BLOCK, exactly 1/64. It uses the full menu. The sample points are the 64 six-coin functions, with equal weight. H is the earlier coins. The only case has true grades (1,0) in order + and (1,1) in order −. Nothing is lost. PASS keeps its balance and BLOCK chooses the stated two-list forecast with prices 2P and 0.

## Both sides can cross in the same round

The contract says that both sides can cross in the same round. This happens even under C1–C5 at the margin, already with N = 1 and K = 6. This makes the priority of BLOCK relevant. It does not contradict the error limit.

Take m = 1/4 and two independent fair bits per round. The first bit is the order. Old first gives the pair (1, 1). New first gives (1, 1) or (1, 0) according to the second bit. Lose nothing. Give H both bits of each earlier round, even when a bit did not affect a result. Conditional on every such history, the two expected differences are 0 and −1/2 and the loss is 1/4. C3 holds with just one case.

Both sides take the same kind 2 bet with no cash and no split. In order + both U and F are empty and the price is 2P. In order −, U contains the case, F is empty and the price is zero. The targets are 0 and 1. The two gaps are 3S/2 on PASS and S/2 on BLOCK. The own-order + ceilings are 0 and P/2 respectively, so both price inequalities hold. The bet pays 2P on the certain tie in order + and zero in order −.

Thus both accounts double together or both go to zero. With all six orders +, each reaches 64P for the first time above the threshold and the verdict is BLOCK. Otherwise both end at zero and the verdict is INCONCLUSIVE. The chance of simultaneous crossing is 1/64.

[Arci/Double.lean](Arci/Double.lean) proves this under the full law. `Double.simultaneous` has no hypotheses. `Double.final_reading` gives the round, both balances and the verdict on every path. [compare.py](compare.py) also checks all 4,096 points against ARCI's payment, balance and verdict code with this fixed choice.

## Count bets with every case counted

`Arci.random_order_everyCase` in [Arci/EveryCase.lean](Arci/EveryCase.lean) has the same plan, law, data and hypotheses as the forecast theorem and an arbitrary `Strategy n (CountBet n)`. This intermediate rule adds two checks to the ordinary count legality test, requiring no required-win field and zero omitted cases. It derives `everyCase_bounded` and `everyCase_fair`, including all rounding and lost reports. Illegal choices are still part of the statement.

- [Arci/Bounds.lean](Arci/Bounds.lean) and [Arci/Offer.lean](Arci/Offer.lean) are the executable formulas for kind 1. The proof starts with `cast_binQ`, `payoff_nat`, `cast_h` and `cast_slope`, which link the executable arithmetic to real functions. [Arci/Cell.lean](Arci/Cell.lean) derives the signed payoff inequalities by the fair-sign recurrence. Its adjacent differences give the two convex rows in [Arci/Rows.lean](Arci/Rows.lean). [Arci/Second.lean](Arci/Second.lean) separately proves the exact formula (4) in `losses_second_exact` and the conditional calculation in `quarter_bracket`.
- [Arci/Equalize.lean](Arci/Equalize.lean) replaces one chance below the average and one above by the average and the remainder. A finite induction proves the equal-chances inequality. [Arci/Walk.lean](Arci/Walk.lean) combines opposite signed means. [Arci/CountMean.lean](Arci/CountMean.lean) derives the resulting expectation bound from C3 by splitting on one measured sign at a time. The outside weight can be any product of nonnegative functions which equal one on counted sites.
- [Arci/Curve.lean](Arci/Curve.lean) proves supporting inequalities on the full real line. [Arci/Grid.lean](Arci/Grid.lean) maintains the search inequality for every fuel value. [Arci/Split.lean](Arci/Split.lean) proves existence of two nondecreasing affine prices above the offers whose values at the two bounds sum to at most 2P. The zero sum of the lower baselines has its own constant prices P. [Arci/Scale.lean](Arci/Scale.lean) checks the scaled join inequality, a one-case example, and the exact zero-baseline regression. These are supplementary results. [Arci/CountPrice.lean](Arci/CountPrice.lean) applies the prices to the true payoff and bounds the actual rounded return on any permitted report. This uses no monotonicity of the rounded offer.

## Omitted cases

`Arci.random_order_plainCounts` in [Arci/Plain.lean](Arci/Plain.lean) admits any counted set, including an empty one. It requires no required-win field as a check in this intermediate menu. The two local results are `plainCounts_bounded` and `plainCounts_fair`. Only the input types, plan domain and C1–C5 in the table above are needed. The following proofs already handle both depths.

- [Arci/Omission.lean](Arci/Omission.lean) defines the watched set as all uncounted sites at depth 1 or W of the given order at depth 2. Its size is o. The sum of thresholds is d o minus the number omitted. At a watched site, d times expected credit is at most one plus the mean sign. This is equality at depth 2. Free sites use only the lower bound −1 on the mean. The product inequality and `Trial.count_bound` give `CountBet.weighted_count`, using the actual padded size including when o is zero.
- [Arci/Ratio.lean](Arci/Ratio.lean) proves the slope-ratio inequality by cross products. First a recursion in the two boundary coordinates gives it for rows of R. Then averaging with two ordered chances preserves a cross inequality for every gap of indices. This proves the ratio comparison up to zero, without dividing by possibly zero row entries.
- The auxiliary proof bound in [Arci/Envelope.lean](Arci/Envelope.lean) uses the larger of h and the supremum over all translated, discounted copies of h extended along its tangent at zero. The copy with shortfall u at argument y has value `extCurve (y+u) * ((D₀-u)/D₀)^o`, with D₀ = d o and 0 ≤ u ≤ D₀. [Arci/Hull.lean](Arci/Hull.lean) proves supporting lines exist from the supremum of the left secant slopes. [Arci/Bump.lean](Arci/Bump.lean) compares two shortfalls by splitting the change into o equal increments. Each supporting line handles one factor in the power. [Arci/Extension.lean](Arci/Extension.lean) controls both depths to the right of zero. The proof can therefore reduce the shortfall until the counted mean reaches zero or the shortfall runs out.
- [Arci/Peak.lean](Arci/Peak.lean) bounds the supremum by factor endpoints, allowing vanishing on the left. [Arci/Straight.lean](Arci/Straight.lean) evaluates the linear case. [Arci/Cut.lean](Arci/Cut.lean), [Arci/Index.lean](Arci/Index.lean) and [Arci/GridSpec.lean](Arci/GridSpec.lean) prove that the two halving computations find the largest qualifying indices. `cut_largest` and `split_largest` include the fallback endpoints. `straight_integer` shows exactness of the high branch of line 2. [Arci/Enclose.lean](Arci/Enclose.lean) proves `Omitted.grid`, using both floors and both ceilings in line 4. The auxiliary supremum has no role in the executable.

## Required wins

`Arci.random_order_counts` in [Arci/CountProof.lean](Arci/CountProof.lean) permits every legal kind 1 bet, including an empty required-win set in either order and overlapping sets. It uses the plan, law, data and C1–C5 from the table, with the chooser ranging over all count bets. The two local results are `counts_bounded` and `counts_fair`.

[Arci/Protection.lean](Arci/Protection.lean) proves exact signed floor equality for the adjustment about P/4. [Arci/Marked.lean](Arci/Marked.lean) multiplies the ordinary credit by an extra 1/2 and the factor 2/3 on a marked tie. At a marked site the product of all three weights equals `credit - (1 - tilt)`. This identity gives the weighted expectation inequality using independence of true pairs. [Arci/MarkedPay.lean](Arci/MarkedPay.lean) treats the two possibilities for a report. If all required pairs avoid loss, the reported and true required ties agree. Otherwise the offer is zero and the reported number of marked ties is at most the true one. The return is bounded by the same true-result expression in both cases. The last step averages the affine price and cap against the common weight and uses the four endpoint inequalities for the two mixtures.

## Forecasts with misses

[Arci/Slack.lean](Arci/Slack.lean) implements kind 3. In [Arci/Decay.lean](Arci/Decay.lean) the gap is proved strictly below 4N in case units, so the base at L/4 is strictly positive. `allowance_largest` states for every natural v that it is at most the computed allowance if and only if the page's inequality holds. The computation uses the integer log base 2 of the floored reciprocal. Supporting lines of the positive-part power bound the two middle arguments by the two endpoints.

[Arci/Misses.lean](Arci/Misses.lean) proves the miss count is the sum of the positive shortfalls, a lost pair cannot decrease it, and independence implies the product bound. [Arci/SlackProof.lean](Arci/SlackProof.lean) combines the price and power bounds in the two orders with the exact ceiling and both floors. The two local results are `slack_bounded` and `slack_fair`.
