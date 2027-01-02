# 0057: read plugin evals whose runs start together

Record of 2027-01-02. It lifts one refusal of the reader `claude-plugin-eval/1`. It changes no rule
and no stored record. This record sets no version and authorizes no release.

## The problem

`claude plugin eval` can run several cases at once with `-j` (`--concurrency`, up to 8). It writes the
start time of each run in milliseconds, and the first runs start in the same one. Record 0022 wants
every run of an export to have a start time of its own, so ARCI refused nearly every such file:
`repeated claude plugin eval startedAt within export`. In `arci check-change` that is an ERROR after
the first paid launch.

## The decision

Runs of **one** export may share a start time. This replaces the words "Run instants and trace
identities must each be unique across both arms of an export" in 0022. Now only the trace identities
must be unique there.

What still catches reuse:

- Each run has a folder of its own, so a run that stands in an export twice still has a repeated
  `tracePath`, and ARCI still refuses the file. The page that compares two files in the browser never
  looked at start times or trace paths, and it still does not.
- In `check-change`, no start time and no trace path may appear in two launches. Launches run one
  after the other, so this costs nobody anything.

## Checks

- `2.1.358-at-once.json` in `tests/unit/integrations/real/plugin_eval_checks/` was written with
  `--runs 2 -j 4`: 6 runs, 3 different start times, 6 different trace paths. With record 0056
  alone, ARCI refused it for the repeated start times. 3.17.0 stops earlier, at its check of the skill.
- The same file with one run copied over another is refused.
- The tests for start times that repeat between two launches are unchanged.
