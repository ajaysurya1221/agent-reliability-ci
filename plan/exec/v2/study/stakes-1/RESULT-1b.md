# Stakes 1b, result: the switching rule comes closest and still does not clear

2 Dec 2026. Exploratory and added in hindsight ([spec](SPEC-1b.md), pushed as `dc6c2a3` before any number
for rule S was computed). Full tables: [output-1b/results.md](output-1b/results.md),
[output-1b/results.json](output-1b/results.json). Rerun: `sh run-1b.sh`. An independent recount matched all
375 compared values ([recount](recount-1b/comparison.md)); the results were read only after it matched.

## Read this first

- **Rule S does not clear the reading rule.** It was safe and sooner on ties, and it missed "not weaker"
  in one scenario: on the noisy identical copy (T5) it gave PASS in 74.45% of streams against the
  default's 76.59%, a loss of 2.13 points where the rule allows 2.0.
- **It misses narrowly.** In every other scenario with a right answer S was within 0.85 points of the
  default (0.14 on the small real loss T6, where every stakes 1 rival lost 4 points or more). The
  0.13-point distance from the line is smaller than the sampling noise of 20,000 streams, so this run
  cannot say on which side of the line S truly sits. The reading rule was fixed first; by it, S fails.
- **What S gains.** All-tied tasks pass at round 5 instead of 7. On near ties (T2) the mean stopping
  round fell from 8.79 to 8.12, and on mostly-tied tasks (H1) from 9.02 to 8.73: less than half of what
  the fixed three-stake set G saves there, because S switches to the default after the first round with
  a non-tie (round 2.3 on average in T2; 16% of T2 streams never switch).
- **The prediction that S would clear was wrong**, on the "not weaker" line. The other three predictions
  held.
- **On the 14 real campaigns (hindsight)** S decided 10 of the 12 the default decided, with no verdict at
  the round where the data end for Live-3's identical copy and AgentDojo-2's real commit.
- **What follows.** Nothing changes: the default stays, and no rule that reallocates evidence between
  rounds has earned a proof. S is recorded as the nearest miss, not as a candidate.

## The reading rule, applied (new streams)

| Rule | Safe: largest wrong PASS / wrong BLOCK | Not weaker: largest loss against A | Sooner: all-ties round; mean rounds saved in T2, H1 | Clears |
|---|---|---|---|---|
| G {1/4, 1/2, 3/4} | yes: 1.26% / 1.18% | **no: −4.4 points (T5 and T6)** | yes: 5; 1.5, 1.3 | no |
| S (G, then the default after the first non-tie round) | yes: 1.40% / 1.35% | **no: −2.13 points (T5)** | yes: 5; 0.67, 0.29 | no |

No ERROR and no look within the floating-point tolerance of the threshold, for any rule.

## Right answers and mean stopping round

| Scenario | Right answer | A (default) | G | S |
|---|---|---:|---:|---:|
| T1 all ties | PASS | 100% / 7.00 | 100% / 5.00 | 100% / 5.00 |
| T2 (2% losses, 1% wins) | PASS | 100% / 8.79 | 100% / 7.27 | 100% / 8.12 |
| T3 (7%, 7%) | PASS | 98.33% / 11.99 | 97.61% / 11.91 | 98.19% / 11.87 |
| T4 (10%, 18%) | PASS | 99.99% / 7.19 | 99.98% / 7.16 | 99.98% / 7.10 |
| T5 (15%, 15%) | PASS | 76.59% / 18.88 | 72.16% / 19.73 | 74.45% / 18.99 |
| T6 (8%, 3%), a 5-point loss | PASS | 52.46% / 23.50 | 48.04% / 23.64 | 52.32% / 23.41 |
| K1 (12.5%, 0) | BLOCK | 13.08% / 28.89 | 16.14% / 28.21 | 13.36% / 28.85 |
| K2 (25%, 5%) | BLOCK | 85.26% / 17.20 | 82.09% / 17.45 | 85.10% / 17.10 |
| K3 (62.5%, 0) | BLOCK | 100% / 2.27 | 100% / 1.96 | 100% / 2.06 |
| H1 (10 tasks tie, 2 flip) | PASS | 100% / 9.02 | 100% / 7.73 | 100% / 8.73 |
| H2 (8 tie, 4 noisy) | PASS | 92.00% / 15.02 | 89.40% / 15.54 | 91.15% / 14.97 |
| H3 (11 tie, 1 loses 60%) | PASS | 84.77% / 21.00 | 82.36% / 21.52 | 84.48% / 21.08 |
| HK (10 tie, 2 always lose) | BLOCK | 100% / 19.00 | 100% / 17.00 | 100% / 19.00 |

Boundary scenarios, wrong PASS / wrong BLOCK (100,000 streams each):

| Scenario | A | G | S |
|---|---:|---:|---:|
| N1 | 1.02% / 0.46% | 1.16% / 0.83% | 1.09% / 0.49% |
| N2 | 1.33% / 1.09% | 1.26% / 1.10% | 1.40% / 1.17% |
| N3 | 1.32% / 1.30% | 1.11% / 1.18% | 1.33% / 1.34% |
| HN1 | 0.03% / 0.00% | 0.04% / 0.00% | 0.03% / 0.00% |
| HN2 | 0 / 0 | 0 / 0 | 0 / 0 |

## Replay on the 14 real campaigns (hindsight)

| | A | G | S |
|---|---:|---:|---:|
| Rounds to the first verdict (undecided counted to the end of the data) | 205 | 192 | 203 |
| Campaigns decided (of 14) | 12 | 12 | 10 |

S was a round sooner than A on two campaigns (the Claude plugin run and AgentDojo-2's identical copy), and
had no verdict at the last round of two that A decided there (Live-3's identical copy at round 12 and
AgentDojo-2's real commit at round 6). No verdict opposite to A's.

## Predictions

Held: all ties at round 5; safe; sooner on ties, by less than G (0.67 against 1.53 rounds in T2, 0.29
against 1.29 in H1). Not held: "S's largest loss against A is under 2 points" (2.13 in T5), and so "S
clears".

## What weakens this

- S was picked after the stakes 1 numbers were read. New streams do not undo that: the scenarios and the
  2-point line are the ones it was picked against.
- The verdict of the reading rule turns on 0.13 points in one scenario, inside sampling noise. A rerun
  with other seeds could put S on the other side; that would not be evidence either.
- One hand-made rule. Nothing here says no switching rule can clear.
- The boundary scenarios say little about S's validity, as the spec notes; that needs a proof.

## What is not claimed

Not that S should be built, and not that it should be dropped for good. Not that these rates describe a
real agent.
