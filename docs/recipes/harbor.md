# Compare two agents with harbor (Terminal-Bench)

[harbor](https://github.com/laude-institute/harbor) runs Terminal-Bench 2.x. Each run is a job
folder, with one `result.json` per trial in `JOB/<trial_name>/`. `arci convert --from harbor`
reads one job folder and writes one JSONL file of pass, fail and error rows. Two such files, one
per agent, give a paired verdict. Repeated trials of a task (`harbor run -k 5`) become rounds.

The reader was checked against harbor's result format up to commit `a05affba` (December 2026)
and against 245 job folders (32803 trials) from the Terminal-Bench 2.0 leaderboard submissions
folder; it read all of them. One of those jobs (0error-Ledger, source
`terminal-bench/terminal-bench-2-1`) ran Terminal-Bench 2.1.

harbor at `a05affba` writes `schema_version: 1` into each trial `result.json`, and the job's
`lock.json` records the harbor version. The leaderboard sample predates both: its files have no
`schema_version` (harbor reads such a file as version 1) and its job folders have no
`lock.json`. Convert reads schema version 1 only and refuses any other. When `lock.json` records
a harbor version, the summary prints it as `tool version`; otherwise it prints
`tool version: unknown`.

## Old agent against new agent

Run the same tasks with each agent, then convert each job folder and compare. The command is in
`agent-reliability-ci` 3.7.0 and later:

```sh
pip install agent-reliability-ci
arci convert --from harbor jobs/OLD_JOB --out old.jsonl
arci convert --from harbor jobs/NEW_JOB --out new.jsonl
arci verdict-rule --tasks old.jsonl new.jsonl --out rule.yaml
arci verdict rule.yaml --baseline old.jsonl --candidate new.jsonl
```

`--tasks` takes both files so that a task that only one run reached is still in the rule. Its
missing outcomes then count as errored pairs, like `error` outcomes; see the next section for how
many the rule allows before the verdict is ERROR.

The default round budget of `arci verdict-rule` is `ceil(400 / tasks)`: 5 for the 89 tasks of
Terminal-Bench 2.0. If your jobs ran more trials per task than that, add `--max-rounds K` to the
`arci verdict-rule` command, where `K` is the trials per task.

### Errored pairs and `--max-errored-pairs`

A pair is errored when either side's outcome is `error` or missing. The rule that
`arci verdict-rule` writes allows `ceil(tasks × rounds / 100)` errored pairs by default: 5 for 89
tasks and 5 rounds. Past that, `arci verdict` stops with `VERDICT: ERROR (exit 3)` and
`errored pairs exceed max_errored_pairs`. Many jobs have more trials without a valid reward than
that: in the leaderboard sample, 22 of the 245 job folders have more than 5.

Convert prints the count on its `pass: …, fail: …, error: …` line. The errored pairs of a
comparison are at most the two files' error counts added together, plus any task and round one
file lacks (the `tasks have from … to … trials` notice). To allow that many, pass
`--max-errored-pairs N` to `arci verdict-rule`:

```sh
arci verdict-rule --tasks old.jsonl new.jsonl --max-errored-pairs 204 --out rule.yaml
```

There is a ceiling. `arci verdict-rule` refuses a tolerance so large that PASS could not be
reached even if every other pair favoured the new agent, with `PASS unreachable once
max_errored_pairs is used` (exit 3). The ceiling depends on the tasks, rounds and margin: for 89
tasks, 5 rounds and the default margin, 206 is accepted and 207 is refused. So the sum above can
be more than you are allowed to pass: in the leaderboard sample, Ledger (204 errors) against
`IndusAGICodingAgent__MiniMax-M2.7/2026-03-21__09-39-15` (109 errors) sums to 313, which is
refused. Pass the largest value that is accepted instead; if the comparison then has more
errored pairs than that, the verdict is ERROR once they pass it. To compare such runs, rerun the
trials without a valid reward first.

The tolerance is part of the rule: it is meant to be fixed before the comparison, like the margin.
Choose it once from convert's error counts, before you run `arci verdict`, and report it with the
verdict. Raising it after seeing an ERROR verdict, until the verdict changes, is choosing the rule
from the result. The verdict on saved results is descriptive in any case, and a large tolerance
does not make a verdict easier to reach: each errored pair counts against PASS and against BLOCK
alike. With old = `Forge__Opus-4.6/2026-03-11__06-58-11` (0 errors) and new =
`0error-Ledger__Claude-Opus-4.7/tbench-2.1-k5-v01` (204 errors), the default rule ends in ERROR
after round 1 (11 errored pairs); with `--max-errored-pairs 204` all 5 rounds are read and the
verdict is INCONCLUSIVE.

### A real run

Two leaderboard submissions, the Forge agent with Claude Opus 4.6 (old) and with GPT-5.4 (new),
each one job of 89 tasks with 5 trials per task:

```text
$ arci convert --from harbor Forge__Opus-4.6/2026-03-11__06-58-11 --out old.jsonl
reader: harbor/1
tool version: unknown
source_sha256: bbad5c51fdf1ff8f15cc695887b38982e12f3e90a598278dbd9721919ab00c50
selected job: 2026-03-11__06-58-11, trials: 445, tasks: 89, agent: forge, model: unknown
rows: 445, rounds: 5
pass: 364, fail: 81, error: 0
Notice: harbor/1 reads trial result.json files of schema_version 1 (a file without schema_version is version 1, as harbor reads it) and was checked against harbor up to commit a05affba.
Notice: graded despite an exception that harbor counts as leaving a valid reward, so counted by reward: 53 trials (AgentTimeoutError 53).
These are existing results: use arci verdict-rule and arci verdict for a descriptive verdict; the error bound needs fresh runs (arci check-change).
```

After converting `Forge__GPT-5.4/2026-03-07__04-54-03` the same way (364 pass, 81 fail, 0 error),
`arci verdict` printed, in part:

```text
Descriptive verdict: the rule file declares it was written after outcomes existed. The error bound is not claimed.
VERDICT: PASS (exit 0)

PASS threshold crossed

5 of 5 registered rounds supplied

| Round | Pairs | Minus | Zero | Plus | Errored | PASS wealth | BLOCK wealth | PASS crossed | BLOCK crossed | Verdict |
| 1 | 89 | 6 | 78 | 5 | 0 | 8.61422e+00 | 6.35657e-02 | False | False | INCONCLUSIVE |
| 2 | 178 | 11 | 157 | 10 | 0 | 1.62201e+02 | 5.91786e-03 | True | False | PASS |
```

PASS means "not worse by the margin or more" (the default margin is 1/10, ten points of pass
rate); it never means an improvement is real. It is descriptive: the rule was written after the
results existed, so the error bound does not apply.

### One job per round

Some runs use one job per repetition, each with one trial per task. Convert each job folder on
its own; with one trial per task the rows carry no round, and `arci verdict` numbers rounds by
the order of the files. Pass every file of both sides to `--tasks`, so that a task that only a
later job reached is still in the rule, and set `--max-rounds` to the number of jobs per side:

```sh
arci convert --from harbor jobs/old-1 --out old-1.jsonl
arci convert --from harbor jobs/old-2 --out old-2.jsonl
arci convert --from harbor jobs/new-1 --out new-1.jsonl
arci convert --from harbor jobs/new-2 --out new-2.jsonl
arci verdict-rule --tasks old-1.jsonl old-2.jsonl new-1.jsonl new-2.jsonl --max-rounds 2 --out rule.yaml
arci verdict rule.yaml --baseline old-1.jsonl old-2.jsonl --candidate new-1.jsonl new-2.jsonl
```

Without `--max-rounds`, the budget is `ceil(400 / tasks)` (5 for 89 tasks), and a sixth job is
refused with `round 6 is outside 1 to 5`. With the five Mux jobs of each side on the leaderboard
(Claude Opus 4.6 old, GPT-5.3-Codex new, `--max-rounds 5`), the verdict was PASS at round 1.

A folder that holds several job folders is refused, with that advice.

## What the outcomes mean

The reader follows harbor's own reading of a trial.

| Trial | Outcome |
|---|---|
| `verifier_result.rewards` is `{"reward": 1}` and the reward is valid | `pass` |
| a valid reward from 0 to 1 but not 1 | `fail` (a reward between 0 and 1, such as a multi-step mean, gets a notice) |
| no `verifier_result`, `rewards` null or empty, or the reward is not valid | `error` |

- harbor counts a task as solved only when the reward equals 1, so a partial reward is `fail`.
- When harbor wrote `reward_valid`, it decides; `false` is `error` even when a reward was
  recorded. When it is absent (older harbor, and the whole leaderboard sample), convert computes
  it as harbor does when it loads the file: the reward is valid only if every recorded exception
  (the trial's `exception_info` and each `step_results[*].exception_info`) is of a type that
  harbor's error policy marks as leaving a valid reward, or one harbor does not list. After
  `ApiRateLimitError`, `ApiError`, `VerifierTimeoutError`, `RewardFileNotFoundError` and the
  other types harbor marks `has_valid_reward=False`, the trial is `error` even with a reward.
- A trial that raised an exception but kept a valid reward counts by its reward, as in harbor.
  The usual case is `AgentTimeoutError`: the agent ran out of time and the tests ran on what it
  left. The summary lists these in the notice `graded despite an exception that harbor counts as
  leaving a valid reward`, by exception type. Read that notice.
- An infrastructure or model-API failure that harbor graded counts as `fail`, not `error`. harbor
  gives `NonZeroAgentExitCodeError` and exception types it does not list a valid reward, and
  some agents report infrastructure and API failures that way. In the leaderboard sample,
  `Wecode__GPT-5.5/wecode-tb2-4-30-5/raman-fitting__fskyEWD` is an `InfraBootstrapFailure`
  ("Infrastructure bootstrap failure while preparing benchmark runtime") with reward 0, and
  `copilot-cli__claude-opus-4.6/2026-04-02__18-13-37/regex-chess__xHkVo85` is a
  `NonZeroAgentExitCodeError` from an HTTP 503 of the model API with reward 0; both are `fail`.
  The verdict's condition (e) asks that infrastructure failures be `error`, so check the
  exception types the notice lists before you trust the verdict.
- A trial with no valid reward is `error`. ARCI treats `error` as an errored pair, not as a loss.

## Task ids and rounds

- The task id is the last part of `task_name`: `terminal-bench/git-leak-recovery` becomes
  `git-leak-recovery`, so a registry run pairs with a run from a git checkout or a local folder.
  The id does not depend on the other tasks in the file, so it is the same in both runs.
- A task is its `source` (or `config.task.source`) and `task_name`. If two different tasks in one
  job would get the same id (two datasets that each have a task `foo`, or `one/foo` and
  `two/foo`), convert refuses and names them. None of the 245 leaderboard job folders has such a
  clash.
- A `task_name` that ends in `/` gives no id and is refused.
- The trials of each task are ordered by `started_at`, then `trial_name`, then `id`, and numbered
  as rounds 1 to k. harbor records no attempt number and runs trials concurrently, so this order
  is arbitrary but the same on every run. A time without a UTC offset (older harbor) is read as
  UTC; a trial without `started_at` sorts last.
- With one trial per task the rows carry no round.
- If tasks have different numbers of trials (an interrupted job, a retried task), every trial is
  written and the summary says how many tasks have fewer. `arci verdict` scores each missing task
  and round as an errored pair, which counts against `--max-errored-pairs`.

## What is checked and refused

`source_sha256` is the SHA-256 of a manifest of the trial files read: the canonical JSON (sorted
keys, no spaces) of the list of `["<trial folder>/result.json", "<SHA-256 of its bytes>"]` pairs,
sorted; the paths are relative to the source folder. For a single trial folder given as the
source, the list is the one pair `["result.json", "<SHA-256 of its bytes>"]`, with no folder name.
For a single `result.json` given as the source, it is the SHA-256 of that file. The job's
own `result.json`, `config.json`, `lock.json`, logs and the agent and verifier folders are not
read into the rows and do not change the digest.

Folders whose name starts with `.` (such as the `.harbor-upload/` that `harbor upload` leaves),
and subfolders with neither a `result.json` nor anything a trial folder holds (`config.json`,
`trial.log`, `agent/`, `verifier/`), are not trials and are skipped.

Convert refuses, and writes nothing, when:

- the folder holds several job folders, or trials from more than one job (`config.job_id`);
- a trial folder has no `result.json` (an unfinished or interrupted job). Rerun the job, or
  remove those trial folders. Resuming with harbor deletes them and runs those trials again;
- a `result.json` is empty, not UTF-8 JSON (a file cut short by a killed run), has a duplicate
  key, a non-finite number, a number too large for a double, a lone surrogate, nesting deeper
  than 64 levels, or is larger than 16 MiB. The message names the trial's `result.json`;
- a `result.json` has a `schema_version` other than 1;
- the same trial `id` appears twice;
- `rewards` holds any key other than `reward`, or the reward is not a number from 0 to 1;
- `reward_valid` is true but there is no reward;
- two different tasks would get the same task id, or a `task_name` ends in `/`;
- a trial folder is a symbolic link, or the output file would be inside the source folder.

The source may also be a single trial folder or a single trial `result.json`. A trial folder
named as the source must have a readable `result.json` of its own; if it is missing, cut short,
a symbolic link or too large, convert says so. A refusal of a single file given as the source
names that file, whatever it is called.

## Limits

- ARCI did not run these trials and cannot check that they ran as recorded.
- A Terminal-Bench task can change between runs. harbor records `task_checksum`, which convert
  does not compare; check that both runs used the same task versions. In the leaderboard sample
  one task is `install-windows-3.11` in git and local runs and in the
  `terminal-bench/terminal-bench-2-1` registry run, but `install-windows-3-11` in the
  `terminal-bench/terminal-bench-2` registry runs and in the Wecode job, so those ids do not
  pair.
- The agent comes from `agent_info.name`. The model comes from `agent_info.model_info`, or from
  `config.agent.model_name` when `model_info` is null. The summary names them, and a notice lists
  them when a job mixes several, but convert does not refuse a mix.
- Trials of one task can overlap in time and share a machine, which can break the
  independence the verdict's conditions assume.
- A verdict on saved results is descriptive. To ask whether the average really moved between two
  saved job folders, run [`arci compare jobs/OLD_JOB jobs/NEW_JOB`](compare.md). For an error bound
  on a release decision, fix the rule first and run fresh rounds with
  [`arci check-change`](check-change.md).
