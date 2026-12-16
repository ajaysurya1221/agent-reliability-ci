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
