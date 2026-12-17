# Apex results: a wider lead, the historical guard cleared, and a measured limit without swaps

**The selected policy passed both registered requirements. Keep it in research.**
On 99,600,000 fresh paired campaigns it made the correct decision on **24.92%** of the 432
near-margin alternatives against **20.62%** for agentstats K10. The lead is **4.31 points**
with a simultaneous lower bound of **4.27**. The previous policy scored +3.48 on the same
draws. All **144 of 144** historical settings cleared the one-point guard; the previous
policy missed one again. Every mean cost bound is at most 19.76 launches, the 41-launch
cap held and all 648 directional checks passed.

**The lead still depends on the workload mix.** Without balanced swaps K10 leads by
**2.10 points** (previous policy: 2.99). The registered targets for that gap were missed.
The supplements show why: plain K10 passes a regression at the exact margin up to 3.25% of
the time where ARCI's contract allows 2.5%, or 1.39% at 200 tasks. Held to the contract's
bound, K10 trails the selected policy without swaps by 3.40 points.

This study is offline simulation on the laws the policies were fitted on. It changes no
public command, version or default. Production and live use stay closed.

Rates are percent of campaigns. Gaps are percentage points, ARCI minus K10 unless stated.
"Lower" is the simultaneous one-sided lower bound of the [protocol](APEX_PROTOCOL.md).
Every number below is read from [the results file](apex_results.json), which
[the summary](apex_summary.py) rebuilds from [the scored pack](apex_scored.json.gz).
The full tables are in [the rendered tables](apex_notes/results-tables.md).

## 1. What was tested

The program began with an [independent review](APEX_REVIEW.md) of the previous study and
a [limits study](APEX_LIMITS.md). Three prototypes followed on tuning streams. Two were
rejected: a jointly controlled stake and stopping rule, and a size-free redesign that lost
6.4 points and still broke the launch budget. One survived: a refit of when a campaign
retires as inconclusive.

All 37 [locked candidates](apex_stop_lock.json) keep the previous policy's stakes,
forecaster, shifts and capitals. They differ only in retirement, which freezes both
wealths, so the directional bounds are unchanged. There are three kinds.

- `slack_stop`: the [previous policy](slack_stop.py), unchanged.
- `shift(e,l)`: the previous policy with every retirement cut raised by e at the early
  looks and l at the late looks. No fitted number.
- `plus(e,l)`: the refit, with the same two shifts. It adds 1,140 fitted integers per
  design to the previous policy's roughly 6,200.

The [exact audit](apex_oracle.json) replayed 6,216 campaigns in rational arithmetic over
all candidates with 0 mismatches. A second, independently written replay agreed on 26,640
more.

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

### Chronology

Each registration was committed and pushed before its randomness existed. The seed is
SHA-256 of the registration digest followed by the drand round's randomness.

| Phase | Registration | drand round | Pushed (UTC) | Latest round at push | Campaigns |
|---|---|---:|---|---:|---:|
| Selection | `a70a04dddd6a` | 6734240 | 16 Dec 21:42:35 | 6734211 | 21,680,000 |
| Second stage | `09fa6af75743` | 6734294 | 16 Dec 22:11:29 | 6734269 | 12,920,000 |
| Scored | `37176f1fe73d` | 6734337 | 16 Dec 22:31:35 | 6734309 | 99,600,000 |
| Precision | `e933838c134d` | 6734338 | 16 Dec 22:31:35 | 6734309 | 9,000,000 |
| Out of family | `d5281a02d388` | 6734339 | 16 Dec 22:31:35 | 6734309 | 4,720,000 |

The pull request's push record is the external reference for these times. There was one
scored run, with no extension and no rerun.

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
and K10 5,344,136. The selected map issued a wrong direction on 0.039% and K10 on 0.084%.
K10 always uses 20 launches.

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

The gain costs 0.67 launches on average. The selected map is better in every design and
at every loss level, by +0.48 to +1.49 points.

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

The spot check redrew 14 settings and matched 1,320,000 replications exactly.

### Historical settings

On the 144 historical settings together the selected map scored 93.15% against 89.28% for
K10 (+3.88, lower +3.86). It was ahead in 111 settings, level in 19 and behind in 14. The
weakest are all unchanged-candidate settings where both methods are right more than
99.6% of the time.

| Setting | Selected | K10 | Gap | Lower | Previous gap |
|---|---:|---:|---:|---:|---:|
| `primary/oa-tool/200/3/identical` | 99.64% | 99.94% | −0.291 | −0.366 | −0.526 |
| `transfer/an-tool-from401/100/3/identical` | 99.73% | 100.00% | −0.264 | −0.331 | −0.364 |
| `transfer/oa-tool-from201/200/3/identical` | 99.75% | 99.99% | −0.241 | −0.306 | −0.429 |
| `transfer/oa-tool-from201/100/2/identical` (the old miss) | 73.99% | 73.76% | +0.230 | −0.115 | −0.860 |

The old miss moved from −0.860 (lower −1.209, fail) to +0.230 (lower −0.115). It is also
the most expensive setting, at 19.56 launches.

**The selected map is not better than the previous policy everywhere.** It is ahead in
103 historical settings and behind in 21. The largest losses are −0.142
(`challenge/oa-tool/200/3/swap75`), −0.122 (`challenge/an-tool/100/2/swap50`) and −0.114
(`challenge/oa-tool/200/3/swap50`). None is near the guard against K10.

## 4. Goals against outcomes

The goals were stated before any draw. Three were met and four were missed.

| Goal | Target | Outcome | |
|---|---|---|---|
| Lower gap on the 432 | above 0; aim at least +3.44 | +4.27 | met |
| Gap without swaps, 100 tasks | at least −0.5 | −1.28 | **missed** |
| Gap without swaps, 200 tasks | halved from −5.03 and −3.41 | −4.10 and −2.39 | **missed** |
| Gap without swaps, all 216 | −1.5 or better | −2.10 | **missed** |
| Historical guard | 144 of 144, all endpoints positive | 144 of 144, all positive | met |
| Cost, cap, 648 directional limits | pass | pass | met |
| Size-free variant level with the previous policy out of family | at least level | no such candidate survived | **missed** |

The expectations registered with the candidates were +4.0 to +4.6 on the 432 (outcome
+4.31), −1.9 to −2.4 without swaps (−2.10), about −0.2 at the old miss (+0.23) and 144 of
144 (met). The expectation of "about level" against error-matched K10 at 100 tasks was too
low: the outcome is +2.02 (section 5).

## 5. Supplements

None of these enters the scorecard, the selection or any goal.

### K10 at the contract's error level

K10 has no error contract. At the exact margin with independent task draws its worst
false PASS rate on the scored draws was 3.25% (100:2), 3.02% (100:3), 2.84% (200:2) and
2.75% (200:3). The contract allows ARCI 2.5% at 100 tasks and 1.39% at 200 tasks. The
selected map's worst rates there were 1.62% and 0.95%.

The supplement raises K10's critical value per design until its worst false PASS rate on
the selection draws meets a bound, then applies that value to the scored draws. The values
are 2.103, 2.088, 2.287 and 2.295 at the contract's bound, against 1.96.

| Without swaps | Selected vs plain K10 | Selected vs K10 at the contract's bound | Previous vs same |
|---|---:|---:|---:|
| 100 tasks (126 settings) | −1.28 | +1.88 | +1.04 |
| 200 tasks (90 settings) | −3.25 | +5.54 | +4.58 |
| All 216 | −2.10 | +3.40 | +2.51 |
| Independent task draws only, 100 tasks (42) | −1.13 | +2.02 | +1.18 |
| Independent task draws only, 200 tasks (30) | −3.80 | +5.01 | +4.04 |

A second line holds K10 at 2.5% at 200 tasks, a looser bound than ARCI's 1.39% there
(critical values 2.026 and 2.021). Against it the selected map trails by 1.45 without swaps
(previous: 2.41), and by 2.01 on independent task draws.

Read this with three cautions. The values are calibrated on this benchmark's own
exact-margin settings, so they are not a guarantee for K10 elsewhere. They carry selection
noise: the realized worst rate at 200:2 was 1.395% against 1.389%. And only false PASS is
matched.

### Committed coin

A committed uniform coin replaces the fixed threshold of 40 at the stop. It is scored as
expected credit; no coin is drawn.

| Group | Credit | Against K10 | Against the deterministic verdict |
|---|---:|---:|---:|
| All 432 | 25.79% | +5.17 | +0.86 |
| Without swaps | 27.75% | −1.30 | +0.80 |
| Without swaps, 100 tasks | 22.58% | −0.44 | +0.85 |
| Without swaps, 200 tasks | 34.99% | −2.51 | +0.73 |

The coin is worth 0.86 points. At 100 tasks and 3 points it brings the no-swap gap to
−0.01. Its exact-margin rates stay inside the bounds in every layout that carries the
guarantee (worst 0.86 of the bound). In layouts with shared rounds 12 settings exceed
their bound, by up to 20%.

### 1/40 per direction at 200 tasks

The contract gives 200-task suites stricter bounds: 1/72 for PASS and 1/50 for BLOCK. This
line gives the selected map both capitals equal to one on the 200-task settings, with
nothing else changed.

| 200-task alternatives | 1/40 bound | Registered bounds |
|---|---:|---:|
| All 180 | +9.99 | +3.85 |
| Without swaps | **+2.72** | −3.25 |
| With swaps | +17.26 | +10.95 |
| Largest mean cost | **21.29** | 19.56 over all settings |
| Cost bounds above 20 | 94 settings | 0 |

The stricter bounds cost about 6 points at 200 tasks. With 1/40 the selected map would lead
K10 without swaps at 200 tasks. But the retirement rule was fitted for the registered
capitals, and with unit capital it breaks the launch budget in 94 settings. A 1/40 policy
would need its retirement refitted, which would give back part of the gain. Its error
rates stay inside 1/40 where the guarantee applies (worst 0.71 of the bound) and exceed it
in five shared-round settings.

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

The suite `apex-oof/1` was frozen before any candidate was built: 236 cells of synthetic
populations in seven families, 20,000 campaigns each. No finalist was fitted on it.

| Family | Cells | K10 | Selected | Previous | Selected − K10 | Selected − previous | Largest mean cost, selected |
|---|---:|---:|---:|---:|---:|---:|---:|
| Loss curve | 128 | 54.82% | 50.95% | 49.72% | −3.87 | +1.22 | 23.67 |
| Concentrated loss | 20 | 70.08% | 75.65% | 75.41% | +5.57 | +0.24 | 31.01 |
| Other swap sizes | 32 | 15.81% | 22.97% | 21.48% | +7.16 | +1.49 | 23.40 |
| Unbalanced swaps | 16 | 86.95% | 94.52% | 94.38% | +7.57 | +0.14 | 21.76 |
| Intermittent swaps | 8 | 30.89% | 28.49% | 27.15% | −2.40 | +1.34 | 22.53 |
| Shared rounds | 16 | 6.68% | 29.53% | 28.21% | +22.85 | +1.32 | 19.86 |
| 2% missing outcomes | 16 | 44.55% | 0.09% | 0.09% | **−44.46** | 0.00 | 8.89 |
| Families weighted equally | | 44.25% | 43.17% | 42.35% | −1.08 | +0.82 | |
| Same, without missing outcomes | | 44.20% | 50.35% | 49.39% | +6.15 | +0.96 | |

Three results here are unfavourable.

1. **Missing outcomes stop ARCI from deciding.** The contract completes a missing outcome
   in the way least favourable to each bet. With 2% of outcomes missing both ARCI policies
   decide 0.09% of campaigns and retire after about 7 launches. K10 treats them as
   infrastructure errors and keeps deciding.
2. **The 20-launch mean does not hold outside the benchmark.** The selected map's mean
   exceeds 20 launches in 29 of 236 cells, up to 31.0. The previous policy exceeds it in 22,
   up to 30.8. The retirement tables are fitted to the benchmark's laws.
3. **On a plain loss curve K10 leads by 3.87 points**, as it does without swaps in the
   benchmark.

Error rates held. At the exact margin the selected map's worst false PASS and false BLOCK
rates were 1.65% and 1.53% at 100 tasks and 0.89% and 1.35% at 200 tasks. K10's were 3.80%
and 2.33% at 100 tasks.

## 6. Unfavourable results in one place

- Without swaps K10 leads by 2.10 points, and by 4.40 at a loss of 0.75 × margin. Three
  no-swap goals were missed.
- No candidate holds the launch mean outside the benchmark family, and the selected map is
  slightly worse there than the previous policy (29 against 22 cells above 20 launches).
- With 2% of outcomes missing, ARCI decides almost nothing.
- The selected map is fitted in-family: 1,140 more integers per design, fitted on the same
  laws it is scored on, with a fitting target aimed at the old historical miss.
- About half of the gain over the previous policy comes from spending launches the
  previous policy left unused: 18.00 against 17.33 on the alternatives, and a peak of 19.56
  against 19.32.
- It loses to the previous policy in 21 of 144 historical settings, by up to 0.14 points.
- With whole rounds replayed at 200 tasks, where the guarantee does not apply, observed
  exact-margin rates exceed the nominal bound in five settings, by up to 13% (previous
  policy: three settings, up to 8%). K10's worst rates in that layout are 3.72% and 3.28%.
- Two prototypes that aimed at more than retirement were rejected.

## 7. What limits the gap without swaps

The [limits study](APEX_LIMITS.md) proved that no bound rules out a lead: on the 72
no-swap settings with independent task draws, the ceiling for any valid test is 37.55%
against 29.16% for K10. But that ceiling is told the law. This betting kernel told the law
reaches 32.24%. The selected map reaches 26.95% on those settings, the previous policy
26.05% and K10 29.19%.

Three independent attempts at better retirement gained +0.7 to +0.9 points. This study's
+0.89 is at the top of that range. What remains is structural:

- **K10 runs above the error bound.** Held to the contract's bound it trails by 3.40
  points without swaps (section 5).
- **The 200-task bounds.** 1/72 and 1/50 cost about 6 points at 200 tasks. This is the
  owner's contract.
- **A fixed threshold.** The committed coin recovers 0.86 points.
- **The discovery launch.** ARCI affords 9.5 paired rounds on average where K10 uses 10.

Under the current contract with a deterministic verdict, parity with plain K10 without
swaps is not in reach of this kernel. At the same error level ARCI already leads.

## 8. Recommendation for the next release

1. **Do not change the public release.** Keep the CLI, the Action, the defaults and
   `src/arci` as they are. Keep production and live use closed.
2. **Adopt the selected map as the research baseline** in place of `slack_stop`. It is the
   first policy to pass both the primary and the historical requirement, on a registered
   fresh run, and it is ahead of the previous policy in every design and at every loss.
3. **Report the comparison honestly in any public text:** the pooled lead with its swap
   share, the deficit without swaps, and the comparison at matched error. Do not quote
   +4.31 alone.
4. **Before any qualification for production, close three gaps** the out-of-family suite
   exposed. In order of practical weight:
   - missing outcomes, where the adverse completion makes a 2% loss of outcomes fatal;
   - the launch mean outside the benchmark, which needs either a hard budget rule or a
     stated scope;
   - a policy that is not fitted to the benchmark's own swap sizes and panels.
5. **Have the result qualified independently.** Every pack rebuilds from its registration
   and the public randomness. A third party should rerun selection and scoring and draw
   its own out-of-family laws.

## 9. Decisions for the owner

1. **Scope of the 20-launch mean.** I kept it as a requirement on the 1,084 benchmark
   settings and reported cost elsewhere as a sensitivity. A deterministic rule whose mean
   is at most 20 under every possible law must stop every campaign by launch 20, which
   would remove ARCI's sequential advantage. Please confirm this reading or state the scope
   you want.
2. **The 200-task bounds.** Moving to 1/40 is worth about 6 points at 200 tasks and would
   turn the no-swap deficit there into a lead, at the price of a weaker guarantee and a
   refit of retirement. This is a contract change and needs your decision.
3. **The committed coin.** It is worth 0.86 points with the same per-direction bounds. It
   makes the verdict depend on a committed random number, which users may not accept.
4. **Missing outcomes.** Any change to the adverse completion is a change to the contract's
   semantics.
5. **Live validation.** A shadow pilot on real agent runs needs API spend and your
   authorization. Nothing in this study used a live call.

## 10. Reproduce

Use the validator environment described in [the working notes](apex_notes/README.md).
Run on one machine: float digests differ between machines in the last digit.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONPATH=src:.
PY=".venv/validator/bin/python -B -m"
$PY bench.apex_oracle --exact 12 --batch 2000      # exact audit of the 37 candidates
$PY bench.apex_eval check development              # every pack against its registration
$PY bench.apex_eval check development2
$PY bench.apex_select --verify                     # the choice follows from the two packs
$PY bench.apex_eval check scored
$PY bench.apex_eval check deep
$PY bench.apex_oof check
$PY bench.apex_summary --verify                    # every reported number from the packs
python3 bench/apex_notes/render_results.py bench/apex_results.json bench/apex_choice.json
```

To redraw a pack, move it aside and run
`bench/apex_notes/run_phase.sh eval MODE ROUND DIR` with the round from the chronology
table. The seed follows from the registration and the round, so the pack is identical.
`$PY bench.apex_summary --spot-check` redraws 14 scored settings; it writes the results
file, so move the existing one aside first.

| Record | Identity |
|---|---|
| Candidate lock | SHA-256 `7a568ab6f401cf7cecdc6b902d5cfc5935d9eed0a5350dae36817a94535482d6` |
| Selection pack | `164ee62a4ec4be283185c09e54ef373b195e0eef0e1fb8ca122b9dffa96e1a15` |
| Second-stage pack | `dc7fe68d66b9ebbb326d45731820f1a05c0b326bac7f8f963f7c0c9d8bf44034` |
| Scored pack | `2f5bf179f116c927bb769b4bc94cceaa5ccaba5d6ce5349c9251165e6790e606` |
| Precision pack | `1a771cadd6e7aae943866764b4d50c189261a8473f4436bfed5afa23d891ed94` |
| Out-of-family pack | `681cff1313e4b01c1d96814d996b00f0894ea71fa26351d5abd73d2c833d4ecf` |
