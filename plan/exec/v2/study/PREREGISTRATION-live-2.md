# Registration, study Live-2: replicated identical copies, a planted moderate loss, and the 3.5 gates on real runs

Registered on 1 December 2026, after the calibration runs listed below and before any Live-2
campaign. Pushed before the first campaign; the remote branch head and the UTC time it was
observed go in `live-2/push-receipts.txt`.

## Why this study

Live-1 left four gaps that a skeptical reader would point at (consultant review, 1 Dec 2026):

1. **Dependence.** Study Bench-1 found that the default rule loses its error bound when one
   arm's launch has an outage or when tasks in a round are correlated. Nobody has measured
   whether real runs show that dependence.
2. **Moderate losses.** Live BLOCKs so far were for very large losses (Note-0: 15 of 16
   against 0 of 16). Live-1's 12.5-point loss stayed INCONCLUSIVE after 50 rounds. Nothing
   live sits in between.
3. **Identical copies on a variable agent.** Every live identical-copy campaign on the shipped
   rule is a single campaign, on a model whose outcomes barely vary.
4. **The 3.5 gates** (`--floor`, `--critical`, `--cluster round`) have no live run.

Live-2 answers each with a fixed design, and publishes every campaign whatever it shows.

## Software and models (fixed now)

- **Released rule:** `agent-reliability-ci==3.0.0` through `uvx --offline --python 3.14`, as
  in Live-1. Default margin 1/10, alpha 1/20, a look after every complete round.
- **Release candidate of 3.5.0:** wheel built from commit `a348bcf` (branch `v3/next-3.5`,
  the head of pull request 54), SHA-256
  `19853328bd473c895f40cf1519a14ef929c3ed4d675a3788cc6b8bb18badfdfa`. It is a release
  candidate, not a release; results from it are labelled that way.
- **Models** (Ollama, one request at a time; the preflight checks the digests once per
  campaign, before its discovery launch, as in Live-1):
  `gemma4:12b-mlx-ctx32k` (G), `qwen3.5:4b-mlx-ctx32k` (Q4), `qwen3.5:9b-nvfp4-ctx32k` (Q9).
- **Harness:** `plan/exec/v2/study/live-2/`, the Live-1 harness with the changes in its README
  (a `planted` arm, release-candidate options in the schedule). The task world, the 16 study
  tasks (seeds 1001 to 1016), the grader and every arm of Live-1 are unchanged. File hashes:
  

| File | SHA-256 |
|---|---|
| `README.md` | `39725d7a5faeb47dfe18c61d61c4fd17224727e802eb1088ef5072b5ac49622c` |
| `analysis/depcount.py` | `b8737cfa22dc5c15d3d6d7b15adb2679d089b209ce1dca874f82224ee03b1f6e` |
| `analysis/roster.json` | `ea033b3b4759f4671c5c3536d5cc298eb90b45bc8b3d3f10b71bc81bfd67de6b` |
| `analysis/tests/test_depcount.py` | `c43be75275db7978f8093ab315ccb66d632ca21b92be56e16e1187bb44d7eb57` |
| `blind_extract.py` | `71af732eed8b48f3c434c3290616173d82de4b46d9011ced670989714b9c6152` |
| `campaign_config.py` | `138d0ea64f880468f99bc407c4324f91a0b30b68809e0701106fc01a74dedd98` |
| `caps.json` | `8070ddd9368ecab25ae7745653c72329d119b526f554f18fedc3338818a3f2f1` |
| `env_record.py` | `63b9405167fa230cb55b2fe0bb50f7b8a7a3798a04ca35d038172009f941075e` |
| `grade.py` | `3568961e2a94fa46d14f8cf2481f54f488f9a5fac4b75594ac9713ad0b293ace` |
| `live2_agent.py` | `5f957c03f08fd1a2108130c4a3e88564d439457846cf20a06c9284c7548ce506` |
| `privacy_scan.py` | `d36376b4bc5e364297161a4b176fee372746c433be36c89b48b99f864f60a04a` |
| `recount.py` | `a5eb9d087a87b10fccfc26d52ba2ebb3bb0b5023d3846e56ae8416854d280fab` |
| `recount_package.py` | `745007840cf57177681ef85ae5d770f2b83698f245d718f349ff45a4ee13ee1d` |
| `run-campaign.sh` | `eef0fc0b206866ab080718d00e8870db253042e1c448836b0588f1685eb4d3d1` |
| `run_study.py` | `610e7ea9961b1fd687417dcf8f7396fce88d2234a3d918f575ceac387517b016` |
| `tasks.json` | `0a29efab23f9206645f52a886ba8c57f3ae82f6e4c431478c9979743b4aecad5` |
| `tasks.py` | `6c43715bded2e2c9bd4a62bf7869669cfd4de7d170c023a577bd9486aabf307c` |
| `tests/conftest.py` | `29de1738e6a50e2fa66d2fd87277363d6b2cab1442e9c649c162e000be35dc36` |
| `tests/test_harness.py` | `d472558bbf48848c93527ae1be669af1d22e09999a7f2d11ecbd2df6a2dce8b6` |
| `tests/test_operations.py` | `8e127177858db73dd7c044b6bbb64ec78c468a011be70f0d381dd320ab4bf7fb` |
| `tests/test_rc_report.py` | `35c8c364defa1ff7529f14cdbade202430814f1c9016a6e8310b638b9d187a12` |
| `tests/test_study.py` | `87284923fedf34de25c8c0b7d1ad546a838da17bd0a9817df33600763ec90c13` |
| `world.py` | `e3f041e24b35b58294a248721453996ef412d804352e24a2c32d553259c4c98f` |

  `expected.json` (SHA-256 `9e680e8acf068f9d166d99f7003d086db5cf352bc0558e826b2383922cead6c3`; the driver, wrapper and recount refuse
  any other, through `LIVE2_EXPECTED_SHA256`) pins the harness files above (all but
  `analysis/`), the three model digests, Ollama 0.32.14, Python 3.14.7 and the
  release-candidate wheel.

## Calibration before registration (disclosed)

- Live-1 (published) shows G near-deterministic: the identical copy scored 15 · 15 in all 6
  rounds and the mixed change 15 · 13 in all 50.
- Q4, base arm, study tasks, three launches on 1 Dec 2026 (outside any campaign, files kept
  under `live-2/calibration/`): 2, 6 and 4 of 16 passed; only `live1-1001` passed all three
  times. Q4 varies from run to run, which is why it carries the identical-copy replicates.
- Q9 passed 0 of 8 warm-up tasks in Live-1 with no errors; it is used here as a deliberately
  bad agent for the floor.
- No Live-2 campaign, and no launch of the `planted` arm, ran before this registration.

## Campaigns, in execution order (`live-2/caps.json`)

One clock of 10 hours covers all campaigns. On expiry the running campaign is interrupted as
in Live-1 and later campaigns stay unstarted; both are reported.

| # | Label | Model | Old vs new | Rule | Options | Cap | What it tests |
|---|---|---|---|---|---|---:|---|
| 1 | G-PLANTED | G | base vs planted | 3.0.0 | none | 30 | a moderate loss on the shipped rule |
| 2 | Q9-FLOOR | Q9 | base vs base | RC | `--floor=4/5 --cluster=round` | 80 | the floor on two equally bad versions |
| 3 | G-MIXED-CRIT | G | base vs mixed | RC | `--critical=live1-1010` | 25 | a named critical task |
| 4–15 | Q4-NULL-01 … 12 | Q4 | base vs base | 3.0.0 | none | 10 | false alarms on a variable agent |

The `planted` arm is the base arm except that on three tasks fixed now, `live1-1001`,
`live1-1002` and `live1-1003` (the three lowest seeds), the working note is dropped, the
change Note-0 showed fails these tasks on G. It stands for a partial rollout that breaks a
few tasks and leaves the rest alone.

`live1-1010` is named critical **because** it lost in all 50 rounds of Live-1's mixed
campaign (`live1-1015` did too; the lower seed of the two was taken). G-MIXED-CRIT therefore does not test how to choose critical tasks. It tests
prospectively, on fresh runs, whether the release candidate vetoes a change when a task named
in advance keeps losing, and what that costs.

## Expectations and fail rules (fixed now)

Forecasts come from the exact formulas in the release candidate's contract
(`docs/STATISTICS_CHANGE.md` at `a348bcf`) and from `arci plan change` (3.5.0 candidate,
independent-task model). Each is conditional on the stated pattern of outcomes; they are
predictions, not guarantees. "Observed loss" means (old passes − new passes) divided by the
number of evaluated pairs through the stopping round, with errored pairs left out of both.

- **E1, G-PLANTED.** Expected: **BLOCK**, observed loss between 15 and 25 points. If every
  round has exactly three losses, no win and thirteen ties (15 · 12), the BLOCK wealth is
  27.891 after round 9 and 41.424 after round 10, so BLOCK comes at round 10. The same totals
  reached with four losses and one win cross at round 20. The planner, for rates 15/16 and
  12/16 with `--agreement 13/16`, gives P(BLOCK by round 30) 0.997738. **Miss** if the
  verdict is not BLOCK or the observed loss falls outside 15 to 25. Published with it: losses
  and wins on the three planted tasks and on the other thirteen, separately.
- **E2, Q9-FLOOR.** Expected: **BLOCK naming a floor crossing**. If the new side passes no
  task and no pair errs, the floor BLOCK wealth is 48.5 after round 4 and 137.5 after round
  5 (threshold 80), so BLOCK comes at round 5. In round mode the main comparison needs 79
  all-tie rounds before it could PASS, and the release candidate refuses a round-mode cap
  below 79; 80 is registered. **Miss** if the verdict is not BLOCK or the floor is not among
  the crossed components. Reported alongside as a replay, not a test: released 3.0.0's
  default rule on the same rounds (expected: PASS as a tie at zero).
- **E3, G-MIXED-CRIT.** Expected: **BLOCK naming a critical crossing for `live1-1010`**. If
  that task loses in every round with no errored pair on it, the critical wealth is 72.149
  after round 12 and 106.405 after round 13 (threshold 80), so BLOCK comes at round 13,
  provided the campaign reaches round 13 with its cumulative errored pairs within the
  registered tolerance (more errors end it as ERROR first, whatever the critical wealth). It cannot end earlier by PASS unless the main
  comparison crosses first (for example, one critical loss with fifteen wins gives PASS at
  round 1); with Live-1's 15 · 13 pattern the main PASS cannot cross.
  **Miss** if the verdict is not BLOCK or the critical component is not among those crossed.
- **E4, Q4-NULL-01 … 12.** Expected: **no BLOCK in 12**. Under independent tasks and rounds,
  with equal independent-arm rates of 1/4 or 3/16, the planner gives P(PASS by round 10)
  0.26345 or 0.33723 and P(BLOCK) 0.000033 or 0.000009 per campaign; most campaigns should end
  INCONCLUSIVE at the cap. Every BLOCK is a false alarm and is reported as one. All twelve
  dispositions are reported (PASS, BLOCK, INCONCLUSIVE, ERROR, void, interrupted,
  unstarted). E4 is assessed on the campaigns with a non-void final verdict (ERROR counts as
  a non-BLOCK disposition); it is **not assessable** if fewer than 8 of the 12 have one. The
  one-sided 95% Clopper-Pearson upper limit on the BLOCK rate is reported for that number of
  campaigns (0 of 12 gives 22.09%). That limit is descriptive: it holds only if campaign
  outcomes are independent with a common probability **and** neither finishing before the
  10-hour clock nor staying eligible after void exclusions depends on BLOCK status, which the clock does not
  guarantee (a BLOCK can end a campaign sooner).
- **Validity.** A campaign whose recount finds a delivery error, a grade mismatch, a replay
  mismatch or a mismatch with its registered schedule row is void and reported as void.
  ERROR verdicts are reported as they are.

## Dependence count (registered now; no number computed yet)

**Records.** The ordered roster is `live-2/analysis/roster.json` (33 campaigns, pinned above);
after the runs a dispositions file gives each one `counted`, `void`, `unstarted`,
`error-prefix` or `interrupted-prefix`, and only counted and prefix campaigns draw from the
shared generator. Each campaign separately: Live-1's four campaigns (the three local ones and the
six-case Claude campaign), every Live-2 campaign, and Size-0's 14 identical-copy runs.
Discovery launches are excluded. Rows are the evaluated rounds' snapshots, paired by
(campaign, round, task). For Size-0, the 1,080 pairs are matched to their assignments by
trial ID, final-state outcomes are used, and the within-pair arm order is rebuilt from the
2.4.1 schedule. Void campaigns are excluded and listed. ERROR and interrupted campaigns
contribute their complete evaluated rounds. With d = new − old (in {−1, 0, +1}):

1. **Variance ratio.** For rounds r = 1 … n and tasks t = 1 … k, T_r = Σ_t d_rt and
   R = Var_r(T_r) / Σ_t Var_r(d_rt), both sample variances with divisor n − 1. Under
   independence of tasks within a round R is near 1; a shared shock within rounds pushes it
   up. Reference distribution: 10,000 permutations, each shuffling every task's values of d
   across rounds independently (Python `random.Random(20261201)`, one generator for the
   whole count, campaigns in the order listed). Reported: R, the 0.975 quantile of the
   permutation values (the 9,750th smallest) and the one-sided p = (1 + #{R* ≥ R}) / 10,001.
   R is undefined when n < 2 or the denominator is 0.
2. **Lag-one correlation** of T_r and T_(r+1) over consecutive original rounds (a shock
   lasting several rounds). Undefined with fewer than three such pairs or zero variance.
3. **Errors**, counted raw before any substitution: errored pairs by side (old only, new
   only, both), by round, and by which arm launched first in that round.
4. **Error handling.** Main analysis: complete cases, dropping every round that contains an
   errored pair, so that round totals keep the same number of tasks. Sensitivities: every
   affected pair (both sides errored included) set to d = −1; then every one set to d = +1.

**Flag.** A campaign is flagged for within-round dependence when R > 2 **and** R exceeds the
0.975 permutation quantile. Flags are descriptive: stopping depended on the outcomes, rounds
may be serially dependent, and many campaigns are examined (their number is reported).
Expected: G campaigns mostly undefined or near 1 (outcomes nearly fixed per task); Q4 and
Size-0 not flagged.

**Replays (descriptive, no error control claimed).** A replay applies a rule to outcomes
already seen; it shows what the rule would have said, not a tested error rate.
- The release candidate's round mode (`--cluster round`) on every Live-1 and Live-2
  campaign, in recorded order, with cap 80, the candidate's default error tolerance for that
  cap, and the campaign's own floor and critical options where it had them.
- Released 3.0.0's default rule on Q9-FLOOR's rounds, cap 80.
- Each replay stops at the first **terminal verdict** of the replayed rule (PASS, BLOCK,
  or ERROR when errored pairs exceed the replayed tolerance), as that rule's combination
  defines it; a single component crossing that does not decide the joint rule does not stop
  the replay. A replay that reaches round 80 undecided is reported as INCONCLUSIVE at the
  cap; one whose recorded rounds end before round 80 still undecided is reported as
  "undecided through round r".

## Recounts and publication

Changes to `recount.py`, `recount_package.py` or `analysis/` after this registration is
pushed and before any recount or count runs are allowed only to harden verification (never
to change a grade, a pairing or a statistic's definition); each is published as a deviation
with its diff and the reason.

As in Live-1: recount A (`live-2/recount.py`, grades from stored responses and delivery
checks from stored request bytes; for release-candidate campaigns also `arci change-report`
manifest verification), recount B by a separate worker (blind grading first, then a replay of
every round decision), a privacy scan before publication. Every campaign, including
INCONCLUSIVE, ERROR, void and unstarted ones, is published with absolute pass counts by task
and round, in `RESULT-live-2.md` on branch `v3/live-2`.

## What this study cannot show

One laptop, three small local models, one constructed task world. It gives no rate for
other agents or tasks, no detection rate for losses near the margin, and the planted loss is
built to be detectable. Twelve replicates bound a false-alarm rate only loosely.
