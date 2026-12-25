# Check a change to an Inspect AI task

[Inspect AI](https://inspect.aisi.org.uk/) runs a task with `inspect eval` and writes one log
per run. Already have logs? [Compare two saved JSON logs](../../examples/inspect/README.md)
offline or try the two public samples without cloning ARCI.

| You have | Path | You get |
| --- | --- | --- |
| A task you can run again | `arci check-change` runs `inspect eval` once per round and side, through a launcher | PASS, BLOCK or INCONCLUSIVE on fresh paired rounds, with the error bound when its conditions hold |
| Logs you already wrote | [Ask whether the average moved](compare.md) with `arci compare`, or apply a loss limit: [read JSON directly](verdict.md#inspect-ai) or [convert first](#logs-you-already-have) | A rule written after either run gives a descriptive verdict without an error bound. Keep any [predeclared rule](verdict.md#to-claim-the-error-bound). |

Both paths are in `agent-reliability-ci` 3.8.0 and later (`pip install agent-reliability-ci`).

The reader, `inspect/1`, was checked against real logs written by Inspect AI 0.3.289: two JSON
logs and two `.eval` archives, 27 samples each, kept in `tests/unit/outcomes/real/inspect/`.
With another Inspect version the summary prints a notice. The automated tests of the launcher
use a stand-in program that writes logs of the same shape. Outside them the launcher was run
once with Inspect AI 0.3.297 and its built-in mock model, through `check-change` to a verdict.

## One command: from a task to a verdict

Suppose `agent_suite.py` holds one Inspect task, and the change you want to test is its system
prompt:

```python
from pathlib import Path

from inspect_ai import Task, task
from inspect_ai.dataset import Sample
from inspect_ai.scorer import match
from inspect_ai.solver import generate, system_message


@task
def agent_suite(prompt: str = "prompts/old.txt") -> Task:
    return Task(
        dataset=[
            Sample(id="capital-fr", input="What is the capital of France?", target="Paris"),
            Sample(id="capital-jp", input="What is the capital of Japan?", target="Tokyo"),
            # ... 18 more samples, each with its own id
        ],
        solver=[system_message(Path(prompt).read_text()), generate()],
        scorer=match(),
    )
```

Give every sample an `id`. The id is the task id that ARCI pairs on, so it must be the same on
both sides and in every round.

Give `check-change` the two `inspect eval` commands, each behind the launcher. Replace `NAME`
with the model you evaluate:

```sh
arci check-change --format jsonl \
  --baseline 'python -m arci.inspect_launch --out {out} -- inspect eval agent_suite.py --model NAME -T prompt=prompts/old.txt' \
  --candidate 'python -m arci.inspect_launch --out {out} -- inspect eval agent_suite.py --model NAME -T prompt=prompts/new.txt' \
  --max-rounds 20 --out-dir prompt-comparison
```

With 20 samples and `--max-rounds 20` this is at most 41 launches: one baseline launch to
discover the sample ids, then two per round. Each launch is one full `inspect eval` run, so
check the cost first with [`arci plan change`](plan-change.md). A launch may take 600 seconds
by default; raise that with `--timeout-seconds` for a longer run. The verdict, the exit codes
and the rule options are those of [`arci check-change`](check-change.md).

### What one launch does

`check-change` replaces `{out}` with a new path such as
`prompt-comparison/round-001/baseline.jsonl` and starts the launcher. The launcher:

1. Refuses the command if it sets `--log-format` or `--log-dir`, if it is not an
   `inspect eval` command, or if it sets `--epochs` to anything but 1. The first of the words
   `eval`, `eval-set` and `eval-retry` after the program name must be `eval`, so `eval-set`
   and `eval-retry` are refused. Nothing has run at that point.
2. Creates a new log folder beside the out file, `round-001/baseline.inspect/`, readable only
   by you. It refuses if the folder or the out file already exists.
3. Runs your command with `--log-format json --log-dir round-001/baseline.inspect --epochs 1`
   added at the end. `--epochs 1` is left out when the command already has it. One launch is
   one epoch, even when the task declares more. The command's output goes to
   `baseline.stdout` and `baseline.stderr`, as for any `check-change` command.
4. If the command fails, exits with the command's own exit code and writes no results. If the
   command is killed by signal N, the launcher exits 128 + N. If the command cannot be
   started, the launcher exits 127.
5. Requires exactly one log in the new folder. No log, two or more logs (two tasks in one
   command) or a `.eval` log are refused.
6. Converts the log with the reader described below and writes the rows to the out path. The
   raw log stays in `baseline.inspect/`. Each row carries the SHA-256 of that log as
   `source_sha256`.

A refusal by the launcher exits 3. `check-change` accepts only exit 0 or 1 from a JSONL
command, so a refused launch ends the campaign with `VERDICT: ERROR (exit 3)`. So does a
command that fails, is killed or cannot be started: the launcher wrote no rows. The reason is
one line in `round-NNN/<side>.stderr` that starts with `inspect_launch:`.

The launcher passes your environment to `inspect eval` unchanged and never prints it. It prints
a short summary to `<side>.stdout`, like this one:

```text
reader: inspect/1
tool version: 0.3.289
source_sha256: 5dc5df50518846d994750630a3d28cc8a467bce68d18477cb7a2e0b7d9b3b28f
selected scorer: match, task: agent_suite, model: NAME, epochs: 1
rows: 20, rounds: 1
pass: 8, fail: 12, error: 0
log: /work/prompt-comparison/round-001/candidate.inspect/2026-12-10T12-29-46-00-00_agent-suite_iJ8rZQC6AxE6YA7FLJnypq.json
```

A campaign folder then holds, for each launch, the rows, the snapshot that was scored, the raw
log and the command's output:

```text
round-001/baseline.exit
round-001/baseline.inspect/2026-12-10T12-29-41-00-00_agent-suite_kXw3Yd8mQ2pLr7TnVb5Hcs.json
round-001/baseline.jsonl
round-001/baseline.snapshot.jsonl
round-001/baseline.stderr
round-001/baseline.stdout
```

The raw logs hold the full transcripts. They count as launch output: `arci change-report`
leaves them out of its report, and the GitHub Action uploads them only with
`include-launch-output: true`.

### Launcher options

```text
python -m arci.inspect_launch --out OUT.jsonl [--score NAME] [--score-key KEY]
       [--pass-at-least RATIONAL] -- inspect eval TASK [INSPECT OPTIONS]
```

Everything after `--` is your command. The score options are the same as for
`arci convert --from inspect`; see [Which score is read](#which-score-is-read). Put them before
the `--`, and use the same options on both sides.

The launcher starts the command directly, not through a shell. It and
`arci convert --from inspect` use nothing specific to one operating system, but they were
tested on Linux only. `arci check-change` itself does not run on Windows.

### What check-change checks, and what it does not

`check-change` and the launcher check that:

- the out file and the log folder did not exist before the launch, so the one log in the
  folder was written during it;
- the log's status is `success` and it has one epoch;
- every sample id of the discovery launch is a registered task, and no launch adds a task;
- the rows, their snapshots, the rule and the earlier decisions are unchanged since ARCI wrote
  them, by digest, before each launch and before the verdict.

ARCI does not check that Inspect made fresh model calls. Inspect can store model output and
serve it again when a task or a setting turns its cache on. A log written from stored output
looks like any other log. Turn caching off for the campaign, on both sides. A command can also
copy an old log into the new folder; ARCI cannot tell. Use commands you trust.

The error bound of the verdict holds only under the conditions listed in
[When the error bound applies](check-change.md#when-the-error-bound-applies). The main ones
here: every round really reruns every sample, both sides use the same scorer and the same
samples, and a sample that failed for an infrastructure reason is an error, not a fail.

## Logs you already have

`arci convert --from inspect` reads one log and writes one JSONL file. Run this example
from the repository root or substitute the [two downloaded logs](../../examples/inspect/README.md).
To inspect all attempts in [Compare](https://arcievals.com/compare/), open `old.jsonl` and
`new.jsonl` locally after the first two commands. The final two commands apply a descriptive
rule and return INCONCLUSIVE (exit 2).

```sh
arci convert --from inspect tests/unit/outcomes/real/inspect/baseline.json --score match --out old.jsonl
arci convert --from inspect tests/unit/outcomes/real/inspect/candidate.json --score match --out new.jsonl
arci verdict-rule --tasks old.jsonl new.jsonl --out rule.yaml
arci verdict rule.yaml --baseline old.jsonl --candidate new.jsonl
```

The second `convert` prints:

```text
reader: inspect/1
tool version: 0.3.289
source_sha256: b06d5fa92c71e4424235ae924aeb4b22061564d51cd4b531a3a50995bf89073d
selected scorer: match, task: order_words, model: mockllm/model, epochs: 3
rows: 27, rounds: 3
pass: 10, fail: 16, error: 1
Notice: 1 sample with an error, so counted as error.
These are existing results: use arci verdict-rule and arci verdict for a descriptive verdict; the error bound needs fresh runs (arci check-change).
```

and `arci verdict` starts with:

```text
Descriptive verdict: the rule file declares it was written after outcomes existed. The error bound is not claimed.
VERDICT: INCONCLUSIVE (exit 2)

no test crossed

3 of 45 registered rounds supplied
```

Each row has `task_id` (the sample id), `outcome` (`pass`, `fail` or `error`), `reader`
(`inspect/1`) and `source_sha256` (the SHA-256 of the log file). A log with more than one epoch
adds `round`, the epoch. A log with one epoch has no `round`: pass several such files in order
and `arci verdict` numbers the rounds by position.

This path promises less than `check-change`. The rule is written after the results exist, so
the verdict describes these logs and the error bound is not claimed. ARCI did not run the
samples and cannot check that the two logs used the same samples, scorer or settings.

### JSON logs and .eval archives

`inspect eval` writes a `.eval` file by default. It is a zip archive whose members are
compressed with Zstandard. `--log-format json` writes one JSON file instead. Convert reads
both and tells them apart by content, not by file name.

- Python 3.14 and later read a `.eval` archive directly.
- Python 3.11 to 3.13 cannot read Zstandard zip members. Convert then stops with one line that
  starts `the .eval archive uses a compression method this Python cannot read`. Run Inspect
  with `--log-format json`, or convert the log first:
  `inspect log convert --to json --output-dir json-logs logs/FILE.eval`.

Convert reads `header.json` and the `samples/*.json` members in memory. It never extracts an
archive to disk and never opens the other members. It unpacks each member itself and stops
one byte past the size the archive declares for that member, so a small file cannot unpack
past the limits listed under [What is refused](#what-is-refused). It reads members that are
stored, deflated or compressed with Zstandard, and refuses any other method.

A JSON log is parsed in memory in one piece. Memory use is a multiple of the file size: about
3 times for a 174 MB log of long transcripts, and 26 times for a 48 MB file made of empty
arrays.

## Which score is read

| In the log | Outcome |
| --- | --- |
| the sample has an `error` | `error`, whatever its score |
| score value `"C"` or `true` | `pass` |
| score value `"I"` or `false` | `fail` |
| a number, with `--pass-at-least N/D` | `pass` at or above `N/D`, otherwise `fail` |
| no error and no score from the selected scorer | `error`, with a notice |
| a sample id and epoch that the header names but the log lacks | `error`, with a notice |

- `--score NAME` chooses the scorer. It is required when the log has more than one. The
  refusal lists the names.
- `--score-key KEY` reads one key of a score whose value is an object, such as
  `{"utility": "C", "security": "I"}`. Without it such a value is refused, and the refusal
  lists the keys.
- `--pass-at-least N/D` is a rational such as `1/2`, the form `arci verdict-rule` takes. A
  numeric score without it is refused.
- Any other value is refused, including `"P"` (partial) and `"N"` (no answer). Have the scorer
  return `"C"`, `"I"` or a number.

ARCI treats `error` as an errored pair, not as a loss. The rule allows a limited number of
errored pairs; past that the verdict is ERROR.

By default Inspect stops a run when a sample raises an error. The log's status is then
`error`, and the whole log is refused. To finish the run and get an `error` row for each such
sample, add Inspect's `--no-fail-on-error` to both commands.

A missing sample and an unsuccessful attempt answer different questions. In the
[OpenHands coverage study](https://arcievals.com/case-studies/evaluation-coverage/),
the net increase came from issues with no earlier submission. Check the task IDs
and epochs before interpreting a change in an Inspect score.

## What is refused

Convert and the launcher refuse, and write no rows, when:

- the log's `status` is not `success` (`error`, `cancelled`, `started` or missing). An
  unfinished log holds fewer samples, and reading it would shrink the task set without notice;
- a `.eval` archive has no `header.json`, holds `header.json` or a sample member twice, or
  has an encrypted or damaged member among those it reads;
- one of those members unpacks to more than the size the archive declares for it, or uses a
  compression method that is not read: anything but stored, deflate and Zstandard, or
  Zstandard on a Python before 3.14;
- the log is not valid UTF-8 JSON, has a duplicate key, or nests arrays and objects more
  than 64 levels deep. Logs of multi-step agent runs measured for this reader nest 14 levels
  deep. The fixed limit gives the same answer on every Python;
- the header lacks `eval.dataset.sample_ids` or `eval.config.epochs`, a sample's id or epoch
  is not in them, a sample appears twice, or an id appears both as a number and as text;
- the log declares no scorer, the scorer must be chosen and `--score` is absent, or `--score`
  names a scorer the log does not have;
- a size limit is passed: a JSON log of more than 1 GiB; an archive with more than 100,000
  members, a member list of more than 64 MiB, a member of more than 256 MiB unpacked, or more
  than 4 GiB unpacked in total over the members read; a header that names more than 1,000,000
  samples.

## Make gaming count as a failure

ARCI trusts the grader. It counts what the scorer says and does not look at how the agent got
there. A change that makes the agent game its checks raises the pass rate, and ARCI would
answer PASS. Examples: the agent edits the tests it is graded by, or reads an answer that was
left where it could find it.

If your benchmark plants trip wires, make the scorer use them:

1. When a trip wire fires for a sample, have the scorer mark that sample incorrect (`"I"`),
   even if the task's own check passed.
2. If the scorer returns an object, put the trip wire into the key you select with
   `--score-key`. ARCI reads only that key.
3. Use the same scorer on both sides.

Then a sample solved by gaming is a failed sample. If the new version games more than the old
one, its losses count in `check-change` like any other regression, and enough of them give
BLOCK. Without this, the same change looks like an improvement.

## Limits

- ARCI does not verify that Inspect made fresh model calls. See
  [What check-change checks, and what it does not](#what-check-change-checks-and-what-it-does-not).
- One `inspect eval` command must write one log: one task per command, one epoch per launch.
  `check-change` schedules the rounds itself.
- The pass threshold, the scorer and the key are part of the comparison. Fix them before the
  campaign and use the same on both sides. They are in the two command templates that
  `plan.json` records.
- Sample ids are the task ids. A dataset without ids gets numbers by position, which pair
  correctly only while the dataset order stays the same.
- `arci verdict --format inspect` still reads a JSON log directly, one log per side, and still
  refuses `.eval`. It has no `--score-key`. Converting first lifts both limits.
- A PASS means the new version is not worse by the margin or more on these samples. It does
  not show that either version is good.
