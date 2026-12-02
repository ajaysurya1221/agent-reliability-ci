# Side-by-side 0, result: a fixed score test sized in hindsight decides earlier than ARCI

2 Dec 2026. Exploratory ([spec](SPEC.md), pushed as `c707f9b` before any rival rule ran). 14 campaigns.
An interim version with 13 was pushed as `39b0a35` while AgentDojo-2's B-REAL was still running; B-REAL
is now included. The other 13 campaigns' per-round rows are unchanged; AgentDojo-2's cost row changed
(N\* rose from 3 to 4, which turns B-CONTROL's verdict at N\* from PASS to undecided). Full tables:
[output/results.md](output/results.md), [output/results.json](output/results.json). Rerun: `sh run.sh`.

## Read this first

On the pass/fail pairs of 14 campaigns that ARCI ran and stopped, three rival rules from benchmark B1 were
recomputed. ARCI decided 12 of the 14.

- **Same verdicts.** On the same rounds (1 to R), the Tango score interval and the bootstrap gave ARCI's
  verdict in all 12. (The rivals leave out six errored pairs across five campaigns; ARCI counts an errored
  pair against PASS and against BLOCK.)
- **Tango's first decided round was earlier in all 12**: 57 rounds in total against ARCI's 125. ARCI's
  stopping round was 1.4 to 3.3 times Tango's first decided round. This is the best case for a fixed
  rule: its size is picked after seeing the data, which is not a valid test.
- **Looking early is not safe for Tango.** In 2 of the 12 its verdict went back to undecided after its
  first decision (the Claude plugin campaign at rounds 10, 11 and 17; B-CONTROL at round 4).
- **One campaign where Tango decided and ARCI did not.** Live-1's G-MIXED ran to its registered cap of 50
  rounds: ARCI INCONCLUSIVE, Tango BLOCK (first at round 34, interval at round 50 −0.150 to −0.104 against
  a threshold of −0.100, the margin being 1/10). The observed loss was 100 of 798 pairs, 12.5 points. AgentDojo-0's A-REAL was
  undecided under both at its cap of 30.
- **The confidence sequence decided in 0 of 14.**
- **The bootstrap first decided at round 1 in 8 of 14**, on 1 to 16 pairs, and changed its verdict later in
  4 campaigns. Its interval collapses to a point when every pair ties.

## Cost in rounds, per study

One round is one launch of each side. N\* is the largest of Tango's first decided rounds among the
campaigns of the study that ARCI decided: the smallest single size at which, in hindsight, each of them
had been decided at least once.

| Study | Campaigns | Fixed at N\* (hindsight) | ARCI, as run | Fixed at the registered caps |
|---|---:|---:|---:|---:|
| Live-1, Gemma | 3 | 24 (N\* 8) | 67 | 111 |
| Live-1, Claude plugin | 1 | 7 (N\* 7) | 23 | 60 |
| Live-3 | 3 | 33 (N\* 11) | 42 | 130 |
| AgentDojo-0 | 3 | 6 (N\* 2) | 38 | 65 |
| AgentDojo-1 | 1 | 7 (N\* 7) | 18 | 90 |
| AgentDojo-2 | 3 | 12 (N\* 4) | 17 | 65 |
| Total | 14 | 89 | 205 | 521 |

A fixed rule needs its size before the run. Sized in hindsight it would have cost 89 rounds;
sized at the caps these studies registered it would have cost 521. ARCI cost 205 with only a cap chosen
in advance. The two figures price two specific fixed plans; where a practical planner would land, inside
or outside that range, is not measured here.

At N\* a fixed Tango test leaves Live-1's G-MIXED and AgentDojo-0's A-REAL undecided, as ARCI did at
their caps. It also leaves AgentDojo-2's B-CONTROL undecided: N\* is round 4 there, the one round where
Tango's verdict on B-CONTROL had gone back to undecided, so even the hindsight size misses a campaign ARCI
decided. Two campaigns had stopped before N\* (Live-1 G-CONTROL at round 6, B-BREAK at round 2), so their
verdicts at N\* are not observed.

## Where ARCI is slow: pairs that all tie

No deterministic rule with level 1/40 on paired differences can PASS on all-tied pairs before 36 pairs at
margin 1/10 (72 at margin 1/20). ARCI's own plan needs more than twice as many pairs (84 against 36 on
AgentDojo); the table shows whole rounds:

| Suite | Floor, any valid rule | ARCI, all ties |
|---|---:|---:|
| 12 tasks, margin 1/10 (AgentDojo) | round 3 | round 7 |
| 16 tasks, margin 1/10 (Live-1) | round 3 | round 5 |
| 16 tasks, margin 1/20 (Live-3) | round 5 | round 11 |
| 6 tasks, margin 1/10 (Claude plugin) | round 6 | round 14 |
| 1 task, margin 1/10 (AgentDojo-1) | round 36 | round 79 |

The identical-copy checks tied on almost every pair (52 of 60 in A-CONTROL, 105 of 108 in B-CONTROL), so
this gap applies to them most directly (B-CONTROL: Tango at round 3 on 36 tied pairs, ARCI at round 9).
How much of the difference in stopping rounds the gap explains was not measured. On B-REAL, where
13 of 72 pairs favoured the new side and 7 the old, Tango first decided at round 4 and ARCI at round 6.

## Predictions

Written in the spec before running. Held: Tango earlier on the near-all-tie checks (rounds 2 and 3
against 5 and 9); breaks within one round (2 against 3, 1 against 2); the confidence sequence decides
none; the bootstrap passes at round 1 on all-tied first rounds; no saving for ARCI on AgentDojo against
N\*. The last prediction allowed a saving on Live-1 and Live-3 only under a condition; none was seen there
either.

## What weakens this

- First decided round and N\* are hindsight. No one could have run those sizes knowingly.
- The data stop where ARCI stopped, so "same verdicts" is biased toward agreement, and nothing is known
  about rounds ARCI never ran. The two campaigns that ran to their caps have complete data, though picking
  them out still depends on ARCI not having stopped.
- In B1's simulations at the margin, Tango's wrong-BLOCK rate and the bootstrap's wrong-PASS rate were
  above 2.5% in some settings; ARCI's were under it.
- 14 campaigns: 13 with one local Gemma model and one with a hosted Claude model; three of the suites
  share one harness.
- The runs inside AgentDojo-0, AgentDojo-1, Live-1 and Live-3 shared a model server; AgentDojo-1 found that
  such runs may not be independent.

## Changes after the spec

- The script reads ARCI's `<side>.snapshot.jsonl` when `<side>.jsonl` is absent (the Claude plugin
  campaign keeps only the snapshot; where both exist they are byte-identical in every campaign used).
- The column "fixed at the registered caps" (the sum of each campaign's `max_rounds`) was added after
  the first run, to show the other end of the range for a fixed plan.
- The first run did not pick up ARCI's all-ties round from `verdict.txt` (a pattern error); fixed
  before these tables.
- `run.sh` now reads AgentDojo-2's campaigns from their committed evidence and includes B-REAL.
- The git record holds the spec push and the result pushes. The first run, the pattern error and the
  timing of the added column are the orchestrator's account.

## What is not claimed

Not that ARCI is cheaper than a fixed test, and not that a fixed test is cheaper than ARCI in practice.
Not an error rate for any rule. The word for this page is recomputation.
