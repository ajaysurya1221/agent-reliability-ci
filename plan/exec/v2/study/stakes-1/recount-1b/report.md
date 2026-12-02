# Independent recount of Stakes 1b

All 375 requested values matched the original run exactly.

| Part | What matched | Values compared | Differing |
|---|---|---:|---:|
| 1. Arithmetic | First specified decision round for each of seven paths under A, G and S | 21 | 0 |
| 2. Simulation | PASS, BLOCK, INCONCLUSIVE and ERROR counts and the sum of stopping rounds for each scenario and rule | 270 | 0 |
| 3. Replay | First decided round or null, and verdict, for each campaign and rule | 84 | 0 |

The independent simulation covered 760,000 streams across 18 scenarios. It used 100,000 streams for each of the five boundary scenarios and 20,000 for each of the other thirteen. The recount took 12.97 seconds of wall time on CPython 3.14.7, including arithmetic, replay and simulation, measured before writing the JSON.

Rule A also matched the recorded ARCI verdict at all 205 looks across the 14 campaigns. Each replay used the campaign's task count and margin. An errored pair counted as a non-tie for the switch, a loss for PASS and a win for BLOCK. Across simulation and replay, zero active S looks fell within the specified log tolerance of the threshold.

The recount was saved before the comparison script opened the original results. The [comparison](comparison.md) records both file hashes. No differences require explanation. No ambiguities remain for the requested fields.
