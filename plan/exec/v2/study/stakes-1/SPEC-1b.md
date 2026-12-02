# Stakes 1b: one switching rule, added after the stakes 1 result

Written 2 Dec 2026 and pushed to `v3/stakes-1` **before any number for rule S was computed**.

## Status: exploratory, and added in hindsight

[Stakes 1](RESULT.md) found that no rival cleared its reading rule. The reviewer of that result pointed
out that the two learned stakes were one learning rule in two settings, and proposed one more rule that
is cheap to test. This page adds exactly that rule and nothing else. It was chosen after the stakes 1
numbers were read, so it runs on new random streams, and a clearing result means only "worth a written
proof and a registered check on fresh runs".

## Rule S (fixed now)

Per direction (PASS and BLOCK), with the factors of the [stakes 1 spec](SPEC.md):

1. From round 1, the evidence is rule G's: the equal-weight average over stakes 1/4, 1/2 and 3/4 of the
   product of all factors so far.
2. Let r\* be the first completed round that contains at least one pair that is not a tie (a loss, a win
   or, in the replay, an errored pair). Through round r\* the evidence stays rule G's.
3. From round r\* + 1 on, the evidence at r\* is carried into rule A's mixture: evidence at round r is
   (rule G's evidence on rounds 1..r\*) × (rule A's evidence, the equal-weight average over stakes 1/4
   and 1/2, on the pairs of rounds r\* + 1..r only). If no round has a non-tie, the rule is G throughout.

The switch round is the same for both directions. The stakes used in a round depend only on earlier
rounds. Like the learned stakes of stakes 1, this is outside the frozen proof (the allocation of evidence
across stakes changes with observed outcomes), and would need its own written proof before any use.

Decisions as in stakes 1: both directions at 40 or more at the same look is ERROR; S decides by floating
point, and looks within 1e-9 (in logarithm) of the threshold are counted.

## What is run

Rules A, G and S on the eighteen scenarios, sizes, shapes and replay of the stakes 1 spec, with one
change: stream i (from 0) of scenario X is seeded with the SHA-256 of `stakes-1b|X|i`. Part 1 (arithmetic)
and Part 3 (replay on the 14 campaigns; an errored pair counts as a non-tie for the switch, as a loss for
PASS and as a win for BLOCK) are as in stakes 1. A blind recount from this page and the stakes 1 spec must
match before the result is read.

## Reading rule

The stakes 1 rule, unchanged, applied to S against A on the new streams: safe (wrong PASS and wrong BLOCK
each at most 2.5% in each of the five boundary scenarios, no ERROR), not weaker (right-answer rate at
least A's minus 2.0 points in every scenario with a right answer), sooner on ties (all-ties PASS by round
5 on 12 × 1/10, and mean stopping round below A's in T2 and H1 with the paired 95% interval below zero).
G is reported beside S on the same streams.

## Caveats, fixed now

- One rule, picked after seeing which rules failed and why. Even on new streams, the scenarios and the
  reading rule are the ones it was picked against.
- In the boundary scenarios with losses in almost every round, S is rule G for one round and rule A after
  it; those scenarios say little about the all-ties-then-loss paths where S differs most from A. The
  bound has to come from a proof, not from these rates.
- Everything else in the stakes 1 caveats applies.

## Predictions, written before running (the orchestrator's)

- All ties, 12 × 1/10: S passes at round 5, as G does.
- S is safe: no boundary rate above 2.5%, no ERROR.
- Not weaker holds: S's largest loss against A is under 2 points (it sits between G's and zero; in T6 most
  streams switch after round 1).
- Sooner on ties holds, but by less than G: about half of G's saving in T2 and a small one in H1.
- So S clears. Confidence in that is moderate: the H1 saving may be too small to tell from zero.

## Files

`stakes1b.py`, `tests/test_stakes1b.py`, `run-1b.sh`, `output-1b/`, `recount-1b/`, then `RESULT-1b.md`.
