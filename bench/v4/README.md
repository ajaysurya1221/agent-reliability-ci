# Low-disagreement successor · development record

**Bellman with gate 5 passed the prospective selection. Retain released pair-mode v2 until qualification.** The [one-shot scoreboard](SELECTION.md) covers all 18 point checks and all 24 dedicated laws. Read the [independent review request](REVIEW.md) before any powered confirmation. No confirmation enrollment, live permission, production rule or public product claim follows from this screen. [Checklist](../V4_TODO.md) · [Memory](../TUNED_LTM.md) · [Independent protocol](QUALIFICATION.md).

## Selection result

The sealed round 6738372 supplied 1,002,496 fresh campaigns with 18,712,496 launches, 18.6659 on average. No ledger prefix exceeded 20K or consecutive window exceeded 20K + 60. Bellman led #95 on all three primary panels. It led raw K10 by 0.993 points on dedicated and 0.164 on single design. It trailed by 1.156 on embedded, 2.008 on homogeneous and 4.102 on alternating. At 0.75× it gained 1.291 points over #95 and lost 2.199 to raw K10. The two 200-task, two-point raw deficits were 5.403 on D and 5.146 on B. Some subgroup means still exceed 20. These are descriptive screen differences.

The rest of this page reports **earlier development work**. No development draw enters the selection comparison. The separately fitted fixed-look K10 diagnostic is shown beside raw K10 for transparency. Its validation misses preclude claiming equal error control.

## Fresh rehearsal

We fixed the [development plan](dev/rehearsal-plan.json) at cbf0c701 before running index 78004. The [result](dev/rehearsal-result.json) covers 910,336 campaigns. We kept transport out of development. The candidate column in the inherited reporting format is named `hybrid`. Here it means **Bellman with gate 5**. The [PR #96 rejection](../frontier/README.md) remains final.

Each cell shows correct directional decisions as a percentage, followed by average launches. Inconclusive, wrong and error outcomes stay in the denominator. Every ledger starts empty per stream. The embedded score uses only the 6,144 low-disagreement targets across 60,416 admissions. Its launch count covers the whole stream. Raw K10 uses ten fixed pairs per campaign.

| Rehearsal | Bellman | PR #95 | Ledger Apex | Released + ledger | Raw K10 |
|---|---:|---:|---:|---:|---:|
| Dedicated | 43.334 / 19.370 | 42.683 / 19.115 | 37.502 / 18.377 | 24.265 / 19.995 | 42.263 / 20 |
| Single design | 42.645 / 19.039 | 41.554 / 18.766 | 37.484 / 18.374 | 24.911 / 19.989 | 42.353 / 20 |
| Embedded | 39.502 / 16.125 | 37.484 / 16.079 | 37.484 / 16.080 | 24.805 / 19.475 | 41.715 / 20 |
| Homogeneous | 40.143 / 18.269 | 38.354 / 18.153 | 35.522 / 18.021 | 27.006 / 19.476 | 42.124 / 20 |
| Alternating | 26.272 / 16.356 | 24.653 / 16.197 | 24.099 / 16.543 | 15.091 / 19.994 | 30.276 / 20 |
| Transfer | 39.611 / 19.401 | 38.783 / 19.246 | 25.140 / 16.520 | 22.600 / 19.994 | 25.692 / 20 |
| Stress | 24.259 / 17.839 | 24.239 / 17.843 | 24.239 / 17.843 | 7.135 / 19.998 | 20.731 / 20 |
| Historical | 92.793 / 15.123 | 92.845 / 15.132 | 92.845 / 15.132 | 72.567 / 19.544 | 89.214 / 20 |

Bellman spent 16,899,672 launches, averaging 18.564 across all eight panels. Peak single debit was 41. Maximum prefix excess was zero and maximum rolling excess was 60. Subsets can draw on savings earned elsewhere. All 17 applicable point checks passed. The B/200/2 BLOCK guard lost 69 decisions against the 144 allowed. Under a normal approximation at the same stream count, including uncertainty in the development estimate, this predicts a 95.34% chance of clearing that point check. This estimate does not cover the generator holdout or the full confirmation gates.

A second run with four workers instead of five reproduced every tape digest and the entire file byte for byte, SHA-256 `c64d67365a45b90bea300c4d61a39d45456719bbb0386c55775e0783630d53d8`. Numerical reproduction does not establish independent review.

## The difficult cells

The [full 24-cell scoreboard](SCOREBOARD.md) gives each policy’s power and launches. Upper bounds there use the observed budget as a scenario. They do not certify the population mean spend.

Bellman and the first raw K10 column share the rehearsal draws. The last two columns are an independent [K10-only study](k10-dev.json), with 20,000 draws per law per split. Compare those two with one another. All K10 columns cost 20. Fitting critical values on separate tilted boundary samples targets the relevant ARCI directional alpha. Calibration, validation and alternative draws are disjoint.

| Dedicated subset | Bellman % | Launches | Paired raw K10 % | Separate raw K10 % | Separate alpha-fitted K10 % |
|---|---:|---:|---:|---:|---:|
| All | 43.334 | 19.370 | 42.263 | 42.379 | 38.819 |
| 0.50× | 79.936 | 20.179 | 78.066 | 78.169 | 72.177 |
| 0.75× | 27.943 | 20.717 | 29.982 | 29.934 | 22.099 |
| 1.25× | 22.122 | 17.213 | 18.741 | 19.035 | 22.180 |
| D/200/2 at 0.75× | 30.479 | 22.087 | 35.611 | 36.075 | 23.055 |
| B/200/2 at 0.75× | 16.715 | 18.970 | 21.931 | 22.595 | 14.655 |
| B/200/2 at 1.25× | 15.583 | 16.425 | 15.611 | 16.425 | 16.660 |

Raw K10 still leads by 5.13 and 5.22 points on the two 200-task, two-point 0.75× settings. At the D witness its raw and fitted false PASS rates were 3.420% and 1.565%, against a target of 1/72. For B these were 2.725% and 1.325%. Fitted validation point rates exceeded the respective targets in 11 of 24 PASS and 12 of 24 BLOCK rows. The fitted method is a law-specific fixed-look sensitivity analysis. It has no composite or anytime guarantee. Do not label it equally valid or infer that miscalibration explains the entire gap.

## Design and cost

Five controls crossed three history thresholds. Index 78001 was exploratory. Index 78002 used 1,400 dedicated streams, 75 per single design and 384 embedded streams. [Forecasts](dev/assurance-78002.json) use paired stream totals. Among controls clearing the partial forecasts and simultaneous cost checks, Bellman had the highest equally weighted primary mean, 41.971%. The small difference versus 41.951% for the gentler stake change does not establish dominance. The independent predictable-betting implementation scored 28.444%, 28.853% and 28.874% on the same three development panels. Its [receipt](independent-dev.json) records every launch and agrees exactly with raw K10 counts.

- On noisy two-point prefixes, waive the short-deadline retirement surcharge only when the predicted BLOCK contribution exceeds PASS. Recompute the nonterminal BLOCK stake using an explicit continuation fee for 100 and 200 tasks. The fitted table chooses positive predictable stakes. Scalar crossing, both capital accounts, adverse completion, exact event prices, the error split and terminal decisions are unchanged.
- The gate controls local activation using only paid historical votes. The [initial study](cost-dev.json) resolved 964, 1,030 and 1,081 of 1,084 simultaneous mean launch bounds for thresholds 3, 4 and 5. Gate 3 helped embedded power but left 120 cost bounds unresolved. Keep the per-law requirement.
- The [follow-up](cost-followup.json) used a disjoint pilot and fresh focal draws for the three unresolved gate-5 positions. Stress 420 and 421 gave upper limits 19.899 and 19.617. Historical 4 gave 19.827. The combined maximum is 19.999891 on stress 105 at 97.5% family coverage for gate 5. The adaptive stopping design can produce upper limits close to 20. These development bounds cannot replace a fresh simultaneous confirmation with the original allocation.
- The pathwise bound comes from the admission, predebit and settlement rules. It applies to every consecutive window on a single serialized ledger. The statistical means concern the registered positions under their specified random chronologies.
- [Cone and lottery comparisons](CONE.md) are one-direction working-law oracles. At index 78003 the small [paired ablation](dev/overlay-78003.json) gave 1,476 correct of 3,456 for the gentle gate-3 control, 1,482 with RESERVE, 1,471 with deterministic LP and 1,480 with both. Neither overlay nor randomized verdicts entered the rehearsal.

## Error and historical rehearsal

A [second development domain](diagnostics-dev.json) ran 5,712,000 routed campaigns, spending 94,199,492 launches. It repeated the 512,000 boundary campaigns under forced direct activation on separate empty ledgers using the same draws. Maximum prefix excess, rolling excess and individual debit on the routed panels were 0, 60 and 41 respectively.

| Family | Cleared | Total |
|---|---:|---:|
| Stress directions | 144 | 144 |
| Other directions | 452 | 504 |
| Boundary directions, actual history | 32 | 32 |
| Boundary directions, forced direct | 32 | 32 |
| Historical paired lower bounds vs K10 above −1 point | 133 | 144 |
| Historical endpoint lower bounds above zero | 12 | 12 |

No observed directional error rate exceeded its contract. No historical point estimate lost a full percentage point. The upper or lower confidence bound still missed on 63 checks. At historical position 24 the candidate had 664 paired wins and 719 losses over 10,000 streams, a −0.55 point gap with lower bound −2.77 points. Retain those outcomes. Additional planning exercises cannot replace the original full confirmation, including natural uncapped Apex retention, diagnostic tails, or independent replay.

The first hosted validator found one Ruff spacing discrepancy in scalar.py after the rehearsal. [The archive check](archived.py) binds the original scalar bytes, their formatted digest and the exact two-space difference. The rehearsal command now reads the archived lock. The original writer and driver remain at cbf0c701. Neither the lock, seed nor recorded outcome was regenerated.

A [development forecast](direction-forecast.json) then studied the 52 unresolved directions using 3.7 million fresh uncapped natural Apex campaigns over the 37 affected laws. Under independent benchmark streams the probability lower bound for jointly clearing those 52 future tests is 99.9547% at simultaneous planning confidence 95%. This uses a conservative bound on the chance of switching routes, conditional error guarantees for both switched policies and a separate pilot. It does not replace the 712 routed tests. The [future powered confirmation protocol](CONFIRMATION.md) gives exact sample sizes, replay and failure criteria.

The [historical precision study](historical-dev.json) froze a separate 60,000-stream plan before drawing 8,640,000 campaigns. Bellman scored 92.881% at 15.122 launches, K10 89.279% at 20 and natural Apex 93.149% at 15.147. All 144 launch bounds and 12 endpoints cleared. **One of 144 historical guards still missed.** Position 24 lost 152 correct decisions to K10. The point difference was −0.2533 points and the lower limit was −1.0105 against the −1 floor. At identical rates the planned 300,000-stream lower bound would be −0.5714 points. The model projected 99.69% joint clearance for these historical power checks, with a 97.54% union lower estimate allowing Monte Carlo uncertainty. This projection depends on the working model and grants no credit for the miss.

## Stress and low retention

The [paired development study](retention-dev.json) compared 2,000 new empty-start streams of 432 positions in each cohort, 1,728,000 campaigns total. Natural Apex uses its uncapped stopping time. Prior runs Apex on its own ledger. The difference is Bellman minus comparator in percentage points of correct decisions. All comparisons use the original bounds.

| Cohort | Comparator | Difference | Lower bound | Result at 2,000 streams |
|---|---|---:|---:|---|
| Stress | Natural Apex | −0.623 | −3.008 | Retention unresolved |
| Stress | Raw K10 | +3.666 | +1.180 | Lead |
| Dedicated low | Natural Apex | +4.817 | +2.344 | Retained |
| Dedicated low | Prior | +5.797 | +3.320 | Lead |
| Dedicated low | Raw K10 | +0.975 | −1.530 | Unresolved, upper bound +3.479 |

On dedicated low, Bellman scored 43.307%, raw K10 42.333% and K10 with the inherited law-specific fit 38.951%. At 0.75× these were 27.773%, 29.986% and 22.260%. With 200 tasks and two-point margins the raw K10 deficits were 5.04 points on D and 5.82 points on B. This fit is a sensitivity check and differs from the fresh calibration above.

The maximum consecutive-window excess was 60. In stress, 196 of 432 individual mean-cost upper bounds were unresolved at this sample size. In the separate dedicated cohort, 188 of 432 positions and 10 of 24 laws pooled over repetitions averaged above 20, with the largest position mean at 26.749. The [cellwise cost screen](../LOW_PROTOCOL.md) applies to the original 1,084 benchmark positions. A deployment with a different mix may shift these means.

All 32,768 resamples per cohort cleared the five pooled power checks at the proposed 60,000 streams under the whole-stream bootstrap. This cannot predict unobserved stream types. It says nothing about joint clearance of the 1,084 cost checks, directional tails or historical guards. [The planning inventory](planning.json) records the spent draws and forecasts. No observations carry over to selection or confirmation.

## Reproduction

See [the prospective protocol](SCREEN.md) for the separate, one-shot selection. This rehearsal never reads the transport holdout.

Use the full history including Gate 2 and the [pinned validator](../frontier/validator-requirements.txt). Set OPENBLAS_NUM_THREADS, OMP_NUM_THREADS and MKL_NUM_THREADS to 1. Use new output paths. The development record cannot authorize a run against an evaluation or qualification panel.

```sh
python -B -m bench.v4.rehearsal audit
python -B -m bench.v4.retention --check bench/v4/retention-dev.json
python -B -m bench.v4.planning --check bench/v4/planning.json
python -B -m bench.v4.direction_forecast --check bench/v4/direction-forecast.json
python -B -m bench.v4.historical --check bench/v4/historical-dev.json
python -B -m bench.v4.confirmation
python -B -m pytest -q -o addopts= -p no:cacheprovider tests/unit/v4
python -B -m bench.v4.cost --check bench/v4/cost-dev.json
python -B -m bench.v4.cost_followup --check bench/v4/cost-followup.json
python -B -m bench.v4.diagnostics --check bench/v4/diagnostics-dev.json
python -B -m bench.v4.independent --check bench/v4/independent-dev.json
python -B -m bench.v4.k10 --workers 2 --check bench/v4/k10-dev.json
out=$(mktemp -d)
cp bench/v4/dev/rehearsal-plan.json "$out/"
python -B -m bench.v4.rehearsal run --root "$out" --workers 4
cmp "$out/rehearsal-result.json" bench/v4/dev/rehearsal-result.json
```

For other comparisons run `python -m bench.v4.study --index N --section NAME --streams S --output NEW.json` using the index, section and stream count in each development file. Pass the three primary files to `python -m bench.v4.assurance FILE1 FILE2 FILE3 --out NEW.json`. The overlay driver takes `--index 78003 --streams 8 --out NEW.json`.
