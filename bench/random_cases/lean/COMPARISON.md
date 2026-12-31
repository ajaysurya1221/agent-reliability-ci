# The rule in Lean against the rule in ARCI

The proof is about the rule in Lean. ARCI is a Python program. [`compare.py`](compare.py) plays the same
campaigns with both and compares every number. This is a test and no proof: it can miss a difference in a
campaign that it does not play.

**The result:** no difference in 15,048 campaigns and 12,000 single payments. Together they have 183,251
pairs and 936,469 bets. A bet here is one account in one pair. The program counts these numbers itself and
writes them into [`reference.json`](reference.json), with a SHA-256 of all inputs and answers of each
group. `check.sh` stops if one of them changes.

To repeat it after the build, from the root of the repository:

```bash
PYTHONPATH=src:. python -m bench.random_cases.lean.compare
```

It takes about one and a half minutes.

## What is compared

Lean gets the plan, the stakes and weights, the tickets, and each pair: the case, the order, the result and
the sign of an outage. It never gets an answer. After **each** pair, these must be equal:

- every balance, in all its digits,
- the number of pairs that were played, and of those that were lost,
- the verdict, or that there is none yet.

After the end of each campaign, Lean gets two more pairs. They must change nothing.

ARCI pays a whole group of pairs at once. To compare the balances inside a group too, a second set of ARCI's
accounts pays the same pairs one by one. At the end of the group, both sets must be equal.

## The groups

| Group | What it plays | Campaigns | Pairs | Bets |
| --- | --- | ---: | ---: | ---: |
| `own` | whole campaigns exactly as ARCI plays them, with its stakes, tickets, draws and search for outages | 1,600 | 66,351 | 398,106 |
| `made` | the same course of a campaign, but with 1 to 5 made-up accounts on each side and made-up tickets | 3,200 | 64,676 | 386,058 |
| `lost` | every pattern of lost pairs in 8 pairs, for groups of 1 to 8 pairs, and 0 to 4 that may get lost | 10,240 | 40,216 | 80,432 |
| `limits` | balances of exactly 40 times the start, and of one unit less | 8 | 8 | 16 |
| `payments` | single pairs, paid from made-up balances with made-up margins, stakes and tickets | | 12,000 | 71,857 |

Two more groups are not in these numbers:

- `page` has 19 requests that were worked out by hand from the contract. ARCI has no part in them. They have
  the four rows of its worked example, balances of exactly 40, the order of the verdicts, the wait before a
  PASS, groups, and lost pairs.
- `refused` has 14 plans and tickets that the contract does not allow, and one that it does. ARCI and Lean
  must refuse the same ones.

`own`, `made` and `payments` have all numbers of cases from 1 to 40. `own` and `made` have groups of 1 to 8
pairs. 20 kinds of made-up results take turns: nothing changed, some cases broken, everything a little
worse, pairs that get lost, or a service that goes down.

The margins are of many kinds. In `payments` there are 5,044 different ones. 1,491 of them are no multiple
of 1/10,000,000, so `D` is rounded. In `own` it is 146 of 198, and in `made` 221 of 305.

## How the campaigns end

| Verdict | `own` | `made` | `lost` | `limits` |
| --- | ---: | ---: | ---: | ---: |
| PASS | 465 | 550 | 1 | 1 |
| BLOCK | 159 | 159 | 0 | 3 |
| INCONCLUSIVE | 602 | 1,844 | 1,399 | 2 |
| ERROR | 374 | 647 | 8,840 | 2 |

In `own`, a PASS had to wait for a suspected outage at 137 ends of a group, and in `made` at 100.
Both sides had 40 at the same time at 6 ends of a group in `made` and at 4 in `limits`. Then the verdict is
BLOCK, unless there is an ERROR, which comes first. 7 of these 10 ended in BLOCK and 3 in ERROR.

## Can this comparison fail?

`compare.py` tests this in each run. It puts one mistake at a time into a copy of ARCI and plays again.
It stops if it does not notice one of them.

| Mistake in the copy | Answers that differ |
| --- | ---: |
| `kept` is rounded up | 968 of 1,000 |
| `won` is rounded up | 677 of 1,000 |
| the balance is rounded up | 978 of 1,000 |
| no cap | 368 of 1,000 |
| `D` of PASS is rounded down | 119 of 1,000 |
| `D` of BLOCK is rounded down | 181 of 1,000 |
| a lost pair counts as a tie | 220 of 1,000 |
| PASS comes before BLOCK | 5 of 13,440 |
| PASS does not wait | 41 of 13,440 |
| ERROR only after four lost pairs in a row | 364 of 13,440 |
| one lost pair less is allowed | 2,909 of 13,440 |
| the first pair may get lost | 4,382 of 13,440 |
| a wealth of exactly 40 is not enough | 2 of 8 |

We also did it the other way round, once and by hand: we changed one place at a time in a copy of
[Rule.lean](Cases/Rule.lean), built the program from it, and compared it with ARCI. All 15 changes were
noticed. Each of the three roundings was one of them.

## What is not compared

- **The search for outages.** ARCI says after each group if it suspects one or is sure. Lean gets this as
  an input.
- **The choice of the tickets and the draw from the seed.** Lean gets the tickets and the case. The theorem
  holds for all tickets.
- **The end of a group.** Lean is told where it is. In ARCI the groups follow from the plan.
- **Everything outside the rule:** how ARCI starts the runs, reads the results and writes its records.

## The program from Lean

The program is `.lake/build/bin/cases_rule`. It reads one request in each line and prints one answer.
[Main.lean](Main.lean) describes both. For example, this is the first row of the worked example in the
contract. The two balances stand behind their stakes:

```bash
echo 'B 3 1 10 1 5000000 72057594037927936 1 2000000 72057594037927936 4 3 3 3 1 1 1 1 1 0 3' |
  .lake/build/bin/cases_rule
```

It prints `87403192768227403 58956213303759219`.
