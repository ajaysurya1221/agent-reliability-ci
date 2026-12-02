# 0025: check-change rule v2: a round-level conservative mode, a quality floor, critical tasks

Record by the orchestrator, 2026-11-30, revised after the consultant's review the same day.
Decision D-44 in `plan/exec/v2/DECISIONS.md` on the branch `v2/phase0`. This record extends
0019 (`arci check-change`) and 0023 (`arci plan change`).

## Why

1. **Correlated failures.** Version 1 multiplies one betting factor per task pair and assumes
   pairs independent across tasks and rounds (condition (b)). Agent evaluations are clustered:
   2026 measurements report intra-task correlation 0.25 to 0.81 and design effects up to 17.6
   (arXiv 2609.34320), and ignoring clusters raised a familywise false-split rate to 0.188 in a
   simulation (arXiv 2605.30315). ARCI's own contract shows a shared outcome per round raising
   a false PASS from 0.90% to 67.3% (`docs/STATISTICS_SUITE.md`, common mode). The verified
   remedy turns each independent cluster into one bounded observation (arXiv 2610.25613). In a
   check-change campaign the natural independent unit is the round.
2. **Two equally bad versions get a green check.** A floor on the new version's pass rate
   closes that gap.
3. **Some tasks must not regress.** Critical tasks get their own test, which can only veto.

## Compatibility

- A campaign uses the **version-2 campaign format** when any of these is given: `--cluster`,
  `--floor`, `--critical`, `--critical-margin` (this record), or `--max-launches`,
  `--max-minutes`, `--max-cost-usd`, `--provenance` (record 0026). Otherwise it is a version-1
  campaign: same code path, same files, same bytes on stdout and in every file as 3.0.0 for the
  same inputs at the same absolute path (tested).
- The version-2 format has its own rule (`arci-change/2`), its own decision record
  (`arci-change-decision/2`, holding every wealth of this record), its own history and
  predecessor checks, defined in the new module `src/arci/change_rule.py`. `check-change` and
  `arci verdict` dispatch on the rule's schema string. No frozen file changes before the
  release; `docs/STATISTICS_CHANGE.md` is new and is frozen at the 3.5.0 release.

## Decision

### Command and rule file

```text
arci check-change ... [--cluster none|round] [--floor F] [--critical TASK_ID]... [--critical-margin R]
```

- `--floor F`: a rational in (0, 1). `--critical TASK_ID`: repeatable, at most 32, each a
  discovered task id; unknown ids are refused with exit 3 after discovery and before any
  evaluated launch. `--critical-margin R`: a rational in [0, 1), default 0, only with
  `--critical`.
- `arci-change/2` holds every field of the version-1 rule plus `cluster`, `floor`, `critical`
  (sorted) and `critical_margin`, with `fixed_before_runs: true`; unknown fields are refused;
  digest and checks as version 1 (`rule.sha256`, `plan.json`).

### Notation

Tasks `i = 1..N`, rounds `r = 1..K`. `d_{r,i} = y_new - y_old` in {-1, 0, +1}, `c_{r,i} =
y_new` in {0, 1}. An errored or missing result is replaced, separately for each wealth, by the
value least favourable to that wealth's claim: `d = -1`, `c = 0` in wealths that can lead to
PASS; `d = +1`, `c = 1` in wealths that can lead to BLOCK. Margin `delta`, floor `f`, critical
margin `delta_c`, level `alpha = 1/20`, stakes `Q = {1/4, 1/2}`, equal mixture weights.

The unit `u` is the pair (`cluster: none`) or the round (`cluster: round`, values `D_r = (1/N)
sum_i d_{r,i}` and `C_r = (1/N) sum_i c_{r,i}`). Wealths are updated, and verdicts read, only
at complete round ends, as in version 1.

### The five e-processes

| Wealth | Factor per unit | Bet size | Claim when it crosses |
|---|---|---|---|
| main PASS | `1 + lambda_q (D + delta)` | `lambda_q = q / (1 - delta)` | mean loss below `delta` |
| main BLOCK | `1 - mu_q (D + delta)` | `mu_q = q / (1 + delta)` | mean loss above `delta` |
| floor PASS | `1 + a_q (C - f)` | `a_q = q / f` | new mean pass rate above `f` |
| floor BLOCK | `1 - b_q (C - f)` | `b_q = q / (1 - f)` | new mean pass rate below `f` |
| critical BLOCK, task `t` | `1 - mu'_q (d_{r,t} + delta_c)` | `mu'_q = q / (1 + delta_c)` | task `t`'s mean loss above `delta_c` |

Each wealth is the mixture over `q` of the products. Every factor is at least `1 - q > 0`.

### Validity

Write `theta_i = E[d_{r,i}]` and `pi_i = E[c_{r,i}]` (fixed over rounds by condition (c)),
`theta = (1/N) sum_i theta_i`, `pi = (1/N) sum_i pi_i`. The nulls are: main PASS `theta <=
-delta`; main BLOCK `theta >= -delta`; floor PASS `pi <= f`; floor BLOCK `pi >= f`; critical
`t`, `theta_t >= -delta_c`. Conditions (a), (c) to (f) of version 1 hold throughout; (b) is
replaced by

- (b1) for `cluster: none`: pairs jointly independent across tasks and rounds (version 1), or
- (b2) for `cluster: round`: rounds independent of each other, with any dependence among the
  pairs of one round.

Fix `q` and a wealth whose null holds, and let `F_{r-1}` be everything observed before round
`r`.

- **Pair units under (b1), main and floor wealths.** The round's factor is a product over
  tasks. By joint independence its conditional expectation is the product of the task
  expectations, `prod_i (1 + lambda_q (theta_i + delta))` for main PASS (and the analogous
  forms for the others). These are non-negative numbers whose average is `1 + lambda_q (theta
  + delta) <= 1` under the null; by the AM-GM inequality their product is at most the N-th
  power of their average, so at most 1. Individual tasks may have `theta_i > -delta`; only
  the average enters. This is the argument of the released round-end proof
  (`docs/STATISTICS_SUITE.md`), applied to each wealth.
- **Round units under (b2).** The round's factor is linear in `D_r` (or `C_r`), and
  `E[D_r | F_{r-1}] = theta` because each round contains each task once; so the conditional
  expectation of the factor is `1 + lambda_q (theta + delta) <= 1`, whatever the dependence
  inside the round.
- **Critical wealths, either mode.** One pair of task `t` per round; rounds independent under
  (b1) and (b2); the factor's conditional expectation is `1 - mu'_q (theta_t + delta_c) <= 1`.
- So each mixture is a non-negative supermartingale at round ends starting at 1, and by
  Ville's inequality it ever reaches `c` with probability at most `1/c`.
- **Errored and missing results.** Path by path, the substituted value is never more
  favourable to a wealth's claim than the true outcome would have been, so the observed
  wealth is at most the complete-data wealth at every round end; its crossing probability is
  bounded by the complete-data one (the released missing-data argument).

### Combining them

Let the BLOCK family have `m = 1 + [floor set] + (number of critical tasks)` members.

- **Thresholds.** Every PASS wealth uses `2/alpha`; every BLOCK wealth uses `2m/alpha` (with
  no floor and no critical task, `m = 1`, version 1's threshold).
- **Verdict at each round end, in this order.**
  1. **ERROR** for every structural failure version 1 gives ERROR for (invalid inputs,
     broken seals, launch failures, errored pairs beyond `max_errored_pairs`), checked first,
     exactly as version 1.
  2. **BLOCK** if any BLOCK wealth has reached its threshold at any round end so far; the
     report names each crossed component in its own words (a floor-only BLOCK says the new
     version's pass rate is below the floor; it does not say the new version is worse than
     the old one).
  3. **PASS** if the main PASS wealth and, when a floor is set, the floor PASS wealth have each
     reached `2/alpha` at some round end so far.
  4. Otherwise continue; at the cap or a budget stop (record 0026), **INCONCLUSIVE**, naming
     what was missing.
- **Error claims.** A PASS asserts every PASS claim; if any of their nulls holds, PASS
  requires that wealth to have crossed, which has probability at most `alpha/2`
  (intersection-union). The probability of naming **any** BLOCK component whose null holds is
  at most `m * alpha/(2m) = alpha/2` under any dependence among components (union bound).
  Both hold for every stopping rule, so caps and budgets do not change them.
- **The floor.** With `--floor 0.8` and both versions at a true 30%, PASS needs the floor PASS
  wealth to cross although its null holds: probability at most `alpha/2`, not zero.
- **Registering a floor or critical tasks changes the main test too.** They enlarge the BLOCK
  family, so the main BLOCK threshold rises from `2/alpha` to `2m/alpha`. On identical
  outcomes, a campaign that would BLOCK without them can therefore end INCONCLUSIVE or even
  PASS with them (the engine worker found a 14-task, 6-round example: BLOCK at round 1 without
  a critical task, PASS at round 4 with one always-tied task registered as critical). The error
  bounds above hold either way; this is the price of the extra components, and
  `arci plan change` and the report state the thresholds in force.
- **A critical task's own test can only veto, and slowly.** With `delta_c = 0`, one critical task (`m = 2`,
  threshold 80) and the registered stakes, the mixture first reaches 80 after **13**
  consecutive losses (12 give 72.149); gains in between lower it. A campaign can also PASS
  before any veto is possible (for example in round 1, when the main and floor wealths cross
  first). The report lists every critical task with its losses and says that a missing veto is
  not evidence that the task did not regress.

### Costs and stated limits

- **All ties.** The tie factor of the main PASS mixture is `((37/36)^n + (19/18)^n)/2` after
  `n` units; it first reaches 40 at **n = 79**: 79 pairs in `cluster: none` (4 rounds of a
  20-task suite) but **79 rounds** in `cluster: round`, whatever `N` is. A single stake of 1
  would need 36 rounds. Gains move the wealth faster than ties; losses slower.
- **Default cap and feasibility.** In `cluster: round` the default cap is `max(ceil(400/N),
  79-for-the-margin)`, computed as version 1 computes its all-ties floor but in units, and the
  same feasibility checks apply to units; the printed earliest PASS and BLOCK rounds are
  computed per mode.
- **Not covered.** Dependence across rounds (an incident lasting several rounds, a cache shared
  between rounds, a provider change mid-campaign) breaks (b2) as it breaks (b1). The report
  lists each round whose errored-pair count is more than three times the campaign's median
  round, in these words: "Round R had X errored pairs, more than three times the campaign
  median. If these errors reflect dependence across rounds, the campaign's error bound does
  not apply." A flag alone does not establish dependence (errors within tolerance are scored
  conservatively and keep the bound), and the report gives no rerun advice.
- **Arithmetic size.** Round means multiply denominators by `N`. A test at the extreme
  allowed sizes (100000 registered pairs, the largest margin and floor denominators accepted)
  checks run time, formatting and full-prefix replay before release; until it passes, the
  record makes no claim about it.

### `arci plan change`

- **Scenario mode only** for the new options: `--cluster round` and `--floor F` are projected
  by a seeded Monte Carlo simulation (20000 campaigns by default, at most 2 x 10^8 simulated
  pairs, seed printed). Each campaign draws, per task and round, a joint `(old, new)` outcome
  from the scenario's joint law (independent arms, or `--agreement A` through
  `homogeneous_suite_law`), independently across tasks and rounds: the projection is for the
  independent case and says so. Every probability carries a 95% Wilson interval and is
  labelled `estimated`; a target is reported as met, not met, or undetermined when the
  interval straddles it.
- `--pilot` with an `arci-change/2` campaign is refused (exit 3, `pilot projection is not
  available for rule v2`). `--critical` is refused (exit 3, `critical tasks are not
  projected: full-gate verdict probabilities would be wrong without them`).
- Without the new options every existing call prints byte-identical output.

### Acceptance items

1. No new option: every campaign file and stdout byte-identical to 3.0.0 for identical inputs
   at the same absolute path.
2. Every factor non-negative over the full value grid for every stake (exact).
3. `cluster: none`, no floor, no critical task, version-2 format (forced by `--provenance`):
   decisions equal version 1's at every round end on the same data.
4. Monte Carlo (fixed seeds): under a within-round shared shock, `cluster: round` keeps wrong
   PASS and wrong BLOCK within the Bench-1 reading rule; `cluster: none` does not (shows why
   the mode exists).
5. Floor at true rate exactly `f`: floor PASS crossing frequency within the Bench-1 reading
   rule.
6. Critical: 13 consecutive losses cross at threshold 80, 12 do not; a tied task never
   crosses; the cap prevents a veto where the record says.
7. Order: ERROR before BLOCK before PASS at the same round end; components named.
8. `arci verdict` replays an `arci-change/2` campaign to the same verdict and round.
9. Refusals (exit 3): unknown critical id (after discovery, before evaluated launches), floor
   outside (0, 1), `--critical-margin` without `--critical`, more than 32 critical tasks,
   `plan change --critical`, `plan change --pilot` on a v2 campaign.
10. The extreme-size test of "Arithmetic size".

- **Fail rule.** If item 4 or 5 fails in a regime where the mode's conditions hold, that mode
  is not released.
