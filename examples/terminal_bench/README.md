# Two Terminal-Bench runs with the same score

Two Terminal-Bench 2.0 leaderboard submissions of the same agent, ForgeCode, one with Claude Opus
4.6 and one with GPT-5.4. Each is one harbor job of 89 tasks with 5 trials per task, and each
solved 364 of its 445 trials.

Equal scores do not mean equal behaviour: a task one run solves, the other can fail, and the
totals can still come out level. ARCI pairs the two runs task by task and trial by trial, and
says whether the new run (GPT-5.4) is worse than the old one (Opus 4.6) by the margin or more:
the loss in pass rate you accept, 1/10 (ten points) by default.

| File | What it is |
|---|---|
| [`forge-opus-4.6.jsonl`](forge-opus-4.6.jsonl) | the old run, one row per trial: `task_id`, `round`, `outcome` |
| [`forge-gpt-5.4.jsonl`](forge-gpt-5.4.jsonl) | the new run, in the same form |
| [`rule.yaml`](rule.yaml) | the rule: the 89 task ids, margin 1/10, at most 5 rounds, at most 5 errored pairs |

## Run it

The three files are in this repository and not in the PyPI package, so clone it first. Any
release from 3.6.0 reads these files.

```sh
git clone https://github.com/ajaysurya1221/agent-reliability-ci
cd agent-reliability-ci
pip install .
cd examples/terminal_bench
arci verdict rule.yaml --baseline forge-opus-4.6.jsonl --candidate forge-gpt-5.4.jsonl
```

It exits 0 and prints, in full:

```text
Descriptive verdict: the rule file declares it was written after outcomes existed. The error bound is not claimed.
VERDICT: PASS (exit 0)

PASS threshold crossed

5 of 5 registered rounds supplied

3 rounds after the stopping round were excluded from inference

Rule SHA-256: 59b311f63eebcbeb5829e4a7dd8ac602b5bdc7c089e69bb113280aef88dcb720

| Round | Pairs | Minus | Zero | Plus | Errored | PASS wealth | BLOCK wealth | PASS crossed | BLOCK crossed | Verdict |
| 1 | 89 | 6 | 78 | 5 | 0 | 8.61422e+00 | 6.35657e-02 | False | False | INCONCLUSIVE |
| 2 | 178 | 11 | 157 | 10 | 0 | 1.62201e+02 | 5.91786e-03 | True | False | PASS |

errored pairs through round 2: 0

Tasks where the candidate did worse or a pair errored, through round 2
| Task | Pairs | Baseline successes | Candidate successes | Minus | Zero | Plus | Errored |
| regex-chess | 2 | 2 | 0 | 2 | 0 | 0 | 0 |
| break-filter-js-from-html | 2 | 2 | 1 | 1 | 1 | 0 | 0 |
| dna-insert | 2 | 1 | 0 | 1 | 1 | 0 | 0 |
| gcode-to-text | 2 | 2 | 1 | 1 | 1 | 0 | 0 |
| install-windows-3.11 | 2 | 1 | 0 | 1 | 1 | 0 | 0 |
| largest-eigenval | 2 | 2 | 1 | 1 | 1 | 0 | 0 |
| portfolio-optimization | 2 | 2 | 1 | 1 | 1 | 0 | 0 |
| qemu-startup | 2 | 2 | 1 | 1 | 1 | 0 | 0 |
| raman-fitting | 2 | 1 | 0 | 1 | 1 | 0 | 0 |
| rstan-to-pystan | 2 | 2 | 1 | 1 | 1 | 0 | 0 |

Imported outcomes: ARCI did not run these trials. No fault injection, fault accounting, tool outcomes or replay.

The error bound depends on six conditions ARCI cannot check: (a) the rule and its task list were fixed before either evaluated arm ran, which the author declares in the rule file; (b) outcomes are independent across tasks and rounds, with no response cache shared across pairs or rounds; (c) each task behaves the same in every round; (d) pairing and logical round order were fixed before outcomes were observed, and no registered round was omitted or replaced; (e) infrastructure failures are labelled error, not fail; (f) the protocol was fixed before execution and both arms were graded by the same criterion.

ARCI checked the rule, the file structure of every input, the task ids against the rule, and that both arms cover rounds 1 to 5. It did not verify execution or any of those conditions.
```

How to read it:

- A pair is one task in one round, run by both agents. Minus: Opus 4.6 passed and GPT-5.4 failed.
  Plus: the other way. Zero: both passed or both failed.
- After round 2, 178 pairs held 11 minus and 10 plus. That was enough evidence that GPT-5.4 is
  not worse by ten points or more on these 89 tasks, so the answer is PASS and rounds 3 to 5 are
  not used. PASS never means the new run is better.
- "Enough evidence" has a fixed meaning. The PASS score (`PASS wealth` in the table) grows with
  evidence that the loss is below the margin. The BLOCK score grows with evidence that it is
  above. The first to cross its bar of 40 decides. Here the PASS score was 8.6 after round 1
  and 162 after round 2. Had the minus pairs outweighed the plus pairs by enough, the BLOCK
  score would have crossed first and the answer would have been BLOCK.
- Equal totals say only that the two runs scored the same. The pairs show where they
  disagreed. The verdict says whether that disagreement leaves room for a loss of the margin
  or more.
- The task list shows where GPT-5.4 did worse (it lists minus pairs and errored pairs, not plus
  pairs): `regex-chess` failed in both of GPT-5.4's first two trials and passed in both of Opus
  4.6's.

**This verdict is descriptive, and the first line says so.** `rule.yaml` was written after both
runs existed (it declares `fixed_before_runs: false`), so ARCI does not claim its error bound. A
rule chosen after seeing the results can be chosen to fit them. Here the rule is the default one
`arci verdict-rule` writes, with no setting changed. For a verdict with an error bound, fix the
rule before either side runs and run fresh rounds with
[`arci check-change`](../../docs/recipes/check-change.md).

## How the files were made

With agent-reliability-ci from this repository (before `arci convert --from harbor` was released
in 3.7.0), from a local copy of the leaderboard dataset:

```sh
arci convert --from harbor submissions/terminal-bench/2.0/Forge__Opus-4.6/2026-03-11__06-58-11 --out forge-opus-4.6.jsonl
arci convert --from harbor submissions/terminal-bench/2.0/Forge__GPT-5.4/2026-03-07__04-54-03 --out forge-gpt-5.4.jsonl
arci verdict-rule --tasks forge-opus-4.6.jsonl forge-gpt-5.4.jsonl --out rule.yaml
```

The first convert printed:

```text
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

The second printed the same lines except:

```text
source_sha256: b753b54350615be64e8fa0472bb4eefe98b7d20eb408be04503d2097eafe6c31
selected job: 2026-03-07__04-54-03, trials: 445, tasks: 89, agent: forge, model: unknown
Notice: graded despite an exception that harbor counts as leaving a valid reward, so counted by reward: 45 trials (AgentTimeoutError 45).
```

`verdict-rule` printed: `task ids were extracted from the given files. This does not establish
that the rule preceded the data. Fix the rule before either evaluated arm is run.`

`model: unknown` is because the trial files record no model (`model_info` and `model_name` are
null); the model names above come from each submission's `metadata.yaml`. Trials that hit the agent time limit (`AgentTimeoutError`) count by
the reward the tests gave to what the agent left, as harbor counts them: 53 in the Opus 4.6 run
and 45 in the GPT-5.4 run.

## Provenance and licence

- Source: the Hugging Face dataset `harborframework/terminal-bench-2-leaderboard`
  (<https://huggingface.co/datasets/harborframework/terminal-bench-2-leaderboard>), git revision
  `572b2614be2c0cb2527e14f5b1e4026f1072e6c1`.
- Job folders: `submissions/terminal-bench/2.0/Forge__Opus-4.6/2026-03-11__06-58-11` and
  `submissions/terminal-bench/2.0/Forge__GPT-5.4/2026-03-07__04-54-03`.
- `source_sha256` (convert's digest of the trial `result.json` files it read, defined in the
  [harbor recipe](../../docs/recipes/harbor.md#what-is-checked-and-refused)):
  `bbad5c51fdf1ff8f15cc695887b38982e12f3e90a598278dbd9721919ab00c50` (Opus 4.6) and
  `b753b54350615be64e8fa0472bb4eefe98b7d20eb408be04503d2097eafe6c31` (GPT-5.4). Every row
  carries its file's digest.
- Agent and models: each submission's `metadata.yaml` names the agent ForgeCode
  (<https://forgecode.dev>, agent organisation ForgeCode) and the models Claude Opus 4.6
  (`claude-opus-4-6`, Anthropic) and GPT-5.4 (`gpt-5.4`, OpenAI). It does not name who
  submitted the runs; the dataset added them in leaderboard pull requests #85 (Opus 4.6) and
  #78 (GPT-5.4). ARCI's authors did not run these trials.
- Licence: the dataset's README declares `apache-2.0`. The two JSONL files are derived from it:
  each trial's `result.json` was reduced to one row of task id, round and outcome, and nothing
  else from the trials is included. They are distributed under the same licence; see
  [`NOTICE`](../../NOTICE).

## Your own harbor jobs

Run the same tasks with each agent (`harbor run -k 5` gives 5 trials per task), then, with
agent-reliability-ci 3.7.0 or later (`pip install agent-reliability-ci`):

```sh
arci convert --from harbor jobs/OLD_JOB --out old.jsonl
arci convert --from harbor jobs/NEW_JOB --out new.jsonl
arci verdict-rule --tasks old.jsonl new.jsonl --out rule.yaml
arci verdict rule.yaml --baseline old.jsonl --candidate new.jsonl
```

Read convert's error count and its notices before the verdict. Errored trials, interrupted jobs,
one job per round and what convert refuses are in the
[harbor recipe](../../docs/recipes/harbor.md).
