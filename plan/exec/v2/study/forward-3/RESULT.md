# Forward 3, result: a proved second check at the cap gains a little and does not help by the rule

2 Dec 2026. Exploratory simulation with a rule fixed in advance ([spec](SPEC.md), pushed as `0deda9d`
before any number was computed). Tables: [output/results.md](output/results.md),
[output/results.json](output/results.json). Rerun: `sh run.sh` (needs numpy). A second program written
from the specs alone matched all 7,194 compared values ([recount](recount/comparison.md)); the results
were read only after it matched. Read with [Forward 1](../forward-1/RESULT.md): same grid and rule, new
streams.

## Read this first

- **Neither second check helps, by the rule fixed in the spec.** The rule asked for a cap at least 15%
  smaller than the released rule's for every planning guess. The random bar (A1) cut the cap by 15%, 11%
  and 5%; the split with an exact count (A2) made it larger for two of the three guesses and 14% smaller for the
  third.
- **The random bar does gain something.** Its caps were 17, 31 and 69 rounds against 20, 35 and 73; it used
  5% to 12% fewer rounds than the released rule over the whole grid and gave slightly more right verdicts;
  three of the released rule's six losses to audited tuned rivals became trade-offs and none was added.
  It won no head-to-head.
- **Its price.** It spends the unused part of the error limit: its largest wrong-decision rate was 2.29%,
  where the released rule's was 1.58% (limit 2.5%). And its last-round verdict depends on a random number.
- **The exact count works where pairs rarely tie and costs elsewhere.** In the noisiest plan A2 matched the
  tuned rivals on right verdicts (65.2% against 64.9% to 65.3%, over all tie rates; where no pair ties, A2
  was right in 60.6% against the released rule's 38.9%), which the released rule never did, with a cap of
  63 against 73. In the other two plans its caps grew (22 and 38 against 20 and 35); against audited tuned
  rivals it lost one head-to-head fewer than the released rule at guess 0.05 and one more at guess 0.2.
- **A rival a team could run blind also overshoots.** The four-look test with a Bonferroni cutoff, tuned
  on nothing, passed the audit in one plan of three; in the other two its wrong-BLOCK rate reached 2.75% and 2.70%.
- **Where this leaves the question.** After the stake (three studies) and the last round (this one), the
  gap in rounds to tuned few-look tests stands. No proved change tried so far closes it or comes near
  the 15% that was set as worth a proof.

## The plans

Each method sized itself for 80% right verdicts at the two planning cases.

| Method | Guess 0.05 | Guess 0.2 | Guess 0.5 | Passed audit | Largest wrong-PASS / wrong-BLOCK rate |
|---|---:|---:|---:|---|---:|
| A0, released rule: cap | 20 | 35 | 73 | yes | 1.58% / 1.56% |
| A1, random bar at the cap: cap | 17 | 31 | 69 | yes | 2.20% / 2.29% |
| A2, split with exact count: cap | 22 | 38 | 63 | yes | 1.76% / 1.86% |
| Fixed test, tuned: size | 13 | 23 | 41 | yes | 2.34% / 2.30% |
| P4, tuned: size | 16 | 29 | 51 | yes | 2.29% / 2.15% |
| O4, tuned: size | 14 | 23 | 41 | two of three | 2.38% / 2.35% |
| B4, four looks, blind cutoff: size | 16 | 29 | 50 | one of three | 1.82% / 2.75% |

O4 at guess 0.2 missed the audit by a hair (worst upper bound 2.51%). B4 missed it at guesses 0.2 and 0.5
(worst upper bounds 2.89% and 2.83%).

## Head-to-heads against the tuned rivals

Mean rounds over 70 truths and right-verdict rate over the 60 away from the margin; "saving" is the
variant's rounds against the rival's (negative: the variant used more).

| Guess | Rival | A0 saving, gap, outcome | A1 saving, gap, outcome | A2 saving, gap, outcome |
|---|---|---|---|---|
| 0.05 | Fixed | −16.6%, −2.8, loses | −3.0%, −1.9, trade-off | −30.6%, +0.9, loses |
| 0.05 | P4 | −21.5%, −1.7, loses | −7.3%, −0.9, trade-off | −36.1%, +2.0, trade-off |
| 0.05 | O4 | −26.6%, −3.6, loses | −11.8%, −2.8, loses | −41.9%, 0.0, loses |
| 0.2 | Fixed | −1.2%, −2.2, trade-off | +7.8%, −1.7, trade-off | −12.3%, +0.6, loses |
| 0.2 | P4 | −13.7%, −2.1, loses | −3.5%, −1.6, trade-off | −26.1%, +0.8, loses |
| 0.2 | O4 (missed audit) | −25.4%, −2.3, loses | −14.2%, −1.8, loses | −39.2%, +0.5, loses |
| 0.5 | Fixed | −2.2%, −4.3, trade-off | +2.5%, −3.9, trade-off | +6.1%, 0.0, trade-off |
| 0.5 | P4 | −26.2%, −4.0, loses | −20.5%, −3.5, loses | −16.0%, +0.4, loses |
| 0.5 | O4 | −38.3%, −4.3, loses | −32.1%, −3.9, loses | −27.1%, 0.0, loses |

Against the eight tuned plans that passed the audit: A0 loses six and trades off two; A1 loses three and
trades off five; A2 loses six and trades off two. Against the blind B4 the pattern is nearly the same as
against P4, which has nearly the same sizes.

## By true change (noisiest plan, guess 0.5)

| True change | A0 rounds, right | A1 | A2 | O4, tuned |
|---|---:|---:|---:|---:|
| −30 points | 9.9, 99.9% | 9.9, 99.9% | 11.5, 100.0% | 17.7, 99.9% |
| −20 | 31.1, 80.7% | 30.3, 81.1% | 32.0, 91.5% | 28.3, 88.6% |
| −11 | 71.6, 3.2% | 67.7, 4.4% | 62.5, 3.3% | 40.7, 4.9% |
| −10 (the margin) | 72.1 | 68.2 | 62.7 | 40.9 |
| −9 | 71.6, 3.1% | 67.7, 4.0% | 62.5, 3.1% | 40.8, 4.6% |
| 0 | 27.3, 79.0% | 26.5, 79.1% | 27.3, 93.6% | 27.1, 93.7% |
| +10 | 9.6, 99.6% | 9.6, 99.6% | 11.0, 100.0% | 16.5, 99.9% |

The random bar acts only on runs that reach the cap, so it barely moves the rows where ARCI already
decides early. The exact-count split raises the bar from 40 to 80 throughout and uses about 15% more rounds
than the released rule on the two clearest changes. Near the margin every ARCI variant still runs far
longer than the tuned test.

## Predictions

- **The orchestrator (in the spec; paraphrased here).** A1's caps 15% to 25% below A0's: **not held**
  (15%, 11%, 5%). Two or three of A0's losses become trade-offs, no win: held (three; none). A1 passes the
  audit with rates closer to 2.5%: held. A2's caps no smaller for guesses 0.05 and 0.2, so A2 does not
  help: held. B4 passes the audit in most plans and breaks 2.5% in at least one: half held (it passed in
  one of three). Where B4 passes it is about as cheap as tuned P4: held (12.48 rounds each). Overall the
  spec expected A1 to help, with the third condition in doubt: **not held**; A1 met the third condition
  and failed the cap condition.
- **The research report's forecast.** "Caps fall 10% to 20%": two of three inside, one below. "Two or
  three losses become trade-offs, no win": held.

## What weakens this

- The 15% line is the orchestrator's choice, taken from the research report's proposal. A reader who
  values 5% to 12% fewer rounds could call A1 a small help; the price is a verdict that depends on a random
  number and an error rate nearer the limit.
- A variance-aware check, the third candidate from the research, was not simulated.
- A2 shows that an exact count can restore the right-verdict rate where ties are rare. A rule that chose
  between the count and the evidence by a registered guess of the tie rate was not tried. The reviewer of
  this page suggested one more cheap variant, not run: keep A2 and add the random bar (at 80) for runs
  still undecided at the cap.
- Forward 3 keeps Forward 1's head-to-head criteria but uses stricter interval and audit levels (more
  comparisons) and adds its own reading rule, so its outcomes are not row-for-row comparable with
  Forward 1's.
- Those of Forward 0 and 1: independent pairs, rivals tuned on ten cases, one statistic, the grid's
  weights. The proofs cited for the two checks were not re-derived here; the audit found no rate above the
  limit, which is not a proof.

## What is not claimed

Not that a second check should be added to ARCI. Not that no provable improvement exists: two were tried.
Not that the blind rival is unusable; it overshot by 0.25 and 0.20 points in two of three plans.
