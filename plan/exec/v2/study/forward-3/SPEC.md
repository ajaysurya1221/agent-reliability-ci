# Forward 3: does a proved second check at the last round shrink ARCI's cap?

Written 2 Dec 2026 and pushed to `v3/forward-0` **before any of the numbers below were computed**.

## Status: exploratory simulation with a rule fixed in advance

[Forward 1](../forward-1/RESULT.md) found that ARCI, sized for the same target as its rivals, needs a cap
1.5 to 1.9 times the fixed test's size and loses six of nine head-to-heads. A research pass the same
evening (kept outside the repository) found one place where a proved gain may remain: a second check made
only at the cap, the last round fixed before the run. This page simulates two such checks. It changes no
ARCI code. Either check, if it were ever to go into ARCI, would be a change to the statistics and would
need its own written proof, a second opinion and the owner's approval.

## What is the same as Forward 1

The setting, the 70 truths, the block scheme and draw rule, the Tango statistic, the three tuned rival
designs (F, P4, O4) with their calibration and planning, R_max = 150, the audit, the measures, and the
head-to-head rule (a win needs at least 10% fewer rounds and at most 2 points fewer right verdicts; a
loss is the reverse; otherwise a trade-off), as in the [Forward 0 spec](../forward-0/SPEC.md), its
[clarifications](../forward-0/CLARIFICATIONS.md) and the [Forward 1 spec](../forward-1/SPEC.md). Seed
strings start `forward-3|`.

## The ARCI variants

All three plan their own cap C by the Forward 1 rule (the smallest cap giving the right verdict in at
least 80% of `plan` streams at μ = 0 and at μ = −0.20), separately for each guess.

- **A0, the released rule.** Stakes 1/4 and 1/2, bar 40 in each direction, a look after every round.
- **A1, a random bar at the cap.** As A0. If there is no verdict after round C, one number U, uniform on
  (0, 1) and drawn apart from the data, lowers the bar for that last look only: with W+ and W− the PASS and
  BLOCK evidence after round C, if the larger of the two is at least 40·U the verdict is PASS when
  W+ ≥ W− and BLOCK otherwise; else INCONCLUSIVE. (The randomised form of Ville's inequality, Ramdas and
  Manole 2023, covers a single such check at a stopping time, for each direction separately.)
- **A2, a split with an exact count at the cap.** The released rule with the bar raised to 80 in each
  direction (level 1/80). If there is no verdict after round C, every pair of rounds 1..C is turned into a
  yes or no: a win is yes, a loss is no, a tie is a fair coin flip drawn apart from the data. With n = 12·C
  pairs and S the number of yes: PASS if S ≥ k+, BLOCK if S ≤ k−, where k+ is the smallest k ≥ 0.45·n + 1
  with P(Binomial(n, 0.45) ≥ k) ≤ 1/80, and k− is the largest k ≤ 0.45·n − 1 with
  P(Binomial(n, 0.45) ≤ k) ≤ 1/80. (Hoeffding 1956: for independent yes-or-no trials with differing
  rates, these tails are no larger than the binomial's with the average rate; at the margin the average
  rate is 0.45. The two levels of 1/80 add up to the 1/40 limit.)

The research also named a third check, a variance-aware bound. It is left out: one of its constants has to
be checked against a 2004 paper that was not read, and a wrong constant would make the simulation
meaningless.

**The random numbers.** For block j of truth T in phase P: U comes from one call `random(10000)` of the
generator seeded by `forward-3|u|P|T|j`; the coin flips come from one call
`binomial(ties_per_round, 0.5)` of the generator seeded by `forward-3|tie|P|T|j`, where `ties_per_round`
is the (10000, 150) array of ties in each round, so a stream's flips are the same whatever cap is used.

## One rival a team could run today

- **B4, four looks with a blind cutoff.** The P4 design with c+ = c− = 2.497705 (the normal cutoff for
  0.025/4, a Bonferroni split over four looks), not tuned on anything; fewer distinct looks use
  0.025/K. Sized by the same planning rule. Its error rate is unproved and is audited like the others.

## Head-to-heads and audit

For each guess, each ARCI variant (A0, A1, A2) at its own cap against each rival (F, P4, O4 tuned; B4
blind): 36 head-to-heads, each classified by the rule above with intervals at level 0.05/144. The audit
covers all 21 methods on the ten truths with a true change of exactly −10 points, 200,000 streams each,
with one-sided upper bounds at level 0.05/420; a method passes it if all twenty of its bounds are at most
2.5%.

## Reading rule, fixed now

A variant (A1 or A2) **helps** only if all three hold:

1. It passes the audit.
2. Its own cap is at least 15% below A0's for every guess.
3. Against the tuned rivals that pass the audit, at least three of the head-to-heads that A0 loses are
   trade-offs or wins for the variant, and none that A0 does not lose becomes a loss.

It **does not help** if its cap is less than 10% below A0's for some guess, or if no head-to-head changes.
Anything between is reported as unclear. "Helps" means worth a written proof and a registered check; it is
not adoption.

## Caveats, fixed now

- Those of Forward 0 and 1 (independent pairs, tuned rivals, one statistic, the grid and its weights).
- Both checks make the verdict depend on random numbers drawn apart from the data. In use they would have
  to be fixed before the run in a way nobody can steer; two runs on the same results could otherwise
  differ. This page does not design that.
- The proofs cited are for one direction at a time. The tie-break between PASS and BLOCK in A1 only ever
  removes verdicts from one direction, so it cannot raise either rate; the audit checks this.
- A2 turns ties into coin flips, which adds noise where most pairs tie.

## Predictions, written before running (the orchestrator's)

- A1's caps are 15% to 25% below A0's. Two or three of A0's losses to tuned rivals become trade-offs. No
  head-to-head becomes a win. A1 passes the audit, with rates closer to 2.5% than A0's.
- A2's caps are no smaller than A0's for the guesses 0.05 and 0.2 (the bar of 80 costs more than the
  count gives back where pairs tie), so A2 does not help.
- B4 passes the audit in most plans and breaks 2.5% in at least one; where it passes it is about as cheap
  as tuned P4.
- Overall: A1 helps by the rule above, narrowly or not at all on condition 3; ARCI still wins no
  head-to-head against a tuned rival.

The research report's own forecast, written before this page: caps fall 10% to 20%, two or three losses
become trade-offs, no win.

## Files

`forward3.py`, `tests/`, `run.sh` (needs Python with numpy), `output/`, then `recount/` and `RESULT.md`.
