# 0030: check-change rule v3: an interval for the loss, two margins, one stake scaled to the suite

Record by the orchestrator, 2026-12-10. It extends 0019 (`arci check-change`) and 0025 (rule
v2). The maintainer chose this step on 2026-12-10, after the Gate-1 study, from the options
the orchestrator put to him; `plan/exec/v2/DECISIONS.md` has no entry for it. The rule is
**experimental and opt-in**. It is never the default under this record.

## Why

1. **One margin answers one question.** Rules 1 and 2 ask whether the mean loss is below one
   margin, 10 points by default. In the Gate-0 study the released rule passed 95.0% of planted
   5-point losses, as it claims to. A team that wants "block above 2 points, pass below 5"
   has no rule for it.
2. **A verdict carries less than an interval.** The same arithmetic gives, at every round
   end, a lower and an upper limit for the mean loss. Printing them shows how far a campaign
   is from a decision.
3. **Fixed stakes do not suit every suite size.** In Gate-0, read as a two-margin rule, the
   released stakes 1/4 and 1/2 blocked 63.42% of planted 5-point losses on 500 tasks with five
   rounds. In Gate-1 one stake scaled to the suite size blocked 79.75% on the same
   comparisons. That is a descriptive number on records already counted once, and it missed
   its registered bar (next section).

## What the evidence allows

Every user-facing page that describes this rule carries these statements, with links to the
two study results.

- On 120 published reruns of 12 agent setups, the interval's sixteen registered
  wrong-statement shares were between 0.33% and 1.00%. The bound is 2.5%.
- On 500 tasks with five rounds it blocked 1,914 of 2,400 planted 5-point losses (79.75%).
  The released stakes, read the same way, blocked 1,522 (63.42%). **The rule missed the bar
  registered for it** (1,935), and the registered answer of the study is no.
- That comparison is on records an earlier study had already counted. The stake used on 500
  tasks was never run on fresh records.
- On fresh reruns of four setups, all 13 wrong statements (8 and 5 of 800) came from one
  setup. For that setup alone the shares were 8 and 5 of 200 (4.0% and 2.5%), against a bound
  of 2.5%. The other three setups decided almost nothing. Runs that differ from one another
  as a whole are outside the proof. This setup is a hint of that, chosen after the count; it
  is not a finding.
- On 50 tasks with five rounds the rule was undecided on 72.8% of comparisons of an agent
  with its own reruns.
- Planted losses are not real regressions.

Sources, on the branch `study/gate-1`: `plan/exec/v2/study/RESULT-gate-0.md` at commit
`2d55b8e` and `plan/exec/v2/study/RESULT-gate-1.md` at commit `c9d0135`.

## Compatibility

- The rule is selected only by `--rule interval`. Without it, `check-change`, `arci verdict`
  and `arci change-report` take the same code path and write the same bytes as 3.7.0 for the
  same inputs at the same absolute path (tested by the existing golden files, unmodified).
- The rule has its own format (`arci-change/3`), its own decision record
  (`arci-change-decision/3`), its own history and predecessor checks, in the new module
  `src/arci/change_interval.py`. `check-change`, `arci verdict` and `arci change-report`
  dispatch on the rule's schema string. A campaign with this rule uses the version-2 campaign
  format of record 0026.
- No frozen file changes. `docs/STATISTICS_INTERVAL.md` and this record are new and are
  pinned in `FROZEN.sha256` only at a release, by that release's record. This record sets no
  version and authorizes no release.
- `docs/STATISTICS_CHANGE.md` (frozen) says that without a v2 option the released rule and
  campaign format apply. That sentence describes campaigns without `--rule`; it is not
  edited. `docs/STATISTICS_INTERVAL.md` and the reference page state that `--rule interval`
  is the one further way to select a rule.
- An ARCI before this change that reads an `arci-change/3` rule refuses it with exit 3.

## Decision

### Command and rule file

```text
arci check-change ... --rule interval --max-rounds K [--block-above R] [--pass-below R]
```

- `--block-above R` (`tau`), default `1/50`. `--pass-below R` (`delta`), default `1/20`. Both
  are rationals that are whole multiples of `1/200`, with `0 <= tau < delta < 1`. Each is
  written as a fraction or a decimal, as for `--floor`.
- `--max-rounds K` is required. `K` is the planned number of rounds. With the number of tasks
  `N` it fixes the stake, so it is part of the rule.
- `arci-change/3` holds: `schema_version`, `suite_id`, `tasks`, `alpha` (`"1/20"`),
  `block_above`, `pass_below`, `grid` (`200`), `stake_64ths`, `max_rounds`,
  `max_errored_pairs`, `score`, `pass_at_least`, `cluster` (`"none"`) and
  `fixed_before_runs: true`. It has no `margin` and no `stakes` field. Unknown fields are
  refused. `stake_64ths` is recomputed when a rule is loaded, and a rule whose stored value
  differs is refused. The digest is computed as in rule 2 (`rule.sha256`).
- `max_errored_pairs` is `ceil(N * K / 100)`, as in rule 2. There is no option for it, and a
  rule file with another value is refused.

### Notation

Tasks `i = 1..N`, rounds `r = 1..K`. `d = y_new - y_old` in {-1, 0, +1} for one task pair.
The loss is `L = -mean d`: positive when the new version passes less often. Margins are
`m = j/200` for integers `j` from -199 to 199.

### The stake

`a = max(1, min(32, isqrt(37 * 4096 // (N * K))))` and the stake is `q = a/64`. So `a` is the
largest integer from 1 to 32 with `a^2 * N * K <= 37 * 4096`, or 1 if there is none. The
constant 37 stands for `2 ln 40 / v` with a guessed share `v = 1/5` of task pairs that
disagree. Examples: 24/64 for 50 tasks and five rounds, 7/64 for 500 tasks and five rounds.
`N` and `K` are fixed before any evaluated launch, so the stake is too.

### The two wealths at a margin

| Wealth at margin `m` | Factor per task pair | Claim when it reaches 40 |
|---|---|---|
| BLOCK side | `1 - q (d + m) / (1 + m)` | the mean loss is above `m` |
| PASS side | `1 + q (d + m) / (1 - m)` | the mean loss is below `m` |

Each wealth is the product of its factors over every task pair of every complete round so
far. There is one stake, so there is no mixture. Every factor is positive for `q <= 1/2` and
`-1 < m < 1`. Wealths are read only at complete round ends.

### The interval and the verdict

- At a round end, `lo_now` is the largest grid margin whose BLOCK-side wealth is at least 40,
  and `hi_now` the smallest grid margin whose PASS-side wealth is at least 40. If there is
  none, that end has no limit yet.
- The reported limits are running: `lo` is the largest `lo_now` so far and `hi` the smallest
  `hi_now` so far.
- BLOCK at the first round end with `lo >= tau`. Otherwise PASS at the first round end with
  `hi <= delta`. Otherwise INCONCLUSIVE at the cap. BLOCK is checked before PASS. The first
  decision stands and the campaign stops there.
- If the errored pairs so far exceed `max_errored_pairs`, the verdict is ERROR. Order at one
  round end: ERROR, then BLOCK, then PASS.
- If `lo >= hi` the output says that the two limits have crossed and that the conditions
  probably do not hold. The verdict rule is unchanged.

### Errored pairs

An errored or missing result is replaced, separately for each side, by the value least
favourable to that side's claim, as in rules 1 and 2: `d = +1` on the BLOCK side and `d = -1`
on the PASS side. At every margin and stake the BLOCK-side factor is smallest at `d = +1`
and the PASS-side factor is smallest at `d = -1`. So on every path and at every round end,
each observed wealth is at most the wealth computed from the outcomes the errored pairs would
have had, whatever decides which pairs error, including the outcomes themselves. The observed
wealth can reach 40 only if that wealth does. So the 2.5% bounds hold for the loss `L`
defined over all `N` pairs of every round, errored or not, provided A1 and A2 hold for those
outcomes. `lo` can only be lower and `hi` only higher: the interval only widens. If a pair
has no outcome at all (a task that cannot run), `L` is the loss the suite would have if it
ran.

### Validity

Conditions: (A1) within a round, given earlier rounds, task pairs are independent; (A2) the
mean loss over tasks, given earlier rounds, is the same in every round; (A3) rounds are whole, and the task list,
the pairing, `K`, the stake and the threshold are fixed before any outcome. With errored
pairs, A1 and A2 are read for the outcomes all pairs would have had (see Errored pairs).

Under these, at the true loss `L` each wealth is a non-negative supermartingale that starts
at 1, and each wealth is monotone in the margin. By Ville's inequality the chance that `lo`
is ever at or above `L` is at most 1/40 = 2.5%, and the chance that `hi` is ever at or below
`L` is at most 2.5%, whatever the number of rounds looked at.

A BLOCK says the loss is above `tau`, so it is wrong exactly when `L <= tau`. A PASS says the
loss is below `delta`, so it is wrong exactly when `L >= delta`. With `tau < delta` at most
one of the two can be wrong for a given `L`, so a wrong verdict has probability at most 2.5%
whatever the true loss is, including `L = tau`, `L = delta` and `tau = 0`. `L` need not be a
grid margin. At `L = 1` or `L = -1` the wrong-side wealth only falls, so no wrong statement
is possible there.

The full proof is `plan/exec/v2/study/gate-0/PROOF.md` with
`plan/exec/v2/study/gate-1/PROOF-addendum.md` at commit `c9d0135` on the branch
`study/gate-1`; `docs/STATISTICS_INTERVAL.md` restates it with the errored-pair step.

Not covered, and said so in `docs/STATISTICS_INTERVAL.md` and
`docs/recipes/check-change.md`:

- runs that shift as a whole (a shared outcome within a round);
- a mean loss that changes between rounds;
- a `K` chosen or changed after looking, including a new campaign that reuses old runs;
- a subset of the suite, which is a different `N` and so a different stake;
- any combination with a floor, critical tasks or `cluster: round`.

### Arithmetic

Exact integers decide. With `s = 64 (200 + j)` on the BLOCK side, the three factor
numerators are `s + a (200 - j)`, `s - a j` and `s - a (200 + j)` for `d = -1, 0, +1`, over
`s`. On the PASS side `s = 64 (200 - j)` and the numerators are `s - a (200 - j)`, `s + a j`
and `s + a (200 + j)` for `d = -1, 0, +1`. A wealth reaches 40 when `P >= 40 s^n`, where `P`
is the product of the numerators of the `n` pairs. The kernel may first compute integers with
`P_lo <= P <= P_hi` and `Q_lo <= 40 s^n <= Q_hi`. Every lower bound is rounded toward zero
and every upper bound away from zero at each truncated multiplication (all quantities are
positive). It answers yes if `P_lo >= Q_hi` and no if `P_hi < Q_lo`. Otherwise it compares
the full integers `P` and `40 s^n`. So the answer always equals the full-integer comparison,
whatever precision the bounds use, and two implementations agree. No floating-point value
decides. The limits are
found by bisection over `j`, which monotonicity allows. A pair budget `N * K` above 100000 is
refused, as in rule 1.

### Output and records

- After the `VERDICT:` line the text says, for example, `95% interval for the mean pass-rate
  loss (old minus new): 1.5 to 6.0 points.` A missing end reads `no lower limit yet` or `no
  upper limit yet`. The next line names the rule as experimental and gives `tau`, `delta`,
  the stake, `N` and `K`.
- Each look in `arci-change-decision/3` holds the round, the errored pairs, the cumulative
  counts of losses, ties and gains, `lo_now`, `hi_now`, `lo`, `hi` (integers `j`; -200 and
  200 mean no limit yet) and the verdict.
- `plan.json` of a campaign with this rule has no `margin` key. It holds `rule: "interval"`,
  `block_above`, `pass_below` and `stake_64ths` next to the version-2 keys, and
  `arci change-report` checks each against the rule.
- `arci verdict` replays a rule file of this format. `arci change-report` shows the interval
  for each round. Its JSON report of such a campaign has schema `arci-change-report/2`, with
  `margin: null`, the two margins, the stake and the four limits per round.
  `arci-change-report/1` and its model are unchanged, so a report of any other campaign
  keeps its bytes.
- `arci plan change --pilot` on a campaign of this format is refused (exit 3). Projection for
  this rule is not part of this record.
- The GitHub Action gains the inputs `rule`, `block-above` and `pass-below`, passed through
  only when set. With `rule: interval` the input `max-rounds` is required. A refusal before
  any evaluated launch is shown in the job summary with its message, including the smallest
  `K` of the plan check.

### Plan check

Before any evaluated launch the plan prints the stake, the earliest possible BLOCK round
(every pair a loss), the earliest possible PASS round (every pair a gain), the PASS round
when every pair ties, and the largest number of errored pairs (scored `d = -1`, all other
pairs tied) with which PASS is still reached by round `K`.

The campaign is refused with exit 3 if, after `K` rounds with all `N * K` pairs tied, the
PASS-side wealth at margin `delta` is below 40. The message names the smallest `K` that
passes, if one exists with `N * K <= 100000`.

With all ties the PASS-side wealth at `delta = dj/200` after `n` pairs is
`(1 + a dj / (64 (200 - dj)))^n`. At the default `delta = 1/20` this is `(1 + a/1216)^n`, and
the check passes exactly when `N * K >= 143`. So 12 tasks need `K >= 12`, 20 tasks `K >= 8`,
50 tasks `K >= 3`, 115 tasks `K >= 2`, and 150 tasks or more pass with `K = 1`. A smaller
`delta` needs more pairs: 404 at 3 points, 892 at 2 points, 3,898 at 1 point and 15,663 at
half a point. Below the default the check is not monotone in `K`, because the stake falls as
`N * K` grows: at 3 points, pair budgets 420 to 425 fail although 404 passes. The refusal
message says so when a smaller `K` passes.

The errored-pair number is printed and does not refuse. It is small on small plans: 50 tasks
and five rounds reach PASS with all ties and at most 2 errored pairs, while
`max_errored_pairs` is 3 there. The number counts wealth only and ignores the ERROR check:
on 500 tasks and five rounds the wealth survives 87, but the campaign ends in ERROR at 26.
The recipe says this.

### Refusals (exit 3, before any evaluated launch)

1. `--rule interval` with `--margin`, `--floor`, `--critical`, `--critical-margin` or
   `--cluster round`. To detect an explicit `--margin`, the parser default of `--margin`
   becomes unset and `1/10` is applied when `--rule` is absent. Help text and every output
   without `--rule` keep their bytes (acceptance item 1).
2. `--block-above` or `--pass-below` without `--rule interval`.
3. `--rule interval` without `--max-rounds`.
4. `--block-above` or `--pass-below` that is not a whole multiple of `1/200`, or
   `tau >= delta`, or `tau < 0`, or `delta >= 1`.
5. `--max-rounds` below 1 or above 100000 (before discovery), or `N * K > 100000` (after
   discovery).
6. The plan check above.
7. A rule file whose `stake_64ths` or `max_errored_pairs` is not the value its `N` and `K`
   give.
8. `--rule interval` with `--example` or `--same`. The bundled example has 20 tasks, so this
   rule cannot reach PASS on it in fewer than 8 rounds with all ties, and its pinned rounds in
   record 0026 belong to rule 2.

Allowed with `--rule interval`, with the meaning they have in rule 2: `--plan-only` (stops
after the plan check), `--provenance`, `--max-launches`, `--max-minutes`, `--max-cost-usd`,
`--judge-check` (refusals 1 to 4 are checked before the judge check runs), `--format`,
`--timeout-seconds` and `--out-dir`.

### Acceptance items

1. No `--rule`: every campaign file and stdout byte-identical to 3.7.0 for identical inputs
   at the same absolute path. The existing golden files and version-2 tests pass unmodified.
2. Every factor numerator and every `s` is positive for every `a` from 1 to 32 and every `j`
   from -199 to 199, on both sides (exact).
3. The crossing test equals an evaluation in exact fractions, and equals the full-integer
   comparison when the bounds are forced not to separate.
4. The limits equal a scan of all 399 margins. Each wealth is monotone in `j`.
5. The stake table: (500, 5) gives 7; (50, 5) gives 24; (500, 1) gives 17; the floor of 1
   and the cap of 32. The plan check at the default margins: (20, 7) is refused and names
   `K = 8`; (20, 8) passes with all-ties PASS at round 8; (50, 2) is refused and names
   `K = 3`; (50, 5) gives round 4 with at most 2 errored pairs; (500, 5) gives round 2 with
   at most 87.
6. An oracle ported from the study code (`gate-1/core.py`), independent of `src`, agrees on
   hand-made data.
7. Monte Carlo (fixed seeds, at least 4,000 campaigns per case, no errored pairs):
   independent tasks with unequal pass rates given as exact rationals, so that the mean over
   tasks of `P(old passes) - P(new passes)` is exactly the stated loss in every round. Cases:
   (N, K) = (50, 5) and (115, 4), each with a share of disagreeing pairs near 0.3 and near
   0.5. With `SE = sqrt(0.025 * 0.975 / C)` for `C` campaigns: (a) true loss exactly `tau`:
   the share of campaigns that end in BLOCK is at most 2.5% + 3 SE; (b) true loss exactly
   `delta`: the share that end in PASS is at most 2.5% + 3 SE; (c) in both cases, with every
   campaign run through all `K` rounds without stopping, the share with `lo >= L` at any
   round end and the share with `hi <= L` at any round end are each at most 2.5% + 3 SE.
   This item checks the bound only; agreement of the kernel with exact arithmetic is items
   3, 4 and 6.
8. Errored pairs never narrow the interval. Order: ERROR before BLOCK before PASS at the same
   round end.
9. `arci verdict` replays a campaign of this format to the same decision record, apart from
   the seal and the input paths. A predecessor chain is accepted; a changed rule, digest or
   history is refused.
10. Every refusal above exits 3.
11. 100 tasks and 1000 rounds: a campaign prefix and its replay finish within the time bound
    the test states.

- **Fail rule.** If item 7 fails in a regime where the conditions hold, the rule is not
  released.

## Not in this record

- A default. `--rule interval` stays opt-in until a later record says otherwise, on fresh
  evidence.
- More than one stake, a floor, critical tasks or round clustering with this rule.
- Projection in `arci plan change`.
- An example for this rule (`--example`, `--same`).
- A version number, a release, or any change to `FROZEN.sha256`.
