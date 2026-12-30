# A live test of the random-order rule

**Not run yet.** This folder has the plan and the programs for one test of
`arci check-change --rule random-order` with fresh answers of a real model. [The plan](PLAN.md) fixes
everything before the first call: the cases, the conditions, the pass marks and the limit of $7. So far,
we have only practised with a stand-in for the model that runs on the same machine and costs nothing.

| File | What it does |
|---|---|
| [PLAN.md](PLAN.md) | the question, the design, the marks, the forecast and the cost |
| [design.py](design.py) | the same design and marks for the programs |
| [forecast.py](forecast.py) | plays the design on launches that were recorded before |
| [marks](forecast-marks.md), [designs](forecast-designs.md), [commands](forecast-commands.md), [changed](forecast-changed.md) | what the forecast wrote, and the plan shows the same tables |
| [record.py](record.py) | draws the order and makes the calls |
| [stand_in.py](stand_in.py) | answers like the model, to practise |
| [report.py](report.py) | gives the answer |

All commands start in the main folder of the repository. No command calls a model, except `record run`
with the address of the real service. The four commands of the forecast take about 40 minutes together:

```bash
python -m bench.random_order.live.forecast marks --jobs 3    # or designs, commands, changed
```

## Get ready

You need Go for the texts of the tools, and a clone of the project that the questions come from:

```bash
git clone https://github.com/olgasafonova/miro-mcp-server
python -m bench.case_history.miro.record texts miro-mcp-server runs/live \
  7f5dc25 1aa8b05 d806f12 3d33e09 fc3baa8
python -m bench.random_order.live.record draw runs/live miro-mcp-server
```

`draw` lets ARCI build a rule file with its own seed for each track. It writes `plan.json` and prints
its sha256. After that, no file of the test may change. Before the first call, copy the plan and the rule
files to the place where the result will be, and push them with the programs:

```bash
mkdir -p bench/random_order/live/result
cp -r runs/live/plan.json runs/live/rules bench/random_order/live/result/
```

## Practise

Do this in a copy, so that the answers of the stand-in never mix with real ones:

```bash
cp -r runs/live runs/practice
python -m bench.random_order.live.stand_in runs/practice 8765 --trouble &
ANTHROPIC_API_KEY=made-up python -m bench.random_order.live.record run \
  runs/practice http://127.0.0.1:8765
python -m bench.random_order.live.record write runs/practice runs/practice/result
python -m bench.random_order.live.report runs/practice/result
```

The stand-in keeps the texts of the tools for five minutes, as the real service does. With `--trouble`,
some calls are refused, cut off or answered with nonsense. With `--wait`, each answer takes about as long
as a real one. With `--apart`, the texts are kept once for easy calls and once for hard ones. The report
says that this was only practice and gives no answer.

## Run it

**This costs money: about $4.50, and never more than the limit of $7.** Whoever pays has to agree first.
`run` takes the key only from `ANTHROPIC_API_KEY`, and it never writes it anywhere.

```bash
python -m bench.random_order.live.record run runs/live https://api.anthropic.com --limit 7
python -m bench.random_order.live.record write runs/live
python -m bench.random_order.live.report --jobs 3
```

- **To stop it,** press Ctrl-C once. The open calls still come in, and the same command goes on later. A
  stop inside a run of the real command costs this run, because it is played again as a whole.
- **If it stops alone,** it says why. If the test can no longer be a yes, or if the limit leaves too
  little for the tracks, it goes on only with `--anyway`.
- **Do not look** into `runs/live/commands` before the end. The balances of the runs are in there.
- `write` puts the files for the report into `result`: the plan, the rule files, one line for each
  launch and for each answer, and the cost. They do not have the text of any answer.
- The report plays three rules on 20,000 new orders. That takes 4 to 7 minutes with 3 processes.
- To make the report again later, use the commit that has the plan. With another version of ARCI or of
  these programs, the report says that the run is not valid.
