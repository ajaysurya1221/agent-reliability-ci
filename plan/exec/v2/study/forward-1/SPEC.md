# Forward 1: the same comparison, with ARCI choosing its own size for the same target

Written 2 Dec 2026 and pushed to `v3/forward-0` **before any of the numbers below were computed**.

## Status: exploratory simulation with a rule fixed in advance; one change to Forward 0

[Forward 0](../forward-0/RESULT.md) gave every rival a size planned for 80% right verdicts at two planning
cases, and gave ARCI the rival's size as its cap. ARCI was never sized for that target itself, and it gave
fewer right verdicts in every head-to-head. This page removes that handicap and changes nothing else that
matters: **ARCI plans its own cap by the same rule as the rivals.** It was designed after the Forward 0
result was read, so it runs on new random streams.

## What is the same as Forward 0

Everything in the [Forward 0 spec](../forward-0/SPEC.md) and its
[clarifications](../forward-0/CLARIFICATIONS.md): the setting (12 tasks, margin 1/10, limit 1/40 per
direction), the 70 truths and two task layouts, the block scheme and draw rule, ARCI's released rule, the
Tango statistic and the three rival designs (F, P4, O4), calibration, planning of the rivals, the audit,
the measures, and the decision rule (ARCI wins a head-to-head with at least 10% fewer rounds and at most 2
points fewer right verdicts; loses on the reverse; otherwise a trade-off; overall as before).

## What changes

1. **ARCI's cap.** For each guess s_g in {0.05, 0.2, 0.5}: the smallest cap C in 1..R_max at which, on the
   `plan` streams, ARCI gives the right verdict in at least 80% of streams both at μ = 0 and at μ = −0.20
   (each with s = s_g, layout `same`). If no cap does, C = R_max and the plan is marked. That gives three
   ARCI plans. Each faces the three rival plans made from the same guess: nine head-to-heads.
2. **R_max = 150** for every method (sizes are searched in 1..150; a block is one call
   `integers(0, 100000, size=(10000, 150, 12), dtype=int32)`).
3. **New streams.** The seed string is `forward-1|P|T|j`.
4. **Audit count.** Twelve methods (nine rival plans, three ARCI plans) × ten truths × two directions, so
   the audit bounds use level 0.05/240. The intervals of the decision rule keep level 0.05/36.

## Caveats, fixed now

Those of Forward 0, and: designed after seeing Forward 0; the grid and the rule are the ones Forward 0
used, so a reader should take the two pages together.

## Predictions, written before running (the orchestrator's)

- ARCI's own caps come out at about 1.6 to 2 times the fixed test's sizes.
- With its own cap ARCI's right-verdict rate is within 2 points of each rival's, or above it.
- ARCI's mean rounds rise: near the margin (three of the seven true changes) it now runs to a larger cap
  than the rivals. Against the fixed test the saving falls below 10%: a trade-off.
- Against the four-look tests, at least one qualified plan uses 10% fewer rounds than ARCI with a
  right-verdict rate within 2 points: **ARCI loses that head-to-head, and so loses overall.**

## Files

`forward1.py`, `tests/`, `run.sh` (added after this page; needs Python with numpy), `output/`, then
`recount/` and `RESULT.md`.
