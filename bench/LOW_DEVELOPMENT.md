# Development record

The reported 4.78-point gap was a useful target. Its proposed explanation is
testable only as a diagnostic. A boundary error rate alone does not determine
power away from the boundary. The primary comparator therefore remains the
installed K10 decision. A second concern was the report's ceiling. The
[verified oracle calculation](LOW_LIMITS.md) gives a broader envelope and
makes the remaining uncertainty explicit. It does not prove any particular
policy optimal.

## What changed

The new model uses one deterministic common stake per direction, an integer
continuation score, a tighter retirement rule when credit is scarce, and a
separately certified PASS bet on the last affordable round. No random verdict,
rediscovery of a label, shifted capital, baseline reuse or discovery evidence
is needed. The fitted table has a deterministic replay and is used solely
for decisions made before the next round. The statistical guarantee comes
from the factors described in the [protocol](LOW_PROTOCOL.md).

A two-round local switch improved the dedicated pooled score. On development
streams it also raised a 200-task stress setting from about 19 to about 27
launches and reduced pooled historical performance by about 0.8 points.
The trigger sometimes interpreted a quiet prefix as an entire stable workload.
We rejected applying that rule broadly. The new switch requires a history of
compatible prefixes, starts with frozen Apex and preserves the ledger.
Both models must pass the boundary screen separately. Publish the always-on
sensitivity even if it fails existing benchmark expectations.

## Exploratory results

These reused development draws while choosing the rules. No confidence claim
attaches to this table. Run `python -B -m bench.low_dev --streams 480` with
the validator. Each row shares 207,360 D/B alternatives. The compatible
history was available on 93.985% of these campaigns. Power is the percentage
of correct decisions, with errors and inconclusives scored zero.

| Development control | Power | Launch mean | Cut rate |
|---|---:|---:|---:|
| Raw K10 | 42.510% | 20.000 | — |
| Prior ledger | 37.685% | 18.371 | 1.87% |
| Local stakes with shadow retirement | 30.718% | 17.982 | 1.15% |
| Local continuation | 39.278% | 19.139 | 6.29% |
| Local plus terminal PASS | 39.933% | 19.139 | 5.76% |
| Local plus reserve premium | 40.232% | 19.257 | 4.87% |
| History, no premium | 41.283% | 19.299 | 6.51% |
| History, no terminal replacement | 42.592% | 19.104 | 1.29% |
| History, steady | 42.779% | 19.104 | 1.21% |
| History, flex | 42.746% | 19.241 | 1.07% |
| History, guard | 42.748% | 18.853 | 0.90% |

The steady control's 0.267-point edge is small. It still trails at 0.75×
in earlier comparisons. Its 200-task, three-point design averaged 21.42
launches, with one low law near 25.57. The pooled budget and the separate
1,084-cell guard are different requirements. The historical and stress
fallback is material to that distinction. Always disclose costs by law.

The count-only screen `python -B -m bench.low_sweep` varies each initial
directional stake in turn under simplified independent rounds. It omits
vetoes and uses an approximate score for rare simultaneous crossings.
Only the exact scalar reference and checked paired simulator can qualify.
The development drivers never read selection or confirmation summaries.
