# verify-build-policy

## overall

I could not refute the locked candidates. No defect was found that makes a registered result wrong, irreproducible or in breach of the protocol; the one defect listed is a low-severity gap in the tests and the oracle receipt.

- **Validity:** my own exact replay agrees with `score()`, `score_many()`, `stop()`, `credit()` and the engineer's scalar `State` on every campaign compared, for all 37 candidates, four designs, three stress layouts and both capital variants. Mutated copies of the replay disagree, so the check has power.
- **Lock:** its integers are the archived prototype's, nothing was refitted, and the lock, shortlist record and oracle receipt all rebuild byte-identically.
- **Cost and gains:** no candidate's true peak is plausibly above 19.75, and the reported gains reproduce on my seeds.
- **Boundary errors:** inside 1/40, and inside 1/72 and 1/50 at 200 tasks.
- **Tests:** 58 pass, but two deliberate futility-threshold errors survive them.

Nothing in the repository was edited. All my draws used the domain `apex-review/3/verify-policy`. Scripts and outputs are in `/tmp/claude-0/s/647859284058/scratchpad/apex/verify-policy/` (`myreplay.py`, `check1.py`, `extra.py`, `statecheck.py`, `runs.py`, `unitb.py`, `mutate.py`, `check3.py`, with their logs and JSON files).

## findings

[
 {
  "claim": "1. Validity: every locked candidate is the previous policy's exact evidence with predictable stops; verdict and launches of score() are exact, including unit_capital and credit().",
  "verdict": "confirmed",
  "detail": "**What I wrote.** `myreplay.py` uses no State class, nor `centered.factor` or `bellman.distance`. It keeps Fraction wealth as capital times the product of 1 + s(a/64)(D + m - shift)/(1 - s m), requires shifts to sum to zero and every task's worst factor to be at least 1/64, uses capitals 1,1 and 5/9, 4/5, and computes every stake, shift and stop for a round before that round is read. Cuts, corrections and futility tables are rebuilt from the two lock JSON files. It reuses only the previous policy's pure functions (`observed`, `stake`, `features`, `predictions`, `first_adjustment`, `project`, `single`).\n\n**Benchmark draws.** 30 settings per design (8 per stress layout for taskwise, mixture50 and whole_round, plus 2 historical and 4 independent), 24 exact campaigns each, all 37 candidates:\n- 26,640 candidate campaigns against `score()`: 0 mismatches in verdict or launches.\n- The same 26,640 with unit capital against `score(..., unit_capital=True)`: 0 mismatches. At 200 tasks 5,840 of 13,680 differ from the usual capitals, so the variant is exercised.\n- 53,280 wealth shares and the veto from `stop()`, and `credit()`: 0 mismatches.\n- Stops: 18,423 at a look, 1,470 futility, 6,093 crossings, 654 horizon. 126,489 look decisions (61,644 with the correction active) and 21,010 futility decisions. Smallest task factor exactly 1/64.\n\n**Other comparisons, all 0 mismatches.**\n- Synthetic baseline-shift campaigns: 9,250 candidate campaigns, 820 of them a PASS crossing withheld by the monitor.\n- The engineer's scalar `State` driven directly: 7,104 runs, exact Fraction wealth, verdict, launches and veto equal.\n- Missing arms through `State`: 2,272 round factors equal my product with the adverse completion per side.\n- All 37 rules rebuilt from the JSON files equal the engineer's policy objects.\n\n**Power.** Candidate campaigns changed out of 8,880 when I mutate my replay:\n\n| Mutation | Changed |\n|---|---|\n| shift sign flipped | 847 |\n| e and l swapped | 733 |\n| early/late boundary off by one look | 131 and 62 |\n| correction sign flipped | 1,573 |\n| futility looks one round late | 365 |\n| futility thresholds lowered by 6 | 49 |\n| futility classes swapped | 167 |\n| >= instead of > | 16 |\n| stake plus one | 1,245 |\n| veto dropped | 0 here, 820 of 9,250 on the veto set |\n\nShifting the -1 and 320 sentinel cuts as well changed 0 of 8,880, so that reading of \"finite cut\" is not observable on these draws."
 },
 {
  "claim": "2. \"slack_stop\" through bench.apex_stop equals bench.slack_stop exactly; score_many equals score.",
  "verdict": "confirmed",
  "detail": "- `apex_stop.score(..., \"slack_stop\")` against `slack_stop.score`: verdict and launch arrays identical on 48,000 benchmark campaigns (30 settings by 400 by 4 designs) and on 1,000 baseline-shift campaigns.\n- `score_many` against per-candidate `score`: identical on 444,000 candidate campaigns and on the veto set.\n- My replay matches both.\n- Shifts with e and l both non-negative lost 0 campaigns that `slack_stop` wins across my peak and gain draws. The locked shifts with a negative late shift do lose some, as the engineer disclosed: for example `shift(11,-8)` at 200:3 lost 1,339 and won 3,156 of 450,000."
 },
 {
  "claim": "3. The lock's plus integers equal the archived prototype; nothing was refitted; lock tamper is refused; digests cover every defining integer.",
  "verdict": "confirmed",
  "detail": "**Archive.** Read with numpy, no pickle, from `bench/apex_notes/scratch-src-2.tar.gz`, which is tracked and clean in git.\n- Each `pol_final_<n>_<m>.npz` is byte-identical to the live scratch copy and its SHA-256 matches the lock.\n- `fields` equals the 11 registered blocks. `delta` (11 by 100) equals the lock, and the table rows at the ten futility looks equal the lock.\n- Every other table row is all 321, so the prototype had no futility at rounds 0 to 5, 7, 9, 12 or 16.\n- Archived `effects` equal the previous effects plus 16 times delta. No clip at 600 is hit, and exactly the 11 blocks change.\n- Non-zero corrections per design: 379, 390, 332, 267, largest absolute value 13. Active thresholds: 39, 33, 16, 39 of 40.\n\n**Same decisions as the prototype.** The archived `sp_paths.score_plus` against `apex_stop.score(\"plus(0,0)\")`: 0 differences on 120,000 fresh campaigns (10 settings by 3,000 by 4 designs). The prototype's `min(dist) > table[t][2*(mode>0) + (d_block < d_pass)]` matches the delivered rule.\n\n**Rebuild.** `python -m bench.apex_stop_lock` in the stdlib venv writes a byte-identical lock, SHA-256 7a568ab6..., equal to `LOCK_SHA256`.\n\n**Tamper.** 24 random single-value changes (a correction, a threshold, a candidate digest or the previous digest) were all refused by the fingerprint. With the fingerprint forged, all were still refused by the digest or previous-policy check. Renaming a candidate to another in-range shift was refused.\n\n**Digest.** It hashes name, design, kind, shifts, shifted looks, previous and base digests, capitals, threshold, final cuts and effects, fields, delta, futility looks and table, and the off value. The base digest adds the stake configuration, looks, radius and forecast tables."
 },
 {
  "claim": "4a. Every locked candidate's peak mean cost is at most 19.6; none is plausibly above 19.75.",
  "verdict": "confirmed",
  "detail": "**Redraw.** For each design I took the union of each candidate's six most expensive settings (54 settings) and drew 40,000 campaigns each, 2.16 M in total, scored with `score_many`.\n\n| Candidate | My peak (se) | Setting |\n|---|---|---|\n| shift(6,16) at 200:2 | 19.585 (0.045) | clinc swap_half_m taskwise |\n| plus(3,5) at 100:2 | 19.581 (0.048) | oa-tool conc_det_2m |\n| shift(2,6) at 100:2 | 19.572 (0.048) | oa-tool conc_det_2m |\n| plus(4,-2) at 100:2 | 19.536 | |\n| plus(8,-6) at 200:3 | 19.517 | |\n| shift(5,14) at 100:3 | 19.508 | |\n| shift(11,-8) at 200:3 | 19.503 | |\n| plus(6,-12) at 100:3 | 19.502 | |\n| slack_stop, four designs | 19.313, 19.143, 19.195, 19.208 | |\n\nNo setting of any candidate exceeded 19.6 on my draws.\n\n**Pooled with the engineer's 100,000.** The highest peaks are 19.565 (0.024), 19.547 (0.025) and 19.528 (0.026). The nearest candidate is 3.5 standard errors below 19.75 on my draws alone and more than 7 pooled.\n\n**Chance that a 20,000-draw development mean exceeds 19.75**, which the engineer left unquantified: at most 0.9% for `plus(3,5)`, 0.6% for `shift(6,16)`, and 0.15% or less for every other candidate. This is a normal approximation with a union over the redrawn settings."
 },
 {
  "claim": "4b. The shortlist's reported gains are reproduced.",
  "verdict": "confirmed",
  "detail": "**Run.** All 432 alternatives, 5,000 campaigns per setting on my seeds (2.16 M), all 37 candidates with K10; 200:3 repeated at 20,000 per setting. Mine is first, the report's second, as no-swap / swap gain over `slack_stop`.\n\n| Candidate | Mine | Report |\n|---|---|---|\n| 100:2 plus(0,0) | +0.49 / +0.33 | +0.51 / +0.34 |\n| 100:2 plus(3,5) | +0.69 / +0.61 | +0.70 / +0.62 |\n| 100:2 shift(2,6) | +0.22 / +0.28 | +0.22 / +0.27 |\n| 100:3 plus(0,0) | +0.74 / +0.68 | +0.72 / +0.72 |\n| 100:3 shift(5,14) | +0.94 / +0.91 | +0.95 / +0.93 |\n| 100:3 plus(6,-12) | +0.99 / +0.84 | +0.98 / +0.89 |\n| 200:2 plus(0,0) | +0.90 / +0.65 | +0.85 / +0.64 |\n| 200:2 shift(6,16) | +0.84 / +0.93 | +0.82 / +0.93 |\n| 200:2 plus(-3,-4) | +0.62 / +0.33 | +0.58 / +0.31 |\n| 200:3 plus(0,0), 20,000 | +0.73 / +0.61 | +0.78 / +0.59 |\n| 200:3 plus(8,-6), 20,000 | +1.01 / +0.92 | +1.03 / +0.92 |\n| 200:3 shift(11,-8), 20,000 | +0.43 / +0.38 | +0.42 / +0.37 |\n\n- The 200:3 plus-family no-swap gains are 0.02 to 0.05 lower on my seeds, at most 2.6 standard errors. That is consistent with noise but on the high side.\n- No-swap gap of `slack_stop` to K10 by design: -2.05 (0.05), -2.00, -5.01, -3.45, against the report's -2.18, -2.10, -5.00, -3.43. All are within 2.3 standard errors.\n- The matched-peak conclusion holds: at 100:3 the pure shift equals the fitted plus, and elsewhere plus leads.\n- Every table value I spot-checked in the report equals `bench/apex_shortlist.json`."
 },
 {
  "claim": "4c. No forbidden stream or pack was touched; the records are reproducible.",
  "verdict": "confirmed",
  "detail": "- **Streams.** Grep of `bench/apex_stop*.py`, `apex_shortlist.py`, `apex_oracle.py`, the tests and the engineer's scratch scripts and logs finds no `apex/1/development`, `apex/1/scored`, `apex/1/deep` or `apex-oof/1`. The only seed source is SHA-256 of `apex-tuning/3/<stream>/<key>`, with streams scan, confirm, deep, guard and oracle. `next_eval.grid(\"development\", ...)` is the benchmark grid's mode name and carries no seed. The \"deep\" stream is `apex-tuning/3/deep`, not `apex/1/deep`. No scored pack is read.\n- **Shortlist record.** `apex_shortlist.report(work)` on the engineer's work directory reproduces `bench/apex_shortlist.json` byte-for-byte. `scanned()` and `choose()` on the scan checkpoints reproduce the stored surfaces and picks for all four designs. One full 20,000-draw confirm row per design, re-run by me, is identical.\n- **Oracle receipt.** `python -m bench.apex_oracle --exact 12 --batch 2000` reproduces `bench/apex_oracle.json` byte-for-byte in 548 s: 6,216 runs, 56,217 rounds, 0 mismatches.\n- **One entry worth knowing.** `plus(3,5)` at 100:2 had a peak of 19.627 on the first 20,000 fresh draws and entered at 19.551 after pooling with 80,000 more. Conversely `plus(5,-5)` at 200:2 read 19.562 on the first 20,000 and was dropped at 19.623 pooled. The pooled rule is in the script text, whose file time precedes the confirm outputs, and the protocol says \"at least 20,000\". My independent estimate for `plus(3,5)` is 19.581 (0.048), 19.547 pooled."
 },
 {
  "claim": "5. Boundary error rates are inside 1/40 at 100 tasks and inside 1/72 and 1/50 at 200 tasks.",
  "verdict": "confirmed",
  "detail": "**Run.** Every exact-margin setting with independent task draws (stress taskwise `uniform_m` and `swap_plus_m`, and the core independent boundary settings): 25, 25, 21 and 21 settings per design, 20,000 campaigns each on my seeds (1.84 M), all candidates. I confirmed the mean loss is at the margin, for example 2.00% and 3.00% within 0.02.\n\nWorst setting, least retiring candidates:\n\n| Design | Candidate | False PASS | False BLOCK | Bounds |\n|---|---|---|---|---|\n| 100:2 | plus(3,5) | 1.625% | 1.535% | 2.5% / 2.5% |\n| 100:3 | plus(4,-10) | 1.650% | 1.635% | 2.5% / 2.5% |\n| 100:3 | shift(5,14) | 1.610% | 1.595% | 2.5% / 2.5% |\n| 200:2 | shift(6,16) | 0.995% | 1.450% | 1.389% / 2.0% |\n| 200:2 | plus(2,-3) | 0.995% | 1.475% | 1.389% / 2.0% |\n| 200:3 | plus(8,-6) | 0.960% | 1.335% | 1.389% / 2.0% |\n\n- The maximum over all 37 candidates and settings is 1.650% / 1.635% at 100 tasks and 1.000% / 1.475% at 200 tasks. Standard errors are about 0.09 and 0.07 points, so the tightest case, false PASS at 200 tasks, is about 5 standard errors inside 1/72.\n- Unit capital at 200 tasks on the same settings: worst false PASS 1.85% and false BLOCK 1.87%, against 2.5%."
 },
 {
  "claim": "6. Tests: 58 pass, and they would catch a wrong futility table, a wrong shift sign and a look off by one.",
  "verdict": "corrected",
  "detail": "**They run.** 58 passed in the validator environment; 28 passed and 30 skipped in the stdlib venv.\n\n**Power.** I applied 12 mutations to a scratch copy of the repository and ran the suite on each. A baseline run of the unmutated copy passes all 58.\n\nCaught (10):\n- shift sign flipped in `raised`: 43 tests fail, because the lock digests no longer match.\n- early/late boundary off by one look: 43 fail.\n- late shift skipping look 16: fails.\n- futility row off by one in both scorers: `test_futility_look_reads_completed_rounds_only` fails.\n- futility class swapped, and mode ignored, in both scorers: fail.\n- futility look one round late in the scalar state only: 15 fail.\n- lock builder reading the previous round's table row: 6 fail.\n- `credit()` without the veto: fails at 100:2, 100:3 and 200:2 but not at 200:3, where the test paths have no veto.\n- `score_many` using the first family's effects for all: fails.\n\nNot caught (2), each applied consistently to `State.advance` and `accumulate`:\n- the futility test `>` replaced by `>=`: all 58 pass;\n- every futility threshold lowered by 4 (`min + 4 > row`): all 58 pass.\n\nSo a wrong table in the lock, a wrong row or class, a wrong shift sign and a look off by one are caught. A wrong threshold comparison or offset in the code is not. The quick oracle test drives only 14 exact campaigns per candidate, and the receipt test checks a static file. The shipped code is right on this point: my replay shows 0 mismatches where the `>=` mutation changes 16 of 8,880 campaigns, and the full oracle rerun shows 0 mismatches."
 },
 {
  "claim": "7. ruff format, ruff check and basedpyright are clean; FROZEN.sha256 verifies.",
  "verdict": "confirmed",
  "detail": "- `ruff format --check`: 10 files already formatted.\n- `ruff check`: all checks passed.\n- `basedpyright` on the six bench files and `tests/unit/apex_stop`: 0 errors, 0 warnings, 0 notes.\n- `sha256sum -c FROZEN.sha256`: 99 entries, no mismatch, before and after my work.\n- `git status` shows only untracked new files, and none of mine are in the repository."
 },
 {
  "claim": "Cut shifts: -1 and 320 are left alone, finite cuts are at least 25, and the upper clip binds for a few.",
  "verdict": "confirmed",
  "detail": "- Smallest finite cut per design is 27, 25, 25, 25, so a shift of -12 never reaches -1 and no lower clip occurs for any locked candidate.\n- The upper clip binds for at most 41 of 1,346 finite cuts (`shift(6,16)` at 200:2), and for 1 to 32 elsewhere.\n- Treating -1 and 320 as non-finite is the engineer's reading of \"every finite cut\". It is pinned by the digests, and shifting them too changed no decision in 8,880 replayed candidate campaigns."
 },
 {
  "claim": "Throughput of 13,000 to 25,000 campaigns per second.",
  "verdict": "unverified",
  "detail": "I did not benchmark in isolation. With a second process running, drawing plus `score_many` over all candidates ran at about 14,000 campaigns per second at 100:2 and about 5,000 to 8,000 at 200 tasks. That is consistent in order of magnitude."
 }
]

## defects

[
 "Low severity; no current result is affected. **Files:** `tests/unit/apex_stop/test_policy.py`, `tests/unit/apex_stop/test_records.py`, and `audit()` in `bench/apex_oracle.py` with its receipt `bench/apex_oracle.json`. **What is wrong:** (a) no test pins the futility comparison in `State.advance` (`bench/apex_stop_state.py`) and `accumulate` (`bench/apex_stop_paths.py`); (b) the receipt records only `lock_sha256` and `oracle_sha256`, not the hashes of the runtime files in `apex_stop.INPUTS`, so `test_oracle_receipt_covers_the_lock` keeps passing if those files change after the receipt was made. **How I know:** in a scratch copy, changing `>` to `>=`, or to `min + 4 > row`, in both functions leaves all 58 tests passing. **Fix:** add a scalar and a vectorized test with a real locked table where the smaller distance equals the threshold (must continue) and exceeds it by one (must retire); write the SHA-256 of every `apex_stop.INPUTS` file into the receipt and compare them in the receipt test."
]

## missed

[
 "Committed-coin corner in the consumer. `credit()` returns the PASS share already zeroed by the veto, and `coin_update` in `bench/apex_supplements.py` computes the hold as max(0, p + q - 1) from those values. In a vetoed campaign the hold is therefore 0 and BLOCK keeps its full share, whereas the deterministic rule holds whenever both sides cross, flags or not. The effect is tiny: on benchmark draws the veto changed 0 of 8,880 replayed candidate campaigns, and BLOCK wealth at a PASS crossing is far below 40. To make it exact, compute the hold from `stop().passing`. The engineer disclosed the corner; the consumer does not handle it.",
 "The oracle's independence is limited, as the engineer says: it takes bets and the look feature vector from the State. My replay closes most of that gap by computing stakes and shifts outside any State class with exact wealth equality. Neither replay re-derives the previous policy's forecaster, stake formula, projection or feature encoding; both call the previous study's unchanged pure functions.",
 "The vectorized scorer accepts only complete Boolean arms. Missing outcomes (the out-of-family missing-arms family) must go through `apex_stop.state`, which `apex_oof.py` does. I checked that path only for wealth arithmetic (2,272 factors, 0 mismatches), not at scale.",
 "The reading of \"every finite cut\" (-1 and 320 left alone, shifted cuts clipped to -1..320) should be stated in the registration text. It is pinned by the digests but is not in the protocol's wording.",
 "The lock entry of `plus(3,5)` at 100:2 rests on pooling: 19.627 on the first 20,000 fresh draws, 19.551 on 100,000, and 19.581 (0.048) on my own 40,000. It is compliant with \"at least 20,000 draws\", but its true peak is within about 0.05 of the 19.6 entry limit."
]

## recommendation

Accept the lock as built (SHA-256 7a568ab6f401cf7cecdc6b902d5cfc5935d9eed0a5350dae36817a94535482d6) for the development registration. No change to `bench/apex_stop*.py` or the lock is needed.

Before registering, I recommend three small additions, none of which changes a candidate:
1. Add an exact-threshold futility test for both the scalar state and the vectorized scorer, and record the `apex_stop.INPUTS` file hashes in the oracle receipt. Regenerating the receipt takes about 9 minutes and reproduces byte-for-byte today.
2. State in the registration that -1 and 320 cuts are not shifted and that shifted cuts are clipped, and that `credit()` applies the monitor veto.
3. Have the coin supplement compute its hold from `stop().passing` rather than the vetoed share, or state the approximation.

Expect roughly a 1% chance that `plus(3,5)` at 100:2 or `shift(6,16)` at 200:2 misses criterion 1 (19.75) on 20,000 development draws by chance. That would only rank maps containing them lower.
