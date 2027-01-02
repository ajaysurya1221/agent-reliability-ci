# The programs of the live test

These are the programs that ran [the live test](../README.md), as we wrote them. [setup.sha256](../setup.sha256)
went to the public repository before the first campaign of each half, and it has the checksum of every file
that the runs used. One of them changed later: `drive_openai.py`. A line that ends with `/` stands for a folder. For
`deepagents/plugin`, `deepagents/fake` and `mapbox/fake`, take the `.txt` off the names, and
`sha256sum * | sha256sum` in the folder gives the same checksum.

| Here | What it does |
|---|---|
| `drive.py.txt`, `drive_openai.py.txt` | the runners of the two halves: they start the jobs in the fixed order, keep the log and stay below the limit of money |
| `drive_openai-until-16-37.py.txt` | the second runner as it was until 16:37 UTC on 1 January 2027. [The plan](../PLAN.md#added-later-two-programs-changed) says what changed and why |
| `keep_openai.py.txt` | starts the second runner again after a stop, if every run that failed since the last start lost the one task that OpenAI often blocks and no other |
| `snapshot.py.txt` | copies the jobs of a half that have ended. It leaves out the start line of each job that still runs. The first published record, of 2 January 2027, 08:15 UTC, came from this copy, because the repeats of the second half still ran. The final record comes from the finished half |
| `once.sh` | step 0: all tasks of one version, once |
| `apify/` | Apify MCP server: a small loop that sends the project's first request and uses its grading function |
| `deepagents/` | Deep Agents: runs the project's own pytest evals, and turns a failed call of the model into an error |
| `mapbox/` | Mapbox MCP server: starts the project's own eval for one question, and writes its result for ARCI |

In each of the three folders, `campaign.sh` has the whole `arci check-change` command, `cases*.txt` the tasks, and
`patches/` or `make_*.mjs` the versions that we made worse. The fake servers answer on 127.0.0.1. With them, we
tried everything before the first real call.

## What is different from the files that ran

- **The name of a folder.** In eight files, the folder of our machine is now `/live`. So these eight do not have the
  checksum of the list any more: `drive.py`, both versions of `drive_openai.py`, `once.sh`, `apify/campaign.sh`,
  `deepagents/campaign.sh`, `deepagents/one.sh` and `mapbox/campaign.sh`. Nobody outside can check that nothing
  else changed in them.
- **Names.** Each Python file has `.txt` at the end of its name, because this repository checks the style of every
  `.py` file, and these must stay as they were. Take the `.txt` off to run one.
- **`keep_openai.py`** is not in the list. We wrote it when both halves were running, and
  [the plan](../PLAN.md#added-later-one-task-that-openai-often-blocks) says why. This is its version since 2 January at
  00:51 UTC.

## What is missing

- **The code of the three projects**, their tool texts, and what our programs build from them. The plan has
  [the commits](../PLAN.md#what-is-compared). These programs build the files again:
  `setup.sh` for Deep Agents, `setup.sh` and `tools/make-variants.py` for Mapbox, and `capture.sh`,
  `record_tools.mjs`, `make_*.mjs` and `build_lib.sh` for Apify.
- **Two things that they need:** `env-build/locked.txt` for Deep Agents, and its `setup.sh` has the command that
  writes it. And the public answers of api.apify.com that we had saved. `record_tools.mjs` with `record` asks for
  them again, but they can be different today.
- **`paid.py`**, which reads a key from a private file and starts a command with it. It names that private file.
  `env ANTHROPIC_API_KEY=... COMMAND` does the same.
- **The notes of each setup.** What they say about the tasks and the differences from the projects' own runs is in the
  plan.
- **The answers of the models.** They are large, and they hold texts of the three projects. [The record](../result)
  has the result of each run.
