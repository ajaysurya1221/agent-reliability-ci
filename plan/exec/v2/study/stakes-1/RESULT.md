# Stakes 1, result: no rival clears the reading rule; the default stays

2 Dec 2026. Exploratory simulation ([spec](SPEC.md), pushed as `2553d7d` before any number was computed).
Full tables: [output/results.md](output/results.md), [output/results.json](output/results.json). Rerun:
`sh run.sh` (20 seconds). An independent recount written from the spec and a shared list of clarifications
matched all 1,125 compared values and 162 diagnostic counts ([recount](recount/comparison.md)); the results were read only after it matched. No agent or model
was run, and no ARCI code was changed.

## Read this first

- **None of the eight rivals clears.** Every rival was safe at the margin and sooner on tied pairs, and
  every rival gave the right answer more than 2 points less often than the default somewhere.
- **Sooner on ties, all eight.** On 12 all-tied tasks at margin 1/10 the default {1/4, 1/2} passes at
  round 7; the rivals pass at round 4 or 5.
- **The cost, by rule.** The largest loss of right answers against the default was 4.4 points
  for the fixed set {1/4, 1/2, 3/4} (rule G), 5.1 for the hedge (H), 12 to 15 for the two learned stakes
  (L1, L2) and for the two 200-stake spreads (M1, M2), and 12 to 19 for the two eight-stake sets (I, J).
- **Learning the stake between rounds did not beat a fixed set.** On the 12-task shape L1 and L2 were
  no sooner than G on all ties (on three other shapes L1 was a round sooner), slower on near ties, and
  lost about three times as many right answers on a small real loss (T6). They are two settings of one
  learning rule.
- **Safe at the margin.** The bound is 2.5% for each direction. The largest rate in one direction, over
  all nine rules and five boundary scenarios, was 1.45% (M2, wrong PASS in N1). (Both directions together
  reached 2.50% for the default in N3.) No rule gave an ERROR (both directions crossing
  at once), and no look fell within the floating-point tolerance of the threshold.
- **What follows.** The default stays. Among the rules tested, the only tuning close to the default is a
  fixed stake set written into the rule before the run, and {1/4, 1/2, 3/4} is the mildest: two rounds sooner on all ties, about
  4 points fewer right answers when results are noisy or a small real loss is present. No case is made
  here for writing a proof for learned stakes.

## The reading rule, applied

Fixed in the spec: safe (wrong PASS and wrong BLOCK each at most 2.5% in every boundary scenario, no
ERROR); not weaker (right-answer rate at least the default's minus 2.0 points in every scenario with a
right answer); sooner on ties (all-ties PASS by round 5, and a lower mean stopping round than the default
in T2 and H1 with the 95% interval below zero).

| Rule | Safe: largest wrong PASS / wrong BLOCK | Not weaker: largest loss against A | Sooner: all-ties round; mean rounds saved in T2, H1 | Clears |
|---|---|---|---|---|
| G {1/4, 1/2, 3/4} | yes: 1.17% / 1.11% | **no: −4.4 points (T6)** | yes: 5; 1.5, 1.3 | no |
| I (eight stakes, near-even spacing) | yes: 0.97% / 1.02% | **no: −12.3 (H3)** | yes: 5; 1.6, 1.3 | no |
| J (eight stakes, more near 0 and 1) | yes: 1.07% / 0.77% | **no: −19.4 (H3)** | yes: 4; 1.6, 1.0 | no |
| M1 (200 stakes, weight towards 0 and 1) | yes: 1.11% / 0.78% | **no: −14.3 (H3)** | yes: 4; 1.6, 1.0 | no |
| M2 (200 stakes, weight towards 1) | yes: 1.45% / 1.03% | **no: −14.3 (T5)** | yes: 4; 2.1, 1.3 | no |
| L1 (learned stake) | yes: 0.73% / 0.49% | **no: −14.7 (T6)** | yes: 5; 1.0, 0.4 | no |
| L2 (learned, more smoothing) | yes: 0.77% / 0.47% | **no: −12.2 (T6)** | yes: 5; 0.9, 0.3 | no |
| H (half default, half L1) | yes: 0.93% / 0.84% | **no: −5.1 (T6)** | yes: 5; 0.9, 0.4 | no |

## Right answers and mean stopping round

20,000 streams per row; 12 tasks, margin 1/10, cap 30 rounds. Each cell: rate of the right answer / mean
stopping round.

| Scenario | Right answer | A (default) | G | I | J | M1 | M2 | L1 | L2 | H |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| T1 all ties | PASS | 100% / 7.0 | 100% / 5.0 | 100% / 5.0 | 100% / 4.0 | 100% / 4.0 | 100% / 4.0 | 100% / 5.0 | 100% / 5.0 | 100% / 5.0 |
| T2 (2% losses, 1% wins) | PASS | 100% / 8.8 | 100% / 7.3 | 100% / 7.2 | 100% / 7.2 | 100% / 7.2 | 100% / 6.7 | 99.99% / 7.8 | 100% / 7.9 | 100% / 8.0 |
| T3 (7%, 7%) | PASS | 98.4% / 12.1 | 97.6% / 12.0 | 97.2% / 12.5 | 96.2% / 13.5 | 96.2% / 13.4 | 96.1% / 13.0 | 94.8% / 14.2 | 96.1% / 13.8 | 97.7% / 12.7 |
| T4 (10%, 18%) | PASS | 99.98% / 7.2 | 99.98% / 7.1 | 99.98% / 7.5 | 99.96% / 8.0 | 99.96% / 8.0 | 99.94% / 7.8 | 99.87% / 8.6 | 99.92% / 8.4 | 99.98% / 7.6 |
| T5 (15%, 15%) | PASS | 77.0% / 18.8 | 72.7% / 19.6 | 68.1% / 20.4 | 63.9% / 21.5 | 64.5% / 21.4 | 62.6% / 21.4 | 62.9% / 21.7 | 65.3% / 21.4 | 73.0% / 19.8 |
| T6 (8%, 3%), a 5-point loss | PASS | 52.5% / 23.5 | 48.2% / 23.6 | 44.5% / 24.2 | 39.4% / 25.0 | 39.9% / 24.9 | 40.1% / 24.7 | 37.9% / 25.3 | 40.3% / 25.2 | 47.5% / 24.2 |
| K1 (12.5%, 0) | BLOCK | 12.9% / 28.9 | 16.0% / 28.2 | 15.3% / 28.2 | 13.7% / 28.3 | 13.7% / 28.3 | 16.2% / 27.9 | 8.6% / 29.1 | 7.5% / 29.3 | 10.6% / 29.0 |
| K2 (25%, 5%) | BLOCK | 85.3% / 17.1 | 82.0% / 17.4 | 79.8% / 18.0 | 76.3% / 19.0 | 76.4% / 19.0 | 76.1% / 18.5 | 72.6% / 20.3 | 74.3% / 20.3 | 81.8% / 18.2 |
| K3 (62.5%, 0) | BLOCK | 100% / 2.3 | 100% / 2.0 | 100% / 1.7 | 100% / 1.7 | 100% / 1.7 | 100% / 1.7 | 100% / 2.5 | 100% / 2.7 | 100% / 2.4 |
| H1 (10 tasks tie, 2 flip) | PASS | 99.99% / 9.0 | 99.99% / 7.7 | 99.99% / 7.7 | 99.99% / 8.0 | 99.99% / 8.0 | 99.99% / 7.7 | 99.98% / 8.6 | 99.99% / 8.7 | 99.99% / 8.6 |
| H2 (8 tie, 4 noisy) | PASS | 92.0% / 15.0 | 89.3% / 15.6 | 87.6% / 16.3 | 85.3% / 17.3 | 85.4% / 17.3 | 84.7% / 17.1 | 83.8% / 17.8 | 85.9% / 17.4 | 89.7% / 16.0 |
| H3 (11 tie, 1 loses 60%) | PASS | 84.9% / 21.1 | 82.4% / 21.6 | 72.6% / 22.5 | 65.5% / 23.8 | 70.7% / 23.7 | 70.9% / 23.0 | 80.4% / 22.2 | 82.5% / 21.9 | 83.7% / 21.5 |
| HK (10 tie, 2 always lose) | BLOCK | 100% / 19.0 | 100% / 17.0 | 100% / 17.0 | 100% / 18.0 | 100% / 18.0 | 100% / 17.0 | 100% / 18.0 | 100% / 19.0 | 100% / 18.0 |

Boundary scenarios (true change exactly −10 points; 100,000 streams each; every PASS and BLOCK is
wrong). Wrong PASS / wrong BLOCK:

| Scenario | A | G | I | J | M1 | M2 | L1 | L2 | H |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| N1 (10%, 0) | 0.98% / 0.45% | 1.17% / 0.84% | 0.97% / 0.85% | 1.07% / 0.72% | 1.11% / 0.72% | 1.45% / 1.01% | 0.73% / 0.29% | 0.77% / 0.20% | 0.90% / 0.35% |
| N2 (20%, 10%) | 1.20% / 1.10% | 1.14% / 1.09% | 0.96% / 1.02% | 0.70% / 0.77% | 0.71% / 0.78% | 0.87% / 1.03% | 0.65% / 0.46% | 0.66% / 0.42% | 0.92% / 0.75% |
| N3 (30%, 20%) | 1.28% / 1.22% | 1.07% / 1.11% | 0.92% / 0.97% | 0.66% / 0.70% | 0.67% / 0.71% | 0.90% / 0.83% | 0.62% / 0.49% | 0.63% / 0.47% | 0.93% / 0.84% |
| HN1 (2 tasks lose 60%) | 0.03% / 0.00% | 0.04% / 0.00% | 0.03% / 0.00% | 0.08% / 0.00% | 0.08% / 0.00% | 0.10% / 0.00% | 0.03% / 0.00% | 0.03% / 0.00% | 0.03% / 0.00% |
| HN2 (1 always loses, 1 loses 20%) | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |

## First round with a verdict when every pair ties

| Shape | A | G | I | J | M1 | M2 | L1 | L2 | H |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 12 tasks, margin 1/10 | 7 | 5 | 5 | 4 | 4 | 4 | 5 | 5 | 5 |
| 16 tasks, 1/10 | 5 | 4 | 4 | 3 | 3 | 3 | 4 | 4 | 4 |
| 16 tasks, 1/20 | 11 | 8 | 7 | 7 | 7 | 6 | 7 | 8 | 8 |
| 6 tasks, 1/10 | 14 | 10 | 9 | 8 | 8 | 8 | 9 | 10 | 10 |
| 1 task, 1/10 | 79 | 57 | 49 | 48 | 48 | 44 | 47 | 54 | 53 |

## Replay on the 14 real campaigns (hindsight)

Rule A reproduced ARCI's recorded verdict at all 205 rounds. No rule gave a verdict opposite to A's.
Rounds to the first verdict, counting undecided campaigns to the end of their data, and campaigns decided:

| | A | G | I | J | M1 | M2 | L1 | L2 | H |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Rounds | 205 | 192 | 192 | 192 | 192 | 188 | 195 | 197 | 196 |
| Campaigns decided (of 14) | 12 | 12 | 10 | 9 | 9 | 9 | 7 | 7 | 9 |

Only G decided all 12 campaigns that A decided. The learned stakes had no verdict yet at the rounds
where A blocked both planted breaks (AgentDojo-0 at round 3, AgentDojo-2 at round 2): they start with a
small stake and need a round or two to raise it. Those campaigns ended there, so nothing is known about
later rounds.

## Predictions

All five written in the spec held: all-ties rounds (M1, M2, J at 4; L1, G, I at 5; A at 7); no rule above
2.5% and no ERROR; L1 and L2 more than 2 points below A in T6; H below L1's loss but still not clearing;
M1 and M2 more than 2 points below A in T5; no rival clears.

## What weakens this

- Simulated pairs are independent with fixed rates; real agents are not. Six of the eighteen scenarios
  have tasks that differ, chosen by the orchestrator to resemble the real campaigns.
- The reading rule's 2-point allowance is the orchestrator's choice. With a 5-point allowance G would
  clear and H would not (5.1 points); with any allowance under 12 points no learned stake or spread would.
- One learning rule was tried, in two settings. A different learning rule could do better; this result
  does not rule that out.
- The error bound for A, G, I and J is proved; for the other rules the boundary scenarios found no
  contradiction, which is not a proof.
- The replay is hindsight on data collected under rule A's stopping rule.

## Changes after the spec

Clarifications given to both the builder and the recount where the spec was silent: the tasks that flip
come last in task order; streams are numbered from zero; a look near the threshold is counted once per
rule and round. The builder ran the script once at 1% of the stream counts to time it and reports not
reading the output. After the fact check, the script gained a check that the replay covers all 205 rounds
(`--expect-rounds`, used by `run.sh`); no number changed. Who computed and read what, and when, is the
orchestrator's account; the git record shows only that the spec was pushed before the results.

## What is not claimed

Not that the default is the best possible rule, not that {1/4, 1/2, 3/4} should replace it, and not that
fixed sets are the only tuning worth considering. Not that
these rates describe a real agent. A stake set has to be in the rule before the first run.
