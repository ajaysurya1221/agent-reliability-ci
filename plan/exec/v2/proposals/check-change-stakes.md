# Proposal: an opt-in `--stakes` for `check-change` and `plan change`

Design note by the orchestrator, 2 Dec 2026, on branch `v3/stakes-flag` (cut from the 3.5.0 release
candidate). Written and pushed before any code. **Not approved, not scheduled for a release.** The owner
decides whether this ever merges.

## Why

A stake is the share of its evidence the test bets on each pair. The rule file of `arci verdict` already
takes a `stakes` list, and `docs/STATISTICS_SUITE.md` proves the error bound for any allowed set fixed
before the run. `arci check-change` always uses the default, 1/4 and 1/2.

Three exploratory simulations on 2 Dec 2026 (stakes 0, stakes 1 and stakes 1b, on branches `v3/adojo-2`
and `v3/stakes-1`) measured what another set buys and costs on 12 tasks at margin 1/10:

- All-tied pairs pass at round 5 with 1/4, 1/2, 3/4, against round 7 with the default.
- On near ties the mean stopping round falls by about 1.5 rounds.
- On noisy pairs and on a small real loss the same set gives the right answer about 4 points less often.
- No rule tested, fixed or learned, matched the default within 2 points everywhere. The default stays.

So this is a tuning for suites that almost always tie (for example agents run at temperature 0 with one
model server per task run), offered with its cost stated. It is not a speed-up.

## What it does

`arci check-change ... --stakes 1/4,1/2,3/4` and `arci plan change ... --stakes 1/4,1/2,3/4`.

- One to eight fractions in lowest terms, strictly between 0 and 1, strictly increasing; the same
  validation the rule loader applies. Anything else is a usage error before any launch.
- Without the option, every printed line and every written file is byte-identical to 3.5.0.
- With it, the stakes go into the rule that `check-change` registers before the first scored launch
  (`rule.yaml`, schema `arci-outcomes/1`, and its digest), into the automatic cap (the all-ties round is
  computed with the chosen stakes) and into the feasibility check. The report prints the stakes when they
  are not the default.
- The option is added to a command's parser only when it is given, so `--help` output is unchanged and
  the recipes are where it is documented. `plan change` already treats its 3.5 options this way;
  `check-change --help` lists its 3.5 options, so hiding `--stakes` there is a choice the owner may want
  reversed (it would change the help text, nothing else). Shortened spellings are refused.
- `plan change --stakes` projects with the chosen stakes and names them in its text and JSON output; the
  default output is unchanged.

## Scope: the older campaign format only

The 3.5 format (`arci-change/2`: round mode, `--floor`, `--critical`, budgets, provenance, the offline
example, the GitHub Action's check-change mode) fixes two stakes in its type and has its own statistical
contract, `docs/STATISTICS_CHANGE.md`. `--stakes` together with any option that selects that format is
refused before discovery, with a message that names the conflict. Extending the 3.5 format would be a
change to the statistics and is not proposed.

## What does not change

- No frozen file. The touched sources are `src/arci/cli.py`, `src/arci/change.py`,
  `src/arci/plan_change.py` and `src/arci/change_report.py` (the verified report names non-default
  stakes); the scoring kernel, the rule schema and the loader already handle any allowed
  stake set, including sealed decisions and replay.
- The proof. A stake set written into the rule before the first scored launch is exactly what the frozen
  document covers. The option cannot be given or changed after registration: the rule's digest binds the
  arm order and every sealed decision. `arci verdict --previous` and `arci change-report` refuse a rule whose
  stakes differ from the registered ones; a plain `arci verdict` computes under whatever rule file it is
  given, so those two commands are the check.
- Record 0023 fixes the planner's default pair. This proposal leaves the default alone and adds an
  explicit opt-in; if it is ever merged, a new design record says so.

## Tests that must exist before review

1. Default parity: with no option, stdout and every campaign file are byte-identical to the current
   branch, for `check-change` and for `plan change` (existing golden tests keep passing unchanged).
2. A three-stake campaign: the registered rule holds the three stakes; an all-tied campaign of 12 tasks
   passes at round 5; the automatic cap follows the chosen stakes; decisions seal and replay.
3. Refusals: malformed lists (not increasing, not in lowest terms, zero, one, nine values); `--stakes` with
   each option that selects the 3.5 format; a replay of a three-stake campaign against a default rule.
4. `plan change --stakes`: projections equal the kernel's for the chosen stakes; text and JSON name them;
   default output unchanged.
5. Documentation: the recipes for `check-change` and `plan change` gain a short section with the measured
   cost, and the stake section of the `arci verdict` recipe points to the option.

## Risks

- A knob invites tuning after the fact. The option exists only at registration, the docs say to choose
  before any result, and the report prints non-default stakes so a reader can see the choice.
- The measured trade-off comes from simulations of independent pairs, not from real agents.
- More surface for little gain: on the 14 real campaigns of the last three days this set would have saved
  13 of 205 rounds in hindsight.

## Decision asked of the owner

Merge after 3.5.0 as part of a later release, keep on the branch, or drop.
