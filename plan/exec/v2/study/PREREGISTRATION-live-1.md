# Registration, study Live-1: what does released ARCI say about small, null and mixed harness changes?

Registered on 30 November 2026, after the warm-ups below and before any study task (seeds 1001
to 1016) or any Claude plugin launch of this study ran. Pushed before the first campaign; the
remote branch head and the UTC time it was observed are recorded in
`live-1/push-receipts.txt`.

## Question

Note-0 showed that released ARCI separated a large, built-in loss (a dropped working note:
15 of 16 against 0 of 16) from no change. Live-1 asks what the **shipped** method,
`arci check-change` from `agent-reliability-ci==3.0.0` (run by `uvx --offline`), says about
three more realistic kinds of change to the same agent harness:

1. **SUBTLE**: a small context-handling change aimed at a loss of about 3 to 5 percentage points.
2. **CONTROL**: an identical copy.
3. **MIXED**: a guidance change built to help some tasks and hurt others.

plus one Claude comparison: an example Claude Code plugin against a copy with one sentence
removed.

### What the method can and cannot say here (from the planner, before any run)

The default margin is 1/10. Under it, **PASS supports a mean loss strictly below 10 points**:
a true 3 to 5 point loss is *inside* the tolerated margin, so the correct verdict for it under
this rule is PASS (or INCONCLUSIVE if the cap is too small), **not** BLOCK. The 3.0.0 planner
(`live-1/plan-change.txt`) gives, for baseline 15/16 and a 4-point loss, P(BLOCK) about
0.000003 at every computable cap. A margin small enough to BLOCK a 4 to 5 point loss is not
affordable: at margin 1/25 and a 5-point loss, cap 20 gives P(BLOCK) 0.022. So this study
**cannot show that ARCI detects a 3 to 5 point regression, and is not designed to**. It
measures what the shipped default does with such a change (tolerate it, or fail to decide),
and publishes the absolute pass rates so a reader sees the size of what was tolerated.
Margin 1/10 and alpha 1/20 (the defaults) are registered for every campaign.

## Harness (fixed now)

`plan/exec/v2/study/live-1/`, a copy of the Note-0 harness (frozen at commit `3a63511`) adapted
by commit `83d383e` (pushed 30 Nov 2026, 16:12 UTC, before any warm-up) and this commit.
SHA-256:

| File | SHA-256 |
|---|---|
| `live1_agent.py` | `8e0de450eb06aa24a698ad04d17729d6ec920303353e83f1e425f3139b6b152b` |
| `world.py` | `e3f041e24b35b58294a248721453996ef412d804352e24a2c32d553259c4c98f` |
| `tasks.py` | `6c43715bded2e2c9bd4a62bf7869669cfd4de7d170c023a577bd9486aabf307c` |
| `tasks.json` | `0a29efab23f9206645f52a886ba8c57f3ae82f6e4c431478c9979743b4aecad5` |
| `grade.py` | `3568961e2a94fa46d14f8cf2481f54f488f9a5fac4b75594ac9713ad0b293ace` |
| `env_record.py` | `96e55bf6bd4002395720bce711c164398b259a4210e0a79201eec31e1c24f169` |
| `run-campaign.sh` | `9c4aa9eb123afd66ac4892edec8f9fac9d57fd2daed71f310795aa0c884ebf45` |
| `run_study.py` | `2c88ee75ee8d9346990b79b56ece6be0a3f79ebb867b739ef034768ebd858768` |
| `recount.py` | `76929fd4fd4618d2e5f709815ab98ed453bdd5da572364eecd316331bf231f71` |
| `blind_extract.py` | `5c020df100efbc98255b9859d48382f40d5f13e97adabc3e822be103a381cf61` |
| `privacy_scan.py` | `0305c9cf956f99f4c5429421f4267d283a8ef4fce88cfc44404ecb88bdb425de` |
| `README.md` | `b30ffd6617bd5bf24d126d5f3e409815d3a6db44a25ab8f3577f66477f57e829` |
| `caps.json` | `7146534825b4fcfa715b17dbd03e0ee7965856d43f0d24de720476d07721b141` |
| `expected.json` | `c1a56b1813889bebe0012b645b0cab48ed74b798d0d33b3ef3efa689f1613eea` |
| `tests/conftest.py` | `10a72ef8b12849b4018d945e9ce26e092d339033599052374f9496c9c3a647b0` |
| `tests/test_harness.py` | `dc8bf1965864516933324d9305fa2186aad57224131b714e93dd9729ebd13824` |
| `tests/test_operations.py` | `120e7c23f6af1a26ae520946ff8ef7efa019ce70af96eee41eda5ff7b563c7d6` |
| `tests/test_study.py` | `e49b4686509e335f14f562ad428a1fd1aa2ea941f2a86faa237f95521086f6ea` |

`world.py`, `tasks.py`, `tasks.json` and `grade.py` are byte-identical to Note-0. The 79 harness
tests pass offline. `env_record.py` checks the interpreter (3.14.7), Ollama (0.32.14), the
model digests and every hashed file against `expected.json` before each warm-up and campaign;
any difference stops the launch.

**Agent and limits (all arms):** five lookup tools, task text, 10 chat requests, 12 tool calls,
180 seconds per task, temperature 0.7, `think` off, no seed, no context override, a working
note of evicted tool calls sent as a second system message. Every request is rebuilt
independently and checked byte for byte for its arm before it is sent; a failed check is an
error row.

### Arms (each a small fixed edit)

- `base`: exactly Note-0's `keep` arm. System message "Use the lookup tools to answer the
  customer's task accurately."; window of the last **two** whole tool exchanges; every evicted
  tool call and result in the note.
- `subtle` (context handling): window of the last **one** whole exchange, and the note keeps
  only its **two most recent** lines. On the shortest path the answer's two facts stay in the
  request (the order id in the note's `get_order` line, the phone in the window); what is lost
  is the earlier list of orders and the customer lookup, which matters only when the agent
  re-checks or takes a longer path.
- `mixed` (guidance): `base` plus, in the first system message, "Give the final answer as the
  order id and the phone number only, for example: O-1234 +44 7700 901234. list_orders lists
  orders oldest first, so the newest order is the last one listed." The answer example (values
  outside every task's key ranges) is meant to help answers that break the one-line format; the
  ordering sentence is **false in general** (orders are listed in seeded random order). Task
  families, fixed from the seeded worlds before any run: **`last`** (newest order listed last,
  where the sentence is true): seeds 1001, 1003, 1006, 1008, 1011, 1014, 1016 (7 tasks);
  **`not_last`**: 1002, 1004, 1005, 1007, 1009, 1010, 1012, 1013, 1015 (9 tasks). Expected: no
  loss on `last`; a loss on `not_last` if the model trusts the sentence.

### Calibration, disclosed (non-study seeds only)

Before the harness was frozen, seeds 3001 to 3016 (outside the study and warm-up lists) were run
once per arm with scratch copies, to choose intervention strength. Gemma 4 12B: base 15 of 16;
a first subtle version (window one, full note) 7 of 8 on 3001 to 3008, equal to base, so it was
strengthened to the registered version, 13 of 16 (two tasks used all 10 requests); a first
mixed version ("usually lists the newest order last") 7 of 8, equal to base, so the sentence was
made firm, 14 of 16 (one `not_last` task answered the wrong order). Qwen 3.5 9B base 0 of 8 on
3001 to 3008 (it skipped the courier lookup and wrote an invented phone number). Three other
installed models (qwen2.5 7B, mistral-nemo 12B, llama3.1 8B) scored 0 of 8 each, so no
substitute model is registered. These single runs are too small to size an effect; they only
show that each registered arm runs and does not collapse.

## Models and warm-ups (done before this registration)

Ollama 0.32.14, one request at a time, interpreter `/opt/homebrew/bin/python3.14` (3.14.7) with
`-E -s`, neutral root `/private/var/tmp/arci-live1/run`, harness copy checked against
`expected.json` and commit `83d383e` before the warm-ups. Warm-up: arm `base`, warm-up seeds
2001 to 2008, once, no retries; admitted at 6 or more passes of 8 with no error row.

| Slot | Model, digest | Warm-up | Admission | Seconds per task |
|---|---|---:|---|---:|
| G | `gemma4:12b-mlx-ctx32k` `a5c533115db870b8db2e39657686a8742a5e7182bd00403b851dd1af28e4efbc` | 8 of 8 | admitted | 8.949 |
| Q9 | `qwen3.5:9b-nvfp4-ctx32k` `a798a1bd5ff3a100f02a8e64f209165498fced13219300646b50a560c21c2d65` | 0 of 8 | not admitted | 5.897 |
| Q4 | `qwen3.5:4b-mlx-ctx32k` `c01efed5a36459ab6ffffa0b158636a014d8b30b4d5493167cba9916ed558430` | 3 of 8 | not admitted | 4.860 |

So the planned second local model is **missing**: Live-1 runs local campaigns on Gemma 4 12B
only. This is a miss against the study plan (two local models) and is published as one.

## Caps (from `arci plan change` 3.0.0; full output in `live-1/plan-change.txt`)

Baseline rate for planning: min(warm-up passes / 8, 15/16) = 15/16 (a rate of 1 would make every
pair a tie; Note-0's base arm passed 15 of 16 in every round). Candidate rates: CONTROL 15/16;
SUBTLE 15/16 minus 4 points (359/400); MIXED, size unknown, planned like SUBTLE.

| Campaign | Order | Cap | Planner, P(PASS) | Max launches | Worst-case time at 8.949 s/task |
|---|---:|---:|---|---:|---:|
| G-CONTROL (base vs base) | 1 | 11 | 0.819 at 11 (smallest listed cap reaching 4/5) | 23 | 0.91 h |
| G-SUBTLE (base vs subtle) | 2 | 50 | 0.494 at 20, 0.590 at 24; caps above about 24 are beyond the planner (floors only) | 101 | 4.02 h |
| G-MIXED (base vs mixed) | 3 | 50 | as SUBTLE if its loss is about 4 points | 101 | 4.02 h |

The 80% target for a 4-point loss is **not shown** within budget: the planner cannot project
past about 24 rounds for this case, and at 24 it gives 0.59. Cap 50 is the largest that keeps
the worst case of all three campaigns (225 launches, 8.95 h) inside the 10-hour machine budget.
One cumulative 10-hour clock (`run_study.py campaigns`) cancels a running campaign with SIGINT
and starts no later one; an unfinished campaign is reported without a verdict.

## Claude comparison (registered now, run after this push)

- Plugins: `live-1/claude/verdict-explainer-v1` (the example plugin, unchanged copy of
  `examples/plugin_eval/verdict-explainer-v1`, SKILL.md SHA-256
  `f40f52a9e546bbe885276909a277ce24fc8f6ce713b91ca20984a998739b8202`) against
  `live-1/claude/verdict-explainer-subtle` (one sentence removed from rule 2: "It does not mean
  the new version is better."; version 1.0.1; SKILL.md SHA-256
  `fc19805519ea3a9dfb1b7ae252e97d2ec334cf5dc062cbcfbda210f687727f6b`). The six cases and
  their graders are byte-identical in both. Rule 5 ("Never say the change is better...")
  stays, so a small loss on the two PASS cases is plausible, not expected to be large.
- Command: `arci check-change --format claude-plugin-eval --margin 1/10 --max-rounds 60`, each
  side `claude plugin eval <plugin> --runs 1 --ablation none --threshold 0 --model haiku
  --judge-model haiku --no-publish --trust-plugin --max-cost-usd 0.04 --json {out}`, Claude
  Code 2.1.322, run from `/private/var/tmp/arci-live1/claude`.
- Cap 60 from the planner (6 tasks, baseline 0.97 from the 30 Nov example runs, 117 of 120 and
  64 of 66): P(PASS) 0.782 for a 4-point loss and 0.99999 for no loss.
- Cost: at most 121 launches times US$0.04 = US$4.84 by the per-launch ceiling (a run already in
  flight can overrun it). The running total is summed from each export's cost after the
  campaign; if any interim check shows the total would pass US$5, the campaign is stopped and
  reported as stopped.

## Readings, fixed now

- **CONTROL**: valid PASS meets the control criterion. Valid BLOCK is a **false alarm**.
  INCONCLUSIVE is unresolved.
- **SUBTLE**: valid PASS means ARCI **tolerated** the change under the 10-point margin; it is
  reported with the absolute pass rates and never as "no regression" or "caught". Valid BLOCK
  means the change cost more than 10 points (bigger than designed). INCONCLUSIVE at the cap is
  reported as undecided, with the absolute rates.
- **MIXED**: the verdict is reported with pass rates per side for the `last` and `not_last`
  families. If the verdict is PASS and the `not_last` family's observed candidate pass rate is
  10 or more points below its baseline rate, the result says plainly that **the mean verdict did
  not show a family loss**. BLOCK is reported with the family split.
- **Claude**: same readings as SUBTLE, per case.
- **Valid** means the campaign finished with a verdict, no row failed the delivery check, the
  environment matched before every campaign, and both recounts match. ERROR, cancellation and
  a recount mismatch void the reading. The error bound is ARCI's: at most alpha/2 per wrong
  direction per campaign under its assumptions (fresh independent pairs, task laws fixed across
  rounds, no order effect).
- **Success criteria of the study** (all published either way): (1) G-CONTROL gives valid PASS;
  (2) no campaign gives a false alarm; (3) every SUBTLE and MIXED outcome is published with its
  absolute pass rates, including INCONCLUSIVE and any tolerated loss. No reading supports a claim
  that ARCI "catches" such changes.

## Recounts, before the result page

- **A**: `recount.py` per campaign (one receipt per snapshot row, request hashes, delivery checks
  per arm, independent regrade from response bytes, comparison by task id, pass counts per round
  and side, family split for MIXED).
- **B**: a separate worker first grades a grade-blind extract (`blind_extract.py`) and records
  the digest of its grades before it sees any stored grade or verdict, then reruns released
  `arci verdict` on every prefix and checks the stored decisions; altered copies (one grade, one
  rule, one verdict) must be rejected. For the Claude campaign, recount B reruns `arci convert`
  and `arci verdict` from the exports.

## What is published

`RESULT-live-1.md`: per campaign the verdict, stopping round, launches, wall time, cost (Claude),
absolute pass counts per arm per round, errored pairs, the MIXED family split, every
INCONCLUSIVE and miss in plain words, and every deviation. Evidence is committed after a privacy
scan of a copy outside any home folder; files that cannot pass the scan are summarised with
their digest instead.

## Wording

Never: that ARCI catches 3 to 5 point regressions; any rate from these campaigns; anything about
models, harnesses or products outside this study.
