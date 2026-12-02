# Side-by-side 0, interim result: a fixed score test sized in hindsight decides earlier than ARCI

2 Dec 2026. Exploratory ([spec](SPEC.md), pushed as `c707f9b` before any rival rule ran). 13 campaigns;
AgentDojo-2's B-REAL was still running and is added when it ends. Full tables:
[output/results.md](output/results.md), [output/results.json](output/results.json). Rerun: `sh run.sh`.

## Read this first

On the pass/fail pairs of 13 campaigns that ARCI ran and stopped, three rival rules from benchmark B1 were
recomputed. ARCI decided 11 of the 13.

- **Same verdicts.** On the same data (rounds 1 to R), the Tango score interval and the bootstrap gave
  ARCI's verdict in all 11.
- **Tango's first decided round was earlier in all 11**: 53 rounds in total against ARCI's 119. ARCI's
  stopping round was 1.4 to 3.3 times Tango's first decided round. This is the best case for a fixed
  rule: its size is picked after seeing the data, which is not a valid test.
- **Looking early is not safe for Tango.** In 2 of the 11 its verdict went back to undecided after its
  first decision (the Claude plugin campaign at rounds 10, 11 and 17; B-CONTROL at round 4).
- **One campaign where Tango decided and ARCI did not.** Live-1's G-MIXED ran to its registered cap of 50
  rounds: ARCI INCONCLUSIVE, Tango BLOCK (first at round 34, interval at round 50 −0.150 to −0.104 against
  a margin of −0.100). The observed loss was 100 of 798 pairs, 12.5 points. AgentDojo-0's A-REAL was
  undecided under both at its cap of 30.
- **The confidence sequence decided in 0 of 13.**
- **The bootstrap first decided at round 1 in 8 of 13**, on 6 to 16 pairs, and changed its verdict later in
  4 campaigns. Its interval collapses to a point when every pair ties.

## Cost in rounds, per study

One round is one launch of each side. N\* is the single Tango size that, in hindsight, decides every
campaign of the study that ARCI decided.

| Study | Campaigns | Fixed at N\* (hindsight) | ARCI, as run | Fixed at the registered caps |
|---|---:|---:|---:|---:|
| Live-1, Gemma | 3 | 24 (N\* 8) | 67 | 111 |
| Live-1, Claude plugin | 1 | 7 (N\* 7) | 23 | 60 |
| Live-3 | 3 | 33 (N\* 11) | 42 | 130 |
| AgentDojo-0 | 3 | 6 (N\* 2) | 38 | 65 |
| AgentDojo-1 | 1 | 7 (N\* 7) | 18 | 90 |
| AgentDojo-2 (two of three) | 2 | 6 (N\* 3) | 11 | 35 |
| Total | 13 | 83 | 199 | 491 |

A fixed rule needs its size before the run. Sized perfectly in hindsight it would have cost 83 rounds;
sized at the caps these studies registered it would have cost 491. ARCI cost 199 without a size chosen
in advance. Where a careful planner would land between 83 and 491 is not measured here.

At N\* a fixed Tango test leaves Live-1's G-MIXED and AgentDojo-0's A-REAL undecided, as ARCI did at
their caps. Two campaigns had stopped before N\* (Live-1 G-CONTROL at round 6, B-BREAK at round 2), so
their verdicts at N\* are not observed.

## Where ARCI is slow: pairs that all tie

No rule with level 1/40 can PASS on all-tied pairs before 36 pairs at margin 1/10 (72 at margin 1/20).
ARCI's own plan needs more than twice that:

| Suite | Floor, any valid rule | ARCI, all ties |
|---|---:|---:|
| 12 tasks, margin 1/10 (AgentDojo) | round 3 | round 7 |
| 16 tasks, margin 1/10 (Live-1) | round 3 | round 5 |
| 16 tasks, margin 1/20 (Live-3) | round 5 | round 11 |
| 6 tasks, margin 1/10 (Claude plugin) | round 6 | round 14 |
| 1 task, margin 1/10 (AgentDojo-1) | round 36 | round 79 |

Temperature-0 agents tie on almost every pair, so this gap is most of the difference seen above on the
identical-copy checks (B-CONTROL: Tango at round 3 on 36 tied pairs, ARCI at round 9).

## Predictions

Written in the spec before running. Held: Tango earlier on the near-all-tie checks (rounds 2 and 3
against 5 and 9); breaks within one round (2 against 3, 1 against 2); the confidence sequence decides
none; the bootstrap passes at round 1 on all-tied first rounds; no saving for ARCI on AgentDojo against
N\*. Not held: no saving for ARCI against N\* on Live-1 or Live-3 either.

## What weakens this

- First decided round and N\* are hindsight. No one could have run those sizes knowingly.
- The data stop where ARCI stopped, so "same verdicts" is biased toward agreement, and nothing is known
  about rounds ARCI never ran. Only the two campaigns that ran to their caps are free of this.
- In B1's simulations Tango and the bootstrap were slightly over the 2.5% error level at the margin;
  ARCI was under it.
- 13 campaigns, small local models and one Claude plugin run; three of the suites share one harness.
- The runs inside AgentDojo-0, AgentDojo-1, Live-1 and Live-3 shared a model server; AgentDojo-1 found that
  such runs may not be independent.

## Changes after the spec

- The script reads ARCI's `<side>.snapshot.jsonl` when `<side>.jsonl` is absent (the Claude plugin
  campaign keeps only the snapshot; where both exist they are byte-identical in every campaign used).
- The column "fixed at the registered caps" (the sum of each campaign's `max_rounds`) was added after
  the first run, to show the other end of the range for a fixed plan.
- The first run did not pick up ARCI's all-ties round from `verdict.txt` (a pattern error); fixed
  before these tables.

## What is not claimed

Not that ARCI is cheaper than a fixed test, and not that a fixed test is cheaper than ARCI in practice.
Not an error rate for any rule. The word for this page is recomputation.
