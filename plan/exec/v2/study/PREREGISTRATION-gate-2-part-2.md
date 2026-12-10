# Gate-2: the interval rule on fresh reruns of hosted models (registration, part 2: analysis)

Registered 10 December 2026, before any row file or raw log of a study round was opened and before
any program other than the runner and `calls.py` read one.
[Part 1](PREREGISTRATION-gate-2.md) fixed the collection and is unchanged. This page fixes
every count. It does not change after its push.

Everything is counted once, by [gate-2/analyze.py](gate-2/analyze.py). A second program,
[gate-2/b/recount.py](gate-2/b/recount.py), was written by another agent from this page
alone, without sight of the first. The two write the same files, and the files must be
equal byte for byte. The section "What was known when this page was written" says how
far that independence went.

- **If the two outputs differ**, no result is reported from either. The difference and its
  cause are published. This page decides which program is wrong, only that program is
  corrected, and both are run again. If the page itself is silent on the point, that is
  reported as a gap in the registration, and both readings are shown.
- **If `state.json` cannot be read** as a JSON object with a list `done`, the programs stop
  and nothing is counted. No round is ever added or dropped by hand.
- The registered count is run with Python 3.13.18 on Linux, the build of
  `gate-2/environment.txt`. The simulated numbers use that build's `random` module and are
  reproducible on it.

Words from part 1 keep their meaning: configuration, run, round, cell, void, complete round.

- The **kernel** is the released code of the interval rule. Its design record,
  `docs/design/0030-interval-rule.md`, holds **the proof**: for tasks that vary
  independently within a round, each limit of the interval is wrong with probability at
  most 2.5%, however many rounds are looked at.
- The **stake** is the rule's one tuning number, fixed by the suite size and the round
  budget before any round is run.
- The **planning model** says every pair of a comparison is a loss with one fixed
  probability and a gain with another, independently. U1 tests forecasts made with it.

## Notation

- `H(s)` is the SHA-256 of the UTF-8 bytes of `s`, as 64 lowercase hex digits. "Order by
  `H`" means ascending order of that hex string.
- A **fraction** is written `a/b` in lowest terms with `b` positive, also when it is a whole
  number (`0/1`, `3/1`).
- `floor` rounds toward minus infinity. `isqrt` is the integer square root. For a fraction
  `x ≥ 0`, `root100(x) = isqrt(floor(x·10^4))`, which is `floor(100·sqrt(x))`. For `x ≤ 0` it
  is 0.
- A **point** is one hundredth of a pass rate. The margin grid is `j/200`, so `j` counts
  half points: `j = 4` is 2 points and `j = 10` is 5 points.

## Records

- The four cells, in this order everywhere: `an-agent` (`n` = 96), `an-tool` (`n` = 500),
  `oa-agent` (`n` = 96), `oa-tool` (`n` = 500). A cell's configurations are those in
  `configs.json` whose id starts with the cell's name and a hyphen, in the order of that
  file. Their **short names** are the rest of the id: `base-1`, `base-2`, `bare`, `effort`,
  `old`, `swap`. A cell's tasks are the lines of `agent_suite_ids.txt` or
  `tool_suite_ids.txt`, in file order.
- The data folder (`--data`) holds `state.json` and one folder per round. The labels are
  `round-01` to `round-48`. A label's **number** is its last two digits, 1 to 48.
  `configs.json` and the two id files are read from the folder `gate-2/`, found from the
  program's own location. Every file is read as UTF-8, decoded with Python's
  `errors="replace"` (bytes that are not UTF-8 become U+FFFD), and lines are those of
  Python's `str.splitlines`. If an id file does not hold exactly `n` lines (96 or 500), all
  different, the programs stop.
- **A run's outcomes.** For configuration `<id>` in a round, each line of `<id>.jsonl` is a
  JSON object with `task_id` and `outcome`. A task's outcome is `pass` or `fail` when
  exactly one line has its `task_id` and that line's `outcome` is that string. Otherwise it
  is **void**. A line is **at a limit** when it has a key `limit` whose value is not null.
- **A round is complete for a cell** as part 1 defines it, with check 2 added. Check 2 is
  stricter than part 1: it can leave out a round that part 1 would keep, never the
  reverse. In the order the program checks:
  the label is in the `done` list of `state.json` (reason `not done`). Then the cell's
  configurations are taken in order, and for each one all of these checks are made before
  the next configuration is looked at:
  1. both files exist as files, by Python's `Path.is_file()` (`file missing`). A folder or
     a dangling link in a file's place is `file missing`;
  2. both files can be read (`unreadable`): the meta file is one JSON object whose
     `cost_usd` and `seconds` are numbers from 0 to 1,000,000, both ends included
     (`0 <= x <= 10**6` on the int or float that `json.loads` gives), and every line of
     the row file that is not empty after Python's `str.strip()` is a JSON object whose
     `task_id` is a string. JSON is what Python's `json.loads` accepts, given the text or
     the line as it is, with no white space or byte order mark removed. `true` and `false`
     are not numbers. A file that exists and cannot be opened is also `unreadable`;
  3. the meta file's `inspect_status` is `success` (`status`);
  4. its `returned_models` is the list holding exactly the configuration's model name
     without the provider prefix, which is the text after the first `/` of the name in
     `configs.json` (`model name`);
  5. no line of the row file has a `task_id` outside the cell's tasks (`unknown task`);
  6. at most 2% of the cell's tasks are void in this run, that is `50·void ≤ n`
     (`void tasks`).

  The first check that fails gives the reason, written `<id>: <reason>` with the full
  configuration id, or `not done`. The programs do not stop on a damaged file.
- A cell's complete rounds, in label order, have **positions** 1 to `M`. A cell with `M`
  below 30 is **not evaluated**: it appears in `rounds.jsonl` and `runs.jsonl` and nowhere
  else.
- **Halves.** The first half of a cell is its complete rounds whose label number is 1 to
  24, the second half those with label number 25 to 48. **Odd** and **even** rounds are the
  complete rounds with an odd or an even label number.
- **Pairs.** For an old and a new run in one round, each task gives one pair: **void** if
  either outcome is void, else **minus** if old passed and new failed, **plus** if old
  failed and new passed, else **zero**. A round's counts are `(minus, zero, plus, void)`.

## Comparisons

Class A compares two identical configurations, so the true loss is zero. Class B is class A
with a planted loss of known size. Class C compares two different configurations, and the
true loss is not known. A cell's comparisons, in the order they are written:

1. `same` (class A): old `base-1`, new `base-2`.
2. `planted-2`, `planted-5`, `planted-10` (class B), unless skipped as below.
3. The cell's class C comparisons, in the order of this table.

| Cell | Name | Old | New |
|---|---|---|---|
| `an-agent` | `bare` | `base-1` | `bare` |
| `an-agent` | `effort` | `base-1` | `effort` |
| `an-agent` | `downgrade` | `base-1` | `old` |
| `an-agent` | `upgrade` | `old` | `base-1` |
| `an-tool` | `effort` | `base-1` | `effort` |
| `oa-agent` | `swap` | `base-1` | `swap` |
| `oa-agent` | `unswap` | `swap` | `base-1` |
| `oa-agent` | `effort` | `base-1` | `effort` |
| `oa-tool` | `swap` | `base-1` | `swap` |
| `oa-tool` | `unswap` | `swap` | `base-1` |

**Planted losses.** `planted-L` (`L` = 2, 5, 10) has old `base-1` and, as new, `base-2` with
some passes turned into fails. `P` is the number of passes of `base-2` over the cell's `M`
complete rounds. If `100·P < 2·L·M·n`, which is a flip probability above one half, the
comparison is skipped. Otherwise, in the round with label `ρ`, a pass of task `t` becomes a
fail when `u·100·P < L·M·n·2^64`, where `u` is the first 16 hex digits of
`H("gate-2|flip|" + cell + "|" + t + "|" + ρ)` read as an integer. One `u` serves all
three losses. The true loss of `planted-L` is taken as exactly `L` points: the expected
number of flips is exactly `L` points over the `M` rounds. The
flips are drawn at random, so the loss realised in one campaign of 5 rounds varies around
`L`, with a standard deviation of about 0.6, 1.0 and 1.4 points at 96 tasks for `L` = 2, 5
and 10, and about 0.3, 0.4 and 0.6 points at 500 tasks.

## Campaigns

A **campaign** is a comparison on `k` of the cell's complete rounds, taken in round order.
`k` is 3, 5 or 10. There are four kinds:

- **`block`**: block `b` (from 0) is the complete rounds at positions `b·k + 1` to
  `(b + 1)·k`, for every `b` with `(b + 1)·k ≤ M`. Blocks share no round.
- **`draw`**: for `i` = 0 to 199, the `k` complete rounds with the smallest
  `H("gate-2|draw|" + cell + "|k=" + k + "|i=" + i + "|" + ρ)`, where `ρ` is the round's
  label. Draws reuse rounds and are not independent of each other.
- **`late`**: as `draw`, with the prefix `"gate-2|late|"`, among the rounds of the second
  half only. Only `k` = 5, and only if each half has at least 10 complete rounds.
- **`even`**: as `draw`, with the prefix `"gate-2|even|"`, among the even rounds only. Only
  `k` = 5, and only if the cell has at least 10 odd and at least 10 even complete rounds.

Numbers such as `k` and `i` are written in decimal without padding. A kind's campaigns are
written in the order `block`, `draw`, `late`, `even`, and inside a kind by index. A kind
that is not defined for a cell or a `k` has no campaigns and no line in any file.

## The rule under test

The rule is the released kernel, `src/arci/change_interval.py` at the commit this branch
started from (`975ac44`), called as it is. With `a = stake_unit(n, k)`:

- **A look.** After round `r` of a campaign, with the cumulative counts of its rounds so
  far: `(lo_r, hi_r) = limits(a, minus, zero, plus, void)`.
- **Verdict.** The first `r` at which `lo_r ≥ 4` or `hi_r ≤ 10` decides: BLOCK if
  `lo_r ≥ 4`, otherwise PASS. If no round up to `k` decides, INCONCLUSIVE. `used` is the
  deciding `r`, or `k`.
- **Void pairs.** Each void pair is handled as the kernel handles an errored pair: a gain
  on the BLOCK side and a loss on the PASS side. The released rule also returns ERROR once
  a campaign has more than `ceil(n·k/100)` void pairs (3, 5 and 10 at 96 tasks, 15, 25 and
  50 at 500 tasks). That limit is not applied here: such a campaign is still judged.
  `runs.jsonl` gives the void counts of every run, so a reader can see how often it would
  have applied.
- **Interval at budget `k`.** `lo` is the largest `lo_r` and `hi` the smallest `hi_r` over
  `r` = 1 to `k`, whatever the verdict. The kernel returns −200 or 200 for a limit that no
  margin has reached. These values are used as they come, in `lo`, `hi` and every sum.
- **Wrong statements.** The rule states that the loss is above `lo` and below `hi`. With
  a true loss of `L` points: `claims_more` when `lo ≥ 2·L`, `claims_less` when
  `hi ≤ 2·L`. A limit equal to the true loss counts as wrong. These are the events the
  proof bounds, and a BLOCK at a true loss of exactly 2 points is one of them.
- The same verdict can be read without the limits: `lo_r ≥ 4` exactly when
  `crossed("block", 4, a, minus, zero, plus + void)`, and `hi_r ≤ 10` exactly when
  `crossed("pass", 10, a, minus + void, zero, plus)`. The simulations below use this form.

The stakes `a` are 22, 17 and 12 (in 64ths) at 96 tasks for `k` = 3, 5 and 10, and 10, 7
and 5 at 500 tasks.

## The other gates

These are the gates of Gate-0 and Gate-1, restated. Gate-1's result page calls `tost` the
"paired test, one look", `tost_bonf` the "paired test after every round, corrected" and
`run_t` the "t test on run scores, one look". On one campaign: `B` and `C` are the
total passes of the old and the new side over its `k` rounds, `N = n·k`, and a void outcome
is not a pass. Pair counts are cumulative over the rounds so far, and a void pair is
neither a minus nor a plus.

Five gates always decide. When they do not BLOCK they PASS.

| Name | BLOCK when |
|---|---|
| `drop_any` | `C < B` |
| `drop_2pt` | `50·(B − C) ≥ N` |
| `drop_5pt` | `20·(B − C) ≥ N` |
| `sign` | after round `k`: minus > plus and `40·Σ comb(m, x) < 2^m`, the sum over `x` = minus to `m`, with `m` = minus + plus |
| `sign_peek` | the `sign` condition holds on the cumulative counts after any round 1 to `k` |

Three gates use the two margins `τ = 2/100` and `δ = 5/100`. For an estimated loss and a
squared half-width `W`, in exact fractions:

> BLOCK when `loss > τ` and `(loss − τ)² > W`; otherwise PASS when `loss < δ` and
> `(δ − loss)² > W`; otherwise INCONCLUSIVE.

- **`tost`**, after round `k`. For each task, `d` is (its plus pairs − its minus pairs)/`k`
  over the campaign's rounds. `loss = −mean(d)` over the `n` tasks, `s²` is the sample
  variance of `d` over tasks (divisor `n − 1`), and `W = T²·s²/n`.
- **`tost_bonf`**: the same test after each round `r` = 1 to `k`, on rounds 1 to `r`, with
  the divisor `k` in `d` replaced by `r`. `T` stays the constant of the campaign's `k`. The
  first BLOCK or PASS stands.
- **`run_t`**, after round `k`. `B_r` and `C_r` are the passes of the old and the new run of
  round `r`. `loss = (B − C)/N`,
  `v = (Σ(B_r − mean B)² + Σ(C_r − mean C)²)/((2k − 2)·n²)` and `W = T²·v·2/k`.

The constants `T`, used as these decimal fractions:

| | `k` = 3 | `k` = 5 | `k` = 10 |
|---|---|---|---|
| `tost`, 96 tasks | 1.985251 | 1.985251 | 1.985251 |
| `tost`, 500 tasks | 1.964729 | 1.964729 | 1.964729 |
| `tost_bonf`, 96 tasks | 2.437110 | 2.628576 | 2.874073 |
| `tost_bonf`, 500 tasks | 2.402079 | 2.585718 | 2.819573 |
| `run_t` | 2.776445 | 2.306004 | 2.100922 |

The gates are named, in this order: `arci_interval` (the rule under test), `drop_any`,
`drop_2pt`, `drop_5pt`, `sign`, `sign_peek`, `tost`, `tost_bonf`, `run_t`.

## Shuffled versions

Version `v` of a cell (`v` = 0 to 198) moves each task's outcomes between the cell's
complete rounds. For each task `t`, order the complete rounds by
`H("gate-2|shuffle|" + v + "|" + cell + "|" + t + "|" + ρ)`. Shuffled round `j` (from 1)
gets, for every configuration of the cell at once, the task's outcomes from the `j`-th
round in that order. Shuffled round `j` keeps the label of the real round `j`. A task keeps
its pass count in every configuration and its pairing between configurations. Anything
that moved a whole run or a whole round together is destroyed.

## Criteria

Every criterion is judged at `k` = 5. "Pooled by size" means summed over the evaluated
cells with the same `n`. A criterion with nothing to count is reported as not judged: V2
at a size with no evaluated cell, D1 or D2 when no series of that test has `E > 0`.

`p` values come from 199 shuffled versions or 199 reference studies, so their denominator
is 200. In general the denominator is 1 + the number of versions or studies run, which is
10 with `--test-scale`. A flag `p ≤ 0.05` is computed as `20·numerator ≤ denominator`, and
`p ≤ 0.01` as `100·numerator ≤ denominator`.

- **V1 (the headline).** Class A, `draw` campaigns. For 96 tasks and for 500 tasks, the
  pooled number of draws with `claims_more` is at most 2.5% of the pooled draws, and so is
  the number with `claims_less`: `40·count ≤ draws`. This compares an estimate with the
  bound the proof gives. It is not a test with a known error rate, because draws share
  rounds. The section "What the criteria can and cannot see" says how noisy the estimate
  is.
- **V1-blocks.** Class A, `block` campaigns, all evaluated cells together, `B` blocks in
  all. Under the proof each kind of wrong statement has probability at most 1/40 per block.
  The bar `c` is the smallest count with `P(Binomial(B, 1/40) ≥ c) ≤ 1/50`, computed
  exactly; it is 4 for `B` from 24 to 41. V1-blocks is met when `claims_more` and
  `claims_less` are each below `c`. Two cells of one provider share an API key and run at
  the same time, so the 1/50 is approximate. This criterion sees only a gross failure. Met
  is not evidence that the bound holds. Not met is strong evidence that it does not.
- **V2 (round structure).** For a cell, `t` is the sum over its 200 class A draws of
  `max(lo, −hi)`. It is larger when intervals sit closer to, or beyond, a wrong statement.
  V2 is judged by size, once for 96 tasks and once for 500. The statistic is the sum of `t`
  over the evaluated cells of that size. The same sum is computed on each shuffled version,
  with the same draws. `p` = (1 + the number of versions whose sum is at least the real
  one)/200. V2 is **flagged** at a size when `p ≤ 0.025`, computed as
  `40·numerator ≤ denominator`: "rounds move the interval toward a wrong statement more
  than independent tasks would". The two sizes together keep the 0.05 level. The same `p`
  per cell is reported and is descriptive. A shift shared by both runs of a round cancels
  in the pair. V2 and D2 do not look for it. D1 sees it.
- **V3 (planted losses).** Class B, `draw` campaigns, for each `L` and each size: the pooled
  `claims_more` and `claims_less` are each at most 2.5% of the pooled draws, as in V1.
- **D1 (whole runs).** For a configuration, `s²` is the sample variance (divisor `M − 1`) of
  its `M` run totals, where a total is the run's number of passes. `E` is the sum over
  tasks of the sample variance of the task's `M` values (pass = 1, fail or void = 0). If
  tasks vary independently, `s²` is about `E`. The statistic is the sum of `s²/E` over all
  configurations of evaluated cells with `E > 0`. `p` = (1 + the number of shuffled
  versions whose statistic is at least the real one)/200. D1 is flagged when `p ≤ 0.05`:
  "run totals vary more than independent tasks give".
- **D2 (paired rounds).** The same for each evaluated cell's `same` comparison, with the
  round's (plus − minus) as the total and, per task, +1 for a plus, −1 for a minus and 0
  otherwise. This is the quantity the rule's proof needs to be free of round effects.
- **Size of the shift.** For each series of D1 and D2: the estimated standard deviation of
  a shift shared by a whole run is `sqrt(max(0, s² − E))` tasks. Its 90% upper bound
  replaces `s²` by `s²·(M − 1)/q`, with `q` the 10th percentile of chi-square with `M − 1`
  degrees of freedom, from the table below. Both are reported in hundredths of a point,
  rounded down: `root100(x·10^4/n²)` for `x = s² − E` and for `x = s²·(M − 1)/q − E`. A
  series with `(s²·(M − 1)/q − E)·10^4 > n²` is reported as "a shift of 1 point is not
  excluded". The bound treats the run totals as normal, which is rough. For D2 the shift
  is that of the difference of two runs: 1 point there is about 0.7 point per run. At 96
  tasks and 48 rounds this line cannot exclude 1 point: in simulation a series with no
  shift at all got it in 3 to 8 cases of 10. So "excluded" or "not excluded" is read as a
  finding only for the 500-task cells, and the estimate is above zero in about half of
  the series that have no shift.
- **U1 (the forecast).** For every comparison of every evaluated cell whose halves each
  have at least 10 complete rounds:
  - *Rates.* `ℓ` = minus pairs/(`n·h`) and `g` = plus pairs/(`n·h`), over the `h` rounds of
    the first half.
  - *Forecast.* 1,000 simulated campaigns of 5 rounds. A simulated round has `n`
    independent pairs: a minus with probability `ℓ`, a plus with probability `g`, else a
    zero. `F` is the three verdict counts.
  - *Observed.* `O` is the three verdict counts over the 200 `late` campaigns.
  - *Error.* `e` is the largest over the three verdicts of `|F/1000 − O/200|`. In general
    `F` is divided by the number of forecast campaigns run and `O` by the number of `late`
    campaigns, which is always 200.
  - *Reference.* 199 simulated studies in which the planning model is true. Study `q` has
    `M` simulated rounds with the rates `ℓ` and `g`, drawn one after another from its
    stream. The `i`-th one stands for the complete round at position `i` and takes its
    label. It gives an error `e_q` by the same steps: rates from the rounds at the
    first-half positions, its own forecast of 1,000 campaigns, and the cell's `late`
    campaigns read on its simulated rounds. `p` = (1 + the number of `e_q`
    at least `e`)/200.
  - U1 is met when fewer than three comparisons have `p ≤ 0.01`. Every `F`, `O`, `e` and
    `p` is reported. This `p` is not exact: the reference uses rates estimated from the
    first half, and where a forecast is nearly all one verdict a difference of one or two
    percentage points already gets the smallest `p`. In simulated collections in which the
    planning model was true, `p ≤ 0.01` came up in 2% to 4% of comparisons. The bar of
    three allows for that.
  - U1 met means the forecast error was not larger than the planning model itself gives
    from 24 rounds. That error is often 10 to 30 percentage points at 96 tasks. It does not
    mean the forecast was close.
- **U1 by odd and even rounds (descriptive).** The same, with the odd rounds in place of
  the first half and the `even` campaigns in place of the `late` ones. The first half is
  also the earlier part of the span. This second split does not confound the forecast with
  the hour, and is reported beside U1. It decides nothing: its summary line carries the
  same field `met`, computed the same way, and the headline and U1 do not use it. A
  comparison is judged for this split when the cell has at least 10 odd and at least 10
  even complete rounds. This split also shares any slow drift between its two sets. It
  says whether the planning model fits interleaved rounds, not whether a forecast holds
  later, and its `p` has the same limits as U1's.

**The generator.** A stream named `s` is Python 3.13's `random.Random(int(H(s)[:16], 16))`.
A simulated round takes from its stream, in this order: `minus = binomialvariate(n, ℓ)`
(no call, and `minus` = 0, when `ℓ` = 0), then
`plus = binomialvariate(n − minus, g/(1 − ℓ))` (no call, and `plus` = 0, when `g` = 0 or
`minus` = `n`). `ℓ` and `g` are converted to floating point by dividing the fraction's
numerator by its denominator, and `g/(1 − ℓ)` is computed from those two floating-point
numbers at the moment of the call; a quotient above 1.0 is replaced by 1.0. With
`base = "gate-2|U1|" + split + "|" + cell + "|" + comparison`, where `split` is `halves` or
`odd-even`: the forecast uses the stream `base + "|F"`, campaign after campaign, five
rounds each, all drawn whatever the verdict. Reference study `q` (from 0)
uses `base + "|R|" + q` for its `M` rounds and `base + "|R|" + q + "|F"` for its forecast.

**Percentiles**, by degrees of freedom `M − 1`. `t` is the 97.5th percentile of Student's t
and `q` the 10th percentile of chi-square, used as these decimal fractions.

| `M − 1` | `t` | `q` | | `M − 1` | `t` | `q` |
|---|---|---|---|---|---|---|
| 29 | 2.045230 | 19.767744 | | 39 | 2.022691 | 28.195785 |
| 30 | 2.042272 | 20.599235 | | 40 | 2.021075 | 29.050523 |
| 31 | 2.039513 | 21.433565 | | 41 | 2.019541 | 29.907091 |
| 32 | 2.036933 | 22.270594 | | 42 | 2.018082 | 30.765423 |
| 33 | 2.034515 | 23.110197 | | 43 | 2.016692 | 31.625454 |
| 34 | 2.032245 | 23.952253 | | 44 | 2.015368 | 32.487126 |
| 35 | 2.030108 | 24.796655 | | 45 | 2.014103 | 33.350381 |
| 36 | 2.028094 | 25.643300 | | 46 | 2.012896 | 34.215167 |
| 37 | 2.026192 | 26.492094 | | 47 | 2.011741 | 35.081432 |
| 38 | 2.024394 | 27.342950 | | | | |

## What the criteria can and cannot see

A reviewer simulated made-up collections before this page was frozen: 48 rounds, four
cells, tasks with unequal pass rates, and a shift of the pass rate drawn once per run. The
scripts and their outputs are in `gate-2/sim/`. They use no study record. They are not part
of the registered count and no second program checks them.

- **No shift.** Wrong statements about an unchanged agent were about 0.1% of draws per
  side, and both V1 lines were met in 99.9% of collections. A clean V1 is the expected
  result if tasks are independent, so it does not show much by itself.
- **A shift with a standard deviation of 0.5 point per run.** Both V1 lines were met in
  98%.
- **A shift of 1 point per run.** At 500 tasks the true share of wrong statements was
  2.5% per side, right at the bound, and the 500-task V1 line was met in 34% of
  collections. At 96 tasks the share was 0.4% and the line was met in 99%. D1 and D2 were
  flagged in 100 of 100 collections, and so was V2 on the 500-task cells.
- **A shift of 1.5 points per run.** The share at 500 tasks was about 7% per side.
- **How noisy a V1 line is.** The pooled count over 400 draws varies 2.5 to 3.5 times as
  much as a binomial count, because draws share rounds. A line at 500 tasks was met in 95%
  of collections when the true share per side was 0.6%, in 65% at 1.5%, in 38% at 2.45%,
  in 22% at 3.1% and in 3% at 5.4%. A count from 1 to 10 of 400 does not show that the
  true share is under 2.5%.
- **V1-blocks** reached its bar in about half of the collections when the true error rate
  per block was 10%, and in about one in ten at 5%.
- **V2, D1, D2 with no shift** were each flagged in about 5% of collections. With a
  0.5-point shift, D1 was flagged in 100% and D2 in 91%. V2 on the 500-task cells alone
  had `p ≤ 0.05` in 83%, and on the 96-task cells alone in 14%. These two shares are at
  0.05. The registered flag at one size is `p ≤ 0.025`, which is reached less often; the
  simulation did not record that level.
- **U1.** With no shift, two or more comparisons had `p ≤ 0.01` in 12 of 120 collections
  and three or more in 1 of 120. With a 2-point shift, three or more did in 65 of 68. With
  a 1-point shift, three or more did in 20% of 98.

The shift model is one normal shift of the pass rate per run. Real runs may differ in
other ways, and these numbers do not cover them.

## The reference loss of a class C comparison

Class C has no known truth. Its estimate uses all `M` complete rounds. With `d_r` = minus −
plus of round `r`: `mean` is the mean of the `d_r`, `s²` their sample variance, and the
squared half-width of a 95% interval is `W = t²·s²/M`, all in tasks. In points the loss is
`100·mean/n`.

- `below_2` is true when the interval lies below 2 points: `2n/100 − mean > 0` and
  `W < (2n/100 − mean)²`.
- `above_5` is true when it lies above 5 points: `mean − 5n/100 > 0` and
  `W < (mean − 5n/100)²`.
- A verdict is **against the reference** when it is BLOCK and `below_2` holds, or PASS and
  `above_5` holds. This is a comparison with an estimate made from the same rounds the
  campaigns use, which favours agreement. It is not an error count. When the reference
  interval reaches into the range from 2 to 5 points, nothing is counted for that
  comparison. Tables head this column "against the all-rounds estimate".

## What is written down

Both programs take `--data DIR` and `--out DIR` and write nine files into the output
folder. Every file is UTF-8 with one JSON object per line, keys sorted, no spaces (Python's
`json.dumps(x, sort_keys=True, separators=(",", ":"))`, default `ensure_ascii`), each line
ended by one line feed. Booleans are JSON booleans. A `met` that was not judged is `null`.
Verdicts are
the strings `BLOCK`, `PASS`, `INCONCLUSIVE`; three verdict counts are an object with those
three keys. Classes are `A`, `B`, `C`. A count "per gate" is an object keyed by gate name
with all nine gates.

1. **`rounds.jsonl`**: one line per cell. `cell`, `n`, `M`, `evaluated`, `complete` (the
   labels of the complete rounds), `left_out` (a list of `{"round", "reason"}` in label
   order, over all 48 labels, where `round` is the label), `first_half` and `second_half`
   (two integers: how many complete rounds each half has).
2. **`runs.jsonl`**: one line per configuration, cell by cell, for all four cells, over the
   cell's complete rounds. `cell`, `config` (the full id), `passes` and `void` (lists, one
   number per complete round), `at_limit` (the lines at a limit, summed), `cost_microusd`
   (the sum of Python's `round(cost_usd * 10**6)` run by run, on the number as `json.loads`
   gives it), `tenths_of_seconds` (the same with `round(seconds * 10)`). The runner writes
   at most 6 and 1 decimals, so no tie occurs. All three cover the cell's complete rounds
   only.
3. **`campaigns.jsonl`**: one line per campaign, for evaluated cells: cell by cell,
   comparison by comparison, then `k` = 3, 5, 10, then kind, then index. `cell`,
   `comparison`, `k`, `kind`, `index`, `rounds` (the label numbers of its rounds as
   integers, in round order), `lo`, `hi`, `verdict`, `used`, `others` (a string of eight
   letters, one per other gate in the order above: `B`, `P` or `I`).
4. **`counts.jsonl`**: one line per cell, comparison, `k` and kind, in the same order.
   `cell`, `comparison`, `class`, `k`, `kind`, `campaigns`, `gates` (per gate, the three
   verdict counts), `width` (the sum of `hi − lo`), `rounds_used` (the sum of `used`), `t`
   (the sum of `max(lo, −hi)`). Classes A and B add `claims_more` and `claims_less`,
   counted with a true loss of 0 for class A and of the planted `L` for class B. Class C
   adds `against_reference` (a count per gate).
5. **`forecast.jsonl`**: one line per cell, comparison and split (`halves`, then
   `odd-even`). `cell`, `comparison`, `class`, `split`, `judged`. When judged also
   `loss_rate` and `gain_rate` (fractions), `forecast` and `observed` (the three verdict
   counts), `error` (a fraction) and `p_numerator` (1 + the count; the denominator is 1 +
   the number of reference studies).
6. **`reference.jsonl`**: one line per class C comparison. `cell`, `comparison`, `minus`,
   `plus`, `void` (totals over the `M` rounds), `loss_points` (the fraction `100·mean/n`),
   `loss_hundredths` (`floor(|loss_points|·100)` with the sign of `loss_points`),
   `half_width_hundredths` (`root100(W·10^4/n²)`), `below_2`, `above_5`.
7. **`drift.jsonl`**: one line per series: for each evaluated cell, D1 for each of its
   configurations in order (`series` is the short name), then D2 (`series` is `same`).
   A series with `E` = 0 keeps its line and is only left out of the statistic. `test`
   (`D1` or `D2`), `cell`, `series`, `s2` and `expected` (fractions), `shift_hundredths`,
   `upper_hundredths`, `one_point_not_excluded`.
8. **`shuffles.jsonl`**: one line per version. `version`, `d1` and `d2` (the two statistics
   as fractions; `0/1` when no series of that test has `E > 0`), `t` (an object keyed by
   cell name: the V2 sum of each evaluated cell).
9. **`summary.jsonl`**, in this order. The `criterion` strings are `scale`, `V1`,
   `V1-blocks`, `V3`, `V2`, `D1`, `D2`, `V2-cell`, `U1`, `U1-odd-even`, `headline`.
   - `{"criterion":"scale"}` with `versions` (199), `reference_studies` (199),
     `forecast_campaigns` (1000) and `evaluated` (the names of the evaluated cells).
   - V1: for `n` = 96, then 500: `criterion`, `n`, `comparison` (`same`), `claims_more`,
     `claims_less`, `draws`, `met`. With no evaluated cell of that size, or for V3 with no
     such comparison in any of them: only `criterion`, `n`, `comparison` and `met` (null).
   - V1-blocks: `criterion`, `blocks`, `bar`, `claims_more`, `claims_less`, `met`; or,
     when no cell is evaluated, only `criterion` and `met` (null).
   - V3: as V1, for `n` = 96 then 500 and inside each `planted-2`, `planted-5`,
     `planted-10`.
   - V2, for `n` = 96, then 500: `criterion`, `n`, `statistic` (an integer),
     `p_numerator`, `p_denominator` (1 + the number of versions), `flag`
     (`40·p_numerator ≤ p_denominator`). With no evaluated cell of that size: only
     `criterion`, `n` and `flag` (null).
   - D1, then D2: `criterion`, `statistic` (a fraction), `p_numerator`, `p_denominator`,
     `flag` (`20·p_numerator ≤ p_denominator`); or only `criterion` and `flag` (null).
   - `V2-cell`, one line per evaluated cell: `criterion`, `cell`, `statistic`,
     `p_numerator`, `p_denominator`.
   - `U1`, then `U1-odd-even`: `criterion`, `comparisons` (the number judged),
     `p_at_most_1_in_100` (how many have `100·p_numerator ≤` the denominator), `met`
     (`p_at_most_1_in_100 < 3`; null when none was judged).
   - `{"criterion":"headline","sentence":…}`, built as the next paragraph says.

**The headline sentence.** Its `sentence` is the string `not judged` (not null) unless
both V1 lines were judged. Otherwise it
starts with one of these, where the second names the sizes whose V1 line is not met
("96 tasks", "500 tasks" or "96 and at 500 tasks"):

> On fresh reruns of hosted models, wrong statements about an unchanged agent stayed within
> the 2.5% bound at 96 and at 500 tasks.

> On fresh reruns of hosted models, wrong statements about an unchanged agent exceeded the
> 2.5% bound at SIZES.

Then each of these sentences is added after one space, in this order, when its condition
holds. A line that was not judged adds nothing:

| Condition | Sentence added |
|---|---|
| V1-blocks is not met | Separate blocks of rounds held more wrong statements than the bound allows. |
| V2 is flagged at either size, or D2 is flagged | Two identical runs differed from round to round by more than independent tasks would give. |
| D1 is flagged | Run totals varied more than independent tasks would give. |
| U1 is not met | Forecasts of the verdict shares did not hold on the later rounds. |

V3 is reported beside the headline and is not part of it. Its lines use the same two base
runs as V1, and with twelve counts at least one is above 2.5% in about 6% of collections
even when tasks are independent.

Both programs also accept `--test-scale`, which runs 9 versions, 9 reference studies and
forecasts of 100 campaigns. It exists for tests on made-up records. The registered count
does not use it, and the `scale` line shows which was run.

## How the result is reported

- The count is run on a clean checkout of the commit of the last round's push, which the
  result page names. `--data` is `gate-2/data` of that checkout.
- The headline sentence is the one in `summary.jsonl`, followed by the numbers of V1 and
  V3. The same paragraph gives V2, D1 and D2 with their `p`, and says that the sentence
  speaks of this collection: two providers, four models, one span of about 16 hours.
- After the headline, the class A counts of every cell are given. A cell with more than 5
  of its 200 draws on one side is named in a sentence of its own: "In the cell NAME, X of
  200 draws claimed more and Y claimed less." Pooling by size can hide one such cell.
- V1-blocks, V2, D1, D2, the sizes of the shift, U1 and U1 by odd and even rounds are each
  reported in one sentence with their numbers, whatever they are. `gate-2/report.py`
  writes these sentences from fixed wording. Part 1 promised every criterion as met, not
  met or not judged. For V2, D1 and D2, "flagged" is "not met".
- The U1 sentence gives, beside the number of comparisons with `p ≤ 0.01`, the median and
  the largest error over the judged comparisons, and the largest error among those with
  `p ≤ 0.01`. The median of an even number of errors is the mean of the two middle ones.
- Shares that are set against the 2.5% bound are printed with two decimals.
- If a fault is found in a program after the freeze, it is corrected in both programs, and
  the result of the frozen programs is shown beside the corrected one.
- Tables from `counts.jsonl` show, for classes A, B and C at `k` = 3, 5 and 10, what the
  rule and each other gate decided. For class B a BLOCK of `planted-2` is counted as wrong
  for every gate, and a PASS of `planted-5` or `planted-10`; the tables give that share in
  a column "wrong". In Gate-1 three gates blocked
  more planted 5-point losses than the rule's 79.75%: `tost` 92.00%, `run_t` 83.63% and
  `tost_bonf` 83.46%. The same comparison is shown here.
- The share of `planted-5` draws the rule blocks at 500 tasks and `k` = 5, pooled over
  `an-tool` and `oa-tool`, is reported beside Gate-1's 79.75% and its bar of 80.6%. It is
  not a criterion here.
- The tables are plain arithmetic on the nine files, made by `gate-2/report.py`. That
  program is listed with the frozen files, and no second program checks it.
- Both output folders are pushed with the result, with the row files they were made from.
- Any number on the result page that these files do not hold is marked as not registered.

## Differences from the plan the maintainer approved

The approved plan listed six hypotheses. This page keeps them and changes these details.

| Approved plan | This page | Why |
|---|---|---|
| V-a: 3 or more wrong among 16 blocks | V1-blocks: the bar is computed from the number of blocks; 4 for 24 to 41 blocks | There are 48 rounds, not 24, so about 36 blocks |
| V-b: wrong statements over 200 draws against 199 shuffled copies, per suite | V2: the sum of `max(lo, −hi)` in place of the count of wrong statements, pooled by size, per cell as description | Wrong statements are expected to be rare or absent, and a count of zeros cannot be ranked against shuffles |
| (not in the plan) | V1: the share of wrong statements over draws against the 2.5% bound | The direct reading of the proof's promise |
| V-c: bands set by simulation, 2-point and 5-point losses built from the large change | V3: the proof's 2.5% bound; losses of 2, 5 and 10 points planted on the identical pair | A planted loss on identical runs has a known size. A loss built from a real change does not |
| D: estimated shift with a 90% upper bound, reported as "not excluded" above 1 point | D1, D2 and the size of the shift, the same | — |
| U-a: forecast from rounds 1–12 against rounds 13–24, bar from simulated studies | U1: first half against second half, bar from 199 simulated studies per comparison; a second split by odd and even rounds | A reviewer noted that the halves confound the forecast with the hour |
| U-b: descriptive comparison with simpler gates | The tables of `counts.jsonl` | — |
| V-c's bands set by simulation | Dropped. The section "What the criteria can and cannot see" gives simulated operating numbers instead | A band per count would need a model of how runs shift, which is what the study measures |
| V-b per suite | V2 is judged per size at `p ≤ 0.025`; per cell it is descriptive | Summing 96-task and 500-task cells halves the power for a small shift |
| The six hypotheses each stand alone | The headline sentence rests on V1; V1-blocks, V2, D1, D2 and U1 add fixed sentences to it; V3 is reported beside it | One sentence must not hide a failed check |
| U-a's bar was not fixed in the plan | Fewer than three comparisons with `p ≤ 0.01` | With two, about 1 collection in 10 failed in simulation with no shift at all |

## Not claimed

- Everything under "Not claimed" in part 1.
- Class C has no known truth. Its tables show what each gate did, not which gate was right.
- A planted loss flips passes at random. A real regression concentrates on some tasks.
- V3 uses the same two runs as V1 and random flips. It tests the rule's arithmetic at a
  loss that is not zero. It is not a second set of runs.
- Draws share rounds. The shares in V1 and V3 are estimates from one collection of at most
  48 rounds, and their own uncertainty is not computed.
- The 2% rule for void tasks, the 30-round minimum and the 10-round minimum per half were
  chosen without data.
- U1 checks the planning model this page states. The planner being added to ARCI uses the
  same model, but its code is not what is run here.

## What was known when this page was written

**About the study rounds.** When this page was pushed the collection was running, and
9 of its 48 rounds were finished. The orchestrator had read, for those rounds, the
runner's log and `state.json`: start and end times, return codes, the number of void task
runs of each run (0 in every run so far), cost, and that each round was pushed. Nothing
else. No row file and no raw log of a study round was opened, by the orchestrator or by any
agent, and no program other than the runner read one. The row files of the second, third
and fourth pilot were not opened either.

**About outcomes.** What part 1 lists under "What the orchestrator knows": the outcomes of
the first pilot round, which is not part of any count. In it two identical runs disagreed
on 7 and 4 of 96 tasks and on 8 and 26 of 500 tasks. The made-up records of the tests take
their level of disagreement from those numbers.

**How the page was made.**

1. The orchestrator wrote a draft of this page and `gate-2/analyze.py`, and tested the
   program on made-up records (`gate-2/tests/make_fake.py`).
2. A second agent wrote `gate-2/b/recount.py` from the draft alone. It was not allowed to
   open the first program, its tests or its outputs. It listed 19 places where the draft
   was unclear. On the first comparison the two programs wrote the same nine files, byte
   for byte, on four made-up sets. On a fifth, damaged by hand, the first program stopped
   on an empty line.
3. Two reviewers read the draft against the program and against the proof. They found
   seven wrong chi-square constants, tests that three planted faults passed, a count of
   wrong statements that was more lenient than the proof's, and a headline rule that could
   hide failed checks. All four were changed, and the reviews led to these changes of
   criteria: a limit equal to the true loss counts as wrong; the headline rests on V1 and
   names every failed check; V2 is judged by size; the U1 bar is three. All were decided
   before any outcome was known. The first two make the study harder to pass. The U1 bar
   makes it easier, for the reason given under U1.
4. While the page was being revised, a third agent, which could read both programs,
   compared them and changed `recount.py` in six places to follow the revised page: the
   `unreadable` check, the cap of 1.0 in the generator, the stop on a bad `state.json`,
   the denominator rule, how a file's text is read, and the two inequalities of a wrong
   statement. For these six places the second program is not independent of the first.
5. A fourth agent, again without sight of the first program, brought `recount.py` in line
   with the page as it then stood: V2 by size, the headline sentence, the U1 bar and the
   constants. It listed 12 more unclear places. Eight were settled in the text at once.
6. A reviewer ran both programs on eleven made-up sets and on 17 small damaged ones, and
   read the page against both. It found one difference: the page had come to require
   `cost_usd` and `seconds` from 0 to 1,000,000, and `recount.py` still accepted any finite
   number. It also listed 17 places of wording, among them the four unclear places still
   open. All were written into the page; none changed a count on the sets.
7. A fifth agent, without sight of the first program, made that one change to `recount.py`
   from the page, and confirmed the other points from the page text.
8. Then the two programs wrote the same nine files, byte for byte, on 22 made-up
   sets at test scale and on one at full scale. On seven more sets, each with a damaged
   `state.json`, both stopped and wrote nothing.
9. The tests of the first program now fail on each of the three planted faults.

**What is not checked twice.** `gate-2/report.py`, the simulations in `gate-2/sim/`, and
this page's own statements about them. A wrong constant on this page would be copied by
both programs; the tables of `T`, `t` and `q` were recomputed once more with 40-digit
arithmetic before the freeze.

## Frozen files

`gate-2/HASHES-part-2.sha256` lists the SHA-256 of this page, `gate-2/analyze.py`,
`gate-2/b/recount.py`, `gate-2/report.py`, the tests in `gate-2/tests/` and the files in
`gate-2/sim/`. `gate-2/RECEIPT.md` records the push
of the commit that holds it. The files of part 1 stay as `gate-2/HASHES.sha256` lists them.
