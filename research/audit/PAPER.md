# Can We Trust AI Agent Evaluations?

A trial-level audit of repeatability, drift and regression detection

ARCI Research · Maintained by Ajay Surya Senthilrajan · Working paper · 19 December 2026

## What five attempts can tell us

Two ForgeCode submissions each passed 364 of 445 trials. They earned different scores on 24 tasks. Across 72 submissions to Terminal-Bench 2.0, we found that errors, the order of attempts and the choice of which tasks to compare all affected what the scores could tell us.

<!-- figure:distribution -->

**The central finding** Across the 180 pairs whose observed scores differed by less than two percentage points, two approximate 95% intervals for each gap included zero. One treated the tasks as fixed. The other treated them as a sample. Neither analysis establishes that the systems are equivalent.

The median disagreement between two graded attempts on the same task was 14.58% across submissions. Three of 72 submissions showed differences across graded attempt ranks after adjusting for all 282 timing tests. Timeouts sometimes earned passing grades. An audit should expose those choices before anyone reads a score change as a regression.

### Scope

We reanalysed public records for 89 tasks. The pairs reuse submissions, and the leaderboard did not randomly assign the systems. This study cannot identify a model effect or estimate an industry-wide failure rate. We made no live calls. All results are retrospective.

---

## Which trials count?

We began with the 32,803 rows in the review's compressed extraction from the public Terminal-Bench 2.0 leaderboard. We rebuilt the 18-column CSV from the pinned Git snapshot and matched every byte before compression. ARCI's Harbor reader agreed on all 32,803 grades and timeout indicators. We cannot verify unpublished retries or the conditions in which the original agents ran.

| Stage | Submissions | Trials |
|---|---:|---:|
| Extracted snapshot | 75 | 32,803 |
| Insufficient repeats, excluded | 3 | 267 |
| Later attempts beyond five, excluded | 2 affected | 496 |
| Primary analysis | 72 | 32,040 |

### Reconstructing the panel

We normalized the task prefix and one alternate spelling of install-windows-3.11. We selected the first five starts for each submission and task, breaking ties by trial and job. We treated timestamps without offsets as UTC. A rank is the attempt number within a task. Two attempts with the same rank may have run hours apart. Twenty-six submissions span multiple jobs.

We recorded 20,092 passes, 11,050 failures and 898 missing rewards. Among the 32,040 selected attempts, 4,306 had an agent timeout. Of those, 3,523 failed, 688 passed and 95 lacked a reward. A timeout can occur after a useful action. Its grade needs context from the verifier. The CSV records 4,646 nonzero costs. The source also contains 197 explicit zeros exported as blanks. The remaining 27,197 selected trials lack costs, so the snapshot cannot support a total-cost comparison.

### How often did repeats disagree?

For each submission we summed passes times failures within tasks, then divided by the sum of the numbers of graded pairs. The median was 14.58%. Counting all missing grades as nonpasses raised it to 15.06%. Restricting to the 64 submissions sharing the largest task checksum signature gave 14.58% on graded pairs. Among the 46 single-job submissions the median was 14.87%.

**Interpretation** An observed disagreement rate depends on the mix of easy and hard tasks and on which grades survive. Use it to design a fresh pilot. Do not transport this number to a new task suite without measuring it there.

---

## The difference behind a tie

On the same 89 named tasks, ForgeCode with GPT-5.4 scored higher than the Opus 4.6 submission on 11 tasks and lower on 13. Twenty-four changed scores sound striking. How many changes would we expect from repeat variation alone?

<!-- figure:forge -->

We held the ten recorded grades per task fixed and split them uniformly into two groups of five. Conditional on the pooled success count, one group's successes follow a hypergeometric law. We convolved those masses with integer arithmetic, independently across tasks. All 890 grades matched the two repository fixtures.

The count of changed tasks has a one-sided tail of 0.0682. The sum of absolute differences in pass counts has a tail of 0.00000154. These are two exploratory questions about a retrospectively selected pair. They assume arm labels can be exchanged within each task. The systems ran on different days. A time effect, a grader change or a model change could all produce a difference.

### From two submissions to 2,556 comparisons

We ranked by observed pass counts, counting errors as nonpasses for scores, and formed every unordered pair. Seventeen pairs tied. Of the 71 adjacent gaps, 15 were zero. The median adjacent gap was 0.45 points. A one-look normal heuristic with multiplier 1.96 + 0.84 gives continuous sample-size estimates with a median of 216 attempts per task per arm for the 56 positive gaps, or 419 when ties are assigned infinite cost. Those estimates depend on noisy observed gaps.

**Missing grades matter** Allowing each missing grade to be either pass or fail put zero within the possible score gap for 215 comparisons. That range addresses missingness alone. It excludes sampling uncertainty.

---

## What changes with time?

A trend in pass counts can reflect a change in grades or a change in how often a grade is missing. We measured both. Across the five attempt ranks, missing rewards numbered 91, 138, 175, 272 and 222. The mean graded pass rates across submissions stayed between 64.2% and 64.8%. Aggregation can conceal individual patterns.

<!-- figure:errors -->

| Diagnostic | Tested | Nominal | Family Holm | All Holm |
|---|---:|---:|---:|---:|
| Round, missing as nonpass | 72 | 12 | 6 | 6 |
| Round, graded slots fixed | 72 | 10 | 3 | 3 |
| Success clustering in time | 71 | 8 | 5 | 4 |
| Timeout clustering in time | 67 | 4 | 0 | 0 |

### How the tests work

We permuted attempt records independently within each task, preserving the observed schedule. For the graded test we kept missing positions fixed. Round tests compare the dispersion of success rates across ranks. Time tests look for positive lag-one association after removing task means. We excluded undefined lag statistics. Each tail uses 9,999 seeded permutations, counts ties and adds one to numerator and denominator.

Nominal counts use p below 0.05. Holm-adjusted counts use at most 0.05, within each row and across all 282 tests. Three graded flags remained among 46 single-job submissions using the original global correction. Restricting instead to the 64 matching signatures left two.

**Limits** The tests require exchangeability under the particular rearrangement. A flag cannot separate server state, session boundaries, scheduling and grader changes. An absence of flags cannot certify independence. A randomized server experiment would need separate registration and fresh sessions.

---

## When a decision stops early

We replayed the pair-mode rule at completed rounds. At a ten-point margin, PASS supports a loss smaller than ten points, BLOCK supports a loss larger than ten points, and INCONCLUSIVE leaves that boundary unresolved. A smaller regression can still satisfy the PASS criterion. These saved runs had no prospective registration.

<!-- figure:replay -->

| Higher score first | PASS | BLOCK | Inconclusive | Error |
|---|---:|---:|---:|---:|
| Two points | 2 | 1,238 | 306 | 1,010 |
| Five points | 4 | 1,038 | 389 | 1,125 |
| Ten points | 130 | 758 | 391 | 1,277 |
| Ten points, reversed | 2,135 | 0 | 0 | 421 |

The default stops if more than five pairs contain an error over the five rounds. It scores each such pair against each directional claim. A comparison may stop before later errors. Orienting the arms by observed score changes when it stops. Under equal weight on both orientations the error fraction was 33.2%. Matching checksums gave 965 errors in 2,022 higher-first comparisons, versus 312 in 534 with different signatures.

Removing the cutoff while still scoring errors conservatively changed 250 of the 1,277 error stops into decisions. The other 1,027 ended inconclusive. The equivalent full-error allowance fails the released planner's reachability check. This sensitivity analysis cannot justify bypassing that check.

### Same submission on both sides

We compared attempts 1 and 2 against 3 and 4. The ten-point replay gave 25 PASS, 14 INCONCLUSIVE, 33 ERROR and zero BLOCK. Interleaving attempts gave 23, 16, 33 and zero respectively. The splits reuse data. Even under an idealized independent common risk, zero events in 72 trials gives a one-sided 95% upper bound of 4.08%. The comparison cannot certify a 2.5% error rate.

---

## Reproduce and interpret the results

### What the close scores support

For each arm and task with k successes among five attempts, we estimated the variance of its pass count by k(5 - k)/4. For a fixed suite we added the independent variances and divided the resulting standard deviation by 445. For sampled tasks we used the standard error across 89 per-task score differences. Each approximate interval used 1.96 standard errors on either side of the observed difference.

| Observed gap in points | Pairs | Fixed excludes zero | Sampled excludes zero |
|---|---:|---:|---:|
| Below 2 | 180 | 0 | 0 |
| 2 to below 5 | 258 | 131 | 3 |
| 5 to below 10 | 415 | 414 | 258 |
| At least 10 | 1,703 | 1,703 | 1,701 |

These normal approximations can misbehave at extreme rates. They omit dependence, selection by observed score, repeated inspection and multiple comparisons. We count positive lower endpoints with positive standard errors. These counts have no anytime interpretation.

### Reproduction record

Run python -B -m research.audit from a checkout containing this study to rebuild the tables in memory and check their bytes. Run python -B -m research.audit.recount to repeat the extraction from the CSV and verify verdicts and stopping rounds using independent integer arithmetic. Both analyses use the same CSV. The separate upstream verifier checks its extraction against 33,121 Git blobs. The second also checks the conditional ForgeCode calculation. The permutation tables use one implementation and a separate small reference test.

[Leaderboard dataset and revision](https://huggingface.co/datasets/harborframework/terminal-bench-2-leaderboard/tree/572b2614be2c0cb2527e14f5b1e4026f1072e6c1) · [Review and extracted CSV](https://github.com/ajaysurya1221/agent-reliability-ci/tree/654d88320c2f52255b103f4a6569a09f184bf1b1/research/independent-review-2026-12) · [ARCI source](https://github.com/ajaysurya1221/agent-reliability-ci)

The source extraction is attributed to the Terminal-Bench 2.0 leaderboard, Apache-2.0. The accompanying repository contains the full analysis, pair tables, seed convention, scope corrections and limitations. This working paper is pending independent review. No release authorization follows from these results.
