# Universal expected-cost control for ARCI: what is possible, what is not, and the best route

**Research only.** This report follows the [Apex results](APEX_RESULTS.md). It changes no
public command, version or default, and it drew from no registered stream.

**Correction, 17 December 2026.** A deterministic per-campaign bound under every law
forces a hard stop. The observed power loss of about 15 points concerns the tested
rules. No universal loss of the competitive lead has been proved. For consecutive
campaigns the following results apply.

- **A launch ledger across campaigns** gives a proved bound under every law and every
  adversary: any K consecutive campaigns use at most 20K + C launches. It needs no coin
  and leaves validity untouched. On exploratory streams it kept 25.4 of 25.9 points near
  the margin with C = 60. This is the recommended route.
- **Per campaign, under every law,** the only escape from a hard stop at 19 launches is a
  committed coin. The Gaussian comparison below concerns a particular wealth family.
- **Per campaign, under independent tasks and identical rounds,** a deterministic rule can
  provably go past the hard stop. Whether one exists with competitive power is open. It is
  the one place a real breakthrough is still possible.

## How to read this report

Each statement carries a status.

- **[P]** Proved by two theory teams working apart and confirmed by a referee who
  re-derived it. Where the referee corrected a team, the corrected form is given.
- **[N]** A number in an idealized Gaussian model, recomputed by the referee.
- **[N1]** A number from one team only, not recomputed.
- **[E]** An exploratory simulation on the real kernel from private seeds. Not evidence.
- **[L]** From the literature, with the source opened and the statement confirmed.
- **[O]** Open.

The agents' full reports, proofs and scripts are in [the notes](apex_notes/cost/). Time and
budget ran short, so the planned second phase (one prototype and one adversary per
construction) and a final independent fact-check of this text were not done. Section 8
says what that leaves unverified.

## 1. The question made precise

A campaign costs N = 1 + 2T launches, where T is the number of paired rounds, at most 20.
"Universal" depends on the class of laws.

| Class | Meaning |
|---|---|
| L0 | The 1,084 benchmark settings. |
| L1 | Tasks independent; every round has the same law. |
| Lx | Rounds exchangeable. Contains L1. |
| L2 | Tasks independent within a round; the round's law may change with the past. This is the class under which ARCI's error bound is proved. |
| L3 | Any law on paths, including an adaptive adversary. |

## 2. What is impossible

**H1 [P]. Hard stop.** If the class contains every single-path law and the stopping rule
is deterministic, then a mean of at most 20 under every law holds if and only if every
campaign stops by round 9, that is by launch 19. Launch counts are odd, so the budget of
20 cannot even be used in full.

**H2 [P]. This already applies to L2.** A path on which every task's outcome is fixed in
every round is a product of point masses, so it is an L2 law. The class under which ARCI
is valid is therefore as hard as the adversarial class: for any policy, the worst mean over
L2 equals the worst over L3.

**S6 [P]. No drift proof exists.** A process that is a supermartingale under every law of
L2, or even of L1, never increases on any path. So no single evidence process can pay for
continuation with a proof of the kind that gives the error bound. In particular the
geometric mean of the two wealths is a universal supermartingale only with balanced
stakes, and then it only falls. Any proof of a cost bound beyond the hard stop must be
unconditional: a coin, a permutation argument or a ledger.

**S9 [P]. No replenished budget.** Over L2, a budget top-up that depends on the data and
has non-positive mean under every law is never positive.

**Literature [L].** Fauß, Poor and Zoubir (2026) prove the same equivalence for simple
hypotheses: a bound on expected sample size under every law is the same as a bound on the
coin-average of the stopping time on every path. A deterministic rule is then a
fixed-sample test.

## 3. What a coin buys, and why it is not enough

**C1 [P].** With a coin committed before the campaign, a mean of at most 20 under L2 or L3
holds if and only if the survival probabilities add up to at most 9.5 rounds on every
path. The policy may spend those 9.5 expected rounds adaptively. One uniform number
realizes any such rule, and validity is unchanged (C3 [P]). The bound survives a nature
that sees which rounds were launched; it fails only if nature sees the coin itself (C4 [P]).

**C2 [P].** A campaign that needs τ rounds can be completed with probability at most
9.5/τ. At most 47.5% of campaigns can ever reach round 20.

The price, in the Gaussian model. Power in percent at three near-margin signal strengths
(10-round noncentrality 1.1, 1.6 and 2.1).

| Regime | Cost guarantee | Power | |
|---|---|---|---|
| Fixed 10-round z-test, like K10 | 20, fixed | 19.5 / 35.9 / 55.6 | [N] |
| Betting test, mean 20 at the design law only (today's regime) | one law | 16.8 / 34.1 / 56.0 | [N] |
| Betting test, mean 20 under every Gaussian drift | drift family | 15.3 / 33.2 / 55.9 | [N1] |
| Ceiling for any coin rule with this wealth | not attainable | 14.8 / 32.2 / 54.5 | [N] |
| Best adaptive coin found | every law, per path | 10.1 / 21.7 / 38.1 | [N1] |
| Simple coin: 9 rounds, then round 10 with probability ½ | every law, per path | 8.4 / 17.6 / 31.8 | [N] |
| Hard stop at 9 rounds | every law | 7.9 / 16.5 / 29.8 | [N] |
| Betting test, no cost limit | 41 | 19.2 / 41.6 / 67.7 | [N] |

Use the differences between rows, not the levels: the model gives K10 a validity it does
not have and leaves out ARCI's shifts.

Two readings matter.

- **Universality over a smooth family is nearly free.** Holding the mean under every
  Gaussian drift costs 0.1 to 1.5 points. This is the classical Kiefer–Weiss setting.
- **Universality over every law is not.** The best coin rule loses 7 to 18 points, and
  even the unattainable ceiling is below the fixed z-test.

On the real kernel the picture is the same [E]. With the selected candidates on 24
near-margin laws outside the benchmark:

| Policy | Correct near the margin | Largest mean launches over 65 laws |
|---|---:|---:|
| K10 | 28.6% | 20 |
| Selected policy, no cap | 25.8% | 31.2 |
| Hard stop at 9 rounds | 10.0% | 18.6 |
| Simple coin | 11.2% | 19.4 |

Only 40 to 45% of the policy's verdicts arrive by round 10. ARCI's advantage lives in
rounds 10 to 20, which is exactly what a per-campaign universal bound removes. These
figures are pessimistic by an unknown amount, because the stakes are still sized for a
20-round horizon.

## 4. The one open door for a single campaign: identical rounds

**H3 [P].** In L1 the only single-path laws are constant paths: every task gives the same
result in every round. So the hard stop applies only there.

**H5 [P]. The hard-stop claim fails on L1.** The rule "run 9 rounds, and a tenth only if
round 2 scored higher than round 1" has a mean of at most 20 launches under every law of
L1 and goes past the stop with positive probability. The proof is a permutation argument:
under identical rounds, each ordering of the observed rounds is equally likely.

**H6 [P]. An exact, checkable condition.** A deterministic rule is universal over
exchangeable rounds if and only if, for every multiset of rounds, its stopping time
averaged over all orderings is at most 9.5. This is sufficient for L1.

**Constant paths cost nothing [P by computation].** Both theory teams first concluded
that a constant slow loss, such as 3 of 100 tasks failing every round, must be given up.
The referee overturned this. With ARCI's predictable shifts aimed at the observed pattern,
every constant path that is not at the margin crosses 40 within 9 rounds: by round 5 or 6
for PASS and by round 9 for BLOCK. The BLOCK side has no slack (3.96 against a needed
3.91 in log wealth at 200 tasks), and it needs a forecaster that commits after one round.

**What remains [O].** No rule with competitive power is known to satisfy H6. The hard
family is laws with a few noisy tasks, for example two tasks that always fail and a third
that fails half the time. A rule based on a t-statistic fails, because a nearly constant
multiset with slow growth looks promising in every ordering. The referee's proposed
programme:

1. Freeze stakes and shifts over epochs, so that within an epoch the log-wealth steps are
   exchangeable and H6 applies to at most 20 numbers.
2. Prove the conjecture that the worst multisets are two-valued. Feasibility then becomes a
   three-parameter search with a finite certificate.
3. Design a boundary that stops slow, nearly constant multisets at round 9 and allows depth
   only when the projected crossing fits the remaining ordering budget.
4. Solve the best such rule numerically, first in the Gaussian model. It should land
   between the coin and the drift-family rows above. Nobody has computed it.

Honest scope: L1 excludes drift between rounds and shared-round effects, which real agent
runs have. A proof over L1 would be a real result, but it would not be "every law".

## 5. The recommended route: a launch ledger across campaigns

A CI gate does not run one campaign. It runs a stream of them, and the cost that matters
to a team is the bill over a week or a release. A bound on that bill can be proved under
every law.

**S10′ [P].** Give the gate a bank A, capped at C launches. Campaign k may use at most
19 + A launches. Afterwards set A to the smaller of C and A + 20 − N_k. Then every window
of K consecutive campaigns uses at most 20K + C launches, on every sequence of outcomes,
under every law and against any adversary. The proof is one line: N_k ≤ 20 + A_before −
A_after, and the sum telescopes.

- It needs no coin, so verdicts stay deterministic.
- The cap for campaign k is fixed before the campaign starts, so validity is untouched.
- **S10″ applies only to an uncapped bank on an IID stream** as stated in the
  [referee's theorem](apex_notes/cost/referee.md#L97). It gives no such conclusion for
  a finite bank. With C = 60, repeat natural costs 41, 41, 41, 7, 7, 7, 7, 7. The
  mean demand is 19.75. Even starting full, the opening balances are 60, 39 and 18.
  The third long campaign stops at 37 and five short campaigns refill the bank.
  A verdict needing all 41 launches is lost every cycle. Independent draws with
  probability 3/8 of 41 and 5/8 of 7 also produce infinitely many disjoint triples
  of 41 almost surely.

**Admission correction.** The exploratory rule below leaves one usable launch idle
at some odd balances. The selected rule freezes the number of pairs at
`min(20, (19 + A) // 2)` before discovery. This permits 21 launches at A = 1
and 41 at A = 21, while still spending at most 20 + A. Start empty. Settle actual
attempts including discovery. Failed or unevaluated campaigns earn no credit.
Charge the whole reservation if expenditure is uncertain. Writing D for the
conservative charge, actual ≤ D ≤ 20 + A_before − A_after. Summation proves
the same bound even with interrupted pairs. The opening balance is part of the
history. Statistical validity remains conditional on each rule's assumptions,
with no claim of simultaneous error control across different campaigns.

Exploratory check [E]: 200,000 campaigns resampled from the selected policy's launch and
verdict counts on laws outside the benchmark
([script](apex_notes/cost/ledger.py), [output](apex_notes/cost/ledger.out)).

| Stream | Bank cap C | Mean launches | Correct | Without ledger | Campaigns cut short |
|---|---:|---:|---:|---:|---:|
| 24 near-margin laws | 0 | 14.77 | 10.1% | 26.0% | 32.3% |
| | 22 | 17.23 | 22.3% | 25.8% | 7.6% |
| | 60 | 17.79 | **25.4%** | 25.9% | 1.0% |
| | 200 | 17.82 | 25.6% | 25.6% | 0.0% |
| All 65 laws mixed | 60 | 17.79 | 54.3% | 54.8% | 1.0% |
| Concentrated-loss laws only | 60 | 18.71 | 73.8% | 75.5% | 2.8% |
| Worst single law, alone | 60 | **20.00** | 12.8% | 37.4% | 85.3% |

These rows use the original admission rule and recycle 5,000 samples per law.
The 24 near-margin laws use populations A and B. The low-disagreement study uses
D and B. The worst law had mean demand 31.2. On that law alone the correct rate
fell to 12.8% against 30.9% for K10. Both the mix and ordering matter even when
mean demand is below 20. The corrected rule needs separate confirmation.

What the ledger is not: it does not bound the mean of one campaign. A single campaign can
still use 41 launches when the bank allows. If the owner's requirement is strictly per
campaign, sections 3 and 4 apply.

## 6. A two-number contract as the fallback

Keep "mean at most 20 on the declared family, measured" and add "at most B launches in
coin-average on every campaign under every law", proved by C1. One team puts B between 25
and 31 for power close to the drift-family row [N1]. This makes the verdict depend on a
committed random number, which the owner has so far accepted only as a labelled secondary.

## 7. Literature that bears on this [L]

- **Kiefer–Weiss problem and Lorden's 2-SPRT** (Lorden 1976; Bartroff and Tartakovsky
  2024). Minimizing the largest expected sample size over a parametric family. The optimum
  is two one-sided tests run in parallel, which is ARCI's structure. The optimality is
  asymptotic and needs an indifference zone; ARCI's two nulls touch at the margin.
- **Exact Bernoulli optima** (Novikov, Novikov and Farkhshatov 2021). The best test saves a
  factor of 1.3 to 1.5 in worst-case expected sample size against a fixed design, and some
  paths must run about 1.7 times the fixed size. Even in the easiest class, a minimax mean
  of 20 buys the power of a fixed design of roughly 26 to 30 launches.
- **The nonparametric version** (Fauß and Poor 2020; Fauß, Poor and Zoubir 2026). Solved
  for simple hypotheses with a coin and a running budget. The gain over a fixed-sample test
  is a 12 to 15% cut in the error sum at budgets of 10 and 20. This is section 3's result,
  reached independently.
- **Lower bounds for anytime-valid tests** (Agrawal, Ram and Ramdas 2025). A verdict at
  level 1/40 needs about ln 40 ≈ 3.7 nats of evidence, and the required sample size grows
  without bound as the law approaches the null. Near the margin, inconclusive must dominate
  for any valid test.
- **Randomized thresholds** (Ramdas and Manole 2023). The basis of the committed coin on
  the evidence side.
- **Horizon-aware betting** (Voráček and Orabona 2025; Taga, Oymak and Shekhar 2026).
  Stakes designed for a known deadline. Relevant to any capped variant, since today's
  stakes assume 20 rounds.
- **Group-sequential futility** (Barber and Jennison 2002; Lewis 2023). Launches saved in
  one region are paid for in another. Binding futility is what ARCI's retirement is.
- **Stopping with expectation constraints** (Kennedy 1982; Ankirchner and others 2019;
  Bayraktar and Yao 2017). A mean constraint under one law is met by randomizing between a
  few stopping rules. These give a bound at one law, not every law.

The checked reference list, with the items that could not be opened marked, is in
[the citation report](apex_notes/cost/citation-check.md).

## 8. What is not verified

- No construction was built into the exact state machine. The ledger and cap figures come
  from truncating the existing policy's results, which is exact for those rules.
- The Gaussian rows marked [N1] rest on one team.
- The constant-path result uses an ideal two-level shift; the repository's forecaster was
  not run on it.
- The exploratory streams are 5,000 campaigns per law from private seeds, resampled for
  the ledger. They are not registered and are not evidence.
- This text was not put through the independent fact-check that the Apex scorecard had.

## 9. Recommendation and roadmap

1. **Adopt the ledger as the definition of universal cost control**, if a bound on
   consecutive campaigns meets your need. Next step: a registered study of the ledger on
   the benchmark and the out-of-family suite, with C chosen in advance. It is a small
   wrapper around the existing policy and needs no new fitting.
2. **Fund the L1 programme of section 4 as research.** It is the only route to a
   per-campaign, deterministic, proved bound with depth. Start with the two-valued
   conjecture and the Gaussian optimum; both are a few days of work and decide whether the
   route is worth building.
3. **Give capped variants horizon-aware stakes** before judging them. Today's figures
   understate what a capped policy could do.
4. **Keep the consecutive-window definition.** The tested per-campaign caps lost power.

## 10. Decisions for the owner

1. **Decided, 17 December 2026:** the owner accepts a bound on every window of consecutive
   campaigns (20K + C launches) as the form of universal cost control. C is fixed at 60,
   starting empty, on one serialized trusted runner per stream.
2. If the bound must hold per campaign: is "independent tasks and identical rounds" an
   acceptable class, knowing it excludes drift between rounds?
3. Is a committed coin acceptable in the cost rule, separately from the verdict?
