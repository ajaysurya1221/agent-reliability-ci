# Apex results: a wider lead, the historical guard cleared, and a remaining deficit without swaps

**The selected policy passed both registered requirements. Keep it in research.**
The scored run drew 99,600,000 fresh paired campaigns from the laws the policy was fitted
on. On the 25,920,000 that fall on the 432 near-margin alternatives it made the correct
decision **24.92%** of the time against **20.62%** for agentstats K10. The lead is
**4.31 points** with a simultaneous lower bound of **4.27**. The previous policy scored
+3.48 on the same draws. All **144 of 144** historical settings cleared the one-point
guard; the previous policy missed one again. The largest mean cost bound is 19.76 launches
against a limit of 20, the 41-launch cap held and all 648 directional checks passed.

**The lead still depends on the workload mix.** Without balanced swaps K10 leads by
**2.10 points** (previous policy: 2.99), and it is ahead in 161 of those 216 settings.
The three registered targets for that gap were missed.

**Part of that deficit is a difference in error rates; how much is not settled.** With
independent task draws, plain K10 passes a regression at the exact margin up to 3.25% of
the time at 100 tasks, where ARCI's contract allows 2.5%, and up to 2.84% at 200 tasks,
where it allows 1.39%. It is above the bound in 20 of 92 such settings. No error-matched
comparator is a valid procedure, and the answer depends on the comparator. On the
registered supplement, which also tightens K10's BLOCK side beyond the contract, the
selected policy leads without swaps by 3.40 points. With each direction held to its own
bound, an unregistered recomputation, the lead is 2.11. With K10 held to 2.5% at 200
tasks, the selected policy still trails there by 1.45. The limits study, holding each
panel to 2.5% separately, put K10's excess error at about 0.6 of the previous policy's
3.1-point deficit (section 5).

**Outside the fitted family the picture is worse.** On the registered out-of-family
summary K10 leads by 1.08 points. With 2% of outcomes missing ARCI decides almost
nothing. The 20-launch mean fails in 29 of 236 cells (section 5).

This study is offline simulation on synthetic laws and replayed historical panels, the
same family the policies were fitted on. It changes no public command, version or
default. Production and live use stay closed.

Rates are percent of campaigns. Gaps are percentage points, ARCI minus K10 unless stated.
"Lower" is the simultaneous one-sided lower bound of the [protocol](APEX_PROTOCOL.md).
Every scored number in sections 2 to 5 is read from [the results file](apex_results.json),
which [the summary](apex_summary.py) rebuilds from the scored, precision and
out-of-family packs, or is recomputed from the packs' integer counts. The recomputed
figures are the per-direction line, K10's error rates by layout and its count of settings
above the bound, the inconclusive rates, the 1/40 cost counts and the per-cell
out-of-family counts. Section 1 reads [the choice](apex_choice.json), the audit receipt
and the registrations. The full tables are in
[the rendered tables](apex_notes/results-tables.md). Independent checkers recomputed the
tables and the recomputed figures from the packs, in two rounds. Their reports list each
finding and the fix it asked for: [first round](apex_notes/reports/verify-results.md),
[second round](apex_notes/reports/verify-results-2.md).

## 1. What was tested

The program began with an [independent review](APEX_REVIEW.md) of the previous study and
a [limits study](APEX_LIMITS.md). Three prototypes followed on tuning streams, which are
not evidence. Two were rejected: a jointly controlled stake and stopping rule, and a
size-free redesign that read 6.4 points below the previous policy on the 432 alternatives
and still exceeded a mean of 20 launches on laws outside its tuning family. One survived:
a refit of when a campaign retires as inconclusive.

All 37 [locked candidates](apex_stop_lock.json) keep the previous policy's stakes,
forecaster, shifts and capitals. They differ only in retirement, which freezes both
wealths, so the directional bounds are unchanged. There are three kinds.

- `slack_stop`: the [previous policy](slack_stop.py), unchanged.
- `shift(e,l)`: the previous policy with every retirement cut raised by e at the early
  looks and l at the late looks. No fitted number.
- `plus(e,l)`: the refit, with the same two shifts. It adds 1,140 fitted integers per
  design to the previous policy's roughly 6,200. Its builder also made one table edit per
  design after fitting, set about 20 hyperparameters by judgment and overrode its own
  selection script at 100 tasks and 3 points
  ([report](apex_notes/reports/work-family2.md)).

The [exact audit](apex_oracle.json) replayed 6,216 campaigns in rational arithmetic over
all candidates with 0 mismatches. A second replay, written separately by the checker and
sharing only the previous policy's stake and forecast functions, agreed on 26,640 more
([report](apex_notes/reports/verify-build-policy.md)).

### Selection

The [registered rule](APEX_PROTOCOL.md#selection-rule-fixed-16-december-2026) ranked 7,200
maps on 21,680,000 selection campaigns, plus 12,920,000 second-stage campaigns on 19
historical settings near the guard limit. The [choice](apex_choice.json):

| Design (tasks:margin) | Selected | Peak cost | Gap on the alternatives | Gap without swaps |
|---|---|---:|---:|---:|
| 100:2 | `plus(3,5)` | 19.557 | +3.09 | −1.44 |
| 100:3 | `plus(6,-12)` | 19.582 | +6.18 | −1.09 |
| 200:2 | `plus(2,-3)` | 19.507 | +2.30 | −4.08 |
| 200:3 | `plus(8,-6)` | 19.502 | +5.45 | −2.37 |

The map passed every criterion: peak cost 19.582 (limit 19.75), +4.32 on the 432 (limit
+0.60), worst historical lower bound −0.438 (limit −0.45), weakest endpoint +0.95 (limit
+0.15). Its gap without swaps was −2.08. The previous policy's map failed criterion 3 by
0.58 points and ranked last of the 7,200. No selection draw enters the scored estimates.

Three things about this selection are worth knowing.

- **Criterion 3 passed by 0.012 points.**
- **The rule picked expensive candidates.** In three designs the selected candidate has
  the highest peak cost in its list, and in the fourth the second highest.
- **At 100 tasks and 3 points the fitted integers add nothing measurable.** The unfitted
  `shift(5,14)` read +6.19 on the alternatives and −1.11 without swaps there, against
  +6.18 and −1.09 for the selected `plus(6,-12)`. The map with that one swap ranked second,
  0.007 points behind on the deciding criterion.

### Chronology

Each registration was committed and pushed before its randomness existed. The seed is
SHA-256 of the registration digest followed by the drand round's randomness. The checkers
confirmed all five seeds against the public beacon.

| Phase | Registration | drand round | Pushed (UTC) | Latest round at push | Campaigns |
|---|---|---:|---|---:|---:|
| Selection | `a70a04dddd6a` | 6734240 | 16 Dec 21:42:37 | 6734211 | 21,680,000 |
| Second stage | `09fa6af75743` | 6734294 | 16 Dec 22:11:32 | 6734269 | 12,920,000 |
| Scored | `37176f1fe73d` | 6734337 | 16 Dec 22:31:36 | 6734309 | 99,600,000 |
| Precision | `e933838c134d` | 6734338 | 16 Dec 22:31:36 | 6734309 | 9,000,000 |
| Out of family | `d5281a02d388` | 6734339 | 16 Dec 22:31:36 | 6734309 | 4,720,000 |

The times are GitHub's push record for the branch. Each round was 25 to 30 rounds ahead of
its push. The precision and out-of-family runs started 73 and 76 minutes after their
rounds, once the scored pack was complete; their seeds were already fixed by the pushed
registrations. There was one scored run, with no extension and no rerun.

## 2. Fresh head-to-head

Three legs scored the same draws: the selected map, the previous policy and K10
(agentstats 0.14.0, ten runs per arm, one look). The registered inference applies to the
selected map against K10. Comparisons with the previous policy are descriptive.

| 432 alternatives | Selected | K10 | Gap | Lower | Mean launches | Previous policy gap |
|---|---:|---:|---:|---:|---:|---:|
| All | 24.92% | 20.62% | +4.31 | +4.27 | 18.00 | +3.48 |
| Without swaps (216) | 26.95% | 29.05% | −2.10 | −2.15 | 18.00 | −2.99 |
| With swaps (216) | 22.90% | 12.18% | +10.71 | +10.66 | 18.00 | +9.94 |

Of 25,920,000 campaigns on the alternatives, the selected map decided 6,460,262 correctly
and K10 5,344,136. The selected map was inconclusive on 75.04% (previous policy 75.87%,
K10 79.30%). It issued a wrong direction on 0.039%, the previous policy on 0.037% and K10
on 0.084%. Without swaps the rates are 0.053% for the selected map and 0.145% for K10;
with swaps they are 0.025% and 0.023%. K10 always uses 20 launches.

The selected map led in 271 of the 432 settings, 256 of them with a positive lower bound.
K10 led in 161, all without swaps. The largest deficit was 11.57 points (lower −12.51), at
200 tasks, 3 points and a loss of 0.75 × margin. On the 288 alternatives closest to the
margin the gap was +2.48 (lower +2.44): −1.70 without swaps and +6.65 with them.

The previous policy's figures on these draws (+3.48, −2.99, +9.94, one historical miss)
match its own study (+3.48, −2.99, +9.95, one miss), so that result replicates.

### By loss, design and size

| Group | All | Without swaps | With swaps | Previous, without swaps |
|---|---:|---:|---:|---:|
| Loss 0.5 × margin | +7.96 | −2.91 | +18.84 | −4.40 |
| Loss 0.75 × margin | +0.96 | −4.40 | +6.32 | −4.99 |
| Loss 1.25 × margin | +3.99 | +1.01 | +6.98 | +0.42 |
| 100 tasks, 2 points | +3.09 | −1.49 | +7.67 | −2.19 |
| 100 tasks, 3 points | +6.17 | −1.07 | +13.42 | −2.05 |
| 200 tasks, 2 points | +2.28 | −4.10 | +8.66 | −5.01 |
| 200 tasks, 3 points | +5.43 | −2.39 | +13.25 | −3.41 |
| 100 tasks | +4.63 | −1.28 | +10.54 | −2.12 |
| 200 tasks | +3.85 | −3.25 | +10.95 | −4.21 |

The three layouts agree: +4.27 taskwise, +4.31 with half the rounds shared and +4.35 with
whole rounds replayed.

### Against the previous policy

| Group | Selected | Previous | Gap | Lower | Launches, selected | Launches, previous |
|---|---:|---:|---:|---:|---:|---:|
| All 432 | 24.92% | 24.09% | +0.83 | +0.82 | 18.00 | 17.33 |
| Without swaps | 26.95% | 26.06% | +0.89 | +0.87 | 18.00 | 17.40 |
| With swaps | 22.90% | 22.12% | +0.77 | +0.75 | 18.00 | 17.26 |

These lower bounds use the registered per-test level but lie outside the registered
family. They are descriptive. The gain costs 0.67 launches on average. On the alternatives
the selected map is ahead in every design and at every loss level, by +0.48 to +1.49
points, and in every one of the 432 settings.

### Swap share

The headline weights swap and no-swap workloads equally. The lead is linear in the swap
share.

| Swap share | 0% | 10% | 20% | 30% | 50% | 100% |
|---|---:|---:|---:|---:|---:|---:|
| Selected gap | −2.10 | −0.82 | +0.46 | +1.74 | +4.31 | +10.71 |
| Previous gap | −2.99 | −1.70 | −0.40 | +0.89 | +3.48 | +9.94 |

The selected map leads when at least 16.4% of workloads carry balanced swaps. The previous
policy needed 23.1%.

## 3. Requirements

| Requirement | Selected map | Previous policy, same draws |
|---|---|---|
| Lower bound on the 432 above 0 | +4.27, pass | +3.44, pass |
| Mean cost bound at most 20 in all 1,084 settings | largest 19.76, pass | largest 19.40, pass |
| Largest observed mean cost | 19.56 | 19.32 |
| 41-launch cap | pass | pass |
| 648 directional limits | 0 misses, worst at 0.81 of its limit | 0 misses, worst at 0.79 |
| 144 historical guards | **0 misses** | 1 miss |
| 12 historical endpoints | all positive, weakest +0.92 (lower +0.86) | all positive, weakest +0.70 |
| Primary requirement | **pass** | pass |
| Historical requirement | **pass** | **fail** |

The spot check redrew 14 settings and matched 1,320,000 replications exactly
([log](apex_notes/run-spot-check.log)). A checker repeated it independently with the same
result.

### Historical settings

On the 144 historical settings together the selected map scored 93.15% against 89.28% for
K10 (+3.88, lower +3.86). It was ahead in 111 settings, level in 19 and behind in 14. The
weakest are unchanged-candidate settings where both methods are right more than 99.6% of
the time.

| Setting | Selected | K10 | Gap | Lower | Previous gap |
|---|---:|---:|---:|---:|---:|
| `primary/oa-tool/200/3/identical` | 99.64% | 99.94% | −0.291 | −0.366 | −0.526 |
| `transfer/an-tool-from401/100/3/identical` | 99.73% | 100.00% | −0.264 | −0.331 | −0.364 |
| `transfer/oa-tool-from201/200/3/identical` | 99.75% | 99.99% | −0.241 | −0.306 | −0.429 |
| `transfer/oa-tool-from201/100/2/identical` (the old miss) | 73.99% | 73.76% | +0.230 | −0.115 | −0.860 |

The old miss moved from −0.860 (lower −1.209, fail) to +0.230 (lower −0.115). It is also
the most expensive setting, at 19.56 launches.

**The selected map is not better than the previous policy everywhere.** It is ahead in
103 historical settings, level in 20 and behind in 21. The largest losses are −0.142
(`challenge/oa-tool/200/3/swap75`), −0.122 (`challenge/an-tool/100/2/swap50`) and −0.114
(`challenge/oa-tool/200/3/swap50`). None is near the guard against K10.

## 4. Goals against outcomes

The goals were stated before any draw. Three were met and four were missed.

| Goal | Target | Outcome | |
|---|---|---|---|
| Lower gap on the 432 | above 0; aim at least +3.44 | +4.27 | met |
| Gap without swaps, 100 tasks | at least −0.5; stretch 0 | −1.28 | **missed** |
| Gap without swaps, 200 tasks | halved from −5.03 and −3.41 | −4.10 and −2.39 | **missed** |
| Gap without swaps, all 216 | −1.5 or better | −2.10 | **missed** |
| Historical guard | 144 of 144, all endpoints positive | 144 of 144, all positive | met |
| Cost, cap, 648 directional limits | pass | pass | met |
| Size-free variant level with the previous policy out of family | at least level on average | no such candidate survived | **missed** |

Expectations registered with the candidates, against outcomes:

| Expectation | Outcome |
|---|---|
| +4.0 to +4.6 on the 432 | +4.31 |
| −1.9 to −2.4 without swaps | −2.10 |
| About −0.2 at the old miss | +0.23; the expectation was too low |
| 144 of 144 | met |
| About level with error-matched K10 at 100 tasks on independent draws | +2.02 on the registered line, +1.25 per direction (not registered); too low |
| −1.5, −1.1, −4.1 and −2.4 without swaps by design | −1.49, −1.07, −4.10, −2.39 |
| Criterion 3 may fail by a small amount at 100 tasks and 3 points | it passed |
| 1/40 line above a mean of 20 launches, 20.3 to 21.5 | 21.29 |

## 5. Supplements

None of these enters the scorecard, the selection or any goal.

### K10 held to the contract's error bounds

K10 has no error contract. At the exact margin with independent task draws its worst
false PASS rate on the scored draws was 3.25% (100:2), 3.02% (100:3), 2.84% (200:2) and
2.75% (200:3). The contract allows ARCI 2.5% at 100 tasks and 1.39% at 200 tasks. K10 was
above that bound in 20 of 92 such settings (10 of 28 at 100 tasks and 10 of 20 at 200
tasks), all of them task-level resamples of historical panels. On the 44 synthetic
settings its false PASS rate is at most 0.04%. Its worst false BLOCK rate was 2.32% at 100
tasks, inside the 2.5% bound, and 2.30% at 200 tasks, above the 2.0% bound in 4 of 42
settings. The selected map's worst rates in these settings were 1.62% and 0.95% for false
PASS and 1.57% and 1.35% for false BLOCK.

**The registered line.** One critical value per design, raised until K10's worst false
PASS rate on the selection draws meets the contract's bound, then applied to the scored
draws. The values are 2.103, 2.088, 2.287 and 2.295, against 1.96. The registered code
applies the raised value to both directions. That also lowers K10's worst false BLOCK rate
to between 0.95% and 1.63%, well below what the contract allows, so this line is harder on
K10 than the contract is.

**Per direction.** A recomputation from the scored pack that holds each direction to its
own bound: the registered value on the PASS side, 1.96 on the BLOCK side at 100 tasks and
the registered 2.5% value on the BLOCK side at 200 tasks (worst false BLOCK 1.95%). It was
not registered. The BLOCK value at 200 tasks is borrowed from the second registered line,
and its 1.95% is checked on the scored draws themselves, not set on the selection draws.
The script is
[in the notes](apex_notes/matched_per_direction.py), and a checker and I both ran it.

| Without swaps | Plain K10 | Registered line | Per direction (not registered) | Previous policy, per direction |
|---|---:|---:|---:|---:|
| 100 tasks (126 settings) | −1.28 | +1.88 | +1.11 | +0.27 |
| 200 tasks (90 settings) | −3.25 | +5.54 | +3.52 | +2.55 |
| All 216 | −2.10 | +3.40 | +2.11 | +1.22 |
| Independent task draws, 100 tasks (42) | −1.13 | +2.02 | +1.25 | +0.41 |
| Independent task draws, 200 tasks (30) | −3.80 | +5.01 | +2.97 | +2.00 |

**K10 at 2.5% at 200 tasks.** A second registered line holds K10 at 2.5% at 200 tasks, a
looser bound than ARCI's 1.39% there (critical values 2.026 and 2.021). Against it the
selected map trails at 200 tasks by 1.45 without swaps (90 settings; previous: 2.41), and
by 2.01 on independent task draws (30 settings).

Read all of this with four cautions.

- None of these comparators is a valid procedure. Each uses one value fitted to the worst
  panel of this benchmark's own exact-margin settings.
- The limits study held each panel to 2.5% separately, which needs knowledge no procedure
  has. There K10's excess error accounted for about 0.6 of 3.1 points, and the previous
  policy stayed 2.5 points behind on the 72 independent no-swap settings. That measure
  uses 2.5% at both sizes and the previous study's draws, so it is not directly comparable
  with the lines above; it is the low end of the range.
- The values carry selection noise. On the scored draws the realized worst false PASS
  rate at 200:2 was 1.395% against 1.389% on the contract line and 2.505% against 2.5% on
  the second line.
- Most of the lead on the first two lines comes from the stricter bound at 200 tasks.

### Committed coin

A committed uniform coin replaces the fixed threshold of 40 at the stop. It is scored as
expected credit; no coin is drawn.

| Group | Credit | Against K10 | Against the deterministic verdict |
|---|---:|---:|---:|
| All 432 | 25.79% | +5.17 | +0.86 |
| Without swaps | 27.75% | −1.30 | +0.80 |
| Without swaps, 100 tasks | 22.58% | −0.44 | +0.85 |
| Without swaps, 200 tasks | 34.99% | −2.51 | +0.73 |

The coin is worth 0.86 points, and 0.80 without swaps. At 100 tasks and 3 points it brings
the no-swap gap to −0.01. Its exact-margin rates stay inside the bounds in every layout
that carries the guarantee, using up to 86% of the allowance against 68% for the
deterministic verdict. In layouts with shared rounds 7 of 96 exact-margin settings exceed
a bound in at least one direction (12 setting-direction pairs), by up to 20%. The
deterministic verdict does so in 3 settings (5 pairs). Two of the coin's 7 are at 100
tasks and one has only half the rounds shared, where the deterministic verdict has none.

### 1/40 per direction at 200 tasks

The contract gives 200-task suites stricter bounds: 1/72 for PASS and 1/50 for BLOCK. This
line gives the selected map both capitals equal to one on the 486 settings with 200 tasks,
with nothing else changed.

| 200-task alternatives | 1/40 bound | Registered bounds |
|---|---:|---:|
| All 180 | +9.99 | +3.85 |
| Without swaps | **+2.72** | −3.25 |
| With swaps | +17.26 | +10.95 |
| Mean launches on the alternatives | 19.51 | 18.30 |
| Largest mean cost, 486 settings | **21.29** | 19.48 |
| Largest mean cost bound | 21.52 | 19.76 over all 1,084 |
| Settings with observed mean above 20 | 68 | 0 |
| Settings with cost bound above 20 | 94 | 0 |

The 1/40 line scores about 6 points more at 200 tasks. It is not at equal cost: it uses
1.2 more launches on average and breaks the launch requirement in 94 of 486 settings.
Amendment 2 expected a break at its most expensive setting (20.3 to 21.5; outcome 21.29).
The retirement rule was fitted for the registered capitals. The limits study puts the
effect of the stricter bounds at about 5 points on the 30 no-swap settings with
independent task draws at 200 tasks, by three measures that hold the budget fixed (5.1 to
5.35). On those 30 settings the 1/40 line gains 6.0 points with 1.0 more launches.
Whether a 1/40 policy that keeps the launch requirement would lead K10 without swaps was
not measured. Its error rates stay inside 1/40 where the guarantee applies (worst 0.71 of
the bound) and exceed it in three settings with whole rounds replayed (five
setting-direction pairs, by up to 13%).

### Precision run

Three historical settings had a selection estimate below −0.15. Each got 3,000,000 fresh
campaigns.

| Setting | Selected gap | se | Previous gap |
|---|---:|---:|---:|
| `transfer/an-tool-from401/100/3/identical` | −0.274 | 0.003 | −0.378 |
| `primary/oa-tool/200/3/identical` | −0.296 | 0.004 | −0.528 |
| `transfer/oa-tool-from201/200/3/identical` | −0.247 | 0.003 | −0.427 |

The true gaps are about −0.25 to −0.30, well inside the one-point guard. In these settings
K10 passes an unchanged candidate almost always and ARCI retires a few more campaigns in a
thousand as inconclusive.

### Out-of-family suite

The specification of `apex-oof/1` was frozen before any candidate was built or
prototyped: 236 cells of synthetic populations in seven families, 20,000 campaigns each.
The points it left open, including how each method receives a missing outcome, were fixed
in Amendment 2 before any draw on its stream, after a trial on tuning seeds had shown what
that reading does to ARCI. No finalist was fitted or chosen on it. One
rejected prototype was tuned on five laws that nearly replicate some of its
concentrated-loss cells, as Amendment 1 discloses.

| Family | Cells | K10 | Selected | Previous | Selected − K10 | Selected − previous | Largest mean cost, selected |
|---|---:|---:|---:|---:|---:|---:|---:|
| Loss curve | 128 | 54.82% | 50.95% | 49.72% | −3.87 | +1.22 | 23.67 |
| Concentrated loss | 20 | 70.08% | 75.65% | 75.41% | +5.57 | +0.24 | 31.01 |
| Other swap sizes | 32 | 15.81% | 22.97% | 21.48% | +7.16 | +1.49 | 23.40 |
| Unbalanced swaps | 16 | 86.95% | 94.52% | 94.38% | +7.57 | +0.14 | 21.76 |
| Intermittent swaps | 8 | 30.89% | 28.49% | 27.15% | −2.40 | +1.34 | 22.53 |
| Shared rounds (sensitivity only) | 16 | 6.68% | 29.53% | 28.21% | +22.85 | +1.32 | 19.86 |
| 2% missing outcomes | 16 | 44.55% | 0.09% | 0.09% | **−44.46** | 0.00 | 8.89 |
| **Registered summary: seven families, equal weight** | | 44.25% | 43.17% | 42.35% | **−1.08** | +0.82 | |
| Not registered: without missing outcomes | | 44.20% | 50.35% | 49.39% | +6.15 | +0.96 | |
| Not registered: also without shared rounds | | | | | +2.81 | | |

Mean launches with families weighted equally were 16.09 for the selected map and 15.62 for
the previous policy. Over the 212 alternative cells the selected map was ahead of K10 in
105, behind in 100 and level in 7. It was behind the previous policy in 15, by up to 3.9
points. Per-family launches and error rates are in the rendered tables.

Six results here are unfavourable.

1. **On the registered summary K10 leads by 1.08 points.**
2. **Missing outcomes stop ARCI from deciding.** The contract completes a missing outcome
   in the way least favourable to each bet. With 2% of outcomes missing both ARCI policies
   decide 0.09% of campaigns and retire after about 7 launches. K10 treats them as
   infrastructure errors and stays correct on 44.55%.
3. **A noisy population at 200 tasks breaks retirement.** On the population with the most
   run-to-run disagreement, at 200 tasks, the selected map retires after about 11 launches
   and trails K10 by 28.8 points on average over 14 loss-curve cells, and by 58.6 in the
   worst. The previous policy is worse still there. The other seven population-by-size
   groups of the loss curve are within 2 points of K10 on average, with single cells from
   −14.7 to +13.9.
4. **200-task suites are weaker in general.** The loss curve reads +0.34 at 100 tasks and
   −8.08 at 200 tasks, and −1.16 at 200 tasks without the noisy population. Intermittent
   swaps read +4.38 at 100 tasks and −9.17 at 200, which gives the family's −2.40. Leaving
   missing outcomes aside, the selected map is behind K10 in 48 of 100 alternative cells at
   200 tasks and in 36 of 96 at 100 tasks.
5. **The 20-launch mean does not hold outside the benchmark.** The selected map's mean
   exceeds 20 launches in 29 of 236 cells, up to 31.0. The previous policy exceeds it in 22,
   up to 30.8. The retirement tables are fitted to the benchmark's laws.
6. **On a plain loss curve K10 leads by 3.87 points on average**, as it does without swaps
   in the benchmark.

Error rates held where the suite measures them. Its 24 exact-margin cells are in two
families, the loss curve and unbalanced swaps. There the selected map's worst false PASS
and false BLOCK rates were 1.65% and 1.53% at 100 tasks and 0.89% and 1.35% at 200 tasks,
all inside the bounds. K10's were 3.80% and 2.33% at 100 tasks.

## 6. Unfavourable results in one place

- Without swaps K10 leads by 2.10 points, and by 4.40 at a loss of 0.75 × margin. It is
  ahead in 161 of those 216 settings, by up to 11.57 points. Three no-swap goals were
  missed.
- Out of family, K10 leads on the registered summary by 1.08 points.
- With 2% of outcomes missing, ARCI decides almost nothing.
- On a noisy population at 200 tasks ARCI retires early and trails K10 by 28.8 points.
  Out of family, 200-task suites are weaker in general.
- No candidate holds the launch mean outside the benchmark family, and the selected map is
  slightly worse there than the previous policy (29 against 22 cells above 20 launches).
- The selected map is fitted in-family: 1,140 more integers per design, one table edit per
  design after fitting (overridden by hand at 100 tasks and 3 points), about 20
  hyperparameters set by judgment and two shift integers per design. All were fitted or
  chosen on the same laws it is scored on, with a fitting target aimed at the old
  historical miss. Selection passed criterion 3 by 0.012 points.
- More than half of its gain over the previous policy is what an unfitted rule gets by
  spending launches the previous policy left unused. On tuning draws about +0.4 of the
  unshifted refit's +0.69 without swaps came from that. On the selection draws, the
  unfitted shift nearest in peak cost (within 0.06 launches) reached +0.58 of the selected
  map's +0.90, and the best unfitted shift per design +0.61. By design the share runs from
  about a third (100 tasks, 2 points) to all of it (100 tasks, 3 points). Neither figure is
  from the scored run. On the scored draws it uses 18.00 launches against 17.33
  on the alternatives, and peaks at 19.56 against 19.32.
- It uses more of the error allowance than the previous policy in every layout and
  direction, and issues slightly more wrong directions (0.039% against 0.037%).
- It loses to the previous policy in 21 of 144 historical settings, by up to 0.14 points.
- With whole rounds replayed at 200 tasks, where the guarantee does not apply, its
  exact-margin rates exceed the nominal bound in three of 20 settings (five
  setting-direction pairs), by up to 13%. The previous policy does so in two settings, by
  up to 8%. The largest excess is about 4.6 standard errors, so it is real and not noise; the
  other four pairs are within 2 standard errors of their bounds.
  K10's worst rates in that layout at 200 tasks are 3.18% false PASS and 2.60% false BLOCK.
- Two prototypes that aimed at more than retirement were rejected.
- The harness again includes floating-point statistics in the digests that `check` and
  `--verify` compare. Verification is therefore assured only in the registered
  environment. On another platform the checks may refuse, which was not tested, and the
  runtime gate refuses other package versions outright. The review found the same weakness
  in the previous study.

## 7. What limits the gap without swaps

The [limits study](APEX_LIMITS.md) found no proven bound against a lead. On the 72 no-swap
settings with independent task draws, the ceiling for any valid test is 37.55%, against
29.16% for K10 on the previous study's draws. But that ceiling is told the law. This
betting kernel told the law reaches 32.24%, the best found. On this study's draws the
selected map reaches 26.95% on those settings, the previous policy 26.05% and K10 29.19%.

On tuning streams a joint stake and stopping controller gained +0.86 without swaps and was
rejected because it lost 1.1 points on historical settings. The refit gained +0.69, and
raising every cut with no fitting about +0.5. The selected map, the refit plus shifts,
gained +0.89 on the scored draws. My judgment, not a measured limit: retirement changes
of this kind look close to their yield inside the 20-launch mean. The limits study leaves
open how much of the law-known headroom a policy that must learn the law can keep.

Four contributions to the gap have been measured or sized. They are measured in different
ways, overlap and do not add up; the first two largely coincide at 200 tasks.

- **K10 runs above the contract's error bounds.** By the limits study's per-panel measure
  this accounts for about 0.6 of 3.1 points. With one value fitted to the worst panel, K10
  trails without swaps by 2.11 points per direction (not registered) or 3.40 on the
  registered line. Held to 2.5% at 200 tasks it leads there by 1.45. None of these
  comparators is a valid procedure (section 5).
- **The 200-task bounds.** 1/72 and 1/50 cost about 5 points on the 200-task settings with
  independent task draws, at a fixed budget. This is the owner's contract.
- **A fixed threshold.** The committed coin recovers 0.80 points without swaps, as
  expected credit.
- **The discovery launch.** ARCI affords 9.5 paired rounds on average where K10 uses 10,
  worth about 1 point by first-order arithmetic; this was not measured separately.

Under the current contract with a deterministic verdict, no measured policy comes within
two points of plain K10 without swaps. The limits study does not prove parity out of
reach on average. It excludes parity for this kernel only at 200 tasks and a loss of
0.75 × margin, as far as its search shows.

## 8. Recommendation for the next release

1. **Do not change the public release.** Keep the CLI, the Action, the defaults and
   `src/arci` as they are. Keep production and live use closed.
2. **Adopt the selected map as the research baseline** in place of `slack_stop`. It is the
   first policy to pass both the primary and the historical requirement in one registered
   fresh run. On the 432 alternatives it is ahead of the previous policy in every design
   and at every loss, at 0.67 more launches on average. It is behind in 21 of 144
   historical settings by up to 0.14 points and exceeds 20 launches in more out-of-family
   cells. Because it passes the historical requirement itself, it also replaces
   `combined_policy` as the baseline for the historical criteria, with the caveat that the
   two were never scored on the same draws.
3. **Report the comparison honestly in any public text:** the pooled lead with its swap
   share, the deficit without swaps, and the error-matched lines with their cautions. Do
   not quote +4.31 alone.
4. **Before any qualification for production, close four gaps.** In order of practical
   weight:
   - missing outcomes, where the adverse completion makes a 2% loss of outcomes fatal;
   - 200-task suites outside the benchmark, where retirement gives up early: 28.8 points
     behind on the high-disagreement population and 9.2 behind on intermittent swaps;
   - the launch mean outside the benchmark, which needs either a hard budget rule or a
     stated scope;
   - the in-family fit: retirement tables tied to the benchmark's own swap sizes and
     panels.
5. **Make verification portable, then have the result qualified independently.** Digest
   integer counts only, so a third party can verify on its own machine. That party should
   rerun selection and scoring and draw its own out-of-family laws.

## 9. Decisions for the owner

1. **Scope of the 20-launch mean.** I kept it as a requirement on the 1,084 benchmark
   settings and reported cost elsewhere as a sensitivity. A deterministic rule whose mean
   is at most 20 under every possible law must stop every campaign by launch 20, which
   would remove ARCI's sequential advantage. Please confirm this reading or state the scope
   you want.
2. **The 200-task bounds.** You decided on 16 December that they stay. For information:
   they cost about 5 points at 200 tasks at a fixed budget. A 1/40 policy would need its own
   retirement fit, and whether it would then lead K10 without swaps is not measured.
3. **The committed coin.** You decided on 16 December that it is a secondary only. For
   information: it is worth 0.86 points as expected credit and keeps the bounds with
   independent task draws. With shared rounds seven settings exceed a bound, by up to 20%.
   It makes the verdict depend on a committed random number.
4. **Missing outcomes.** Any change to the adverse completion is a change to the contract's
   semantics.
5. **Independent qualification and live validation.** A third-party rerun and a shadow
   pilot on real agent runs need your authorization, and the pilot needs API spend.
   Nothing in this study used a live call.

## 10. Reproduce

Use the validator environment described in [the working notes](apex_notes/README.md), on
the machine that produced the packs. On another platform the integer counts should agree,
but `check` and `--verify` compare digests that include floating-point values and may
refuse. The panels need the Git objects of `study/gate-2`.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=src:.
PY=".venv/validator/bin/python -B -m"
$PY bench.apex_oracle --exact 12 --batch 2000 --out /tmp/apex_oracle_check.json  # 8 minutes
cmp /tmp/apex_oracle_check.json bench/apex_oracle.json
$PY bench.apex_eval check development              # every pack against its registration
$PY bench.apex_eval check development2
$PY bench.apex_select --verify                     # the choice follows from the two packs
$PY bench.apex_eval check scored
$PY bench.apex_eval check deep
$PY bench.apex_oof check
$PY bench.apex_summary --verify                    # every reported number from the packs
$PY bench.apex_summary --verify --spot-check       # redraws 14 settings, writes nothing
.venv/validator/bin/python -B bench/apex_notes/matched_per_direction.py
python3 bench/apex_notes/render_results.py bench/apex_results.json bench/apex_choice.json
```

To redraw a pack, move it aside and run
`bench/apex_notes/run_phase.sh eval MODE ROUND DIR` with the round from the chronology
table, or `bench/apex_notes/run_phase.sh oof - 6734339 DIR` for the out-of-family pack.
The script fetches the round's randomness from the drand beacon, so it needs network
access. Keep the earlier packs and the choice in place, because each phase is checked
against the ones before it. The seed follows from the registration and the round.

| Record | Identity |
|---|---|
| Candidate lock, SHA-256 of the file | `7a568ab6f401cf7cecdc6b902d5cfc5935d9eed0a5350dae36817a94535482d6` |
| Selection pack | `164ee62a4ec4be283185c09e54ef373b195e0eef0e1fb8ca122b9dffa96e1a15` |
| Second-stage pack | `dc7fe68d66b9ebbb326d45731820f1a05c0b326bac7f8f963f7c0c9d8bf44034` |
| Scored pack | `2f5bf179f116c927bb769b4bc94cceaa5ccaba5d6ce5349c9251165e6790e606` |
| Precision pack | `1a771cadd6e7aae943866764b4d50c189261a8473f4436bfed5afa23d891ed94` |
| Out-of-family pack | `681cff1313e4b01c1d96814d996b00f0894ea71fa26351d5abd73d2c833d4ecf` |

Pack identities are digests of the canonical JSON, as the check commands print them. They
are not the SHA-256 of the compressed files.
