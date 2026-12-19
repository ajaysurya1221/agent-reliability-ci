# verify-build-harness

## overall

The core of the harness holds up: I could not break the draws, the K10 leg, the inference, the selection rule, the registration pins or the resume. Four things should be fixed before the development registration: two reporting flaws in `bench/apex_summary.py`, the missing pin on that file, and several readings the code registers that `bench/APEX_PROTOCOL.md` does not state. None of them affects a draw or the main scorecard.

Everything I drew came from `apex-review/3/verify-harness/*` or from my own `apex-tuning/3/smoke/*` registrations. I edited no repository file; the harness files have the same SHA-256 at the end of the review as at the start. Scripts and logs are in `/tmp/claude-0/s/647859284058/scratchpad/apex/verify-harness/`.

## findings

[
 {
  "claim": "1a. The plan, counts, weights and allocation are the previous study's.",
  "verdict": "confirmed",
  "detail": "Compared against the protocol stored in `bench/slack_scored.json.gz` (read only, no draw). `ev.plan(REFERENCE)` equals its 1,084 cells exactly, and the development plan is the same list with 20,000 per setting. The allocation is equal (power 1186, cost 4336, error 2544), as are the 35 pooled groups, alpha, the non-inferiority margin, batch size, decision order, panel digests and the four `slack_stop` policy digests. Script: `e2_infer.py`."
 },
 {
  "claim": "1b. Same draw calls and same K10 and slack_stop results as `bench.slack_eval_paths.cell` on an identical stream.",
  "verdict": "confirmed",
  "detail": "Fresh seed `a5f93707…d9e1`, both cells forced onto the domain `apex-review/3/verify-harness/eq`.\n- 60 settings (every design, study, layout, boundary and swap stratum) at 2,500 campaigns, in both the candidates shape (all 37 locked candidates) and the selected shape with supplements: 150,000 campaigns, 0 mismatches in draw hash, K10 counts, slack_stop counts, joint table and audits.\n- One setting for each of the 288 (design, study, stage, shape, layout) classes, including `heterogeneous`, at 2,100 campaigns (crosses the batch boundary): 604,800 campaigns, 0 mismatches on the digest of the whole row as the old cell writes it.\n- The selected leg equals the same-named leg of the candidates shape everywhere.\nOnly 4 of the 18 sources were exercised; the draw path does not branch on the source. Scripts: `e1_equiv.py`, `e1b_equiv.py`."
 },
 {
  "claim": "1c. The inference and pass rules are the previous study's.",
  "verdict": "confirmed",
  "detail": "I fed the previous scored pack's own counts through `ev.analyze` and `apex_summary.requirements`.\n- The breakdown and overview digests are identical to the stored pack.\n- Lower bounds on the alternatives are +3.443 / −3.0412 / +9.8985 (all / no swap / with swap), as recorded.\n- Flags reproduce: primary True, historical False, with the same single miss (`transfer/oa-tool-from201/100/2/identical`, lower −1.2564 points).\n- Per-row metrics differ only in the last digit of scipy's exact binomial bound (77 cost components and 388 directional limits, each by about one unit in the last place). That is this container's scipy against the machine that wrote the old pack, not the harness.\n`analyze` calls `slack_eval.build_report` itself, and `requirements` calls `slack_summary.checks`, `describe` and `boundaries` unchanged."
 },
 {
  "claim": "2a. The selection rule is the protocol's, criterion by criterion, including the second stage and the ranking of failing maps.",
  "verdict": "confirmed",
  "detail": "I wrote an independent implementation from the protocol text plus the registered second-stage reading and compared it with `apex_select.rank` on 27 fabricated packs over the real 1,084-cell grid (3 candidates per design, 81 maps).\n- 15 targeted cases: a tie, each of criteria 1 to 5 binding, exactly 19.75, the second stage shifting the result, basis `bound`, every map failing each of criteria 1 to 4, and a design with no candidate under the cost limit.\n- 12 random cases.\n- In all 27 the selected map, first failure, criterion values, order of the top 20, second-stage schedule, contention and deep list agree.\nOn real candidates my smoke ranked 7,200 maps; every map failed criterion 2 on the 60-setting subset and the one with the smallest violation was chosen. Script: `e3_select.py`."
 },
 {
  "claim": "2b. Scored or deep draws cannot influence the choice, and a rerun cannot pick a different map.",
  "verdict": "confirmed",
  "detail": "`gather` and `apex_select` read only the development and development2 packs. Tried and refused:\n- an edited choice file, at both register and run (\"the stored choice differs from the selection\");\n- a fully self-consistent registration for an unselected map (\"does not follow from the packs before it\");\n- a scored run without the second-stage pack.\nThe same registration and randomness give a byte-identical pack. Registering over an existing registration is refused (file exists), and a run refuses an existing pack. A new registration with a new round would give a new seed; only the push record controls that, as the docstring says."
 },
 {
  "claim": "2c. The second-stage trigger, contention rule, pooled bound and second-stage stream are the protocol's.",
  "verdict": "corrected",
  "detail": "The code is internally consistent and registered, but these are readings the protocol does not state.\n- **Trigger.** \"Within 0.60 points of that limit\" is applied to the first-stage estimate. This is a superset of the literal reading on the bound, and matches the sentence's stated purpose.\n- **Contention.** Only candidates with first-stage peak at most 19.75 are drawn again. I checked this cannot change the selected map, only the reported rank of maps that fail criterion 1.\n- **Pooled bound.** One bound on first plus second stage at 0.015/1186, with no split for the two looks.\n- **Stream.** The second stage draws on a domain `apex/1/development2` with its own registration, round and seed. The protocol names only `apex/1/development` for selection (\"opened once\") and lists no such domain.\nAll four need an amendment before the development registration."
 },
 {
  "claim": "3a. The registration digest pins every input.",
  "verdict": "corrected",
  "detail": "In a copy of the tree I changed 25 pinned files one at a time; both `check` and `run` refused every one. They covered the harness roots, `APEX_PROTOCOL.md`, both lock files, the three `apex_stop` modules, `apex_review_resim.py`, the draw functions, the K10 leg, the statistics, `slack_summary.py`, `src/arci/centered.py`, the CLINC panel and the environment file.\n\nNot pinned: `bench/apex_summary.py` (check still verifies, run still starts), `bench/apex_oof.py` (pinned only by its own registration), `apex_shortlist.json` and `apex_stop_lock.py` (builders; the lock's hash is pinned). 128 files are pinned in all. The summary file computes the pass flags and exit code, so it should be pinned. Log: `tamper.log`."
 },
 {
  "claim": "3b. A run refuses wrong randomness or an unregistered mode; the seed rule matches Amendment 1; development and scored use different domains.",
  "verdict": "confirmed",
  "detail": "- Seed: equals SHA-256 of the ASCII registration digest followed by the randomness hex, recomputed for my development and scored packs.\n- Domains: `apex-tuning/3/smoke/development` against `…/scored`; study modes resolve to `apex/1/<phase>` and trial modes cannot leave `apex-tuning/3`.\n- Refused: uppercase or short randomness, a run with no registration (scored, real development, the other trial mode), a phase mismatch, and count, per-stratum or basis overrides on a study phase.\n- Limit: a well-formed but wrong randomness value is accepted on a fresh run, since there is no network to check drand. It is only caught on resume (\"checkpoint belongs to a different registration or seed\"). Any even length from 32 hex characters is accepted; drand's is exactly 64."
 },
 {
  "claim": "3c. Checkpoint and resume cannot duplicate or drop campaigns.",
  "verdict": "confirmed",
  "detail": "Smoke development, 60 settings at 6,000 campaigns.\n- Uninterrupted with 2 workers: pack `454fd300…68db`.\n- Second run killed with SIGKILL at 15 of 60 checkpoints, then resumed with 1 worker: the same pack digest, and the unpacked JSON is byte-identical.\n- A checkpoint copied to another index is refused (\"modified or mismatched checkpoint\").\n- A pack row edited without fixing the digest is refused. With the digest recomputed it verifies; only a redraw can catch that, as documented."
 },
 {
  "claim": "4a. The coin credit is expected credit and never samples a coin.",
  "verdict": "confirmed",
  "detail": "The coin path has no generator. For 12 scored smoke settings I recomputed all ten sums from `apex_stop.stop()` shares: 0 mismatches. My own sampled coins (40 uniforms per campaign) agree with the stored expected credit within Monte Carlo error in every setting, for example PASS 0.0227 stored against 0.0229 sampled.\n\nNot exercised: the veto corner. No campaign in these 72,000 had a veto with PASS wealth, and the both-fire mass was 0, so the hold formula in that corner is untested."
 },
 {
  "claim": "4b. The error-matched K10 values are computed on development draws only, applied to scored draws, and the statistic equals the installed gate's.",
  "verdict": "confirmed",
  "detail": "- The copy at the package's own value against the installed K10 leg, redrawn on the 12 exact-margin development settings: 0 mismatches of 72,000.\n- Stored scores equal my recomputation, and all six critical values reproduce (for example 200:2 contract 2.274 from a needed 2.273229).\n- At the registered value no calibration setting exceeds its allowed count; one step (0.001) lower exceeds it by exactly 1 in every design and line, so the value is minimal.\n- The count of scores at or above the value equals the gate's PASS count.\n- The scored registration's critical values equal the choice's. Scored rows carry no scores, and line counts on redrawn scored settings match the pack.\nCalibration reads only first-stage development rows. Script: `e6_supp.py`."
 },
 {
  "claim": "4c. The 1/40 line uses unit capitals only at 200 tasks; the deep list is fixed from selection estimates.",
  "verdict": "confirmed",
  "detail": "The unit-capital leg is present exactly when the setting has 200 tasks (30 of 60 smoke rows), and its counts match a direct `score(..., unit_capital=True)`. At 100 tasks `unit_capital=True` changes 0 outcomes. At 200 tasks it changes 2 to 468 of 6,000 verdicts per setting, and the peak mean cost in the smoke was 20.28, in line with the engineer's warning.\n\nThe deep list is built inside `rank()` from first-stage or pooled estimates of the selected map only, and it matched my reference in all 27 cases."
 },
 {
  "claim": "5. The out-of-family suite matches the protocol cell by cell, cannot run without a registration, and nobody has drawn `apex-oof/1`.",
  "verdict": "confirmed",
  "detail": "- **Cells.** My own enumeration from the protocol text gives the same 236 cells (128 / 20 / 32 / 16 / 8 / 16 / 16). The dropped cells are the four concentrated ones at 100 tasks and 3 points with θ/m of 0.5 and 1.5, on A and B.\n- **Populations.** No-change disagreement is 0.0049, 0.0200, 0.0667 and 0.1067; C equals the Beta(0.4, 0.1) quantiles.\n- **Mechanics**, on 3,000 campaigns each from my own generator: observed loss matches θ in 11 cells; concentrated, swap-size and unbalanced tasks behave as specified; intermittent picks k tasks per campaign that vary, with flip rate 0.755; missing rate is 0.0201 and 0.0200, independent of outcome; shared rounds occur at 0.196.\n- **Adapters.** With nothing missing, the K10 adapter equals the K10 leg (0 of 400 differ) and the scalar walk equals the vectorized scorer (0 of 300).\n- **Registration.** Run without one is refused; a real registration from a trial directory is refused.\n- **Traces.** No evidence-named file exists on the machine. All 94 registration files found are on `apex-tuning/3` domains. The only literal uses of the evidence domains are text and a test that expects a refusal. This cannot prove a negative.\nScript: `e7_oof.py`."
 },
 {
  "claim": "6a. Every number is rebuilt from the pack; the spot check is exact; exit codes separate failed checks from failed requirements.",
  "verdict": "confirmed",
  "detail": "The summary takes only the scored pack, the choice inside its registration, and the optional deep and out-of-family packs. `--verify` on an edited results file exits 3. The spot check redrew 13 settings in my smoke and matched 78,000 replications by digest. `verdict()` returns 4 whenever either flag is False and 0 otherwise; an evidence pack that is incomplete or has the wrong counts raises and exits 3. Exception types outside the caught list give a traceback with exit 1: I hit `subprocess.CalledProcessError` when the git objects were unavailable."
 },
 {
  "claim": "6b. Unfavourable results cannot be dropped.",
  "verdict": "corrected",
  "detail": "True for the main scorecard: every cost, cap, directional, endpoint and historical miss is listed by the previous study's own `checks`, and all 144 historical settings are tabled.\n\nNot true for two supplements.\n- The summary exits 0 with the deep and out-of-family entries empty when those packs are simply absent. I ran it that way; the only evidence-specific check is on counts.\n- The coin boundary table can hide a 200-task excess behind a larger 100-task rate (see defects)."
 },
 {
  "claim": "7. End-to-end smoke, throughput, predicted wall time and memory.",
  "verdict": "confirmed",
  "detail": "All phases ran on my own registrations in `run2/`: development, development2 (3 settings), select, scored, deep (0 settings), out-of-family at 60 per cell, every check, and the summary with spot check.\n\nMeasured on 2 workers with another verifier running:\n- Development: 10,299 campaigns/s at 6,000 per setting. The engineer's 13,200/s at 20,000 per setting is consistent with his own log (1.2 M in 95 s).\n- Scored with supplements: 9,665/s, against his 9,850/s.\n- One historical setting at 300,000 campaigns, selected shape with supplements, one worker: 36.4 s (8,233/s, 142 MiB peak) at 100:2 and 46.5 s (6,451/s, 163 MiB) at 200:3. Memory is bounded by the batch.\n\nPredicted on 2 workers:\n- Development: 27 to 35 min.\n- Scored: about 2.8 h.\n- Second stage: from the previous record about 14 of 144 settings are open for slack_stop in expectation (9.5 M draws, about 15 min). With noise and the other candidates, 20 to 40 settings is plausible, so 20 to 45 min.\n- Out-of-family: the missing family runs at 161 campaigns/s per worker, so 320,000 campaigns take about 17 min, plus under 10 min for the rest.\nFour-worker figures are unmeasured by me as well."
 },
 {
  "claim": "8. Formatting, lint, types, tests and frozen files are clean.",
  "verdict": "confirmed",
  "detail": "- `ruff format --check`: 8 files already formatted.\n- `ruff check`: all checks passed.\n- `basedpyright`: 0 errors, 0 warnings, 0 notes.\n- `tests/unit/apex_eval`: 21 passed under the validator; 13 passed and 8 skipped under `.venv/bin/pytest`.\n- `sha256sum -c FROZEN.sha256`: all 99 entries OK.\n- `git status` shows only the untracked new files."
 },
 {
  "claim": "The runtime gate allows only the zlib key to differ and records it.",
  "verdict": "confirmed",
  "detail": "Read in `apex_eval.runtime()`. The registration records zlib 1.4 and compares every other key with `centered_environment.json`. Changing that file in the copy is refused. zlib affects only the compressed bytes; all digests are over canonical JSON."
 }
]

## defects

[
 "`bench/apex_summary.py`, `coin()`, the `boundary_maximum_rates` table. For each layout it takes the setting with the largest raw rate across 100 and 200 tasks and prints that setting's bound. A 200-task setting over 1/72 (PASS) or 1/50 (BLOCK) is hidden whenever a 100-task setting has a larger rate under 1/40. On my smoke pack: `whole_round` PASS is reported as 0.0143 against 0.0250 (ratio 0.57) while a 200-task setting sits at 0.0134 against 0.0139 (ratio 0.97); `mixture50` PASS is reported at ratio 0.75 while 200 tasks is at 0.89. Fix: split the table by task count or design, or take the maximum of rate over bound, and list every setting above its bound.",
 "`bench/apex_summary.py`, `main()` and `summary()`. The deep pack and the out-of-family pack are optional even for an evidence pack. With both files absent the summary writes those two entries as empty and exits 0 (I ran this in `run4/`), including when the choice's deep list is non-empty. A registered supplement can therefore be left out without any signal. Fix: for evidence, exit 3 when the choice's deep list is non-empty and the deep pack is missing, or when the out-of-family pack is missing; or record an explicit list of missing supplements. Also compare the out-of-family registration's choice digest with the scored choice, which is not checked today.",
 "`bench/apex_eval.py`, `ROOTS`. `bench/apex_summary.py` is pinned by no registration. In the tamper test a changed summary file left `check` at \"Verified\" and let a run start. This file computes the pass flags, every reported table and the exit code, so it can change after the scored draws without a refusal. Fix: add it to `ROOTS` before the development registration. Pins are by path, so there is no import cycle.",
 "`bench/APEX_PROTOCOL.md` against `bench/apex_select.py` and `bench/apex_eval_paths.py`. The code registers readings the protocol does not state: (a) second-stage draws on a domain `apex/1/development2` with its own registration, round and seed, where the protocol names only `apex/1/development` for selection; (b) the 0.60-point band applied to the first-stage estimate, not the bound; (c) second-stage draws only for candidates with first-stage peak at most 19.75; (d) one pooled bound with no split for the two looks. Fix: an amendment stating all four, written before the development registration. It has to come first because the protocol file is pinned, so any later edit blocks development2, scored and deep."
]

## missed

[
 "The protocol file is pinned by hash, but the protocol says dated sections are added in order. Any section appended after the development registration makes `check` fail on every earlier pack and blocks the later phases (my tamper test on `APEX_PROTOCOL.md` was refused). Results and later notes must go in a separate file until the summary is written.",
 "There is no replication check on the development or development2 pack; the spot check covers only the scored pack. A development pack with edited counts and a recomputed digest verifies. Selection depends on these packs, so an independent full rerun of development (about 30 min) before scoring is the only check.",
 "Float digests are machine-dependent. This container already differs from the previous pack's stored bounds in the last digit of scipy's exact binomial bound. `apex_summary --verify` compares a digest of floats and the spot check compares stored float sums for the coin, so all phases, checks and the summary should run on this container.",
 "Randomness is accepted at any even length from 32 hex characters. drand's value is exactly 64; an evidence run should require that length. The value itself cannot be checked offline.",
 "In the missing-arm family the two policies and K10 are treated differently, and the protocol is silent. Policies receive a missing outcome as None and complete it adversely; K10 receives it as an infrastructure error. In my 200-campaign sample both policies decided 0 of 200 (about 7.3 launches) while K10 passed 56. This will be reported as a large loss and needs an owner decision in the same amendment.",
 "The coin's hold formula under a monitor veto is untested: none of my 72,000 smoke campaigns had a veto with PASS wealth.",
 "Exceptions outside the caught list (for example `subprocess.CalledProcessError` from the git panel loader) end with a traceback and exit 1, not \"Refused\" and 3.",
 "My equivalence runs used the first source of each setting class (4 of 18 sources). Throughput on 4 workers is unmeasured by me as well."
]

## recommendation

Do not register yet. First make three small changes in the harness: fix the coin boundary table, make the summary refuse an evidence run with a missing deep or out-of-family pack, and add `bench/apex_summary.py` to `ROOTS`. Then write an amendment to `bench/APEX_PROTOCOL.md` covering the second-stage domain and seed, the estimate reading of the 0.60-point band, the contention rule, the pooled bound and the missing-outcome treatment in the out-of-family suite.

After that, freeze every `apex_*` file, the lock and the protocol, re-run `tests/unit/apex_eval` with ruff and basedpyright, and register development. From then on nothing pinned may change, the protocol file included, until the summary is written. Run every phase, check and the summary on this container, and consider an independent rerun of development before scoring.

The draws, the K10 leg, the inference, the selection rule, the pins and the resume need no change.
