# Does Bellman beat every fixed ten-round test?

**The observed score clears the calculated ceiling. The selection data alone do not establish the universal win.** This note checks §§1.3, 2.2 and 2.3 of the [independent review](../independent-review-2026-12/REPORT.md). It keeps selection, development diagnostics and plug-in calculations separate. None qualifies a rule for production.

Run `python -B -m research.audit.challenge` from the checkout with ARCI installed. The [script](challenge.py) prints the input digests and evidence tables as JSON. It checks snapshots after CRLF normalization and removal of trailing whitespace, verifies the selection arithmetic, solves sixteen independent-arm examples with rational numbers and computes the counterexamples below. It reads existing simulation counts without generating draws or fitting policies. For the full numerical certificate, run `python -B -m bench.low_limits --check bench/low_limits.json` in the pinned numerical validator.

## 1. Selection scores and the unit of replication

The [registered selection](../../bench/v4/evidence/registration.json) used deterministic Bellman with gate 5, labelled `hybrid` in [the results](../../bench/v4/evidence/result.json). The score counts correct decisions over **all** scored campaigns, including wrong, inconclusive and error outcomes in the denominator. Launch means cover all admissions, including the unscored positions of the embedded stream. Raw K10 uses 20 launches throughout.

| Selection panel | Banks × streams each | Scored / admitted | Bellman | Raw K10 | Gap in points | Bellman mean launches |
|---|---:|---:|---:|---:|---:|---:|
| Dedicated mixed | 1 × 800 | 345,600 / 345,600 | 43.32% | 42.33% | +0.99 | 19.37 |
| Single design | 8 × 64 | 221,184 / 221,184 | 42.56% | 42.40% | +0.16 | 19.03 |
| Embedded | 1 × 256 | 6,144 / 60,416 | 40.67% | 41.83% | −1.16 | 16.11 |
| Homogeneous | 24 × 32 | 49,152 / 49,152 | 40.37% | 42.38% | −2.01 | 18.24 |
| Transfer | 1 × 256 | 81,920 / 81,920 | 39.62% | 25.29% | +14.33 | 19.41 |
| Alternating | 1 × 384 | 36,864 / 36,864 | 26.33% | 30.43% | −4.10 | 16.29 |
| Transport | 1 × 320 | 92,160 / 92,160 | 45.59% | 32.66% | +12.93 | 19.68 |
| Stress | 1 × 160 | 69,120 / 69,120 | 24.35% | 20.67% | +3.68 | 17.90 |
| Historical | 1 × 320 | 46,080 / 46,080 | 93.12% | 89.50% | +3.62 | 15.11 |

The [screen](../../bench/v4/SCREEN.md) held **transport** out of development. Coupled **transfer** already appears in the [rehearsal](../../bench/v4/dev/rehearsal-result.json). Transport had a secondary floor of −1 point versus PR #95. Neither the transport advantage over raw K10 nor the dedicated +0.99 against raw K10 was a registered superiority test. Transport does not appear on the [proposed confirmation roster](../../bench/v4/CONFIRMATION.md). All nine panels are simulations. These contrasts cannot isolate the causal effect of coupling or show how real deployments will perform.

Each dedicated stream has 432 campaigns sharing ledger credit. Bellman scored 149,716 correct versus 146,283 for K10, spending 6,695,038 versus 6,912,000 launches. Under independent simulation streams, a single one-sided 95% Hoeffding bound on **800 bounded stream averages** subtracts `sqrt(log(20)/(2 × 800))` from 43.3206%. The lower limit is **38.9936%**, below the fixed-round upper limit of 39.6471%. A point score above **43.9741%** would clear this particular conservative hurdle. This post hoc sensitivity calculation leaves room for sharper inference. It has no selection or multiplicity adjustment. Using 345,600 independent ledger outcomes here would ignore dependence.

## 2. Which oracle and which budget?

The [limit construction](../../bench/LOW_LIMITS.md) gives each oracle the alternative and a single feasible boundary null per setting. It allows private randomness and full observation of the paired labels. Discovery and previous history must have the same distribution under the two laws, with fresh paired observations conditional on that history. The 24 independent-round alternatives have equal weight. D and B each use 100 or 200 tasks, 2- or 3-point margins and losses of 0.50, 0.75 or 1.25 times the margin. At 100 tasks the directional allowance is 1/40. At 200 tasks it is 1/72 for PASS and 1/50 for BLOCK.

| Paired rounds | ARCI launches including discovery | Mean correct upper bound |
|---|---:|---:|
| 9 fixed | 19 | 37.0132% |
| 10 fixed | 21 | 39.6471% |
| 20 fixed | 41 | 58.1432% |
| Up to 20, mean at most 9.5 | Mean at most 20 | 53.0064% |

One paired round evaluates both arms on the full suite. Ten paired rounds cost 20 arm launches and ARCI charges one extra discovery launch. Raw K10 omits discovery. Averaging the [fixed endpoints](../../bench/low_limits.json) and rounding outward recovers the first three upper bounds. The adaptive bound adds `0.01708379 × 9.5` to the mean of the stopping terms after converting them from millionths. Those terms alone are not individual upper bounds. The ratio 43.3206 / 53.0064 is about 82%. The oracle need not be attainable.

Across 1,002,496 admissions the records show 18,712,496 Bellman launches. The reported maximum single charge is 41, maximum excess over 20 per campaign is 0 on empty-start prefixes and 60 on arbitrary consecutive windows. These checks reconcile aggregate accounts. They do not independently replay each debit. The pathwise ledger assumes a trusted serialized stream with persistent state and no rollback. The 9.5 mean follows on empty-start prefixes. A window beginning with credit can average up to `9.5 + 30/K` paired rounds over K campaigns. A subset can borrow other settings' savings. Apply the 53.0064% bound only with its composition and mean-round assumptions.

### Independent-arm check

The [review's sixteen checks](../independent-review-2026-12/results/ceiling_check.txt) cover **eight D PASS settings at two horizons**. With independent arms under both hypotheses the baseline cancels. For m margin points and q quarters, count candidate failures among `4 × tasks × rounds / 5` active trials. Failure probabilities are `31/10000 + m/80` at the boundary and `31/10000 + m × q/320` at the alternative. The exact lower-tail binomial test spends residual size by randomizing at the crossing. This randomization belongs only to the oracle.

The exact calculation reproduces every four-decimal row. Every recorded certificate upper endpoint falls below the corresponding independent-arm power. Relative differences `1 − upper / power` range from **0.003% to 7.675%**, wider than the review's 3–8% range. A larger class of nulls can only reduce the optimum under **all** constraints. Two individual feasible witnesses need not be ordered. Agreement here checks consistency for D on the PASS side. It cannot establish the B, BLOCK or adaptive certificates.

## 3. How much error does K10 spend?

Each row combines eight equal-weight settings, 14,400 selection exposures per setting. The final column is a **separate development diagnostic**, with a different critical value fitted for each law.

| Loss / margin | Bellman selection | Raw K10 selection | Bellman launches | Fixed 10 oracle upper | Fitted K10 dev |
|---|---:|---:|---:|---:|---:|
| 0.50 | 79.99% | 78.08% | 20.22 | 73.8817% | 72.18% |
| 0.75 | 27.89% | 30.09% | 20.70 | 22.6488% | 22.10% |
| 1.25 | 22.08% | 18.81% | 17.19 | 22.4107% | 22.18% |

- In all 16 PASS settings the raw K10 selection rate exceeds the respective oracle upper endpoint, by **0.83–13.79 points**. Independently, in the [development table](../../bench/v4/k10-dev.json) all 16 simultaneous lower limits for raw alternative power also exceed these bounds. The smallest separation is 0.1774 points.
- On the corresponding tilted boundary laws the raw false-PASS point estimates run **1.14–2.4876 times** the applicable allowance. Simultaneous lower limits exceed the allowance in **15 of 16**. For the eight BLOCK settings the corresponding raw false-BLOCK point ratios run 0.546–0.925.
- [Development calibration](../../bench/v4/k10.py) separates calibration, error validation and alternative evaluation, each with 20,000 draws per setting. Simultaneous 95% Clopper–Pearson bounds condition on calibration. Across all 24 witnesses the **fitted** validation point estimates exceed their targets in 11 PASS and 12 BLOCK cases. Sampling noise can cause point misses. A fitted value offers no composite or repeated-look guarantee. The selection column called `matched` is a different comparator.

The excess errors rule out treating raw K10 as equally constrained. The numbers do not identify how much of the observed difference comes from error spending alone. In particular, 0.75× still trails raw K10 by 2.20 points despite higher mean spend there. At 1.25× the apparent advantage over raw K10 nearly disappears against the fitted sensitivity comparator, which uses more launches.

## 4. Power, coupling and the fixed-look comparator

The [lever study](../independent-review-2026-12/experiments/oc_levers.py) uses observed success counts divided by five as plug-in task probabilities. Each group contains nine chosen laws. The exact kernel assumes independent cells with repeated identical laws across rounds. Each entry below gives mean probability of the correct direction and mean **task pairs**, a different unit from full-suite launches. The one-look z columns use 20,000 simulated draws per law. The [archived rows](../independent-review-2026-12/results/oc_levers.json) include two ten-point, ten-round groups omitted from the review table.

| Scenario, margin, rounds | Default | Coupled | Eight stakes | Fixed z |
|---|---:|---:|---:|---:|
| Unchanged, 10 pt, 5 | .992 / 179 | 1 / 89 | .979 / 202 | 1.000 / 445 |
| Unchanged, 10 pt, 10 | 1.000 / 180 | 1 / 89 | 1.000 / 205 | 1.000 / 890 |
| Unchanged, 5 pt, 5 | .595 / 353 | 1 / 178 | .446 / 377 | .851 / 445 |
| Unchanged, 5 pt, 10 | .895 / 467 | 1 / 178 | .818 / 549 | .979 / 890 |
| Regression, 10 pt, 5 | .689 / 307 | .760 / 289 | .599 / 339 | .959 / 445 |
| Regression, 10 pt, 10 | .838 / 412 | .873 / 371 | .804 / 471 | .994 / 890 |
| Regression, 5 pt, 5 | .205 / 422 | .267 / 415 | .104 / 435 | .744 / 445 |
| Regression, 5 pt, 10 | .509 / 718 | .604 / 676 | .382 / 786 | .906 / 890 |

The exact columns are aggregates of the archived outputs, with one pair recomputed from source below. The z comparison changes the decision rule, realized spend and error rate together. The ratio .744 / .205 does not estimate the price of anytime validity.

**Three limits on generalization**

1. Maximal coupling minimizes disagreement. It can reduce BLOCK power. Reconstructing the archived Ante Gemini-3.1-Pro-Preview to clnkr GPT-5.5 comparison from the public trials at five points and five rounds gives **0.009742** independent versus **0.007602** coupled. The higher nine-law mean coexists with this reversal.
2. The eight-stake grid loses on mean power in every group before rounding. Yet with ten deterministic losses per round, ten-point margin and a nine-round plan, both plans certainly BLOCK. The wider grid takes **10 pairs** and the default takes **20**. This counterexample concerns stopping cost.
3. The [fixed-z boundary simulation](../independent-review-2026-12/results/fixed_z_boundary.json) averages **2.7398%** false PASS with a **3.5875%** maximum over 36 laws, 40,000 draws per law. Even at a single look the error can be larger. Consider 89 tasks with four sure losses, 84 ties and one independent Bernoulli loss of probability 0.45 each round. Expected loss is exactly 5%. In five rounds the z rule passes only when the variable task records zero losses. With one loss, the estimated total plus 1.96 standard errors is already `4 + 0.2 + 1.96 × 0.2 = 4.592`, above 4.45. Enumerating all six counts gives false PASS **(11/20)⁵ = 5.03284%** against a 2.5% target.

These checks support keeping the existing validity contract and testing any improvement on fresh, independently witnessed data. They provide no authorization for a live trial.
