> **Corrections, 20 December 2026.** Read the [recalculated results and limitations](../audit/CORRECTIONS.md) before quoting the estimates, test comparisons or timing claims below.

# ARCI: independent review, original research and the move that changes its trajectory

19 December 2026 · reviewed commit `af85fcf` (main) · PyPI 3.10.0 · https://arcievals.com

Everything here is reproducible from this folder ([README](README.md)) or from commands cited
inline. No model was called, nothing was published or sent to a third party, and no paid
service was used. Proposed contract changes are labelled **[contract]**. Unfavourable results,
including several about my own hypotheses, are reported in the same place as favourable ones.

---

## Executive summary

**The verdict in one paragraph.** ARCI's core statistics are correct, exactly implemented and
honestly documented. Independent re-implementations matched the default kernel on 4,500 random
rules and paths (and the interval kernel on another 4,500) with no mismatch, every
operating-characteristic table reproduces to the last digit, every headline number on the
README and site reproduces arithmetically, the deployed site is byte-identical to a build
from `main`, and CI on `af85fcf` is 28/28 green. On 72 real third-party agents compared with
themselves, the default rule made **0 false BLOCKs** at every margin. That is the good news, and
it is real. The bad news is that **the statistics are neither new nor the bottleneck.** The
balanced-round AM-GM step is Hoeffding's (1963), and the complete-replicate construction was
published as BB-EDGE (arXiv 2609.32248) 46 days before ARCI's suite kernel appeared. At least
twelve solo tools and eight 2026 papers do anytime-valid paired evaluation. Most of the
research effort went into a low-disagreement programme that produced one strong result it does
not claim (its Bellman rule beats every fixed ten-pair test held to ARCI's error rates, and
wins clearly on its one held-out family), but only on synthetic laws 7-30 times quieter than
real coding agents, and with nothing on any real agent. Meanwhile
the product fails on real data and real pull requests: under its default error tolerance it
returns ERROR on **half of all 2,556 real Terminal-Bench submission pairs**, a single skipped
test turns a 30-test no-change campaign into ERROR, a pull request that adds a test errors at
round 1, and it is invisible (3 stars, 35 unique visitors in 14 days;
neither the repository nor the package appears in search even for its exact name).

**Five strongest findings** (1-4 come from committed scripts in this folder; 5 is from the
verified review; details and evidence in the body):

1. **Some real runs violate the assumptions ARCI cannot check, and ARCI survives anyway.** In
   32,803 public Terminal-Bench 2.0 trials, 15% of submissions show round-to-round
   non-exchangeability beyond chance even after removing errors (5% expected), infrastructure
   errors triple from round 1 to round 4 (1.4% to 4.2%), and 82% of 4,348 agent timeouts are
   graded as plain failures. ARCI's own controlled reruns did not reject independence, but a
   shared local model server did; so independence depends on how runs are operated, and ARCI
   never checks it. ARCI's conservative scoring of errored pairs absorbs the error drift exactly
   as designed; its A/A false-BLOCK rate on 72 real agents was 0/72.
2. **The price of anytime validity is large where users actually are.** On real task laws,
   ARCI's default rule BLOCKs a real 7.5-12.5-point regression at a 5-point margin with
   probability **0.21** in five rounds; a single-look paired test on the same budget gets
   **0.74** (approximate; its boundary error averaged 2.74% against 2.5%). For saved, complete
   results, which is what Compare and `arci verdict` receive, an anytime rule is the wrong tool.
3. **Betting tweaks are not the lever; information is.** An eight-stake grid (allowed by the
   current schema) is *worse* than the default {1/4, 1/2} in every real-law scenario (e.g. 0.10
   vs 0.21). Coupling the two arms' randomness, which ARCI's proof already permits, would raise
   the probability of passing an unchanged agent at a 5-point margin from **0.59 to 1.00** with
   half the pairs, but that is an upper bound and hard to reach on real agents (closed APIs no
   longer accept sampling parameters; temperature 0 did not lower discordance in public
   SWE-bench runs). At a 2-point margin the fixed stakes have *negative* expected log-growth on
   ordinary stochastic tasks, so an unchanged agent essentially never PASSes.
4. **Public agent leaderboards are mostly ties.** Of 71 adjacent Terminal-Bench 2.0 rank pairs,
   ARCI's anytime rule separates **0**, an uncorrected fixed-sample z-test 7. The 72 agents fall
   into about 10 tiers, and separating a typical adjacent pair would take about 250 trials per
   task rather than the 5 that were run. The README's own hook, "different scores on 24 of 89 tasks", is what
   chance produces (21 expected, p = 0.06); the real signal is in 7 large swings (1.1 expected).
5. **The product's surface is the bottleneck, not its mathematics.** Four products in one CLI,
   22 subcommands, 48 record schemas, three major versions in 25 days, a 3,169-word README, an
   engineering-evidence PDF whose only ARCI exhibit shows the tool calling a 17-point drop
   INCONCLUSIVE, and no analytics to learn from any of it.

**The move.** Stop competing on betting strategies. **Become the independent statistical
referee for agent evaluations, starting with public leaderboards**: publish a replayable audit of
Terminal-Bench 2.0 (prototype in this folder: tiers, noise floors, assumption violations, the
price of each statistical choice, ARCI's own failures included), ship the checks it motivates as
`arci audit` on any imported results, and put the result where agent builders already look
(Harbor, Inspect, promptfoo, MLflow). It costs nothing in model calls, works on per-trial
containerised agent data that the 2026 anytime-valid papers do not use (they replay archived
per-item records), produces the real-agent evidence ARCI lacks, and creates the distribution
that a 3-star repository cannot buy. Details in [Part 3](#part-3--the-checkmate-move); ranked plan in
[Recommendations](#ranked-recommendations).

---

## Contents

- [Method and evidence standard](#method-and-evidence-standard)
- [Part 1 · Independent review](#part-1--independent-review)
  - [1.1 The default rule and its proof](#11-the-default-rule-and-its-proof)
  - [1.2 Opt-in and auxiliary rules](#12-opt-in-and-auxiliary-rules)
  - [1.3 The low-disagreement research programme](#13-the-low-disagreement-research-programme)
  - [1.4 Research history, protocols and integrity](#14-research-history-protocols-and-integrity)
  - [1.5 Engineering and production readiness](#15-engineering-and-production-readiness)
  - [1.6 Website, demonstrations, SEO, GitHub and portfolio](#16-website-demonstrations-seo-github-and-portfolio)
  - [1.7 Claims audit](#17-claims-audit)
- [Part 2 · Original research](#part-2--original-research)
  - [2.1 A real-agent audit of 32,803 Terminal-Bench trials](#21-a-real-agent-audit-of-32803-terminal-bench-trials)
  - [2.2 Which levers move ARCI's power](#22-which-levers-move-arcis-power)
  - [2.3 Ceilings: an independent check](#23-ceilings-an-independent-check)
  - [2.4 Competitive landscape](#24-competitive-landscape)
  - [2.5 Literature: what is and is not new](#25-literature-what-is-and-is-not-new)
  - [2.6 Industry demand and commercial wedges](#26-industry-demand-and-commercial-wedges)
  - [2.7 Has ARCI been optimising the right problem?](#27-has-arci-been-optimising-the-right-problem)
- [Part 3 · The checkmate move](#part-3--the-checkmate-move)
- [Ranked recommendations](#ranked-recommendations)
- [Proposed contract changes](#proposed-contract-changes)
- [What could invalidate these conclusions](#what-could-invalidate-these-conclusions)
- [The engineering plan I would commit to](#the-engineering-plan-i-would-commit-to)
- [Appendix A · Reproduced and unverified claims](#appendix-a--reproduced-and-unverified-claims)
- [Appendix B · Sources](#appendix-b--sources)

---

## Method and evidence standard

The review ran as seven independent dimension reviews (default rule; opt-in rules;
low-disagreement programme; research integrity; engineering; web, SEO and portfolio; claims
audit), each followed by an adversarial verifier that re-ran commands and tried to refute every
finding, plus four web-research angles (competitors, literature, industry, unconventional
approaches) and a skeptical synthesis. The verifiers confirmed most findings, corrected many of
them (numbers, severity, framing; the corrected versions are what appears below), and refuted
one, which is withdrawn. I ran the original experiments in Part 2 myself and
spot-checked the external facts this report relies on (arXiv records, the OpenAI deprecations
page, GitHub check runs, PyPI and pypistats).

Each claim below carries one of these labels:

| Label | Meaning |
|---|---|
| **Reproduced** | Recomputed from repository data or upstream sources with independent code, and the number matched |
| **Demonstrated** | A defect or effect shown by running something; the command or script is cited |
| **Verified (reviewer)** | Shown by a reviewer and survived an adversarial verifier; I did not re-run it myself |
| **Reported** | An external fact from a dated source I did not independently re-check |
| **Model projection** | Exact or simulated probability under a stated model, not a measurement |

Reviewer scratch scripts were run in a temporary area and are not committed. Every number in
Part 2 comes from a committed script in `experiments/`.

---

## Part 1 · Independent review

### 1.1 The default rule and its proof

**What holds (reproduced and verified).** The proof in `docs/STATISTICS_SUITE.md` is correct line
by line: positivity of each factor (at least 1 - q), the balanced-round AM-GM step, the
supermartingale at round ends, the fixed mixture, Ville at 2/alpha, the pathwise domination
that makes errored pairs conservative for PASS and BLOCK at once, "both cannot cross", and the
partial-round counterexample. Independent re-implementations from the prose matched
`walk_rounds` on 3,000 random rules and paths and `RoundState` on 1,500 v2 designs with 0
mismatches; the exhaustive both-cannot-cross and error-domination checks found no violation;
the full `bench.selfcheck_suite` passed (508 s); every Table C, large-grid and imported-outcome
row reproduces exactly. The README's "1 in 40 for each kind of wrong decision" is accurate for
statistical verdicts within the stated conditions, with one wording caveat: under `--floor` or
`--critical` the BLOCK threshold becomes 40 times the number of BLOCK claims. In Monte Carlo at
the margin the realised error was 0.47-1.15% against 2.5%. The rule is valid, and conservative.

**What does not hold up.**

| # | Finding | Severity | Status |
|---|---|---|---|
| D1 | **Not original mathematics, and a frozen document says it is.** `STATISTICS_SUITE.md` calls the balanced-round AM-GM and fixed-mixture steps "this project's own derivations". The AM-GM step is Hoeffding (1963); the grid mixture is Waudby-Smith & Ramdas' gKelly (arXiv 2010.09686, App. B.6) and Vovk & Wang (2021); the errored-pair rule is the "evil zombies" principle of risk-limiting audits (Bañuelos & Stark, arXiv 1207.3413); and the complete-replicate, block-factorised construction was published as BB-EDGE (arXiv 2609.32248, 26 Sep 2026), 46 days before ARCI's suite kernel reached GitHub. Probably independent, certainly not first. | major (credibility) | Verified (reviewer); BB-EDGE date checked by me |
| D2 | **At small margins the fixed stakes fail.** For 0.90 vs 0.90 independent arms at a 2-point margin, the expected log-growth per pair is -0.0009 at q = 1/4 and -0.0164 at q = 1/2. Both components drift to zero, so the default's chance of ever PASSing an unchanged agent has an asymptotic ceiling of about 50% however many rounds are bought, which no document states. Small constant stakes are not the fix: at the default caps they do worse than the default (0.0003 vs 0.07 at 421 pairs), so the lever is a horizon-dependent stake chosen from N, K, the margin and a pre-registered discordance guess, which the research-only tuned rule already does. At the README's suggested 5-point margin, both components already drift down on tasks that pass 70% of the time or less (`experiments/stake_growth.py`); a fifth of real Terminal-Bench agent-task cells pass 1-3 of 5 trials. Suite-level growth is the sum over tasks, so deterministic tasks can carry a suite (hence the 0.60 PASS rate on real laws in 2.2), but the more stochastic the suite, the closer it gets to never passing. `check-change` hard-codes the stakes and the plan check only tests the all-ties path, so a user can register a rule that cannot PASS a realistic unchanged agent (the planner does print the low power). | major | Verified (reviewer, corrected); reproduced in `stake_growth.py` |
| D3 | **Large power gap against a one-look test, unquantified for the default rule.** At the 400-pair default budget the rule decides correctly 0.52 vs 0.81 (0.5/0.5) and 0.78 vs 0.94 (0.8/0.8) against a one-look paired z-test, and spends only about half of its alpha at the cap. My real-law numbers in [2.2](#22-which-levers-move-arcis-power) are starker. The default rule's own documents admit the cost only in words (the interval rule's recipe does quantify a one-look comparator on Gate-2 data). | major | Verified (reviewer, corrected); real-law version mine |
| D4 | **Tie-dominated runs pay about 2.2x the information floor.** No valid test can PASS on n ties unless (1 - delta)^n <= alpha/2, because a null law that loses a pair with probability delta produces n ties that often; so an all-tie PASS needs at least 36 pairs at the 10-point margin, 72 at 5 points and 183 at 2 points. The default needs 79 (and 79 *rounds* in `--cluster round`), 165 and 421. | minor | Verified (reviewer); floors in `stake_growth.py` |
| D5 | Predictable round-level stakes are admissible for validity: the supermartingale step holds for any stake that is constant within a round and fixed before it, as `STATISTICS_TUNED.md` already says. The frozen sentence "stakes cannot be chosen using observed outcomes" describes the registered rule, not a proof requirement. But "both cannot cross" relies on a fixed stake per component, so a contract with predictable stakes must share one stake between PASS and BLOCK per round or supply a new exclusion argument. | minor | Verified (reviewer, corrected) |
| D7 | The per-campaign bound is easy to defeat in CI: GitHub's "Re-run jobs" starts a new campaign, and nothing in the Action warns about it; descriptive verdicts (`fixed_before_runs: false`) still exit 0. | minor | Verified (reviewer) |
| D8 | **The contract and the pitch disagree about what a regression is.** Under the default 10-point margin, BLOCK needs evidence of a drop *larger than 10 points*, and PASS is the *correct* verdict for any smaller drop. Real regressions that matter are smaller: Anthropic's April 2026 Claude Code prompt change cost about 3% and passed its evals (checked). A user who reads "Did your change make your AI agent worse?" will take PASS to mean "not worse"; the contract means "not worse by 10 points or more". In a replay on public SWE-bench runs, a real 7.5-point scaffold regression stayed INCONCLUSIVE after 10,000 agent runs at the default margin (reported by the research synthesis, using a re-implementation). | major | Contract reading mine; postmortem checked; replay reported |
| D9 | **No runtime check for within-round common-mode dependence**, the binding assumption in the default pair mode (each arm runs as one launch covering all tasks). The only built-in flag counts errored pairs per round. | major | Verified (verifier) |

A seventh finding (that ARCI's deterministic, round-hashed arm order turns an order effect into a
stationarity failure) was refuted by its verifier and is withdrawn; the frozen document's
treatment of order effects is correct.

### 1.2 Opt-in and auxiliary rules

Every opt-in rule examined shares one construction: factors linear in the paired difference, a
predictable stake, conservative completion of errored pairs and Ville at 40. The interval rule's
proof (Lemmas 1-6) holds, and its exact integer kernel matched an independent Fraction reference
in 4,500 random cases with 0 mismatches. No decision anywhere uses a plug-in variance, an
asymptotic approximation or a floating-point crossing. That is a genuine differentiator. The
interval rule's frozen contract even under-claims: its verdict proof holds under the weaker
one-sided condition that each round's conditional loss stays on the null side, so it covers
drift that stays on one side, not only a steady loss.

| # | Finding | Severity | Status |
|---|---|---|---|
| A1 | **The interval rule's bound is fragile to arm-specific per-round shocks at the suite sizes where it has power.** With 500 tasks, a mean-zero per-round shift of ±2 points on the candidate arm pushes wrong decisions to about 2.8%, and ±3 points to 6.5-6.8%; on realistic low-disagreement suites ±2 points already gives about 5%. This is a measured sensitivity to an assumption the documents disclose, not a code defect, and shocks shared by both arms cancel in the pair; Gate-2's own estimate of the paired shift at 500 tasks was near zero (90% upper bounds 0.28 and 0.68 points). My real-data round effects ([2.1](#21-a-real-agent-audit-of-32803-terminal-bench-trials)) show that per-run shocks do occur in practice. | major | Verified (reviewer, corrected) |
| A2 | The interval rule needs about 1.5-1.9x the pairs of a one-look paired test, and no stake tuning fixes it (the registered 17/64 is already near the best fixed stake). The README's "missed the bar" refers to a pre-registered *power* bar, which the README does not say. | major | Verified (reviewer) |
| A3 | Continuing past the registered K at the same stake is valid by the document's own Lemma 5, yet the rule forbids it. That gives up the main practical benefit of anytime validity. | major, missed opportunity | Verified (reviewer) |
| A4 | The corrected per-task (e-BH) warning cannot flag anything at the default cap once a suite has 96 or more tasks; what users actually see is an uncorrected, losses-only list ("lost in two or more rounds") that lists about 8-25 of 96 tasks for an unchanged agent at 10-20% discordance. Each run does print that no task could have been flagged. | major | Verified (reviewer, corrected) |
| A5 | The per-task e-values give errored pairs a factor of 1 instead of the conservative completion, so outcome-dependent errors can manufacture flags (565 of 1,000 campaigns flagged an unchanged task in an adversarial error model). | minor | Demonstrated (reviewer) |
| A6 | `realornoise` uses fixed-sample tests in a product that invites daily re-runs: the chance of at least one wrong "REAL DROP" in 30 daily runs is 23-27% (53-62% over 90) even when days are exchangeable. The output says repeated runs are not covered, but no anytime-valid alternative is offered. | major | Verified (reviewer, corrected) |
| A7 | `check-judge` tests self-consistency, which affects noise and power, not the judge bias or drift that would break validity, and it invites a fix-and-recheck loop on the same tasks; its 59-task floor is documented and applies only with the opt-in `--judge-check`. | minor | Verified (reviewer, corrected) |
| A8 | **Rule proliferation.** `arci-change/2` to `/8`, their decision schemas, `arci-low-*`, planner schemas v1-v8 and 11 `STATISTICS_*.md` pages. Tuned, Bellman, sparse, centred and centred-v2 share one proof and differ only in stake schedules, yet each has its own schema, report and contract page, with inconsistent error precedence and tolerance (which affects no error bound). Their contract pages are not frozen although `--rule low-disagreement` is reachable on `main`. | major (maintainability) | Verified (reviewer, corrected) |
| A9 | The planner's pilot mode smooths toward (1/3, 1/3, 1/3), so a task that tied in all five pilot rounds is projected at 25% disagreement; the planner also answers "n/a" at 30 or more tasks. | minor | Demonstrated (reviewer) |

### 1.3 The low-disagreement research programme

This is the line the brief singles out: the pathwise 20K + 60 launch guarantee, low-disagreement
workloads, Bellman policies and the comparison with agentstats K10.

**What is correct, and better than the project says (reproduced and verified).**

- **The 20K + 60 window bound is correct, pathwise and implemented exactly.** It is a short
  telescoping argument: each campaign's spend c satisfies c <= 20 + a - a' for the credit balance
  a, so any window of K campaigns spends at most 20K + a_start - a_end <= 20K + 60, and every
  prefix from an empty start at most 20K. `launch_ledger.py` implements it exactly; a property
  test over 600,000 adversarial transitions and the screen's own receipt (18,712,496 launches over
  1,002,496 campaigns, maximum debit 41, prefix excess 0, window excess 60) reproduce. It is an
  accounting invariant, not a statistical result, and it should be presented as one.
- **Budget truncation and cross-campaign credit preserve each campaign's anytime bound**, because
  the cap, route and stakes are fixed before the data they act on. All 316 certified terminal
  wager prices were re-derived from first principles with 0 mismatches. Registration, beacon and
  seed handling were independently verified against GitHub's push log and the drand round.
- **Bellman beats every fixed ten-pair test held to ARCI's error rates, and the README never says
  so.** The project's own Neyman-Pearson certificate bounds any ten-pair (21-launch) test meeting
  ARCI's error targets at 39.65% correct on the 24-setting average, even one that knows the
  alternative. Bellman scores 43.32% on 19.37 mean launches. Raw K10 exceeds that same ceiling in
  all 16 PASS-side cells (by 0.8-13.8 points), so its lead there is extra error spent: its boundary
  false-PASS rate is 1.1-2.5 times ARCI's allowance (an independent run of the installed agentstats
  gate gave 4.09% at D/100/2, above K10's own nominal 2.5%). Much of the headline -5.40 and
  -5.15-point gap at 200 tasks comes from ARCI holding itself to 1/72 for PASS there: in a
  launch-matched rerun, a 1/40 level (a contract change, shown only to size the handicap) roughly
  closes it (D about 35.8% against 36.1-36.5% for K10; B about 23.7% against 22.1-22.6%).
- **The one family held out of development favours Bellman strongly**: on the "transport"
  population Bellman scores 45.6% against raw K10's 32.7% (+12.9 points), and on the coupled-arm
  "transfer" family 39.6% against 25.3% (+14.3). The dedicated panel draws the two arms
  independently given the task, which removes much of the benefit of ARCI's paired design; neither
  the README nor the evidence page uses these results.

**What is wrong (verified by reviewer).**

| # | Finding | Severity |
|---|---|---|
| L1 | **The public framing is wrong in both directions.** The README and evidence page compare Bellman with raw K10 at unequal error allowances and omit the held-out and coupled families (both undersell ARCI), and headline a pooled +0.99-point lead that is not a registered check and depends on credit carried between laws in mixed streams (oversells it: on single-law streams Bellman trails raw K10 by 2.0 points and by up to 12 in single cells). | major |
| L2 | **No power edge on the regression side, only a launch edge.** At 1.25x the margin, Bellman scores 22.08% on 17.2 launches against 22.18% on 20 for a fitted K10 (which itself slightly exceeds its BLOCK target in the cells where it leads), and trails it by 4-5 points in three 100-task cells where Bellman stops very early. Its apparent BLOCK-side win over raw K10 comes from raw K10 under-using its BLOCK allowance. | moderate |
| L3 | **The selection metric rewards spending error and favours PASS.** Correct decisions with inconclusive in the denominator score a wrong decision the same as an inconclusive one; the thirds weight PASS-correct cells 2:1; there are no unchanged or large-regression cells, which dominate real change streams. Weighted equally, Bellman 38.0, raw K10 36.5, fitted K10 34.7. | major |
| L4 | **The populations are synthetic extremes for coding agents.** D and B have between-run flip shares of 0.49% and 2.0%; real Terminal-Bench agents have a median of 14.6-15.1% (two independent computations in this review), and only 1 of 67 submissions would pass the rule's 4% quiet-prefix gate. Quiet real suites do exist (the project's archived tool workloads ran 0.8-6.5%), so the niche is not empty, but it is not where frontier coding agents are. The rule accepts only 100 or 200 tasks with 2- or 3-point margins (Terminal-Bench has 89), and it hard-codes `cluster='none'`, so the shipped `--cluster round` mitigation is unavailable inside it. | major |
| L5 | **The headline selection is in-distribution.** The same 24 laws and the same 2 x 32 archived rounds shaped every design iteration (many hand-set constants); fresh draws on the same laws cannot reveal overfitting to them. `LOW_RESULTS.md` says "in-distribution"; the README does not. The one held-out family is favourable (above), which is the right kind of evidence to build on. | major |
| L6 | **The 20K + 60 bound assumes an honest operator.** Restoring both SQLite files after each campaign spent 205 launches in 5 campaigns while `arci ledger verify` passed; the CLI has no expected-head or expected-count admission check, and ephemeral hosted runners cannot keep the ledger at all. The guarantee-bearing ledger code is not frozen. | minor |
| L7 | **All-in terminal bets and frozen deadlines give up optional continuation**, the main advantage of anytime validity: a verdict on the same change can depend on unrelated campaigns' spend, about 72% of 0.75x campaigns end inconclusive, and nothing prevents resubmission under a new ID (k retries, up to k times alpha). | major, missed opportunity |
| L8 | **The guarantees rest on conditional task independence**, the least plausible assumption for LLM agents; the project's own stress tests show wrong PASS of 15-36% under a candidate-only shared incident. The default rule offers `--cluster round` as a dependence-robust option; the low rule does not. | major |

**Return on investment.** The programme established sound budget and validity machinery,
certified ceilings that are rare in this field, a real result against error-matched fixed-look
tests, and a strong held-out and coupled-arm result, none of which it claims publicly. It has established nothing on any real agent; the next
registered step is 133 million more synthetic campaigns on the same laws. Stop tuning against D
and B; restate the result at matched error; port the one transferable idea, horizon-aware betting,
to a general opt-in rule evaluated on real-calibrated laws; and spend the effort on dependence
diagnostics and public multi-trial data (Part 2).


### 1.4 Research history, protocols and integrity

**What is genuinely good (reproduced).** Every one of about 45 registrations and specifications
reached GitHub's servers before its result, checked against the repository's server-side
activity log (968 events), not self-written receipts. Every headline number tried reproduces
exactly, including all nine Gate-2 output files byte for byte from the committed rows (123,648
trials, about US$72). Misses really are published: Gate-0 and Gate-1 missed their usefulness bars,
Live-1 ended INCONCLUSIVE on a 12.5-point loss, Reply-0 failed, Size-0 was withheld, two Ollama
runs are kept as invalid, the Codex-effort run was ruled invalid, screen #96 was rejected, the
ledger failed qualification and the V8 preview was withdrawn within a day. This is far above the
norm for a solo open-source project and is the strongest asset the project has.

**Where the rigour went wrong (verified by reviewer).**

| # | Finding | Severity |
|---|---|---|
| I1 | **Moved goalposts on the interval rule.** Gate-0 missed its registered usefulness bar (63.4% vs 70%, which its own registration predicted); Gate-1 re-scored the same reruns with stakes written after Gate-0's result and missed again (1,914 vs 1,935); Gate-2 registered no power criterion; the studies index then headlines "every registered criterion was met", and v3.8.0 shipped the rule without the "experimental" label under three hours after the Gate-2 result. The release notes do disclose the miss, and Gate-2's fresh 500-task power (98%) was above both earlier bars; the procedural lesson stands: register release consequences and a power bar. | moderate |
| I2 | **"0 of 400" overstates the replication.** The 200 draws per cell are 5-round subsets of the same 32 collected rounds: 12 disjoint blocks per suite size (24 pooled), so the one-sided 95% upper bound is about 22% (12% pooled). The README sentence sits in a collapsed block and does say the draws share rounds, and the registration anticipated this with a separate disjoint-block criterion; but "0 of 400" is still the number a reader takes away. | minor |
| I3 | **The front-page "misses included" table shows the mildest miss.** Not shown: Live-1 MIXED (750 vs 650 of 800, a 12.5-point loss over 1,600 task runs, INCONCLUSIVE; a one-look paired check on the same pairs would have blocked), the AgentDojo real commit whose verdict flipped from INCONCLUSIVE on a shared model server to PASS on fresh servers (twice each), and a tau-bench setup at 4-7% wrong statements against the 2.5% bound. | major |
| I4 | **ARCI's own studies hold the most publishable evidence on independence, on both sides, and it is buried.** Against: on a shared local model server (AgentDojo), the same temperature-0 request made the update call 12 of 12 times within one session and 3 of 44 across five fresh sessions, two tasks passed 7/30 and 1/30 shared but 28/28 isolated, and the verdict on a real commit flipped from INCONCLUSIVE to PASS with isolation (reproduced). For: on the two largest controlled real datasets, the registered drift and variance checks found nothing (Gate-0 variance ratio 1.17, p = 0.15; Gate-2's D1, D2 and V2 not flagged; a 1-point shift excluded in 7 of 8 series at 500 tasks). Together with my Terminal-Bench result (2.1), the defensible thesis is that independence depends on how the runs are operated. That is a paper, and it lives on branch-only pages. | major, missed opportunity |
| I5 | **Evidence for 13 studies, including Gate-2, is reachable only from unmerged branches**, and one unit test depends on it: in this session's checkout `tests/unit/slack_eval/test_slack_study.py::test_complete_grid_and_multiplicity_without_numerical_extras` fails with "missing Gate 2 blob … at 9b4f9a0". CI passes only because it fetches every branch. | major |
| I6 | **Rigour is spent where it matters least.** drand beacons, HMAC chains and custody checks protect synthetic screens, where seed-grinding could move a result by a few tenths of a point; live studies, where "ran before registering" cannot be detected, use none of it. 76,597 lines of bench Python sit beside 42,862 in `src/arci`. | major |
| I7 | **Real-agent evidence for the default rule is thin, and the best real evidence is hidden.** Gate-0/1 replayed 120 published SWE-bench Verified reruns (60,000 attempts) and tau-bench reruns, and Gate-2 collected 123,648 hosted-model trials including genuine configuration changes, but all of that tested the opt-in interval rule. The default rule's real BLOCKs are on constructed or large effects (18.75-94 points); real changes near the margin ended INCONCLUSIVE or PASS. Gate-2's real-change results (downgrade BLOCK 200/200, upgrade PASS 200/200, tool swap BLOCK 195/200) are stronger front-page evidence than anything the README shows. The low-disagreement line (about 10^8 simulated campaigns) has **zero** real-agent runs, and its qualification protocol requires an independent team and operator that, by the project's own admission, do not exist. | major |
| I8 | **The project's own gates were bypassed.** D-38 ("before anything new is built, one outside person tries the idea by hand") was waived in D-43 over the consultant's dissent; the 13 October plan (ship distribution, OpenTelemetry within 30 days, prove outside use, "not new statistical machinery") was followed by six or more new rule families and no OpenTelemetry code; fail rule 2 (an outside user report by 31 Jan 2027, or feature work stops) is currently failing. | major |
| I9 | "Independent" recounts and verifications are separate AI sessions, which the project concedes elsewhere cannot witness independent qualification. Mechanism demonstrations on known effects (Live-3, Live-2 E3) are indexed as detections. | minor |
| I10 | Low-disagreement "wins" are registered only against internal predecessors (9 of 18 checks with a -1-point tolerance); against raw K10, Bellman loses 10 of 24 laws (but see 1.3: raw K10 spends more error). | minor |
| I11 | **Gate-2's data blindness cannot be verified.** The analysis registration froze after outcomes from 9 of the 32 analysed rounds were already public on the study branch; the 16 missing rounds come in contiguous time blocks (machine replacements), so "first half forecasts second half" is confounded with time; and the "two programs" cross-check was edited by an agent that could read both. | moderate |

A note on scale: git history covers 89 days (21 Sep to 19 Dec 2026), with 1,223 commits across all
branches, 160 of them authored by Claude and 36 by Codex. The "six months" may include work before
the repository; the public record shows three months.


### 1.5 Engineering and production readiness

**Strengths (reproduced).** Commands run as argv lists (no `shell=True` anywhere in `src`); Action
inputs reach `run:` only through environment variables; third-party actions are pinned to SHAs;
no `pull_request_target`; CodeQL, zizmor and trusted publishing are in place. Process-group
supervision works (SIGINT 130, SIGTERM 143, no orphans). Malformed inputs get precise errors.
`ruff` and `ruff format` are clean on 1,663 files and `basedpyright` strict reports 0 errors on
`src`. Time to first value is excellent: `pip install` about 12 s, `arci check-change --example`
0.57 s, `uvx` 1.6 s, with the README's output and exit code. All 28 CI check runs on `af85fcf`
are green. Locally, the acceptance suite passes and the full suite (9,747 tests) has exactly one
failure, which is environmental: it needs the off-`main` Gate-2 commit (finding I5).

**It is not ready to gate a real agent's pull requests tomorrow.** What breaks first is
integration with ordinary test suites, not statistics. Each item below was demonstrated by the
engineering reviewer and survived verification.

| # | What breaks | Evidence |
|---|---|---|
| E1 | **One `pytest.skip` or `xfail` can turn an identical baseline/candidate pair into ERROR**: a test skipped on both arms adds an errored pair every round, and the 1% allowance runs out at round 6 for 30 tasks unless the campaign has already stopped (at 95% pass rates it sometimes PASSes first). Skips and xfails are everywhere in real suites. | 30-test suite at 97% pass with one skip on both arms: ERROR at round 6 with PASS wealth at 33.7 of 40 |
| E2 | **A pull request that adds a test errors at round 1** (`unknown task id`). The commonest agent PR shape (change behaviour and add a test for it) cannot be gated without hand-written filtering, and no recipe shows a base-versus-head checkout in Actions. | 30 vs 31 tests: ERROR, round 1 |
| E3 | **The Action discards check-change output by default** (`log=/dev/null` unless an interval rule is set), so any refusal shows only "VERDICT: ERROR (exit 3)" with no reason. | `action.yml:251` |
| E4 | **Serial launches, no resume, no retry**, and default caps that grow as ceil(400/N): 135 launches at 6 tasks. With the 600 s default timeout the worst case is 22.5 h against GitHub's 6 h job limit. | plan-only runs; `check-change.md:260` |
| E5 | **Unpredictable wall clock and frequent INCONCLUSIVE on harmless changes:** a 20-point drop on 30 tasks blocked at rounds 2 to 17 (10/10); harmless changes at 75% ended INCONCLUSIVE in 6 of 40 runs, each burning all 41 launches; the planner gives 12% INCONCLUSIVE at 85% and 37% at 70% (20 tasks), and 17% INCONCLUSIVE for a 20-point drop on 30 tasks at the default cap. The default Action fails the check on INCONCLUSIVE. | 70 CSV campaigns; ARCI's planner |
| E11 | **In the default pytest/JUnit path, infrastructure failures are scored as agent failures.** pytest records any exception in a test body, such as a provider `ConnectionError`, as `<failure>`, and the JUnit importer maps every `<failure>` to `fail`. The bound's condition "label infrastructure failures as errors" has no mechanism and no recipe (no `conftest` hook example anywhere). | `src/arci/importers/junit.py:48-51` |
| E6 | **`main` ships a large unreleased research surface but still calls itself 3.10.0**: 124 commits and about 9,000 source lines since the release, about 220 KB of opaque base85/zlib tables, a `ledger` subcommand and `--rule low-disagreement`. A campaign run from `main` is indistinguishable from the release in its provenance record. | `git log 8a5af50..HEAD`; `src/arci/__init__.py` |
| E7 | **Four products in one package:** native harness and MCP boundary (about 44% of the wheel, including a vendor-specific integration), check-change (31%), session logs, attack and judge checks; 22 subcommands; 48 record-schema identifiers; functions with up to 25 parameters; 47 functions over 100 lines. | AST scan |
| E8 | The Action installs ARCI into the same Python environment as the agent under test, unpinned and unhashed (it silently upgraded pydantic 1.10 to 2.14 in a test venv). | `action.yml:125-129` |
| E9 | `arci --version` does not exist (exit 3), although the README asks issue reporters for the version. Argument errors look like campaign verdicts and consume the output directory. | CLI |
| E10 | No coverage measurement; 32 test files hard-code `.venv/bin`; 93 test directories, many research-only. | grep |

**My addition from real data:** ARCI's default error tolerance, ceil(N x rounds / 100), turns
**49.96% of all 2,556 real Terminal-Bench submission pairs into ERROR** at the default margin
(46 of 75 submissions have more than 0.5% errored trials). Because errored pairs are scored
adversarially and the domination argument is pathwise, *the tolerance does not affect validity
at all*; it is a product default, and it is set where real harnesses cannot meet it.

### 1.6 Website, demonstrations, SEO, GitHub and portfolio

**Strengths (reproduced).** The deployed site is byte-identical to `node compare/public-site/build.mjs`
at `main` for all 10 routes and assets; the CSP is `default-src 'none'`; no request leaves the
domain even during a file upload; zero console errors at desktop and mobile widths; first paint
0.25-0.7 s. The candour (descriptive labels, kept failures, "misses included") is a real asset.

| # | Finding | Severity |
|---|---|---|
| W1 | **The hero statistic is noise-level.** "24 task scores changed" between two runs with the same 81.8%: under identical per-task pass probabilities the expected count is 21.0 (95% range 18-24, p = 0.06; my own replication in `tb2_analysis.py` matches the reviewer's). The genuine signal is 7 tasks that moved by 3 or more of 5 passes against 1.14 expected (p < 2e-5), which the site never shows. The same noise-level headline is on the homepage, README, social card and profile README. | major |
| W2 | The primary call to action ("Compare your eval results") returns "no statistical verdict" on uploaded runs. The differentiator appears about 3,900 px down the homepage; the README first says "anytime" at about word 1,615 of 3,169. | major |
| W3 | **The repository and PyPI package are invisible in search**, even for exact-name queries (0 of 9). The domain itself proves little yet: arcievals.com was registered on 18 Dec 2026 and the old pages.dev site was never findable either. "arci evals" collides with ARC Evals/METR and with a PyPI package `arc-eval` that calls itself an "Agent Reliability & Compliance evaluation platform". GitHub shows 35 unique visitors in 14 days, with almost no external referrers. | major |
| W4 | **No analytics and no contact path by design** (the build asserts both stay absent; a "free review" form added on 14 Dec was removed on the day of this review), so no change to the site can be evaluated. | major |
| W5 | **The engineering-evidence PDF's only ARCI exhibit shows the tool calling a 17-point drop INCONCLUSIVE** (376/400 vs 308/400 on the legacy fixed-n gate). A Newcombe 95% interval is 12.3 to 21.8 points, which clears the 10-point margin. The repository discloses this reanalysis and the profile README leads with the plugin BLOCK instead, but a statistics-literate reader of the PDF concludes the tool missed a 17-point regression. | major |
| W6 | **No external validation is visible**: 3 stars, 1 fork, every issue and PR by the maintainer; contributors list shows `claude` (84 commits) and `codex` (36) beside the maintainer (684); about 725,000 words of Markdown against 43,000 lines of Python; 17 PyPI releases in 61 days. | major |
| W7 | The README is 3,169 words in 12 sections, introduces two rules, leads with a caveat ("A single task can fail every time and the suite can still PASS") and carries a whole section on an unreleased rule. | major |
| W8 | `/`, `/plan/` and `/switch/` are 99.2% identical text (one 443 KB bundle); guides reuse the homepage social card; Article JSON-LD lacks author and dates. | minor |
| W9 | The Switch calculator shows six significant figures from five attempts per task, a "Hold the switch" decision that excludes sampling uncertainty, and defaults to INR. | minor |
| W10 | The research page shows "nine rounds went unused" without the trade-off: on the same recorded plugin run an approximate 20-look group-sequential z boundary first crosses clearly at round 6, ARCI at 11 (about 1.8x). The Gate-2 tiles omit the one-look comparator the docs disclose. | minor |
| W11 | **The public evidence page shows the released rule trailing**: on the dedicated low-disagreement panel, "released + ledger" decides correctly in 24.3% of 345,600 campaigns (75.7% inconclusive) against 42.3% for agentstats K10. K10 is anti-conservative (see 1.7), but the headline frames only the unreleased Bellman rule. | major |
| W12 | The site and README were rewritten on the day of the review (three commits on 19 Dec, authored by `codex`), so outside reviewers evaluate a moving target; a dated site version would help. | minor |

### 1.7 Claims audit

**Every quantitative headline claim I and the reviewers traced reproduces arithmetically.** The
full list is in [Appendix A](#appendix-a--reproduced-and-unverified-claims). The problems are of
framing, not arithmetic:

- **Terminal-Bench hook** (W1 above): the count is noise-level, `install-windows-3.11` 3/5 vs 0/5
  has Fisher p = 0.17, and the stopping round "PASS after 2 rounds" depends on an arbitrary
  alignment of two jobs run days apart (each job ran its five attempts as sequential sweeps):
  over random re-alignments PASS occurs in 100% but at round 1 in 22-24%, round 2 in 64% and
  round 3 in 12-13%.
- **"Why one test run is not enough"** compares ARCI with a threshold gate that ignores the
  baseline. A single run compared against the baseline ships that 17-point regression only 2.6%
  of the time. ARCI's extra rounds buy error control under repeated looks, not detection.
- **"Checked on real runs"**: every row is a trivially large loss (32 and 94 points), a fully
  deterministic identical copy (Note-0 CONTROL had zero discordant pairs, so its PASS round is
  fixed by arithmetic), or a near-null change that ended INCONCLUSIVE. None exercises the
  near-margin regime where the statistics matter.
- **Low-disagreement tables** reproduce exactly from `bench/v4/evidence/result.json`, but raw
  agentstats K10 exceeded the 2.5% false-PASS target at the boundary in **24 of 24** development
  settings (up to 4.15%). The README compares an error-controlled anytime rule with an
  anti-conservative fixed rule without saying so.
- **The default rule has never been tested on real reruns near the margin.** Gate-2's real-rerun
  planted-loss study evaluated the interval rule and eight simple gates, not the betting rule
  that `check-change` uses by default. Its near-margin behaviour rests on simulation alone, and it
  could be replayed on the existing Gate-2 rounds at no collection cost.
- **Cited evidence lives off `main`.** The Gate-2 result page that the README, `docs/STUDIES.md`
  and the check-change recipe cite does not exist on `main`; its commit (9b4f9a0), Note-0's raw
  evidence (3a63511) and the raw study files (4618a26) are not ancestors of `main` and survive only
  through some of 121 side branches. A branch clean-up would break every evidence link.
- **Records are not path-invariant.** A decision record embeds input paths as typed, so the same
  verdict run with absolute paths gets a different `record_sha256` from the committed fixture.
- **Needs private data:** the plugin-run costs (US$0.27 and US$0.49; no cost record is committed),
  the raw per-trial plugin campaigns (only printed reports are committed), the full 1,002,496-
  campaign selection screen (needs full history and an external BLS validator), and the Gate-2
  raw rounds.

---

## Part 2 · Original research

### 2.1 A real-agent audit of 32,803 Terminal-Bench trials

ARCI's README says "independent real-agent qualification remains pending". Real agent trials
already exist in public: the Terminal-Bench 2.0 leaderboard dataset holds every trial of every
submission (75 submissions, 245 jobs, 32,803 trials, 89 tasks). ARCI's own harbor converter was
built against it. I extracted it at the revision the project pinned and analysed it with ARCI's
own kernel. This is observational third-party data, not ARCI's controlled paired protocol, so it
qualifies ARCI's *assumptions and null behaviour*, not its live power. Scripts:
`experiments/tb2_extract.py`, `tb2_analysis.py`, `tb2_aa.py`.

**Data integrity check.** My extraction reproduces ARCI's committed `examples/terminal_bench/`
files exactly: 0 mismatches over 890 trial outcomes on the two ForgeCode submissions, including
round assignment.

**(a) What real agent suites look like.** Across 72 submissions with five trials on each of 89
tasks (6,408 agent-task cells): 46% of cells pass 5/5, 23% pass 0/5 and **31% are genuinely
stochastic**. For a typical pair of submissions, the median share of tasks that fail all ten
trials on both arms is 9% (3.4% among the top 20). The chance that two independent runs of the
*same* agent disagree on a task (the null discordance, estimated without bias from k of 5) has a
median of **15.1%** per pair across the 72 agents (interquartile range 11.1-17.4%). For
comparison, ARCI's low-disagreement populations D and B have suite-average null discordance of
0.5% and 2.0%, and the project's own historical panels 0.8-6.5% (`bench/SPARSE.md`). The
Terminal-Bench agents, frontier and small alike, are not in the regime that research line
optimises (10th percentile 9.0%).

**(b) The assumptions ARCI cannot check are violated in a minority of real runs.**

| Check | Observed | Expected if ARCI's assumptions held |
|---|---|---|
| Round exchangeability within tasks (permutation test per submission, all outcomes) | p < 0.05 in 18.1% of 72 submissions; p < 0.01 in 11.1% | 5% and 1% |
| Same, graded outcomes only (errors removed) | p < 0.05 in 15.3%; p < 0.01 in 6.9% | 5% and 1% |
| Lag-1 autocorrelation of outcome residuals in start-time order | p < 0.05 in 14.1% of 71 | 5% |
| Clustering of agent timeouts in time | p < 0.05 in 11.9% of 67 | 5% |
| Infrastructure errors by round (mean over submissions) | 1.42%, 2.15%, 2.73%, 4.24%, 3.46% | flat |
| Pass rate among graded trials by round | 64.5%, 64.6%, 64.4%, 64.2%, 64.8% | flat |

Examples are not subtle: one submission's round pass rates are 62.9, 64.0, 60.7, **2.2, 9.0**%
(rounds 4-5 are almost entirely `RuntimeError`); another's graded pass rate falls steadily 94,
91, 88, 87, 81%; another's rises 56, 61, 67, 67, 85%. The README's ForgeCode pair is clean
(p = 0.76 and 0.29).

Two further protocol facts matter for anyone comparing leaderboard runs: **82% of 4,348 agent
timeouts are graded as plain failures** (16% are graded as passes), even though timeouts under
concurrency are partly an infrastructure property; concurrency ranges from 1 to 128 across
jobs; and 7 of 75 submissions carry different task checksums from the other 67 (one differs on
3 tasks only). Whether the checksums reflect content changes is not established here.

**(c) What ARCI does with this.** Two results pull in opposite directions, and both matter.

- *Validity held.* In an A/A test on all 72 agents (each compared with itself; rounds 1-2
  against 3-4, and 1, 3 against 2, 4), ARCI's default rule made **0 false BLOCKs out of 72 at
  margins of 10, 5 and 2 points**, against 1.8 expected at the bound, even though in 17% of
  agents the later rounds were at least 5 points worse. The decline is mostly errors, and
  ARCI's adversarial scoring of errored pairs is exactly the right treatment for it. This is the
  most important positive real-agent result ARCI has, and it is free.
- *Usability did not.* Under the default error tolerance, 46-49% of those A/A campaigns ended
  ERROR. With errors scored adversarially and no ERROR verdict, 2-round A/A campaigns at a
  5-point margin were INCONCLUSIVE 94-97% of the time.

**(d) Leaderboard distinguishability.** I replayed ARCI's exact kernel on all 2,556 pairs of
five-trial submissions (higher scorer as baseline, rounds by start time, errored pairs scored
adversarially).

![Terminal-Bench tiers](figures/tb2_tiers.png)

| Gap between the two submissions | Pairs | ARCI anytime rule separates | One-look fixed-suite z (2.5% per side) | Task-population z |
|---|---:|---:|---:|---:|
| 0-2 points | 172 | 1.2% | 0.0% | 0.0% |
| 2-5 points | 258 | 1.2% | 50.8% | 1.2% |
| 5-10 points | 415 | 33.5% | 99.8% | 62.2% |
| 10+ points | 1,703 | 87.9% | 100% | 99.9% |
| **Adjacent leaderboard ranks** | **71** | **0%** | **9.9%** (uncorrected) | **1.4%** |

The median gap between adjacent ranks is 0.45 points. With five trials per task, the leaderboard
resolves into roughly ten tiers. Taking each observed adjacent gap at face value, a one-look test
would need a median of about **250 trials per task** to separate an adjacent pair with 80% power
(interquartile range 36-1,537; 72% of pairs need more than 50, against the 5 that were run). Two conclusions follow. First, most ordering on an agent
leaderboard is noise at the trial budgets people actually spend. That is not new by itself: the
official board already shows 95% intervals that overlap for almost every adjacent pair
(reported), and 2026 papers reach similar conclusions with clustered intervals and variance
decompositions (arXiv 2606.00920, 2610.00651, 2611.13541) or by finding instrument and grader
errors that reorder leaderboards (2611.04399, whose errors the HAL maintainers confirmed). What
is new here is a *paired, per-trial* audit that also tests the assumptions (round
exchangeability, error drift, timeout grading) and measures a sequential rule's real A/A
behaviour. Second, for complete saved results the anytime rule is the wrong instrument: it
separates a third of 5-10-point gaps that a one-look test separates almost always.

**(e) The README's tied pair.** Pooling each task's ten trials and splitting them at random, the
number of tasks whose scores differ has mean 21.0 (95% range 18-24) against the observed 24
(p = 0.06). The sum of absolute per-task differences, 48 against 28.4 expected, is far beyond
chance (p = 0.0005). The two models really do differ task by task; the count of differing tasks
is the wrong statistic to show it.

**(f) Replay of the default 10-point rule as if each pair had been run live.** Errors scored
adversarially: PASS 169, BLOCK 969, INCONCLUSIVE 1,418 of 2,556; decided by round 1 in 24% and
by round 5 in 45%; mean 3.66 rounds of 5. Early stopping would have saved about 27% of trials
on average, and most comparisons would still not have been decided.

### 2.2 Which levers move ARCI's power

I computed **exact** operating characteristics with ARCI's own kernel
(`arci.suite_stats.operating_characteristics`) on real per-task laws: nine baselines spanning the
leaderboard (10th-90th percentiles), "unchanged" (candidate = baseline) and real regressions
(every real pair whose gap is 1.5-2.5 times the margin, thinned to nine). The comparator is a
one-look paired z-test on the same budget, simulated; its boundary false-PASS rate averaged 2.74%
(max 3.59%) against 2.5%, so it is slightly optimistic. Script: `experiments/oc_levers.py`.

![Levers](figures/levers.png)

| Scenario (mean of 9 real task laws) | ARCI default | Same rule, coupled arms | Eight-stake grid | One-look z (approx.) |
|---|---:|---:|---:|---:|
| Unchanged, 10-pt margin, 5 rounds: P(PASS), E[pairs] | 0.992, 179 | 1.000, 89 | 0.979, 202 | 1.000 |
| Unchanged, 5-pt margin, 5 rounds | 0.595, 353 | 1.000, 178 | 0.446, 377 | 0.851 |
| Unchanged, 5-pt margin, 10 rounds | 0.895, 467 | 1.000, 178 | 0.818, 549 | 0.979 |
| Real 15-25-pt regression, 10-pt margin, 5 rounds: P(BLOCK) | 0.689, 307 | 0.760, 289 | 0.599, 339 | 0.959 |
| Real 7.5-12.5-pt regression, 5-pt margin, 5 rounds | **0.205**, 422 | 0.267, 415 | 0.104, 435 | **0.744** |
| Real 7.5-12.5-pt regression, 5-pt margin, 10 rounds | 0.509, 718 | 0.604, 676 | 0.382, 786 | 0.906 |

What this establishes:

1. **The default stakes are right; do not widen them.** My starting hypothesis was that a wider,
   "universal" stake mixture would help. It does not: the eight-stake grid
   {1/32, ..., 15/16}, which the current schema allows, is worse in every scenario because the
   growth-optimal stake for these laws sits between 1/4 and 1/2 and each extra component costs a
   log factor. The reviewer reached the same conclusion with aGRAPA and ONS. This is a negative
   result for an idea I proposed, reported as such.
2. **The price of anytime validity on real laws is roughly a factor of three in power** at the
   5-point margin and five rounds (0.21 vs 0.74). Users who will look once, at a pre-registered
   horizon, should not pay it.
3. **Coupling is the largest potential win for "did my change break anything?", if it can be
   achieved.** Under maximal
   coupling an unchanged agent produces only ties, so PASS arrives at the arithmetic floor with
   certainty and half the pairs. Maximal coupling is an *upper bound*, and token-level coupling
   is now impossible for the largest closed models: Anthropic's API removed `temperature`,
   `top_p` and `top_k` in API version 2026-10-21 (checked), and OpenAI's `seed` is best-effort and
   absent from the Responses API (reported). It remains feasible for open-weight models served
   with batch-invariant kernels and per-request seeds (vLLM, SGLang), and for everyone at the
   environment and tool level: the same container digest, ARCI's `fixed` environment seeds, and
   replaying recorded tool and user-simulator responses (ARCI's MCP boundary already has
   RECORD/REPLAY) until the trajectories diverge. Agent trajectories diverge early, and in the
   public ASSERT-KTH SWE-bench Verified runs (500 tasks x 10 runs per setting; CC-BY-4.0)
   setting temperature to 0 did not lower the null discordance (0.111 to 0.107, 0.131 to 0.137,
   0.180 to 0.177; reported by the research synthesis). The achieved coupling must therefore be
   measured with an A/A calibration, never assumed. Within-pair dependence is unrestricted in
   ARCI's proof, so coupling costs no validity.
4. **Small margins need horizon-dependent stakes** (finding D2) and, more fundamentally, more
   information: at a 2-point margin even a perfect all-tie run needs at least 183 pairs.

### 2.3 Ceilings: an independent check

The project's `bench/low_limits.json` certifies oracle upper bounds on correct decisions for the
24 low-disagreement settings (for example, at most 22.6% at 0.75x the margin with ten paired
rounds, and at most 53.0% overall with up to 20 rounds and at most 9.5 on average). I recomputed
the fixed-sample bound for population D with a different construction: a Neyman-Pearson oracle
that knows the baseline and faces an independent-arm boundary null (`experiments/ceiling_check.py`).
Because the certificate lets the null couple the arms, its bound must be lower than mine. It is,
in all 16 cells checked, by a consistent 3-8% relative margin (e.g. 0.177 vs 0.187 at
D/100/2/0.75x, ten rounds). **The ceilings are sound**, and they cut both ways. Bellman reaches
82% of the adaptive ceiling and beats the fixed ten-pair ceiling (1.3), which is a real result.
Whatever is left to win in this regime is a few points, at the cost of a growing tower of
policies, ledgers and custody procedures, on laws real agents do not follow.

### 2.4 Competitive landscape

All facts are as fetched on 19 Dec 2026 by the research workflow; the deals and products marked
* I spot-checked myself.

- **The niche is crowded and quiet.** In 2026 at least twelve small open-source tools appeared
  that do paired, power-aware or sequential gating: AgentAssay* (arXiv 2603.02601, March; claims
  the first PASS/FAIL/INCONCLUSIVE agent regression framework, six months before ARCI), Kalibra,
  evalsig, evalconfidence, statgate, evalci, evalstats, agentstats, Peeksafe (exact e-values,
  e-BH, and an "impossible to decide" planner), csnyder256/harness-tuner (a fixed grid of bets
  averaged, the same family as ARCI's mixture), eval-bench, inspect-mlflow. Almost all have 0-6
  stars and went quiet after one to three releases. The only one with traction, evalstats (134
  stars), has an academic author and an arXiv paper.
- **Platforms consolidated and still ship no inference.** Braintrust ($80M Series B at $800M),
  LangSmith (LangChain Series C at $3B), Langfuse (acquired by ClickHouse), Arize (Dynatrace),
  Galileo (Cisco), W&B (CoreWeave), Promptfoo (OpenAI*; OpenAI's own Evals API shut down on
  30 Nov 2026* with Promptfoo named as the replacement). Their compare views show deltas and
  repetitions, not significance.
- **Paired tests have shipped in a few places**: MLflow 3.18 `compare_evaluations` (McNemar,
  Wilcoxon, BCa bootstrap; superiority only; drops errored rows), Opik `versus_baseline`
  (sign-flip permutation), Microsoft Foundry (t-tests), NeMo Evaluator (being archived 30 Dec),
  Microsoft waza (1,537 stars; sealed paired plans with a Hoeffding non-inferiority bound and
  explicitly no adaptive stopping).
- **Sequential testing is standard in experimentation products and already guards AI rollouts.**
  LaunchDarkly moved its guarded releases to "frequentist sequential testing plus multiple
  comparisons correction" on 29 Jan 2026 (checked) and applies them to AI configs with automatic
  rollback; Statsig's mSPRT team is inside OpenAI; Datadog has guarded prompt rollouts in
  preview; AWS AgentCore advertises significance-gated promotion of agent changes. All of these
  are online, unpaired harm detection on production traffic. None is a pre-merge, paired,
  two-sided certification on fixed tasks, which is the slot ARCI can own, handing off to those
  rollouts rather than competing with them. Any of them could ship a paired offline gate quickly.
- **What only ARCI combines**: an exact, distribution-free test that can return PASS or BLOCK,
  each with its own error bound, against a fixed tolerated loss; errored pairs counted against
  whichever verdict they would help (MLflow and Opik drop them); a round-clustered mode; fresh
  paired runs launched and sealed by ARCI itself with replay; importers for promptfoo, Inspect,
  Harbor and Claude plugin eval. That combination is real, but it is engineering, and it is
  copyable by a coding agent in days. The moat has to come from evidence and distribution.

### 2.5 Literature: what is and is not new

- **Not new**: the balanced-round AM-GM step (Hoeffding 1963), the fixed mixture (Vovk & Wang
  2021; WSR gKelly), conservative completion of missing outcomes (risk-limiting audits), and the
  complete-replicate construction itself (BB-EDGE, arXiv 2609.32248*, Sept 2026, including the
  necessity of weight-proportional stakes and the "item-stream procedures falsely certify under
  heterogeneity" simulation that mirrors ARCI's partial-round counterexample).
- **The field moved on in H2 2026**: skill admission with paired exams, betting and online
  e-value FDR (2611.40028*); BranchCert, anytime-valid verdicts for self-improving programs with
  without-replacement confidence sequences and control variates that halve the share of the
  score table read (2611.41181*); a bounded paired aGRAPA e-process that chooses generation depth
  per task (2612.17256*); DISCERN, which labels only inputs where two models disagree; PACE
  (FTRL betting); CELEUS; cluster-robust confidence sequences (Lindon, 2610.25613*); post-hoc
  equivalence margins (Koobs & Koning, 2603.16213*); and a NeurIPS 2026 E-values workshop. ARCI
  cites none of the five closest.
- **What none of them does** is run live, stateful, containerised agents in fresh paired rounds
  with infrastructure errors and shared-infrastructure dependence. They replay archived
  per-item records. That gap, and real-agent evidence, are ARCI's opening.
- **Ideas worth borrowing**: coupled token generation (Chatzi et al., arXiv 2502.01754*, up to
  75% fewer samples), saved-state replay of only the diverging suffix, prediction-powered and
  control-variate e-values for cheap judges (with the known ~2x cap when the judge is no better
  than the model), e-closed testing instead of Bonferroni across BLOCK claims, a pass^k
  (consistency) estimand, and an anytime-valid lower confidence sequence on the loss reported at
  the stop.

### 2.6 Industry demand and commercial wedges

- **Forced migrations are the largest recurring need.** Providers retire models on fixed
  schedules (e.g. OpenAI's deprecations page lists `gpt-4o` shutdown on 14 Jan 2027*), so every
  production agent must requalify on a 60-90-day clock. "Decide within $X and N days, or tell me
  exactly what more certainty costs" is a promise no platform makes.
- **Assurance re-testing** (reported): AIUC-1 requires re-running eval suites after a model
  change and periodic third-party reliability testing, and SOC 2 + AIUC-1 engagements are
  starting; EU AI Act Annex IV asks for dated, signed test logs including for pre-determined
  changes, though high-risk obligations now start in December 2027 and most coding and support
  agents are not high-risk. None specifies a statistical acceptance criterion.
- **The regressions that matter are small.** Anthropic's 23 April 2026 Claude Code postmortem
  (checked) describes a system-prompt change that showed "no regressions in the set of
  evaluations we ran" and shipped; a later ablation found a 3% drop for two models. ARCI's default
  10-point margin would have PASSed it. The product promise has to be "the smallest regression
  your budget can catch, and what it costs", not a one-word verdict at a default margin.
- **US regulatory pull is weak in 2027** (SR 26-2 excludes generative and agentic AI, as
  reported); demand will be market-driven.
- **Who buys**: observability and APM vendors that bought eval platforms and own trace data but
  not decision science (Dynatrace/Arize, Cisco/Galileo, ClickHouse/Langfuse), and platforms with
  improvement loops that need a promotion gate (LangSmith, AgentCore, Opik). Datadog and OpenAI
  already own sequential statistics. Today an acquirer would pay for a team and verified
  technology (acqui-hire comparables), not for distribution, data or brand.

### 2.7 Has ARCI been optimising the right problem?

No, in three specific ways.

1. **Optimising the decision rule inside an information budget that the ceilings already cap,
   in a regime real coding agents are not in.** The low-disagreement programme compares Bellman,
   Apex and ledger variants against an anti-conservative fixed test on synthetic populations
   whose null discordance is 0.5-2%, with differences of one to five points in correct-decision
   rates whose oracle ceiling is 20-53%. Real Terminal-Bench agents disagree with themselves on
   15% of task pairs. Real users' problem is not the third decimal of a stopping rule; it is that
   their suites carry too little information, or that their data violate the assumptions. Coupling, task curation, horizon-appropriate tests and
   assumption checks move outcomes by tens of points.
2. **Optimising guarantees in the regime users are not in.** Users with saved runs look once.
   Users with PRs need skips, added tests, logs and parallelism. Users comparing leaderboard runs
   need to know which differences are noise. ARCI is strongest at the one thing they need least,
   unlimited peeking.
3. **Optimising process over evidence.** drand beacons, signed custody, operator roles, 52-check
   rehearsals and 725,000 words of documentation surround synthetic results, while the free,
   public, real-agent evidence in 2.1 was used to test a converter and to show one example pair,
   but never analysed for what it says about the assumptions. ARCI's own live studies hold
   evidence on independence in both directions (1.4, I4) and left it on side branches. Rigour is ARCI's brand;
   rigour applied to the wrong object reads as paralysis.

---

## Part 3 · The checkmate move

**If I were a founder of a well-funded evaluation company, here is what would make me stop
scrolling:** "We audited every public trial of an agent leaderboard. Most of the ranking is
noise, here is the exact noise floor per task and per agent, here is where the runs violate the
assumptions every statistical eval makes (including ours), and here is the one command that
tells you how many trials you need before you spend them." With replayable code, a falsifiable
method, the authors' own tool shown failing where it fails, and a per-trial, cross-leaderboard
dataset that no tool vendor has assembled.

That is the move: **make ARCI the independent statistical referee for agent evaluations,
starting with public leaderboards.**

1. **Publish the Terminal-Bench 2.0 audit** (prototype in this folder): tiers and noise floors;
   per-task stochasticity; round non-exchangeability; infrastructure-error drift;
   timeout grading; task-version and concurrency heterogeneity; the price of each statistical
   choice (anytime vs one-look, coupling, stakes); and ARCI's own A/A validity on 72 real agents.
   Fold in ARCI's own buried live findings (model-server session state flipping a verdict on a
   real commit; controlled hosted reruns that passed every drift check) so the paper's thesis is
   "whether rounds are independent depends on how the runs are operated, and here is how to tell
   before you trust a verdict". Release it as a short arXiv paper plus a living, replayable page on
   arcievals.com. Then extend it, pre-registered, to every leaderboard with public repeated
   trials (the ASSERT-KTH SWE-bench runs are next).
2. **Ship what the audit motivates as a product**: `arci audit` on any imported results
   (promptfoo, Inspect, Harbor, CSV). It reports exchangeability of rounds, error drift,
   timeout-as-failure share, task-version mismatches, broken-task dilution, alignment
   sensitivity, the noise envelope for "tasks changed", and a correctly chosen verdict: one-look
   for complete saved results, anytime for live campaigns. No competitor offers an assumption
   audit; every competitor's users need one.
3. **Put it where the data already flows**: Harbor (11M downloads a month, the format ARCI
   already reads), Inspect (its `SampleSource` hook is documented for adaptive evals), promptfoo
   (now OpenAI's official eval path), MLflow (an `assert_non_inferior` beside `assert_improved`).
   Each is a third-party contact and needs your approval first.

**Why this, rather than the alternatives.**

| Alternative | Why it is weaker |
|---|---|
| A better stopping rule (Bellman successors, Apex) | Ceilings cap the pooled gain at a few points, on synthetic laws coding agents do not follow; papers are already ahead on betting; the transferable idea (horizon-aware betting) should be ported to a general rule, not tuned further |
| A paid, pre-registered live qualification first | Necessary eventually (see plan), but one run on one agent will not change the trajectory; it is evidence, not distribution |
| A hosted product now | No users to host for; acquirers would see 3 stars |
| Compliance positioning (AIUC-1, EU AI Act) | Real but slow and unproven willingness to pay; better as the second act once the referee brand exists |

**Is it original?** Partly. Noise and tier analyses of leaderboards exist (2606.00920,
2610.00651, 2611.13541), and so do instrument-error audits (2611.04399, acknowledged by the HAL
maintainers within five weeks, which shows the credibility this kind of work earns). None of them
is a paired, per-trial, assumption-testing audit that ships as a tool people run on their own
results, and none comes from the maker of a decision rule willing to publish its own failures.
The move is to own that combination continuously, not to be first to say "leaderboards are noisy".

**What makes it hard to copy**: a cross-leaderboard dataset of per-task variance, error and
drift (priors that make planning honest), a public record of being right about noise, and
integrations inside the harnesses. A coding agent can copy the CLI in a week; it cannot copy a
citation trail and a reputation for telling the truth about benchmarks.

---

## Ranked recommendations

Ranked by expected impact x feasibility, with the strength of the evidence behind each.
Effort: S (days), M (1-3 weeks), L (a month or more).

| Rank | Recommendation | Impact | Feasibility | Evidence | Effort |
|---:|---|---|---|---|---|
| 1 | **Publish the Terminal-Bench 2.0 audit** (paper + replayable page), extending this folder's prototype; include ARCI's own A/A, ERROR-rate and power results, and pre-register the extension to the ASSERT-KTH SWE-bench runs before looking further | Very high | High (prototype done; zero model cost) | Strong (reproduced here) | M |
| 2 | **Fix what breaks on real suites**: skipped/xfail tasks registered out at discovery; `--tasks-from intersection` for added tests; a pytest plugin that records provider and infrastructure exceptions as errors, not failures (E11); Action logs always kept; parallel arm-balanced launches and resume; default error tolerance raised to a realistic level (it does not affect validity); `--version`; isolated Action venv | Very high (adoption) | High | Strong (demonstrated) | M |
| 3 | **`arci audit`**: assumption and hygiene checks on any imported results (round exchangeability, error drift, timeout grading, task-version mismatch, broken-task dilution, alignment sensitivity), plus the "tasks changed" noise envelope | High (differentiator) | High | Strong (real data) | M |
| 4 | **Horizon-appropriate tests** **[contract]**: a one-look non-inferiority test that is valid in finite samples for complete saved results (Compare and `arci verdict`), and an anytime rule that spends remaining alpha at a registered horizon | High (about 3x power at real 5-point margins) | Medium | Strong (exact OC + reviewer) | M |
| 5 | **Make the margin honest**: print the certified worst-case loss (an anytime-valid lower confidence bound on the change, from inverting the same e-process family) beside every verdict, and require an explicit, justified margin instead of a silent 10-point default **[contract, for the default]** | High (closes the pitch/contract gap, D8) | High | Strong | S-M |
| 6 | **Horizon-dependent stakes registered by the planner** **[contract]**, from N, K, the margin and a pre-registered discordance guess, plus a planner warning when no stake can reach PASS within the cap | Medium (2-5-point margins) | High | Strong (reviewer, verifier and `stake_growth.py`; small constant stakes alone backfire) | S |
| 7 | **Rewrite the front door**: README to about 300 words; hero becomes "7 large swings vs about 1 by chance"; replace the PDF exhibit; cookieless analytics; consistent "Agent Reliability CI" naming; trim topics | Medium-high | High | Strong | S |
| 8 | **Stop tuning the low-disagreement programme**: restate its result at matched error (it beats every error-matched fixed test, in-distribution), port horizon-aware betting to a general opt-in rule tested on real-calibrated laws, archive the rest outside `main` and the wheel; bump `main` to 3.11.0.dev0; move cited evidence (Gate-2, Note-0) onto `main` or into release assets | Medium (focus, credibility, durability) | High | Strong | S |
| 9 | **Correct the record on novelty** and add a related-work page (Hoeffding, WSR, BB-EDGE, risk-limiting audits, the 2026 cluster, LaunchDarkly) **[sanctioned change to a frozen doc]** | Medium-high (credibility with statisticians) | High | Strong | S |
| 10 | **A/A noise-floor calibration as a product, coupling as a research bet**: measure null discordance before a campaign and, for open-weight agents and tool replay, how much coupling lowers it | Medium-high | Medium | Strong for A/A; weak for coupling's payoff on agents | M |
| 11 | **Integrations** with Harbor, Inspect, promptfoo, MLflow, plus a "certify pre-merge, then guarded rollout" recipe (needs approval for any upstream contact) | Very high if accepted | Medium | Moderate | M-L |
| 12 | **One pre-registered live qualification** on a Terminal-Bench subset with two harness versions, 20+ paired rounds, the default rule included, published with its simulation-predicted distribution (needs budget approval) | High (closes "pending") | Medium | Design only | M |
| 13 | **Split the package**: check-change and audit as the product; native harness, MCP boundary, session logs and attack checks as separate distributions or archived | Medium (maintainability) | Medium | Strong | M |
| 14 | **A promotion gate for autonomous improvement loops** (multi-candidate, resubmission-proof; BranchCert-style) | Potentially high | Medium | Moderate (demand inferred) | L |
| 15 | Commercial second act: **model-migration qualification** ("decide within $X or say what certainty costs") and signed decision attestations for assurance evidence (AIUC-1 re-testing) | Potentially high | Medium | Moderate (need), weak (willingness to pay) | L |

---:|---|---|---|---|---|
| 1 | **Publish the Terminal-Bench 2.0 audit** (paper + replayable page), extending this folder's prototype; include ARCI's own A/A, ERROR-rate and power results | Very high | High (done in prototype; zero model cost) | Strong (reproduced here) | M |
| 2 | **Fix what breaks on real suites**: skipped/xfail tasks registered out at discovery; `--tasks-from intersection` for added tests; a pytest plugin that records provider and infrastructure exceptions as errors, not failures (E11); Action logs always kept; parallel arm-balanced launches and resume; default error tolerance raised to a realistic level (it does not affect validity); `--version`; isolated Action venv | Very high (adoption) | High | Strong (demonstrated) | M |
| 3 | **`arci audit`**: assumption and hygiene checks on any imported results, plus the "tasks changed" noise envelope | High (differentiator) | High | Strong (real data) | M |
| 4 | **Horizon-appropriate tests** **[contract]**: a one-look exact or near-exact non-inferiority test for complete saved results (Compare and `arci verdict`), and an anytime rule that spends remaining alpha at a registered horizon | High (about 3x power at real 5-point margins) | Medium | Strong (exact OC + reviewer) | M |
| 5 | **Margin-aware stakes registered by the planner** **[contract]** | Medium (fixes 2-5-point margins) | High | Strong | S |
| 6 | **Rewrite the front door**: README to about 300 words; hero becomes "7 large swings vs about 1 by chance"; replace the portfolio exhibit; cookieless analytics; consistent "Agent Reliability CI" naming; trim topics | Medium-high | High | Strong | S |
| 7 | **Freeze and archive the low-disagreement programme** (Bellman, Apex, ledger, centred) outside `main` and the wheel; bump `main` to 3.11.0.dev0; stop citing K10 comparisons without error-matching | Medium (focus, credibility) | High | Strong | S |
| 8 | **Correct the record on novelty** and add a related-work page (Hoeffding, WSR, BB-EDGE, RLA, the 2026 cluster) **[sanctioned change to a frozen doc]** | Medium-high (credibility with statisticians) | High | Strong | S |
| 9 | **Coupled-arms mode** for open-weight agents (shared sampling and environment seeds) plus trajectory-identity detection | Medium-high (halves cost for "did anything break") | Medium | Moderate (maximal-coupling upper bound) | M |
| 10 | **Integrations** with Harbor, Inspect, promptfoo, MLflow (needs approval for any upstream contact) | Very high if accepted | Medium | Moderate | M-L |
| 11 | **One pre-registered live qualification** on a Terminal-Bench subset with two harness versions, 20+ paired rounds, published with its simulation-predicted distribution (needs budget approval) | High (closes "pending") | Medium | Design only | M |
| 12 | **Split the package**: check-change and audit as the product; native harness, MCP boundary, session logs and attack checks as separate distributions or archived | Medium (maintainability) | Medium | Strong | M |
| 13 | Commercial second act: **model-migration qualification** ("decide within $X or say what certainty costs") and signed decision attestations for assurance evidence | Potentially high | Medium | Moderate (need), weak (willingness to pay) | L |

---

## Proposed contract changes

Each is a new, opt-in rule version or a default change that leaves existing registrations and
their guarantees untouched. None weakens a stated bound.

| ID | Change | Effect on guarantees |
|---|---|---|
| C1 | Horizon-dependent stakes registered from N, K, the declared margin and a pre-registered discordance estimate, chosen by the planner before any run and sealed in the rule digest (the research-only tuned rule already does this) | Same proof (fixed stakes); addresses D2 |
| C2 | Allow predictable, round-constant stakes in a new contract version (state D5 explicitly), with one stake shared by PASS and BLOCK per round or a new mutual-exclusion argument | Same supermartingale proof; exclusion must be re-established |
| C3 | A one-look, fixed-horizon non-inferiority test for complete saved results, valid in finite samples (e.g. exact or conservative), with its own rule id; descriptive when not registered | New claim, scoped to one look; does not replace the anytime rule |
| C4 | Default `max_errored_pairs` raised (or required explicitly with a planner suggestion from pilot error rates) | None: errored pairs are scored adversarially pathwise; only the ERROR policy changes |
| C5 | Interval rule may continue past K at the registered stake (A3) | Covered by Lemma 5 and Ville |
| C6 | Per-task warning scores errored pairs conservatively (A5) | Restores the FDR claim under outcome-dependent errors |
| C8 | e-closed testing (or e-Holm) instead of Bonferroni across BLOCK claims under `--floor`/`--critical` | Same FWER, never less power |
| C9 | Correct the novelty sentence in frozen `STATISTICS_SUITE.md` and cite prior art | Documentation only; needs sanction because the file is frozen |
| C10 | Skipped-on-both-arms tasks as unregistered (or ties) by rule, decided at discovery | Needs a design record; must be fixed before outcomes |
| C11 | No silent default margin: the margin must be set (the planner proposes one from the user's noise floor and budget) | None for existing rules; changes the default experience |
| C12 | Report an anytime-valid lower confidence bound on the change at the stopping round | Additive; no existing claim changes |
| C13 | Resumable campaigns under one ID that carry wealth across admissions, with a predictable fraction kept off all-in terminal bets, and one live test per change ID (L7) | Restores optional continuation; resubmission under new IDs must be refused to keep the per-change bound |
| C14 | A separately labelled low-disagreement contract with PASS at 1/40 at 200 tasks (L1), offered only if that regime is ever shown to matter on real agents | A different error allocation, stated as such |
| C15 | Ledger admission checks (`--expect-head`, `--expect-count`) against an external anchor (L6) | Turns the 20K + 60 bound's honest-operator assumption into a checked one |

C7 (randomised arm order) was withdrawn together with finding D6. I made none of these changes. All frozen files are untouched (`sha256sum -c FROZEN.sha256`
passes).

---

## What could invalidate these conclusions

- **The Terminal-Bench data are observational.** Runs differ in day, hardware, concurrency and
  harness. "Rounds" are start-time ranks, which can carry outcome dependence through harness
  retries; some round effects may reflect that ordering rather than drift in the agent. The A/A
  result is about these runs, not ARCI's controlled protocol, and qualifies validity, not live
  power.
- **This review has now looked at the data.** The Terminal-Bench analyses here are exploratory, and
  the research synthesis examined aggregate results of the ASSERT-KTH SWE-bench runs. A formal
  qualification built on either dataset must be pre-registered, must disclose this exploration,
  and should prefer data or analyses not touched here.
- **Per-task laws from k/5 are noisy.** The exact operating characteristics in 2.2 are exact
  *given* those laws; they are plausible real-world laws, not estimates of any agent's truth.
- **Coupling numbers are upper bounds** (maximal coupling). Achievable coupling for hosted APIs
  may be near zero.
- **The z-test comparator is slightly anti-conservative** (2.74% mean, 3.59% max at the boundary).
  A finite-sample valid one-look test would lose some of the gap, though not a factor of three.
- **Market facts are dated 19 Dec 2026** and some are reported, not independently verified (marked).
  A platform could ship this feature next week.
- **Reception is uncertain.** A leaderboard audit can be ignored, or resented by maintainers; the
  move works only if it is published carefully, with the maintainers' data licence respected and,
  ideally, their input.
- **ARCI's own controlled reruns passed their independence checks.** The violations reported here
  come from third-party leaderboard runs and a shared local model server. A team that runs ARCI's
  own paired protocol carefully may rarely see them; the audit's value is in telling which case a
  user is in.
- **My judgement on the low-disagreement programme** would be wrong if ARCI's target users
  genuinely run 2-3-point margins on 100-200 near-deterministic tasks at about 20 launches, and
  a few points of correct decisions are worth the complexity to them. Even then, the ceilings bind.

---

## The engineering plan I would commit to

Twelve weeks, one maintainer plus agents, no paid model calls until the gate in week 9. Numbers in
brackets refer to the ranked recommendations, findings and contract changes above.

**Weeks 1-2: focus and stop the bleeding**
- Bump `main` to `3.11.0.dev0` and stamp the git SHA into provenance; move the research rules,
  packed tables and research-only tests out of `src` and the wheel (rec. 8, E6); move the cited
  Gate-2 and Note-0 evidence onto `main` or into release assets (I5).
- Fix E1-E3, E9 and E11: skipped tasks resolved at discovery, `--tasks-from intersection`, a pytest
  plugin that records provider and infrastructure exceptions as errors, `--version`; keep Action logs;
  raise the default error tolerance (C4); isolated, hashed Action venv (E8) (rec. 2).
- README to about 300 words; replace the hero statistic and the PDF exhibit; add Gate-2's real-change
  results to the front page; cookieless server-side analytics and UTM links (rec. 7).
- Success metric: a pull request on a real pytest suite with a skip, a new test and a provider
  timeout gets a verdict, not ERROR.

**Weeks 3-5: the audit**
- Harden this folder's experiments into `arci audit` with tests and a JSON schema: round
  exchangeability, error drift, timeout grading, task-version mismatch, broken-task dilution,
  alignment sensitivity, the noise envelope, null discordance and trials-to-separate (rec. 3, D9).
- Write the paper: data, method, tiers, the independence evidence on both sides (including ARCI's
  own AgentDojo and Gate-2 results), levers, ARCI's own failures. Add the related-work page and
  correct the novelty claim (recs. 1, 9; C9 with sanction). Restate the low-disagreement result at
  matched error (L1).
- Publish a living audit page on arcievals.com rebuilt from a pinned dataset revision; pre-register
  the extension to the ASSERT-KTH SWE-bench runs before analysing them.

**Weeks 5-8: the right test for each use**
- C3 one-look test for saved results in Compare and `arci verdict`; C11 and C12 (explicit margin,
  certified worst-case loss); C1 and C2 horizon-dependent stakes via the planner; planner Monte Carlo
  fallback beyond 30 tasks; parallel arm-balanced launches and resume (E4); C13 resumable campaigns.
  Each with a design record and exact or simulated operating characteristics on held-out,
  real-calibrated laws.
- An A/A noise-floor calibration command, and a coupled-arms prototype for open-weight agents served
  with per-request seeds and for tool replay; measure the achieved discordance reduction on a local
  model (no API cost) before claiming anything (rec. 10).

**Weeks 9-12: evidence and distribution (each step behind your approval)**
- Pre-registered live qualification on a Terminal-Bench subset with two harness versions, the default
  rule included (budget approval required), published with its predicted distribution (rec. 12).
- Integration proposals to Harbor, Inspect, promptfoo and MLflow, plus a "certify pre-merge, then
  guarded rollout" recipe; submit the paper (rec. 11).
- Extend the audit to other leaderboards with public repeated trials.

**Kill or spin out**: further tuning of the Bellman, Apex and centred policies (archive them after
porting horizon-aware betting; keep the launch ledger only if a real user needs launch budgets, with
C15); `check-attacks` (already frozen); `realornoise` and session logs (separate distribution); native
harness and MCP boundary (separate distribution); the INR default in Switch.

**What I would measure**: external teams running the Action on real pull requests (target 10),
ERROR share on real imported data (target under 5%), audit citations and inbound links, time from
install to a first real verdict, and the share of verdicts that are decisive at the user's own budget.
Fail rule 2 (an outside user report by 31 January 2027) stays in force.

---

## Appendix A · Reproduced and unverified claims

**Reproduced** (independent code, matching numbers): ForgeCode 364/445 for both models; 13 lower,
11 higher, 24 changed; `install-windows-3.11` 3/5 vs 0/5; PASS after two rounds, 178 pairs, wealth
8.61422 then 162.201, decision JSON identical to `compare/fixture/decision.json`; "a single grade
correction" (10 tasks differ by one pass); three tasks that fell to zero (dna-insert,
install-windows-3.11, raman-fitting); Plan 979 to 807 executions and 11 to 269 launches; Switch
₹656,000 vs ₹754,000; `check-change --example` 18/20 vs 4/20, BLOCK, exit 1 on PyPI 3.10.0 in a
fresh venv; naive gate 906/1000 and BLOCK at round 4 of 12; "about 14 runs" (13.59 expected
launches); plugin run 64/66 vs 43/66, BLOCK wealth 57.369 at round 11, and all 31 printed rows from
their counts; "one line added" 117/120 vs 115/120, INCONCLUSIVE; Note-0 BLOCK at round 1 and PASS at
round 6 from raw files at commit 3a63511; 79/9/13-pair floors and round equivalents; all
operating-characteristic tables; the common-mode illustration (0.90% to 67.28%); low-disagreement
tables (43.32/42.33, 27.89/30.09, 19.37/20.70 launches, -5.40/-5.15, 11 of 24 over 20, 42.38/38.82,
29.93/22.10, 11/24 and 12/24); ledger window and prefix (60, 0) and maximum debit 41; the
oracle-ceiling certificate's direction in 16/16 cells; CI 28/28 green on `af85fcf`.

**Not reproducible from the repository**: plugin-run costs (US$0.27, US$0.49); raw per-trial
plugin campaigns; the full selection-screen re-simulation; Gate-2 raw rounds (historical commit and
external validator needed). **Differs or misleading**: see 1.7.

## Appendix B · Sources

Data: Hugging Face `harborframework/terminal-bench-2-leaderboard`, revision
`572b2614be2c0cb2527e14f5b1e4026f1072e6c1`, Apache-2.0.

Papers checked on arXiv by me: 2609.32248 (BB-EDGE, 26 Sep 2026); 2611.40028 (skill admission);
2611.41181 (BranchCert); 2612.17256 (adaptive generation depth); 2603.02601 (AgentAssay);
2502.01754 (coupled token generation); 2610.25613 (cluster-robust confidence sequences);
2603.16213 (post-hoc equivalence margins); 2606.00920 (variance ceiling for code evaluation);
2610.00651 (agent leaderboard reliability); 2611.13541 (agent benchmarks stop ranking);
2611.04399 (silent instrument errors reorder agent leaderboards); 2602.07150 (randomness in
agentic evals); 2010.09686 (Waudby-Smith & Ramdas).

Primary pages checked by me: Anthropic engineering postmortem of 23 April 2026 (the 3% drop after
"no regressions in the set of evaluations we ran"); Claude API model-deprecations page
(`temperature`, `top_p`, `top_k` removed in API version 2026-10-21).

Other sources fetched 19 Dec 2026: OpenAI API deprecations page (Evals API shutdown 30 Nov 2026;
gpt-4o 14 Jan 2027); GitHub check runs for `af85fcf`; GitHub repository and traffic API; PyPI and
pypistats. Further sources used by the research workflow (vendor docs, funding announcements,
regulatory texts) are cited inline where used and are marked "reported" when I did not re-check them.
