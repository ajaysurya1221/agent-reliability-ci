# Registration, study Live-3: does released ARCI decide faster with a 5-point margin?

Registered 1 Dec 2026, before any Live-3 study launch. Pushed to `v3/live-3` before the warm-up and the campaigns.

## Why this study exists (disclosed)

Live-1 (`RESULT-live-1.md`, margin 1/10) left a 12.5-point loss (G-MIXED, 750 vs 650 of 800) INCONCLUSIVE at its 50-round cap.
After Live-1 ended, the orchestrator replayed the stored Live-1 snapshots through released `arci verdict` 3.0.0 with margin 1/20:
G-MIXED reached BLOCK at round 11; G-CONTROL and G-SUBTLE were still INCONCLUSIVE when their data ended (rounds 6 and 11).
The 1/10 replay reproduced the registered Live-1 verdicts. That replay chose the margin after seeing the data, so it is
exploratory only and is not a result. Live-3 asks the same question on fresh launches with the margin fixed in advance.

## Question

With margin 1/20 and alpha 1/20 fixed before any run, what do fresh `arci check-change` campaigns from released
`agent-reliability-ci==3.0.0` (run with `uvx --offline`) say about the same three Live-1 changes on Gemma 4 12B, and at which round?

## Harness (fixed now)

`live-3/` is the Live-1 harness as registered at commit `31f2bf9`, copied file for file. Exactly five files differ.
`expected.json` holds the new digests of the other four:

- `run-campaign.sh` passes `--margin 1/20` to `arci check-change` (Live-1 used the default 1/10). Alpha stays at the default 1/20.
- `caps.json` holds the schedule below.
- `tests/test_operations.py` checks that `--margin 1/20` is passed.
- `README.md` changes only its title and the sentence about the margin.

Tasks, seeds, arms, the grade rule, the 180-second task deadline, temperature 0.7, the model tag and digest, the Ollama
server version and the Python 3.14.7 interpreter are unchanged. Only the local Ollama server is contacted. There is no Claude arm.

## Model

Gemma 4 12B only (`gemma4:12b-mlx-ctx32k`). The driver's warm-up runs unchanged: G first, then Q9 and Q4, which failed
admission in Live-1. Only G is scheduled in `caps.json`. If G is not admitted at 6 of 8, no campaign runs and that is the result.

## Schedule and caps, in execution order

| Label | Kind | Cap | Planner projection at margin 1/20 (`live-3/plan-change.txt`) |
|---|---|---:|---|
| G-MIXED | MIXED | 40 | P(BLOCK) 0.97 by 20 rounds, 0.99997 by 40; expected about 24 launches |
| G-CONTROL | CONTROL | 30 | P(PASS) 0.85 by 15 rounds, 0.98 by 20 |
| G-SUBTLE | SUBTLE | 60 | P(PASS) 0.14 by 20 rounds; 30 to 60 rounds too large for the planner to enumerate |

The planner inputs are the Live-1 pass rates (15/16 vs 13/16, 15/16 vs 15/16, 165/176 vs 160/176). Agreement inputs (7/8, 49/50, 24/25) come
from the Live-1 within-pair agreement (0.875, 1.0, 0.971). These are projections from Live-1, not facts about Live-3.
One 36,000-second clock covers all three campaigns, as in Live-1. G-MIXED runs first so that the main question is answered even if time runs out.

## Readings, fixed now

- G-MIXED BLOCK: under this rule, ARCI gave evidence of a loss greater than 5 points. Anything else (INCONCLUSIVE at cap, PASS, ERROR) is reported as a miss for the main question.
- G-CONTROL PASS: no false alarm on an identical copy. BLOCK would be a false alarm and is reported as such.
- G-SUBTLE: a 3-point loss lies close to a 5-point margin. INCONCLUSIVE at the cap is the expected outcome and is not a miss.
  PASS means the loss was tolerated. BLOCK would be a stronger reading than Live-1 supports and must be checked against the per-round counts.
- The stopping round and wall-clock time are reported for every campaign.
- Live-3 and the exploratory replay are never pooled.

## Recounts, before the result page

- Recount A: `recount.py` on every campaign (grades from stored responses, rebuilt request bytes, per-side pass counts).
- Recount B, blind: grades taken from `blind_extract.py` output without terminal summaries. Then a replay of released `arci verdict`
  3.0.0, margin 1/20, on every round prefix, compared with the stored sealed decisions.
- Privacy scan (`privacy_scan.py`) on a copy outside the home folder, including archives and decoded bodies.

## Wording

Never write that ARCI "catches such changes". Report the verdicts, rounds, counts and time of this one model, on these 16 tasks, under this one margin.
A smaller margin trades speed on large losses for more rounds on near-identical changes. Say so wherever Live-3 is quoted.
