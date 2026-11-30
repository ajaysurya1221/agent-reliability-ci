# 0026: check-change in CI: a report, the Action's check-change mode, budgets, provenance, an offline example

Record by the orchestrator, 2026-11-30, revised after the consultant's review the same day.
Decision D-44. This record adds no statistic: verdicts come from 0019 and 0025. It makes
`check-change` a gate a pull request can run.

## Why

`check-change` is ARCI's flagship, but the GitHub Action runs only `arci run`; a campaign
cannot be bounded in time or money; nothing records the environment that produced it; the
release smoke test never runs it from the installed wheel; and its first experience needs the
user's own suite.

## Decision

### 0. Version-2 campaign format

The options of this record (`--max-launches`, `--max-minutes`, `--max-cost-usd`,
`--provenance`) and of record 0025 select the version-2 campaign format. Without them a
campaign is byte-identical to 3.0.0 (0025, Compatibility). The version-2 format adds two files
to the campaign directory:

- `provenance.json` (section 4), written before discovery;
- `manifest.json` (`arci-change-manifest/1`), written last: the relative path, size and
  SHA-256 of every file in the campaign directory, each marked `evidence` (rule, plan, decisions,
  snapshots, provenance, `verdict.txt`) or `launch-output` (`*.stdout`, `*.stderr`, raw result
  files that a snapshot replaces), plus the verdict line and the stop reason. Its own SHA-256
  is the last line of `verdict.txt`.

### 1. `arci change-report CAMPAIGN_DIR [--markdown PATH] [--json PATH] [--redact-task-ids]`

- **Verification is separate from pilot eligibility** (0023): a report renders any finished
  campaign, including a round-1 BLOCK and a below-cap INCONCLUSIVE.
  - Version-2 campaign: every `evidence` file in `manifest.json` must be present with its
    size and digest, and the manifest digest must equal the last line of `verdict.txt`;
    `launch-output` files may be absent (an artifact without them still verifies) but, when
    present, must match. Paths are resolved inside the campaign directory only.
  - Version-1 (3.0.0) campaign: the rule digest, the decision chain and the snapshot hashes
    named in the decisions are checked; the report states that launch output and file sizes
    are not covered, and that provenance is unavailable.
  - Either way the verdict, stopping round and every wealth shown are **recomputed** from the
    rule and the snapshots (the `arci verdict` replay path) and must equal the sealed ones;
    otherwise exit 3.
- **Output** goes to stdout or to the given paths, which must be outside the campaign
  directory (refused otherwise, so a report never changes the evidence). Markdown, in order:
  1. the verdict, its exit status and one plain sentence explaining it against the margin
     (and floor and critical tasks when set), naming exactly which component decided it;
  2. a before/after table: task runs passed by each version, pairs, rounds run of the cap,
     and why the campaign stopped (crossing, cap, budget) with the budget figures;
  3. the evidence by round: pairs so far, losses and gains, the PASS and BLOCK wealths (four
     significant digits) and the threshold crossed;
  4. tasks the new version lost in two or more rounds, and each critical task's losses;
  5. the conditions the error bound rests on, verbatim from the contract;
  6. provenance (section 4) and how to replay with `arci verdict`.
- **Allowlist.** The report prints only: verdicts, counts, rates, wealths, round numbers,
  budget figures, task ids (replaced by `task-001`... with `--redact-task-ids`), the ARCI
  version, platform fields and the CI fields of section 4. It never prints command templates,
  file paths, launch output, exported prompts or model text. Every printed string is escaped
  for Markdown and HTML.
- `--json PATH` writes the same content (`arci-change-report/1`). Exit status: the verdict's
  (0, 1, 2), or 3 for a campaign that fails verification or is unfinished.

### 2. The Action's `mode: check-change`

- `action.yml` gains `mode` (`run`, the default, unchanged; or `check-change`). `manifest`
  becomes required only in `run` mode (checked in the first step). Check-change inputs:
  `baseline`, `candidate` (required), `format`, `margin`, `max-rounds`, `timeout-seconds`,
  `cluster`, `floor`, `critical` (newline-separated), `critical-margin`, `max-launches`,
  `max-minutes`, `max-cost-usd`, `out-dir` (default `arci-change`), `redact-task-ids`
  (default `false`), `upload-evidence` (default `false`), `include-launch-output` (default
  `false`), `pr-comment`, `comment-id`, `allow-inconclusive`.
- **Trust.** The command templates are executable configuration of the repository, trusted
  like any workflow step; the recipe says so. Inputs reach the shell only through environment
  variables, and every option is passed as its own quoted argument from a bash array, never
  by interpolation (the zizmor audit enforces the first part).
- **Steps.**
  1. Validate mode and required inputs.
  2. Install ARCI from the action directory, as today.
  3. Run `arci check-change ... --provenance` and record its exit status without failing
     the step.
  4. Run `arci change-report` into `$GITHUB_STEP_SUMMARY` (always, even after exit 1 or 2)
     and record its status.
  5. When `pr-comment` is true, post or update one sticky comment from the report
     (`pr_comment.py` is adapted: the summary no longer waits for an artifact URL, and the
     artifact is described generically, not as HTML).
  6. When `upload-evidence` is true, upload the campaign's regular files under `out-dir`
     (no symlinks, nothing outside it), excluding `launch-output` files unless
     `include-launch-output` is true, as artifact `arci-change-<run id>`.
  7. Set outputs `verdict` and `report`, then exit: failure on BLOCK, ERROR or a report
     verification failure, and on INCONCLUSIVE unless `allow-inconclusive` is true.
- **Defaults publish only the allowlisted report.** Raw evidence can contain prompts,
  exported model text, the full JUnit XML and command templates with credentials or home
  paths; uploading it is an explicit choice.
- **Forks and secrets** (recipe, not enforced): GitHub gives no secrets to `pull_request` runs
  from forks, and a label does not change that. Safe pattern: a secretless job on fork pull
  requests (fixtures or a free local suite), and paid execution only on a trusted revision
  (pushes to the default branch, a merge queue, or a maintainer's `workflow_dispatch` on a
  reviewed commit). Never check out a fork's code in a job that holds credentials,
  including under `pull_request_target`.
- **CI job** `action-change-fixture` runs the real `action.yml` in this mode on the bundled
  fixture (section 5) and asserts, from the step outputs and the summary: worse-vs-old gives
  BLOCK with exit 1 at the fixture's pinned round; old-vs-old gives PASS at its pinned round;
  the summary contains the verdict heading in both; no launch output is in the artifact by
  default.

### 3. Budgets

- `--max-launches L` counts every launch, discovery included. `--max-minutes M` is measured on
  a monotonic clock from the start of discovery. `--max-cost-usd C` applies only to formats
  whose results report cost; for any other format it is refused with exit 3 (`results in this
  format do not report cost`).
- **Admission, before each round.** The round starts only if: `launches_so_far + 2 <= L`;
  the elapsed time is below `M`; and the cost spent so far plus the admission estimate is
  within `C`. The admission estimate is twice the largest launch cost seen so far (before
  round 1, twice the discovery launch's cost). A round in progress is never cut.
- **What the caps are.** `L` is a hard ceiling. `M` can be overrun by at most the duration of
  the last admitted round. `C` is a stopping rule on observed spend, not a hard ceiling: if a
  launch costs more than the estimate, actual spend can exceed `C` by up to the last round's
  cost. The report prints actual spend, the cap and every admission estimate used.
- **Cost of a launch** (`--format claude-plugin-eval`): the export's top-level `costUsd` when
  present, else the sum of its runs' `costUsd`. `judgeCostUsd` is not added (the fixtures show
  the top-level total already equal to the runs' sum, and whether judge cost is included is
  not documented; the report says which field was used). A launch whose cost is missing or
  invalid while `--max-cost-usd` is set ends the campaign with ERROR.
- **Stopping.** When admission fails, the campaign ends at the last complete round with the
  verdict reached there: a crossing stands, otherwise INCONCLUSIVE with the reason `stopped by
  budget` and every exhausted budget named. If the budget is exhausted before round 1 is
  admitted (for example `L` below 3, or discovery exceeding `M` or `C`), the verdict is
  INCONCLUSIVE with `stopped by budget before any evaluated round`, exit 2. A launch failure
  inside an admitted round still gives ERROR, as in version 1.
- **Validity.** Stopping only at complete round ends by a rule using observed time, launches
  or cost is a stopping time; the error bounds of 0019 and 0025 hold for every stopping time
  under their conditions, so a budget changes how often a verdict is decisive, never its error
  claim.
- Budgets are written to `plan.json` before the first evaluated launch.

### 4. Provenance (`--provenance`, always on in the Action)

`provenance.json` (`arci-provenance/1`) is written before discovery and holds: ARCI version;
Python implementation and version; operating system, release and machine; the result format;
the SHA-256 of each command template (not the text); the git commit and a dirty flag of the
working directory when it is a git repository, both captured before any campaign file is
created; when `GITHUB_ACTIONS` is `true`, `GITHUB_REPOSITORY`, `GITHUB_SHA`, `GITHUB_RUN_ID`
and `GITHUB_RUN_ATTEMPT`; the start time in UTC. No other environment variable, no path, no
user name, no template text. It is an `evidence` file in the manifest.

### 5. `arci check-change --example [--same] [--out-dir DIR]`

- Runs a complete version-2 campaign offline on a bundled fixture suite
  (`arci.examples.change_fixture`): 20 tasks whose outcomes come from a fixed table keyed by
  version, round and task (no randomness at run time, identical on every platform). The old
  version passes 18 of 20 tasks in every round; the new version loses a pinned pattern of
  tasks, giving BLOCK at a pinned round. `--same` runs the old version against itself, giving
  PASS at round 4 (all ties, 80 pairs). It prints the normal output and then the
  `change-report` Markdown, and exits with the verdict's status. No network, no model call.
- `wheel_smoke.sh` runs both from the installed wheel and asserts the verdict line, the stop
  round and the exit status; it also runs `arci plan change --tasks 20 --baseline-rate .9
  --candidate-rate .9 --max-rounds 10`.
- `ttfv-reference.yml` times `uvx --from <spec> arci check-change --example` on
  `ubuntu-latest` and `macos-latest` against the two-minute target and prints the timings.

### Acceptance items

1. `change-report` renders a version-1 campaign (stating what it does not cover) and a
   version-2 campaign; one changed byte in an evidence file gives exit 3; a missing
   launch-output file does not; a report path inside the campaign is refused; a round-1 BLOCK
   and a below-cap INCONCLUSIVE render.
2. The allowlist: a fixture with a secret-looking token and a home path in its templates,
   exports and stdout produces a report containing neither.
3. Action `mode: run` unchanged; `mode: check-change` passes the fixture job; inputs with
   shell metacharacters reach `arci` literally.
4. Each budget stops at the right round with the right reason; the verdict equals the same
   campaign truncated there; the zero-round stop; cost refused for formats without cost; a
   missing cost gives ERROR.
5. `provenance.json` has exactly the listed fields; no template text; dirty flag captured
   before campaign files exist.
6. `--example` and `--example --same` give the pinned verdicts, rounds and exit statuses,
   twice in a row, from the installed wheel.
