# Apex protocol: review, limits and a jointly controlled policy

**Research only.** This protocol continues from the [near-margin result](SLACK_RESULTS.md)
at commit `72b36803`. It changes no public command, version or default. No live call,
pilot or release follows from it. Sections are added in order and dated. Nothing above a
later section is edited after results exist.

## Fixed constraints

- The conditional guarantee of the [previous protocol](SLACK_PROTOCOL.md#exact-evidence-and-retirement)
  is unchanged: one common predictable stake per direction, exactly centered shifts, wealth
  threshold 40, initial capitals 1 and 1 at 100 tasks and 5/9 and 4/5 at 200 tasks. The
  error bounds stay 1/40 per direction at 100 tasks and 1/72 for PASS and 1/50 for BLOCK
  at 200 tasks.
- One discovery launch plus two per paired round, at most 20 rounds and 41 launches.
- The mean must be at most 20 launches in every one of the 1,084 settings.
- The 1,084 settings, their weights, the K10 comparator, the error allocation and the
  inference are those of the previous protocol. No benchmark definition changes.
- The released rules, the Action and `src/arci` are not modified. Small suites keep the
  released behavior.

## Owner decisions, 16 December 2026

1. A committed-coin final verdict may be studied only as a separately labelled secondary
   result. The main policy stays deterministic.
2. The 200-task bounds stay in the main policy. A 1/40 version is a labelled sensitivity.
3. Selection priority after the hard requirements: keep the pooled lead on the 432
   alternatives positive and clear all 144 historical guards, then maximize the gap on
   the 216 alternatives without balanced swaps.

## Goals, stated before any new draw

| Goal | Previous result | Target |
|---|---|---|
| All 432 alternatives, simultaneous lower gap | +3.44 | above 0 required; aim for at least +3.44 |
| No-swap gap, 100 tasks | about −2.1 | at least −0.5; stretch 0 |
| No-swap gap, 200 tasks | −5.03 and −3.41 | halved |
| No-swap gap, all 216 | −2.99 | −1.5 or better |
| Historical guard | 143 of 144 | 144 of 144 and all 12 endpoints positive |
| Cost, cap and 648 directional limits | pass | pass |
| Out-of-family suite | not measured | size-free variant at least level with the previous policy on average |

An idealized calculation preceded these targets. With Gaussian rounds, one policy that
does not know the true loss and the same budgets, the betting kernel reached parity with a
ten-round z-test at 100 tasks and stayed about four points behind at 200 tasks under the
1/72 bound. A lead in every subgroup is therefore not expected. If the limits study proves
a target unreachable, the target is replaced by the proven bound and the report says so.

## Streams

Three disjoint stream domains are used, each with its own seed.

1. **Tuning.** Surrogate laws and the domain `apex-tuning/1` on benchmark laws. Used
   freely while building candidates. Never reported as evidence.
2. **Selection.** Domain `apex/1/development`. Opened once, after candidates and the
   selection rule are locked. Used only to choose the dispatch map.
3. **Scoring.** Domain `apex/1/scored`. Opened once, after the choice is registered.

Review and limits computations use the domains `apex-review/1` and `apex-limits/1`.
The seeds of all earlier studies are spent and are used only to reproduce their records.

## Out-of-family suite `apex-oof/1`, frozen 16 December 2026

This suite is fixed before any candidate is built or prototyped. It uses synthetic task
populations only. No historical panel enters it. It is secondary evidence and never
enters selection.

**Designs.** 100 or 200 tasks and margins of two or three points. Let m be the margin as
a fraction, n the task count and k = 2mn the previous benchmark's swap size.

**Populations.** Baseline pass probabilities per task, fixed in task order.

| Name | Tasks | No-change disagreement |
|---|---|---:|
| D | 80% pass with probability 0.9969, 20% never pass | 0.5% |
| B | 80% always pass, 16% never pass, 4% pass with probability 1/2 | 2.0% |
| A | 70% always pass, 15% never pass, 15% pass with probability 2/3 | 6.7% |
| C | probability equal to the Beta(0.4, 0.1) quantile at (i − 1/2)/n for task i | 10.7% |

The two arms of a pair are independent given the task. The candidate's pass probability
is the baseline's after the change below. Rounds are independent unless stated.

**Changes.** The mean loss is θ. PASS is correct for θ below m, BLOCK above m, and
neither at θ equal to m.

1. *Loss curve.* Every candidate pass is removed independently with probability θ divided
   by the population mean. θ/m is 0, 0.25, 0.5, 0.75, 1, 1.25, 1.5 or 2. All four populations.
2. *Concentrated loss.* The first θn always-pass tasks never pass for the candidate.
   θ/m is 0.5, 1.5 or 2. Populations A and B. When θn is not an integer the cell is dropped.
3. *Other swap sizes.* The first k′ always-pass tasks never pass and the first k′
   never-pass tasks always pass for the candidate, with k′ equal to k/2 or 2k. Then the
   loss curve at θ/m of 0.5 or 1.25. Populations A and B.
4. *Unbalanced swaps.* mn never-pass tasks always pass. 2mn or 3mn always-pass tasks never
   pass, giving θ of m or 2m. Populations A and B.
5. *Randomly placed, intermittent swaps.* For each campaign choose k always-pass and k
   never-pass tasks uniformly at random. In each round each chosen task flips independently
   with probability 0.75. Then the loss curve at θ/m of 0.5. Populations A and B.
6. *Missing arms.* The loss curve at θ/m of 0.5 or 1.5 with each arm outcome missing
   independently with probability 0.02. Populations A and B.
7. *Shared rounds.* The loss curve at θ/m of 0.5 or 1.5. In each round, with probability
   0.2, every pass in both arms is removed independently with probability 0.1.
   Populations A and B. This family violates conditional independence. It measures
   sensitivity only.

**Counts and reporting.** 20,000 campaigns per cell on domain `apex-oof/1` with a seed
drawn after the candidates are locked. Compare the selected policy, the previous policy
and K10 on the same draws. Report the correct rate, mean launches and boundary error per
family, each cell with equal weight inside its family. There is no pooled headline across
families. Where a summary is needed, the seven families get equal weight.

## Selection rule, fixed 16 December 2026

Candidates are compared per design, giving one dispatch map over the four designs. The
[previous policy](slack_stop.py) is always a candidate. Rank maps lexicographically.

1. Peak development mean cost at most 19.75 over all 1,084 settings.
2. Development gap on all 432 alternatives at least +0.60 points.
3. Every historical setting has a development lower bound above −0.45 points. A second
   preregistered stage adds draws to every setting within 0.60 points of that limit, up
   to 700,000. A scored estimate has to reach about −0.65 to clear the −1 guard with
   300,000 draws, and 20,000 development draws cannot resolve that.
4. The weakest of the 12 historical endpoints is at least +0.15 points.
5. Maximize the gap on the 216 alternatives without swaps.

A map that fails a criterion is ranked by the size of its first violation. If no map
passes every criterion, the best-ranked map is scored and the failure is reported.

## Chronology and seeds

Each registration is committed and pushed before its seed exists. The seed is the SHA-256
of the registration digest followed by public randomness published after the push. The
registration names the source and round. If the source cannot be reached, the owner posts
a nonce on the pull request and the seed uses that. A local file cannot certify
chronology. The pull request's push record is the external reference.

## Labelled secondaries

- **Committed coin.** At the stop, PASS is declared when PASS wealth is at least 40U and
  BLOCK when BLOCK wealth is at least 40(1 − U), for one uniform U committed before the
  campaign and hidden from the policy. Each direction keeps its bound by the randomized
  Markov inequality applied at the stopping time. Both firing gives a hold. Scored as
  expected credit, min(1, wealth/40), never as sampled coins.
- **1/40 at 200 tasks.** The selected policy with both initial capitals equal to one. It
  has its own cost check and its own boundary errors, including shared rounds.

Neither enters the main scorecard, the selection rule or any goal above.

## Amendment 1, 16 December 2026: finalists, registered before any selection draw

This section is added after the review, the limits study and three prototypes, and before
any draw on `apex/1/development` or `apex/1/scored`. Nothing above is edited. Every number
in this section comes from tuning or review streams and is not evidence.

### What the prototypes showed

| Prototype | Tuning-stream result | Decision |
|---|---|---|
| Joint stake and stopping controller from a surrogate | +0.86 without swaps only after re-pricing; historical settings up to 5 points below K10 | rejected |
| Size-free forecaster with projection retirement (`apex_b`) | −6.4 on the 432 alternatives against the previous policy; about 95 of 144 historical settings more than one point below K10; mean above 20 launches on laws its tuning family lacked | rejected |
| Refit of the previous policy's stopping (`slack_plus`) | +0.62 on the 432 and +0.69 without swaps against the previous policy; guard setting about −0.2 against K10; peak mean 19.49 launches | kept |
| Previous policy with every retirement cut raised by one integer | about +0.5 without swaps with no fitted number; cannot lose a campaign the previous policy wins | kept |

The checker of `slack_plus` found that about +0.4 of its +0.69 comes from using launches
the previous policy left unspent at its most expensive setting. Candidates are therefore
compared at the same peak cost.

No candidate that holds the launch mean outside the 1,084 settings survived. The goal row
"size-free variant at least level with the previous policy" has no candidate. The
out-of-family suite is still run and reported for the selected map.

### Candidates

All candidates keep the previous policy's stakes, forecaster, shifts and capitals
unchanged. They differ only in when a campaign is retired as inconclusive. Retirement
freezes both wealths, so the directional bounds are unchanged.

1. **`slack_stop`.** The [previous policy](slack_stop.py), unchanged.
2. **`shift(e, l)`.** The previous policy with every finite cut raised by the integer e at
   looks 2, 3, 4 and 5 and by the integer l at looks 7, 9, 12 and 16. Each of e and l is
   between −12 and +16.
3. **`plus(e, l)`.** The `slack_plus` prototype exactly as archived in
   [the working notes](apex_notes/scratch-src-2.tar.gz) (`pol_final_<n>_<m>.npz`): integer
   corrections to 11 of the 39 retirement-effect blocks and ten futility looks at rounds
   6, 8, 10, 11, 13, 14, 15, 17, 18 and 19. The same two shifts may be applied to its cuts.
   Its fitted integers are not refitted.

The candidate list is a lock file with a digest, committed with the development
registration. It holds at most 12 candidates per design. The shifts are chosen on the
domain `apex-tuning/3`. A candidate enters the lock only if its largest mean cost over the
design's settings is at most 19.6 launches on at least 20,000 tuning draws per setting.

### Streams, counts and legs

- **Selection.** Domain `apex/1/development`, 20,000 campaigns per setting, with the
  second stage of criterion 3 as fixed above. The selection rule above is unchanged.
- **Scoring.** Domain `apex/1/scored`. 300,000 campaigns for each historical setting and
  60,000 for each other setting, the counts of the previous study. One run.
- **Legs.** The selected map, the previous policy and K10 are scored on the same draws.
  The simultaneous inference, the error allocation and the pass rules are those of the
  previous protocol, applied to the selected map against K10. Comparisons with the
  previous policy are descriptive.

### Registered supplements

None of these enters the main scorecard, the selection or any goal.

1. **Precision run for near-guard historical settings.** Domain `apex/1/deep`. Every
   historical setting whose selection estimate against K10 is below −0.15 points gets
   3,000,000 campaigns. The purpose is to place the true gap against the −1 guard, which
   300,000 campaigns resolve only to about ±0.35.
2. **Error-matched K10.** K10 with one critical value per design, the smallest that keeps
   its false PASS rate at or below the contract bound in every exact-margin setting with
   independent task draws. The value is set on the selection stream and applied to the
   scored draws. At 200 tasks a second line uses 2.5%.
3. **Committed coin** for the selected map, as expected credit on the scored draws.
4. **1/40 at 200 tasks** for the selected map, on the scored seeds of the 200-task settings.
5. **Out-of-family suite `apex-oof/1`** for the selected map, the previous policy and K10.

### Disclosures

- Five deterministic laws used to tune the rejected `apex_b` nearly replicate
  concentrated-loss cells of `apex-oof/1` on population B. `apex_b` is not a candidate. No
  finalist was fitted or chosen on any out-of-family law.
- The mean launch requirement is defined on the 1,084 settings. A deterministic rule whose
  mean is at most 20 under every possible law must stop every campaign by launch 20,
  because a law may put all its mass on one path. Outside the 1,084 settings mean cost is
  therefore reported as a sensitivity. On review-stream laws the previous policy reached
  about 30 launches and `slack_plus` was slightly worse.
- `slack_plus` adds 1,140 fitted integers per design to the previous policy's roughly
  6,200, fitted on the benchmark's own laws, with a fitting target specific to the guard
  setting. It is an in-family candidate.

### Expectations, stated before the draws

- 432 alternatives against K10: +4.0 to +4.6.
- 216 alternatives without swaps: −1.9 to −2.4. The −1.5 goal is expected to be missed.
  The limits study did not prove it unreachable, so it stays as stated.
- Guard setting: about −0.2. All 144 historical settings are expected to clear the guard.
- Against error-matched K10 without swaps and with independent task draws: about level at
  100 tasks.

### Seeds

Each registration names a round of the drand default chain at least 20 rounds later than
the latest round when the registration is written. The seed is the SHA-256 of the
registration digest followed by that round's randomness in hexadecimal.

## Amendment 2, 16 December 2026: the lock and the readings the code registers

This section is added after the candidates and the harness were built and checked, and
before any draw on `apex/1/development`. Nothing above is edited. Every number in this
section comes from tuning or review streams and is not evidence.

### The lock

- The candidates are [`apex_stop_lock.json`](apex_stop_lock.json), SHA-256
  `7a568ab6f401cf7cecdc6b902d5cfc5935d9eed0a5350dae36817a94535482d6`. It holds 37
  candidates: 8 at 100 tasks and 2 points, 10 at 100 tasks and 3 points, 10 at 200 tasks
  and 2 points, 9 at 200 tasks and 3 points. The previous policy is first in every list.
- The shifts were chosen by the rule in [`apex_shortlist.py`](apex_shortlist.py) on
  `apex-tuning/3`. Its record is [`apex_shortlist.json`](apex_shortlist.json).
- "Every finite cut" means a cut other than −1 and 320. Those two values are left alone.
  A shifted cut is clipped to the range −1 to 320.
- A shift with a negative late value can lose a campaign the previous policy wins. Only
  shifts with both values at or above zero are monotone.
- `plus(3,5)` at 100 tasks and 2 points read a peak of 19.627 on its first 20,000 fresh
  tuning draws and entered at 19.551 on 100,000. The checker's own 40,000 draws gave
  19.581. Its true peak is within about 0.05 of the entry limit.
- The integers of the `plus` family equal the archived prototype's. Nothing was refitted.
- The exact audit is [`apex_oracle.py`](apex_oracle.py) with its receipt
  [`apex_oracle.json`](apex_oracle.json): 6,216 exact campaigns over all 37 candidates,
  0 mismatches.

### Readings of the selection rule

1. **Second-stage stream.** The second stage of criterion 3 draws on its own domain
   `apex/1/development2`, with its own registration, drand round and seed. It is
   registered after the first-stage pack exists and before the choice, and opened once.
2. **Settings drawn again.** After the first stage a historical setting of a candidate is
   *clear* when its first-stage lower bound is above −0.45 points, *failed* when its
   first-stage estimate is below −1.05 points, and *open* otherwise. "Within 0.60 points
   of that limit" is a condition on the first-stage estimate. A condition on the bound
   would exclude every setting whose bound at 20,000 draws is wider than 0.60 points,
   which includes the setting the stage exists for.
3. **Candidates drawn again.** Only candidates in contention trigger second-stage draws:
   those whose first-stage peak mean cost is at most 19.75. If some design has no such
   candidate, every candidate is in contention. An open setting gets 680,000 more
   campaigns, 700,000 in total, once, for all candidates in contention of its design on
   the same draws. A candidate out of contention keeps its first-stage bound.
4. **Bound.** The bound is the previous study's bound for one historical guard, the better
   of Hoeffding and empirical Bernstein at 0.015/1186. A clear setting is not looked at
   again. An open setting is judged by the same bound on its pooled draws. The level is
   not split between the two looks, so criterion 3 is a selection rule and carries no
   confidence statement. Inference is on the scored draws only.
5. **Other criteria.** Criteria 1, 2, 4 and 5 use first-stage draws only.
6. **Ties.** Exact ties go to the first map in the lock's order, so the previous policy
   wins a tie.
7. **Failing maps.** A map that fails a criterion is ranked by the size of its first
   violation, then by the later criteria, then by the gap without swaps.

### Readings of the supplements

- **Precision run.** A setting enters when the selected map's estimate on all selection
  draws of that setting, first stage and second stage pooled, is below −0.15 points.
- **Error-matched K10.** The critical value is set on first-stage selection draws, over
  every exact-margin setting whose layout is independent or taskwise. No floor at 1.96 is
  applied. The value carries the noise of 20,000 draws per setting, so its realized false
  PASS rate on scored draws can be slightly above its bound. The summary reports it.
- **Committed coin.** Scored as expected credit; no coin is drawn. The PASS credit is zero
  when a monitor flag vetoes PASS at the stop. The hold for both sides firing is computed
  from the credited shares, so in a vetoed campaign with large wealth on both sides the
  BLOCK credit is not reduced. No such campaign occurred in 80,000 checked.
- **Missing supplements.** The summary refuses an evidence pack when the precision pack is
  needed and absent or the out-of-family pack is absent. A summary written with
  `--allow-missing` lists what is missing and is not complete.

### Readings of the out-of-family suite

The points the suite's specification left open are fixed in the header of
[`apex_oof.py`](apex_oof.py). One of them changes a result materially.

- **Missing outcomes.** Each method handles a missing outcome in its own documented way.
  The ARCI policies complete it in the way least favourable to each bet, as the contract
  requires. K10 receives it as an attempt with an infrastructure error, its own category,
  with its 5% health requirement. On tuning draws with 2% of outcomes missing, both ARCI
  policies decided almost nothing and K10 kept deciding. The family is reported as drawn.

### Environment

This container has zlib 1.4; the recorded environment of the previous study has 1.3.2.
The run gate allows only that key to differ and records it. zlib affects compressed bytes
only; every digest is over canonical JSON. All phases, checks and the summary run on this
container, because float digests differ between machines in the last digit.

### Expectations, restated with the locked candidates

- Without swaps against K10, the best locked candidate per design read −1.5, −1.1, −4.1
  and −2.4 on tuning draws. The expectation of −1.9 to −2.4 overall stands.
- Criterion 3 may fail by a small amount at 100 tasks and 3 points. The worst historical
  setting of every candidate there read −0.32 to −0.43 on tuning draws, and the bound at
  700,000 draws is about 0.1 to 0.15 below the estimate. A failure of that size does not
  threaten the −1 guard on the scored draws. It is reported if it happens.
- The 1/40 sensitivity at 200 tasks is expected to exceed a mean of 20 launches at its
  most expensive setting (20.3 to 21.5 on tuning draws).

### This file is pinned from here on

Every registration pins this file by hash. From the development registration on it cannot
change. Results go in `APEX_RESULTS.md`. Any later change to the protocol would be a dated
entry in a separate file `APEX_ADDENDA.md`, written before the draw it concerns and
repeated in the results.
