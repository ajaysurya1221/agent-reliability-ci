# The contract and its Lean version, side by side

The contract is [docs/STATISTICS_RANDOM_CASES.md](../../../docs/STATISTICS_RANDOM_CASES.md). This page says
where each formula of it is in Lean, and where the two are different. All names are in the namespace
`Cases`. The numbers of the pairs start at 0 in Lean, so `t` stands for pair `t + 1` of the contract.

A computer can check a proof. It cannot check that a definition means what the contract says. So these are
the files to read, about 600 lines in all:

- [Rule.lean](Cases/Rule.lean): the payment and the verdict, in whole numbers.
- [Law.lean](Cases/Law.lean): chances and means.
- [Model.lean](Cases/Model.lean): the conditions, the loss and the wrong verdicts.
- [Limit.lean](Cases/Limit.lean), [Example.lean](Cases/Example.lean) and
  [Changing.lean](Cases/Changing.lean): the theorems.

## The rule

| Contract | Lean |
| --- | --- |
| `N` cases | the number `n` in `Rule n`, `Report n` and `World n` |
| margin `m` with `0 < m < 1` | `Rule.margin`, any fraction, with `margin_pos` and `margin_lt` in `Rule.Valid` |
| at most `T` pairs | `Rule.most` |
| `s`, 1 for PASS and -1 for BLOCK | `Side.sign` |
| `x`, new minus old | `diff`, and `counted` with lost pairs |
| stakes from 1 to 9,999,999, the same for the whole campaign | `Rule.stake`, which does not get the number of the pair, and `Rule.Valid.stakes` |
| weights 91, 7 and 2 | `Rule.weight`, any whole numbers with a sum above 0 |
| `S`, `U` | `S`, `U` |
| `D`, for PASS and BLOCK | `price` |
| tickets `r(i)` and `c(h, i)`, each at least 1 | `Tickets`, with `draw_pos` and `cash_pos` |
| `R`, `C(h)` | `total` of these tickets, formed in `Rule.pay` |
| `X = 1 + s x`, and 0 for a lost pair | `gain` |
| `kept`, `won` | `kept`, `won` |
| `V(h) = min(2^30 U, floor(V(h) (kept + won) / U))` | `newBalance` |
| one pair, on all accounts | `Rule.pay` |
| ARCI looks at the end of each group | `Rule.groupEnds`. The last pair always ends a group |
| wealth of at least 40, compared without a division | `Rule.reached` |
| ERROR for lost pairs | `firstLost`, `threeLost` and `Rule.allowed`, all in `Rule.broken` |
| ERROR or a wait for an outage | `Rule.outage`, with the three answers `none`, `suspected` and `sure` |
| the order of the verdicts | `Rule.judge` |
| the campaign, pair after pair | `start`, `play` and `run` |

## The model

| Contract | Lean |
| --- | --- |
| step 1: ARCI fixes the tickets from earlier results | `Rule.tickets`, any function of the list of earlier pairs |
| step 2: nature fixes `2N` laws | the laws of the results of pair `t`, given the label `known t`, the case and the order. They may be any laws |
| the laws may depend on everything before and on hidden chance | the label `World.known` may hold anything, and the law of the whole campaign, `World.law`, may be any law |
| pairs at the same time: a law may depend on pairs with a lower number, but not with a higher one | the pairs come one after the other, in the order of their numbers |
| step 3: the case with the chances `p`, and a fair coin | `World.Fits.drawn`: given the label, each case with each order has the chance `r(i)/R * 1/2` |
| nothing is forgotten | `World.Fits.remembers`: the label tells all earlier labels and pairs |
| the loss `l(t)` | `World.loss`, from the `2N` means `World.meanChange` |
| a lost pair counts against the verdict | `counted s none`, so `loss .pass` and `loss .block` are two numbers |
| the mean loss after `t` pairs | `World.meanLoss` |
| a wrong verdict | `Side.WrongAt`, `World.WrongWithin` and `World.Wrong` |

`World.Always` asks for the two conditions in `World.Fits` for all pairs up to `T`. `World.WhilePlayed` asks
for them only for the pairs before a verdict.

The contract also has five conditions in plain words. This is where they are:

| Condition | Lean |
| --- | --- |
| 1. The question is fixed before the first pair | `rule` is one argument of the theorems. It is the same for every course |
| 2. Nobody picks the draw | `World.Fits.drawn` |
| 3. Nothing reacts to the draw | No condition. It is in the meaning of the loss, see [Where the two differ](#where-the-two-differ) |
| 4. Every run counts | `play` pays every pair up to the verdict, and `World.meanLoss` adds up the losses of the same pairs. Lean cannot see if a real run was repeated or left out |
| 5. Pairs that run at the same time do not influence each other | The pairs come one after the other. The label of a pair holds all pairs with a lower number, and its draw is still fair given the label. A pair may depend on those with a lower number |

## The theorems

`valid` is `Rule.Valid`: the margin lies between 0 and 1, the stakes are allowed, and each side has a
weight above 0. Nothing else is asked of the rule, except that each number of tickets is at least 1. That is
a part of the type `Tickets`.

| Theorem | What it needs | What it says |
| --- | --- | --- |
| `random_cases` | `valid`, `Always` | A wrong PASS and a wrong BLOCK each have a chance of at most 1/40, and both together at most 1/20 |
| `random_cases_while_played` | `valid`, `WhilePlayed` | The same |
| `cut_off` | `valid`, `WhilePlayed`, any number of pairs `stop` up to `T`, which may depend on everything | The chance that the campaign got a wrong verdict of one side within `stop` pairs is at most 1/40 |
| `every_pair` | `valid`, `WhilePlayed`, each pair that is played has a loss on the wrong side | This side gets its verdict with a chance of at most 1/40 |
| `steady` | `valid`, `WhilePlayed`, each loss is the same number `l` for both sides. So no pair can get lost here | PASS has at most 1/40 if `l` is the margin or more. BLOCK has at most 1/40 if `l` is the margin or less. If pairs can get lost, `every_pair` is the theorem for each side |
| `Example.not_empty` | nothing | 2 cases, at most 3 pairs, a margin of 1/2. The conditions hold, each loss is 1/2, and a wrong PASS has a chance of exactly 1/64 |
| `Example.uneven` | nothing | 2 cases, at most 4 pairs, a margin of 3/8. The losses are 1/2, 1/4, 1/2, 1/4, and a wrong PASS has a chance of exactly 3/256 |
| `Changing.balance_rises` | nothing | With the two stakes of the contract, the mean loss is the margin, and the mean balance goes up to 979/900 of its start. The rounding takes less than 10 of the 2^56 units |
| `Changing.wrong_for_sure` | nothing | 12 pairs with a margin of 1/2 and with stakes that take turns between 1 and 9,999,999. The mean loss is the margin, and the balance ends above 40 times its start for sure |
| `Changing.same_payment` | nothing | The payment in these two is the one of the rule for one case |

## Where Lean allows more

- Any number of accounts on each side, not only three. A weight may be 0 if another one is not. ARCI
  refuses a weight of 0.
- New tickets for each pair, which may use the pairs before it in the same group. ARCI keeps its tickets
  for a whole group.
- Groups of any length, and any search for outages. The formula from [Outages](../../../docs/STATISTICS_RANDOM_CASES.md#outages)
  is not in Lean. Lean only knows that the search follows from what the rule has seen.
- A first group of several pairs. If its first pair is lost, the ERROR comes at the end of this group.
  In ARCI the first group is always one pair.
- A plan with 0 pairs. It never gets a verdict.

## Where Lean allows less

- A campaign has only finitely many possible courses. Their chances may be any real numbers.
- A margin has to be a fraction. ARCI reads only fractions.

## Where the two differ

- **Nothing reacts to the draw.** The contract says that nature fixes the laws before the draw. In Lean
  this is no condition. It is in the meaning of the loss: the `2N` means are taken given the label, the
  case and the order. If a run reacts to being drawn, the theorem still holds. But then its loss is about
  runs that react, and that is not the loss that you want to know.
- **Hidden states.** The loss of the contract depends on the laws of the moment. In Lean it depends on the
  label. So the label has to hold everything that the laws depend on. If it leaves out a hidden state, the
  theorem still holds, but the loss in it is a mean over that state.
- **The draw from a seed** is not in Lean. The chances are exact there.
- **`balance_rises` and `wrong_for_sure`** are about the payment and about chances that are written down,
  not about a `World`. The second one is not in the contract. It says more than the contract does.

## The proof

| Step of the contract | File | Main lemmas |
| --- | --- | --- |
| rounding and the cap only lower a balance, and `D >= S (1 - s m)` | [Rounding.lean](Cases/Rounding.lean) | `pay_le`, `price_ge`, `gain_eq` |
| step 1, one pair, and `f > 0` | [OnePair.lean](Cases/OnePair.lean) | `one_pair`, `bound_pos` |
| the campaign stops at its verdict | [Course.lean](Cases/Course.lean) | `run_frozen`, `run_played`, `run_claim` |
| step 2, many pairs | [ManyPairs.lean](Cases/ManyPairs.lean) | `divided_step`, `divided_mean` |
| step 3, the two kinds of mean | [Geometric.lean](Cases/Geometric.lean) | `prod_le_mean_pow`, `prod_le_one` |
| step 3, a wrong verdict | [WrongVerdict.lean](Cases/WrongVerdict.lean) | `bounds_le_one`, `divided_large`, `one_side` |
| the limit of 1/40 from the mean | [Mean.lean](Cases/Mean.lean) | `Law.markov` |

The contract uses Ville's inequality, which is about all moments of a campaign. In Lean nothing changes
after the verdict. So it is enough to look at the end, and Markov's inequality does that.

## The program

[Main.lean](Main.lean) is a small program that plays campaigns with `run`, for
[the comparison](COMPARISON.md) with ARCI. `Main.trace_eq` proves that the states that it plays are those
of `run`, pair after pair. How it reads its input and prints numbers is not proved. The comparison would
show a mistake there.
