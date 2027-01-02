# A second program that counts the live test again

[report.py](../report.py) judges the live test. These programs do the same work again, so that a mistake in it
would be seen. They were written from [the plan](../PLAN.md) and from
[the description of the rule](../../../../docs/STATISTICS_RANDOM_CASES.md), and they do not import ARCI.
They went to the public repository on 1 January 2027, when both halves were still running and nobody had read a
verdict.

| Program | What it works out |
|---|---|
| `recount.py.txt` | marks 1, 2, 3 and 5, every measured loss and every table behind them. The default rule is worked out exactly here, and [report.py](../report.py) plays 2,000 campaigns |
| `compare.py.txt` | compares these numbers with the page that `report.py` writes |
| `replay.py.txt` | mark 4: every random draw and every verdict of every campaign. It also compares the record with the raw files |
| `versions.py.txt` | from the raw files: did each run use the version, the model and the settings of the plan, in the drawn order? |

All four need Python 3.13 and nothing else. Take the `.txt` off to run one. They have it because this repository
checks the style of every `.py` file.

**Tried on made-up results first.** `recount.py` gave 17,347 of 17,348 numbers and words of ten made-up reports.
The last one is a tie in rounding. `replay.py` gave the same verdict as ARCI after the same pair in 2,322 made-up
campaigns, in 58 campaigns of our rehearsals and in about 3,200 more with random settings. We also put faults into
the records on purpose, to see what each program notices.

**One of them changed after we had opened the results.** On 2 January 2027, `versions.py` reported a fault in one
repeat, `campaign-deepagents-gpt-6-luna-same-13`. There was none. A run had hit its time limit, so it left no line
in the log of the project. Both sides of this comparison are the same version, and the program took the next line for
the wrong side. Now it looks at both possibilities. We put the same faults into the records as before, and seven more
into the log of this repeat: it still finds each of them.

## What is not independent

- **Nobody outside wrote them.** They come from the same project as the test.
- **The choice of stakes and tickets.** The description of the rule points to the source for it, so `replay.py` has
  the same formulas. A mistake there could make the rule slower. It could not make it wrong more often, because each
  payment was also tested against the proof.
- **Two details of mark 5** come from `report.py`, because the plan left them open.
  [The plan](../PLAN.md#added-later-two-details-of-mark-5) now has them. `recount.py` also prints mark 5 as it first
  read the plan.
- `recount.py` takes the verdict of each campaign from the record. `replay.py` checks that verdict.
