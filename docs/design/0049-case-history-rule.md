# 0049: check-change rule with case history: smaller losses with at most 40 rounds

Record by the orchestrator, 2026-12-27. It extends 0019 (`arci check-change`) and 0025 (rule v2) in the
way 0030 did. The maintainer asked for it on 2026-12-27, after the study of 21 real changes. The rule is
**experimental and opt-in**. It is never the default under this record.

## Why

The study of 21 real changes ([results](../../bench/decafclaw_history/README.md#the-results)) found no
wrong verdict, but the standard rule stopped only 6 of 12 switches that lost 5 points or more. A loss of
6 to 7 points against a margin of 5 was hardly ever seen within 20 rounds.

Two things hold the rule back:

1. **It treats fixed differences between cases as noise.** In the study, 73% of the cases never changed
   in 30 launches of both versions. A few cases always lost or always won. The standard rule has to
   assume that such a pattern could be chance, in every round again.
2. **Twenty rounds are too few for a small loss.** That limit was ours, not one of the rule.

Replays on the answers of the study: 51 comparisons with 12 to 83 cases, each also with the two versions
swapped, and 2,000 replays each. The margin was set 2, 3 or 4 points above or below the real loss, and
only margins from 1 to 30 points count. The table shows how often the right verdict came out, and in
brackets the launches on average:

| Rule | 2 points away | 3 points | 4 points |
|---|---:|---:|---:|
| standard, 20 rounds | 25% (37) | 53% (31) | 77% (26) |
| standard, 40 rounds | 47% (63) | 82% (44) | 96% (30) |
| case history, 20 rounds | 35% (36) | 66% (30) | 85% (24) |
| case history, 40 rounds | 67% (55) | 91% (37) | 99% (26) |

Most of these settings have PASS as the right verdict. Where BLOCK was right (13 to 18 settings for each
distance), 40 rounds gave it in 58%, 89% and 98% with case history and in 25%, 73% and 96% with the
standard rule.

With the margin at exactly the real loss, both verdicts are wrong. That could be tested in 34 of the 102
directions. With 40 rounds, each verdict came out in 0.4% of the replays on average with the standard
rule and in 0.7% (PASS) or 0.8% (BLOCK) with case history. The limit is 2.5%. Two of the 34 were above
it with case history. The highest value of all was 4.0% with the standard rule and 4.3% with case
history, in two different comparisons. In the one with 4.3%, the cases go up and down together a little,
and the standard rule had 3.7%.

These numbers come from the answers on which the idea was found. Three programs, written separately,
gave the same table within about one point. None of them is in the repository yet. One comes with the
check on fresh answers, which has to happen before any release that recommends the rule.

## Compatibility

- The rule is selected only by `--rule case-history`. Without it, every command writes the same files
  and the same bytes as before.
- It has its own format (`arci-change/9`), its own decision record (`arci-change-decision/9`), its own
  history and predecessor checks, in the new modules `src/arci/change_case_history.py` and
  `src/arci/case_history_replay.py`. `src/arci/outcomes.py` does not change, because the registered
  low-disagreement study pins it byte for byte. The numbers 4 to 8 are taken by the research rules.
  `check-change`, `arci verdict` and `arci change-report` choose by the rule's schema string.
- The report schema is `arci-change-report/10`, and `arci-change-report/11` for a continued campaign.
- No frozen file changes. [The statistical contract](../STATISTICS_CASE_HISTORY.md) and this record are
  new and get pinned only at a release. This record sets no version and authorizes no release.
- An older ARCI refuses an `arci-change/9` rule with exit 3.

## Decision

### Command and rule file

```text
arci check-change ... --rule case-history [--margin R] [--max-rounds K]
```

- `--margin R` as with the standard rule, default `1/10`.
- `--max-rounds K` from 1 to 40, default 40. `N * K` is at most 100000.
- `arci-change/9` holds: `schema_version`, `suite_id`, `tasks`, `alpha` (`"1/20"`), `margin`, `stakes`
  (`["1/4", "1/2"]`), `smallest_factor` (`"1/2"`), `max_rounds`, `max_errored_pairs` (`ceil(N K / 100)`,
  other values are refused), `score`, `pass_at_least`, `cluster` (`"none"`) and `fixed_before_runs:
  true`. Unknown fields are refused.

### The rule

[The statistical contract](../STATISTICS_CASE_HISTORY.md) is the definition: the centre, the two
wealths, the lowered stake, errored pairs, the order of the verdicts and the whole-number arithmetic.
Whole numbers or fractions decide, never floating point.

### Plan check

If no case ever differs, all centres are 0. The same holds if every pair is a loss, or every pair a
gain. So the earliest BLOCK round, the earliest PASS round, the PASS round with only ties and the
refusal of a plan that cannot reach PASS with only ties are the same as with the standard rule for the
same `N`, `K` and margin, and use the same functions. The plan prints them, and names the rule as
experimental.

### Refusals (exit 3, before any launch, also before discovery)

1. `--rule case-history` with `--floor`, `--critical`, `--critical-margin`, `--cluster round`,
   `--block-above`, `--pass-below`, `--example`, `--same` or a shared launch ledger. The message names
   every one of them that was given.
2. `--max-rounds` below 1 or above 40.
3. A margin that the standard rule refuses.

After discovery: `N * K` above 100000, and the plan check above.

Allowed, with their usual meaning: `--plan-only`, `--provenance`, the budgets, `--pause-after` and
`--resume`, `--against` with its options, `--judge-check`, `--format`, `--timeout-seconds` and
`--out-dir`.

### Output and records

- Each look holds the round, the errored pairs, for each side the wealth (six digits) and whether it has
  crossed 40 so far, and the verdict. The decision holds the counts for each case, as with the other
  rules.
- `plan.json` has `rule: "case-history"`, `margin` and `stakes`, and `arci change-report` checks each
  against the rule.
- `arci verdict` replays a rule file of this format to the same decision, apart from the seal and the
  paths. `arci change-report` shows the wealths of each round.
- A campaign that was paused and continued gives the same rounds, wealths and verdict as one that was
  not. `S_i` is always rebuilt from the saved results, never stored.
- The next steps after INCONCLUSIVE never suggest more than 40 rounds.
- The warning about crashed runs prints only its counts, because a changed grade also changes later
  centres.
- `arci plan change --pilot` refuses a campaign of this format.
- The GitHub Action passes `rule: case-history` through.

## Acceptance items

1. Without `--rule case-history`, every file and every line of output stays the same. The existing
   golden files and tests pass. Only tests that pin the list of allowed `--rule` values may change.
2. The whole-number form equals the formula of the contract in exact fractions, and equals the standard
   rule when all `S_i` are equal.
3. Every factor is at least 1/2, for each value of `d`.
4. The exact expected value of the product of one round is at most 1 whenever the mean loss is on the
   wrong side, for random laws and random pasts.
5. Simulated campaigns with independent cases and a loss of exactly the margin (at least 4,000 for each
   setting, fixed seeds, unequal cases): each wrong verdict in at most 2.5% plus three standard errors.
6. An independent program, written from the contract alone, gives the same wealths and verdicts.
7. An errored pair never raises a wealth of its round. Order: ERROR, BLOCK, PASS.
8. Replay, predecessor checks, the report and a paused campaign work as above. A changed rule, digest,
   result or history is refused.
9. Every refusal exits with 3 and names the options.

If item 4 or 5 fails, the rule is not released.

## Not in this record

- **Leaving out settled cases.** In replays it saves about a quarter of the calls, but it needs random
  draws, a way to tell the command which cases to run, and a change to the command of each user. It gets
  a record of its own.
- A default, a floor, critical cases or round clustering with this rule.
- Projection in `arci plan change`.
- A test for cases that fail together. The contract says what happens then.
- A version number, a release or any change to `FROZEN.sha256`.
