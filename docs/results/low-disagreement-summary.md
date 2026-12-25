# Low-disagreement research: the numbers

This summary used to sit on the project's front page. The text is unchanged.

What if two agents usually agree and a two- or three-point drop matters? Version 3.11.0 includes an [opt-in shadow rule](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/low-disagreement-shadow.md) for 100 or 200 tasks. It runs the deterministic Bellman policy with `check-change --rule low-disagreement`, an enrolled ledger and `--provenance`.

**The confirmation study and an independent check on real agents have not been done.** The default CI rule is unchanged. Use synthetic data for rehearsal. Live use and release decisions remain unauthorized.

The [historical selection screen](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/bench/v4/SELECTION.md) counted correct decisions across all simulated campaigns in the dedicated panel, including inconclusive campaigns in the denominator.

| Simulated campaigns | Bellman correct | Raw agentstats K10 correct | Mean launches, Bellman / K10 |
|---|---:|---:|---:|
| All 24 settings (345,600) | 43.32% | 42.33% | 19.37 / 20 |
| Loss at 0.75× the margin (115,200) | 27.89% | 30.09% | 20.70 / 20 |

At a two-point margin, a 1.5-point drop should PASS. On 200 tasks with that drop, **Bellman trailed raw K10 by 5.40 and 5.15 percentage points** in populations D and B, respectively.

Bellman averaged over 20 launches in 11 of 24 settings. The experimental [ledger](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/launch-ledger.md) limits any `K` consecutive campaigns to `20K + 60` launches per stream. This requires one trusted, persistent POSIX runner that admits one campaign at a time.

A [separate development study](https://arcievals.com/evidence/low-disagreement/#calibration) fitted K10 to ARCI’s error targets. Both K10 variants took a single look after 20 launches. These draws differ from the selection screen above.

| Development results | Raw K10 correct | Fitted K10 correct |
|---|---:|---:|
| All 24 settings | 42.38% | 38.82% |
| Loss at 0.75× the margin | 29.93% | 22.10% |

The [fixed ten-pair bound](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/research/audit/CHALLENGE.md) puts the 24-setting average at 39.65% or less for the specified error limits and simulated laws. The 43.32% historical Bellman estimate used variable horizons and credit across laws. Raw K10 led Bellman on homogeneous streams by about two points. These comparisons do not establish general superiority.

The fitted rule exceeded the target in 11 of 24 false PASS checks and 12 of 24 false BLOCK checks. These estimates establish no anytime guarantee.

[Explore the full scoreboard](https://arcievals.com/evidence/low-disagreement/) · [Powered confirmation protocol](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/bench/v4/CONFIRMATION.md) · [Independent qualification protocol](https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/bench/v4/QUALIFICATION.md)
