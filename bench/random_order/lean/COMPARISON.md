# Reproducing the program comparison

Run `./check.sh` in `bench/random_order/lean`. It builds the executable, checks the proofs and runs the comparisons. To repeat just the comparison after building, use the repository root and a Python with the project's dependencies.

```sh
PYTHONPATH=src:. python3 -m bench.random_order.lean.compare
```

The checker passes only inputs to Lean. It builds expected answers anew from this checkout of ARCI and from the separate page examples. A mismatch prints the offending input, expected answer and Lean response and exits unsuccessfully. The optional `--save FILE` writes the counts and a SHA-256 fingerprint for each group. The fingerprint covers successive pairs of request and verified response lines, including their final newlines, in generation order. `check.sh` compares this new record with `reference.json` after the comparisons. No expected output is loaded from that file by `compare.py`.

## Direct bets

`samples.py` supplies 100 groups of 12 bets for each N from 1 through 30, plus the one-case zero-baseline regression. Seed `0xc012026` controls the shapes, signs, masks, limits, margins and grades. The legal and illegal columns count each generated bet once. Every instance is evaluated four ways. Each of the two orders has a fully observed row and a copy with at least one pair hidden. The two true grades stay the same across this change. Python uses `random_order_offers.check` and `pay` with no cash and no split. Lean computes the offset from the margin and the side, checks the bet, and returns an exact integer for a legal bet. An illegal bet has no payment.

The tests include empty and full counted sets, different padding sizes, overlapping required sets, one-sided required ties, both forecast forms in both orders, and slack lists. The generator tests the price frontier and one unit beyond it. It also generates invalid signed boundaries, insufficient separation, conflicting masks, invalid total parameters, negative payments and nonpositive gaps. Set members always come from the plan. The one-case regression uses m = 16383/16384 and the two boundaries (48, 1) and (49, 2). A visible tie in order + pays P.

## Adversarial lost pairs in small laws

`small_laws` uses seed `0xc012027`. It takes one legal bet per family, N from 1 to 3, both sides and m in {1/4, 1/3}. The seven families split kind 1 by presence of required wins and kind 2 by the two list or total choices. For each of these 84 bet instances it tests both orders, every vector of true differences from {−1, 0, 1} and every mask of hidden pairs. It uses (1, 1) for a tie. All 14,448 requests compare the integer return against ARCI. They are independent of the direct and campaign counts.

For each true vector in each order, keep the largest actual return over the masks. That permits the hiding rule to see everything in the round. A law of one site's difference with probabilities in halves is represented by two equally likely values, which can coincide. There are six such laws. For each order form all 6^N products. For every product law, sum its worst returns over the 2^N equally likely outcomes, with repetitions. For each value of the expected total difference retain the largest such sum and the number of laws. This grouping is exact because C4 depends on the two means alone.

Finally take a fair coin and every combination of two means satisfying the relevant half of C4. Add the two worst sums and divide by 2·2^N·P. The resulting mean relative to the stake must be at most 1. The largest was exactly 1. There were 718,473 eligible combinations of bet and two product laws, including 93,282 at equality. The Lean theorem applies to arbitrary real weights and arbitrary N.

## Campaigns

Seed `0xc052026` generates a fresh 256-bit order seed for each plan and supplies grades and losses. All 1,050 pairs of N and K occur, with 40 campaigns per N. The margin is increased when necessary for the separate, order-independent `check_plan` preflight. No campaign is rejected on the basis of its order or verdict.

`Recorded` inherits ARCI's `Play`. Its only change to the play of a round is to record the result of each call to the original `_stake` and return it unchanged. The actual `RandomOrderState.advance` and `Play.advance` choose, check, pay and determine the verdict. Both choices are taken before the current report is read. Lean receives both choices and the same ordered observations. Its fixed path strategy indexes the pair of choices by the length of the earlier history. The history can only reach an index while the campaign is live. The theorem `trace_exact` gives the output at every prefix in terms of `replay` and `trace_run` identifies the final state with `run`.

Each individual bet chosen by ARCI is additionally submitted as a standalone bet in the actual order and report, including each component of a split. This checks its legality and payment separately before rounding can hide a discrepancy in a cash reserve, split or balance. The count-payment coverage counts each component only once.

The programs compare the two integers in `play.wealth`, the cumulative loss count, the played round number and the verdict. On pre-final live looks, ARCI's INCONCLUSIVE means play continues and is printed as RUNNING. After a stop, ARCI still numbers the supplied looks. Its `play.round` stays frozen, as do both balances and the verdict. The unused choices on these rows are both keep. `encode_choice` refuses a supplied zero-share second bet. None occurred in the generated campaigns.

## Simultaneous crossing

The `simultaneous` check is separate from the 1,200 campaigns with ARCI's own choices. It uses the law in [Double.lean](Arci/Double.lean) and enumerates all 4,096 equally likely pairs of six-bit sequences. For each of the 1,365 earlier histories of both bits, it checks the order and result probabilities as fractions. A local subclass of `Play` supplies the constant legal forecast to both sides. ARCI's `Play.advance` updates the integer balances and `_reached` supplies the final verdict. Every prefix balance is also checked against doubling or going to zero. Both accounts cross together in 64 paths. The extra tests do not affect the generated campaign or coverage totals.

## Coverage of LOW and HIGH

After the primary comparisons, a separate diagnostic pass replays the count payments. It uses the body of ARCI's `offer` without its outer memoization and records calls to the original `bound`, returning each pair of endpoints unchanged. The replay verifies each payment again. This counts one visit per logical call in a payment even for a repeated input. It excludes computations used only to choose a bet, the preflight, the separate small-law tests and the hand examples.

Lean receives the padded n, the boundary, depth, o and signed argument of every distinct query. Python supplies the expected LOW and HIGH locally. The branch number is checked independently. For −n < x/S < 0 it uses exact rational binomial sums for h and h′ and the sign test at x itself. The monotonicity and endpoint convention needed for this test are proved in `Arci/Cut.lean` and `Arci/GridSpec.lean`. Line 0 means o = 0. Lines 2a and 2b distinguish w ≥ d S and w < d S. The two subcases use the same line tag 2. The numbers of updates in `reference.json` count actual positive steps, up to ten. A call performing the cap calculation has two initial bound queries, one per positive step and one final query in the opposite order.

## Line protocol

The executable `.lake/build/bin/arci_rule` reads one space-separated request per line. All integer tokens are decimal. Masks are nonnegative with case zero in the low bit. A row is an old-first bit (1 for order +, 0 for −) followed by a separate string of N digits, with the first case on the left. Each digit is `2 old + new + 4 lost` with the three fields equal to 0 or 1. The lost bit hides both grades.

| Request | Output |
| --- | --- |
| `B N K numerator denominator passBit bet row` | `ILLEGAL` or `OK payment`. A PASS bet has passBit 1. |
| `C N K numerator denominator` and K triples `passChoice blockChoice row` | K readings, separated by a vertical bar. Each is `playedRound lost passBalance blockBalance verdict`. |
| `G n A B d o x` | `LOW HIGH line` with n already padded. |

| Input | Tokens |
| --- | --- |
| Count without required wins | `A C A+ B+ A- B-` |
| Count with required wins | `W C W+ W- A+ B+ A- B-` |
| Forecast | `F pred+ pred-`, each prediction `L U F u` or `T H b u` |
| Slack | `S U+ F+ U- F-` |
| Choice | `K` for keep, `1 cash share bet`, or `2 cash share bet bet` |

For example, the following tests the zero-baseline tie.

```sh
echo 'B 1 6 16383 16384 1 A 1 48 1 49 2 1 3' | .lake/build/bin/arci_rule
```

It returns `OK 281474976710656`. A malformed wire message, such as a mask with a bit beyond N, is a parser error. Invalid choices within the page's input types reach the rule and are covered by its ERROR logic. `page_tests` checks this separately on 23 paths, including the stricter second-bet rule, simultaneous crossings, one lost pair at the cutoff and two lost pairs exceeding the cutoff, and an exact 40P crossing. The 64 witness paths are also separate from the generated campaigns. The supplemental checks in `paper_examples` compare the three values of R involved in the step 3 wording and submit both orders of the step 5 example to Lean.

