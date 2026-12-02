# Side-by-side 0: ARCI and three rival rules on the campaigns already run

Written 2 Dec 2026 and pushed to `v3/adojo-2` **before any rival rule was run on any campaign's data**.

## Status: exploratory, not a registered study

The campaigns were run and stopped by ARCI. Their ARCI verdicts were known when this page was written,
except AgentDojo-2's B-REAL, which was on about round 3 of 30. So this is a recomputation on data already
seen, and nothing here carries an error guarantee. What is fixed in advance is the list of rival rules,
the list of campaigns, the measures and the caveats below.

## Question

On the same pass/fail pairs, when do rules that test the same allowed loss decide, and do they agree
with ARCI?

## Rival rules (fixed on 25 Nov 2026, before any of these campaigns existed)

The three rivals of benchmark B1 that test a margin, with their code copied line for line into
[rivals_b1.py](rivals_b1.py) (source commit `4618a26`, definitions in B1's registration):

1. **Tango score interval** (`tango_interval`): a fixed-size rule. Two-sided 95% interval for the paired
   difference; PASS if the lower end is above minus the margin, BLOCK if the upper end is below it.
2. **Paired percentile bootstrap** (`bootstrap_interval`, 2,000 resamples): a fixed-size rule, same
   reading of its interval.
3. **Confidence sequence** (`cs_gate`): a sequential rule, checked at the end of every round; it stops at
   its first PASS or BLOCK.

The margin is each campaign's own (`margin` in its `rule.yaml`). Each direction of a 95% interval has
level 1/40, the same as ARCI's alpha 1/20 split over PASS and BLOCK. In B1 (simulated data) Tango and the
bootstrap missed the calibration bar narrowly at the margin, and the confidence sequence almost never
decided; that is quoted with any result here.

## Campaigns (a mechanical rule, no picking)

Every folder under `plan/exec/v2/study` on this branch that holds a `rule.yaml` and `round-NNN` folders
(eleven: Live-1 ×4, Live-3 ×3, AgentDojo-0 ×3, AgentDojo-1 ×1), plus AgentDojo-2's three campaigns
(B-CONTROL and B-BREAK now; B-REAL when it ends; from the study root until their evidence is committed).
Campaigns that sit only on other branches (Live-2) are not included.

## Method

For each campaign, pair the two sides by task inside each round (`baseline.jsonl`, `candidate.jsonl`).
Minus: the old side alone passed. Plus: the new side alone passed. A pair with any outcome other than
pass or fail is errored and left out of every rule. The cumulative counts must equal the ones in ARCI's
own last `decision.json` history, or the script stops with an error.

For every prefix of rounds 1..k, up to the round R where ARCI stopped (no data exists after R):

- ARCI's verdict at k, read from its history.
- Tango's interval and verdict on the pairs of rounds 1..k.
- The bootstrap's interval and verdict on the same pairs, seeded from the SHA-256 of
  `sidebyside-0|<label>|<k>|bootstrap` (all 32 bytes, big-endian), as in B1.
- The confidence sequence, run once over the rounds in order.

## Measures

Per campaign:

1. ARCI: verdict and round R.
2. Confidence sequence: verdict and round, or undecided through R.
3. Tango and bootstrap, each:
   - **same data**: the verdict on rounds 1..R.
   - **first decided round**: the smallest k with a PASS or BLOCK, its verdict, and whether the verdict
     stays the same at every later k up to R.
4. Whether each rival's verdicts match ARCI's where ARCI decided.

Across campaigns of one study (same tasks and margin):

5. **One size for every campaign.** N\* = the largest first-decided round of Tango among the campaigns ARCI
   decided. A fixed plan of N\* rounds for every campaign of the study costs N\* × campaigns; ARCI cost the
   sum of its R. For each campaign, Tango's verdict at round min(N\*, R) is shown, with a mark where
   R < N\* (ARCI had stopped; no data).

Anchor, by arithmetic only:

6. **All-ties floor.** No rule with level 1/40 can PASS on all-tied pairs before n pairs, where n is the
   smallest whole number with (1 − margin)^n ≤ 1/40 (a 10-point loss can hide behind n ties with that
   probability). Shown in pairs and rounds beside ARCI's own "PASS with all ties" round from each
   campaign's `verdict.txt`.

## Caveats, fixed now

- **First decided round is hindsight.** Choosing the size of a fixed test after looking at the data is
  not a valid test. It is the best case for the fixed rule, a floor on its cost, not a procedure.
- **The data stop where ARCI stopped.** ARCI stops when its evidence is strong, so a fixed rule applied
  at round R is biased toward agreeing with ARCI. Rounds after R were never run.
- **A fixed rule needs its size before the run.** Measure 5 gives it the best single size in hindsight.
  A size planned from the pre-run guesses in each registration is not computed here.
- Few campaigns, three suites, small local models and one Claude plugin run.

## Predictions, written before running (the orchestrator's)

- Where almost every pair ties (the identical-copy checks at temperature 0), Tango's first decided round
  is earlier than ARCI's: about round 3 against rounds 5 to 9 on the 12-task AgentDojo suite. This rests
  on hand arithmetic for 36 tied pairs done while designing this page, before any campaign data was used.
- On the planted breaks, the two are within one round of each other.
- The confidence sequence decides in few campaigns or none.
- The bootstrap passes at round 1 wherever the first round is all ties (its interval collapses to a
  point), which is a known weakness of it, not a strength.
- Measure 5: no clear saving for ARCI on AgentDojo; a saving on Live-1 and Live-3 only if their decided
  campaigns need very different sizes.

## Files

`rivals_b1.py` (the copied rules), `sidebyside.py` and `tests/` (added after this page), `output/`
(results: `results.json`, `results.md`).
