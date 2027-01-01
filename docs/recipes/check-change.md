# Test a change to your agent with your own command

Use `arci check-change` when you have changed a prompt, a tool reply, a skill or a setting.
Give it two commands that run the same tasks and grade them the same way. Choose how much
loss in pass probability you can tolerate. ARCI tests whether the mean loss on the
registered tasks falls above or below that margin. Each task gets equal weight.

For serialized campaigns on a trusted persistent runner, see
[Use one launch budget across campaigns](launch-ledger.md).

## A pytest example

Suppose your tests read a prompt from the file named by `AGENT_PROMPT`. That file is the one
difference between the two sides. If your tests ignore `AGENT_PROMPT`, both sides run the
same thing and the comparison tells you nothing about your change. Keep both prompt
files in the current checkout. Each test should run the agent afresh and check its answer.
For this example, assume 20 tests, a 95% pass probability for each version and independent arm outcomes. From the directory containing the tests, check what a cap of 20 rounds would buy under those assumptions.

```sh
arci plan change --tasks 20 --baseline-rate .95 --candidate-rate .95 --max-rounds 20
```

```text
# Change plan

20 tasks, alpha 1/20, margin 1/10.

PASS under this rule supports a mean loss in pass probability strictly below 10 percentage points across the registered tasks, at the stated error rate. A loss of exactly 10 or more counts as a wrong PASS. A smaller loss can end in PASS.

Tasks and rounds are independent, each task has the same joint law in every round; no errors or hard violations. These are model projections, not measured live-agent behavior or a guarantee averaged over seeds.

Decimals are cut off after six places. Earliest and all-ties columns give a round: 4 means round 4.

## baseline 19/20, candidate 19/20

independent arms

| Cap | P(PASS) | P(BLOCK) | P(INCONCLUSIVE) | Expected launches | Max launches | Earliest PASS | Earliest BLOCK | All-ties PASS | Status |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 20 | 0.999461 | <0.000001 (positive) | 0.000538 | 13.586342 | 41 | 1 | 1 | 4 | exact projection |
```

With a cap of 20 rounds, ARCI starts your test command at most 41 times: once to list the tasks (discovery), then twice per round. If that fits your budget, set the cap when you start the comparison.

```sh
arci check-change \
  --baseline 'env AGENT_PROMPT=prompts/old.txt python -m pytest tests/agent --junitxml={out}' \
  --candidate 'env AGENT_PROMPT=prompts/new.txt python -m pytest tests/agent --junitxml={out}' \
  --max-rounds 20 --out-dir prompt-comparison
```

The baseline runs once for discovery. Its JUnit case names (`classname::name`) become the
task list. Its outcomes never count. ARCI writes `rule.yaml`, its rule digest in `rule.sha256`,
then `plan.json` with both templates, the settings, tasks and launch order. It prints the plan
before starting either evaluated side. Each evaluated round runs both commands once, in the
registered order. The baseline runs again even in round 1. Immediately before and after each
launch, and before the verdict, ARCI checks the registration files and earlier sealed decisions
against what it wrote. A changed or missing record stops the campaign with ERROR.

For example, with 20 tests, if the old prompt passes all 20 and the new prompt fails all 20 in
round 1, the verdict starts like this.

```text
arci check-change verdict
BLOCK: on these 20 tasks the new version is worse than the old one by more than the allowed loss of 1/10, 10 points.
Old version passed 20 of 20 task runs. New version passed 0 of 20.
```

The exit code is 1. The launch record shows three launches including discovery.
To replay this example, use the indexed snapshots named in the sealed decision.

```sh
arci verdict prompt-comparison/rule.yaml \
  --baseline prompt-comparison/round-001/baseline.snapshot.xml \
  --candidate prompt-comparison/round-001/candidate.snapshot.xml
```

## Check your branch against `main`

In 3.14.0 and later.

Did your branch make the agent worse? Give the test command once, from the folder where you
usually run it:

```sh
arci check-change --against main \
  --command 'python -m pytest tests/agent --junitxml={out}' --max-rounds 20
```

ARCI copies both versions to a temporary folder, runs the command in each and removes the copies at
the end. Apart from its records in `arci-changes/`, ARCI only reads your repository. In this example
someone changed a prompt:

```text
Old version: 129857c2c4a4 "First version", from main.
New version: your tracked files as they are now, with changes in prompts/system.txt that are not committed.
Changed files: prompts/system.txt.
Each version runs in a temporary folder, without the Git history and without the files beside your repository.
First run of the old version: 20 of 20 tasks passed.
...
VERDICT: BLOCK (exit 1)
...
Old version passed 40 of 40 task runs. New version passed 24 of 40.
```

- **The old version** is the commit where your branch left `main`. What others merged later does not
  count. To test only your last commit, use `--against HEAD~1`.
- **The new version** is your files as they are now, committed or not. Git must know them, so use
  `git add` for a new file.
- **Files that Git does not track** are in neither version, and ARCI lists them. If your tests need
  one, such as a data file or `.env`, add `--copy PATH`. Both versions then get a copy. If the copied
  file, or a `.env` in a copied folder, holds the full path of a file that Git tracks, ARCI refuses. For
  any other full path into your repository it prints a line, because both versions share what is there.
  It does not look into the other files of a copied folder, or into a file of 1 MiB or more.
  If the new version fails tasks and its output names an untracked file that it did not find, ARCI
  usually prints a line, because that can be the reason. Never copy a file that your agent should make.
  Both versions would have it, and ARCI could not see that the new one no longer makes it.
- **A file that a tool generates from your code** has to be generated inside `--command`, for example
  with `sh -c 'make schema && python -m pytest ...'`. With `--copy` both versions get the same one, and
  this hides a change to its source.
- **If you changed tests too,** choose. `--tests tests/agent` uses the new tests for both versions, so
  that both get the same grade. `--tests none` says that the changed test files are part of what you
  want to compare. ARCI stops and asks for this only when the command may use a changed test. What
  `--tests` names is not under test, so never give it a folder that also holds your agent.
- **Tests for a new feature** do not belong in this comparison. The old version cannot pass them, so
  each counts as a gain and can hide a loss. Leave them out, for example with `--ignore` or
  `--deselect` in the command. If a test file that existed before now imports the new code, use
  `--tests none` together with `--deselect`.
- **The Git history and the files beside your repository** are not there in the temporary folder. If
  only the new version needs them, it fails tasks for that reason, and the answer is a wrong BLOCK. Then
  use [two checkouts](#two-checkouts).
- **Your own script** needs `set -e` at the top. Without it, the script goes on after an error and can
  hand in the results of an earlier run. ARCI looks in every launch for older results in your
  repository, and stops when a launch surely handed them in. If the script converted them first, ARCI
  notices this only when an earlier launch wrote the older file, and mostly prints a line. So if the
  evaluation never worked, for example without an API key, ARCI may notice nothing. It prints a line if
  there is a Python traceback on stderr. It does not see an older file in another place, such as
  `/tmp/results.xml`. pytest ends with status 1 when a test fails, and `set -e` then stops the script. So
  let the test command write to the results path itself, as the last line, or put `|| [ $? -eq 1 ]`
  after it.
- **`make`** ends with status 2 when a test fails, and ARCI takes that for an error. Put the test
  command itself in `--command`.
- **A container** that writes into the folder has to run as your own user, for example with
  `docker run --user "$(id -u):$(id -g)"` inside `sh -c`. ARCI cannot remove files that belong to root,
  and stops with `Permission denied`.
- **Your Python environment** is used from its place, also with an editable install. ARCI makes Python
  look in each version's own folder first, through `PYTHONPATH`. If your agent starts a program with a
  small environment of its own, such as an MCP server, pass `PYTHONPATH` on to it. Without it, that
  program runs the code in your own folder for both versions. ARCI prints a line about it. If a program
  such as `conda run` chooses the environment, activate that environment first, because ARCI asks the
  Python on `PATH` where it finds your code.
- **Full paths in tracked files,** such as the server in `.mcp.json`, lead both versions to your own
  folder, or in a Git worktree to the main checkout. ARCI prints a line about them, and stops if a
  version read a file with a path that leads to a changed file. Use relative paths.
- **Names of tests** must not hold a full path, as in `test_answer[/home/me/shop/cases/1.txt]`. Each
  version runs in a folder of its own, so ARCI could not match them. Use relative paths or `ids=`.
- **New package versions** are tested only if your command installs them, because ARCI installs
  nothing. Without that, both versions run with the packages that you have now. If the old version does
  not work with them, it fails tasks for that reason, and this can hide a loss. Use an environment of
  its own to install them. A plain `pip install` would change yours:

  ```sh
  arci check-change --against main --max-rounds 20 --command "sh -c 'python -m venv .t &&
    .t/bin/pip install -q . pytest && .t/bin/python -m pytest tests/agent --junitxml={out}'"
  ```

  ARCI removes `.t` before the next launch. If the branch changes only package versions, use
  [two checkouts](#two-checkouts).

Each round starts from the same files. ARCI undoes what the agent wrote, committed or changed in its
folder. It cannot reset a cache in your home folder, a database or a server that keeps running, and a
server that was started from your folder runs the same code for both versions.

There is no verdict when ARCI cannot tell the two versions apart, for example when the command reads
none of the changed files or loads your code from another folder. The message says which file it was.
Then use [two checkouts](#two-checkouts). If only some changed files were not read, ARCI names them and
goes on. Look at that line before you trust a PASS. It is in the output and in `verdict.txt`, and
`arci change-report` does not repeat it.

Such a comparison cannot be paused and continued. If `--max-launches` or `--max-minutes` stops it, start
a new one.

In GitHub Actions, set `fetch-depth: 0` on `actions/checkout` and run the command in a step of its own.
The ARCI Action has no input for `--against` yet. `--copy` takes a path from the folder you are in and
can be repeated, and so can `--tests`. Submodules and Git LFS files are not supported yet. The reasons
are in [record 0047](../design/0047-check-against-a-branch.md).

### Two checkouts

Where `--against` cannot help, prepare the two folders yourself, starting in the top folder of the
repository. Make a checkout of the old version with
`git worktree add --detach ../old "$(git merge-base HEAD main)"`. With submodules, also run
`git submodule update --init` in it. Make an environment in each folder and install the project there.
Copy the files that Git does not track and your tests need, such as `.env` or a data file, into `../old`.
Without them the old version fails, and this hides a loss. Then run:

```sh
arci check-change --max-rounds 20 \
  --baseline "sh -c 'cd ../old && .venv/bin/python -m pytest tests/agent --junitxml={out}'" \
  --candidate '.venv/bin/python -m pytest tests/agent --junitxml={out}'
```

If your tests run in a subfolder, start ARCI there and let `cd` lead to the same folder of the old
checkout, such as `cd ../../../old/services/agent`.

Do not use one environment for both. With an editable install in it, both sides run the same code, and
the answer is PASS.

## Budget before running

One launch runs your whole test command, including its model calls and setup. One evaluated
round costs two launches. A pair is one task run on both sides. Add `--plan-only` to spend one
baseline launch on discovery and exit 0 after writing the registration. To run the comparison
afterwards, use a new directory. Without `--out-dir`, each invocation creates a unique directory
under `./arci-changes/`. An explicit directory must not exist.

| Tasks | Round cap | Max launches, including discovery | Earliest PASS, all wins | Earliest BLOCK, all losses | PASS with all ties |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 5 | 80 | 161 | round 2 | round 3 | round 16 |
| 20 | 20 | 41 | round 1 | round 1 | round 4 |
| 200 | 2 | 5 | round 1 | round 1 | round 1 |

These are extremes for complete rounds with no errors. They give no estimate of how soon your
change will decide. To compute the table, we used `default_max_rounds` and
`default_max_errored_pairs` from `arci.suite_stats` for each task count. We passed a
`SuiteRule` with alpha `1/20`, margin `1/10` and stakes `1/4` and `1/2` to `check_rule_plan`,
`earliest_pass_round`, `earliest_block_round` and `never_differs_pass_round`. Maximum launches
equal one plus twice the round cap.

Set the allowed mean loss with `--margin`, a positive fraction in lowest terms below one.
The default `1/10` means ten percentage points. The default cap is the smallest allowed cap
covering at least 400 pairs. Tight margins can require more. Set `--max-rounds N` to register
a different cap before evaluation. The released plan must allow PASS with all ties and allow
PASS when the error allowance is spent and every other pair is a win. It accepts at most
100,000 registered pairs. If even that many pairs cannot establish PASS when the sides always
tie, ARCI refuses the margin before spending a discovery launch. Fewer than three rounds gives
a warning. If a loss close to your margin matters to you, or if one launch of a round can have a
bad moment, see [which rule to use](#which-rule-to-use).

## Commands, results and errors

Each template must contain `{out}`. ARCI splits the template using POSIX quoting, replaces
every `{out}` inside each argument with a fresh absolute path, then starts the program directly
in your current directory. Shell operators need an explicit shell such as `sh -c '...'`.
In its script, write every `"{out}"` with quotes if the path can contain a space, and also every
variable that you store it in. Without them, ARCI adds the quotes itself in the simple case: `{out}`
stands once in the script, as an argument or behind `>`, the script uses no variable, and it is certain
that no quote is open there. Everywhere else the bare path goes in. Examples are `OUT={out}`, also as
an argument as in `make eval OUT={out}`, a second `{out}`, a `$NAME` or `$1` anywhere in the script, a
here-document or a backtick before `{out}`, and an option right before the name of the shell, as in
`uv run --frozen sh -c`.
Each child receives `ARCI_CHANGE_ARM` (`baseline` or `candidate`)
and `ARCI_CHANGE_ROUND` (0 for discovery, then 1, 2 and so on).
With `--rule random-cases`, it also receives [the name of one task](#let-your-command-run-one-task).
The timeout defaults to 600 seconds per launch. Use `--timeout-seconds` to change it.
Each launch has its own process group. When the command exits or times out, ARCI stops any
remaining processes in that group before it reads the result or starts another launch.
If you press Ctrl-C during a launch, ARCI stops its process group, records the cancellation
in `verdict.txt` and exits with status 130. If you press it while a finished verdict is being
printed, the lines already printed stay above the cancellation line. The exit status and the
last line that starts with `ERROR:` or `VERDICT:` are the result. In a campaign that is sealed with a
`manifest.json`, a closed terminal or a lost connection also stops the running launch, and there is no
verdict. If the output goes to a file, the campaign is recorded as cancelled with status 129. In a
campaign without that file, the verdict stays the last line if you press Ctrl-C while ARCI prints the
list of files after it. The exit status is still 130.

A helper that starts its own session leaves the process group, so ARCI cannot stop it
during clean-up. Process-group clean-up is tested in CI on Linux and by hand on macOS.
On Windows, the package installs and `arci --help` works. Running
`arci check-change` on Windows is unsupported.

Write one regular result file per launch. ARCI refuses symbolic links at the result path or
in place of the round directory. ARCI saves a snapshot alongside the original, for example
`round-001/baseline.snapshot.xml`. It records a digest as it copies the file. The reader
gets the discovery snapshot for the task list and the round snapshots for scoring. ARCI
checks earlier originals and snapshots against their digests immediately before each launch,
when assessing a round and before reporting the verdict. A mismatch ends the campaign with ERROR.
The reader loads one results file into memory at a time to hash and parse it.

The default format is pytest JUnit XML. Assertion failures
count as failures. Skipped tests and setup errors count as errors. An exception inside a test,
such as a judge that is down, counts as a failure too, and ARCI prints a warning when that
happened ([how to record it as an error](verdict.md#if-the-judge-can-break)). Use `--format csv` or
`--format jsonl` for rows with `task_id` and `outcome` (`pass`, `fail` or `error`). An optional
`round` field must agree with the assigned round, including round 0.

For JUnit, CSV and JSONL, ARCI accepts exit 0 or 1 with a valid file. For promptfoo,
ARCI sets `PROMPTFOO_FAILED_TEST_EXIT_CODE=100` and accepts 0 or 100 with a valid export.
A suite override that returns 1 ends the campaign with `ERROR`.

A command that fails to start, times out, dies from a signal or returns an unaccepted
status stops the campaign with ERROR. ARCI also reports ERROR for a missing, empty,
unreadable or malformed file, a file already at the output path before launch, a repeated
JUnit timestamp on the same side, a duplicate or unknown task, or a conflicting round
label. Evidence already written stays in place.
ARCI compares timestamps as instants when it can parse them and as text otherwise.
There is no retry, skipped round, replacement or fallback to an earlier verdict.
With `--rule random-cases`, a campaign goes on after [a few lost runs](#lost-runs-and-pairs).

Within valid files, a missing task or an error on either side counts as one errored pair.
Each such pair counts against both PASS and BLOCK. The rule allows one percent of
registered pairs to have errors, rounded up to a whole pair. If the total exceeds
that allowance, ARCI reports ERROR at the end of the round.

## Record the model server's state next to each round

A model server that stays up across launches, such as a local Ollama, can carry state from
one launch to the next. To keep a record of it, copy the example probe
[`ollama_state.py`](../../examples/model_server_state/ollama_state.py) into your project and
put it in front of each command:

```sh
arci check-change \
  --baseline 'python3 ollama_state.py -- env AGENT_PROMPT=prompts/old.txt python -m pytest tests/agent --junitxml={out}' \
  --candidate 'python3 ollama_state.py -- env AGENT_PROMPT=prompts/new.txt python -m pytest tests/agent --junitxml={out}' \
  --max-rounds 20 --provenance --out-dir prompt-comparison
```

The probe prints one JSON line, then runs your command in its place, so the process, its
timeout and its exit status are your command's own. The line is the first line of
`discovery/baseline.stdout`, and of `baseline.stdout` and `candidate.stdout` in each
`round-NNN/` folder. It holds the time, the arm and round, the server's version and uptime,
each model runner's process ID and uptime, and the loaded models with their expiry time.
Ollama shows no cache contents, so these are stand-ins. A new runner process means a fresh
cache. If the probe cannot reach the server, the line says so and your command still runs.

The line changes no verdict. In the version-2 campaign format, here chosen with
`--provenance`, `manifest.json` hashes these files as launch output. `arci change-report`
never prints launch output. The Action uploads it only with `include-launch-output: 'true'`.
The [example's README](../../examples/model_server_state/README.md) lists the fields, what
they leave out, the llama-server equivalents and a short script that tabulates the lines.

## Using promptfoo

With `--format promptfoo`, have each command run one prompt with one provider, use
`--no-cache` and write its JSON export to `{out}`. Let ARCI schedule the repeats.
ARCI keeps each original `.json` and scores its `.snapshot.jsonl` conversion.
For manual replay, list each side's snapshots in numeric
round order, leaving discovery out. See the [promptfoo recipe](promptfoo.md).

## Using Inspect AI

In 3.8.0 and later. Keep `--format jsonl` and put the launcher in front of each
`inspect eval` command: `python -m arci.inspect_launch --out {out} -- inspect eval TASK ...`.
The launcher runs the command with a new log folder, converts its one log to JSONL rows at
`{out}` and keeps the raw log beside them. See the [Inspect recipe](inspect.md).

## Read the verdict

- **PASS (0)** means the evidence puts the mean loss below the margin on these tasks.
  It establishes neither improvement, equality, safety nor performance on other tasks.
- **BLOCK (1)** means the evidence puts the mean loss above the margin on these tasks.
- **INCONCLUSIVE (2)** means there was too little evidence in either direction when the cap or a
  budget stopped the campaign. After a budget, you can
  [continue the same campaign](#pause-and-continue-a-campaign), except with `--against` and
  `--rule random-cases`.
- **ERROR (3)** means the campaign could not give a usable verdict.

Directly under the `VERDICT:` line, ARCI says which tasks the answer covers, for example
`This covers the 20 tasks you gave. Behaviour that no task tests is not covered.` The line is
not printed for ERROR or when no round was evaluated. It is printed, not sealed, and the
`arci change-report` Markdown repeats it under the verdict heading.
[A PASS says nothing about tasks outside the registered list](#what-is-not-covered).

ARCI reads the released rule at each complete round end and stops on a decision. Look in
`discovery/` and `round-NNN/` for each child's result, stdout, stderr and exit status.
Each complete evaluated round has a sealed decision. `verdict.txt` contains the printed plan,
verdict, the [warning about exceptions](verdict.md#if-the-judge-can-break) and the one about
[launches in which far fewer tasks passed](#launches-in-which-far-fewer-tasks-passed) when there is
one, the line that says which tasks it covers, launch record, absolute passes, repeated losses, the
[per-task warning](#tasks-that-got-worse-on-their-own), conditions and file index.
The imported-verdict block describes the result reader. The separate launch record shows
which commands check-change started. If the terminal table is shortened, the next line after
the verdict block gives the path to the sealed decision with the full table.

After the pass counts, ARCI says what to do next. For a BLOCK it names up to three tasks to look
at first. For a paused campaign it prints the command that continues it. These lines are
printed, not sealed, and they change no verdict.

## Pause and continue a campaign

In 3.14.0 and later.

Without a clear answer, a comparison can take many rounds. Register the most rounds you would
really run, and pause on the way:

```sh
arci check-change \
  --baseline 'env AGENT_PROMPT=prompts/old.txt python -m pytest tests/agent --junitxml={out}' \
  --candidate 'env AGENT_PROMPT=prompts/new.txt python -m pytest tests/agent --junitxml={out}' \
  --max-rounds 60 --pause-after 20 --out-dir prompt-comparison
```

If there is no verdict after 20 rounds, ARCI stops with INCONCLUSIVE and prints the command that
goes on:

```text
Paused after 20 of 60 registered rounds. To go on with the same comparison:
  cd /home/me/project && arci check-change --resume /home/me/project/prompt-comparison --pause-after 20
This adds at most 40 launches. Continue a directory only once. If the next part pauses too, continue the new directory.
```

`--resume` runs the next registered rounds and keeps the finished ones. The result is the same
as if the campaign had never paused, and the [error bound](#when-the-error-bound-applies) stays the
same: it holds at every round end up to the registered cap. Without `--pause-after` or another
budget option the campaign runs on until it has a verdict or reaches the cap.

- **It writes a new directory.** Choose it with `--out-dir`. The old one stays as it is. The new one
  is complete, so you can move it, share it or continue it without the old one. It takes over
  `discovery/` and the finished rounds. Other files that a command left in the old directory stay
  behind, with a warning. Your commands must not write into the folders that were taken over: ARCI
  then ends the campaign with an ERROR.
- **The settings come from the campaign**, with both commands. ARCI prints the commands before
  it starts one. Continue only a directory you trust, because its commands run with your
  permissions. The only other options are `--out-dir`, `--pause-after`, `--max-launches`,
  `--max-minutes` and `--max-cost-usd`. They count this part alone. ARCI refuses any other option.
- **Change nothing until the last round.** The tasks, both versions, their settings and the model
  must stay the same. ARCI refuses to go on if the first part ran on a clean Git checkout and you are
  now at another commit, and it warns about the other differences it can see. It cannot see a
  change in another checkout, an ignored file, an installed package, an environment variable or the model
  behind the agent. If one of them changed, start a new comparison.
- **What can go on.** A campaign that `--pause-after`, `--max-launches`, `--max-minutes` or
  `--max-cost-usd` stopped after at least one evaluated round, also one made by 3.5.0 or later. A
  campaign with a verdict, at its cap, with an ERROR or that was cancelled is finished. So is one
  that ran without a budget option. For promptfoo and `claude plugin eval` the directory must still
  hold their original `.json` exports. The GitHub Action has no input for this. Campaigns with
  `--against`, campaigns in a [launch ledger](launch-ledger.md) and campaigns with the [random-cases
  rule](#random-cases-rule) cannot go on.
- **Only the last list counts.** The list of [tasks that got worse on their
  own](#tasks-that-got-worse-on-their-own) is made anew at every stop. Read the one of the last
  part, and do not add up the lists of several stops.
- **Do not pick among campaigns.** Each new comparison has its own chance of a wrong verdict, and
  these add up. In a simulation of campaigns with 60 rounds and a true loss right at the margin, one
  campaign gave a wrong PASS in up to 1.5% of runs. Starting again until one passed gave it in up to
  7% with five starts, and in up to 26% with twenty. Continuing the same directory twice and keeping
  the better result is the same mistake.

A larger cap has a price. ARCI allows errors on 1% of the registered pairs, so it tolerates more
of them. With `--rule interval` the same rounds also decide less: when all pairs tie on 20 tasks,
PASS comes at round 8 with a cap of 8 and at round 14 with a cap of 24.

`arci change-report` verifies every part and lists them in a table. See
[record 0046](../design/0046-continue-a-campaign.md).

## When the error bound applies

At the default alpha of 1/20, a wrong PASS when the true mean difference (candidate minus
baseline) is at or below minus the margin has probability at most 2.5% over this campaign.
A wrong BLOCK when the difference is at or above minus the margin also has probability at
most 2.5%. These bounds require all of the following.

- Fix the rule, task list, pairing and round order before either evaluated side runs.
- Really rerun the agent for every task. Use fresh pairs, jointly independent across tasks
  and rounds. Disable response caches and replay. Dependence within a pair is allowed.
- For each task, the probability of each outcome must stay the same across rounds.
  Hold inputs, versions, settings, grading and retry policy fixed. Use the same grading
  criterion on both sides.
- Running one side before the other must have no effect. Reset any state that could carry over.
  The [random-order rule](#random-order-rule) and the [random-cases rule](#random-cases-rule) allow such an
  effect, under conditions of their own.
- Label infrastructure failures as errors.
- Keep the registered order intact. Never omit or replace rounds, extend the cap after seeing
  outcomes, or retry the same campaign until it passes. [Continuing a paused
  campaign](#pause-and-continue-a-campaign) up to its registered cap is allowed.

## What it cannot see

A new file can contain old model answers from a response cache. A command can also create
a fresh hard link, a new name for an old results file. File contents and matching outcomes
cannot tell you whether the model ran again. Disable caches and have the command write new results.

A model server shared across launches can carry state from one launch to the next, such as a
warm cache; ARCI cannot see it, its bound assumes the rounds are independent, and
[recording the server's state](#record-the-model-servers-state-next-to-each-round) lets you
check afterwards.

Use test commands you trust. A command runs with your permissions and can deliberately
rewrite ARCI's own files while it reads them. ARCI checks for changes at specific times.

A deterministic command can reach PASS on ties even when both sides fail every task. Read
the identical-outcomes warning and the absolute passes. A mean can also hide one failing
task. The report names every task the candidate lost in two or more rounds and gives its count,
and [can flag tasks that got worse when each is checked by itself](#tasks-that-got-worse-on-their-own).

Use descriptive `arci verdict` for existing results or a rule written after seeing results.
This command does not import those campaigns, read multi-epoch Inspect AI logs, check out
versions (except with [`--against`](#check-your-branch-against-main)), run launches in parallel
(except with [`--pairs-at-once`](#run-pairs-at-the-same-time)), repeat a round that failed or was
cancelled, or add new statistics to the verdict.
See the [imported-outcomes rule](../STATISTICS_OUTCOMES.md) and its
[round-end bound](../STATISTICS_SUITE.md).

## Launches in which far fewer tasks passed

If a judge, an API or the test setup is down while a launch runs, most of its tasks fail at once. If your
command writes them as fails, they count as wrong answers. For the old version, or for both versions, that
hides a loss and helps PASS. ARCI cannot see the reason, but it can name such launches:

```text
Warning: in at least 3 of the 20 rounds used, the baseline passed at most half as many tasks as in its best round.
  Baseline: round 4 (0 of 100), round 9 (0 of 100), round 17 (0 of 100). Its best round had 100.
A task that the baseline fails cannot count as a loss, so the PASS can be wrong.
The numbers do not show why, so look at the logs and the results.
```

What to do:

1. **Look at the logs and the results of these launches.** They are in folders such as `round-004/`.
2. **If something outside the agent broke,** repair it and [let your command report such results as
   errors](verdict.md#if-the-judge-can-break). In CSV and JSONL that is [the outcome
   `error`](#commands-results-and-errors), in pytest a skipped test, and with promptfoo [exit status
   1](promptfoo.md). Then start one new comparison, also if you like the verdict.
3. **If the agent itself failed, or many tasks depend on one thing that it got wrong,** the results are
   right as they are. An agent that breaks completely now and then is worse. If you start again after every
   warning, you hide that and can end with a wrong PASS.

ARCI names a launch if it passed at most half as many tasks as the best round of the same version, at
least 5 fewer, and far fewer than chance explains if the tasks fail on their own. For PASS it looks only
at the old version, for BLOCK at the new one and for INCONCLUSIVE at both, because the other launches did
not help the verdict. With a BLOCK, a launch also has to be worse than that of the old version in the same
round, unless the `--floor` gave the BLOCK. If a PASS has an old version that never passed a task, there
is no better round, and ARCI says that instead, if at least 5 tasks failed in each round. It does not question a BLOCK in which the new version
never passed a task, because an agent that fails completely looks the same. If the output says "New
version passed 0 of 100", look at the logs to see which of the two it was.

With the random-order rule, the warning has other sentences, because that rule allows that one launch of a
round is worse. [If the service was down](#if-the-service-was-down) explains them. The random-cases rule has
no such launches and does not print the warning. It has [a check of its
own](#if-a-service-fails-during-the-campaign).

**No warning does not mean that nothing was down.** A launch that lost less than about half of its right
answers is mostly not named. With few tasks, neither are several dead launches: with 10 tasks and 4 rounds,
ARCI can name one but not two. On the other hand, if many tasks need the same thing, such launches are
common without any outage. [How often it comes, in tables](../../bench/low_launches/TABLES.md).

The warning changes no verdict, exit status, sealed record or JSON report. So a pipeline that reads only the
exit status does not notice it. It is printed on stdout and in `verdict.txt`, by `arci verdict`, and in the
`arci change-report` Markdown, which the GitHub Action shows. You need ARCI 3.15.0 or later. See
[record 0050](../design/0050-low-launches.md).

## Tasks that got worse on their own

The verdict is about the mean, so one task can get much worse inside a PASS. After every
verdict that evaluated at least one round, ARCI also checks each registered task by itself
and lists the tasks that got worse, across all of them at a false discovery rate of at most
1 in 40. In this test campaign, two of six tasks passed on the old version and failed on the
new one in every round. With `--margin 1/2`, the mean loss of 1/3 passed at round 13, and the
warning names both tasks:

```text
Tasks that got worse on their own (checked across all 6 tasks, false discovery rate at most 1 in 40):
  task-0: 13 losses, 0 wins
  task-1: 13 losses, 0 wins
One task alone needs at least 11 losses and no win to be flagged among 6 tasks; 13 rounds were evaluated.
This is a warning and does not change the verdict. An empty list is not evidence that no task got worse.
```

How it decides, in plain words:

- For each task, a **loss** is a round where the old version passed and the new one failed,
  and a **win** is the reverse. Rounds where both agree, and errored pairs, do not count.
- The **e-value** of a task is what a bet that the new version is worse on that task would
  be worth, starting from 1 and averaged over every bet size b from 0 to 1: each loss
  multiplies the bet by 1 + b and each win by 1 - b. If the new version is not worse on the
  task, its expected value never rises above 1, however long the campaign runs. It is
  `e = integral from 0 to 1 of (1 + b)^losses (1 - b)^wins db`, computed exactly as a
  fraction; with no win it is `(2^(losses + 1) - 1) / (losses + 1)`.
- The tasks are combined once, at the round where the campaign stopped, with the
  **e-Benjamini-Hochberg** procedure. With K registered tasks, ARCI sorts the e-values from
  largest to smallest and flags the k largest, for the largest k whose k-th e-value is at
  least 40 K / k. Then, on average, at most 1 in 40 of the flagged tasks did not get worse,
  whatever the dependence between tasks. Every registered task counts in K, including tasks
  with no loss and no win.
- This is about pairs in which both results have a grade. If wins end as errors more often than
  losses, a task can be flagged without being worse, and more often than 1 in 40. So look at the
  errors of a flagged task before you blame the change.

Each loss can at most double a task's e-value. At the 1-in-40 rate, a run of fewer than 8
rounds cannot flag any task, however many tasks are registered, and the output says so. A
task with no win needs at least this many losses to be flagged alone, and the line in the output
gives this number. A task with wins can be flagged too, but it needs more losses:

| Registered tasks | Losses with no win |
|---:|---:|
| 6 | 11 |
| 20 | 13 |
| 50 | 14 |
| 96 | 15 |
| 200 | 17 |
| 500 | 18 |

With 96 tasks and five rounds the line reads `... 5 rounds were evaluated, so no task could
have been flagged in this run.` Tasks that got worse together need fewer losses each: two of
six need 10 each. So a run of at least 8 rounds but fewer than the table asks can still flag a
group, and the line gives the smallest group the run allowed. With 6 tasks and 10 rounds it
ends `... 10 rounds were evaluated, so in this run a task could be flagged only as one of at
least 2 flagged tasks.`

The list is a warning. It changes no verdict, exit status, sealed record, digest, manifest, plan
or JSON report, and an empty list is not evidence that no task got worse. To let a named task veto
the verdict, register it before the run with `--critical` (not available with `--rule interval`,
`--rule case-history`, `--rule random-order` or `--rule random-cases`). The 1-in-40 bound needs the rounds to be
independent of one another given what is registered, as for the verdict; within a round the two
versions and the tasks may depend on each other. The warning is printed on stdout and in
`verdict.txt` for every rule but `random-cases`, by `arci verdict` when it replays an `arci-change/2`,
`arci-change/3`, `arci-change/9` or `arci-change/10` rule, and as its own section of the
`arci change-report` Markdown. It is not printed for ERROR or when no round was evaluated. See
[record 0038](../design/0038-per-task-warning.md).

### Recheck only some tasks

A short run often cannot flag any task, but the output still names every task the new
version lost in two or more rounds. To look closer at a few tasks without rerunning the
whole suite:

1. Choose the tasks before any new run. Any way of choosing is fine, such as the tasks lost
   in two or more rounds, as long as the choice is fixed before the new rounds.
2. Filter both of your commands to those tasks (for pytest, add `-k` with their names), keep
   the same two versions and setup, and start one new campaign for all of them with a new
   `--out-dir`.
3. Read that campaign's own verdict and list. Its warning counts only the tasks you chose,
   so one task needs fewer losses with no win to be flagged: 10 among 3 tasks, 11 among 5.

Two shortcuts break the 1-in-40 bound. Do not add the first run's losses and wins to the
new ones: the first run chose these tasks because they looked worse, so their old counts
lean that way. Do not repeat the recheck until something is flagged: each try has its own
chance of a false flag, so five tries can have up to five times the chance of one. For the
same reason, use one campaign for all the chosen tasks, not one campaign for each.

What the recheck can tell you:

- If every chosen task got worse, the new campaign blocks before any one task can be named.
  In a test campaign of 3 tasks that lose every round, the verdict is BLOCK at round 5 and
  the list says `None flagged.` That BLOCK is about the chosen tasks together, not about
  your whole suite.
- If one of them got worse, the list can name it. In a test campaign of 3 tasks where one
  loses every round and the other two pass on both sides, the verdict is BLOCK at round 17
  and the list names that task. With each chosen task registered by `--critical`, that
  task's own test blocks at round 15. When every chosen task loses, `--critical` does not
  help: the main BLOCK still comes first, at round 6.
- A task that got only a little worse is often missed, and the recheck often ends
  INCONCLUSIVE. An empty list is still not evidence that no task got worse.

## Choose a rule before evaluation (3.5)

The examples above use the 3.0.0 rule. For a new campaign, register any of the following
options before either version is scored. Each selects the version-2 campaign format.

| Option | What the verdict can say |
| --- | --- |
| `--floor 0.8` | PASS also requires evidence that the new version's mean pass probability exceeds 80%, weighting each registered task equally. Evidence that it falls below 80% can BLOCK even if the old version does just as poorly. Choose a floor strictly between 0 and 1. |
| `--critical TASK_ID` | Give a named task its own BLOCK test. It can veto when the evidence puts that task's mean loss above `--critical-margin` (default zero). Repeat the flag for up to 32 distinct discovered IDs. The common critical margin must be at least 0 and below 1. |
| `--cluster round` | Count each completed round as one observation of the suite mean. Task outcomes may depend on one another within a round. With the default pair mode (`--cluster none`), pairs must be independent across tasks and rounds. |

At the registered level of 1/20, every PASS score needs to reach **40**. Every BLOCK score,
including the main test of mean loss, needs to reach **40 × m**, where m counts the main test,
one more for a floor and one for each critical task. For example, registering a floor and
one critical task raises the main BLOCK threshold from 40 to 120. With identical outcomes,
a comparison that would have blocked at 40 can now finish INCONCLUSIVE or even PASS.

ARCI checks for ERROR before reading the scores. At a complete round end, any BLOCK crossing
wins. Otherwise PASS requires both the main PASS crossing and, if registered, the floor PASS
crossing. They can happen in different rounds. A critical task's own test can only veto.
With one critical task, zero critical margin and no floor, it takes 13 consecutive losses
from the start to reach 80. A suite can PASS earlier. A missing veto supplies no evidence
that the critical task stayed within its margin.

With 20 tasks, a 10-point margin and no floor, all ties reach PASS after four rounds in
pair mode. Round mode needs 79 rounds regardless of the number of tasks. Both modes require
independent rounds. An incident spanning rounds can invalidate the error bound even in round
mode. [Statistical contract](../STATISTICS_CHANGE.md)

### When a broken task can still PASS

Suppose the baseline passes every task. The candidate fails the same critical task
every round and passes all the others. Use pair mode, a ten-point suite margin,
one critical task with zero critical margin, no floor, no errors and a cap of 20
rounds. Here is the first decision for each suite size.

| Tasks | Verdict | Round |
|---:|---|---:|
| 16 | BLOCK | 13 |
| 20 | BLOCK | 13 |
| 21 | PASS | 11 |
| 25 | PASS | 7 |
| 40 | PASS | 3 |
| 60 | PASS | 2 |

At 25 tasks the loss is four percentage points on average. The suite can establish
its ten-point limit before the task's BLOCK score reaches 80. The table describes
this exact sequence. Changing the margin, other grades or number of critical tasks
can change the ordering.

Reaching round 13 takes 27 launches including discovery. A new
[launch ledger](launch-ledger.md) allows 19, enough for nine rounds.
Even 13 rounds need not trigger the veto if the first round ties and the next
12 are losses. A larger cap never forces a campaign past an earlier decision.

Use the task warnings to investigate. Register `--critical` before evaluation
if you want a statistical veto. If a particular failure must always stop a
release, enforce that requirement with a separate CI assertion, even on PASS.

## Check the judge before the run (3.7.0)

If a model judge grades your tasks, it can give the same answer a different label on a second
look. Then some of the losses and wins come from the judge and not from your change. Grade the
same saved answers at least three times and pass the label files with
`--judge-check RUN1 RUN2 RUN3`. ARCI runs `arci check-judge` on them with its default
settings. Unless that check answers PASS, no run starts. The
[check-judge recipe](check-judge.md#gate-a-change-only-on-a-stable-judge) shows how to make
the label files and what this check cannot see.

## Which rule to use

These rules ask the same question: is the mean loss above or below your `--margin`? They answer with the
same words and exit codes. They differ in how much they have to run and in what your launches may do. A
launch is one run of your test command. With all rules but the random-cases rule, a launch runs all your
tasks, and a round has one launch of each version. The random-cases rule runs single tasks.

| Your case | Rule | Option |
|---|---|---|
| You look for big losses, or you are not sure which one to take. | The standard rule | none |
| A loss close to your margin matters, and your launches are steady. | [Case-history rule](#case-history-rule), experimental | `--rule case-history` |
| One launch of a round can have a bad moment, for example because a service that both versions use has bad minutes. | [Random-order rule](#random-order-rule) | `--rule random-order` |
| Your runs are expensive or slow, each task can run alone, and you want to know about the average over all tasks. | [Random-cases rule](#random-cases-rule), new | `--rule random-cases` |
| Your tasks influence each other. | The standard rule, [one observation for each round](#choose-a-rule-before-evaluation-35) | `--cluster round` |

- **Two of the rules with whole launches have a proven limit if many tasks of a launch fail together.** They
  need different things from you:
  - `--cluster round` allows every kind of influence within a round. But the rounds must not influence
    each other, so a bad time must not last for several rounds. The chances of each task have to stay the
    same, and it must not matter which version runs first. It also needs many rounds. If nothing differs
    and the margin is 10 points, PASS comes after 79 rounds.
  - `--rule random-order` takes at most 40 rounds. The conditions may change from launch to launch, and it
    may matter which version runs first. But your tasks must not influence each other, and the loss has to
    stay on the same side of the margin in good and in bad conditions. If a service fails that only one
    version uses, this is often not so.
- **The random-cases rule has no launch with many tasks.** Its limit holds too if the conditions change from
  run to run, and it may matter which version runs first. The verdict is about the average loss during the
  campaign. In return, it may never run some of your tasks, so it can miss a single broken one. Your command
  must be able to [run one task alone](#let-your-command-run-one-task).
- **With steady launches, the random-order rule mostly needs more rounds** than the standard rule and the
  case-history rule. That is the price of its limit. The standard rule is quicker for big losses, and the
  case-history rule for a loss close to your margin.
- **None of them can see a loss that an outage hides.** If everything fails in both launches of a round, a
  real loss does not show. If everything fails in one of them, it can look too small. [Report an outage as
  an error](verdict.md#if-the-judge-can-break). The random-cases rule [looks for outages and
  stops](#if-a-service-fails-during-the-campaign), but it does not find all of them.
- **Choose before the first run.** Do not try several rules and keep the verdict that you like.

There is also the [interval rule](#interval-rule). It has two margins and prints limits for the loss.

## Interval rule

**Status: opt-in.** You get this rule only with `--rule interval`. It is never the default.
It is in `agent-reliability-ci` 3.8.0 and later.
Without `--rule`, everything on this page above works as before. The rule was checked on
fresh reruns of four hosted models in the Gate-2 study. What that study shows and what it
does not show is under [What the evidence allows](#what-the-evidence-allows). Design record
[0033](../design/0033-interval-rule-after-gate-2.md) has the decision.

### When to use it

The default rule asks one question: is the mean loss below one margin (10 points by default)?
The interval rule asks two, with two margins:

- **BLOCK** when the evidence puts the mean loss above `--block-above` (default `1/50`, which
  is 2 points).
- **PASS** when the evidence puts the mean loss below `--pass-below` (default `1/20`, which is
  5 points).

After every complete round it also prints a lower and an upper limit for the loss. So you
see how far the campaign is from a decision, not only the verdict.

How often the rule decides depends on the size of the suite and on the size of the loss. The
studies saw it decide most of the time on 500 tasks with five rounds. On 96 tasks with five
rounds it passed an unchanged agent in 84.5% and 78.5% of campaigns and blocked almost every
planted 10-point loss, but it stayed undecided on about 4 of 5 planted 5-point losses. On 50
tasks with five rounds it stayed undecided on 72.8% of unchanged agents and on 92.35% of
planted 5-point losses. Sizes between 115 and 500 tasks were not measured. On a small suite,
expect INCONCLUSIVE most of the time for a 5-point loss. See
[How large a suite, and why this rule](#how-large-a-suite-and-why-this-rule).

### What the evidence allows

Read this before you rely on the rule. Three studies measured it. These are their results,
misses included.

Words used here: a **setup** is one agent program with one model and one temperature.
**Registered** means fixed in the study's plan before the count. **Undecided** means neither
BLOCK nor PASS by the last round (INCONCLUSIVE). The **stake** is one fixed number inside the
rule's arithmetic, set by the number of tasks and planned rounds. The **bound** is the 2.5%
limit that the rule's proof puts on each kind of wrong statement when its conditions hold.
The **proof** is the mathematical argument in the contract linked below.

- **Wrong statements were rare on published reruns.** On 120 published reruns of 12 agent
  setups, the interval's sixteen registered wrong-statement shares were between 0.33% and
  1.00%. The bound is 2.5%. A wrong statement is an interval that lies entirely above or
  entirely below the true loss.
- **It missed its own bar.** On 500 tasks with five rounds it blocked 1,914 of 2,400 planted
  5-point losses (79.75%). The same rule with the fixed stakes of ARCI 3.7.0 blocked 1,522
  (63.42%). The bar registered for the rule was 1,935. It missed that bar. The study asked
  whether stakes scaled to the number of tasks decide more often while wrong statements stay at
  or under 2.5%. Its plan allowed a yes only if four criteria were met, and this bar was one of
  them. So the study's answer is no. The stakes had been picked in a simulation. The plan said to
  stop if no candidate kept wrong statements at or under 1.0%. None did. The study went on: the
  limit was moved to 2.5% before the count, knowing that all three candidates met it.
- **That comparison reused old records.** An earlier study had already counted them. The
  stake used on 500 tasks first met fresh records later, in Gate-2 (below).
- **One setup went over the bound.** On fresh reruns of four setups, all 13 wrong statements
  (8 and 5 of 800) came from one setup. For that setup alone, at four runs per side, the
  shares were 8 and 5 of 200 (4.0% and 2.5%), against a bound of 2.5%. At two runs per side
  they were 6.0% and 7.0%. The other three setups decided almost nothing.
  Runs that differ from one another as a whole are outside the proof. This setup is a hint
  of that, chosen after the count. It is not a finding.
- **Small suites stay undecided.** On 50 tasks with five rounds the rule was undecided on
  72.8% of comparisons of an agent with its own reruns.
- **Planted losses are not real regressions.** A planted loss is made on purpose, by turning
  a random share of the new side's passes into fails. A real regression can be concentrated
  on a few tasks.

The third study, Gate-2, collected its own reruns. It ran four hosted models from two
providers on 96 agent tasks and on 500 tool-calling tasks. 32 of its 48 registered rounds
were completed, in one span of rounds registered as about 16 hours. Every registered
criterion was met. A **draw** is a campaign of five rounds built from the collected rounds.

- **An unchanged agent drew no wrong statement.** Two identical setups were compared, so the
  true loss is zero. At 96 tasks 0 of 400 draws claimed a larger loss than the true one and
  0 of 400 a smaller one. At 500 tasks both counts were also 0 of 400. The bound is 2.5% for
  each kind. These counts use two of the four models, one for each provider.
- **That clean count does not show much by itself.** The study's registration says so. It is
  the expected result when tasks vary independently within a round. The draws reuse the same
  32 rounds, so the count is an estimate and not a test.
- **No check flagged that rounds differ.** Three registered checks looked for runs or rounds
  that move as a whole. None raised a flag. These checks can miss a small shift. A
  **series** is the round-by-round totals of one setup, or of one pair of identical setups.
  At 500 tasks a shift of 1 point was not excluded in 1 of 8 series. At 96 tasks the study
  could not exclude a shift of 1 point at all.
- **The proof has a condition.** It holds for tasks that vary independently within a round.
  Gate-2 does not change that condition.
- **Nothing is claimed beyond this collection.** The study says nothing about other models,
  other suites or other days.

Sources: the
[Gate-0 result](https://github.com/ajaysurya1221/agent-reliability-ci/blob/2d55b8e3524bebfc4562afd003dbeda1f7aa903f/plan/exec/v2/study/RESULT-gate-0.md)
(commit `2d55b8e`) and the
[Gate-1 result](https://github.com/ajaysurya1221/agent-reliability-ci/blob/c9d0135b7c3e7939c4c1f874ff2f52f9249c5313/plan/exec/v2/study/RESULT-gate-1.md)
(commit `c9d0135`) and the
[Gate-2 result](https://github.com/ajaysurya1221/agent-reliability-ci/blob/9b4f9a0/plan/exec/v2/study/RESULT-gate-2.md)
(commit `9b4f9a0`). The full contract is
[the interval statistics page](../STATISTICS_INTERVAL.md).

### How large a suite, and why this rule

Gate-2 gives numbers you can plan with. They come from its draws: campaigns of five rounds,
200 for each provider and suite. Each cell below shows the two providers.

| With five rounds | 96 tasks | 500 tasks |
|---|---|---|
| Unchanged agent ends PASS | 84.5% and 78.5% | 100% and 100% (400 of 400 draws) |
| Unchanged agent ends INCONCLUSIVE | 15.5% and 21.5% | 0% and 0% |
| Unchanged agent ends BLOCK | 0% and 0% | 0% and 0% |
| Planted 5-point loss ends BLOCK | 22.5% and 18.5% | 100% and 96.0% (392 of 400 draws) |
| Planted 5-point loss ends INCONCLUSIVE | 77.5% and 81.5% | 0% and 4.0% |
| Planted 10-point loss ends BLOCK | 100% and 99.5% | 100% and 100% |

**Suite size.** With 500 tasks the rule decided almost every draw within five rounds. With
96 tasks a planted 5-point loss stayed undecided in about 4 of 5 draws. A planted 10-point
loss was blocked in almost every draw. An unchanged agent passed in about 4 of 5 draws and
was undecided in the rest. INCONCLUSIVE is not a wrong verdict. In these draws the rule
never blocked an unchanged agent and never passed a planted loss of 5 or 10 points. If a
5-point loss matters to you and your suite has about 100 tasks, plan for more tasks or more
rounds.

**Why not block on any drop.** The study counted simpler rules on the same draws. One adds up
the passes of each version over the same five rounds and blocks when the new total is lower.
It blocked an unchanged agent in 56.0% to 60.5% of draws. A second one blocks when the new
total is lower by 2 points or more. It blocked an unchanged agent in 6.5% and 9.5% of draws
at 96 tasks and in none at 500 tasks. The interval rule blocked an unchanged agent in 0 of
800 draws.

**A limit: this rule is cautious on small suites.** The study also counted a paired test
that is read once, after round five. The result tables call it `tost`. At 96 tasks it
blocked a planted 5-point loss in 52.5% and 53.0% of draws. The interval rule blocked 22.5%
and 18.5%. The paired test blocked a planted 2-point loss, which is a wrong verdict, in at
most 2.5% of draws. For one provider at 96 tasks it also passed a planted 5-point loss in
0.5% of draws. The interval rule did neither. So on a small suite the interval rule is the
more cautious of the two. At 500 tasks
the paired test blocked 400 of 400 planted 5-point losses and the interval rule 392. The
interval rule can be read after every round and stops at the first decision. The paired test
has one look.

These numbers describe one collection. Planted losses are not real regressions. To see what
your own suite and round budget can decide, use
`arci plan change --rule interval`:
[Plan for the interval rule](plan-change.md#plan-for-the-interval-rule).

### The command

Add `--rule interval` and `--max-rounds`. Both margins are optional.

```sh
arci check-change \
  --baseline "python agent.py old {out}" \
  --candidate "python agent.py new {out}" \
  --format csv \
  --rule interval --max-rounds 5 \
  --out-dir arci-change
```

- `--max-rounds K` is required. It is the number of rounds you plan, and it is part of the
  rule: ARCI uses it, with the number of tasks, to fix one internal setting (the stake)
  before any scored run. Choose it once. Do not change it after you have seen results.
- `--block-above R` and `--pass-below R` take a fraction or a decimal, such as `1/50` or
  `0.02`. Each must be a whole multiple of `1/200` (half a point). `--block-above` must be
  below `--pass-below`.

In GitHub Actions the same options are the inputs `rule`, `block-above` and `pass-below`.
With `rule: interval` you must also set `max-rounds`:

```yaml
- uses: ./
  with:
    mode: check-change
    format: csv
    baseline: python agent.py old {out}
    candidate: python agent.py new {out}
    rule: interval
    max-rounds: '5'
```

If ARCI refuses the campaign before any scored run, the job summary shows the refusal
message. For a refused plan it names the smallest `max-rounds` that would work, if one
exists within 100000 pairs. If an input cannot be read at all, for example a `max-rounds`
of `eight`, the summary names the option and does not repeat the value:
`the value given for --max-rounds is not valid`.

### Read the output

This is a real run: 60 tasks, five rounds, and a stand-in command where each version fails
two tasks per round. First comes the plan, before any scored run:

```text
arci check-change plan: 60 tasks, 5 rounds, at most 11 launches including discovery.
Interval rule (arci-change/3): block above 2.0 points, pass below 5.0 points, stake 22/64, 60 tasks, 5 planned rounds.
Earliest BLOCK: round 1 (all losses).
Earliest PASS: round 1 (all gains).
PASS with all ties: round 4. These are extremes, not estimates.
Errored pairs: with all other pairs tied, PASS is still reached by round 5 with at most 3 errored pairs. More than 3 errored pairs end the campaign in ERROR.
```

Then the verdict:

```text
VERDICT: PASS (exit 0)
This covers the 60 tasks you gave. Behaviour that no task tests is not covered.
95% interval for the mean pass-rate loss (old minus new): -5.0 to 5.0 points.
Interval rule (arci-change/3): block above 2.0 points, pass below 5.0 points, stake 22/64, 60 tasks, 5 planned rounds.
```

How to read it:

- **The line under VERDICT** says which tasks the answer covers: the 60 tasks given.
  Behaviour that no task tests is not covered.
- **The interval line** is the main result. The loss is "old pass rate minus new pass rate"
  in percentage points. A positive number means the new version passes less often. Here the
  evidence puts the loss between a 5-point gain and a 5-point loss.
- **PASS** came because the upper limit (5.0) reached the pass margin (5.0 points).
- **The rule line** repeats what was registered: both margins, the stake, the tasks and the
  planned rounds.
- The line after it gives the reason. For PASS and BLOCK it names the margin that was
  reached and the limit that reached it. For INCONCLUSIVE it says that neither limit reached
  its margin. For ERROR it names the cause, such as `errored pairs exceed max_errored_pairs`.
- A missing end reads `no lower limit yet` or `no upper limit yet`.
- If the output says the two limits have crossed, the conditions below probably do not
  hold. Treat that campaign with caution.

A second real run, where the new version failed ten tasks per round, stopped at round 3:

```text
VERDICT: BLOCK (exit 1)
This covers the 60 tasks you gave. Behaviour that no task tests is not covered.
95% interval for the mean pass-rate loss (old minus new): 4.0 to 23.0 points.
```

BLOCK came because the lower limit (4.0) is at or above the block margin (2.0 points).

`arci change-report DIR` shows the limits for every round. For the first run:

```text
| Round | Pairs | Losses | Ties | Gains | Errored | Lower limit | Upper limit | Lower, this round | Upper, this round | Verdict |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 60 | 2 | 56 | 2 | 0 | -17.0 | 17.0 | -17.0 | 17.0 | INCONCLUSIVE |
| 2 | 120 | 4 | 112 | 4 | 0 | -10.0 | 10.0 | -10.0 | 10.0 | INCONCLUSIVE |
| 3 | 180 | 6 | 168 | 6 | 0 | -7.0 | 7.0 | -7.0 | 7.0 | INCONCLUSIVE |
| 4 | 240 | 8 | 224 | 8 | 0 | -6.0 | 6.0 | -6.0 | 6.0 | INCONCLUSIVE |
| 5 | 300 | 10 | 280 | 10 | 0 | -5.0 | 5.0 | -5.0 | 5.0 | PASS |
```

The interval narrows as rounds add up. A pair is one task run on both versions in one round.
The exit codes are the usual ones: PASS 0, BLOCK 1, INCONCLUSIVE 2, ERROR 3. BLOCK is
checked before PASS, and the campaign stops at the first decision.

INCONCLUSIVE means neither limit was at its margin when the campaign ended: after the last
planned round, or earlier if `--max-launches`, `--max-minutes` or `--max-cost-usd` stopped
it. The plan check does not look at these budgets, so a budget that cuts rounds can make
PASS unreachable.

### Choose `--max-rounds`

ARCI checks your plan before any scored run. The check asks: if the two versions tied on
every task in every round, could the campaign reach PASS? If not, ARCI refuses the plan
(exit 3), because a new version that never differs from the old one could not pass. The
message names the smallest `--max-rounds` that works, if one exists within 100000 pairs.

At the default pass margin of 5 points the check needs 143 pairs. Pairs are tasks times
rounds.

| Tasks | Smallest `--max-rounds` |
|---:|---:|
| 12 | 12 |
| 20 | 8 |
| 50 | 3 |
| 72 | 2 |
| 115 | 2 |
| 143 or more | 1 |

This is the least that can pass when every pair ties. It is not a recommendation. Real
suites have losses and gains, and those need more rounds.

A smaller pass margin needs more pairs: 404 at 3 points, 892 at 2 points, 3,898 at 1 point
and 15,663 at half a point. Below the default margin, more rounds do not always help. The
stake steps down as the plan grows, so a larger plan can fail where a smaller one passes. At
3 points, 404 pairs pass but 420 to 425 pairs fail. The refusal message says so when a
smaller `--max-rounds` would pass. Run with `--plan-only` to see the plan check without
running the campaign.

A real refusal, from 60 tasks with `--max-rounds 2`:

```text
--max-rounds 2 cannot establish PASS below 5.0 points when every pair ties on 60 tasks; the smallest --max-rounds that can is 3
```

### Errored pairs

A pair is errored when either side has an error or no result. The rule counts an errored
pair against whichever claim it is testing. So errors can only widen the interval. They
never help a PASS or a BLOCK.

Two numbers matter, and both are in the plan's last line:

- **The errored pairs a PASS can absorb.** The plan prints the largest number of errored
  pairs with which PASS is still reached by the last round, when all other pairs tie. This
  number is printed only. It refuses nothing.
- **`max_errored_pairs`**, the hard limit. It is 1% of all planned pairs, rounded up. One
  errored pair more and the campaign ends in ERROR. There is no option to change it.

The smaller of the two is the one that matters. On small plans the first is smaller: with 50
tasks and five rounds, a PASS absorbs at most 2 errored pairs, although `max_errored_pairs`
is 3. So three errored pairs are within the limit and still rule out a PASS when everything
else ties. On large plans the second is smaller: with 500 tasks and five rounds a PASS could
absorb 87, but the campaign ends in ERROR at 26.

### What is refused

Each of these stops with exit 3 before any scored run:

1. `--rule interval` together with `--margin`, `--floor`, `--critical`, `--critical-margin`
   or `--cluster round`.
2. `--block-above` or `--pass-below` without `--rule interval`.
3. `--rule interval` without `--max-rounds`.
4. A margin that is not a whole multiple of `1/200`, a `--block-above` that is negative or
   not below `--pass-below`, or a `--pass-below` of 1 or more.
5. `--max-rounds` below 1 or above 100000, or more than 100000 pairs in total.
6. A plan that cannot reach PASS when every pair ties (the plan check above).
7. A rule file whose stake or `max_errored_pairs` does not match its tasks and rounds. This
   protects `arci verdict` and `arci change-report` against an edited rule.
8. `--rule interval` with `--example` or `--same`. The bundled example has 20 tasks and
   belongs to the default rule.

`arci plan change --pilot` is also refused for a campaign of this rule. A projection from a
finished pilot is not available for it. To plan from stated rates, use
`arci plan change --rule interval`: see
[Plan for the interval rule](plan-change.md#plan-for-the-interval-rule).

### What is not covered

The 2.5% bounds hold only under the conditions each verdict prints. They do not cover:

- runs that shift as a whole, for example an outage or a model update that hits many tasks
  in one round;
- a mean loss that changes between rounds;
- a `--max-rounds` chosen or changed after looking at results, including a new campaign that
  reuses old runs;
- a subset of the suite. Fewer tasks is a different plan with a different stake;
- any combination with a floor, critical tasks or `--cluster round`.

The proof limits wrong statements. It says nothing about how narrow the interval gets or how
often the rule decides. Those were measured, and the measurements are in "What the evidence
allows" above. A PASS says nothing about tasks outside the registered list.

### Expect INCONCLUSIVE on small suites

In the study, on 50 tasks with five rounds, the rule was undecided on 72.8% of comparisons
of an agent with its own reruns. That is the common outcome for a small suite, not a fault
in your setup. INCONCLUSIVE still prints the interval, so you can see what the evidence does
allow.

In the studies the rule decided far more often on 500 tasks than on 50. More planned rounds
are the other likely remedy. The Gate-2 result page has tables for ten rounds. Either must be
chosen before the campaign starts.

## Case-history rule

**Status: experimental and opt-in.** You get this rule only with `--rule case-history`. It is never the
default, and ARCI does not recommend it yet. You need ARCI 3.15.0 or later. It did well on answers of three
projects, but nobody has seen yet what it does if real launches go up and down together strongly. Read
[the numbers so far](#the-numbers-so-far) before you rely on it.

This rule is for losses that are close to your margin. In [replays](#the-numbers-so-far) it gave the
right verdict more often than the standard rule when the real loss was a few points away from it. It
asks the same question: is the mean loss above or below `--margin`? The verdicts and exit codes are the
same too.

What it does differently:

- **It compares each task with its own earlier rounds.** The standard rule asks in every round again
  whether a task that always loses was just unlucky. Here it is no surprise any more. That leaves less
  noise. "Case" in the name of the rule means one task on your list.
- **It plans ahead.** It looks at how much your results vary and how many rounds are left.
- **It waits when whole launches go up and down together,** for example because a service has bad
  minutes. Then the evidence can look strong and still be luck.

### When this rule helps

Use it when all of these are true:

- **A small loss matters to you, and you set `--margin` to the loss that you still allow.** For example,
  with `--margin 1/20` you allow 5 points, and BLOCK is right for a loss of 8. The default is 10 points.
  With it, PASS is right for the same loss.
- **You can pay for up to 81 launches** of your whole test command.
- **Your setup is steady.** One launch that fails completely rarely leads to a wrong verdict, but it can
  cost you the verdict. A service that is bad for an hour, or a model that slowly changes, can easily
  lead to a wrong one.

It helps most when each task behaves alike in every round. In the study behind this rule, 73% of the
tasks never changed in 30 launches of both versions.

Do not use it when one of these is true:

- **You look for big losses only.** The standard rule is quicker there. With a margin 10 points away
  from the real loss, it took 8 launches on average in the replays, and this rule took 14.
- **Bad times can last for several launches,** the service has outages now and then, or the service or
  the model slowly changes while the campaign runs. Then PASS and BLOCK can be wrong [far more
  often](#the-numbers-so-far) than the limit of 2.5% says. The standard rule has this problem too, but
  it stays within the limit longer. In a simulation that is not in the repository, all launches of about
  10 rounds in a row were better or worse together, typically by about 3 points. Each wrong verdict came
  in about 4% of the campaigns with this rule, and in about 1% with the standard rule. Run at a calmer
  time.
- **Many tasks often fail together, and the 2.5% must hold even then.** Waiting helps against short
  bad moments, but it is no guarantee. `--cluster round` and the [random-order rule](#random-order-rule)
  have a limit that allows such tasks, each under its own conditions. [Which rule to
  use](#which-rule-to-use) compares them. ARCI refuses `--cluster round` with this rule.
- **You need `--floor` or `--critical`.** ARCI refuses both with this rule.

### What it costs

One launch runs your whole test command. ARCI needs one launch to list the tasks and two for each round.
No PASS or BLOCK comes before round 6, so each of them takes at least 13 launches. 40 rounds take at
most 81. ARCI stops at the first verdict. In the replays below, the campaigns took 14 to 57 launches on
average, and 22 if nothing had changed.

To spend less, [pause on the way](#pause-and-continue-a-campaign) with `--pause-after`, or set a lower
cap with `--max-rounds`. A low cap makes this rule weaker. With 6 to 10 rounds, the standard rule can
find a clear loss more often.

A budget that ends before round 6, such as `--max-launches 11`, gives no PASS or BLOCK, unless you
continue the campaign. ARCI warns about such a `--max-launches` in the plan.

### The numbers so far

The rule was replayed on saved answers from a study of 21 real changes: 51 comparisons with 12 to 83
tasks, each also with the two versions swapped. We knew the real loss. So we set the margin a few points
above it, where PASS is right, or below it, where BLOCK is right. The table shows how often the right
verdict came, and in brackets the average number of launches:

| The margin is | Standard, 20 rounds | Standard, 40 rounds | Case history, 20 rounds | Case history, 40 rounds |
|---|---:|---:|---:|---:|
| 2 points away from the loss | 25.1% (37.0) | 47.2% (62.5) | 42.4% (35.9) | 74.1% (56.6) |
| 3 points away from the loss | 53.3% (31.3) | 81.7% (43.7) | 72.6% (29.6) | 94.5% (39.2) |
| 4 points away from the loss | 76.9% (25.3) | 95.9% (29.8) | 89.8% (24.1) | 99.4% (28.4) |
| 10 points away from the loss | 100.0% (8.3) | 100.0% (8.3) | 100.0% (13.5) | 100.0% (13.6) |
| Nothing changed, margin 5 points | 95.3% (16.7) | 99.8% (17.3) | 96.3% (19.6) | 99.9% (21.7) |

- **The answers in this table were also used to choose the rule.** So the numbers may look too good, and
  your own tests can behave differently.
- **Other answers from the same study** gave the same picture: with 40 rounds, 91.1% against 71.0% for
  the standard rule at 3 points, and 68.2% against 31.0% at 2 points. These are 30 comparisons that are
  harder than the rest. With the answers of the table above, the same 30 gave 92.0% against 72.7% at 3
  points, and 66.4% against 31.5% at 2 points.
- **Launches made up from the answers of another project** gave 97.5% against 82.4% for two versions of
  the software, and 99.0% against 65.4% for two models, at 3 points. At 2 points it was 84.4% against
  52.1% for two versions of the software, and 92.1% against 37.9% for two models. In these launches the
  tasks do not depend on each other. So this shows nothing about launches that go up or down as a whole.
- **Whole launches of another project,** which we recorded after the rule was finished: eight versions
  of a server with tools, 106 tasks and 40 rounds. At 3 points, the right verdict came in 98.9% against
  75.4% for the standard rule, after 37 and 43 launches on average. At 2 points it was 85.3% against
  36.4%. Most of these pairs are versions that do not follow each other. For the three real changes
  among them, it was 97% against 92% at 3 points, and 85% against 51% at 2. With the margin at the real
  loss, each wrong verdict came in at most 1.5% of the replays on average. These launches hardly went up
  and down together, so it is still open what the rule does if real ones do that strongly. [The
  plan](../../bench/case_history/miro/PLAN.md) and [the tables](../../bench/case_history/miro/TABLES.md)
  are in the repository.
- **Wrong verdicts.** PASS says that the loss is below the margin, and BLOCK says that it is above. If
  the two are equal, both are wrong. This is the hardest case, and the limit is 2.5% for each. With 40
  rounds, PASS then came in 0.86% of the replays on average and BLOCK in 1.16%. The standard rule had
  0.38% and 0.40%, so this rule uses more of the allowed 2.5%. In a longer run, which is not in the
  repository, two comparisons were a little above the limit for BLOCK, with 3.0% and 2.7%. In the saved
  launches, some tasks failed together. The limit is only proven if they do not, apart from moments that
  hit both versions alike and leave the loss on the same side of the margin.

The limit of 2.5% has a proof, with conditions. A computer has checked [the
proof](../../bench/case_history/lean/README.md) step by step. It cannot check whether your launches meet
the conditions. ARCI prints them after each verdict. When they do not hold, wrong verdicts can be much
more frequent. The next numbers show some such cases, again with the margin at the real loss and up to 40
rounds, if nothing else is said:

- **Launches with good and bad moments.** Here many tasks of a launch go right or wrong together. If
  every launch had a new moment, each wrong verdict came in at most 4% of the campaigns. With the
  standard rule it was up to 48%. If a moment lasted for many launches, it was 15.4% to 28.1% with this
  rule and 17.9% to 40.6% with the standard rule.
- **A judge with a changing scale.** Say the judge model grades each round by one of two scales, and one
  of them helps the new version in some tasks. Then these tasks go right or wrong together. If by chance
  the scale is the same in every round, nothing shows that there are two, and the rule does not wait. In
  a made-up example with 6 rounds, a real loss of 8 points and a margin of 6, a wrong PASS came in 17.8%
  of the campaigns and never with the standard rule. So keep the judge and its prompt the same, and let
  it grade each task on its own.
- **One launch that failed completely.** If this happens to the old version, a wrong PASS can come, and
  if it happens to the new one, a wrong BLOCK. With the bad launch in the first 20 rounds, that came in
  at most 0.08% of the campaigns, and in 73% with the standard rule. The price: if nothing had changed and one launch of the
  new version failed completely, half of the campaigns ended without a verdict.
- **A service that is down for both versions.** Such a round shows no loss, so it helps PASS. In the
  second half of a campaign the rule looks only at the difference between the two versions, so it does
  not wait because of such rounds. In a made-up example with 100 tasks, the new version always lost 6
  of them, but in each round the service was down with a chance of 15%, and then both versions failed
  all tasks. With a margin of 5 points PASS is still wrong, but it came in 29% of the campaigns, and
  in 5.4% with the standard rule. With 6 rounds it was 11.8% against 4.0%. So if a service was down,
  record the results as errors and not as fails, also if it is the service that your agent calls. In
  CSV and JSONL that is [the outcome `error`](#commands-results-and-errors), and in pytest [a skipped
  test](verdict.md#if-the-judge-can-break). Then the campaign usually ends with ERROR. If they were
  written as fails, ARCI [names these launches](#launches-in-which-far-fewer-tasks-passed), but the
  verdict stays the same.
- **One launch that failed in part.** This is not caught so well. Here about a fifth of the tasks failed
  in one of the first 20 rounds. The result depends on the answers. On the answers of the table above,
  this rule was better on average: 2.14% wrong PASS (old version) and 2.21% wrong BLOCK (new version)
  against 2.96% and 3.23% with the standard rule. But that lead comes from a few comparisons, above all
  from one with 83 cases. On the other answers of the same study, this rule was worse: 2.49% and 2.47%
  against 1.67% and 1.86%. On launches made up from the answers of another project, it was 1.94% and
  2.36% against 3.33% and 3.01% for two versions of the software, and 0.66% and 0.80% against 3.97% and
  3.97% for two models. If the bad launch came later, in rounds 21 to 40, the standard rule was better
  on average: about 0.8% against 1.8% on the answers of the table above, in a run that is not in the
  repository.
- **Rare outages.** In this test, each launch of the new version had a chance of 1 in 10 to lose about
  40% of its right answers. A wrong PASS came in 20.86% of the campaigns on average and in 44.3% for the
  worst comparison. The standard rule had 31.11% and 59.0%.
- **A slow drift.** Here the verdict is often wrong. The new version lost more and more of its right
  answers, up to 10% in the last round. A wrong PASS came in 34.34% of the campaigns on average and in
  82.3% for the worst comparison. The standard rule had 44.39% and 93.7%.

[All tables](../../bench/case_history/TABLES.md) are in the repository, with the program that makes
them. See also the [statistical contract](../STATISTICS_CASE_HISTORY.md) and [record
0049](../design/0049-case-history-rule.md).

### Try it

Save this stand-in for an agent as `agent.py`. The new version always fails four of 50 tasks. Six others
flip at random in both versions. So the real loss is 8 points:

```python
"""A stand-in for an agent with 50 cases. It writes one CSV row for each case."""

import os
import random
import sys

version, out = sys.argv[1:]
chance = random.Random(version + os.environ["ARCI_CHANGE_ROUND"])
with open(out, "w") as file:
    print("task_id,outcome", file=file)
    for case in range(1, 51):
        if case <= 4:
            passed = version == "old"  # the change broke these four
        elif case <= 10:
            passed = chance.random() < 0.5  # these six flip at random
        else:
            passed = True
        print(f"case-{case:02},{'pass' if passed else 'fail'}", file=file)
```

Allow a loss of 5 points:

```sh
arci check-change \
  --baseline 'python agent.py old {out}' \
  --candidate 'python agent.py new {out}' \
  --format csv --rule case-history --margin 1/20 \
  --out-dir small-loss
```

First ARCI prints the plan:

```text
arci check-change plan: 50 tasks, 40 rounds, at most 81 launches including discovery.
Case-history rule (arci-change/9), experimental: margin 1/20, 5 points; no PASS or BLOCK before round 6; 50 tasks; 40 planned rounds.
This rule gives no PASS or BLOCK before round 6 (13 launches including discovery).
Earliest BLOCK: round 6 (all losses).
Earliest PASS: round 6 (all gains).
PASS if every task always passes with both versions: round 6. These are extremes, not estimates.
```

The three rounds with "all losses", "all gains" and "always passes" are for campaigns in which nothing
ever varies. If both versions agree but go up and down together, PASS can come later.

Then it runs the rounds. The verdict comes after round 27:

```text
arci check-change verdict
VERDICT: BLOCK (exit 1)
This covers the 50 tasks you gave. Behaviour that no task tests is not covered.
BLOCK: on these 50 tasks the new version is worse than the old one by more than the allowed loss of 1/20, 5 points.
Case-history rule (arci-change/9), experimental: margin 1/20, 5 points; no PASS or BLOCK before round 6; 50 tasks; 40 planned rounds.
Mean loss exceeds the registered margin 1/20.
Rule SHA-256: 229fe98897efed2dcd36dbabef2ba8132724e8ad1309274091496f6dce343275
Evaluated through round 27 of 40. PASS wealth 2.97267e-17, BLOCK wealth 44.1900. Each wealth measures the evidence for one verdict. It starts at 1, and a verdict needs 40.
Old version passed 1258 of 1350 task runs. New version passed 1162 of 1350.
```

A **wealth** is the score for one verdict. It grows when the results speak for that verdict. ARCI reads
both at the end of each round. Here the BLOCK wealth has reached 40, and the PASS wealth is almost 0.
`arci change-report small-loss` shows both wealths for every round.

This took 55 launches. On the same answers, the standard rule with `--max-rounds 40` gives BLOCK too,
but only at round 39, after 79 launches. This is one made-up agent. It shows how the command works, not
how good the rule is.

### When a side has to wait

A campaign can end with INCONCLUSIVE although the wealth of one side, or of both, has reached 40. Then
the output names that side and says why it waits:

- **"this rule gives no PASS or BLOCK before round 6":** The campaign stopped early. [Continue
  it](#pause-and-continue-a-campaign).
- **"all rounds together do not show a loss above the margin"** (or below it, for PASS): A few rounds
  spoke for this verdict, but the average of all rounds does not. Treat it as a normal INCONCLUSIVE.
- **"whole launches went up and down together":** The launches differ more than we would expect if each
  task varied on its own. This can be chance. It can also mean that something touches many tasks at
  once, such as a service with good and bad minutes. The rule cannot tell the two apart, so it waits.
  You can look for a cause, as shown below.

Here is an example of the third kind. Nothing had changed, but in round 4 all tasks of the new version
failed. `arci change-report` shows it under "Evidence by round". These are three of its lines:

```text
| Round | Old passed, this round | New passed, this round | Pairs | Losses | Gains | Errored | PASS wealth | BLOCK wealth | Verdict |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 3 | 45 | 50 | 150 | 2 | 9 | 0 | 106.103 | 0.0114623 | INCONCLUSIVE |
| 4 | 47 | 0 | 200 | 49 | 9 | 0 | 8.16694 | 71574.5 | INCONCLUSIVE |
| 5 | 45 | 46 | 250 | 49 | 10 | 0 | 10.8968 | 38570.9 | INCONCLUSIVE |
```

The two columns "this round" are for that round alone. In round 4, 47 of 50 tasks passed with the old
version and none with the new one. So that is the launch to look at. The other counts are totals. The
BLOCK wealth is far above 40, but a BLOCK would have been wrong. The rule waited, and this campaign
ended with INCONCLUSIVE after all 40 rounds.

If both versions fail completely in the same round, the losses and gains stay the same, because no pair
differs. The two columns still show it: both are 0 for that round.

What to do:

1. **Look for a launch that went wrong.** ARCI often [names
   it](#launches-in-which-far-fewer-tasks-passed). If not, run `arci change-report DIR` and find a
   round where far fewer tasks passed than in the others, or far more, or where many had an error. The
   results and logs are in the folder of that round, such as `round-004/`.
2. **If something outside your change was the cause, fix it and run a new comparison at a calmer time.**
   It has its own chance of a wrong verdict. Do not repeat it until it passes.
3. **If no launch stands out, the results cannot tell what it was.** It can be chance, or many launches
   were each a little better or worse than the others. [Continue](#pause-and-continue-a-campaign) the
   campaign if it was paused. Otherwise treat it as a normal INCONCLUSIVE.
4. **Let your tests report an outage as an error, not as a fail.** [Here is
   how](verdict.md#if-the-judge-can-break) for a judge that can break. In its round, an error counts
   against both verdicts. If a launch writes no usable file, runs into the time limit or ends with an
   exit code that ARCI does not accept, the campaign ends in ERROR at once and does not use up the other
   launches. If the file is there but every result in it is an error, the campaign ends in ERROR after
   that round. With a single task, one such round is allowed, and only a second one ends the
   campaign.

### Options of this rule

- `--margin R` is the allowed mean loss, as with the standard rule. The default is `1/10`, so 10 points.
  To see smaller losses, set it lower.
- `--max-rounds K` goes from 6 to 40. The default is 40. Tasks times rounds can be at most 100000.
- In GitHub Actions, set `rule: case-history`. `margin` and `max-rounds` have the same defaults there.
- `--plan-only`, `--provenance`, `--pause-after`, `--resume`, `--max-launches`, `--max-minutes`,
  `--max-cost-usd`, `--judge-check`, `--against`, `--format`, `--timeout-seconds` and `--out-dir` work
  as usual.
- ARCI refuses `--floor`, `--critical`, `--critical-margin`, `--cluster round`, `--block-above`,
  `--pass-below`, `--example`, `--same`, `--ledger` and `--campaign-id` with this rule. The message
  names every one that you gave. Nothing is started, and the exit code is 3.
- ARCI also refuses a plan that could not reach PASS if both versions always agreed. This check needs
  your list of tasks, so it comes after the first launch.
- ARCI refuses every margin that the standard rule refuses. This includes very small ones such as
  `1/12500`, with which the standard rule would need more than 100000 pairs for PASS if both versions
  always agree.

Fix the tasks, the margin and the cap before the first round, and do not change them later. Do not
repeat a comparison until you get the answer you want. Each new one has its own chance of a wrong
verdict.

If one side of a pair has an error or no result, the pair counts as the worst result for each verdict.
So the evidence of that round is never stronger than with the lost result, for either verdict. But the
pair also changes how much the launches seem to differ. So in rare cases, a verdict that had to wait can
come because of it. The limit of 2.5% covers that. ARCI allows errors for 1% of the planned pairs,
rounded up. More of them end the campaign in ERROR. If some failures were exceptions, the [warning about
them](verdict.md#if-the-judge-can-break) gives their number. With this rule it does not say whether the
verdict depends on them.

`arci plan change` cannot project this rule. It also refuses a campaign of this rule after `--pilot`.

## Random-order rule

**Status: opt-in.** You get this rule, Random Launch Order, only with `--rule random-order`. It is never
the default. You need ARCI 3.16.0 or later. Only the order of the two launches is random. ARCI does not
shuffle your tasks.

**What is known so far:** the limit for wrong verdicts [has a proof](../STATISTICS_RANDOM_ORDER.md), but
no outside specialist has checked it yet. [One live test](../../bench/random_order/live/README.md) with
fresh answers of one model on one project met all pass marks that we had fixed before. We switched the
good and bad moments of that test ourselves. It recorded 10 campaigns with a planted loss and judged each
one with 2,000 newly drawn orders. With the margin at the loss, a wrong PASS came in 0.86% of them and a
wrong BLOCK in 0.74%. With the margin 10 points away, the right verdict came in 75.9%, and the plan had
expected 83.5%. The rest mostly had no verdict after 40 rounds.

A round has two launches, one after the other. If the model service has a bad minute during one of
them, many tasks fail at once. Then the version that was just running looks worse than it is.

This rule expects that. ARCI draws at random which version runs first in each round. If both versions
use the service, a bad minute hits them equally often on average, so it helps neither of them. The other
rules do not use the draw.

**What you get:** a wrong PASS and a wrong BLOCK each stay at 2.5% at most, if the conditions below
hold. One launch of a round may have better or worse conditions than the other one, and that may hit
many tasks at once. The case-history rule and the standard rule without options do not promise that.
[`--cluster round`](#which-rule-to-use) has a limit of its own, under other conditions.

**What it needs from you:**

- **Tasks that do not influence each other.** A bad minute from outside is fine. But if the first
  tasks use up a limit that the later ones need, or if tasks write to the same files, the 2.5% does
  not hold.
- **A loss that stays on the same side of the margin,** in good and in bad conditions. Say that you allow
  5 points and the new version is 8 points worse. If it is still 7 points worse in a bad minute, all is
  well. But if nearly everything fails in a bad minute, both versions fail alike, and the loss there is
  close to 0. If that hits one launch of a round, the round shows about 4 points, the average of 8 and 0.
  That is less than you allow. So the limit for a wrong PASS does not hold. [If the service was
  down](#if-the-service-was-down) has numbers for this.
- **Bad minutes that can hit either version.** The draw does not help if a service fails that only one
  version uses, for example because your change is a switch to another model. If the service of the old
  version is down, a real loss can get PASS. If the service of the new version is down, you can get BLOCK
  although nothing else got worse.
- **Fresh answers in every round.** Turn off caches that repeat old answers.
- **Nothing that reacts to the draw.** Your command must not behave differently because a version runs
  first.

### When this rule helps

Use it if you cannot rule out that one launch of a round has better or worse conditions than the other
one. Examples are a service with bad minutes that both versions use, a rate limit that other people use
up, or a cache that is warm for the second launch. The rule is made for moments in which more tasks fail
than usual, but most of them still work. If your own tasks use up the rate limit, they influence each
other, and the 2.5% does not hold.

Do not use it when one of these is true:

- **Your launches are steady.** Then the [case-history rule](#case-history-rule), which is still
  experimental, needs fewer launches for the same question. We played both rules with recorded launches of
  another project and a margin 3 points away from the real loss. The random-order rule gave the right
  verdict in 96.6% of the campaigns, after 43.9 launches on average. The case-history rule gave it in
  98.9%, after 37.1.
- **You look for big losses.** The standard rule is quicker there.
- **The service is down completely again and again.** Then a real loss can get PASS, see [If the service
  was down](#if-the-service-was-down).
- **You have only a handful of tasks.** Then this rule misses a real loss more often than the
  case-history rule. We played made-up campaigns with 5 tasks and a margin of 20 points. The old version
  passed each task with a chance of 70% and the new one with 30%, so the loss was 40 points. This rule
  said BLOCK in 65% to 89% of the campaigns, and the case-history rule in 75% to 94%. The rest had no
  verdict after 40 rounds. The highest numbers are for steady launches. For the others, good and bad
  moments turned the 70% into 81% or 56%, and the 30% into 44% or 19%. Each number comes from 2,000
  campaigns, so it can be about 2 points too high or too low by chance. These runs are not in the
  repository. So a very small suite needs more tasks, or more rounds if you planned fewer than 40.
- **You have more than 400 tasks,** or you need `--floor` or `--critical`. ARCI refuses that with this
  rule.

[All tables](../../bench/random_order/TABLES.md) compare the three rules on the same launches.

### Try the random-order rule

Take the stand-in agent `agent.py` from [the example above](#try-it), and allow a loss of 5 points
again:

```sh
arci check-change \
  --baseline 'python agent.py old {out}' \
  --candidate 'python agent.py new {out}' \
  --format csv --rule random-order --margin 1/20 \
  --out-dir random-order
```

The real loss is 8 points, so BLOCK is right. In one of our tries it came after round 31:

```text
arci check-change verdict
VERDICT: BLOCK (exit 1)
This covers the 50 tasks you gave. Behaviour that no task tests is not covered.
BLOCK: on these 50 tasks the new version is worse than the old one by more than the allowed loss of 1/20, 5 points.
Random-order rule (arci-change/10): margin 1/20, 5 points; no PASS or BLOCK before round 6; 50 tasks; 40 planned rounds.
Mean loss exceeds the registered margin 1/20.
Rule SHA-256: 15a8a76a09e14c89dd619c93d37bf02f91597f7f0c5c340bbf50561b593c2f79
Evaluated through round 31 of 40. PASS wealth 0.00000178547, BLOCK wealth 42.9043. Each wealth measures the evidence for one verdict. It starts at 1, and a verdict needs 40.
Old version passed 1446 of 1550 task runs. New version passed 1332 of 1550.
```

Your numbers will differ, although the agent gives the same answers again. Each campaign draws its own
order. We played these answers with 1,000 other orders, in a run that is not in the repository. BLOCK
came in 964 of them, after 38 rounds on average, and the other 36 had no verdict after 40 rounds. The
case-history rule needs 27 rounds here. That is the price on steady launches.

`arci change-report random-order` shows for each round which version ran first, and how many tasks
each one passed. A wealth that can no longer reach 40 in the rounds that are left stays as it is. Here
that is the PASS wealth in the last rounds.

### The seed

`rule.yaml` has a line `order_seed` with 64 random letters and digits. ARCI draws it anew for each
campaign, right before round 1. It decides which version runs first in each round.

- **You do not have to do anything with it.** You cannot set it either, because a draw that somebody
  picks is no draw.
- **Two campaigns with the same settings have different orders.** That is also true for a run with
  `--plan-only` and the real run after it. So the rounds named in the plan can differ a little too.
- **Use a rule file for one comparison.** The 2.5% is a chance over the draws, and a rule file holds one
  draw. With the same file, a second comparison has the same order again. If it is one of the rare
  orders that lead to a wrong verdict, the same wrong verdict can come again. So do not keep one
  `rule.yaml` and give it to `arci verdict` for each new change.
- **A campaign keeps its seed.** If you [pause and continue it](#pause-and-continue-a-campaign), or
  check it with `arci verdict` or `arci change-report`, the order is the same as before.
- **Do not edit the seed. Do not start new campaigns to get an order that you like better.** In both
  cases the limit of 2.5% does not hold. ARCI cannot always see it: `arci verdict` alone takes every seed
  that has the right form.

### If the service was down

An outage is a time in which everything fails. If your tests write that as fails, a real loss can hide
behind it, and the limit for a wrong PASS does not hold any more. This is what a round shows if both
versions use the service:

- **Both launches of a round failed:** the round looks like a tie, and a real loss does not show at all.
- **One launch of a round failed:** the round shows only half of a real loss, on average over both
  orders. So a loss between one and two margins looks smaller than the margin.

The limit for a wrong BLOCK still holds then. Such an outage can hide a loss, but on average over both
orders it cannot make one that is above the margin.

**If only one version uses the service, the draw does not help.** An outage then hits the same version in
both orders. If it is the old version, a PASS can hide even a large loss. If it is the new version, a
BLOCK can come although nothing else got worse. We played campaigns with 50 tasks, the default margin of
10 points and an outage in about half of the rounds. With a real loss of 30 points and outages of the old
version alone, a wrong PASS came in 66% of them. With no loss and outages of the new version alone, BLOCK
came in 83%. There were 10,000 campaigns for each number, in a run that is not in the repository.

**How often does one failed launch lead to a wrong PASS if both versions use the service?** We played
campaigns with 50 tasks and the default margin of 10 points. The old version passes all tasks and the new
one always fails 7. So the real loss is 14 points, and BLOCK is right. In some rounds, picked by chance,
everything fails in the second launch:

| Rounds with such an outage | Wrong PASS | BLOCK | No verdict |
|---|---:|---:|---:|
| none | 0.0% | 100.0% | 0.0% |
| 1 of 10 | 0.0% | 53.9% | 46.1% |
| 5 of 10 | 1.0% | 4.6% | 94.4% |
| 7 of 10 | 2.4% | 2.4% | 95.2% |
| 8 of 10 | 8.6% | 1.5% | 90.0% |
| 9 of 10 | 33.9% | 0.8% | 65.3% |
| all | 100.0% | 0.0% | 0.0% |

So one bad launch now and then hardly ever gives a wrong PASS here, but it often costs you the verdict.
It gets dangerous if the same launch of the round, such as the second one, fails in most rounds. Each
line has 10,000 campaigns that are not in the repository. In them, no task varies by chance. The more
your tasks vary, the more often such a campaign ends without a verdict. [The statistical
contract](../STATISTICS_RANDOM_ORDER.md#what-is-not-covered) has more numbers, also for the other rules.

What to do:

1. **Let your tests report an outage as an error, not as a fail.** [Here is
   how](verdict.md#if-the-judge-can-break). An error counts against both verdicts. If more than 1% of
   the planned pairs are errors, the campaign ends in ERROR. That is better than a wrong PASS.
2. **Look at the warning.** ARCI often [names launches](#launches-in-which-far-fewer-tasks-passed) in
   which far fewer tasks passed. With PASS and INCONCLUSIVE, it also counts the rounds in which no task
   passed in one launch, but at least 10 tasks in the other one. If you have fewer than 20 tasks, half of
   them are enough. `arci change-report` shows for each round how many tasks passed with each version and
   which one ran first.
   - **It can miss an outage,** above all if only a part of the tasks failed, if you have fewer than 5
     tasks, or if fewer than 10 tasks (or half of a small suite) pass in a normal launch. If both launches
     failed in most rounds, there is often no warning either, also with a PASS. ARCI then takes such
     launches for the usual ones. So also look at how many tasks passed in all, for example `Old version
     passed 100 of 800 task runs`.
   - **It can also come by chance in a small suite.** Take 10 tasks that do not influence each other and
     that each pass with a chance of 30%. By calculation, 29% of the campaigns with 40 rounds then have
     such a round without any outage. If all tasks have the same chance, whatever it is, this is below 2%
     with more than 20 tasks.
   - **With a BLOCK, ARCI names only launches that were bad for the new version alone.** If both versions
     use the service, the limit for a wrong BLOCK still holds. If only the new version uses it, the BLOCK
     can be wrong. If the service was down in most rounds, there is mostly no warning, because then such
     launches are the usual ones.
3. **Start one new campaign when the service works again.** Do not repeat campaigns until one passes.
4. **Do not count on a smaller margin alone.** With a margin of 5 points instead of 10, a loss of 14
   points is safe from half-hidden rounds, because half of it is still above 5. But now a loss between 5
   and 10 points has the same problem. If both launches fail, a smaller margin does not help at all.

### Options of the random-order rule

- `--margin R` is the allowed mean loss. The default is `1/10`, so 10 points. ARCI refuses every margin
  that the standard rule refuses.
- `--max-rounds K` goes from 6 to 40. The default is 40, so at most 81 launches. No PASS or BLOCK
  comes before round 6, so each of them takes at least 13 launches.
- In GitHub Actions, set `rule: random-order`. `margin` and `max-rounds` have the same defaults there.
- `--plan-only`, `--provenance`, `--pause-after`, `--resume`, `--max-launches`, `--max-minutes`,
  `--max-cost-usd`, `--judge-check`, `--against`, `--format`, `--timeout-seconds` and `--out-dir` work
  as usual.
- ARCI refuses `--floor`, `--critical`, `--critical-margin`, `--cluster round`, `--block-above`,
  `--pass-below`, `--example`, `--same`, `--ledger` and `--campaign-id` with this rule. Nothing is
  started, and the exit code is 3.
- ARCI also refuses more than 400 tasks, and a plan that could miss PASS if both versions always agreed. To
  find out, it plays your plan in two fixed orders. Both must end in PASS. These checks need your list of
  tasks, so they come after the first launch.
- **Stay away from the smallest margin that ARCI accepts.** The check for PASS does not look at the drawn
  order. So with a very small margin, PASS can be out of reach in that order, and the campaign starts all
  the same. With 5 tasks that always pass with both versions, `--margin 1/50` and 40 rounds, that was so
  in 126 of 1,000 draws, in a run that is not in the repository. With `--margin 1/40`, PASS came in round
  35 in all of 200 draws. So look at the plan with `--plan-only` first. The real run draws its own order,
  so this look does no harm. The line `If both versions always pass` names the round of this PASS. If that
  is the last round, or if the line says `no PASS within 40 rounds`, take a larger margin or more tasks. If
  you planned fewer than 40 rounds, more rounds help too.

If one side of a pair has an error or no result, the pair counts as the worst result for each verdict.
If only a few of your tasks ever vary, one such pair can undo the evidence of several rounds, and the
verdict comes later or not at all. [Why, with numbers](../STATISTICS_RANDOM_ORDER.md#what-a-lost-pair-can-cost).
If some failures were exceptions, the [warning about them](verdict.md#if-the-judge-can-break) gives
their number. With this rule it does not say whether the verdict depends on them.

`arci plan change` cannot project this rule. It also refuses a campaign of this rule after `--pilot`.
See the [statistical contract](../STATISTICS_RANDOM_ORDER.md) and [design record
0052](../design/0052-random-order-rule.md).

## Random-cases rule

**Status: opt-in.** You get this rule, Random Case Draw, only with `--rule random-cases`. It is never the
default. You need ARCI 3.17.0 or later.

**What is known so far:** the limit for wrong verdicts [has a proof](../STATISTICS_RANDOM_CASES.md), and
a computer [has checked it](../../bench/random_cases/lean/README.md). No outside specialist has checked it
yet. [One live test](../../bench/random_cases/live/README.md) ran with fresh answers of four models on three
open-source projects. All 84 planned campaigns gave the right verdict. The test met all 5 marks that we had fixed
before. In 294 extra campaigns so far, ARCI gave one wrong verdict, and no verdict in 22. This test is too small to show the 2.5%. What we
know about how often the rule decides near the margin, and after how many runs, comes mostly from
[replays](../../bench/random_cases/TABLES.md) of recorded and made-up answers.

The other rules run your whole suite in every round. This rule runs single tasks. One task, run once with
the old and once with the new version, is a **pair**. ARCI's output says "task", and the name of the rule
says "case". Both words mean the same: one test on your list.

**A small example.** Your suite has 100 tasks. One round of the standard rule runs all of them with both
versions. That is 200 runs of one task. With this rule, ARCI draws one task at random, for example number
37. Then a coin decides which version runs first, for example the new one. So ARCI runs task 37 with the
new version, and then with the old one. That is one pair, and it took two runs. Now ARCI looks whether the
evidence is enough for a verdict. If not, it draws the next task. The same task can come again.

Three things save runs:

- **ARCI looks after every pair,** and it stops as soon as the evidence is enough.
- **It draws some tasks more often than others.** A task that sometimes passes and sometimes fails can tell
  it more than one that always passes. ARCI corrects for this. If a task is drawn twice as often, each of
  its results counts half as much. So all tasks have the same weight in the verdict.
- **It uses earlier results of the old version as hints.** The first run gives one result for each task, and
  [you can add more](#give-it-older-results).

**What you get:** a wrong PASS and a wrong BLOCK each stay at 2.5% at most, if the conditions below hold.
The question, the verdicts and the exit codes are those of the standard rule. The chance that a task passes
may change from run to run, in any way. It may change with the time of day, in a bad minute of a service or
because a version runs second. The verdict is about the average loss during the campaign, over all tasks.

**What it needs from you:**

- **A command that can run one task alone.** ARCI puts the name of the task in an environment variable. With
  pytest [this works without a change](#try-the-random-cases-rule). For everything else, see [Let your
  command run one task](#let-your-command-run-one-task).
- **A question that is fixed before the first pair:** the tasks, the margin, the most pairs, how many run at
  the same time and the older results.
- **A draw that nobody picks.** See [One campaign, one draw](#one-campaign-one-draw).
- **Nothing that reacts to the draw.** Your command runs the task that ARCI names, with the version that
  ARCI names. Apart from that, it must not behave differently because of the draw.
- **Fresh answers, and every run counts.** Turn off caches that repeat old answers. Do not repeat, leave out
  or replace a run.
- **Pairs that do not influence each other when they run at the same time.** By default, ARCI runs one pair
  after the other.

ARCI cannot check these conditions.

### When single tasks help

Use this rule when all of these are true:

- **The runs cost you money or time,** and you want to know about the average over all tasks.
- **Each task can run alone,** and it then behaves as it does in your whole suite.
- **Your command starts quickly.** ARCI starts it twice for each pair. If it needs a minute to get ready,
  each pair takes two minutes more.

The number of pairs depends on your margin and on how often the results of a task change. It hardly depends
on the number of tasks. So the more tasks you have, the more this rule can save.

We played the rules many times with recorded answers of another project. It has 106 tasks, and the margin
was 3 points away from the real loss. Each rule had at most 40 runs of each task with each version, on
average over the tasks. The table shows how often the right verdict came. The cost is counted in runs of the
whole suite, so 106 runs of one task count as one:

| Rule | Right verdict | Cost on average |
|---|---:|---:|
| Standard | 75.4% | 42.5 |
| Case history | 98.9% | 37.1 |
| Random order | 96.6% | 43.9 |
| Random cases | 93.9% | 32.1 |

So the rule was right more often than the standard rule here, and it was the cheapest of all four. It is not
always so good. In a second project with 12 to 83 tasks, it was right about as often as the standard rule at
this distance (81.5% and 81.7%), and it cost as much. `case-history` was right more often in both projects.

These are replays, no live test. The answers came from runs of the whole suite, so they do not show what
changes if a task runs alone. [All tables](../../bench/random_cases/TABLES.md) have more margins, other suites
and outages.

Do not use it when one of these is true:

- **Each single task matters to you.** ARCI may never draw a task that broke, and a PASS can hide it. The
  output says how many tasks ARCI compared. Use the standard rule, for example with `--critical` for the
  tasks that must not break.
- **Your tasks need each other.** If a task needs another one to run before it, it fails alone with both
  versions. Then ARCI cannot see a loss there. And if tasks disturb each other in your real use, this
  campaign does not show it, because each one runs alone.
- **A service can fail that only one version uses,** for example because your change is a switch to another
  model. If the service of the old version is down, a real loss can get PASS. If the service of the new
  version is down, BLOCK can come although nothing else got worse.
- **You need `--against`, a pause, a launch ledger or the GitHub Action.** This rule does not work with them
  yet.

### Try the random-cases rule

This example has 40 tests in pytest. Make a new folder with two prompts:

```sh
mkdir -p tests/agent prompts
echo "Answer the customer. Look up the order first." > prompts/old.txt
echo "Answer the customer in one short sentence." > prompts/new.txt
```

Save this as `tests/agent/test_answers.py`. The new prompt breaks eight of the 40 tests, so the real loss
is 20 points. Six others fail now and then with both prompts:

```python
"""A stand-in for the tests of an agent. A real test would ask the agent here."""

import os
import random
from pathlib import Path

import pytest

PROMPT = Path(os.environ["AGENT_PROMPT"]).read_text()


def agent(case):
    if case <= 8 and "Look up the order" not in PROMPT:
        return "I do not know"  # the new prompt broke these eight
    if case > 34 and random.random() < 0.3:
        return "I do not know"  # these six fail now and then with both prompts
    return "It arrives on Monday"


@pytest.mark.parametrize("case", range(1, 41))
def test_order(case):
    assert "Monday" in agent(case)
```

The tests know nothing about ARCI, and the two commands are the same as with every other rule:

```sh
arci check-change \
  --baseline 'env AGENT_PROMPT=prompts/old.txt python -m pytest tests/agent --junitxml={out}' \
  --candidate 'env AGENT_PROMPT=prompts/new.txt python -m pytest tests/agent --junitxml={out}' \
  --rule random-cases --out-dir single-tasks
```

First ARCI checks both commands, runs all tasks once with the old version and prints the plan:

```text
Set-up check: no task ran when ARCI asked both commands for one that is unknown.
arci check-change plan: 40 tasks, at most 1000 pairs of single runs.
Random-cases rule (arci-change/11): margin 1/10, 10 points; 40 tasks; at most 1000 pairs; 1 pair at a time.
A pair is one task, run once with each version. ARCI draws the task at random, and a coin decides which version runs first.
If both versions always give the same results, PASS comes after about 43 pairs, so 86 runs of one task.
If nothing got worse, but tasks vary as the old results suggest, PASS usually comes after 38 to 71 pairs. This is a forecast, not a promise.
The old results are few, so they do not show how much each task varies. If many tasks sometimes pass and sometimes fail, it can take several times as long.
More results of the old version can shorten the campaign. If you have some, give them to --old-results.
If the new version fails every task, BLOCK comes after about 8 pairs.
If the real loss is close to the margin, all 1000 pairs may run, so 2000 runs of one task.
The campaign ends in ERROR if it has more than 10 errored pairs, or if the first pair or three pairs in a row are errored.
```

Then it runs the pairs. In one of our tries, the verdict came after pair 90:

```text
Pair 1 of at most 1000 is done after 0 min, with 0 errored pairs.
arci check-change verdict
VERDICT: BLOCK (exit 1)
This covers the 40 tasks you gave. Behaviour that no task tests is not covered.
BLOCK: on these 40 tasks the new version is worse than the old one by more than the allowed loss of 1/10, 10 points.
Mean loss exceeds the registered margin 1/10.
ARCI compared 38 of the 40 tasks at least once. It never compared the other 2.
Random-cases rule (arci-change/11): margin 1/10, 10 points; 40 tasks; at most 1000 pairs; 1 pair at a time.
Rule SHA-256: e385c04722a8983bd506ee926f35eed0f7b66cbff621bbea2033b6991c0932c9
Evaluated through pair 90 of at most 1000, with 0 errored pairs. PASS wealth 0.00556214, BLOCK wealth 41.5403. Each wealth measures the evidence for one verdict. It starts at 1, and a verdict needs 40.
Rough estimate: a loss of about 22 points. It gives each task the same weight, but it can easily be several points off.
Tasks that failed more often with the new version:
  tests.agent.test_answers::test_order[1]: the old version passed 5 of 5, the new version 0 of 5
  tests.agent.test_answers::test_order[6]: the old version passed 5 of 5, the new version 0 of 5
  ...
  tests.agent.test_answers::test_order[40]: the old version passed 3 of 3, the new version 2 of 3
ARCI draws some tasks more often than others, so these counts are not pass rates. Do not add them up.
```

Your numbers will differ. Each campaign has its own draw, and in this example some answers are random too.
This is one made-up agent. It shows how the command works, not how good the rule is.

How to read it:

- **`Pair 1 ... is done`** shows that the commands work. After that, a line comes about every five minutes.
  These lines say nothing about the results, [on purpose](#one-campaign-one-draw).
- **The wealth** is the score for one verdict. It starts at 1. A verdict comes when its wealth has reached
  40.
- **`ARCI compared 38 of the 40 tasks`** is normal, also with a verdict. In a large suite, most tasks may
  never be drawn. The verdict is about the average over all of them.
- **The rough estimate** of the loss has no error limit. Use it for a first impression.
- **The list of tasks** shows where to look first. Test 40 is on it by chance, because it fails now and then
  with both prompts. Do not work out pass rates from the list. ARCI draws a task more often when its
  results are uncertain.
- **`Always failed with both versions`** is a line that you may see too. It names tasks that the old version
  had passed before, but that failed in at least two pairs and never passed. Maybe such a task needs another
  one to run before it.

`arci change-report single-tasks` checks the whole campaign and prints the tables of all tasks that ARCI
drew. It plays every draw and every payment again from the result files. So it needs the complete folder,
with the files of all pairs. The folder also holds all output of your commands, so look at it before you
share it.

With this rule, ARCI does not print the [warning about exceptions](verdict.md#if-the-judge-can-break), the
one about [launches with far fewer passed tasks](#launches-in-which-far-fewer-tasks-passed) and the list of
[tasks that got worse on their own](#tasks-that-got-worse-on-their-own).

### Before the first pair

ARCI starts your commands three times before it draws anything:

1. **The set-up check.** ARCI asks both commands for a task that does not exist. So no task may run. If a
   command ignores the variable, it starts your whole suite here. ARCI stops it after 5 minutes, or after
   `--timeout-seconds` if that is less, and the campaign ends in ERROR. So this mistake can cost you the
   runs of a few minutes, but not a whole campaign.
2. **The first run.** The old version runs all tasks once. This gives the list of tasks and one old result
   for each. The results are hints and do not count for the verdict. The first run may take 24 times
   `--timeout-seconds`, because it has all tasks. With the default of 600 seconds, that is 4 hours. Each
   later run of one task may take `--timeout-seconds`.

The tasks of the campaign are those that passed or failed in the first run. ARCI leaves out a task without
such a result, for example a skipped test, and prints its name. If that is more than 1 in 10 tasks, or if no
task passed, the campaign ends in ERROR.

Both versions need the same tests. With ARCI's pytest plugin, which works by itself if your command runs
pytest directly, ARCI compares the two lists here. It stops if a test of the old version is missing in the new
one. A test that only the new version has is not part of the comparison. ARCI also stops if a test on the list
has no result in the first run. This happens if pytest ends at the first failures (`-x` or `--maxfail`, also
in `addopts`). Switch that off with `--maxfail=0`.

With CSV, with JSONL and with a [`conftest.py` of your own](#let-your-command-run-one-task), ARCI has no such
lists. Then a task that is missing in the new version shows only when it is drawn: the pair is
[lost](#lost-runs-and-pairs).

### Let your command run one task

**The rule for your command:** if the environment variable `ARCI_CHANGE_CASE` is set, run only the task with
exactly this name. If it is not set, run all tasks. In both cases, write the result file to `{out}`. The file
has the same form as always. For one task, it has one row.

The name is the one from your result file: the `task_id` in CSV and JSONL, and `classname::name` in a JUnit
file. ARCI gives it in a variable and not as a part of the command, because names can contain quotes, `$` and
other signs that a shell would read as commands.

Your command may leave other files next to the result file, but no links. It must not change or delete the
files of ARCI or of another run. ARCI checks this after each group of pairs.

**A Python script.** This is the example from above without pytest. Three lines pick the task:

```python
"""A stand-in for an evaluation with 40 cases. It writes one CSV row for each case that it runs."""

import csv
import os
import random
import sys

version, out = sys.argv[1:]
cases = [f"order {number}" for number in range(1, 41)]

wanted = os.environ.get("ARCI_CHANGE_CASE")  # not set in the first run
if wanted is not None:
    cases = [case for case in cases if case == wanted]

with open(out, "w", newline="") as file:
    writer = csv.writer(file)
    writer.writerow(["task_id", "outcome"])
    for case in cases:
        number = int(case.split()[1])
        passed = version == "old" or number > 8  # the change broke eight cases
        if number > 34:
            passed = random.random() < 0.7  # these six fail now and then
        writer.writerow([case, "pass" if passed else "fail"])
```

```sh
arci check-change \
  --baseline 'python agent.py old {out}' \
  --candidate 'python agent.py new {out}' \
  --format csv --rule random-cases --out-dir script
```

**A tool with an option for one task.** Say that your tool `my-eval` runs one task with `--case NAME`. The
part `${ARCI_CHANGE_CASE:+...}` adds the option only if the variable is set:

```sh
arci check-change \
  --baseline 'sh -c "my-eval --prompt old.txt ${ARCI_CHANGE_CASE:+--case \"$ARCI_CHANGE_CASE\"} --out \"{out}\""' \
  --candidate 'sh -c "my-eval --prompt new.txt ${ARCI_CHANGE_CASE:+--case \"$ARCI_CHANGE_CASE\"} --out \"{out}\""' \
  --format csv --rule random-cases --out-dir tool
```

Keep all the quotes. Names with spaces, quotes, `$` and backticks worked in our try. If this is hard to read,
put it in a script, `eval.sh`:

```sh
#!/bin/sh
set -eu
prompt=$1 out=$2
if [ -n "${ARCI_CHANGE_CASE:-}" ]; then
  my-eval --prompt "$prompt" --case "$ARCI_CHANGE_CASE" --out "$out"
else
  my-eval --prompt "$prompt" --out "$out"
fi
```

```sh
arci check-change \
  --baseline 'sh eval.sh old.txt {out}' \
  --candidate 'sh eval.sh new.txt {out}' \
  --format csv --rule random-cases --out-dir eval-script
```

With `set -u`, write `${ARCI_CHANGE_CASE:-}` in the test, as here. The variable is not set in the first run,
and `$ARCI_CHANGE_CASE` alone then ends the script with an error.

**pytest-xdist.** If your tests run with `-n auto`, pytest starts all its workers also for a single test. In
our try, that took 2.4 seconds instead of 0.02. Switch them off for single tasks with `-n0`:

```sh
arci check-change \
  --baseline 'sh -c "AGENT_PROMPT=prompts/old.txt python -m pytest tests/agent ${ARCI_CHANGE_CASE:+-n0} --junitxml=\"{out}\""' \
  --candidate 'sh -c "AGENT_PROMPT=prompts/new.txt python -m pytest tests/agent ${ARCI_CHANGE_CASE:+-n0} --junitxml=\"{out}\""' \
  --rule random-cases --out-dir xdist
```

**A command that sets `PYTHONPATH`.** With `--format junit`, pytest finds a small plugin of ARCI that picks
the test. ARCI passes its name in `PYTEST_PLUGINS` and its folder in `PYTHONPATH`. So put your own folder in
front, and keep what is there:

```sh
arci check-change \
  --baseline 'sh -c "AGENT_PROMPT=prompts/old.txt PYTHONPATH=\"src:$PYTHONPATH\" python -m pytest tests/agent --junitxml=\"{out}\""' \
  --candidate 'sh -c "AGENT_PROMPT=prompts/new.txt PYTHONPATH=\"src:$PYTHONPATH\" python -m pytest tests/agent --junitxml=\"{out}\""' \
  --rule random-cases --out-dir own-path
```

If a command replaces `PYTHONPATH`, or runs Python with `-I` or `-E`, the set-up check says that pytest did
not find the plugin.

**docker, tox and other programs that hide the environment.** `docker run`, `tox`, `ssh`, `sudo` and `env -i`
do not pass on the variables by themselves. If the name of the task does not arrive, the set-up check finds
it. We have not run the lines for docker and tox.

- **tox** needs the names in `tox.ini`:

  ```ini
  [testenv]
  pass_env =
      ARCI_CHANGE_*
      PYTEST_PLUGINS
      PYTHONPATH
  ```

- **docker** needs `-e ARCI_CHANGE_CASE`. Without a value after the name, docker passes on the variable only
  if it is set. This is a script `in-docker.sh`, and `--baseline 'sh in-docker.sh my-agent:old {out}'` gives
  it the name of the image and the path of the result file:

  ```sh
  #!/bin/sh
  exec docker run --rm --init -e ARCI_CHANGE_CASE --user "$(id -u):$(id -g)" \
    -v "$(dirname "$2"):/results" "$1" \
    python -m pytest tests/agent --junitxml="/results/$(basename "$2")"
  ```

  `exec` and `--init` let the container end when ARCI stops a run, after a time limit or after Ctrl-C. ARCI
  gives it 10 seconds for that. A second Ctrl-C ends this wait. Look with `docker ps` afterwards, because a
  container that does not listen goes on.

  ARCI's plugin is not in the container. So put the code that picks the test in a file `conftest.py`, in the
  folder where you start pytest. It does nothing without the variable, and it does not disturb ARCI's own
  plugin:

  ```python
  import os

  import pytest


  @pytest.hookimpl(trylast=True)
  def pytest_collection_modifyitems(config, items):
      """Run the one test that ARCI asks for. Without the variable, run all tests."""
      wanted = os.environ.pop("ARCI_CHANGE_CASE", None)
      if wanted is None:
          return
      chosen = [item for item in items if arci_name(item.nodeid) == wanted]
      if len(chosen) != 1:
          raise pytest.UsageError(f"{len(chosen)} tests are named {wanted}")
      config.hook.pytest_deselected(items=[item for item in items if item is not chosen[0]])
      items[:] = chosen


  def arci_name(nodeid):
      """tests/agent/test_a.py::TestB::test_c[1] is tests.agent.test_a.TestB::test_c[1] for ARCI."""
      path, bracket, parameters = nodeid.partition("[")
      *folders, name = path.replace("/", ".").split("::")
      folders[0] = folders[0].removesuffix(".py")
      return f"{'.'.join(folders)}::{name}{bracket}{parameters}"
  ```

  We tried this file with pytest in an environment without ARCI's variables. It does not know the option
  `--junitprefix` and names with control characters.

### Run pairs at the same time

By default, one pair runs after the other. `--pairs-at-once 4` runs four pairs at the same time, and up to 64
are possible. This example compares the old prompt with one that has another sentence, and it uses the
results of the campaign above:

```sh
{ cat prompts/old.txt; echo "Be friendly."; } > prompts/newer.txt
arci check-change \
  --baseline 'env AGENT_PROMPT=prompts/old.txt python -m pytest tests/agent --junitxml={out}' \
  --candidate 'env AGENT_PROMPT=prompts/newer.txt python -m pytest tests/agent --junitxml={out}' \
  --rule random-cases --pairs-at-once 4 \
  --old-results single-tasks/discovery/baseline.xml single-tasks/pairs/*/baseline.xml \
  --out-dir faster
```

- **The two runs of a pair never overlap.** A task that is drawn twice in a group does not run twice at the
  same time either. The second pair waits.
- **The first pair always runs alone,** so a wrong command shows before many runs have started.
- **ARCI looks at the evidence when the whole group is done.** So a few more pairs can run than with one at a
  time.
- **The pairs must not influence each other.** If they use up a rate limit together, or write to the same
  files, the 2.5% does not hold. ARCI gives each pair of a group a number from 0 on, in the variable
  `ARCI_CHANGE_SLOT`. Use it for a port, a database or a folder of its own. If two runs write their results
  to one file, ARCI often sees it and ends the campaign in ERROR, but not always.

### Give it older results

`--old-results FILE ...` takes earlier results of the **old** version, in the same format as `--format`. The
command above uses those of the campaign before it. Results of nightly runs, or the files
`round-*/baseline.xml` of a campaign with another rule, fit as well.

These results help ARCI to choose the tasks. They do not count for the verdict, so they can be wrong or out
of date without any harm to the 2.5%. Wrong hints cost pairs. More than ten results for one task do not help
more than ten. ARCI ignores tasks that are not in your suite, and rows with an error. It leaves out a file
that it cannot read, such as the rest of a lost run, and names it. It keeps a copy of the others in the folder
of the campaign.

Older results help most with a short list of tasks and a small margin. Take 5 tasks that always pass with both
versions, and `--margin 1/50`. If ARCI knows nothing but the first run, PASS comes after 625 pairs. With two
more results for each task, it comes after 267.

In the command above, nothing got worse with the new prompt. In our try, PASS came after 45 pairs:

```text
Old results: 130 results from 91 files used.
...
VERDICT: PASS (exit 0)
This covers the 40 tasks you gave. Behaviour that no task tests is not covered.
PASS: on these 40 tasks the new version is not worse than the old one by more than the allowed loss of 1/10, 10 points. It does not say the new version is better.
Mean loss is below the registered margin 1/10.
ARCI compared 28 of the 40 tasks at least once. It never compared the other 12. This verdict is about the average over all tasks, and one broken task can hide behind it. If each single task matters to you, use the standard rule.
```

### Choose `--max-pairs`

`--max-pairs K` is the most pairs that may run, from 1 to 20,000. The default is 100 divided by the margin,
but at least 500 and at most 20,000. With the default margin of 1/10 that is 1,000, and with 1/20 it is
2,000. Take the most that you would really pay for: `K` pairs are `2 K` runs of one task, and the first run
of the whole suite comes on top. A verdict often comes much earlier. If the real loss is close to the margin,
all pairs may run, and there may be no verdict.

Look at the plan with `--plan-only` first. It runs the set-up check and the first run, but no pair. The
number of pairs that it names is a forecast from the old results. ARCI makes up 12 campaigns in which nothing
got worse. If two or more of them end without a PASS, the plan says that the pairs are probably too few. If
you have only one old result for each task, the forecast is often too low. If the campaign would be very long, the plan has no forecast. A small
margin needs many more pairs. With half the margin, it is up to about four times as many.

ARCI refuses a plan with so few pairs that PASS cannot come even if both versions always agree. This check
needs your list of tasks, so it comes after the first run.

`--max-minutes M` ends the campaign without a verdict when the time is over. ARCI looks at the clock before
each group of pairs, and a group that has started runs to its end. Such a campaign cannot go on later.

### Lost runs and pairs

With the other rules, one failed launch ends the campaign. Here there can be hundreds of launches, so ARCI
goes on. A run is lost if

- the command ends with another exit code than 0 or 1, or a signal ends it,
- it takes longer than `--timeout-seconds`,
- there is no result file, or ARCI cannot read it,
- the file has no row for the task, or its result is an error, as for a skipped test in pytest.

If one of its two runs is lost, the pair is lost. ARCI's output calls it an errored pair. It counts as the worst result for both verdicts, so it never
helps one of them. Nothing is repeated. The campaign ends in ERROR

- if the first pair is lost, because then the command is probably wrong,
- if three pairs in a row are lost,
- if more than 1% of `--max-pairs` are lost, rounded up. With 1,000 pairs, the 11th lost pair ends it.

The output names every lost run and the reason, as here in one of our tries. The folder `pairs/00005/` has
the output of the fifth pair:

```text
Launch record (discovery excluded from scoring):
  pairs/00005/candidate: exit 7
  pairs/00009/candidate: exit 7
```

**A test that can hang** needs a time limit of its own that makes it fail. An answer that never comes is a
failure of your agent. If ARCI's limit ends the run, the pair is lost, and the verdict does not learn which
version hung.

Some faults end the campaign at once: a command that runs another task than ARCI asked for, and a JUnit file
that is a copy of an earlier one.

### If a service fails during the campaign

If a service is down and your tests write that as fails, both versions fail alike. That looks like two
versions that never differ, and so it speaks for PASS. The 2.5% does not cover this, because the loss during
such a time really is 0. But that is not what you want to know.

So ARCI looks for outages. If both versions fail in many pairs, also tasks that had passed before, a PASS has
to wait. If it goes on, the campaign ends in ERROR. We tried this with an agent that failed every task from
pair 9 on. The campaign stopped after pair 16:

```text
arci check-change verdict
VERDICT: ERROR (exit 3)
ERROR: the campaign could not be completed, so there is no verdict.
8 of the last 8 pairs failed with both versions, also tasks that had passed before. A service that both versions use may be down, or both versions really fail these tasks. An outage would look like two versions that never differ, so the campaign stopped.
```

This check can only take a verdict away. It cannot see every outage:

- **If about half of the right answers still come,** ARCI often sees nothing.
- **If only one run of each pair fails,** ARCI does not see it. The campaign then finds about half of a real
  loss. So a loss of up to twice the margin can get PASS if this happens in most pairs.
- **If only one version uses the service,** ARCI does not see it either. A PASS can then hide a loss of any
  size, or a BLOCK can come although nothing else got worse.

[The tables](../../bench/random_cases/TABLES.md) show how often it finds an outage in made-up suites. What to
do:

1. **Let your tests report an outage as an error, not as a fail.** [Here is
   how](verdict.md#if-the-judge-can-break). Then each such pair is lost, and three in a row end the campaign.
2. **Start one new campaign when the service works again.** Do not repeat campaigns until one passes.

### One campaign, one draw

`rule.yaml` has a line `draw_seed` with 64 random letters and digits. ARCI draws it anew for each campaign,
after the first run and before the first pair. It decides which task comes next and which version runs first.

- **You cannot set it,** because a draw that somebody picks is no draw. Do not edit it either.
- **Do not stop a campaign and start again because you do not like how it goes.** The 2.5% is a chance over
  the draws of one campaign that runs to its end. If you start again at each bad moment, you pick the draw.
  That is why the lines about the progress do not say who is ahead.
- **A look at the plan does no harm.** A run with `--plan-only` and the real run after it have different
  seeds. The forecast in the plan does not use the seed.
- **Each new campaign has its own chance of a wrong verdict,** and these add up. With `n` campaigns for one
  change, a wrong PASS in at least one of them has a chance of at most `n` times 2.5%.
- **After INCONCLUSIVE,** you can start one new campaign with a larger `--max-pairs` and give it the results
  of the old version [as hints](#give-it-older-results). Do not repeat it until it passes.

`arci verdict` does not take a rule file of this rule, because it cannot judge saved results with it. Use
`arci change-report` to check a campaign.

### Options of the random-cases rule

- `--margin R` is the allowed mean loss. The default is `1/10`, so 10 points.
- `--max-pairs K`, `--pairs-at-once N` and `--old-results FILE ...` belong to this rule. ARCI refuses them
  with every other rule.
- `--format` can be `junit`, `csv` or `jsonl`. In CSV and JSONL, an optional `round` field must hold the
  number in `ARCI_CHANGE_ROUND`. That is the number of the pair, and 0 in the first run.
- `--plan-only`, `--provenance`, `--max-minutes`, `--judge-check`, `--timeout-seconds` and `--out-dir` work as
  usual.
- ARCI refuses `--max-rounds`, `--max-launches`, `--max-cost-usd`, `--pause-after`, `--against`, `--floor`,
  `--critical`, `--critical-margin`, `--cluster round`, `--block-above`, `--pass-below`, `--example`,
  `--same`, `--ledger` and `--campaign-id` with this rule. The message names every one that you gave. Nothing
  is started, and the exit code is 3.
- Instead of `--against`, prepare [two checkouts](#two-checkouts).
- ARCI also refuses more than 5,000 tasks, and a task name of more than 4,096 bytes. These checks come after
  the first run.
- The GitHub Action has no input for this rule yet. In a workflow, run the command in a step of its own.

`arci plan change` cannot project this rule, and it refuses a campaign of this rule after `--pilot`. See the
[statistical contract](../STATISTICS_RANDOM_CASES.md) and [design record
0054](../design/0054-random-cases-rule.md).

## Run the gate in GitHub Actions

After checking out the trusted repository and setting up Python, a workflow testing this
Action from the same checkout can run the bundled 20-task suite:

```yaml
- uses: ./
  with:
    mode: check-change
    format: jsonl
    baseline: python -m arci.examples.change_fixture old {out}
    candidate: python -m arci.examples.change_fixture new {out}
    out-dir: arci-change
    redact-task-ids: 'true'
```

The fixture gives BLOCK in round 1. Using `old` for both commands gives PASS in round 4.
Replace these templates with your own suite to gate a change. Templates execute with the
job's permissions. Review them and their dependencies as you would any other workflow step.

The Action writes the verified Markdown to the job summary. Its `verdict`, `exit-code`
and `report` outputs give the result, the campaign status and the local Markdown path.
BLOCK and ERROR fail the check. INCONCLUSIVE also fails unless `allow-inconclusive`
is `true`. Set `pr-comment: 'true'` with `pull-requests: write` to update a sticky comment.
Use `comment-id` to distinguish independent checks in one job.

By default only the report is published. Set `upload-evidence: 'true'` to retain the
campaign as an artifact. Evidence includes the command templates and scored snapshots
(which can contain full JUnit XML). Adding `include-launch-output: 'true'` also uploads
raw exports, stdout and stderr. These files can expose credentials, prompts, model text
and home paths. Task redaction applies only to the report.

### Forks and secrets

Use a secretless job for fork pull requests, with fixtures or a free local suite.
GitHub withholds secrets from fork `pull_request` jobs even when a maintainer adds a label.
Run paid suites on trusted revisions, such as a default-branch push, a merge queue with a
trusted revision, or a maintainer's `workflow_dispatch` on a reviewed commit. Never check
out a fork's code in a job with credentials, including under `pull_request_target`.

## Round admission and spend

The version-2 budget inputs apply before each evaluated round. Discovery counts as one
launch. With `max-launches: '9'`, at most four evaluated rounds fit. `max-minutes` measures
monotonic elapsed time from the start of discovery. An admitted round finishes even if it
runs past the time cap. `max-cost-usd` is available for `claude-plugin-eval` results.
Admission requires room for twice the most expensive launch observed so far, in addition
to actual spend. A more expensive final round can take spend above the cap. Each launch
uses the top-level `costUsd` or, when absent, the sum of the runs' `costUsd`. Missing or
invalid cost with a money cap gives ERROR. ARCI does not add `judgeCostUsd` separately.

A crossing stands at the round that produced it. Exhausting a budget without a crossing
gives INCONCLUSIVE, including when discovery used too much budget to admit round 1.
The CLI spellings are `--max-launches`, `--max-minutes` and `--max-cost-usd`. On the command line,
`--pause-after N` sets the launch budget to N rounds, and a campaign that a budget stopped after
at least one evaluated round [can go on](#pause-and-continue-a-campaign).

## Verify and share a report

```sh
arci change-report prompt-comparison --markdown review.md --json review.json --redact-task-ids
```

With no output paths, the command prints Markdown. Choose destinations outside the
campaign. The report returns the verdict's exit code (0, 1 or 2), or 3 when verification
fails. Version 1 verifies the registered rule and replays the sealed decisions against
local scored snapshots. Its launch output and file sizes are outside that check and it
has no provenance. Version 2 also verifies the manifest. Its entry for `verdict.txt`
covers every byte up to the final digest line. That line contains the digest of the manifest
itself. Evidence files must be present. Launch output may be omitted from an artifact and
is checked when present. The [random-cases rule](#random-cases-rule) is different: its report needs the
result files of all pairs.

### What the report verifies and publishes

For a finished 3.0.0 campaign, `change-report` checks the rule digest, the chain of sealed
decisions and the snapshot hashes those decisions name. For either campaign format it replays
the scored snapshots and checks that the verdict, stopping round and evidence scores agree
with the sealed decisions. A round-1 BLOCK is reportable. So is a version-2 INCONCLUSIVE
that stopped on budget before the cap. An unfinished campaign or a verification mismatch
returns exit 3.

For a 3.5.0 campaign using the version-2 format, the manifest also binds the byte size and
SHA-256 of each evidence file, including provenance. Any retained launch output must match
its recorded size and digest too. A 3.5.0 run using the original options gets the same
verification as a 3.0.0 campaign.

The Markdown and JSON reports use an allowlist. They show the verdict and exit code, rule
settings and thresholds, counts, rates, round numbers, evidence scores, budget figures and
task IDs. Shared provenance fields are the ARCI version, Python implementation and version,
operating system, release and machine, and, on GitHub Actions, `GITHUB_REPOSITORY`,
`GITHUB_SHA`, `GITHUB_RUN_ID` and `GITHUB_RUN_ATTEMPT`. With `--against` the report also has the ids
of the two commits and the number of files with changes that are not committed. Use
`--redact-task-ids` to replace names with labels such as `task-001`. Command templates, file paths, stdout, stderr,
exported prompts and model text stay out of the report.
