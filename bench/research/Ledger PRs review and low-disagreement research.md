# Review of PRs #91 to #94, and how to beat agentstats on low-disagreement workloads

17 December 2026. Nothing was edited, pushed or commented on GitHub.

## Verdict

**Review.** No code-level blocker survived an independent attempt to refute it. The ledger
arithmetic and its launch accounting are correct. PRs #93 and #94 are safe to merge to
`main` as opt-in, default-off code. They are **not ready to release as a feature**: the
guarantee's wording is too broad, small suites starve, and the release notes are missing.

**Research.** Most of agentstats' 4.78-point lead on low-disagreement workloads is bought
with error. At the exact margin on those laws it wrongly passes a regression 2.7% to 3.9%
of the time, where ARCI's contract allows 2.5% (1.39% at 200 tasks). Held to the contract,
its lead disappears. Inside the contract, no exactly valid design I found beats raw K10
decisively at 20 launches; the honest target is parity to a few points' lead, plus a
guarantee K10 lacks.

**How this was done.** One independent reviewer per pull request worked from the code. A
second agent then tried to refute every blocker and major finding and looked for missed
ones. Three research strands ran in parallel. Usage ran out before the final referee of
the research strand could finish, so the research numbers are cross-checked only where two
strands overlap (noted below). All simulations used private seeds and are exploratory.

## 1. Per pull request

| PR | Verdict | Why |
|---|---|---|
| #93 ledger | **Merge** as inert library code | Bound re-derived from the code: 0 violations over every balance and charge; worst window excess exactly 60. CI green. |
| #94 CLI and workflow | **Merge only as opt-in; hold the release** | Ledger-off behaviour unchanged; abort paths charge at least the real launches. Four items below must be fixed before it is advertised. |
| #92 study | **Fix the document, then merge** | Numbers stand. Protocol-required rows are missing and one framing misleads. Do not touch seed, draws, gates or decision. |
| #91 my R&D report | **Correct, then merge** | Its headline claim was too broad and the study has overtaken it. |

**Process trap.** #94's base is `codex/launch-ledger`. If #93 merges first and #94 is then
merged into its base, #94 never reaches `main`. Retarget #94 to `main` first.

## 2. Findings that stand

### Release blockers for the ledger feature (#93 and #94)

1. **The guarantee is stated without its scope.** Restoring an old copy of the ledger file
   mints credit undetected: 16 admissions used 488 launches against a bound of 380, and
   `verify` still passed. The code comment and the recipe concede this, but
   `docs/REFERENCE.md:39-44` states the bound bare. It must say: one never-restored ledger
   file on one runner, counting only the outer command's launches. On CI runners with
   ephemeral disks the guarantee is otherwise empty.
2. **Small suites starve.** With the real CLI and an always-passing command from an empty
   bank, a 5-task suite returned INCONCLUSIVE six times running (19 and 21 launches
   alternating). Without the ledger the same command passes at 33 launches. The cause is
   arithmetic: a campaign that spends its whole ceiling leaves a balance of 0 or 1, so any
   stream whose campaigns each need 23 or more launches never decides.
   - Fix that keeps validity: a futility stop computed before data from the frozen
     ceiling, which banks the unused allowance; or refuse or warn when the plan's earliest
     possible PASS cannot fit the ceiling.
3. **Release hygiene.** No changelog entry, no design record, version unchanged, no status
   line saying the feature is experimental.
4. **The shadow gate is looser than the registered rule.** `bench/ledger_shadow.py:223`
   passes at 95% retention on a point estimate with no confidence bound. The study's failed
   cohort retained 97.4% and would pass it.

### Major, not blocking a merge

- **A reader holding the database for over 5 seconds destroys a campaign** (#93): the
  attempt fails, the forfeit fails, the row stays pending and the bank drops from 60 to 39
  after one real launch. The bound holds; availability does not.
- **The audit logic is untested** (#93): deleting any one of five audit clauses leaves all
  50 tests passing.
- **Cancel-and-retry is cheap** (#94): SIGTERM after 3 launches charges 3. An operator who
  cancels a campaign drifting toward BLOCK and resubmits gets fresh wealth. The per-campaign
  error bound does not cover that; the scheduler must bind IDs to the change.
- **Inconsistent exception types** in the library API (#93).

### The study (#92)

- **Missing rows the protocol requires:** adjacent and reversed roster orders and
  first-campaign cuts. In adjacent order the historical cohort is 1.18 points below natural
  Apex.
- **The retention miss depends on stream position.** The loss is 5.14 points in positions
  1 to 20 and 0.78 after position 100. "The loss persists beyond startup" is true but hides
  that the steady state is inside the one-point tolerance. The registered miss still stands.
- **The K10 comparison is not at equal error** (see section 3). This should be stated with
  numbers.
- The raw tapes are not committed, so the tape digest and the "worst excess 60" audit
  cannot be recomputed from the repository.

### My report (#91)

- **"Kept 25.4 of 25.9 points" was right only for a mixed stream.** On single-law or short
  streams the ledger loses 1 to 5 points; 8 of 24 laws lose more than one point. My
  exploratory simulation mixed laws and ran long streams, which is exactly what hid the
  miss the registered study then found. The verdict bullet must be re-scoped.
- The window theorem is correct, but it was derived by one referee and I tagged it as
  doubly proved. Retag it, and state its assumptions: every launch counted, serial
  settlement.
- "Constant paths cost nothing" rests on eight configurations with an ideal shift; the
  repository's forecaster was never run on it. Downgrade it.
- Add a "superseded by the ledger study" banner. That edit belongs in #92.

### Checked and found clean

- The per-campaign limit is fixed before the campaign sees data, so validity is intact.
  A ledger campaign is the already-released `--max-launches L` with L chosen in advance.
- Charged launches are at least real launches on every abort path tested (exit code,
  missing output, timeout, spawn failure, SIGTERM, SIGKILL).
- The file lock is not needed for the bound.
- The #93 and #94 stack carries only the ledger: 16 files, no frozen file, and `main` has
  not moved, so the green CI is the CI of the merge result.

## 3. Why ARCI loses on low-disagreement workloads

Two strands reached the same diagnosis independently, and the review's own check agreed.

| Finding | Evidence |
|---|---|
| K10's false PASS at the exact margin on these laws is 2.7% to 3.9% | Three independent simulations (200,000 to 400,000 campaigns per cell in one). It exceeds ARCI's contract on 8 of 8 laws. ARCI's own rates there: 1.4% to 1.6% and 0.8% to 0.9%. |
| Holding K10 to ARCI's bounds removes 3.9 to 4.8 points of its lead | K10 falls from about 42.4% to 38.8% to 39.7%. Natural Apex scored 38.57%. |
| The gap is entirely on the PASS side | Ledger minus K10 is −5.78 at 0.5 × margin and −9.23 at 0.75 ×. On the BLOCK side ARCI leads by +0.68. |
| Retirement is not the main cause | With retirement off, the same stakes reach 45.0% but at 33 launches, and still trail at 0.75 ×. |
| The kernel has almost no slack on these laws | Its best growth rate equals the information-theoretic minimum within 0.5%. Shifts, mixtures and other product bets cannot add evidence when loss is diffuse. |
| A policy that knows the law tops out at about 47% | Against 42.4% for K10, and it still loses at 0.75 × margin. |

One of my earlier statements was wrong and misled the brief: I said K10's false PASS is
near zero on low-noise settings. That holds only when the loss sits on a few tasks. This
cohort thins every passing task, which gives diffuse rare failures, and that is exactly
where K10 runs above its nominal error.

A hard limit also applies. Reaching the evidence threshold at the best possible rate would
take about 15, 65 and 78 rounds at 0.5, 0.75 and 1.25 × margin. With 9.5 rounds on average,
no valid test at these error levels exceeds about 54% on this cohort, and 37% to 40% if
capped at 9 or 10 rounds.

## 4. Recommendations, strongest first

Gains are points on the low-disagreement average, where K10 scores 42.3%. Each keeps exact
anytime validity and the 20K + 60 bound. All are estimates from exploratory work by one
strand, not yet independently re-simulated.

| # | Change | Expected effect | Main risk |
|---|---|---|---|
| 1 | **Measure and publish K10's error at the exact margin, and register an error-matched K10 comparator** | Removes 3.9 to 4.8 points of K10's lead; ARCI at parity or slightly ahead | A matched K10 is not a valid procedure; it is a yardstick. |
| 2 | **Refit stakes and retirement for low disagreement, inside the unchanged kernel** | Headroom to the law-knowing policy is about 8.7 points; a realistic share is +2 to +4 | Simple retirement rules tried so far did not beat Apex. First compute the true ceiling for a policy that must learn the law. |
| 3 | **Committed coin at the stop** | +2 to +3 | You have accepted this only as a labelled secondary; verdicts become randomized. |
| 4 | **Unequal rounds: two candidate runs per baseline run when the new arm carries the noise** | +1.2 to +1.7 if chosen adaptively; helps one population and hurts the other | Extends the kernel; needs its own proof. |
| 5 | **Use the discovery launch as the baseline half of round 1** | About +0.8 | Only valid if round-1 stakes are fixed before discovery; the frozen semantics must be checked. |
| 6 | **Ledger: futility stop with banking, and a non-empty starting bank** | Recovers most of the retention miss, which is concentrated in the first 20 campaigns | A starting bank changes the bound's constant, so it is a contract decision. |

Not worth pursuing: per-task stakes (invalid), active-set shifts and stake mixtures as the
main bet (no gain on diffuse loss), and predictable shifts for this cohort (they pay only
when loss is concentrated).

**My opinion.** A decisive win over raw K10 on this cohort is not available under the
current contract. Items 2 to 5 together might reach 44% to 48%, a lead of 2 to 5 points at
best. The decisive win that is available is on honesty of error: ARCI holds its contract
on every law tested and K10 does not. Make that the headline comparison, and treat the
power work as a way to reach parity.

## 5. Proposed experiments

| # | Experiment | Size | Decides |
|---|---|---|---|
| A | Register exact-margin cells for the low-disagreement populations with an error allocation for K10 | 200,000 campaigns per cell | Whether K10's excess error is established, not just observed |
| B | Compute the best blind policy for this cohort by dynamic programming with a prior over the loss | No draws | The true ceiling for item 2, before anything is built |
| C | Replay the stored Apex paths with final wealth and a fresh committed coin | No new outcome draws | The real value of the coin on this cohort |
| D | Ledger variants (futility stop with banking; starting bank of 0, 20, 60) on streams of 20, 100 and 432 campaigns, single-law and mixed | Tuning stream, then one registered run | Whether the retention miss closes |
| E | Real-CLI starvation matrix: suites of 5, 8, 10, 20 tasks under the ledger | Minutes | The fix for the small-suite blocker |

## 6. Not verified

- The research referee did not finish. Items 2 to 5 rest on one strand's prototypes. The
  K10 error finding is the exception: three strands agree.
- The full local test suite was not run on #94; the verdict relies on GitHub's green checks.
- Windows and macOS behaviour beyond CI.
- The study's raw tapes, which are not in the repository.

Full agent reports and scripts are in
`/tmp/claude-0/s/647859284058/scratchpad/review/` (files `out-*.md`). That directory is
temporary; say if you want them committed to the notes.
