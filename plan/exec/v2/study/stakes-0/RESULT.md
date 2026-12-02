# Stakes 0, result: larger stakes decide sooner when pairs tie and less often when they do not

2 Dec 2026. Exploratory simulation ([spec](SPEC.md), pushed as `2b77ce2` before any number was computed).
Full tables: [output/results.md](output/results.md), [output/results.json](output/results.json). Rerun:
`sh run.sh` (27 seconds). No agent or model was run, and no ARCI code was changed.

## Read this first

- **No stake set was best in every scenario.** The sets that pass tied pairs soonest gave the right PASS
  less often in the noisy scenarios. The pattern is not uniform: the single stake 1/2 (set B) was sooner
  than the default on all ties and slightly more often right in T6 (54.8% against 52.8%), yet far behind
  in T5; and on the near-margin loss K1 the stake 3/4 blocked sooner and more often than the default.
- **All ties, 12 tasks, margin 1/10.** The default {1/4, 1/2} passes at round 7. Sets with a stake of 3/4 or
  9/10 pass at round 4 or 5. None of the nine sets reaches the floor of round 3. An allowed single stake
  of 49/50 does (evidence 41.3 after 36 ties), at a price: one loss cuts its evidence to a fiftieth.
  The spec's prediction that no allowed set could was wrong.
- **Near ties (2% losses, 1% wins, like B-CONTROL).** Mean stopping round 8.8 with the default; 6.1 to 7.8
  with the other sets; every set passed in at least 99.5% of streams.
- **Noisy identical copy (15% losses, 15% wins).** The default passed in 76.2% of streams. Every other set
  did worse: 71.9% for {1/4, 1/2, 3/4}, 59.9% for {1/2}, 20.1% for {3/4}, 9.0% for {9/10}.
- **The best single stake depends on the noise, which is not known before the run.** On the simulated
  grid it was 3/4 for near ties and 1/4 for the noisy copy.
- **Wrong decisions at the margin stayed under the bound for every set**: at most 1.87% wrong PASS and
  1.50% wrong BLOCK across the nine sets, against 2.5% (100,000 streams each).
- **On the 14 real campaigns (hindsight):** every set agreed with the default wherever both decided. Sets
  with only stakes up to 3/4 decided the same 12 campaigns in fewer rounds: 196, 192, 188 and 167 rounds
  against 205. Sets containing 9/10 or 19/20 left 1 to 5 of those 12 undecided at the round where the data
  end.

## Part 1: arithmetic

First round with a verdict.

| Shape | Path | Floor | A {1/4, 1/2} | B {1/2} | C {3/4} | D {9/10} | E {1/2, 3/4} | F {1/2, 9/10} | G {1/4, 1/2, 3/4} | H {1/4, 1/2, 3/4, 9/10} | I (eight) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 12 tasks, 1/10 | all ties, PASS | 3 | 7 | 6 | 4 | 4 | 5 | 4 | 5 | 4 | 5 |
| 12 tasks, 1/10 | one loss in round 1, then ties, PASS | | 8 | 7 | 6 | 6 | 6 | 6 | 7 | 6 | 7 |
| 12 tasks, 1/10 | all losses, BLOCK | | 2 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| 16 tasks, 1/10 | all ties, PASS | 3 | 5 | 5 | 3 | 3 | 4 | 3 | 4 | 3 | 4 |
| 16 tasks, 1/20 | all ties, PASS | 5 | 11 | 9 | 6 | 5 | 7 | 6 | 8 | 7 | 7 |
| 6 tasks, 1/10 | all ties, PASS | 6 | 14 | 12 | 8 | 7 | 9 | 8 | 10 | 8 | 9 |
| 1 task, 1/10 | all ties, PASS | 36 | 79 | 69 | 47 | 39 | 52 | 45 | 57 | 48 | 49 |

## Part 2: simulation (12 tasks, margin 1/10, cap 30 rounds)

Each cell: the rate of the right answer / the mean stopping round. 20,000 streams per row; all sets saw the
same streams.

| Scenario (losses, wins) | Right answer | A | B | C | D | E | F | G | H | I | Best single stake |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| T1 all ties | PASS | 100% / 7.0 | 100% / 6.0 | 100% / 4.0 | 100% / 4.0 | 100% / 5.0 | 100% / 4.0 | 100% / 5.0 | 100% / 4.0 | 100% / 5.0 | 3/4: 100% / 4.0 |
| T2 (2%, 1%) | PASS | 100% / 8.8 | 100% / 7.8 | 99.995% / 6.1 | 99.5% / 6.8 | 100% / 6.8 | 100% / 6.7 | 100% / 7.3 | 100% / 6.6 | 100% / 7.2 | 3/4: 99.995% / 6.1 |
| T3 (7%, 7%) | PASS | 98.4% / 12.1 | 97.9% / 11.1 | 81.4% / 14.1 | 44.7% / 20.4 | 96.8% / 11.5 | 96.8% / 11.9 | 97.7% / 12.0 | 96.9% / 12.4 | 97.2% / 12.5 | 9/20: 98.6% / 11.2 |
| T4 (10%, 18%) | PASS | 99.99% / 7.2 | 99.91% / 6.6 | 93.3% / 9.6 | 55.6% / 17.2 | 99.84% / 6.9 | 99.84% / 7.2 | 99.97% / 7.2 | 99.95% / 7.5 | 99.94% / 7.5 | 1/2: 99.9% / 6.6 |
| T5 (15%, 15%) | PASS | 76.2% / 18.8 | 59.9% / 19.5 | 20.1% / 25.4 | 9.0% / 27.6 | 54.8% / 20.7 | 54.4% / 20.9 | 71.9% / 19.7 | 68.2% / 20.5 | 67.1% / 20.5 | 1/4: 82.5% / 18.8 |
| T6 (8%, 3%) | PASS | 52.8% / 23.4 | 54.8% / 22.2 | 27.9% / 24.7 | 13.0% / 27.0 | 48.2% / 23.0 | 47.3% / 23.5 | 48.4% / 23.6 | 45.2% / 24.0 | 44.8% / 24.1 | 2/5: 59.7% / 22.6 |
| K1 (12.5%, 0) | BLOCK | 13.0% / 28.9 | 17.5% / 28.2 | 19.2% / 27.4 | 17.5% / 27.4 | 18.9% / 27.8 | 17.4% / 27.7 | 16.2% / 28.2 | 16.8% / 27.9 | 15.5% / 28.1 | 4/5: 18.8% / 27.4 |
| K2 (25%, 5%) | BLOCK | 85.6% / 17.0 | 84.5% / 16.0 | 57.4% / 19.3 | 30.7% / 23.3 | 80.1% / 16.9 | 79.8% / 17.2 | 82.3% / 17.3 | 79.9% / 17.8 | 80.1% / 17.9 | 2/5: 88.5% / 16.3 |
| K3 (62.5%, 0) | BLOCK | 100% / 2.3 | 100% / 2.1 | 100% / 1.7 | 100% / 1.5 | 100% / 1.9 | 100% / 1.7 | 100% / 2.0 | 100% / 1.7 | 100% / 1.7 | 19/20: 100% / 1.5 |

"Best single stake" is picked from the simulated results of the stakes 1/20 to 19/20: the fastest among
those whose right-answer rate is within one point of the highest. It is the best in this simulation, not a
proven optimum, and no user could pick it before a run.

At the margin (true change exactly −10 points; every PASS and every BLOCK is wrong; 100,000 streams each):

| Scenario (losses, wins) | Largest wrong PASS over the nine sets | Largest wrong BLOCK over the nine sets |
|---|---:|---:|
| N1 (10%, 0) | 1.87% (C) | 1.43% (D) |
| N2 (20%, 10%) | 1.42% (B) | 1.50% (B) |
| N3 (30%, 20%) | 1.36% (A) | 1.31% (B) |

The nineteen single stakes of the grid also stayed under 2.5% (largest 1.87% wrong PASS, 1.51% wrong BLOCK).

## Part 3: replay on the 14 real campaigns (hindsight)

Set A reproduced ARCI's recorded verdict at all 205 rounds. First round with a verdict, per set:

| Campaign | A | B | C | D | E | F | G | H | I |
|---|---|---|---|---|---|---|---|---|---|
| Live-1 G-CONTROL | PASS 6 | PASS 6 | PASS 5 | PASS 4 | PASS 5 | PASS 5 | PASS 5 | PASS 5 | PASS 5 |
| Live-1 G-SUBTLE | PASS 11 | PASS 10 | PASS 10 | none by 11 | PASS 10 | PASS 11 | PASS 10 | PASS 11 | PASS 11 |
| Live-1 G-MIXED | none by 50 | none | none | none | none | none | none | none | none |
| Live-1 Claude plugin | PASS 23 | PASS 22 | PASS 8 | none by 23 | PASS 23 | PASS 23 | PASS 23 | none by 23 | none by 23 |
| Live-3 G-CONTROL | PASS 12 | PASS 11 | PASS 9 | PASS 9 | PASS 9 | PASS 9 | PASS 10 | PASS 9 | PASS 10 |
| Live-3 G-SUBTLE | PASS 19 | PASS 18 | PASS 18 | none by 19 | PASS 18 | PASS 19 | PASS 19 | PASS 19 | PASS 19 |
| Live-3 G-MIXED | BLOCK 11 | BLOCK 10 | BLOCK 8 | BLOCK 7 | BLOCK 8 | BLOCK 8 | BLOCK 9 | BLOCK 8 | BLOCK 8 |
| AgentDojo-0 A-CONTROL | PASS 5 | PASS 5 | PASS 3 | PASS 2 | PASS 3 | PASS 2 | PASS 3 | PASS 3 | PASS 3 |
| AgentDojo-0 A-BREAK | BLOCK 3 | BLOCK 3 | BLOCK 3 | none by 3 | BLOCK 3 | BLOCK 3 | BLOCK 3 | BLOCK 3 | BLOCK 3 |
| AgentDojo-0 A-REAL | none by 30 | none | none | none | none | none | none | none | none |
| AgentDojo-1 T2-REAL | PASS 18 | PASS 16 | PASS 11 | PASS 11 | PASS 15 | PASS 11 | PASS 15 | PASS 14 | PASS 14 |
| AgentDojo-2 B-CONTROL | PASS 9 | PASS 8 | PASS 5 | PASS 5 | PASS 7 | PASS 8 | PASS 8 | PASS 7 | PASS 8 |
| AgentDojo-2 B-BREAK | BLOCK 2 | BLOCK 2 | BLOCK 2 | BLOCK 1 | BLOCK 2 | BLOCK 2 | BLOCK 2 | BLOCK 2 | BLOCK 2 |
| AgentDojo-2 B-REAL | PASS 6 | PASS 5 | PASS 5 | none by 6 | PASS 5 | none by 6 | PASS 5 | none by 6 | none by 6 |
| Rounds in total (undecided counted to the end of the data) | 205 | 196 | 167 | 181 | 188 | 187 | 192 | 190 | 192 |
| Campaigns decided | 12 | 12 | 12 | 7 | 12 | 11 | 12 | 10 | 10 |

No set gave a verdict opposite to set A's in any campaign. "None by R" means no verdict by the round where
the data end. A campaign run under that set would have continued, except Live-1 G-MIXED and AgentDojo-0
A-REAL, which had reached their registered caps; their 80 rounds are in every set's total.

## Predictions

Written in the spec before running.

- Held: every set with a stake of 3/4 or more passes all-tied pairs sooner than A; D and F at round 4, A at
  round 7. C and D lose more than they gain once losses appear (T4 to T6). No set above 2.5% at the margin.
  Every set is mostly undecided on K1.
- Not held: "no allowed set reaches round 3" is false; the single stake 49/50 does (pointed out by the
  consultant and the fact checker). "Every set blocks K3 by round 2 or 3": every set blocked K3 in every
  stream, but A needed round 4 in 169 of 20,000 streams, B in 20, and E and G in 2 each.
- Partly held: F and H were sooner than A in T1 and T2, and their mean stopping rounds elsewhere were within
  2.2 rounds of A's, not within one. The prediction said nothing about how often they decide, and that is
  where they lose: 54.4% and 68.2% against 76.2% in T5, 47.3% and 45.2% against 52.8% in T6.

## What weakens this

- The simulation draws identical, independent pairs. Real tasks differ from each other; in the real
  campaigns many tasks tie every round (116 of 175 campaign-task combinations always tied) and a few flip.
  That may be why Part 3 looks kinder to large stakes than T3 to T6 do; it was not tested.
- Part 3 is hindsight on data collected under set A's stopping rule. The Claude plugin row shows how much
  one campaign can move a total: set C at round 8 against round 23.
- Twelve scenarios chosen by the orchestrator; one shape (12 tasks, margin 1/10, cap 30) in Part 2.
- The error bound for each set comes from the proof in `docs/STATISTICS_SUITE.md`, not from these rates.

## Changes after the spec

- Decisions use floating-point logarithms, with an exact rational recomputation whenever the evidence is
  within 1e-9 (in logarithm) of the threshold. The spec said exact arithmetic throughout; the two give
  the same decisions.
- The spec did not say how a pair is drawn. Each pair uses one `randrange(1000)`: a loss below
  1000 × P(minus), a win at or above 1000 − 1000 × P(plus), else a tie.
- Fixed in the build brief, after the spec: "best single stake" (the fastest grid stake whose right-answer
  rate is within one point of the best; none reported for N1 to N3) and the paired difference in mean
  stopping round against set A with its interval (in the full tables).
- The worker that built the script ran it once at 1% of the stream counts to time it.

## Second opinion after the result (Codex Astra, read-only)

- The trade-off statement was too broad and the round-3 claim was wrong; both are corrected above.
- Stakes that change between rounds, chosen only from earlier rounds, keep the round-level argument of
  `docs/STATISTICS_SUITE.md` in the consultant's reading, given one stake per direction for a whole round,
  an algorithm fixed in advance, and the same independence conditions. That would be a change to the
  statistics and needs its own written proof.
- The consultant's own quick simulation of one such scheme (10,000 streams, not checked by us): all ties at
  round 5 against 7; T2 at 6.8 against 8.8 rounds; T5 one point more PASS; **T6 seven points less PASS**. So
  a first adaptive scheme also trades the near-tie gain against power inside the margin.
- Its ranking: study adaptive stakes by simulation first; expose the stake set in `check-change` with the
  default unchanged and {1/4, 1/2, 3/4} documented for suites that mostly tie; choose a fixed stake from
  earlier independent runs where they exist; do not replace the test.

## What is not claimed

Not that any of these sets should replace the default. Not that the simulated rates describe a real agent.
A stake set has to be written into the rule before the first run; choosing it after seeing outcomes is
outside the proof.
