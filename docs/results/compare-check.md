# Does `arci compare` earn its place?

Result of 25 December 2026. [Registration](../../research/compare-check/REGISTRATION.md), [raw
counts](../../research/compare-check/results.json), [design record
0044](../design/0044-compare-saved-results.md)

**Yes, by the limits set before the run.** `arci compare` reads two saved results, tries each
missing grade both as the best and as the worst result, and says better, worse or cannot tell. It
was tried on 108,000 comparisons with made-up results, written to files the way real tools write
them. 76,000 of them count for the limits, next to public files. The others hold faults that leave
no mark in a file. Two simple scripts saw the same results. The plain script matches the tests by
name, averages what is graded and uses an exact sign test. The strict script does the same, but
refuses any gap.

## The limits

| Check | Found | Limit |
| --- | --- | --- |
| Reading | 76,000 of 76,000 read as made | met |
| False winners in the main answer | at most 0.8% (complete, 300 tests) | met |
| Reruns without --runs | 0 winners named | met |
| Against the plain script | 4 situations with at least 10 points fewer false winners: crash (25.4), gone from NEW (55.8), gone from both (56.0), failures rerun (14.2) | met |
| Against the strict script | 3 situations with at least 10 points more right answers: crash (33.5), gone from NEW (35.5), failures rerun (36.5) | met |
| Complete files | right answers, next to the plain script: 65% as many (60 tests, better), 64% as many (60 tests, worse), 99% as many (300 tests, better), 99% as many (300 tests, worse) | met |
| The second answer, a true loss | right answers, next to complete files: 96% as many (crash, 60 tests), 100% as many (crash, 300 tests), 91% as many (gone from NEW, 60 tests), 100% as many (gone from NEW, 300 tests) | met |
| The second answer, no change | at most 0.7% false winners | met |
| Public files | 12 of 12 as counted | met |
| Hidden grades | 330 of 330 ranges contain the full one, 55 pairs | met |

A false winner is a winner in a comparison where nothing changed on average, or the wrong one.
"Cannot tell" and a refusal are neither right nor false. Two rows compare right answers with those
of another method, so "96% as many" is not a chance of 96%. The tables below show how often each
method is right. Each of their cells holds 1,000 comparisons.

## False winners when nothing changed on average

The worse of two cases: no test changed, or half the tests got better and half got worse.

| Situation | Tests | `arci compare` | Plain script | Strict script |
| --- | ---: | ---: | ---: | ---: |
| complete | 60 | 0.7% | 2.3% | 2.3% |
| complete | 300 | 0.8% | 4.8% | 4.8% |
| crash | 60 | 0.4% | 27.0% | 0.0% |
| crash | 300 | 0.4% | 92.1% | 0.0% |
| gone from NEW | 60 | 0.4% | 60.5% | 0.0% |
| gone from NEW | 300 | 0.4% | 100.0% | 0.0% |
| judge down | 60 | 0.0% | 3.1% | 0.0% |
| judge down | 300 | 0.0% | 2.9% | 0.0% |
| gone from both | 60 | 0.0% | 60.5% | 0.0% |
| gone from both | 300 | 0.0% | 100.0% | 0.0% |
| never graded twice | 60 | 0.0% | 0.0% | 0.0% |
| never graded twice | 300 | 0.0% | 0.0% | 0.0% |
| check changed | 60 | 0.0% | 9.7% | 0.0% |
| check changed | 300 | 0.0% | 44.1% | 0.0% |
| failures rerun | 60 | 0.7% | 34.9% | 0.0% |
| failures rerun | 300 | 0.8% | 96.5% | 0.0% |
| three tests | 3 | 0.0% | 0.0% | 0.0% |

## Right answers when NEW is truly 20 points better or worse

| Situation | Tests | +20: `arci` | +20: plain | +20: strict | -20: `arci` | -20: second answer | -20: plain | -20: strict |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| complete | 60 | 37.4% | 57.6% | 57.6% | 35.6% | 35.6% | 55.3% | 55.3% |
| complete | 300 | 99.3% | 100.0% | 100.0% | 98.9% | 98.9% | 99.8% | 99.8% |
| crash | 60 | 33.5% | 89.9% | 0.0% | 0.0% | 34.3% | 3.6% | 0.0% |
| crash | 300 | 99.4% | 100.0% | 0.0% | 0.0% | 99.2% | 13.4% | 0.0% |
| gone from NEW | 60 | 35.5% | 98.1% | 0.0% | 0.0% | 32.3% | 0.4% | 0.0% |
| gone from NEW | 300 | 98.7% | 100.0% | 0.0% | 0.0% | 99.0% | 0.0% | 0.0% |
| judge down | 60 | 0.8% | 41.0% | 0.0% | 0.6% | 0.6% | 39.2% | 0.0% |
| judge down | 300 | 1.4% | 99.1% | 0.0% | 1.8% | 1.8% | 99.5% | 0.0% |
| gone from both | 60 | 3.6% | 98.3% | 0.0% | 0.0% | 0.0% | 0.3% | 0.0% |
| gone from both | 300 | 21.4% | 100.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| never graded twice | 60 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| never graded twice | 300 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| check changed | 60 | 0.0% | 14.5% | 0.0% | 0.0% | 0.0% | 75.6% | 0.0% |
| check changed | 300 | 0.0% | 64.1% | 0.0% | 0.0% | 0.0% | 100.0% | 0.0% |
| failures rerun | 60 | 36.5% | 91.7% | 0.0% | 32.7% | 32.7% | 4.7% | 0.0% |
| failures rerun | 300 | 99.4% | 100.0% | 0.0% | 99.2% | 99.2% | 12.8% | 0.0% |
| three tests | 3 | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |

The price of the safe answer is in this table. On complete files with 60 tests the plain script
finds a true change more often. When the failures of NEW crash or vanish, the first answer almost
never says "worse", because each missing grade could have been a pass. That is what the second
answer is for. When a judge fails on a quarter of the runs, `arci compare` almost never settles
anything.

## Faults that leave no mark

A judge that is down and saves a zero, a changed check without a version, a test gone from both
files without a list, a rerun that replaced the failed run. No reader of the file can see them, so
they did not decide. **They fool `arci compare` too.** False winners when nothing changed on
average:

| Situation | Tests | `arci compare` | Plain script | Strict script |
| --- | ---: | ---: | ---: | ---: |
| judge down, saved as zero | 60 | 10.6% | 22.0% | 22.0% |
| judge down, saved as zero | 300 | 69.7% | 89.8% | 89.8% |
| check changed, no mark | 60 | 2.8% | 8.7% | 8.7% |
| check changed, no mark | 300 | 22.4% | 44.2% | 44.2% |
| gone from both, no list | 60 | 38.5% | 60.3% | 60.3% |
| gone from both, no list | 300 | 99.9% | 100.0% | 100.0% |
| failures rerun, last one kept | 60 | 95.6% | 99.2% | 99.2% |
| failures rerun, last one kept | 300 | 100.0% | 100.0% | 100.0% |

## Real results: public Terminal-Bench submissions

These are 2,016 pairs of public submissions with 89 tests each and five runs per test, from the
[table of an earlier review](../../research/independent-review-2026-12/data/). The table holds 75
submissions, and 64 of them count here. Three ran each test only once. In eight, the checksum of at
least one test differs from the usual one. Two have more than five runs on some tests, and their
first five count. When missing grades are ignored, a test that one side has no grade for is left
out. That is at most 2 of the 89.

**Only 2.3% of these runs have no grade, and they could undo 146 of the 1,330 clear winners that you
get when you leave them out. That is 1 in 9.** Each pair was tried on its own, so the 146 cases
cannot all happen at once. Only 55 pairs have every grade. "Settled" means better or worse. All
three rows use the range of `arci compare`. No other tool was run.

| Missing grades are | Settled |
| --- | ---: |
| a reason to refuse the pair | 28 |
| ignored | 1,330, and the missing grades could undo 146 of them |
| counted both ways, as `arci compare` does | 1,184 |

- In 41 pairs, dividing all passes by all graded runs puts a different submission ahead than
  counting the passes does. `arci compare` settles 0 of them.
- The usual exact paired test, with missing grades at their worst, settles 1,368 pairs. That is 184
  more. It is exact when no test behaves differently, so that OLD and NEW could be exchanged within
  each test. It is not proven when only the average did not move, because some tests improved and
  others got worse.

**The gaps are uneven.** Three of the 64 submissions each lack more than a tenth of their grades.
Together they hold 311 of the 659 missing grades. Without them, fewer winners could be undone, and
in none of those pairs could the other side be ahead:

| Submissions compared | Pairs | Clear winners, gaps left out | Could be undone |
| --- | ---: | ---: | ---: |
| All 64 | 2,016 | 1,330 | 146, 1 in 9 |
| Without those three | 1,830 | 1,201 | 80, 1 in 15 |
| At most 10 of 445 grades missing on each side | 1,275 | 767 | 34, 1 in 23 |

**Undone means undecided.** However the gaps are filled, the other side becomes the clear winner in
none of the 146 pairs. In 13 of them it could be ahead. In the other 133 the winner stays ahead
however the gaps are filled, but no longer clearly if all of them go against it. If every missing
grade counts as a fail, 122 of the 146 winners stay and the other 24 become "cannot tell". I added
this and the table above after the run, on 25 December 2026.

The counts of pairs in the first table were known before the registration. They describe the
submissions as published, and they are not a ranking of the agents. The 95% is meant for one
comparison, planned in advance, of independent tests. Here the same rule describes 2,016 pairs that
share submissions.

**The leaderboard has its own rule.** [Its
website](https://github.com/harbor-framework/terminal-bench-docs/blob/0e45024155b459d1d50fb84f4733e30257bcb9a8/supabase/schema.sql#L878-L887)
counts a run without a grade as a fail after an agent timeout, a grader timeout, a permission error,
a missing reward file or an agent that exits with an error. It leaves out a run with any other
error. Of the 659 missing grades, that leaves out 476. 1,336 pairs then have a clear winner, and the
runs that are left out could undo 98 of them, 1 in 14, again each pair on its own. With this rule
and without the three submissions above, it is 37 of 1,208, 1 in 33.

The rule was checked against [the scores of 16 July
2026](https://web.archive.org/web/20260716155918/https://www.tbench.ai/leaderboard/terminal-bench/2.0),
saved in [a table](../../research/compare-check/leaderboard-2026-07-16.csv). It was applied to all
runs of each submission in the public data, and the results were compared with the rows. For 51 of
the 75 submissions the rule gives exactly the score and the standard error of a row. For 6 of them
neither side has a standard error, so only the score is compared. The others fit no row. For 28
submissions the score changes if every missing grade counts as a fail instead. With the rule 18 of
these fit a row. With every missing grade as a fail none does. I added this part on 26 December
2026. Before, this page said only that a benchmark can have its own rule. The current version of
Terminal-Bench counts a run with an error as zero.

## What was seen before, and what changed on the way

- A rough copy of the rules had met the simulated limits on 25 December 2026, before the
  registration.
- The test script had two trials with other seeds and 40 comparisons per cell. The first met every
  limit. The second missed one, on 60 complete tests, with 42% where half was needed.
- Four reviews of the command and of the script came before the first run. The faults they found
  were fixed first, and no number in a limit was changed. The Reading limit was reworded twice: it
  leaves out the faults that no file can show, and it checks the grades test by test.
- The run was done twice with the same seeds. The first, on commit
  [023474b2](https://github.com/ajaysurya1221/agent-reliability-ci/commit/023474b2), met every
  limit. Three more reviews then changed the advice, several refusals and one rule: a table without
  an `outcome` and without a `score` column is refused. So the whole run was repeated. This page
  shows the second run. Every count is the same as in the first.
- The narrowest limit was the second answer at 60 tests, when failures are gone from NEW: 91% where
  90% was needed.
- The made-up results are simple: pass or fail, one run per test, independent tests. Real tests can
  fail together, and then the 95% does not hold.

## Do it again

```sh
python -B research/compare-check/run.py all --out results.json
python -B research/compare-check/run.py judge results.json
python -B research/compare-check/page.py count
python -B research/compare-check/page.py write
```

The first command took 78 minutes with 9 workers. A slice of it runs in the test suite on every
change.
