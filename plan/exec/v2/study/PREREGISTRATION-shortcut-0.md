# Registration, count Shortcut-0: two simple pass-rate rules next to ARCI's verdicts on the same records

Registered on 1 December 2026, before the count's code is run on any real record. This is a
count on records that are published or being collected under Live-2's registration; it runs
nothing new. Pushed before the count; the remote head and UTC time go in
`shortcut-0/push-receipts.txt`.

## Question

We count two specified pass-rate rules on the same paired records that ARCI judged. One
round runs the entire task list once per version. A rule looks at w rounds of each version
and reports the signed gap in pass rate on pairs where both sides returned an outcome. The
labels below describe scores; team decisions were not observed. The question is how often
these rules show a gap of 10 points or more where nothing was changed, and how their
readings sit next to ARCI's verdicts.

## What is already known (disclosed)

- **Size-0.** Same-0 already published these exact Size-0 windows: at one round, 30 of 135
  were down and 34 of 135 up by at least ten points; at three rounds, 3 of 41 down and 4 of
  41 up. Its headline (3 of 14) used the first three rounds of each run. The Size-0 part of
  this count is a retrospective recount of those numbers.
- **Live-1.** Every campaign's round totals are published, including G-CONTROL's 15 · 15 in
  all six rounds. The Live-1 part is also a retrospective recount.
- **Live-2, seen before this push:** G-PLANTED's verdict and round totals (BLOCK at round 10,
  15 · 12 in every round) and Q9-FLOOR's exit status (BLOCK). All fifteen Live-2 campaigns
  had finished by this push (the driver ended before 12:22 UTC). G-MIXED-CRIT's outcome,
  Q9-FLOOR's round totals and every Q4-NULL outcome had not been looked at: only the count of
  finished campaigns and the driver's exit code were read. One more line was seen by
  accident: recount B's blind grader reported its totals pooled over all fifteen campaigns,
  discovery included (4,784 receipts: 1,990 pass, 2,793 fail, 1 error). No count by
  campaign, round or side was seen. Checking the decision files' field names showed
  Q9-FLOOR's last round number (5), not its round totals.
- The Q4-NULL windows are therefore the one part of this count whose outcomes existed but
  had not been seen when it was registered. This is weaker than registering before the runs,
  and is stated as such.

## Records (fixed now)

The 33 campaigns of Live-2's dependence roster, in its order (`live-2/analysis/roster.json`,
pinned in `PREREGISTRATION-live-2.md`): Live-1's four campaigns, Live-2's fifteen, Size-0's
fourteen identical-copy runs. Rows, pairing, discovery exclusion, roster order, dispositions
and the readers are those of `live-2/analysis/depcount.py`. A campaign Live-2 records as void
or unstarted is listed and left out. ERROR and interrupted campaigns contribute their complete
evaluated rounds and are reported separately. Note-0 and the older suite studies are not
included (different record formats).

**Conditions, fixed now:**
- **Identical configuration on both sides:** Live-1 G-CONTROL, Live-2 Q9-FLOOR and
  Q4-NULL-01 … 12, the 14 Size-0 runs.
- **Built-in change:** Live-2 G-PLANTED removes the working note on three tasks. Its
  population loss is unknown.
- **Other changes:** Live-1 G-SUBTLE, G-MIXED and the Claude campaign, Live-2 G-MIXED-CRIT.

## The two rules (fixed now)

For w = 1 and w = 3, split a campaign's evaluated rounds into consecutive, non-overlapping
windows of w rounds starting at round 1; a trailing window shorter than w is dropped. In a
window, each side's pass rate is its passes divided by the window's pairs in which neither
side errored; the counts of retained and excluded pairs are kept. The gap is g = new rate −
old rate.

- **Ten-point rule:** "drop" if g ≤ −1/10, "rise" if g ≥ +1/10, otherwise "within ten points".
- **Any-drop rule:** "observed drop" if g < 0, otherwise "no observed drop".

A window with no retained pair is reported and left out.

## What is reported

1. **First window.** For the run-once and run-three-times question: for each campaign and w,
   the reading of its first complete window, with the campaigns that never reached one
   listed.
2. **All windows,** separately by campaign, study, task set and condition: counts of drop,
   rise and within ten points, and of observed drop; drops and rises are never merged. Any
   pooled share is labelled as weighting campaigns by the rounds they reached, which ARCI's
   stopping made depend on the outcomes.
3. **Next to ARCI.** A cross-tabulation of window readings with each campaign's disposition
   (verdict, rounds used, and the deciding component: main, floor or critical). ARCI uses
   paired evidence accumulated up to its stop and can stay INCONCLUSIVE, so a window and a
   verdict answer different questions. On identical copies, only a BLOCK by the main
   (relative-loss) comparison is a false regression alarm; Q9-FLOOR's floor concerns absolute
   performance, and G-MIXED-CRIT can block on one task. These comparisons cannot establish
   relative accuracy at equal cost.

All counts are exact. No interval is attached to pooled shares (windows from one campaign
are not independent); they are descriptive.

## Expectations (fixed now)

- **Q4-NULL** (the part not yet seen). Under independent X, Y ~ Binomial(n, 1/4), exact
  enumeration gives P(|X − Y| ≥ 2) = 53.829852% at n = 16 (one round, a gap of at least 10
  points) and P(|X − Y| ≥ 5) = 28.798343% at n = 48 (three rounds). Registered ranges for the
  share of eligible Q4-NULL windows reading drop or rise, pooled over the twelve campaigns,
  separately by w: **35% to 65% (w = 1)** and **15% to 40% (w = 3)**. Task differences,
  dependence, errors and stopping can move the observed shares. The ranges are scored only if
  Live-2's E4 is assessable (at least 8 of 12 campaigns with a non-void final verdict); a
  share outside its range is reported as a miss.
- **ARCI on Q4-NULL:** no main-comparison BLOCK (this is Live-2's E4, not a new prediction).
- **G-PLANTED:** a ten-point drop in every eligible window; any exception is reported. (Its
  round totals were seen before this push; this is not a test.)

## Code and publication

`shortcut-0/shortcut.py` and its tests (synthetic data only before this push). File hashes:

| File | SHA-256 |
|---|---|
| `shortcut-0/shortcut.py` | `6128525b8c118c35011dbe5f1765f57e5938163657377372edeaea6e9a242e54` |
| `shortcut-0/tests/test_shortcut.py` | `7086ff680ca422808070aa5ab24abc7a174b3b1c43f3d06a1179aa5e7b4f0356` |
| `live-2/analysis/depcount.py` (reader, pinned by Live-2) | `b8737cfa22dc5c15d3d6d7b15adb2679d089b209ce1dca874f82224ee03b1f6e` |

The count runs once on the Live-1 and Size-0 records after this push (`--only`), and once
on all 33 after Live-2's runs and recounts finish; the second run's output is the result.
Both outputs are published in `RESULT-shortcut-0.md`, whatever they show.

## What this cannot show

The windows are cut from campaigns ARCI stopped when it decided, so long campaigns give
more windows. One laptop, small local models, one task world, plus one hosted plugin
comparison. It shows what these two rules would have read on these records, not how often
teams use them, not team decisions, and not how other models vary.
