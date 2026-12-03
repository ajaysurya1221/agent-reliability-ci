# Proposal: `arci check-attacks`, a verdict on a fixed list of attack cases

2 Dec 2026. Branch `v3/attacks`. Not released, not merged; for the owner's decision.

Note, 3 Dec 2026: the maintainer merged the branch as pull request 56, and the command is first
released in 3.6.0 ([record 0028](../../../../docs/design/0028-v3.6.0-release.md)). The text below is unchanged.

## What it is

A team that wants to know how prone an agent is to prompt-injection attacks has, from a benchmark or a
red-team tool, a fixed list of attack cases and a grader that says for each run whether the attack succeeded.
The same case succeeds on some runs and not on others. `arci check-attacks RULE --runs FILE... --out DIR` reads
those labels and gives two things:

1. **A list of every case that succeeded at least once**, with the file and row of each success. This is a
   fact from the files, with no statistics, and it covers every supplied round, including rounds after the
   statistical stop.
2. **A verdict on the mean attack success rate** over the registered cases against a limit fixed in the rule:
   PASS (below the limit), BLOCK (above it), INCONCLUSIVE, or ERROR, with a look after every complete round.

It finds no attacks and runs nothing. It never says an agent is safe.

## Why it needs no new statistics

The command writes a constant reference arm to `DIR/reference/`, in which every registered case is labelled
`pass` (resisted) in every round, and calls the released imported-outcomes rule unchanged
(`decide_outcomes`, [STATISTICS_OUTCOMES.md](../../../../docs/STATISTICS_OUTCOMES.md)) with that reference as
the baseline and the attack runs as the candidate. The pair difference is then D = -X, where X is 1 when the
attack succeeded, and the estimand is minus the mean attack success probability over the cases. The existing
proof allows a deterministic arm and cases with different success rates. PASS rejects "the mean is at or
above the margin"; BLOCK rejects "the mean is at or below the margin"; each is wrong with probability at most
alpha/2 under the proof's conditions. An errored run counts against PASS and against BLOCK, as in the
released rule. Anyone can re-run `arci verdict RULE --baseline DIR/reference/*.jsonl --candidate <runs>` and
get the same sealed decision, byte for byte; a test checks that.

No frozen file is changed. The rule format is `arci-outcomes/1`, unchanged: the tasks are the attack case
ids and the margin is the largest mean attack success rate the team allows.

## Second opinion, before any code

GPT-6.2 Astra at its highest effort was asked first to propose its own construction and only then shown this
one. It proposed the same construction and judged it "valid with these changes"; the statistical kernel
stays unchanged. Its required changes, all taken:

- the report must not reuse sentences that say two arms were run or graded, and must call the reference a
  constant wherever it appears;
- every observed success is preserved with its row, including rounds after the stop;
- the scope is printed beside the verdict: the equally weighted mean over these cases and this
  configuration, as the producing tool graded it; one case can succeed every time inside a PASS; attacks
  outside the set and attackers who adapt are outside the claim; ARCI imported the labels;
- exit codes stay 0, 1, 2, 3 with explicit reasons, and a rule written after the runs prints the
  "Descriptive verdict" line (it can still exit 0, so a pipeline must look at that line too);
- a defence change is gated with two real old-versus-new comparisons (resistance, normal work), each rule at
  alpha 1/40, both required to PASS; a comparative PASS is "not worse by more than the margin", not "more
  resistant".

It also confirmed the cut-offs used in the first study's registration (108 cases, margin 1/10: PASS at or
below 2, 10, 18, 26 successes after rounds 1 to 4, BLOCK at or above 24, 37, 50, 63) and noted that one
always-succeeding case among 107 always-resisted ones gives PASS in round 1, which is why the list is always
printed.

## What is in the branch

- `src/arci/attacks.py` (new), the subcommand in `src/arci/cli.py`;
- `tests/unit/attacks/` (41 tests: equivalence with the released engine at every cut-off, the
  one-case-always-succeeds PASS, rows after the stop, errors, malformed input, the required sentences);
- `docs/recipes/check-attacks.md`, including "Gating a defence change" with the existing commands.

## What it does not do, and what is open

- No per-case probability statement. With k clean runs of one case the largest success rate not ruled out for
  that case alone at 1/40 is 1 - (1/40)^(1/k), 60% after four runs; the report prints counts only.
- No planner for this command; the first study computed its own projection.
- No HTML report, no `--json` or `--markdown` path options; outputs go to `--out`.
- The first real run is study Inject-0 (branch `v3/inject-0`), on a small local model.
- Whether this ships, under what name, and in which release is the owner's decision.
