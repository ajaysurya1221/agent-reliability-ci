# Forward 3 independent recount

All 7,194 requested comparison values matched. This includes the 36 paired outcomes and both reading-rule classifications. Integers, flags and labels agreed exactly. The 24 real-valued rival cutoffs agreed to nine decimal places. [Comparison by part](comparison.md)

The run used Python 3.14.6 and NumPy 2.5.1 at the registered sizes. Each truth used 100,000 streams for calibration, 20,000 for planning, 200,000 for audit or 20,000 for evaluation, as applicable. The final run took **60.88 seconds** of wall time and used **645.20 MiB** peak resident memory. The SHA-256 of the delivered [recount.json](recount.json) is `dc24f79c3698e30a93737b223d0f2b7da8a7d41b0b49aa5eaf8c532ddaa3d188`.

## Independence and checks

The program reuses the permitted independent Forward 1 recount for the data generator, Tango statistic, tuned rival calibration and paired-moment calculations. It implements the Forward 3 seed families, terminal checks, blind rival, audit level, interval level and reading rule. The initial saved recount reproduced byte for byte before the comparison script inspected the primary JSON's field names and types. After that schema check, the program also saved the planning near-threshold counts, the fixed bars and the number of qualified comparisons. Replays preserved every previously saved value. The final file was saved before the value comparison.

All 1,470 evaluation rows accounted for 20,000 streams, with round sums within the method's cap or size. Separate arithmetic checks verified the exact A2 binomial boundaries at six caps, including 1 and 150. A scalar Fraction calculation checked 144 synthetic stream, cap and variant combinations for verdict and stopping round.

## Scope and ambiguities

The deliverable's reference to the “full Forward 1 procedure” was read as the Forward 1 procedure with the specified Forward 3 changes. For the reading rule, “those rivals” means the same-guess F, P4 and O4 plans that passed the audit. The 738 near-threshold counts cover 18 planning, 90 audit and 630 evaluation entries. Every count was zero, so these registered streams did not exercise the exact-fraction fallback at a near-bar look.

There are no unresolved differences or ambiguities affecting this comparison.
