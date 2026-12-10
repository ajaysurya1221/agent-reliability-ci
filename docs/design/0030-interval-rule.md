# 0030: check-change rule v3: an interval for the loss, two margins, one stake scaled to the suite

Record by the orchestrator, 2026-12-10. It extends 0019 (`arci check-change`) and 0025 (rule
v2). The maintainer chose this step after the Gate-1 study. The rule is **experimental and
opt-in**. It is never the default under this record.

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
   comparisons.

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
- On fresh reruns of four setups, all 13 wrong statements came from one setup. Runs that
  differ from one another as a whole are outside the proof, and that setup is a hint of it.
- On 50 tasks with five rounds the rule was undecided on 72.8% of comparisons of an agent
  with its own reruns.
- Planted losses are not real regressions.

Sources: `plan/exec/v2/study/RESULT-gate-0.md` at commit `2d55b8e` and
`plan/exec/v2/study/RESULT-gate-1.md` at commit `c9d0135`.

## Compatibility

- The rule is selected only by `--rule interval`. Without it, `check-change`, `arci verdict`
  and `arci change-report` take the same code path and write the same bytes as 3.7.0 for the
  same inputs at the same absolute path (tested by the existing golden files, unmodified).
- The rule has its own format (`arci-change/3`), its own decision record
  (`arci-change-decision/3`), its own history and predecessor checks, in the new module
  `src/arci/change_interval.py`. `check-change`, `arci verdict` and `arci change-report`
  dispatch on the rule's schema string. A campaign with this rule uses the version-2 campaign
  format of record 0026.
- No frozen file changes. `docs/STATISTICS_INTERVAL.md` is new and is frozen only at a
  release, by that release's record. This record sets no version and authorizes no release.
- An ARCI before this change that reads an `arci-change/3` rule refuses it with exit 3.

## Decision

### Command and rule file

```text
arci check-change ... --rule interval --max-rounds K [--block-above R] [--pass-below R]
```

- `--block-above R` (`tau`), default `1/50`. `--pass-below R` (`delta`), default `1/20`. Both
  are rationals that are whole multiples of `1/200`, with `0 <= tau < delta < 1`.
- `--max-rounds K` is required. `K` is the planned number of rounds. With the number of tasks
  `N` it fixes the stake, so it is part of the rule.
- `arci-change/3` holds: `schema_version`, `suite_id`, `tasks`, `alpha` (`"1/20"`),
  `block_above`, `pass_below`, `grid` (`200`), `stake_64ths`, `max_rounds`,
  `max_errored_pairs`, `score`, `pass_at_least`, `cluster` (`"none"`) and
  `fixed_before_runs: true`. It has no `margin` and no `stakes` field. Unknown fields are
  refused. `stake_64ths` is recomputed when a rule is loaded, and a rule whose stored value
  differs is refused. Digest and checks are as in rule 2 (`rule.sha256`, `plan.json`).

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
on the PASS side. The BLOCK-side factor falls as `d` rises and the PASS-side factor rises
with `d`, at every margin. So each observed wealth is at most the wealth the complete data
would give, `lo` can only be lower and `hi` only higher. The interval only widens.

### Validity

Conditions: (A1) within a round, given earlier rounds, task pairs are independent; (A2) the
mean loss over tasks is the same in every round; (A3) rounds are whole, and the task list,
the pairing, `K`, the stake and the threshold are fixed before any outcome.

Under these, at the true loss `L` each wealth is a non-negative supermartingale that starts
at 1, and each wealth is monotone in the margin. By Ville's inequality the chance that `lo`
is ever at or above `L` is at most 1/40 = 2.5%, and the chance that `hi` is ever at or below
`L` is at most 2.5%, whatever the number of rounds looked at. With `tau < delta`, a wrong
verdict has probability at most 2.5% whatever the true loss is. The full proof is
`plan/exec/v2/study/gate-0/PROOF.md` with `plan/exec/v2/study/gate-1/PROOF-addendum.md` at
commit `c9d0135`; `docs/STATISTICS_INTERVAL.md` restates it with the errored-pair step.

Not covered, and said so in the contract and the recipe:

- runs that shift as a whole (a shared outcome within a round);
- a mean loss that changes between rounds;
- a `K` chosen or changed after looking, including a new campaign that reuses old runs;
- a subset of the suite, which is a different `N` and so a different stake;
- any combination with a floor, critical tasks or `cluster: round`.

### Arithmetic

Exact integers decide. With `s = 64 (200 + j)` on the BLOCK side, the three factor
numerators are `s + a (200 - j)`, `s - a j` and `s - a (200 + j)` for `d = -1, 0, +1`, over
`s`. The PASS side mirrors them with `s = 64 (200 - j)`. A wealth reaches 40 when the product
of numerators is at least `40 s^n` for `n` pairs. The kernel may first compare integer lower
and upper bounds of the powers, and decides from them only when they separate the two sides;
otherwise it compares the full integers. No floating-point value decides. The limits are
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
- `arci verdict` replays a rule file of this format. `arci change-report` shows the interval
  for each round. A report of any other campaign keeps its bytes.
- `arci plan change --pilot` on a campaign of this format is refused (exit 3). Projection for
  this rule is not part of this record.
- The GitHub Action gains the inputs `rule`, `block-above` and `pass-below`.

### Plan check

Before any evaluated launch the plan prints the stake, the earliest possible BLOCK round (all
losses), the earliest possible PASS round (all gains) and the PASS round when every pair
ties. If PASS cannot be reached within `K` rounds with all ties, or once `max_errored_pairs`
pairs are errored, the campaign is refused with exit 3. The message names the smallest `K`
that would do, if one exists within the pair budget.

### Refusals (exit 3, before any evaluated launch)

1. `--rule interval` with `--margin`, `--floor`, `--critical`, `--critical-margin` or
   `--cluster round`.
2. `--block-above` or `--pass-below` without `--rule interval`.
3. `--rule interval` without `--max-rounds`.
4. A margin that is not a multiple of `1/200`, or `tau >= delta`, or a margin outside its
   range.
5. `N * K > 100000` (after discovery).
6. The plan check above.
7. A rule file whose `stake_64ths` is not the value its `N` and `K` give.

### Acceptance items

1. No `--rule`: every campaign file and stdout byte-identical to 3.7.0 for identical inputs
   at the same absolute path. The existing golden files and version-2 tests pass unmodified.
2. Every factor numerator and every `s` is positive for every `a` from 1 to 32 and every `j`
   from -199 to 199, on both sides (exact).
3. The crossing test equals an evaluation in exact fractions, and equals the full-integer
   comparison when the bounds are forced not to separate.
4. The limits equal a scan of all 399 margins. Each wealth is monotone in `j`.
5. The stake table: (500, 5) gives 7; (50, 5) gives 24; (500, 1) gives 17; the floor of 1
   and the cap of 32.
6. An oracle ported from the study code (`gate-1/core.py`), independent of `src`, agrees on
   hand-made data.
7. Monte Carlo (fixed seeds), independent tasks with unequal pass rates: with the true loss
   exactly `tau`, the share of campaigns that end in BLOCK, and with the true loss exactly
   `delta`, the share that end in PASS, are each at most 2.5% plus three standard errors.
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
- A version number, a release, or any change to `FROZEN.sha256`.
