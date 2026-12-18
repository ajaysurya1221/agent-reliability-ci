# PR 96 and the low-disagreement frontier

Independent review of PR #96 (`codex/low-frontier`, head `c583e2cf`, stacked on PR #95) and research toward making ARCI the state of the art on low-disagreement workloads, while keeping exact anytime validity and the pathwise 20K + 60 launch guarantee.

Date: 18 December 2026. Nothing in the repository or on the pull request was changed. No registered selection, confirmation or beacon command was run, the selection index was never derived, and nothing was tuned on evaluation draws.

**Labels.**
- **PROVED**: a proof is given here or was checked line by line.
- **CERTIFIED**: exact rational or outward-rounded integer computation (the PR's own code where stated).
- **COMPUTED**: deterministic floating-point enumeration, dynamic programme or linear programme.
- **SIMULATED**: Monte Carlo, ± one standard error across streams.
- **CONJECTURED**: a judgement that is not established.

"Oracle" means the analyst knows the true workload law. A search over null laws only lower-bounds a supremum.

## 0. Bottom line

1. **PR #96: merge only as a research record, after two fixes.**
   - **Mathematics.** Two independent reviewers re-derived every validity claim. The one-round certificate also survived computational attacks without a counterexample.
   - **Implementation.** The screen scored the registered policy: 679,680 exact-against-vectorized comparisons found 0 mismatches.
   - **Rejection.** The rejection of hybrid stands.
   - **Fixes before merging.** Fix the unsupported claim that the beacon's BLS signature was verified. Restore zero-skip CI: after merge, main CI silently skips 43 of the 82 frontier tests (§2).

2. **The B/200/2 BLOCK guard failure was a coin flip, and it was predictable.**
   - **Odds.** Hybrid's true deficit against ledger Apex is −0.95 ± 0.04 pp (16 fresh development indices), within 0.05 pp of the −1 pp line. The screen therefore failed it with probability about 41–48%. Development showed only 0.087 pp of slack, on one post-selection index.
   - **Cause.** About three quarters of the deficit (71–89% across replicates) is short-deadline retirement. A premium on the retirement price makes the low route abandon slowly developing BLOCK campaigns when the bank is low.
   - **Not the cause.** The wager strand proposed per-task history centering. Its evidence came from a simulator bug, and adding it costs 0.3–2.1 points on these workloads.
   - **Fix.** In development simulations, a minimal, exactly valid change ("waive200noisy") cuts the deficit to −0.53 ± 0.07 at a 0.75× cost of −0.03. Adding a gentler noisy BLOCK stake beats Apex by +0.29 ± 0.09, about level with K10 (§5). Both designs were informed by the screen and need a fresh registration.
   - **The guard itself was badly placed.** It was stricter than the incumbent: PR #95 trails Apex by 2.04 pp on that cell. It also missed two larger regressions: B/100/2 at −2.5 to −2.8 pp and D/100/2 at about −1.5 pp.

3. **The 0.75× deficit is K10's extra error plus policy inefficiency, offset by sequential headroom.**
   - **Terms (pooled).** α costs −7.8 points: K10's false PASS is 1.2–2.4 times ARCI's per-cell α, and 2.0–2.4 times 1/72 at the 200-task cells. Policy inefficiency costs −7.7. Sequential headroom earns back +12.1.
   - **Single-parameter tuning does not help.** All 15 single-parameter changes lose (SIMULATED, deficit strand; not re-run by a referee).
   - **At matched error.** Hybrid (rejected research code) leads K10 held to ARCI's α by:

     | Panel or cell | Lead (points) |
     |---|---:|
     | Dedicated panel | +4.6 |
     | Single-design panel | +3.7 |
     | Dedicated 0.75× | +5.8 |
     | D/200/2 0.75× | +8.6 |

     It is level on embedded (+0.16; −0.67 at 0.75×). Even at matched error it trails at four 1.25× BLOCK cells, by 1.5–4.5 points.

4. **Embedded workloads lose because of one routing gate, not because of the ceiling or the ledger.**
   - **The gate.** It requires five stable history flags. Only 27% of targets reach the better local route that way, although 95% are compatible.
   - **A fix that may fit the per-law cost rule.** Lowering the requirement to 3 flags gives +2.5 points. It is borderline under the rule.
   - **A fix beyond the rule.** Removing the requirement gives +4.5 points, +2.1 over raw K10 (fresh draws). That breaks the per-law ≤ 20-launch qualification rule (not the 20K + 60 contract), so it is your decision (§4).

5. **The evidence-preserving wager (RESERVE) is exactly valid and worth a fraction of a point.**
   - **Validity.** It survived two independent computational attacks, one with a positive control showing the search had power. Four reviewers re-derived it independently.
   - **Value.** In an exact replica of the direct path, under the ledger in homogeneous streams, it gains +0.68, +0.21 and +0.14 points on D/200/2 0.75×, B/200/2 0.75× and B/200/2 1.25×. It neither rescues the guard nor closes the 0.75× gap.
   - **What it exposed.** The certified cone overprices gain-aware events, by up to about 1.7× at small n. At 200 tasks only an upper bound exists: 1.76–6.27× depending on the event (median 3.8×).
   - **What was refuted.** One "exact pricing" arm built to exploit this was itself invalid (§6).

6. **Achievable limits (§8).** For an oracle allowed coins, limits are now bracketed to within 1.6–2.1 points. Coin-free designs remain 5.2–5.7 points below the ceiling, no ceiling for deterministic tests exists, and blind designs lie further below.
   - **D/200/2 0.75× at K10's spend.** No known exactly valid 1:1 design matches raw K10. The ceiling, 36.79, is only 0.36–0.66 above K10's 36.13–36.43, and the best valid oracle, even with coins, reaches 35.05. A blind design would need 98–99% of the ceiling (CONJECTURED impossible).
   - **B/200/2 0.75×.** Reached so far only with coins, and only by an oracle: 23.34 against 22.06–22.54. No coin-free design known reaches K10's model value (22.5) at any spend up to 20 rounds; the best reach 22.0–22.2. Whether one can is open.
   - **The BLOCK guard cell.** Reachable without coins.
   - **Fixed 10-round horizon.** No valid test reaches K10 at D/200/2 or B/200/2 0.75×: the ceilings are 23.58 and 15.15 against 36.13 and 22.54.

7. **The fundamentally different levers are mostly your decisions (§7).**

   | Lever | Value | Validity condition | Status |
   |---|---|---|---|
   | Unforeseeable coins (random final verdicts and fair wealth lotteries) | Up to +3.5 to +4 points for an oracle, from coins and cone payoff shape together | Coins revealed only after the data are sealed; a foreseeable coin allows up to 7.3% false PASS against 1.4% | Owner decision |
   | Two new runs per old run | D at 20 launches: +4.2 with a terminal coin (37.03%), +3.5 coin-free (34.36%, below K10). B: −0.5 | Null restated per run | Contract change |
   | State-wise LP-optimal cone payoffs, with retirement re-optimized | Main candidate in-contract lever. Reaches 95% / 93% of the 200/2 ceilings, but only with coins; coin-free value unmeasured | Cone certificate; the 95% / 93% figure also needs coins | Prototype and measure |
   | Conditioning on discordant pairs | Power at most α | — | Refuted |
   | Baseline reuse | — | Invalid under the contract | Not usable |

8. **Next engineering cycle (§9).**
   - **In-contract work, in order:**
     1. the BLOCK-side fix and a retirement-aware BLOCK stake;
     2. the embedded gate;
     3. a coin-free cone-LP prototype;
     4. RESERVE as an exact-rational module;
     5. an offline certified edge-family pricer.
   - **Process fixes before the next registration:**
     - powered guards;
     - a scoreboard that reports raw K10, K10 at ARCI's α, launches, and each policy's fraction of its certified ceiling.
   - **Owner decisions to put on the table:**
     - coins;
     - the per-law cost rule;
     - 2:1 allocation;
     - the guard definition (its anchor, and guarding every 2-point 1.25× BLOCK cell).

## 1. Where ARCI stands against K10 on low-disagreement workloads

**Who competes.** Released ARCI (v2) is far behind on these panels: 24.5% on the dedicated panel against K10's 42.4%. The competing designs are research code: PR #95 (draft) and hybrid (rejected). The groups below cover those designs and their proposed fixes. Each fix must still be confirmed in a fresh registration, because the screen cannot be cited as evidence for anything designed after it.

| Group | Panel or cell | Evidence |
|---|---|---|
| **Already ahead of raw K10** | Dedicated panel | Hybrid 43.40 vs 42.35; PR #95 42.73 (screen) |
| | Single-design panel | Hybrid 42.50 vs 42.28 (level to slightly ahead) |
| **Ahead at matched error** (K10 held to ARCI's α) | Dedicated and single-design panels | +3.7 to +4.6 overall, +4.7 to +5.8 at 0.75×; 19 of 24 dedicated cells (§3.4 and table below) |
| **Winnable within the current contract** | B/200/2 1.25× BLOCK (guard cell) | waive200noisy + noisy stake ×0.9: +0.29 ± 0.09 over Apex, about level with K10 (§5.4) |
| **Possibly winnable within the contract** (CONJECTURED; no design tested) | B/100/2 and D/100/2 1.25× BLOCK | Trail Apex by 2.5–2.8 and about 1.5. A 100-task analogue of the fix is needed |
| **Winnable only with your decision** | Embedded panel | Gate 0 gives +2.1 ± 0.3 over raw K10 but breaks the per-law ≤ 20 cost rule. Gate 3 alone is about level with raw K10 (−0.4 to 0.0, depending on the replicate) and is borderline on the rule (§4) |
| | B/200/2 0.75× (−5.07) | Reached so far only with coins, and only by an oracle |
| **Not yet shown winnable within the contract** | Pooled dedicated 0.75× (−1.96) | Needs 84% of the ceiling against 78% today. The coin-free cone-LP value is unmeasured. At the 200/2 cells an oracle with coins reaches 93–95% |
| **Not reached by any known 1:1 design** | D/200/2 0.75× at K10's 20 launches (−5.10) | Ceiling 36.79 vs K10 36.13–36.43; best valid oracle 35.05 (CONJECTURED out of reach for blind designs). Needs about 21–21.5 launches for an oracle with coins (25–26 coin-free). 2:1 allocation and a different α split beat K10 only together with coins |
| **Out of reach for any valid test** | D/200/2 and B/200/2 0.75× at a fixed 10-round horizon | Ceilings 23.58 / 15.15 vs K10 36.13 / 22.54 (other cells not computed) |

### Per-cell scoreboard (dedicated screen panel, descriptive; 14,400 campaigns per cell)

Quarter 2 = 0.5×, 3 = 0.75× (correct answer PASS), 5 = 1.25× (correct answer BLOCK). "K10 at α" is K10 refitted to ARCI's error rate on the cell's own tilted witness (SIMULATED, deficit strand). Sources: `deficit/screen_cells.json`, `deficit/k10_matched_200000_600000.json`.

| Cell | Hybrid | PR #95 | Ledger Apex | Raw K10 | K10 at α | Hybrid − raw K10 | Hybrid − K10 at α | K10 false rate (raw) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| D/100/2 0.5× | 72.69 | 73.67 | 59.92 | 69.90 | 61.03 | +2.79 | +11.66 | 4.00% |
| D/100/2 0.75× | 20.64 | 20.55 | 14.30 | 23.45 | 17.23 | −2.81 | +3.41 | 3.97% |
| D/100/2 1.25× | 12.25 | 12.79 | 13.87 | 11.35 | 16.06 | +0.90 | −3.81 | 1.40% |
| B/100/2 0.5× | 43.90 | 44.12 | 39.51 | 43.84 | 41.21 | +0.06 | +2.69 | 2.99% |
| B/100/2 0.75× | 12.32 | 12.16 | 9.83 | 14.35 | 12.68 | −2.03 | −0.36 | 2.96% |
| B/100/2 1.25× | 7.21 | 7.56 | 9.22 | 9.36 | 11.75 | −2.15 | −4.54 | 1.76% |
| D/100/3 0.5× | 91.01 | 91.38 | 81.14 | 87.46 | 82.57 | +3.55 | +8.43 | 3.89% |
| D/100/3 0.75× | 32.40 | 30.98 | 23.03 | 32.25 | 25.74 | +0.15 | +6.66 | 3.86% |
| D/100/3 1.25× | 23.51 | 23.95 | 19.58 | 18.04 | 23.48 | +5.47 | +0.03 | 1.45% |
| B/100/3 0.5× | 74.26 | 72.99 | 62.36 | 69.59 | 66.57 | +4.67 | +7.68 | 3.02% |
| B/100/3 0.75× | 22.15 | 21.05 | 16.90 | 22.02 | 19.82 | +0.12 | +2.33 | 3.01% |
| B/100/3 1.25× | 14.62 | 15.01 | 15.44 | 14.10 | 17.95 | +0.53 | −3.32 | 1.72% |
| D/200/2 0.5× | 92.76 | 92.33 | 83.16 | 91.89 | 83.39 | +0.88 | +9.37 | 3.48% |
| D/200/2 0.75× | 31.33 | 28.98 | 21.42 | 36.43 | 22.75 | −5.10 | +8.57 | 3.39% |
| D/200/2 1.25× | 25.71 | 26.35 | 24.04 | 21.66 | 24.52 | +4.05 | +1.19 | 1.60% |
| B/200/2 0.5× | 72.15 | 67.01 | 63.51 | 72.01 | 60.23 | +0.14 | +11.92 | 2.76% |
| B/200/2 0.75× | 16.99 | 15.33 | 13.42 | 22.06 | 14.94 | −5.07 | +2.05 | 2.75% |
| B/200/2 1.25× | 15.07 | 14.26 | 16.31 | 16.40 | 16.58 | −1.33 | −1.51 | 1.91% |
| D/200/3 0.5× | 99.31 | 99.26 | 97.17 | 98.65 | 96.51 | +0.66 | +2.79 | 3.22% |
| D/200/3 0.75× | 54.35 | 50.82 | 38.85 | 52.02 | 37.28 | +2.33 | +17.08 | 3.19% |
| D/200/3 1.25× | 48.54 | 48.53 | 33.84 | 35.10 | 37.58 | +13.45 | +10.96 | 1.63% |
| B/200/3 0.5× | 94.88 | 93.78 | 91.22 | 92.38 | 87.51 | +2.51 | +7.37 | 2.75% |
| B/200/3 0.75× | 32.96 | 32.04 | 28.00 | 36.25 | 26.47 | −3.29 | +6.48 | 2.79% |
| B/200/3 1.25× | 30.70 | 30.62 | 25.49 | 25.88 | 27.96 | +4.83 | +2.74 | 1.83% |

**Reading the table.**
- **Against raw K10.** Hybrid wins 17 of 24 cells. All seven losses are at margins close to the line: five at 0.75× and two BLOCK cells at 1.25× (B/100/2 and B/200/2).
- **Against K10 at ARCI's α.** Hybrid wins 19 of 24. The five losses are four 1.25× BLOCK cells (D/100/2, B/100/2, B/100/3, B/200/2) and B/100/2 0.75× (−0.36).
- **The BLOCK side is a real weakness.** At 1.25× K10's false BLOCK rate (1.4–1.9%) is below ARCI's (2.5% at 100 tasks, 2% at 200), so K10 has no α advantage there. Losing those cells is policy, mainly retirement (§5). Hybrid also trails ledger Apex on the same four BLOCK cells.

**Why "win every eval against raw K10" is not on offer.** On the 0.75× cells K10 buys part of its power with a false PASS rate of 2.75–3.97%. That is 2.0–2.4 times 1/72 at 200 tasks and 1.2–1.6 times 1/40 at 100 tasks, and K10 has no anytime or composite guarantee. As far as is known, a gate that keeps exact validity can match it on the hardest 200-task, 2-point cells only by spending more, by randomizing, or by changing the contract. The BLOCK-side losses, by contrast, are fixable within the contract. The scoreboard ARCI should publish shows raw K10, K10 held to ARCI's error rate, launches, and each policy's fraction of its certified ceiling.

### How this research was done

- **Investigators.** Six independent investigations ran in parallel on a read-only checkout of PR #96:
  - the PR review;
  - the RESERVE wager;
  - the 0.75× deficit and embedded workloads;
  - the BLOCK guard;
  - new approaches and exact limits;
  - the literature.
- **Referees.** Six adversarial referees then attacked the investigations: review, citations, validity, limits, simulations, and the guard root cause. Each reproduced key numbers with independent code and new private seeds.
- **Fact-check.** Three fact-checkers checked every number against its source and checked the logic and proofs.
- **Seeds.** All new simulations used private numpy seeds or `study.py` development indices never used before (1001–1203, 2001–2205, 40961–40976). The selection index was never derived.
- **Published evidence.** It was read descriptively only.
- **Corrections.** Where a referee corrected an investigator, this report uses the corrected value and says so.

## 2. PR #96 review

### 2.1 Verdict

Merge PR #96 only as a research record, after the required fixes below. Keep `qualified=false` and `live_authorized=false`. The rejection of hybrid stands: the screen ran as registered and the candidate missed a registered check. Do not rescue, retune or re-screen hybrid on the screen draws.

Nothing in the mathematics blocks the merge. Two documentation and CI items should be fixed before it: the unsupported BLS verification claim, and the loss of zero-skip CI once the PRs close.

### 2.2 Mathematics (PROVED; the one-round certificate also attacked by computation)

The investigator and the referee re-derived every validity claim independently and found no gap.

| Claim | Where | Verdict |
|---|---|---|
| One-round certificate: for a table in the cone (f(L+1,G) + f(L,G+1) ≤ 2f(L,G), f(L+1,G+1) ≤ f(L,G), directional monotonicity), the maximum null expectation equals the maximum over 1 + μ(n−μ) shifted binomials | `PAYOFF.md`, `payoff.py:32-82` | PROVED. Within-pair coupling is covered because each task's law is an arbitrary 3-point law. Both inequalities are enforced up to the edges L+G = n−1 and n−2 (`payoff.py:44-53`). |
| The two inequalities are load-bearing | — | COMPUTED. Tables in the cone never exceed the certificate (worst +2.6e-12 and +2.3e-11 in two independent attacks, n ≤ 7 exhaustive or multistart, n = 100/200 adversarial). Tables that break one inequality exceed it in 11 of 19 and 30 of 50 controls, by up to +474% and +830%. |
| 301 pinned prices, least majorant, dyadic exactness | `payoff.py:150-279` | PROVED (least majorant, monotone, dyadic-exact; `payoff.py:150-168`); CERTIFIED (the 301 prices, re-run: "All terminal payoff prices verified"). |
| Controller predictability, capital hand-off, per-direction adverse completion, quantization never binding | `online.py:102-151`, `control.py:118-129` | PROVED. |
| History routing is measurable; per-campaign bounds 1/40, 1/72, 1/50 hold for every history | `online.py:46-59, 154-205` | PROVED; the history bit matched `draw.build` on 28,320 fresh campaigns. |
| Pathwise ledger: ≤ 20 + c launches per campaign, ≤ 20K + 60 in any K-window | `launch_ledger.limit`, `online.py:190-201` | PROVED. Screen accounts: prefix ≤ 0, window ≤ 60, debit ≤ 41. |
| `BOUNDS.md` adaptive certificate | `BOUNDS.md:75-147` | PROVED logic; `--check` reproduces byte for byte. It is an oracle relaxation that also relaxes the ledger, not an achievable rate. |
| RESERVE wager | `design/RESERVE.md`, `reserve.py` | PROVED valid (§6). |
| README cost follow-up (permutation bound min(1, Nq/(N−16)), binomial domination, Hoeffding range 38, 17-way union) | `README.md:132-158`, `cost_probe.py:63-110` | PROVED within its stated scope (uniformly random chronologies). Position 364 recomputes to 19.953 launches. |

Two small engineering caveats, neither affecting the screen:
- `Stream.step` (`online.py:181-205`) bills nothing if `run` raises mid-campaign. A caller that catches the exception and continues would leave launches unbilled. The class is research-only and the pilot stops on any interruption.
- `_bet` (`online.py:62-70`) reads stake 0 as "last terminal event". Stake 0 occurs only at horizon 0, which `tables.choose` never reaches.

### 2.3 Implementation (COMPUTED)

- `ruff format --check`, `ruff check`, strict `basedpyright` (0 errors) and `sha256sum -c FROZEN.sha256` pass. Nothing under `src/` changed.
- 82 frontier tests pass in 18–21 s (both reviewers). 205 pass including the eight other modified test files (investigator; not re-run by the referee).
- payoff, tables, `bounds --check`, `bounds_k10 --check`, report, portfolio, publication, the selection audit (exit 4 for the registered miss), `two_rounds` and `horizon` reproduce byte for byte (investigator). The referees re-ran payoff, tables, `bounds --check`, `two_rounds`, `horizon` and portfolio.
- **New check:** the screen's tapes were produced by the vectorized float path (`paths.py`) for every non-edge row, while the in-run audit replays only one row per 2,000-campaign chunk. The referee compared `draw.build` against scalar `online.run` for every row and every deadline from 9 to 20, on both paths: 28,320 fresh campaigns over 240 laws, 679,680 comparisons, **0 mismatches**. The screen scored the registered policy.
- **CI gap after merge.** `low-research.yml` now runs only on pull requests into two research branches, and the push trigger was removed. In the main CI environment (no numpy), 43 of the 82 frontier tests are skipped silently, including all of `test_controller.py`, `test_grid.py`, `test_released.py` and `test_report.py`.
- `tests/unit/conftest.py` patches `sum` with `math.fsum` on Python 3.11 to match 3.12's Neumaier summation in four hashed scripts. fsum is correctly rounded, not Neumaier; it is a pragmatic patch, and np.float64 inputs bypass it.
- `test_plan_change.py` fixes a previously vacuous test (good), but it is a production-path test change inside a research PR.

### 2.4 Experimental design

- **Registration before randomness is consistent with the archived record.** The lock commit's frontier inputs are byte-identical at HEAD, and all 159 PR #95-pinned inputs hash-match. Branch creation (18:15:33Z) precedes drand round 6736682 (18:18:00Z) by 147 s. The guard and its 144-decision tolerance were preregistered (`SELECTION.md:60`, `report.py:265`) and applied exactly. Recount: 2,170 vs 2,348, a shortfall of 178.
- **Not independently verifiable offline:** the branch-creation event and the two-service beacon match are self-archived. The claimed BLS verification of round 6736682 has no committed artifact; `beacon/README.md` and `proof.json` cover rounds 6735523 and 6735536 only.
- **Development and screen are disjoint** (indices 1–3 versus the 256-bit token). No post-screen choice was found to use screen draws. Post-screen work (`portfolio.py`, RESERVE) reads only hash-pinned development files and working laws.
- **Forking paths are unauditable.** The fixes after index 1 (`small_mix`, `volatile_scale`, `block_bonus`), and the `recovery` knob, were cell-specific, and the index 1–2 receipts and `screen.py` sweep logs are not archived. Index 3 also confirmed the stress fix, so its estimates are post-selection. The 16 other contrasts agree closely between index 3 and the screen (for example +0.652 and +0.674), so there is no sign of broad overfitting; the bias mattered only on the near-binding guard.

### 2.5 Conclusions in the PR

All headline numbers recompute exactly from the evidence JSON (the review's and the referee's independent code agree): dedicated 43.404 / 42.730 / 37.563 / 24.466 / K10 42.351; single design 42.495 / 41.500; embedded 38.981 / 37.549 / 37.533 / K10 41.764; dedicated 0.75× 27.891 / 26.488 / K10 29.854; D/200/2 0.75× 31.326 / 28.979 / K10 36.431; B/200/2 0.75× 16.993 / 15.326 / K10 22.062 (README 22.063, half-up rounding); B/200/2 1.25× 15.069 / 14.264 / Apex 16.306 / K10 16.403. Totals: 18,706,282 launches over 1,002,496 campaigns.

Overclaims:
1. BLS verification of round 6736682 (`README.md:56-59`, `TUNED_LTM.md:7-8`): not evidenced.
2. "New analytical wager" (`README.md:48`): RESERVE is the standard cash-plus-event mixture applied to the certified cone. Valid, not new.
3. "Certified wagers incorporate gains" (`README.md:70`): in the screened controller the only new gain-aware certificate is the final-round event menu when cap ≥ 9. `soft_pass` is unused.
4. "Design choices used development draws only": plausible, unauditable.

Omissions that change how the rejection reads:
1. **The guard was stricter than the incumbent it protects.** On the guarded cell PR #95 itself trails ledger Apex by −2.04 pp on the screen (2,054 vs 2,348; −1.92 in development). Hybrid beats PR #95 there by +0.81 ± 0.14 pp and released v2 by +7.87 ± 0.27 pp. The per-cell Apex guard is new: PR #95's protocol required only pooled low-cell superiority over Apex (`LOW_PROTOCOL.md:146`). "Keep the incumbent" (`README.md:14`) does not name it.
2. Hybrid spent 15.66 launches per campaign on that cell against Apex's 19.30. Whether the miss is allocation or efficiency is not identified from these three points: PR #95 (14.0, 14.26%), hybrid (15.66, 15.07%) and Apex (19.30, 16.31%) all fit one concave frontier. Section 5 settles it with counterfactuals.
3. The embedded routing counts (12 direct and 16,118 local of 60,416 admissions) are not reported. Local ran on 26.7% of admissions, so hybrid does not "behave like Apex" there (+1.45 pp over Apex, −5.0 pp under local-only, on the screen, descriptive).
4. The "≤ 0.115 pp joint slack" lottery bound (`design/README.md`) covers only fixed lotteries over the seven recorded arms. It says nothing about whether the registered targets were jointly feasible for a new policy.

### 2.6 Findings and required fixes

| ID | Severity | Finding | Where | Fix |
|---|---|---|---|---|
| F1 | Required before merge | BLS verification of round 6736682 asserted, not archived | `README.md:56-59`, `TUNED_LTM.md:7-8` | Commit the raw `verify.cjs` transcript (inputs, exit code, negative controls) and both raw responses, or reword to "SHA-256 binding checked; BLS not independently archived". |
| F2 | Required before merge | Zero-skip frontier CI stops after merge; main CI skips 43 of 82 frontier tests | `low-research.yml:3-6` | Restore a push trigger for the merge target, or state the skips in the README. |
| F3 | Major (process) | No assurance analysis for a near-binding point guard: development slack was 0.087 pp, about 0.4 screen SE | `SELECTION.md:53-66`, `report.py:258-280` | Before locking, require an untouched development replicate predicting ≥ 90% pass for every check, and record the operating characteristic in the lock (§5.1). |
| F4 | Major (design, owner) | The guard is anchored to ledger Apex per cell, ignores spend, and is stricter than the incumbent | `SELECTION.md:3, 60`, `README.md:9-15` | Owner decision: guard relative to the policy being replaced, at matched launches, or with an explicit per-direction budget; and guard every 2-point 1.25× BLOCK cell (§5.5). |
| F5 | Minor | Index-3 estimates are post-selection; index 1–2 receipts and sweep logs missing | `README.md:98-99, 115-121` | Label them, archive the receipts or say they are unavailable. |
| F6 | Minor | Overstated wording | `README.md:48, 70`, `PAYOFF.md:84-97` | Reword as in §2.5. |
| F7 | Minor | Unrelated changes bundled | `ci.yml:57-61`, `test_plan_change.py:694-732`, `conftest.py`, `apex_notes/cost/ledger.py` | List them in the PR description, or split them out. |
| F8 | Hardening | Exception in `Stream.step` leaves a campaign unbilled; no assertion rejects stake ≤ 0 outside the terminal round; equivalence test covers 16 campaigns | `online.py:62-70, 181-205`, `test_controller.py:26-39` | Bill or poison on exception; assert; add a randomized multi-law equivalence test. |

## 3. The remaining 0.75× deficit

### 3.1 Exact decomposition (COMPUTED from CERTIFIED ceilings and SIMULATED K10 error)

The gap to raw K10 on the screen splits exactly into seven terms. The identity is asserted per cell in `deficit/decomp.py`, and the referee recomputed it to within 1e−9.

```
hybrid − K10 = [NP10(α_ARCI) − NP10(α_K10)]   α: K10 is allowed more false PASS
             + [NP10(α_K10) − K10_true]       K10's own inefficiency
             + [K10_true − K10_screen]        K10 sampling on the screen
             + [V(10) − NP10(α_ARCI)]         sequential headroom at 10 rounds
             + [V(9.5) − V(10)]               the discovery launch
             + [V(Ê) − V(9.5)]                spend relative to K10's 20 launches
             + [hybrid − V(Ê)]                policy: distance to the ceiling at own spend
```

NP10 is the CERTIFIED fixed-10-round Neyman–Pearson value against each cell's tilted witness; V(E) is the CERTIFIED sequential ceiling at E mean rounds.

| Term (points) | Pooled 0.75× | D/200/2 | B/200/2 |
|---|---:|---:|---:|
| Gap (hybrid − raw K10) | −1.96 (27.89 − 29.85) | −5.10 (31.33 − 36.43) | −5.07 (16.99 − 22.06) |
| α | −7.84 | −13.35 | −7.67 |
| K10's own inefficiency | +0.48 | +0.74 | +0.25 |
| K10 sampling on the screen | +0.15 | −0.24 | +0.50 |
| Sequential headroom at 10 rounds | +12.14 | +14.28 | +10.40 |
| Discovery launch | −0.92 | −1.06 | −0.58 |
| Spend relative to 20 launches | +1.71 (9.87 rounds) | +2.40 (10.67) | −0.77 (8.89) |
| Policy (hybrid − V(Ê)) | −7.68 | −7.87 (V 39.19) | −7.20 (V 24.19) |
| Efficiency (hybrid / V(Ê)) | 78.4% | 79.9% | 70.2% |
| Efficiency needed to match raw K10 at the same spend | 83.9% | 93.0% | 91.2% |

How to read it:
- **Two large losses, offset by sequential headroom.** α and policy each cost about 7.7 points pooled; anytime-valid sequential testing earns back about 12. The net −1.96 is a small residual of large terms, so "half α, half policy" is a misleading summary. Reversing the order of the decomposition moves the α term by at most 0.4 points (pooled −7.57).
- **α is K10's error rate, not ARCI's weakness.** K10's false PASS on the same witness is 3.39% (D/200/2) and 2.75–2.77% (B/200/2), against ARCI's 1/72 = 1.39%: 2.4× and 2.0× nominally, and 3.1× and 2.7× the 1.09% and 1.03% that hybrid's direct path actually uses (SIMULATED, 300k draws). No exactly valid test can use K10's error rate. At a fixed 10-round horizon no valid test recovers the α term. At the same mean spend, sequential testing more than offsets it in the ceiling (+12.14 against −7.84 pooled), so the remaining shortfall is the policy term.
- **The policy term is measured against an oracle ceiling.** Part of it is the unknown cost of the composite null and of not knowing the law, which no design can recover. Section 8 brackets how much is recoverable.

### 3.2 Where the policy term comes from (SIMULATED, private replay, 400 streams × 432 campaigns, pooled 0.75×)

| Arm | 0.75× correct (mean rounds) | Gap to V at own spend |
|---|---:|---:|
| Hybrid | 28.30 (9.89) | −7.31 |
| Direct route everywhere | 28.40 (9.91) | −7.24 |
| Hybrid routing, deadline always 20 | 30.11 (10.61) | −6.71 |
| Direct route, deadline always 20 | 30.22 (10.64) | −6.65 |

- Routing costs only −0.10 ± 0.02: 98% of 0.75× campaigns already go direct.
- Deadline truncation (19.2% of 0.75× campaigns open with a bank below 21 launches) is worth +1.81, of which +0.59 is efficiency. The "deadline always 20" arms break the ledger (the 0.75× cells would average 22.2 launches), so +1.81 is a reference, not an achievable gain. Only evidence preserved within the deadline is admissible.
- The remaining −6.65 is the direct controller itself: 81.1% (D/200/2) and 75.7% (B/200/2) of the ceiling at deadline 20.

### 3.3 Tuning will not close it

- All 15 single-parameter changes to hybrid (deficit strand; not re-run by a referee) lower the overall score by −0.07 to −3.6 points (retirement price 60–330, stake scale 75–125, mix, volatile scale, BLOCK bonus, recovery, no horizon, no terminal menu; SIMULATED, paired across streams). Lower retirement prices when the bank is full also lose (−0.09 to −0.26). The controller sits at a local optimum and the ledger binds (mean 19.37 of 20 launches).
- Hybrid's +1.36 ± 0.09 gain over PR #95 (private replay; screen +1.40) is mostly the new direct controller (+1.00: horizon-aware stakes +0.25, the gain-aware terminal menu +0.09, stake-blend, scale, price and recovery changes about +0.65), plus the new history bit (+0.26) and the local route (+0.07).
- Hitting 93% / 91% of the ceiling at 200/2 needs a structurally better wager, not parameters. The best valid oracle with coins reaches 95.3% / 93.4% (§8); the best coin-free oracle known reaches about 86% / 77%.

### 3.4 The fair comparison: K10 held to ARCI's error rate

K10 refitted per cell on the same tilted witness (SIMULATED, 600k null and 200k alternative draws per cell; the referee reproduced it with new seeds: D/200/2 error 3.376%, matched power 23.00; B/200/2 2.768%, 15.04). These are law-specific fixed-look yardsticks with no composite or anytime validity, so the comparison favours K10.

| K10 version | All 24 | 0.75× | 1.25× | D/200/2 0.75× | B/200/2 0.75× | B/200/2 1.25× |
|---|---:|---:|---:|---:|---:|---:|
| Raw | 42.36 | 30.01 | 18.87 | 36.19 | 22.56 | 16.23 |
| Nominal 2.5% | 41.62 | 26.27 | 23.50 | 31.07 | 21.31 | 19.09 |
| At ARCI's α | 38.83 | 22.11 | 21.99 | 22.75 | 14.94 | 16.58 |

| Panel (screen) | Hybrid | vs K10 at ARCI α (all / 0.75×) | vs K10 at 2.5% (all / 0.75×) |
|---|---:|---:|---:|
| Dedicated | 43.40 | +4.58 / +5.78 | +1.79 / +1.62 |
| Single design | 42.50 | +3.67 / +4.70 | +0.88 / +0.54 |
| Embedded | 38.98 | +0.16 / −0.67 | −2.64 / −4.83 |
| Embedded, gate 0 (fresh private draws) | 43.95 | +5.1 / +6.0 | +2.3 / +1.8 |

At matched error, hybrid leads K10 on the dedicated and single-design panels and on seven of the eight dedicated 0.75× cells: by 8.6 points at D/200/2 0.75× (31.33 against 22.75) and 2.1 at B/200/2 0.75× (16.99 against 14.94). It is about level at B/100/2 0.75× (12.32 against 12.68). At 1.25× it trails at B/200/2 (15.07 against 16.58) and, by 3.3–4.5 points, at D/100/2, B/100/2 and B/100/3, where K10 has no α advantage (§1, §5).

## 4. Embedded workloads

### 4.1 What "embedded" is

The `outside` section of `study.py`: each stream is one random permutation of all 236 cells of `apex_oof_registration.json`, one campaign each, from an empty ledger. Only 24 positions are scored (`loss_curve`, populations D and B, quarters 2, 3 and 5: the eight designs at 0.5×, 0.75× and 1.25×). The published 16.104 launches averages all 236 campaigns; the scored targets spend 19.03–19.15 (19.15 on the screen).

### 4.2 Diagnosis (SIMULATED, development index 40962 and fresh 40972; referee fresh 2201)

| Suspect | Finding |
|---|---|
| History routing seldom reaches the local route (27.5% of targets) | **The cause.** At targets: direct 0.02%, local 27.5–27.6%, Apex 72.4%, although 94.9% of the targets' own prefixes are compatible. Among targets routed to Apex, the local route would score 45.3% against Apex's 38.8%. |
| The binding gate | The local route needs ≥ 5 stable flags in the last 56 campaigns. Only 27.4% of targets meet it, against 93.5% with ≥ 2 compatible votes. Stable flags occur in 6.9% of campaigns: the history is uninformative, not short (0.8% of targets sit at positions 0–1). |
| Spend or the ledger | **No.** Targets spend 19.03 launches; the bank at targets averages 52.6; 3.6% of targets open with a deadline below 20. A full deadline everywhere adds only +0.43 ± 0.04. |

Proposition (PROVED): when the routing state at a target depends only on history independent of the target's own law, the target's power is at most V(E_target), because V is concave. Uninformative history therefore costs power only through bad routing, never through a lower ceiling. Identifying a target within its own campaign costs only about 0.4 points (oracle local against oracle direct).

### 4.3 Fixes (all valid: routing uses strictly past bits; the ledger is untouched)

| Local-route stability requirement | Embedded gain | Stress positions 363–365 launches | Historical | Dedicated / single |
|---|---:|---|---:|---:|
| 5 (hybrid) | 0 | 19.10 / 18.65 / 18.42 | 0 | 0 / 0 |
| 3 | +2.25 ± 0.14 (referee +2.46 ± 0.14) | 19.97 / 19.67 / 19.20; 4–6 stress positions above 20 at the point estimate (max 20.40) | −0.03 | +0.01 / +0.02 |
| 0 | +4.39 ± 0.18 (referee +4.51 ± 0.18) | 26.33 / 26.61 / 26.26 (referee 25.9 / 26.4 / 26.3) | −0.55 (referee −0.74 ± 0.05) | +0.05 / +0.09 (referee +0.07 / +0.07) |
| Local unless direct | +4.72 ± 0.19 | 27.0 / 27.1 / 27.0 | −0.90 | +0.05 / +0.09 |

- Gate 0 turns embedded from −2.7 to +1.7 against raw K10 (referee: +2.06 ± 0.27), 43.95% against 42.24% on fresh draws. It raises target spend from 19.09 to 20.76 launches (22.15 at the 0.75× targets), and improves stress correctness by +0.95 precisely by spending more there.
- **It breaks the per-law ≤ 20 mean-cost qualification rule** (the 1,084 per-law bounds in `SELECTION.md`), not the 20K + 60 contract. Replays with targets spending 24–25 launches keep the stream mean at 17.2 and pass every prefix and window check.
- Making gate 0 cost-neutral with a higher retirement price gives the gain back (−0.34 at price 450, −4.85 at 600). The gain is spend on quiet, hard targets, which the rule forbids.
- The rule is roster-specific: the registered hybrid already averages more than 20 launches on 29 of the 236 embedded laws (up to 30.7). **Owner decision:** keep the per-law rule (then gate 3, which is borderline on the analytic bound), or rely on the pathwise ledger plus a stream-level cost rule (then gate 0).

### 4.4 Embedded ceilings (CERTIFIED where stated; mean over the 24 targets)

| Per-target budget | All targets | 0.75× targets |
|---|---:|---:|
| 9.5 rounds (per-law ≤ 20 rule) | ≤ 50.76 | ≤ 33.87 |
| 12 rounds | ≤ 54.84 | ≤ 37.92 |
| 20 rounds (fixed-20 Neyman–Pearson, ledger only) | ≤ 58.14 | ≤ 42.10 |
| Raw K10 | 42.36 | 30.01 |

At hybrid's 78–81% efficiency the per-law rule caps embedded 0.75× at about 26–27, short of raw K10's 30. Ledger-feasible spend of about 12 rounds per target supports about 30 (CONJECTURED).

## 5. The failed B/200/2 BLOCK guard

### 5.1 It was a coin flip, and foreseeable (SIMULATED and COMPUTED)

| Source | Hybrid − ledger Apex (pp) | Stream-paired SE |
|---|---:|---:|
| Development index 3 (locked candidate) | −0.913 | 0.166 |
| Screen | −1.236 | 0.220 |
| Fresh development, guard strand (7 indices, 9,800 streams) | −0.959 | 0.065 |
| Fresh, simulations referee (2101–2103) | −1.10 | 0.10 |
| Fresh, root-cause referee (2001–2003) | −0.81 | 0.10 |
| **All 16 fresh indices, inverse-variance pooled** | **−0.95** | **0.04** |

- The registered hybrid sits on the guard line. At the screen's standard error (0.22) it fails with probability about 41% on the pooled estimate (48% on the simulations referee's 13-index pool of −0.99 ± 0.05). The true deficit is beyond −1 pp with probability about 13% on the pooled estimate.
- From index 3 alone the failure chance was already 35–38%. Index 3 was post-selection, so that was optimistic.
- Every other registered check had at least 5.4 SE of predicted slack (4.3 SE predictive; the minimum is mixed q3 against PR #95), so this one guard set the odds of selection at about 50–60%.
- The tolerance (144 of 14,400, i.e. −1 pp on a 16% rate) is a reasonable materiality bound. Registering with +0.087 pp of slack on one post-selection index was not.

| True deficit | −1.00 | −0.96 | −0.913 | −0.80 | −0.64 | −0.50 | 0 |
|---|---:|---:|---:|---:|---:|---:|---:|
| P(fail) at screen size | 50% | 43% | 35% | 18% | 5% | 1.1% | ~0 |

### 5.2 Root cause: short-deadline retirement (SIMULATED, exact potential outcomes)

Each tape row holds every path's outcome at every deadline from 9 to 20, and a campaign's deadline is fixed by the past, so swapping deadlines between arms is an exact counterfactual.

| Component of hybrid − Apex (guard strand order; referee fresh values) | pp |
|---|---:|
| Low-route policy at Apex's deadlines, cap < 20 | −0.531 ± 0.023 (−0.52 ± 0.04) |
| Hybrid draws short deadlines more often (19.4% against 13.5%) | −0.225 ± 0.033 (−0.26 ± 0.05) |
| Low-route policy at the full deadline of 20 | −0.203 ± 0.058 (referees: −0.03 ± 0.11 to −0.32 ± 0.09) |
| Non-direct routes (2%) | −0.019 |

- **Short-deadline retirement is about three quarters of the deficit:** 71–74% in both decomposition orders on the simulations referee's indices, 79% and 89% on the guard strand's and the root-cause referee's (one order).
- Mechanism: the retirement price carries a premium 700·(20 − cap)//11, raising it from 190 at cap 20 to 253–890 at caps 19–9. At short caps the direct route then retires slowly developing BLOCK campaigns after 2–7 rounds. At cap 15 it blocks 6.5% of campaigns against Apex's 13.2%; at cap 20 it is 16.37% against 16.65% (simulations referee's fresh indices: 16.36% against 16.71%).

| Cap | 9 | 12 | 15 | 17 | 19 | 20 |
|---|---:|---:|---:|---:|---:|---:|
| Retirement price | 890 | 699 | 508 | 380 | 253 | 190 |
| Direct BLOCK % | 1.89 | 3.72 | 6.54 | 11.00 | 15.01 | 16.37 |
| Apex BLOCK % | 4.00 | 8.79 | 13.20 | 15.27 | 16.38 | 16.65 |
| Direct mean rounds | 2.2 | 2.6 | 3.4 | 4.9 | 6.9 | 8.0 |
| Apex mean rounds | 7.4 | 8.4 | 9.0 | 9.1 | 9.2 | 9.3 |

- Not the cause: the BLOCK capital (shared by all arms, and K10's false BLOCK is 1.91% < 2%, so there is no α story at 1.25×); PASS-hedged stakes (the BLOCK stake is unhedged); one-sided certified wagers (removing all terminal wagers moves the guard by −0.04); coin tasks (a shared handicap).
- **Refuted:** the wager strand's claim that ledger Apex beats the direct path by about 5 points in homogeneous B streams, and its "missing history centering" diagnosis. Its simulator (`ledger/gen.rows()`) sorted each round's losses onto the same task indices, so Apex, which reads per-task history, saw persistence the law does not contain. With fixed task identities the direct path leads Apex by +3.8 ± 0.3 at 0.75× and trails by −0.4 ± 0.3 at 1.25× (study laws). Any experiment feeding count-sorted rows to Apex overstates it: by 4–9 points in ledger streams and by 9–22 points at a fixed 20-round deadline.

**Reconciliation by a dedicated referee** (SIMULATED; fresh indices 2001–2003, plus exact common-random-number counterfactuals at fixed realised deadlines on 98,835 direct-routed campaigns, whose replica matched the tape with 0 mismatches):
- **The premium is the mechanism.** At fixed deadlines, removing it gains +0.70 ± 0.05 / +0.73 ± 0.05 at the guard cell, all at caps below 20 (+0.57 to +0.66 at B/100/2 and the 0.75× cells). Making the stake tables deadline-blind gains only +0.06 ± 0.03.
- **But the premium allocates budget.** Removed everywhere, the ledger re-spends the saving elsewhere, and the in-stream gain falls to +0.31 ± 0.07 (mixed) and +0.09 ± 0.10 (homogeneous B). A targeted waiver keeps its gain: `waive200noisy` gives +0.47 / +0.45 at fixed caps and +0.46 in-stream.
- **Stream composition does not change the mechanism.** In homogeneous B streams with true task identities, direct − Apex is +10.05 ± 0.43 (0.5×), +3.67 ± 0.36 (0.75×) and −0.46 ± 0.34 (1.25×). The guard-cell gap is smaller there than in mixed streams, not larger.
- **At equal full deadlines the direct kernel is at parity or slightly below Apex** (−0.03 ± 0.11 to −0.28). The deficit strand's "every deadline at 20: hybrid 17.21 against Apex 17.00, would pass the guard" compared a ledger-free hybrid with a ledgered Apex, and a deadline of 20 everywhere breaks the 20K + 60 ledger anyway.
- **History centering is refuted as both cause and fix.** Switching Apex's per-task history offsets (exact zero-sum, valid by AM–GM with a common stake; 600 random checks) into the direct kernel costs:
  - −0.85 ± 0.07 / −0.87 ± 0.07 at the guard cell;
  - −1.13 ± 0.10 at D/200/2 0.75×, −0.31 ± 0.08 at B/200/2 0.75× and −0.63 ± 0.09 at B/100/2 1.25× (mixed streams);
  - −2.07 ± 0.29 at D 1.25× (homogeneous streams).

  The loss_curve tasks are i.i.d. across rounds within their groups, so per-task history adds nothing beyond group membership, and the variance tilt adds dispersion at the direct kernel's larger stakes. Mean-only offsets are never positive (−0.44 to 0.00); full offsets help only at homogeneous B 0.5× (+0.65 ± 0.21). These results are for loss_curve laws; real-data panels with persistent per-task effects were not measured.

### 5.3 Limits (CERTIFIED, simple tilted BLOCK witness, oracle; the B/200/2 and D/200/2 rows re-checked by the referees, the B/100/2 row not re-checked)

| Cell, α | Fixed 9 | Fixed 10 | Fixed 20 | Sequential at hybrid's 7.34 rounds | at Apex's 9.16 | at 20 |
|---|---:|---:|---:|---:|---:|---:|
| B/200/2 1.25×, 1/50 | 15.61 | 16.98 | 30.61 | ≤ 22.80 | ≤ 25.36 | ≤ 30.61 |
| B/100/2 1.25×, 1/40 | 11.15 | 11.92 | 19.43 | ≤ 13.52 (4.93) | ≤ 17.14 (8.9) | ≤ 19.43 |
| D/200/2 1.25×, 1/50 | 23.01 | 25.16 | 45.53 | — | ≤ 35.31 (9.06) | ≤ 45.53 |

K10 at BLOCK: false BLOCK 1.91% (referee 1.913 ± 0.025%), power 16.17% (16.00 ± 0.07), about 95% of the 10-round ceiling. Usable headroom at Apex's spend is about 19.2 coin-free and 23.3 with coins, against 16.3 achieved.

### 5.4 Guard-safe designs (SIMULATED, fresh development indices; validity PROVED: they change only the retirement score, a stopping time, and the predictable common BLOCK stake; the deadline map and settlement are untouched)

| Design | Guard gain over base | Guard level (hybrid − Apex) | 0.75× change (q3 vs PR #95 stays ≥ +1?) | Overall | Guard-cell launches | P(fail) at screen size |
|---|---:|---:|---:|---:|---:|---:|
| Base (registered hybrid) | — | −0.95 ± 0.04 (16 fresh indices) | — | — | 15.73 | ≈ 41–48% |
| **waive200noisy** | +0.50 ± 0.03 (four independent runs: +0.485, +0.464, +0.464, +0.497) | −0.53 ± 0.07 (−0.45 to −0.60 across replicates) | −0.029 ± 0.004 (+1.35: yes) | −0.015 | 16.18 | 1–5% |
| waive200noisy + noisy BLOCK stake ×0.9 | +1.38 ± 0.06 (+1.58 on its selection index) | **+0.29 ± 0.09** | −0.084 ± 0.007 | −0.05 (exploratory index) | 17.55 | ≈ 0 |
| waive200 (all BLOCK-leaning states) + stake ×0.9 | +1.74 ± 0.06 | +0.91 ± 0.10 | −0.23 (+1.12) | −0.10 | — | ≈ 0 |

- **waive200noisy:** at n·m = 400, when the prefix is noisy (gains > 0.006·n·t) and the BLOCK continuation value beats the PASS value, charge the full-deadline price. It is the minimal fix, and the only tested fix that keeps its fixed-deadline gain in-stream. Single-design D/200/2 0.75× moves −0.014; single-design B/200/2 0.75× moves 0 to −0.15 (−0.03 ± 0.08 in homogeneous streams); homogeneous D moves by at most 0.05 at every ratio. Embedded targets were unchanged under the broader waive200, whose waived states include waive200noisy's; waive200noisy itself was not run on embedded.
- **Adding the noisy-only ×0.9 BLOCK stake** beats Apex at the guard cell and roughly matches K10 there (Apex 16.31 and K10 16.40 on the screen). It costs 1.8 extra launches at that cell, which the guard strand did not report.
- **The all-states ×0.9 version** costs −1.66 at single-design D/200/2 0.75×; avoid it.
- **Do not pursue:** Apex fallback for all B/200/2 (even with a label oracle: guard +1.00 but B/200/2 0.75× −3.48); Apex whenever cap < 20 (−2.80 overall through ledger feedback); larger block_bonus or BLOCK-value multipliers (3–7 extra launches per campaign for ≤ +0.25); RESERVE as the fix (+0.14 ± 0.09 at this cell).
- The right long-term fix is a retirement-aware BLOCK stake dynamic program (re-solve the q = 5 noisy BLOCK table with the retirement price inside the DP) rather than a post-hoc ×0.9 multiplier.

### 5.5 The guard covered the wrong cells

- **B/100/2 at 1.25× trails Apex by −2.5 to −2.8** (SIMULATED: −2.46 ± 0.08, −2.61 ± 0.10 and −2.77 ± 0.10 in three independent replicates; screen −2.01, descriptive). In the guard strand's −2.46, −1.91 is at full deadline.
- **D/100/2 at 1.25× trails by about −1.5** (development −1.46, screen −1.62, descriptive).
- Neither cell was guarded. Both are larger regressions than the one that failed. At B/100/2 the full-deadline retirement dominates, so its fix is a 100-task analogue of the stake and retirement change.
- **Recommendation:** guard every 2-point 1.25× BLOCK cell (or a pooled BLOCK average) against the policy actually being replaced, with powered tolerances (§9).

## 6. The evidence-preserving wager (RESERVE)

### 6.1 Validity: PROVED, and attacked hard

The RESERVE round factor is (t + (1−t)M(L,G))/w, where M is the least cone majorant of a nested tiered target T = I(A) + c·I(B \ A), C is its maximum null expectation (attained on shifted binomials) and t = (w − C)/(1 − C). It equals (t/w)·1 + ((1−t)C/w)·(M/C), a convex combination of cash and an all-in event bet, so its null mean is at most 1, with equality at the extremal shifted binomial.

Two independent computational attacks found no counterexample, and the review strand re-derived it:
- **Investigator:** 170 tables at n ≤ 7 with exact rational laws, 73 tables at n = 100/200 against 400 adversarial laws each, adaptive two-round adversaries at n = 200 choosing from about 6,400 laws (worst crossing 0.27–0.95 of the Ville bound).
- **Validity referee:** 16,205 distinct nested targets at n = 3–7, about 1.94 M heterogeneous null-law multisets on exact grids, the full extremal edge family at n = 200 (max E/C = 1 + 7e−16), informative missingness with coupled arms, and an exact cooperative policy-plus-adaptive-adversary DP (≤ 0.944·w0). **Positive control:** pricing from the single boundary law Bin(n, μ/n) is violated in 6,017 of 6,098 tables (up to 1.56×) and in the DP (1.21·w0), so the search had power.
- **Review strand (re-derivation):** the floor t is the largest floor for the stated target family.

Scope of the proof: both directions, ties, missing outcomes via per-direction adverse completion, repeated predictable use (lock-in and variance injection across rounds cannot be exploited by products of round-level e-variables), and the Apex-to-low two-capital hand-off. The floor is optimal within the cone, not among all valid payoffs. RESERVE is not wired into `online.run`, `paths.py` or `tables.choose`; an integration must use exact rationals for w, C, t and M, read M at each direction's adverse-completed (L, G), fix the purchase before the round, and mirror it in the integer reference.

It is not new: it is the standard cash-plus-event mixture (a conditional-error, "bet just enough to reach the goal" construction) applied to the certified cone. Its payoff takes as many values as M (405 on the box L ≤ 30, G ≤ 15 at b = 0), so it is not a two-level staircase.

### 6.2 Value: real, small (SIMULATED, exact replica of `online.run(path='direct')` under the real ledger; replica matched `online.run` on 720 + 300 campaigns with 0 mismatches)

| Cell | Investigator (stylised law) | Referee, new seeds | Referee, study laws (fixed task identities) |
|---|---:|---:|---:|
| D/200/2 0.75× | +0.65 ± 0.17 | +0.66 ± 0.14 | +0.68 ± 0.14 |
| B/200/2 0.75× | +0.24 ± 0.09 | +0.18 ± 0.06 | +0.21 ± 0.10 |
| D/200/2 1.25× | +0.67 ± 0.15 | +0.92 ± 0.14 | +0.56 ± 0.14 |
| B/200/2 1.25× | +0.20 ± 0.08 | +0.18 ± 0.08 | +0.14 ± 0.09 |

- Cost: at most +0.014 launches per campaign; wrong-direction decisions unchanged (≤ 0.05%).
- Robust to a misspecified θ within a law family (≤ 0.04 points modelled) and to law shape (study laws above).
- The PR's modelled nine-round gains (+0.21 to +0.59, single direction, known law) reproduce byte for byte, and the wager investigator's independent DP matches to within 0.001 points at equal grid resolution (not re-run by a referee).
- Not measured in mixed or embedded streams; RESERVE acts only on the direct and local routes, so its embedded effect scales with their share.
- **It does not rescue the guard** (+0.14 at the cell) **and does not close the 0.75× gap**.
- With fair wealth lotteries available, RESERVE adds only +0.18 (D) and +0.00 (B) at 9 rounds: most of its modelled value is what a lottery adds to products (COMPUTED, literature strand).

### 6.3 What RESERVE revealed: the cone overprices gain-aware events

- **Why (PROVED).** The cone's two inequalities say f is excessive for the kernels "add a fair loss/gain task" and "add a loss-plus-gain pair". The least majorant is a Snell envelope, and its price is the value of an adversary who may add such tasks adaptively within the round after seeing earlier tasks. ARCI's contract fixes task laws at round start, so the cone price is exact for cone payoffs but conservative for events.
- **Exact one-round prices (PROVED, two independent derivations, checked by enumeration):** for any payoff f(L, G), the null supremum over independent tasks is attained on an 8-parameter edge family: certain losses d_L and gains d_G, plus at most one probability per edge (n_LT tasks on loss/tie, n_GT on gain/tie, n_LG on loss/gain), subject to one linear mean inequality. Unrestricted search at n = 3–4 never beat the family by more than 8.4e−10.
- **Size of the overpricing.** At n ≤ 8 the cone price is up to 1.55–1.66× the true supremum (COMPUTED, near exact). At 200/2, C divided by the best null probability found is a median of 3.8 (range 1.76–6.27), but that is only an **upper bound** on the overpricing, because no certified upper bound on the supremum exists yet.
- **Refuted:** the wager strand's "exact pricing" arm (A2x), which priced events at the best null law *found*. Exact rational boundary laws beat those prices: for PASS b = 0, one certain loss plus 24 loss/gain tasks at P(loss) = 9/16 gives P = 0.050408 against an A2x price of 0.046004, so E[factor] = 1.096; other events reach 1.06–1.29. Its "+1 to +2.7 points" is invalid as computed and over-estimates the true potential by an unknown amount. Worst-case laws are "a few certain losses plus near-fair loss/gain tasks"; both investigators under-sampled them.
- **Engineering route:** an outward-rounded branch-and-bound over the edge family (monotone corner bounds on the continuous parameters, pruning of integer counts, seeded with the variance-injection witnesses), validated by exhaustive small-n enumeration. **Owner trade-off:** exact product prices lean harder on within-round conditional independence across tasks, which ARCI assumes but cannot verify; the cone price stays valid against count-adaptive variance injection.

## 7. Fundamentally different approaches

### 7.1 What the contract allows (PROVED)

- **Completeness.** ARCI's null is rectangular: each round's law is any product law over tasks with the margin constraint, chosen from the past. (It is not fork-convex as the literature strand stated, because mixtures of product laws are not product laws; the result holds through rectangularity and sup over N = sup over conv(N), applied to the round-level hull. RRLK 2022 Thm 14; T'Joens, De Bock & de Cooman 2021 Thm 15.) So every exactly valid test is dominated by a Ville crossing of one wealth process whose rounds multiply by certified payoffs, i.e. round-level conditional e-variables. The recursion reproduces the PR's adaptive example exactly (3/8 against 5/16 pooled).
- **Bellman form.** For a known alternative, V_r(w) = sup{E_P V_{r−1}(g) : g ≥ 0, sup_null E g ≤ w}, with V_0 = 1{w ≥ 1}, or min(w, 1) with a randomized verdict (Ramdas & Manole Cor. 4.1.1).
- **Shape.** When V_{r−1} is concave, the optimal payoff is a monotone staircase in the likelihood ratio against a least-favourable null mixture (Koning 2024, Prop. 2 / Cor. 3, which need concave non-decreasing utility; Thm 1 and Thm 3 give sufficiency only). On ARCI's atomic lattice V is concave only with lotteries or random verdicts. Without coins each state's problem is combinatorial: at n = 2, μ = 1, w = 0.1 the best deterministic event reaches 0.25% against 22.35% randomized.
- **Consequence.** The levers are the shape and pricing of each round's payoff, retirement, and coins. Linear products reach 99.3–99.6% of the per-round KL growth ceiling (PR #95 report, COMPUTED), so variance-adaptive or mixture betting has no growth headroom; finite-horizon gains come from payoff shape.

### 7.2 Approaches ranked

| # | Approach | Validity | Contract | Value (label) | Verdict |
|---|---|---|---|---|---|
| 1 | **Unforeseeable coins:** random final verdict PASS w.p. min(1, W/72) and fair wealth lotteries between rounds | PROVED if each coin is revealed only after the data it acts on are sealed. A coin known when the last bet or stop is chosen gives false PASS up to (1 + ln 72)/72 = 7.33% | **Owner decision** (verdicts become random at the margin) | Oracle cone-LP policy with lotteries and a random verdict: +3.45 (D, 9.5 rounds), +4.05 (B), +3.5 (BLOCK guard cell, 7.33 rounds; a terminal coin alone gives +1.7) over the best coin-free oracle known (COMPUTED). The coin-free cone LP is unmeasured, so coins alone add at most this much; the rest is payoff shape. Makes B/200/2 0.75× reachable against K10 for an oracle | Largest in-principle lever; needs a commit-then-reveal beacon round strictly after the seal |
| 2 | **State-wise cone-LP payoffs, jointly re-optimized with retirement** | PROVED (cone payoffs exactly priced by 785 binomials; verified by the referee, violations ≤ 1e−7) | None | With coins: reaches 95.3% / 93.4% of the ceiling (oracle). Without coins: unmeasured (the "+0.8 without lotteries" figure was computed through a concave hull, so it is not coin-free) | Build a coin-free prototype first and measure it; needs rational rounding and the integer verifier |
| 3 | **2:1 allocation** (two new runs per old run), k routed by the old arm's flip rate | PROVED under a null stated per new-agent run, with replicate runs free of order effects; linear stakes only (PAYOFF and RESERVE certificates do not cover k = 2) | **Contract change** (null per run); ledger-safe with 3 launches per round and cap ⌊(19 + A)/3⌋ | D: 37.03% at 20 launches with a terminal coin, above the 1:1 ceiling 36.79 and above K10; coin-free 34.36%, below both (+3.5 over coin-free 1:1); 2:1 ceiling ≤ 44.10. B: −0.5 at matched launches. Model-dependent: repeats are independent given the task in the cell laws; real agents' repeats are positively correlated, so the gain would shrink | Strongest D lever; test on real repeat correlation first |
| 4 | **Certified exact edge-family pricing** (branch-and-bound) | PROVED in principle (edge lemma); not built | Owner trade-off (relies harder on within-round independence) | Upper bound only; the earlier "+1 to +2.7" used invalid prices | Offline research tool first |
| 5 | **Capital rebalancing** (PASS 1/50, BLOCK 1/72 at 200 tasks) | PROVED | **Owner decision** (published per-direction split in `STATISTICS_CENTERED(_V2).md`, `STATISTICS_SPARSE.md`, `PAIRED_CHANGE.md`) | PASS ceilings about +4.6 (D, 9.5 rounds, simple witness 36.88 → 41.46) and +4.0 (B: 24.98 → 28.99); BLOCK ceiling 22.80 → 19.52 and deterministic oracle −3.0 on the guard cell; false PASS +44% | Only with coins, and only if the guard is redefined |
| 6 | RESERVE and richer cone families (multi-slope majorants with floors, capped products min(1, t + sΠ)) | PROVED | None | +0.14 to +0.92 in-ledger (§6.2); richer families +0.16 to +0.79 more at 9 rounds (COMPUTED, one direction) | Cheap increment |
| 7 | Empirical-Bayes priors and working laws across campaigns, stratified by cluster | PROVED (fixed at campaign start) | None (never fit on evaluation draws) | Robustness, not ceiling: within 0.2–1.3 of the θ-oracle; a wrong θ costs up to 7; about 0 on the registered panels | Use to choose actions, never to price them |
| 8 | Bank-adaptive dual launch price | PROVED (predictable) | None | +0.2 to +1 CONJECTURED; measured bank-aware retirement variants ≤ +0.15 | Low priority |
| 9 | Gain-bonus events (new certified primitive) | PROVED bound (code capped S at 60 instead of 98; no practical effect) | None | +0.03 | Drop |
| 10 | Conditioning on the discordant set | **REFUTED**: any rule valid conditionally on the discordant set (or per-group counts) has power ≤ α (Appendix A5). A rule conditioned only on the total discordant count and checked against three null laws reaches at most 1.88% (D) / 2.03% (B), and only by PASSing on more losses. The absolute margin is exactly the scale conditioning discards | — | — | Drop |
| 11 | Baseline reuse across campaigns | **INVALID** under the contract (old-arm laws may drift; the correct counterexample raises the old agent's current rates by μ/n) | Would need a stationary-reference contract | Up to about 2.2× information per launch in D under that contract | Owner decision only |
| 12 | Pooled multi-round statistics calibrated by binomials | **REFUTED** (3/8 > 5/16) | — | — | Never |
| 13 | Compound e-values across campaigns | Valid for an average-over-campaigns error criterion | Changes the error criterion | Large | Owner decision |
| 14 | Variance-adaptive or mixture betting | Valid | None | No growth headroom (above) | Drop |

### 7.3 Literature that bears on these choices (all opened; citations checked)

- Completeness and Bellman: Ramdas, Ruf, Larsson & Koolen, IJAR 141 (2022) Thm 14; T'Joens, De Bock & de Cooman, arXiv 2008.03133 Thm 15; Ruf, Larsson, Koolen & Ramdas, EJP 28 (2023) (composite Ville); Taga, Oymak & Shekhar, arXiv 2603.19551 (2026) (horizon-aware betting as finite-horizon control).
- Payoff shape and optimality: Koning, arXiv 2409.05654 (e-value Neyman–Pearson lemma); Larsson, Ramdas & Ruf, arXiv 2402.18810 (numeraire); Grünwald, de Heide & Koolen, JRSSB 2024 (GRO e-values); Clerico, arXiv 2412.02640 and 2412.21125 (under moment-only nulls the complete class is affine coin-betting, so ARCI's richer cone exists only because of within-round independence).
- Random verdicts: Ramdas & Manole, arXiv 2304.02611, Thm 4.1 / Cor. 4.1.1 (needs U independent of the data).
- Evidence after near misses: Proschan & Hunsberger, Biometrics 1995; Müller & Schäfer, Biometrics 2001; Koning & van Meer, arXiv 2501.03982 Thm 5. Fischer & Ramdas boosting (arXiv 2410.16076) is a simple-null result; RESERVE is analogous, not an instance.
- Minimax and least-favourable bounds: Elliott, Müller & Watson, Econometrica 2015; Huber & Strassen, Ann. Statist. 1973 (ARCI's null is not capacity-generated, which is why adaptivity costs); McMahan, Gordon & Blum, ICML 2003.
- K10's excess error: the classical anti-conservatism of Wald-type paired tests (Nam 1997; Liu et al. 2002; Sidik 2003). Exact unconditional and restricted-MLE tests fix it only for i.i.d. pairs at a fixed n (Hsueh, Liu & Chen 2001; Suissa & Shuster 1991; Lloyd 2008).
- Budgets: Arlotto & Gurvich, Stoch. Syst. 2019 and Balseiro, Lu & Mirrokni, OR 2023 (adaptive prices; their assumptions differ from a pathwise sliding window); Altman, CMDP Thm 3.8 (guards need per-guard multipliers).

## 8. Achievable limits

### 8.1 How to read the bracket

- **Ceiling.** An upper bound on the power of any exactly valid test with paired 1:1 rounds, PASS at 1/72 or BLOCK at 1/50, mean rounds at most b and at most 20 rounds. It allows an oracle that knows the true workload law, and allows coins. It is a Lagrangian dual against menus of null laws. A menu is a subset of the null, so these ceilings err high, which is the safe direction. Simple-witness values are CERTIFIED by the PR's integer code (`BOUNDS.md`, `low_limits`); the referee reproduced every one to within 0.0015 points with independent code.
- **Valid oracle with coins.** The state-wise cone-LP policy: each round's payoff is a table in PAYOFF.md's cone chosen by linear programming, fair wealth lotteries between rounds, and a randomized final verdict. The referee checked the policies directly: cone violations ≤ 1e−7, price excess ≤ 3e−9 over all 785 shifted binomials, no random null law above the binomial price, and an independent forward pass matched the power exactly (COMPUTED). Deployment would need rational rounding and the PR's integer verifier, costing about 1e−5.
- **Valid oracle without coins.** Linear stakes plus certified event bets, no lotteries, no coin (novel's deterministic DP, COMPUTED, code checked by the referee). This is the best coin-free design known. No ceiling specific to deterministic tests exists, so the coin-free gap is open.
- **Best blind valid design.** What a real policy (law unknown) scored on the registered screen.
- **Coins** means unforeseeable coins: each lottery coin is revealed after the outcomes of the round it acts on, and the final coin after the last round. A seed or beacon value known before the data breaks validity (exact example: type I error 0.30 → 0.45 at w = 0.3). Random verdicts are an owner decision.

### 8.2 The bracket at matched mean rounds

Rounds are paired rounds; launches = 1 + 2 × rounds. K10 spends 20 launches, which is 9.5 ARCI rounds.

| Cell | Rounds | Ceiling (any test, oracle, coins) | Valid oracle, coins | Valid oracle, no coins | Best blind valid (screen) | Raw K10 (screen; model) |
|---|---:|---:|---:|---:|---:|---:|
| D/200/2 0.75× | 9.5 (K10's spend) | **36.79** | 35.05 | 31.60 | — | 36.43; 36.13–36.23 |
| D/200/2 0.75× | 10.67 (hybrid's spend) | 39.19 | 37.36 | 33.81 | 31.33 (hybrid) | |
| B/200/2 0.75× | 9.5 | **24.96** | 23.34 | 19.29 | — | 22.06; 22.52–22.54 |
| B/200/2 0.75× | 8.88 (hybrid) | 24.20 | 22.60 | 18.73 | 16.99 (hybrid) | |
| B/200/2 1.25× BLOCK | 7.33 (hybrid) | 22.80 | 20.80 | 17.30 | 15.07 (hybrid) | |
| B/200/2 1.25× BLOCK | 9.15 (Apex) / 9.5 | 25.35 / **25.78** | 23.27 / 23.72 | ≈19.2 / 19.5 | 16.31 (Apex) | 16.40; 16.17 |
| Fixed 10 rounds, any test (D / B / BLOCK) | 10 | 23.58 / 15.15 / 16.98 | | | | 36.13 / 22.54 / 16.17 |
| D, 20 launches, 2:1 allocation (contract change) | 6.33 | ≤ 44.10 (simple witness) | 37.03 (linear stakes) | 34.36 | — | 36.43 |

Additional ceilings (oracle, coins): CERTIFIED adaptive menu (`BOUNDS.md`): D 38.50 at 10.32 rounds and 46.56 at 20; B 22.67 at 7.8 and 29.58 at 20. CERTIFIED simple witness: BLOCK 30.61 at 20. COMPUTED (padded float, new-approaches strand): D 32.78 at 7.8, B 25.87 at 10.32.

What the referee corrected on the way to this table:
- The best valid designs are 1.1–1.4 points closer to the ceiling than the first estimates (1.8 at the BLOCK cell) (novel reported 33.70 / 35.98 for D and 22.09 / 21.46 for B; the cone-LP policy reaches 35.05 / 37.36 and 23.34 / 22.60). The open bracket between the best valid oracle and the ceiling is therefore **1.6–2.1 points**, not 2.6–3.5.
- The composite adaptive null costs about **0.1–1.8 points** at 9.5 rounds relative to the simple witness (simple 36.88, adaptive 36.79, achieved 35.05), not 0.5–3.5. (PR #95's 7.4-point bracket was at a fixed 20 rounds and is not comparable.)
- "Deterministic verdict" values in the literature strand (34.81 / 21.16) use fair wealth lotteries, which can emulate a random verdict. They are coin-based tests.
- The fixed-horizon "rigorous ceilings" in the literature strand (26.30 / 16.92 at 10 rounds) are valid but dominated by the any-test witness values 23.58 / 15.15.

### 8.3 What the bracket says about beating raw K10

| Cell | At K10's spend (9.5 rounds) | Verdict |
|---|---|---|
| D/200/2 0.75× | Ceiling 36.79 is only 0.36–0.66 above K10. The best valid oracle with coins reaches 35.05 and needs 21.1–21.4 launches (10.0–10.2 rounds) to match K10; coin-free needs about 25.3–25.7 launches. | **Not reached at matched spend by any known 1:1 design**, oracle or not. A blind 1:1 design would need ≥ 98–99% of the oracle ceiling (CONJECTURED impossible). Needs more spend (about 21–21.5 launches for an oracle with coins, 25–26 coin-free), or 2:1 allocation or a different α split, each of which beat K10 in the evidence only together with coins. |
| B/200/2 0.75× | Ceiling 24.96; the oracle with coins reaches 23.34 and matches K10 at 8.45–8.84 rounds. Coin-free designs top out at about 22.0–22.2 even at 20 rounds. | **Reached so far only with coins**, and only by an oracle. Whether a coin-free design can is open (no deterministic ceiling exists). A blind design with coins would need about 90% of the ceiling. |
| B/200/2 1.25× BLOCK | K10 has no α advantage here (false BLOCK 1.91% < 2%). The coin-free oracle reaches 17.30 at only 7.33 rounds. | **Reachable without coins.** The recommended guard-safe variant (waive200noisy + noisy stake ×0.9) is about level with K10 in development (+0.29 ± 0.09 over Apex). The all-states variant's +0.56 over K10 is unverified and costs −1.66 at single-design D/200/2 0.75× (§5.4). |
| D/200/2 and B/200/2 0.75× at a fixed 10-round horizon | Ceilings 23.58 / 15.15 against K10's 36.13 / 22.54 (other cells not computed). | **Out of reach** for every exactly valid test. |

The ceilings bind only 1:1 paired designs. Two new runs per old run under a null stated per run (a contract change, §7), with linear stakes and a terminal coin, reaches 37.03% at 20 launches in D, above both K10 and the 1:1 ceiling. Coin-free it reaches 34.36%, below both. In B it loses 0.5 points at matched launches.

## 9. Recommendations for the next engineering cycle

### 9.1 Before PR #96 merges

1. **F1.** Evidence the BLS verification of round 6736682, or reword it.
2. **F2.** Restore zero-skip frontier CI after merge.
3. **F5–F7.** Apply the documentation fixes in §2.6 (F3 and F4 concern the next registration and the owner; see §9.3–§9.4):
   - name the incumbent and say that PR #95 trails Apex by 2.04 pp on the guarded cell;
   - label the index-3 estimates as post-selection;
   - reword the "new wager" and "gain-aware" claims;
   - list the unrelated changes.
4. **Do not reuse the screen.** Keep the rejection, and do not rescue, retune or re-screen hybrid on screen draws.

### 9.2 In-contract engineering, in priority order

Every item below keeps exact anytime validity and the pathwise 20K + 60 ledger without a contract change. Each needs fresh development indices and a fresh registration.

| # | Work | Why | Expected effect (label) | Validity notes |
|---|---|---|---|---|
| 1 | **BLOCK-side retirement fix.** Build `waive200noisy` in `control.decide` and `tables.choose`, with the audit re-enabled. Then re-solve the q = 5 noisy BLOCK table with the retirement price inside the dynamic programme, instead of a post-hoc ×0.9 multiplier. Build 100-task analogues for B/100/2 and D/100/2. | About three quarters of the guard failure is short-deadline retirement. Removing the premium everywhere lets the ledger re-spend the saving (+0.70 at fixed caps, only +0.09 to +0.31 in-stream), so the fix must be targeted. B/100/2 and D/100/2 regress more. | Guard cell +0.50 (minimal) to +1.38 (with the gentler stake), at −0.03 to −0.08 on 0.75× (SIMULATED). B/100/2 and D/100/2 gains unknown. | Retirement is a stopping time. Any predictable common stake in 1..63 is valid. |
| 2 | **Embedded routing gate.** Ship gate 3 if it passes the per-law cost bounds analytically. Prepare gate 0 behind your decision on the cost rule (§9.3). Report target launches next to power. | The five-flag gate blocks the better local route at 73% of targets. | Gate 3: +2.25 to +2.46. Gate 0: +4.4 to +4.5, +2.1 over raw K10 (SIMULATED). | Routing reads strictly past bits; the ledger is untouched. |
| 3 | **Coin-free cone-LP prototype.** Each state's payoff is the LP-optimal table in PAYOFF.md's cone, solved with retirement jointly. Round it to dyadic rationals and verify it with the existing integer checker. Measure its coin-free value on fresh development laws first. | It is the main candidate for an in-contract primal lever, but its coin-free value is unmeasured. With coins the oracle reaches 95% / 93% of the 200/2 ceilings; the best coin-free oracle known reaches 86% / 77%; today's direct controller reaches 81% / 76% at deadline 20. | Unknown without coins: the only "no-lottery" figure was computed through a concave hull. Must be measured before building further. | Cone payoffs are priced exactly by the 785 binomials. Needs a haircut of about 1e−5 and rational certification. |
| 4 | **RESERVE as an exact-rational module.** Read M at each direction's adverse-completed (L, G), fix purchases before the round, and choose both directions jointly. Add multi-slope majorants with floors and capped products min(1, t + sΠ). | A valid, cheap increment. | +0.68 / +0.21 / +0.14 at D 0.75×, B 0.75×, B 1.25× (SIMULATED). The richer families add up to +0.79 in the one-direction model (COMPUTED). | PROVED. It must be mirrored in the integer reference. |
| 5 | **Certified edge-family pricer (offline research).** Build an outward-rounded branch-and-bound over the 8-parameter extremal family, seeded with the variance-injection witnesses. Validate it by exhaustive enumeration at small n. | The cone overprices gain-aware events, by up to about 1.7× at small n and possibly several-fold at 200 tasks (upper bound 1.76–6.27×). | Unknown. Only an upper bound exists; earlier estimates used invalid prices. | Deploying exact prices relies harder on within-round task independence. That is your trade-off (§9.3). |
| 6 | **Evidence preservation within the deadline** for campaigns opened with a low bank. | 19% of 0.75× campaigns open with a bank below 21 launches. | Unknown. Reference only: +0.59 of the +1.81 deadline-20 counterfactual is efficiency (SIMULATED; that counterfactual breaks the ledger). | Must not extend a deadline. |

Do not build:
- prices taken from searched null laws (A2x);
- per-history-class (L, G) payoffs without a new certificate;
- per-task history centering on the low path (valid, but it costs 0.3–2.1 points on these workloads, and its only supporting evidence came from a simulator bug);
- blanket removal of the short-deadline retirement premium (the ledger re-spends the saving);
- baseline reuse;
- discordant-set conditioning;
- pooled multi-round statistics;
- deadline 20 everywhere;
- Apex fallback for noisy or B-like campaigns;
- larger block_bonus;
- hand-picked RESERVE tiers or event menus beyond the families in item 4 (the cone LP dominates them);
- gain-bonus events;
- any randomization whose coin is visible before the bet or stop is fixed.

### 9.3 Decisions for you

| Decision | What it buys | What it costs | Recommendation |
|---|---|---|---|
| **Random verdicts and fair wealth lotteries**, with coins drawn from a beacon round strictly after each seal (commit-then-reveal) | Up to +3.5 to +4 points for an oracle at 9.5 rounds (coins and cone payoff shape together). +3.5 on the BLOCK guard cell (a terminal coin alone gives +1.7). Makes B/200/2 0.75× reachable against K10 for an oracle. | Verdicts near the margin become random. Reproducing a verdict requires the recorded beacon. A foreseeable coin breaks validity (up to 7.3% false PASS). | The largest lever. Decide it first, because it changes what the cone-LP prototype should optimize. |
| **Per-law ≤ 20 mean-cost rule** vs the pathwise ledger alone | Embedded gate 0: +4.5, and +2.1 over raw K10 | Stress laws rise to about 26 launches per campaign. Historical panel −0.74. | The incumbent already exceeds 20 launches on 29 of 236 embedded laws. Consider a stream-level cost rule. |
| **2:1 allocation** (two new runs per old run, null stated per run) | D/200/2 at 20 launches: +4.2 with a terminal coin (37.03%, above the 1:1 ceiling and K10); coin-free 34.36%, below K10 | B: −0.5. Needs a contract change. The gain assumes repeats are independent given the task; real agents' repeats are positively correlated. | Measure repeat correlation on real agents before deciding. Route k by the old arm's flip rate. |
| **Guard definition** | Guards that protect what actually ships | More checks to power: each extra guarded cell lowers the joint pass probability unless powered. An incumbent anchor no longer protects against falling behind Apex. | Guard relative to the policy being replaced, or at matched launches, and cover every 2-point 1.25× BLOCK cell. |
| **α split at 200 tasks** (PASS 1/50, BLOCK 1/72) | PASS ceilings about +4.0 to +4.6 | BLOCK ceiling 22.80 → 19.52, and −3.0 on the guard cell for the coin-free oracle. False PASS rises 44%. | Only together with coins and a redefined guard. |
| **Exact (non-cone) pricing** | At most the refuted A2x estimate of +1 to +2.7 points (an over-estimate of unknown size) | Validity leans harder on within-round task independence | Decide after the offline pricer exists. |

### 9.4 Process changes before the next registration

1. **Powered guards.** Before locking, require an untouched development replicate predicting at least a 90% pass for every check. For the guard cell that means slack of at least +0.30 at development SE 0.085, or +0.39 for 95%. Record the operating-characteristic table in the lock.
2. **The right guard set (subject to your decision on the guard definition).** Cover every 2-point 1.25× BLOCK cell, or a pooled BLOCK average, against the policy actually being replaced.
3. **An honest scoreboard.** For every cell, report:
   - raw K10;
   - K10 held to ARCI's α;
   - each policy's launches;
   - each policy's fraction of the certified ceiling at its own spend.
4. **Archive the development trail.** Keep every index's receipts and every sweep log, so the number of configurations tried can be audited.
5. **Simulator hygiene.** Never feed count-sorted rows to Apex. It inflates Apex by 4–9 points.
6. **Equivalence testing.** Add a randomized multi-law exact-against-vectorized test to CI.

### 9.5 What the next cycle can realistically reach (CONJECTURED)

- **In-contract only (items 1–4):**
  - the guard cell is held, roughly level with K10;
  - embedded improves by about +2.5 and is about level with raw K10;
  - the 0.75× cells gain a fraction of a point from RESERVE, plus whatever the coin-free cone-LP prototype proves to be worth.
  - Against raw K10, ARCI would lead dedicated and single-design, be level on embedded, and still trail on the 200/2 0.75× cells by about 4–5 points.
- **With coins and the cost-rule decision:**
  - embedded leads raw K10 by about 2;
  - B/200/2 0.75× becomes reachable in principle;
  - pooled 0.75× plausibly reaches K10.
- **D/200/2 0.75× at matched spend:** stays beyond every known 1:1 design. It needs more spend (about 21–21.5 launches for an oracle with coins, 25–26 coin-free), or 2:1 allocation or a different α split, each of which beat K10 in the evidence only together with coins.

## 10. Reproducibility

All runs used `/home/user/agent-reliability-ci/.venv/validator/bin/python` (numpy 2.5.5, scipy 1.18.1, agentstats 0.14.0), from the PR #96 checkout at `c583e2cf` with `PYTHONPATH=src:.` and `OMP_NUM_THREADS=1`, one core per job. Every folder below is under `/tmp/claude-0/s/647859284058/scratchpad/frontier/`. Each strand's top-level folder has a `report.md` with its full file list; for `referee-empirics/*` see `referee-empirics/report.md`.

| Strand | Folder | Entry points | Seeds or indices |
|---|---|---|---|
| PR review | `review/`, `referee-review/` | `scripts/headline.py`, `devguard.py`, `payoff_small.py`, `payoff_large.py`; `scripts/equiv.py` (679,680 comparisons), `cert_attack.py`, `slack.py`. The PR's own `python -m bench.frontier.payoff`, `bounds --check`, `bounds_k10 --check`, `selection audit` | 960001–960002; 9610001–9610004, 9620001 |
| Wager | `wager/`, `referee-validity/`, `referee-empirics/wager/` | `dp/engine.py`, `dp/blind.py`, `dp/upper2.py`, `ledger/runner.py` (exact replica plus RESERVE hook); `oneround.py`, `scale200.py`, `a2x_counter.py` (refutation), `adaptive.py`; `reserve_study.py`, `apex_arrangement.py` (sorted-rows refutation), `stream2.py` | `SeedSequence([9620261218, 7, ord(pop)])`; 202612187 and others listed there; `SeedSequence([20261218, 4242\|5151\|6161, ord(pop)])` |
| Deficit and embedded | `deficit/`, `referee-empirics/deficit/` | `gen.py SECTION COUNT INDEX` (asserts replay equality with `study.replay`), `variant.py`, `decomp.py`, `k10_matched.py`, `embedded_limits.py`; `gate.py`, `alt_order.py` | Indices 40961–40976; 2201–2205 |
| Guard | `guard/`, `referee-empirics/guard/` | `sim.py --index I --streams 1400 --out X.npz [--noaudit --patch patch_guard]` with `GUARD_MODE=waive200noisy`, `GUARD_BSTAKE=0.9`, `GUARD_BSTAKE_NOISY=1`; `decomp.py`, `guard_prob.py`, `limits_block.py`, `k10_block.py`; `my_guard.py`, `decomp_orderB.py` | Indices 1001–1004, 1101–1103, 1201–1203, 2101–2103 (index 2001 runs are in `referee-validity/`) |
| New approaches and limits | `novel/`, `referee-limits/` | `dual.py`, `dualopt.py`, `primal2.py`, `alloc_dp.py`, `eb.py`, `block.py`; `mydual.py`, `dp3_save.py`, `verify_cone.py` (cone-LP validity and power), `myprimal.py`, `k2dual.py` | 20261218 |
| Literature | `literature/`, `referee-cite/` | `code/dp.py pass 0 cone 16 out.json`, `code/dp3.py pass 0 cone out.json 0.008,0.02`, `code/lp_bracket.py`, `code/conditional.py`; `code/check_prop4.py`, `check_random.py`, `check_conditional.py`; sources in `dl/` | 960001–960003; 7310001–7310002 |
| Root cause | `referee-rootcause/` | See its report | Indices ≥ 2000 |

A 1,400-stream mixed guard run takes about 2 minutes on one core; the referees' checks ran in under 3–5 minutes each.

## 11. What was not verified

- **Network-dependent checks.** BLS verification of beacon round 6736682 and the GitHub activity record were not checked: they need network access, and no BLS library was available.
- **Oracle scope.** All limits and dynamic programmes are oracle and single-direction. They omit vetoes, missing data, routing and the ledger, except where a ledger replay is stated.
- **Certification grade.** The cone-LP policies and the new dual menus are padded floating point, not integer-certified. The simple-witness ceilings are integer-certified by the PR's code.
- **Coin-free ceilings.** No ceiling exists for deterministic tests. Whether a coin-free design can reach K10 at B/200/2 0.75× is open.
- **Exact gain-aware prices at 200 tasks.** No certified upper bound on these null suprema exists, so the true cone overpricing at 200 tasks is unknown.
- **2:1 allocation and repeat correlation.** The 2:1 gains assume independent repeat runs given the task, and were not tested on real agents.
- **Scope of the new designs.** None was run on the transfer, transition, transport or historical panels, except the gate variants on historical and stress. Transport was never run in development.
- **Unaudited forking paths.** The PR's own development trail cannot be audited: the index 1–2 receipts are not archived.

## Appendix A. Key proofs

**A1. One-round certificate (PAYOFF.md).** Let f be nonnegative, monotone in the bad direction, and satisfy f(L+1,G) + f(L,G+1) ≤ 2f(L,G) and f(L+1,G+1) ≤ f(L,G). Consider independent tasks, each with a 3-point law on {loss, tie, gain}; this covers any coupling of the two arms within a pair. Under the PASS null Σ(p_i − q_i) ≥ μ:
1. Mixing in deterministic gains reduces the problem to the boundary Σ(p_i − q_i) = μ, by monotonicity.
2. **Cancel within a task.** Moving probability c from both the loss and the gain of one task to a tie keeps the net. It changes E f by c(2f₀₀ − f₁₀ − f₀₁) ≥ 0 (first inequality), so each task can be taken to lose or to gain, not both.
3. **Cancel across tasks.** A task that can only lose (probability p) and one that can only gain (probability q) are replaced by a tie and one task carrying the surviving sign with probability |p − q|. The change is (min(p,q) − pq)(2f₀₀ − f₁₀ − f₀₁) + pq(f₀₀ − f₁₁) ≥ 0 (both inequalities). Because the total net is μ > 0, repeating this leaves only loss-or-tie tasks.
4. **Extremize.** With losses and ties only and Σp fixed, Hoeffding (1956) puts the extremum on shifted binomials: d certain losses plus Bin(h, (μ − d)/h). That gives 1 + μ(n − μ) laws.

Both inequalities are enforced up to the lattice edges. Tables violating either one exceed the certificate in 11 of 19 and 30 of 50 controls.

**A2. RESERVE.** With C = sup_null E M ≤ w and t = (w − C)/(1 − C):

  (t + (1−t)M)/w = (t/w)·1 + ((1−t)C/w)·(M/C),

with weights t/w and (1 − t)C/w summing to 1. Both 1 and M/C are null e-variables, so the factor is a null e-variable. It is nonnegative and fixed before the round. By the tower property, the product over rounds is a test supermartingale under the rectangular adaptive null, and Ville's inequality gives the per-direction bound.

**A3. Random verdicts and the foreseeable-coin attack.** Let W be a nonnegative supermartingale with W₀ = 1, τ ≤ 20 a stopping time, σ the first time W ≥ 72 (the campaign stops there), and U uniform and independent of everything sealed by τ ∧ σ. PASS means W crosses 72 before τ, or W_τ ≥ 72U at τ. Then P(PASS) = E[min(1, W_{τ∧σ}/72)] ≤ E[W_{τ∧σ}]/72 ≤ 1/72 (Ramdas & Manole, Cor. 4.1.1).

If U is known before the bets are fixed, the tester can aim for wealth 72U. Under the null that succeeds with probability up to min(1, 1/(72U)). Integrating over U:

  ∫₀¹ min(1, 1/(72u)) du = (1 + ln 72)/72 ≈ 7.33%.

So each coin must be revealed only after the data it acts on are sealed.

**A4. Pathwise ledger.** Each campaign's cap gives charge ≤ 1 + 2⌊(19 + A)/2⌋ ≤ 20 + A, and A′ = min(60, A + 20 − charge). In both branches charge ≤ 20 + A − A′ and 0 ≤ A′ ≤ 60. Summing over any K consecutive campaigns gives Σ charge ≤ 20K + A_start − A_end ≤ 20K + 60.

Every design in §9.2 changes only stakes, retirement or routing. None changes the cap or the settlement.

**A5. Discordant-set conditioning is powerless.** Take an alternative P with per-task loss and gain probabilities (l_i, g_i) and net ν = Σ(l_i − g_i) ≠ μ (ν = 0.75μ for PASS at 0.75×). Let Q use (κl_i, κg_i) with κ = μ/ν (4/3 for PASS at 0.75×, 4/5 for BLOCK at 1.25×), the remaining mass going to ties. Q is a law because κ(l_i + g_i) ≤ 0.667 in these populations, and it has net exactly μ, so it lies on the null boundary.

Given the discordant set, which tasks are losses has the same law under P and Q, because each task's loss share l_i/(l_i + g_i) is unchanged. Any test that is valid conditionally on the discordant set therefore has conditional power at most α under P, and so overall power at most α.

**A6. Uninformative history.** Suppose the routing state at a target is independent of the target's own law. Then the target's decision rule is a mixture Σw_i π_i of within-campaign policies, each valid, with mean rounds E_i. Its power is at most Σw_i V(E_i) ≤ V(Σw_i E_i), because the ceiling V is a minimum of valid affine bounds and hence concave.

**A7. Guard designs.** `waive200noisy` and the stake ×0.9 change only:
- the retirement score, a function of (t, L, G, distances, cap), so retirement remains a stopping time;
- the predictable common BLOCK stake.

With a common stake b in 1..63 each per-task factor is positive, and AM–GM with linearity gives a conditional mean ≤ 1 under the null. Ville's inequality then gives 4/5 ÷ 40 = 1/50 for BLOCK and 5/9 ÷ 40 = 1/72 for PASS, with "both cross → INC" unchanged.
