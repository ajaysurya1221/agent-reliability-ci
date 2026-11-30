# 0025: check-change rule v2: a round-level conservative mode, a quality floor, critical tasks

Record by the orchestrator, 2026-11-30. Decision D-44 in `plan/exec/v2/DECISIONS.md` on the
branch `v2/phase0`. This record extends 0019 (`arci check-change`) and 0023 (`arci plan
change`). Without any of the new options, a campaign is byte-for-byte the campaign of 3.0.0:
same rule file, same plan, same decisions, same output.

## Why

1. **Correlated failures.** `check-change` multiplies one betting factor per task pair and
   assumes pairs independent across tasks and rounds (condition (b)). Agent evaluations are
   clustered: 2026 measurements report intra-task correlation 0.25 to 0.81 and design effects
   up to 17.6 (arXiv 2609.34320), and ignoring clusters raised a familywise false-split rate to
   0.188 in a simulation (arXiv 2605.30315). ARCI's own contract already shows a shared outcome
   per round raising a false PASS from 0.90% to 67.3% (`docs/STATISTICS_SUITE.md`, common
   mode). The verified remedy is to turn each independent cluster into one bounded observation
   (arXiv 2610.25613). In a check-change campaign the natural independent unit is the round:
   a provider outage, a rate-limit episode or a cache that affects every task of one round
   stays inside that round.
2. **Two equally bad versions get a green check.** Non-inferiority says nothing about absolute
   quality: an old and a new version that both pass 30% of the tasks give PASS. A floor on the
   new version's pass rate closes that gap.
3. **Some tasks must not regress.** A suite average can hide the loss of the one task a team
   cares most about. Critical tasks get their own test, which can only veto.

## Decision

### Command and rule file

```text
arci check-change ... [--cluster round] [--floor F] [--critical TASK_ID]... [--critical-margin R]
```

- `--cluster round` (default `none`), `--floor F` (a rational in (0, 1)), `--critical TASK_ID`
  (repeatable, up to 32, each must be a discovered task id; unknown ids are refused with exit 3
  before any evaluated launch), `--critical-margin R` (a rational in [0, 1), default 0, only
  with `--critical`).
- With none of them, `rule.yaml` is the 3.0.0 `arci-outcomes/1` rule, written by the same code,
  and nothing below applies.
- With any of them, `rule.yaml` is an `arci-change/2` rule, defined in the new module
  `src/arci/change_rule.py` (the frozen `outcome_schema.py` is not touched): every field of
  the version-1 rule, plus `cluster`, `floor`, `critical` (sorted task ids) and
  `critical_margin`, with `fixed_before_runs: true`. Unknown fields are refused. Its digest
  is computed and checked exactly as for version 1 (`rule.sha256`, `plan.json`).
- `arci verdict` replays an `arci-change/2` campaign from its rule and snapshots, as it replays
  version 1.

### Notation

Tasks `i = 1..N`, rounds `r = 1..K`. For each pair, `d_{r,i} = y_new - y_old` in {-1, 0, +1}
and `c_{r,i} = y_new` in {0, 1}. As in version 1, an errored or missing result is replaced by
the value least favourable to the claim each wealth tests: `d = -1` and `c = 0` in every
wealth that can lead to PASS, `d = +1` and `c = 1` in every wealth that can lead to BLOCK.
Margin `delta`, floor `f`, critical margin `delta_c`, level `alpha` (1/20), stakes
`Q = {1/4, 1/2}`, mixture weights equal.

The observation unit `u` is the pair (`cluster: none`) or the round (`cluster: round`). Under
`cluster: round` the per-unit values are the round means `D_r = (1/N) sum_i d_{r,i}` and
`C_r = (1/N) sum_i c_{r,i}`, exact rationals in [-1, 1] and [0, 1].

### The five e-processes

Each is a mixture over `q` in `Q` of a product of non-negative factors, updated at round ends
only, exactly as version 1 (`walk_rounds`).

| Wealth | Factor per unit | Bet size | Claim when it crosses |
|---|---|---|---|
| main PASS | `1 + lambda_q (D + delta)` | `lambda_q = q / (1 - delta)` | mean loss below `delta` |
| main BLOCK | `1 - mu_q (D + delta)` | `mu_q = q / (1 + delta)` | mean loss above `delta` |
| floor PASS | `1 + a_q (C - f)` | `a_q = q / f` | new pass rate above `f` |
| floor BLOCK | `1 - b_q (C - f)` | `b_q = q / (1 - f)` | new pass rate below `f` |
| critical BLOCK, task `t` | `1 - mu'_q (d_{r,t} + delta_c)` | `mu'_q = q / (1 + delta_c)` | task `t` worse by more than `delta_c` |

Every factor is at least `1 - q > 0` because the bet sizes divide by the largest possible
deviation. Critical tasks use their own pair per round in both modes.

**Validity.** Fix one wealth and its null: main PASS, `E[D_u] <= -delta`; main BLOCK,
`E[D_u] >= -delta`; floor PASS, `E[C_u] <= f`; floor BLOCK, `E[C_u] >= f`; critical task `t`,
`E[d_{r,t}] >= -delta_c`. Under conditions (a), (c) to (f) of version 1, and with (b)
replaced by

- (b1) for `cluster: none`, pairs independent across tasks and rounds (unchanged), or
- (b2) for `cluster: round`, rounds independent of each other, with **any** dependence among
  the tasks of one round,

each unit's conditional mean given the past satisfies the null, so each factor has conditional
mean at most 1, the wealth is a non-negative supermartingale started at 1, and by Ville's
inequality it ever reaches `c` with probability at most `1/c`. The error substitution only
lowers the wealth whose claim it would help. Under (b2) the main PASS and BLOCK nulls concern
`(1/N) sum_i E[d_i]`, the same average loss as version 1, because each round contains each
task once.

### Combining them

Let the BLOCK family have `m = 1 + [floor set] + (number of critical tasks)` members.

- **Thresholds.** Every PASS wealth uses `2/alpha`. Every BLOCK wealth uses `2m/alpha`
  (Bonferroni over the BLOCK family; with no floor and no critical tasks `m = 1` and this is
  version 1's threshold).
- **Verdict at each round end, in this order.**
  1. If any BLOCK wealth has reached its threshold at any round end so far: **BLOCK**, naming
     every component that crossed.
  2. Else if the main PASS wealth and (when a floor is set) the floor PASS wealth have each
     reached `2/alpha` at some round end so far: **PASS**.
  3. Else continue; at the cap, or when a budget stops the campaign (record 0026):
     **INCONCLUSIVE**, naming what was missing.
- **Error claims.** A PASS asserts every PASS claim, so it is wrong when any of their nulls
  holds; that requires a true-null PASS wealth to have crossed, which has probability at most
  `alpha/2` (intersection-union: no correction). A BLOCK asserts at least one BLOCK claim; it
  is wrong only when every crossed component's null holds, which has probability at most
  `m * alpha/(2m) = alpha/2` under any dependence among the components (union bound). Both
  bounds hold for every stopping rule, so budgets and caps do not affect them.
- **The floor and "both bad".** With `--floor 0.8`, two versions that each pass 30% give
  BLOCK (floor BLOCK crosses) or INCONCLUSIVE, never PASS.
- **Critical tasks only veto.** One task has one pair per round; with `delta_c = 0` and stake
  1/2 a critical BLOCK needs about `log(2m/alpha)/log(1.5)` net losing rounds (12 for one
  critical task). The report lists every critical task with its losses even when it did not
  cross, and says that a missing veto is not evidence that the task did not regress.

### Costs and stated limits

- **Cost of `cluster: round`.** The number of units is the number of rounds, not pairs, and
  one unit can multiply a PASS wealth by at most `1 + q delta/(1 - delta)`. With a 10-point
  margin and the registered stakes, an all-ties campaign reaches `2/alpha = 40` after about
  81 units: 81 pairs in version 1 (5 rounds of a 20-task suite) but 81 **rounds** in round
  mode, whatever N is. Even a stake of 1 would need 35 rounds. Round mode therefore buys
  validity under within-round dependence at a price of many more launches; it suits cheap
  tasks, large budgets, or campaigns where a shared failure is a real risk.
  `arci plan change --cluster round` reports the price before any launch, and the Bench-1
  study measures it against the alternatives.
- **Not covered.** Dependence across rounds (an incident lasting several rounds, a cache shared
  between rounds, a provider change mid-campaign) breaks (b2) as it breaks (b1). The report
  flags every round whose errored-pair count is more than three times the campaign's median
  round, and the contract says such a campaign should be repeated rather than trusted.
- **Exact arithmetic.** Wealths stay exact rationals. Round means add a factor of `N` to each
  denominator; campaigns are capped at 100000 registered pairs as before, which keeps the
  numbers in range (tested at the cap).

### `arci plan change`

- `--cluster round` projects with the round mean law. The exact projection of 0023 enumerates
  pair counts; for round means it is replaced by a seeded Monte Carlo projection (20000
  campaigns, seed printed) with a 95% interval on each probability, labelled `estimated`.
- `--floor F` is projected in both modes, by Monte Carlo, with the scenario's candidate rate.
- Critical tasks are not projected; the output says so.
- Without the new options every existing call prints byte-identical output.

### Contract and tests

- `docs/STATISTICS_CHANGE.md` (new, frozen at the 3.5.0 release) states the five wealths, the
  combination, the conditions (b1)/(b2), the error claims, the limits and the report lines.
- Acceptance items:
  1. No new option: rule, plan, decisions and `verdict.txt` equal 3.0.0's for the same inputs.
  2. Every factor is non-negative for all unit values and stakes (property test over the full
     value grid, exact).
  3. Independent case, `cluster: none`, floor unset: exact operating characteristics equal
     version 1's.
  4. Monte Carlo (fixed seeds, 2000 campaigns per cell) with a within-round shared shock:
     `cluster: round` keeps wrong PASS and wrong BLOCK each at most `alpha/2` plus Monte Carlo
     error; `cluster: none` exceeds it (documents why the mode exists).
  5. Floor: two versions at 0.3 with `--floor 0.8` never PASS in 2000 campaigns; with true rate
     exactly `f`, floor PASS crosses at most `alpha/2` plus Monte Carlo error.
  6. Critical: a task losing every round crosses; a task tied every round never crosses.
  7. Combination order: BLOCK before PASS at the same round end; components named.
  8. `arci verdict` replays an `arci-change/2` campaign to the same verdict and round.
  9. Refusals (exit 3, before any evaluated launch): unknown critical id, floor outside (0, 1),
     `--critical-margin` without `--critical`, more than 32 critical tasks.
- **Fail rule.** If item 4 or 5 fails for a mode in a regime where its conditions hold, that
  mode is not released.
