# Policy engineer report: locked Apex candidates built

Everything is built, locked and checked: 37 candidates over the four designs, oracle 0 mismatches, 58 tests pass. Every number below comes from domain `apex-tuning/3` and is **not evidence**.

## Files changed (all new, all inside my paths)

- `bench/apex_stop.py`, `bench/apex_stop_state.py`, `bench/apex_stop_paths.py`
- `bench/apex_stop_lock.py`, `bench/apex_stop_lock.json` (SHA-256 `7a568ab6f401cf7cecdc6b902d5cfc5935d9eed0a5350dae36817a94535482d6`, equal to `LOCK_SHA256`)
- `bench/apex_shortlist.py`, `bench/apex_shortlist.json`
- `bench/apex_oracle.py`, `bench/apex_oracle.json`
- `tests/unit/apex_stop/` (`__init__.py`, `test_policy.py`, `test_paths.py`, `test_records.py`)

Scratch (logs, scan and confirm checkpoints): `/tmp/claude-0/s/647859284058/scratchpad/apex/build-policy/`.

## Checks

- `PYTHONPATH=src:. .venv/validator/bin/python -m pytest tests/unit/apex_stop` → `58 passed in 58.98s`
- `.venv/bin/pytest tests/unit/apex_stop` → `28 passed, 30 skipped in 1.49s`
- `ruff format`, `ruff check` and `basedpyright` (strict) are clean on my files: `0 errors, 0 warnings, 0 notes`.
- `sha256sum -c FROZEN.sha256`: no mismatch.
- `git status`: no tracked file modified. Untracked are my files plus the other engineer's (`bench/apex_eval*.py`, `apex_oof.py`, `apex_select.py`, `apex_summary.py`, `apex_supplements.py`, `tests/unit/apex_eval/`).
- **One slip:** I ran `ruff format bench/apex_*.py` three times, a glob that also covers the other engineer's files. Their modification times match none of those runs, so nothing of theirs was rewritten.

## Interface, as delivered

- `candidates`, `policy`, `state`, `score`, `score_many`, `credit`, `INPUTS` and `LOCK_SHA256` are as fixed.
- **Names** are canonical with no spaces: `slack_stop`, `shift(e,l)`, `plus(e,l)`, for example `plus(4,-2)`.
- **Digests.** `policy(n, m, "slack_stop").digest` is a new digest (name, design and all integers). Its `.base` is the very `bench.slack_stop.policy(n, m)` object, with the old digest. `state(...).policy.digest` is the candidate digest.
- **Additions beyond the fixed interface:**
  - `state(..., unit_capital=False)` as a keyword.
  - `stop(d, old, new, name, checks, unit_capital)`, returning verdict, launches, both capped wealth shares and the monitor veto.
  - `load(path)`.
- **`credit` applies the veto.** The PASS value is zero when a monitor flag is set at the stop, because that flag vetoes PASS in the deterministic policy. `stop()` returns the unvetoed share and the veto separately. With the veto folded in, the both-fire-hold probability `max(0, cp + cb − 1)` is slightly off in the corner where a vetoed campaign has both wealths large; use `stop()` if that corner must be exact.
- **`score_many`** makes one pass that carries a campaign until it crosses or every listed candidate has retired it. Each candidate gets its own float-tie mask and exact replay.
- **Cut shifts.** A cut of −1 or 320 is left alone; a shifted finite cut is clipped to −1..320. Finite cuts are at least 25, so −12 never reaches −1; the upper clip binds for a few.
- **Lock.** It holds the 1,100 corrections and 40 thresholds per design, read from the tarball's `pol_final_*.npz` with a stdlib reader. The builder asserts they reproduce the archived `effects` array exactly. The test repeats this through numpy when installed.

## Shortlist

**Rule** (in `bench/apex_shortlist.py`; the test re-derives the picks from the stored scan surfaces):
- Scan: all 841 shifts × 2 families on 20,000 draws per setting, stream `scan`.
- Per family and level 19.3 / 19.4 / 19.5 / 19.6: the shift with the largest positive no-swap gain whose scan peak is at most the level and with no historical setting more than 0.2 below `slack_stop` beyond 2 se.
- Plus `plus(0,0)` and the largest uniform `shift(k,k)` with scan peak at most 19.5.
- Entry: peak at most 19.6 on fresh draws. That is 20,000 per setting on stream `confirm`, pooled with 80,000 more on stream `deep` for the 82 settings where any pick reached 19.3. Total 28.24 M fresh campaigns.

Gains are in points against `slack_stop` on the same fresh draws; pooled se is at most 0.014 for the no-swap column and smaller for the others. "Hist min" is the worst historical setting.

**100:2** (8 locked)

| candidate | peak (se) | no-swap / swap / all vs slack | no-swap / swap / all vs K10 | hist min vs slack | hist min vs K10 | guard setting vs K10, 200,000 draws |
|---|---|---|---|---|---|---|
| slack_stop | 19.302 (0.025) | 0 | −2.18 / +7.02 / +2.42 | 0 | −0.81 (0.11) | −0.82 (0.08) |
| plus(0,0) | 19.410 (0.025) | +0.51 / +0.34 / +0.43 | −1.67 / +7.37 / +2.85 | −0.175 (0.034) | −0.18 | −0.17 (0.08) |
| plus(5,-12) | 19.398 | +0.51 / +0.32 / +0.42 | −1.67 / +7.34 / +2.84 | −0.185 | −0.50 | −0.42 |
| plus(4,-2) | 19.516 | +0.65 / +0.53 / +0.59 | −1.53 / +7.55 / +3.01 | −0.175 | −0.00 | +0.06 |
| plus(3,5) | 19.551 (0.030) | +0.70 / +0.62 / +0.66 | −1.48 / +7.64 / +3.08 | −0.165 | 0.00 | +0.32 |
| shift(2,0) | 19.399 | +0.10 / +0.12 / +0.11 | −2.08 / +7.14 / +2.53 | 0 | −0.56 | −0.60 |
| shift(2,2) | 19.437 | +0.14 / +0.17 / +0.15 | −2.04 / +7.19 / +2.58 | 0 | −0.45 | −0.49 |
| shift(2,6) | 19.510 | +0.22 / +0.27 / +0.25 | −1.96 / +7.30 / +2.67 | 0 | −0.25 | −0.28 |

Dropped: `shift(2,12)`, peak 19.620 (0.030). No level-19.3 pick exists here because `slack_stop` itself scans at 19.32.

**100:3** (10 locked, none dropped)

| candidate | peak (se) | no-swap / swap / all vs slack | no-swap / swap / all vs K10 | hist min vs slack | hist min vs K10 |
|---|---|---|---|---|---|
| slack_stop | 19.192 (0.020) | 0 | −2.10 / +12.57 / +5.23 | 0 | −0.425 (0.046) |
| plus(0,0) | 19.500 (0.024) | +0.72 / +0.72 / +0.72 | −1.38 / +13.29 / +5.95 | −0.145 (0.055) | −0.370 |
| plus(2,-11) | 19.435 | +0.63 / +0.57 / +0.60 | −1.47 / +13.14 / +5.84 | −0.120 | −0.340 |
| plus(4,-10) | 19.475 | +0.87 / +0.79 / +0.83 | −1.24 / +13.36 / +6.06 | −0.100 | −0.330 |
| plus(6,-12) | 19.487 | +0.98 / +0.89 / +0.94 | −1.12 / +13.46 / +6.17 | −0.085 | −0.320 |
| shift(4,-1) | 19.262 | +0.39 / +0.40 / +0.40 | −1.71 / +12.97 / +5.63 | −0.005 | −0.370 |
| shift(3,12) | 19.303 | +0.68 / +0.67 / +0.67 | −1.42 / +13.23 / +5.91 | 0 | −0.360 |
| shift(5,5) | 19.328 | +0.69 / +0.68 / +0.69 | −1.41 / +13.25 / +5.92 | 0 | −0.335 |
| shift(4,14) | 19.407 | +0.84 / +0.82 / +0.83 | −1.26 / +13.39 / +6.06 | 0 | −0.350 |
| shift(5,14) | 19.491 (0.027) | +0.95 / +0.93 / +0.94 | −1.15 / +13.49 / +6.17 | 0 | −0.325 |

**200:2** (10 locked)

| candidate | peak (se) | no-swap / swap / all vs slack | no-swap / swap / all vs K10 | hist min vs slack | hist min vs K10 |
|---|---|---|---|---|---|
| slack_stop | 19.226 (0.021) | 0 | −5.00 / +8.04 / +1.52 | 0 | −0.080 (0.025) |
| plus(-3,-4) | 19.269 | +0.58 / +0.31 / +0.45 | −4.42 / +8.35 / +1.97 | **−0.289 (0.064)** | −0.055 |
| plus(-1,-2) | 19.367 | +0.75 / +0.51 / +0.63 | −4.24 / +8.55 / +2.15 | −0.120 | −0.055 |
| plus(0,0) | 19.444 (0.030) | +0.85 / +0.64 / +0.75 | −4.14 / +8.68 / +2.27 | −0.115 | −0.020 |
| plus(2,-3) | 19.468 | +0.91 / +0.68 / +0.80 | −4.09 / +8.72 / +2.32 | −0.115 | −0.020 |
| shift(2,11) | 19.369 | +0.40 / +0.48 / +0.44 | −4.59 / +8.52 / +1.96 | 0 | −0.060 |
| shift(3,16) | 19.434 | +0.59 / +0.69 / +0.64 | −4.41 / +8.73 / +2.16 | 0 | −0.060 |
| shift(6,6) | 19.455 | +0.61 / +0.67 / +0.64 | −4.39 / +8.71 / +2.16 | 0 | −0.055 |
| shift(5,13) | 19.478 | +0.69 / +0.78 / +0.74 | −4.30 / +8.82 / +2.26 | 0 | −0.055 |
| shift(6,16) | 19.573 (0.024) | +0.82 / +0.93 / +0.88 | −4.18 / +8.97 / +2.40 | 0 | −0.055 |

Dropped: `plus(5,-5)`, peak 19.623 (0.032), +1.03 no-swap.

**200:3** (9 locked)

| candidate | peak (se) | no-swap / swap / all vs slack | no-swap / swap / all vs K10 | hist min vs slack | hist min vs K10 |
|---|---|---|---|---|---|
| slack_stop | 19.169 (0.033) | 0 | −3.43 / +12.24 / +4.40 | 0 | −0.635 (0.059) |
| plus(-2,8) | 19.297 | +0.80 / +0.63 / +0.72 | −2.63 / +12.87 / +5.12 | −0.195 (0.033) | −0.370 |
| plus(0,0) | 19.318 (0.028) | +0.78 / +0.59 / +0.69 | −2.65 / +12.83 / +5.09 | −0.195 | −0.355 |
| plus(2,2) | 19.387 | +0.92 / +0.77 / +0.84 | −2.51 / +13.01 / +5.25 | −0.190 | −0.345 |
| plus(8,-6) | 19.506 (0.032) | +1.03 / +0.92 / +0.97 | −2.41 / +13.16 / +5.38 | −0.175 | −0.300 |
| shift(3,-2) | 19.271 | +0.15 / +0.12 / +0.13 | −3.29 / +12.36 / +4.54 | −0.005 | −0.530 |
| shift(6,-3) | 19.404 | +0.31 / +0.28 / +0.30 | −3.12 / +12.52 / +4.70 | −0.010 | −0.435 |
| shift(3,3) | 19.419 | +0.32 / +0.31 / +0.31 | −3.12 / +12.55 / +4.72 | 0 | −0.530 |
| shift(11,-8) | 19.498 | +0.42 / +0.37 / +0.40 | −3.01 / +12.61 / +4.80 | −0.025 | −0.395 |

Dropped: `shift(15,-10)` at 19.617 and `plus(10,-6)` at 19.604 (0.032), the latter with +1.12 no-swap and only 0.004 over the limit.

## What I found, unfavourable parts included

- **100:3 confirms the verifier.** At the same peak of about 19.49, `shift(5,14)` gives +0.95 no-swap against +0.72 for the fitted `plus(0,0)` at 19.50. The best shifted plus, `plus(6,-12)`, reaches +0.98 at 19.487, about level with the pure shift. Uniform `shift(5,5)` gives +0.69 at a peak 0.17 lower than `plus(0,0)`. The fitted integers buy nothing there, and they carry historical losses of 0.09 to 0.15 that the shifts with non-negative e and l cannot have.
- **The other three designs favour plus at a matched peak.** 100:2: +0.65 against +0.22. 200:2: +0.91 against +0.69. 200:3: +1.03 against +0.42.
- **Historical losses of the plus family are close to the 0.2 tolerance.**
  - `plus(-3,-4)` at 200:2 reads −0.289 ± 0.064 on `challenge/oa-tool swap50` (scan −0.200). It passes the registered "beyond two standard errors" rule but is probably a true loss of more than 0.2 against `slack_stop`. It is nowhere near the K10 guard (−0.055).
  - The 200:3 plus candidates read −0.175 to −0.195 ± 0.033 on `oa-tool swap75`.
- **Top-level picks are fragile.** Four of the eight level-19.6 picks failed the fresh 19.6 entry and are not locked. The scan peak of a pick selected at a level is optimistic by up to about 0.1. Locked candidates with fresh peaks of 19.50 to 19.57 could still exceed 19.75 on 20,000 development draws with small probability; I did not quantify it.
- **No-swap gap to K10 stays negative for every candidate.** Best per design: −1.48, −1.12, −4.09, −2.41.
- **Several picks sit on the −12 edge of the registered shift range** (`plus(5,-12)`, `plus(6,-12)`), so the optimum may lie outside it.

## Differences from the prototype's and checker's numbers

- **`plus(0,0)` no-swap gain** by design: +0.51 / +0.72 / +0.85 / +0.78. Prototype: +0.47 / +0.71 / +0.84 / +0.72. Checker: +0.49 / +0.71 / +0.86 / +0.75. Consistent.
- **`plus(0,0)` peak:** 19.410 / 19.500 / 19.444 / 19.318, against the checker's 19.36 / 19.46 / 19.49 / 19.26. Mine use 100,000 draws on the expensive settings. 200:3 is 0.06 higher and 100:2 is 0.05 higher.
- **`slack_stop` peak is not below 19.3.** It is 19.302 ± 0.025 at the guard setting (19.334 on the separate 200,000-draw guard stream). The checker's full run said "worst 19.28, none over 19.3", although its own guard run read 19.33.
- **Guard setting** (200,000 draws): `slack_stop` −0.82 ± 0.08 against K10 (prototype −0.90, checker −0.74). `plus(0,0)` −0.17 ± 0.08 (−0.30, −0.13). `plus(0,0)` minus `slack_stop` +0.65 ± 0.03 (+0.60, +0.61).
- **Equality with the prototype's code:** `plus(0,0)` equals the archived `score_plus` on 36,000 smoke campaigns over 12 settings, and `shift(5,5)` equals the checker's "+5" build on the same campaigns.

## Oracle (`bench/apex_oracle.json`, domain `apex-tuning/3/oracle`)

- **Coverage:** 14 settings per design (4 per stress layout × 3 layouts, 1 historical, 1 synthetic), 12 exact campaigns each, all 37 locked candidates.
- **Exact runs:** 6,216 candidate campaigns and 56,217 rounds, **0 mismatches**, smallest task factor exactly 1/64.
- **Stops:** 4,384 at a look, 408 at a futility look, 2,034 crossings, 188 at the horizon. 33,802 look decisions (15,050 with the correction active) and 5,743 futility decisions were recomputed.
- **Unit capital:** 798 more runs at 200 tasks with capitals 1 and 1, 0 mismatches.
- **Vectorized scorer and `stop()` shares** agree with the reference on every exact campaign (12,432 shares).
- **Predictability:**
  - Rounds after the stop replaced by random outcomes: 1,036,000 candidate campaigns, 0 changed.
  - The coming round and everything after replaced: 2,072,000 candidate campaigns, none stopped earlier.
  - Scalar state: 11,593 replacements, 72,448 bets compared, 0 changed.
- **All candidates must place identical bets on a common prefix**; this is enforced.
- **Limit of independence:** my own Fractions cover wealth, shifts, the floor, distances, crossing, veto, verdict, recurrence mode, futility class and decision, and the shifted cuts and corrected effects rebuilt from the two lock JSON files. The group and the 39 effect terms at a look come from the previous policy's unchanged `single()` on its feature vector, of which I recompute only the first five entries. Stakes and forecasts are taken from the state before each round and checked through the wealth identity, not re-derived.

## Throughput (one core, 4,000-campaign batches, 24 settings per design, another process running)

| design | `score`, one candidate | `score_many`, full list |
|---|---|---|
| 100:2 | about 25,000 campaigns/s | 19,000/s for 8 candidates |
| 100:3 | about 24,000/s | 18,200/s for 10 |
| 200:2 | about 18,000/s | 12,800/s for 10 |
| 200:3 | about 20,000/s | 14,600/s for 9 |

`bench.slack_stop.score` runs at the same speed as `score` on `slack_stop`. Drawing costs about as much again (30,000 to 43,000/s).

## Not done, and risks

- **The scan is a float screen.** It decides the 841 × 2 shifts from stored look features without replaying float ties (46 of about 21.7 M campaigns). I checked it against exact scoring only on spot samples. Everything on the fresh streams used the checked scorer (72,405 exact replays).
- **Peak estimates for deep-redrawn settings pool the 20,000 draws that triggered the redraw**, so they lean slightly high.
- **Regenerating `bench/apex_shortlist.json` changes the lock hash**, because the lock pins the shortlist's SHA-256. `LOCK_SHA256` and the oracle receipt would then need rebuilding.
- **The monotonicity guarantee holds only for `shift(e,l)` with e and l both non-negative.** Locked shifts with a negative late shift (for example `shift(11,-8)`, `shift(4,-1)`) can lose a campaign `slack_stop` wins; measured historical minima are −0.005 to −0.025.
- **`INPUTS` lists runtime files only.** The lock builder, the shortlist script and the oracle are not in it.
