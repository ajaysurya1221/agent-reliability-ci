# Low-disagreement study

Research only. This extends the frozen launch ledger study. Simulation cannot
authorize a live gate. See LOW_K10.md and LOW_LIMITS.md for the independent
calibration and mathematical checks.

## Objective and decision

Compare the fitted routed policy against raw single-look agentstats 0.14.0 K10,
the prior ledger policy and natural Apex on paired arms. A correct directional
decision earns one. Everything else earns zero. Boundaries have no correct
direction and stay out of power denominators. Neither clipped cost, adjusted
K10 nor a mathematical envelope substitutes for the raw comparison.

The old competing results and the report generated hypotheses only. The
dedicated synthetic cohort has 24 laws, the two D/B populations at 100 and 200
tasks, two and three percentage point margins and true losses at half, three
quarters and five quarters of the margin. Each law occurs 18 times per stream,
with separate campaign draws. Confirm at least equivalence on that average
while improving on prior ledger Apex and meeting all legacy checks. This
does not test fresh real agents, a scheduler's actual workload or arbitrary
dependence among task outcomes.

## Frozen controller

A stream has one trusted sequential ledger. All methods see the same order,
campaign paths and unscored discovery for ARCI. Only completed prior campaigns
affect the opening decision. No source, family, task identity, true rate,
target, position in the roster, comparator verdict or unobserved suffix enters
the policy. The first 16 campaigns use Apex. Use the low-disagreement model
only if at least 12 of the last 16 observed prefixes were compatible.
A compatible prefix has two complete rounds, baseline flips in at most 4%
of tasks, at most 16% of the task count in disagreements across two rounds,
and at most one task changing in the same direction twice. If either model
would have stopped after the first round, record false using only the first
round. The rolling bit is fixed policy state. No fitting takes place in a
stream. Changing the model never resets credit.

On the low branch, use a common integer stake per direction, with no shifts.
The first two rounds use 26, 22, 20 or 17 sixty-fourths for margin counts 2,
3, 4 or 6. The remaining stakes use backward induction under two volatility
models and three loss levels. Approximate kernels, posterior weights and
table rounding affect power only. The first two PASS action tables blend
with weights 22%, 36%, 44% or 77% on the closer alternative, then round and
multiply by 1.03 with an integer cap of 63. BLOCK uses the third table.
Compute the continuation score from both distances and cumulative losses and
gains. Retire after two or more pairs if it falls below the opening price plus
floor(premium × (20 − admitted pairs) / 11). The alternatives are steady
(180, 650), flex (165, 850) and guard (200, 750). All specify the same
terminal bet and routing. Baseline Apex and the local two-round switch
ablations in low_dev.py are development controls.

The empty-start balance A admits h = min(20, floor((19 + A)/2)) pairs.
Charge 1 + 2t after t pairs. Settle A' = min(60, A + 20 − charge) with
earnings suppressed on ERROR. A' is nonnegative by admission. Summation gives
at most 20K + A_start − A_end launches over any K successive campaigns,
hence at most 20K + 60 and at most 20K on every empty-start prefix. This is
a pathwise limit. A particular type of low campaign may average over 20.
The additional cellwise expected-cost screen applies to the original 1,084
benchmark positions only.

## Statistical contract

Under each directional null assume it holds conditionally before each pair,
including previous campaigns and discovery, with task pairs independent
conditional on that past. Within a pair the two arms can be dependent.
For d = new minus old, m the margin as a fraction and s = +1 or −1,
the ordinary low factor multiplies 1 + s a(d + m)/(64(1 − s m)) over
tasks. Each term is positive for a in 1 through 63. Under the corresponding
null the signed conditional mean of d + m averaged over tasks is nonpositive.
Independence and arithmetic-geometric mean give expected product at most one.
Apex uses its frozen predictable centered shifts and the same argument.
Adverse completion is pathwise conservative for each direction.

On the final admitted pair only, before seeing it, find the largest certified
k for which PASS wealth times (1 + 63/B_k)/64 reaches 40. Here B_k is the
exact upper bound for at most k latent losses from LOW_LIMITS.md. Use the
single factor (1 + (63/B_k) I{worst completed losses ≤ k})/64 if affordable.
Use the ordinary product otherwise. There is no product or maximum of two
PASS bets on the same data. The null implies conditional expected losses at
least nm since gains are nonnegative. The tail bound thus gives conditional
expected factor at most one. BLOCK stays ordinary. Both-crossing,
baseline drift, missingness vetoes and cumulative health ordering follow
the Apex contract. Decisions at the deadline count. Retirement freezes wealth.

The two nonnegative supermartingales start at (1, 1) for 100 tasks and
(5/9, 4/5) for 200 tasks. The threshold 40 yields per-campaign anytime
directional bounds of (1/40, 1/40) and (1/72, 1/50) by Ville's inequality.
They do not give a familywise guarantee over repeated new campaigns.
Exact scalar arithmetic controls the decision. Simulation caches all twelve
possible deadlines, replays integer-distance and terminal edges within
1e-7 distance units exactly, and checks a scalar path per batch. The first
packed deadline stores the compatibility bit in its high bit. Replay strips
it and indexes by the actual opening bank. Other deadlines do not vote.

## Evidence order and locked selection

1. Use the analytic working laws in low_train.py and the separate development
   domains in low_dev.py and low_sweep.py. The latter is a count-model screen
   with simplified veto and tie handling. Use the separate 1.6 million
   calibration campaigns in LOW_K10.md only to fix secondary diagnostics.
2. Smoke-test full wiring on three streams per roster, independent of scoring.
   Publish the selection registration with all code, data and runtime pins
   before its future default-chain drand round. Bind the beacon, store its
   signature and digest, and verify its origin independently. The offline
   checker validates binding and digest, without authenticating BLS.
3. Select once on 2,384,032 new campaigns. Use 2,000 low, 1,000 stress,
   4,000 historical, 1,000 other and 16 outside and boundary streams.
   Require low improvement over the prior, at least 75% low activation,
   window compliance, at most 0.25 extra mean launches over the prior in
   each benchmark cell and no more than 0.2 points pooled deterioration
   versus the prior on stress or historical. Among survivors maximize
   low correct count, then minimize its total charges, then use finalist
   order. Stop if none qualify. Calibration, outside and boundary scores do
   not rank candidates. Keep the selection summary, including losing policies.
4. Publish the complete selection evidence and the single-winner confirmation
   registration before a distinct later drand round. Recheck both locks.
   PCG64 streams are domain-separated by registration, stage, cohort, cell
   and 10,000-stream shard. Each 2,000-stream block has independently
   permuted campaign order. Each stream starts empty. Neither the old study
   nor selection contributes observations to confirmation.
5. Run 133,440,000 new campaigns. Use the inherited stress (432 × 60,000),
   historical (144 × 300,000), other (508 × 60,000) and outside
   (236 × 20,000) rosters, plus low (432 × 60,000) and boundary
   (16 × 200,000). The eight D/B diffuse boundary laws use proportional
   thinning. Eight concentrated counterparts remove exactly nm probability
   mass from successive tasks, exhausting each before advancing. Simulate
   each boundary stream cold and also run the enabled model on the same
   draws with its own empty bank. A cold 16-campaign stream alone would
   test only Apex. Report always-enabled aggregate performance on the other
   four benchmark and low cohorts as a descriptive sensitivity.
6. Validate every shard and seed, regenerate the minimum-seed shard per
   cohort and layout or family, reconstruct the summary and audit its
   arithmetic independently. Publish misses as well as successes. Do not
   change a policy, adjust gates, add streams or retry with new randomness
   based on scored draws. Resume interruptions from matching checkpoints only.

## Simultaneous gates

Use paired totals across independent streams for pooled power. All bounds use
the inherited methods with the allocations below. The union bound is 0.05.

- Allocate 0.015/162 per power tail. Require all 144 historical paired lower
  bounds versus K10 above −1 point, all 12 historical endpoints above zero,
  stress superiority versus K10, and stress and low retention versus natural
  Apex above −1 point. Require low superiority versus prior ledger Apex.
  Use both tails versus raw K10 on low. Classify superiority if the lower
  bound exceeds zero, otherwise parity only if the entire interval lies
  strictly within ±1 point. Anything else is unresolved and fails.
- Allocate 0.015/1,084 per original mean launch upper bound. Require all at
  most 20, every campaign at most 41, and every window and prefix compliant.
- Allocate 0.015/712 per directional upper bound. Check 648 original
  independent/taskwise directions plus 32 cold and 32 enabled boundary
  directions against their exact capital-specific limits.
- Allocate 0.005/258 per diagnostic tail. Check two tails and both directions
  for raw K10 on all 16 boundaries and six recalibrations on eight diffuse
  boundaries. To support the report's operational explanation both lower
  bounds must exceed zero for the raw K10 deficit of prior ledger Apex and
  the raw-minus-law-specific PASS-adjusted score minus half that deficit.
  This is a sensitivity analysis. It cannot establish causality, make K10
  anytime-valid or rescue a failed gate.

## Reproduction

Use the full Gate 2 history and the isolated numerical validator pinned by
the registration. Run the following from the repository root after retrieving
the published registrations and beacons. Outputs under runs/low are private
checkpoints. A valid completed miss returns 4. Invalid evidence returns 3.

```sh
python -B -m bench.low_train
python -B -m bench.low_limits --check bench/low_limits.json
python -B -m bench.low_k10
python -B -m pytest -q tests/unit/low
for stage in trial selection confirmation; do
    python -B -m bench.low_study run --stage "$stage" --workers 5
    python -B -m bench.low_study summarize --stage "$stage"
    python -B -m bench.low_study verify --stage "$stage"
done
python -B -m bench.low_audit bench/low_results.json.gz
```
