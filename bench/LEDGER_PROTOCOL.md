# Consecutive campaign budget study, version 1

17 December 2026. Offline confirmation on the existing laws. This study does not
authorize a public Apex rule, a live pilot or a change to the default gate.

## Locked rule and contrasts

Start each independent stream empty. Before discovery freeze the maximum number
of evaluated pairs at `min(20, (19 + balance) // 2)`. Count discovery and both
attempts of every completed pair. At a deadline keep an observed crossing or error.
Otherwise record INCONCLUSIVE and discard all later information. A truncated error
that would arise later is unseen. Credit equals the previous balance plus 20 minus
the charge, capped at 60. An observed error never earns credit. See
[the corrected proof](APEX_COST_RD.md#5-the-recommended-route-a-launch-ledger-across-campaigns).
The bound covers every consecutive window. It places no lower bound on power.
The statistical guarantee still requires the original conditional assumptions.

The production integer transition function supplies the primary admission and
settlement tables. Use the four unchanged Apex selections in the original lock.
Compare on identical fresh outcomes with natural Apex, slack_stop, agentstats
0.14.0 K10 (ten trials per arm, one look), a hard stop at 19 (capacity zero),
the original report's odd-rounded 19 plus credit rule with C=60, and the corrected
rule with C=22 and 200. All supplementary banks and orders are descriptive.
Do not select from them after scoring. There is no relaxed-capital or coin mode.
Missing outcomes take the exact scalar path with adverse completions. K10 uses its
infrastructure-error convention. A wrong or inconclusive decision and an error
all score zero. A boundary has no correct direction and contributes to cost and
error checks only. Whole-round and mixture layouts measure sensitivity only.

## Sample and order

Keep the original scored and outside rosters in their recorded order. For each
cohort draw independently across cells, replicate positions and shards. Repeat
the following stream from zero independently for each replicate. Randomly permute
all positions jointly within each stream before applying any ledger. A repeated
law always gets new outcomes. Each method starts with the same ordered tape.

| Cohort | Independent streams | Positions per stream | Campaigns |
|---|---:|---:|---:|
| Stress alternatives | 60,000 | 432 | 25,920,000 |
| Whole-round historical guards | 300,000 | 144 | 43,200,000 |
| Remaining original settings | 60,000 | 508 | 30,480,000 |
| Outside settings including boundaries | 20,000 | 236 | 4,720,000 |
| Low disagreement | 20,000 | 432 | 8,640,000 |

The last cohort repeats the 24 D/B loss-curve specifications at 0.5, 0.75
and 1.25 times the margin 18 times, separately seeded. Report A/B and D/B
in the outside cohort, per-law counts, first-position cuts, fixed adjacent
and reversed roster orders, and sustained demand on each outside law in
independent sequences of 200. Conditional means and correct rates here describe
these ordered streams. The former seven-family average is a different estimand.
No live populations are represented.

## Inference and decisions

Use every one of the 112,960,000 campaigns once in its assigned primary stream.
The sampling unit for a pooled contrast is the independent stream. The per-cell
observations in the original grid are independent across streams even though
cells in a stream share credit. No IID assumption on campaigns within a stream.
Use simultaneous one-sided 95% coverage with Bonferroni as follows.

* Allocate 0.015 equally to 159 power comparisons. Use the empirical Bernstein
  lower bound on independent paired stream totals divided by group size. The
  range width is twice group size against K10 and group size for retention
  since a capped correct decision is a subset of natural correct decisions.
  For individual historical guards use the inherited paired lower bound,
  splitting its allocation equally between Hoeffding and empirical Bernstein.
  Require a positive lower gap versus K10 on all 432 stress alternatives, a
  lower gap above −0.01 versus natural Apex in stress and dedicated low,
  each historical lower gap above −0.01 versus K10 and all 12 original
  pooled historical endpoints strictly positive.
* Allocate 0.015 equally to 1,084 mean costs, using the inherited three-part
  upper bound (Hoeffding, empirical Bernstein and binomial tails) in each
  cell. Every upper mean must be at most 20. All stops must be at most 41.
  Every corrected stream must pass prefix and every-window verification.
* Allocate 0.020 equally to the 648 damaging directions across 556 taskwise
  or independent cells. Use exact binomial upper bounds at most 1/40 for
  either direction at 100 tasks, 1/72 for PASS and 1/50 for BLOCK at 200.
* The study passes only if every requirement passes and all required tapes
  are present, replays agree and independent verification succeeds. A statistical
  failure is reported as measured. No extensions or seed substitution.

## Reproduction

Use a full clone including study/gate-2, the previous isolated validator, Python
3.12.16, and one thread each for OpenBLAS, OMP and MKL. Set PYTHONPATH to src
and the repository root. Run all commands at that root. The registration pins
the exact source closure and numerical runtime, excluding compression metadata.
Use the SHA-256 of the ASCII concatenation of registration digest and a future
default-chain drand round's randomness, both lower-case hex. Publish the original
registration before that round. Check the public record and registration commit
independently. The offline checker checks the signature hash, not BLS authenticity.
The separate beacon record holds round, registration, signature and randomness.

Each cell and 20,000-campaign shard gets a SHA-256 seed over the canonical JSON
array of domain, master seed, cohort, position and offset. Use PCG64 in batches
of 2,000. Store seed, hash of seed plus body, and five bytes per campaign for
the two natural ARCI costs and three verdicts. Ordering uses PCG64 per cohort
with a separate order seed, row-wise permutations in blocks of 2,000 streams.
Recompute the digest over every seed and body, check totals, and redraw the
minimum seed per cohort and family or layout. Integer evidence is exact. Derived
floating values allow absolute differences at most 1e-12 with exact gate flags.

```text
python -B -m bench.ledger_study run --trial --workers 2
python -B -m bench.ledger_study summarize --trial
python -B -m bench.ledger_study verify --trial
python -B -m bench.ledger_study run --workers 4
python -B -m bench.ledger_study summarize
python -B -m bench.ledger_study verify
```

Run resumes only matching sealed shards. Never edit a completed shard. Keep the
raw tapes in the ignored runs directory. A trial is a separate small deterministic
smoke test that cannot qualify. Exit 3 means invalid evidence, 4 means a failed
statistical gate and 0 means the requested operation succeeded. A completed draw
alone does not imply a passed study.
