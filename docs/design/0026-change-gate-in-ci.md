# 0026: check-change in CI: a report, the Action's check-change mode, budgets, provenance, an offline example

Record by the orchestrator, 2026-11-30. Decision D-44. This record adds no statistic: verdicts
come from 0019 and 0025. It makes `check-change` the gate a pull request can run.

## Why

`check-change` is ARCI's flagship, but the GitHub Action runs only `arci run`, a campaign
cannot be bounded in time or money, nothing records the environment that produced it, the
release smoke test never runs it from the installed wheel, and its first experience needs the
user's own suite.

## Decision

### 1. `arci change-report CAMPAIGN_DIR [--markdown PATH] [--json PATH]`

- Reads a finished campaign and verifies it the way `plan change --pilot` does (record 0023):
  rule file and digest, plan, round directories in order, every sealed decision's chain and
  snapshot hashes, and the file index in `verdict.txt`. A campaign that fails verification
  gives exit 3 and the reason; nothing is rendered from it.
- Markdown (to stdout, or `--markdown PATH`), in this order:
  1. a heading with the verdict and exit status, then one plain sentence explaining it against
     the margin (and floor and critical tasks when set), taken from the same text
     `check-change` prints;
  2. a before/after table: task runs passed by the old and the new version, pairs, rounds run
     of the cap, and why the campaign stopped (crossing, cap, or budget);
  3. the evidence by round: one row per round with the pairs so far, the loss and gain
     counts, the PASS and BLOCK wealths (four significant digits) and which threshold was
     crossed;
  4. tasks the new version lost in two or more rounds, and every critical task's losses;
  5. the conditions the error bound rests on, verbatim from the contract;
  6. provenance (section 4) and how to replay with `arci verdict`.
- `--json PATH` writes the same content as a JSON document (`arci-change-report/1`).
- Exit status: the campaign's verdict status (0, 1, 2), or 3 for an invalid or unfinished
  campaign.

### 2. The Action's `mode: check-change`

- `action.yml` gains `mode` (`run`, the default, behaves exactly as today; or `check-change`)
  and check-change inputs: `baseline`, `candidate` (required in this mode), `format`,
  `margin`, `max-rounds`, `timeout-seconds`, `cluster`, `floor`, `critical` (newline- or
  comma-separated), `critical-margin`, `max-launches`, `max-minutes`, `max-cost-usd`,
  `out-dir` (default `arci-change`), `pr-comment`, `comment-id`, `include-launch-output`
  (default `false`), `allow-inconclusive`.
- Steps: install ARCI from the action directory as today; run `arci check-change` with the
  inputs; run `arci change-report` into `$GITHUB_STEP_SUMMARY`; when `pr-comment` is true, post
  or update one sticky comment with the existing `.github/scripts/pr_comment.py` (marker from
  `comment-id`); upload the campaign directory as an artifact named
  `arci-change-<run id>`. Launch output files (`*.stdout`, `*.stderr`) are excluded from the
  artifact unless `include-launch-output: true`, because a suite's output can contain prompts,
  model text or secrets.
- Output `verdict` (PASS, BLOCK, INCONCLUSIVE or ERROR) and `report` (path of the Markdown).
  The job fails on BLOCK and ERROR, and on INCONCLUSIVE unless `allow-inconclusive: true`.
- Inputs reach the shell only through environment variables, never interpolated into the
  script (the existing zizmor audit enforces this).
- **Secrets and forks** (documented in the recipe, not enforced): the Action needs no secret
  of its own. A suite that calls a paid model needs a key; GitHub does not give secrets to
  `pull_request` runs from forks, so the recipe shows two safe patterns (run on pushes and on
  pull requests from the same repository, or run on a label applied by a maintainer) and
  warns never to check out a fork's code under `pull_request_target`.
- A CI job (`action-change-fixture`) runs the real `action.yml` in this mode on a bundled
  fixture: old vs worse must BLOCK, old vs itself must not BLOCK, and the summary must contain
  the verdict heading.

### 3. Budgets

- `--max-launches L` (counts every launch, discovery included), `--max-minutes M` (wall clock
  from the start of discovery) and `--max-cost-usd C`.
- They are checked before each round: a round starts only if its two launches fit within
  `L`, and only if `M` has not passed. A round in progress is never cut, so `M` can be overrun
  by at most one round's duration; the report says by how much.
- Cost is known only when the results report it. For `--format claude-plugin-eval` the cost
  of a launch is the sum of `costUsd` and `judgeCostUsd` over its runs; a round starts only if
  the spent cost plus the larger of the two arms' last launch costs, twice, stays within `C`.
  For other formats `--max-cost-usd` is refused with exit 3 and the message
  `results in this format do not report cost`.
- When a budget stops the campaign, the verdict is the one reached at the last complete round:
  a crossing that already happened stands (it would have stopped the campaign anyway), and
  otherwise the verdict is INCONCLUSIVE with the reason `stopped by budget (launches |
  minutes | cost)`. E-process error bounds hold for every stopping rule, so a budget changes
  only how often a verdict is decisive, never its error claim.
- Budgets are recorded in `plan.json` before the first evaluated launch.

### 4. Provenance

- Every campaign writes `provenance.json` (`arci-provenance/1`) before discovery: ARCI
  version; Python implementation and version; operating system, release and machine; the
  command templates; the result format; the git commit and a dirty flag of the working
  directory when it is a git repository (from `git rev-parse` and `git status --porcelain`;
  absent otherwise); when running in GitHub Actions, `GITHUB_REPOSITORY`, `GITHUB_SHA`,
  `GITHUB_RUN_ID`, `GITHUB_RUN_ATTEMPT` and `GITHUB_WORKFLOW`; the start time in UTC.
  No other environment variable, no path outside the campaign directory, no user name.
- It is listed in the sealed file index of `verdict.txt` like every other campaign file, and
  `change-report` verifies and prints it.

### 5. `arci check-change --example [--out-dir DIR]`

- Runs a complete campaign offline on a bundled fixture suite (`arci.examples.change_fixture`):
  20 tasks; the old version passes about 90%, the new about 60%, with outcomes drawn from a
  fixed pseudo-random stream keyed by arm, round and task, so every run of the example gives
  the same verdict. It prints the normal output, then the `change-report` Markdown, and exits
  with the verdict's status (BLOCK, 1). No network, no model call, under 20 seconds on a
  laptop.
- `wheel_smoke.sh` runs it from the installed wheel and requires `VERDICT: BLOCK (exit 1)`,
  and runs `arci plan change --tasks 20 --baseline-rate .9 --candidate-rate .9 --max-rounds 10`.
- `ttfv-reference.yml` times `uvx --from <spec> arci check-change --example` on clean runners
  against the two-minute target.

### Acceptance items

1. `change-report` on a 3.0.0 campaign and on an `arci-change/2` campaign renders every
   section; a campaign with one changed byte is refused with exit 3.
2. Action `mode: run` is byte-identical in behaviour to today; `mode: check-change` passes the
   fixture job; inputs with shell metacharacters are passed literally.
3. The artifact excludes launch output by default and includes it when asked.
4. Each budget stops at the right round; the verdict equals the verdict of the same campaign
   truncated at that round; `--max-cost-usd` is refused for formats without cost.
5. `provenance.json` exists, is in the index, contains no environment variable outside the
   list and no absolute path.
6. `--example` gives BLOCK with exit 1 twice in a row with identical verdict lines, from the
   installed wheel.
