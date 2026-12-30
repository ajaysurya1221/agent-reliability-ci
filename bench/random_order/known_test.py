"""How a simple known test does on the campaigns of the random-order rule.

    python -m bench.random_order.known_test play TABLE [TABLE ...] [--jobs 1]
    python -m bench.random_order.known_test show [--write]

`play` plays all campaigns of the tables and writes their counts to results/known-test-TABLE.csv.
`show` needs only results/. It prints KNOWN_TEST.md, or it writes this page.

The known test uses the same draw and has the same limit for wrong verdicts. But of each round it
sees only one number: the share of cases that passed with the new version minus the share with the
old one. KNOWN_TEST.md explains it. The campaigns are drawn as in `replay.py`, with the same seeds.
"""

from __future__ import annotations

import argparse
import csv
import math
import re
import time
from collections.abc import Iterator, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction
from itertools import accumulate
from operator import mul
from pathlib import Path
from random import Random
from textwrap import fill
from zlib import crc32

from bench.case_history.replay import NONE, End
from bench.random_order import page, replay
from bench.random_order.campaigns import (
    BLOCK,
    MOVES,
    PASS,
    ROUNDS,
    STILL,
    Campaign,
    Cell,
    coins,
)
from bench.random_order.counts import COLUMNS, Count, Counts
from bench.random_order.counts import read as read_rules

GOAL = 40.0  # an account that has grown to this gives the verdict
BETS = 24  # the fixed bets are 1/24, 2/24, ... 24/24 of the largest legal one
WAYS = ("Largest bet", "Best bet in hindsight", "Mixture", "With a forecast")
RIGHT = ("miro", "decafclaw", "made-up")
AT_THE_LOSS = {
    "miro-margin": "recorded, miro-mcp-server",
    "decafclaw-margin": "recorded, study of decafclaw",
    "margin": "made-up, with and without good and bad moments",
    "outages-margin": "made-up, with outages now and then",
}

Row = tuple[Cell, Counts]  # the counts of the random-order rule, and then those of WAYS


# ---- the known test ----------------------------------------------------------------------------


def gains(
    cell: Cell, campaign: Campaign, forecast: bool = False
) -> tuple[list[float], list[float]]:
    """What the largest legal bet wins in each round, for the PASS side and for the BLOCK side.

    The number is the part of the account, so -1 means that all is lost. With a forecast, half of
    the difference between the two orders so far is taken off first.
    """
    margin = float(cell.margin)
    seen: dict[bool, list[float]] = {True: [], False: []}
    up, down = list[float](), list[float]()
    for (old, new), old_first in zip(*campaign, strict=True):
        x = (new.count("P") - old.count("P")) / cell.cases
        h = 0.0
        if forecast and seen[True] and seen[False]:
            h = (sum(seen[True]) / len(seen[True]) - sum(seen[False]) / len(seen[False])) / 2
        seen[old_first].append(x)
        y = x - (h if old_first else -h) + margin
        # x is between -1 and 1, so y cannot be below -low or above high.
        low, high = 1 + abs(h) - margin, 1 + abs(h) + margin
        up.append(y / low)
        down.append(-y / high)
    return up, down


def account(gained: Sequence[float], part: float = 1.0) -> list[float]:
    """The account after each round, if each bet is this part of the largest legal one."""
    return list(accumulate((1 + part * gain for gain in gained), mul))


def verdict(up: Sequence[float], down: Sequence[float]) -> End:
    """The first account that is large enough. If both are, it is BLOCK, as in ARCI."""
    for number, (for_pass, for_block) in enumerate(zip(up, down, strict=True), 1):
        if for_block >= GOAL:
            return BLOCK, number
        if for_pass >= GOAL:
            return PASS, number
    return NONE, len(up)


def ends(cell: Cell, campaign: Campaign) -> list[End]:
    """The fixed bets from the smallest to the largest one, the mixture, and the forecast."""
    sides = gains(cell, campaign)
    paths = [[account(side, bet / BETS) for bet in range(1, BETS + 1)] for side in sides]
    up, down = ([sum(each) / BETS for each in zip(*side, strict=True)] for side in paths)
    learned = (account(side) for side in gains(cell, campaign, forecast=True))
    return [*map(verdict, *paths), verdict(up, down), verdict(*learned)]


# ---- many campaigns ----------------------------------------------------------------------------


def drawn(job: replay.Job) -> Iterator[Campaign]:
    """The campaigns that `replay.play` draws for this job."""
    cell, seed, runs = job
    chance = Random(f"random order; {cell.name}; {seed}")
    if cell.older:
        chance = Random(crc32(cell.name.encode()))
    order = Random(f"random order; {cell.name}; {seed}; which version runs first")
    for _ in range(runs):
        yield cell.draw(chance, order)


def play(job: replay.Job) -> Counts:
    played = [ends(job[0], campaign) for campaign in drawn(job)]
    return tuple(replay.count(way) for way in zip(*played, strict=True))


def in_hindsight(cell: Cell, fixed: Counts) -> Count:
    """The fixed bet with the most right verdicts. If both are wrong, the one with the most of them.

    If some are equal, it is the largest one.
    """

    def score(count: Count) -> int:
        said = {PASS: count.passes, BLOCK: count.blocks}
        return said.get(cell.right, count.passes + count.blocks)

    return max(reversed(fixed), key=score)


def play_table(table: str, processes: int = 1) -> dict[str, Counts]:
    cells = replay.TABLES[table].cells()
    jobs = replay.jobs(cells, replay.TABLES[table].runs)
    with ProcessPoolExecutor(processes) as pool:
        played = list(pool.map(play, jobs, chunksize=2))
    total: dict[str, Counts] = {}
    for (cell, _, _), counts in zip(jobs, played, strict=True):
        before = total.get(cell.name, (Count(),) * len(counts))
        total[cell.name] = tuple(a + b for a, b in zip(before, counts, strict=True))
    found: dict[str, Counts] = {}
    for cell in cells:
        *fixed, mixture, forecast = total[cell.name]
        found[cell.name] = fixed[-1], in_hindsight(cell, tuple(fixed)), mixture, forecast
    return found


# ---- the counts --------------------------------------------------------------------------------

HEADER = ["cell", "campaigns", *(f"{way}, {column}" for way in WAYS for column in COLUMNS)]


def file_of(table: str) -> Path:
    return replay.RESULTS / f"known-test-{table}.csv"


def write(table: str, found: Mapping[str, Counts]) -> None:
    with file_of(table).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(HEADER)
        for cell, counts in found.items():
            each = (number for count in counts for number in count.numbers()[1:])
            writer.writerow((cell, counts[0].campaigns, *each))


def read(table: str) -> list[Row]:
    """Each setting with the counts of the rule, and then with those of the known test."""
    with file_of(table).open(encoding="utf-8", newline="") as stream:
        header, *lines = csv.reader(stream)
    rule = read_rules(replay.RESULTS / f"{table}.csv")
    cells = replay.TABLES[table].cells()
    if header != HEADER or [line[0] for line in lines] != [cell.name for cell in cells]:
        raise SystemExit(f"{file_of(table)}: other settings or columns than expected")
    rows: list[Row] = []
    for cell, (_, *texts) in zip(cells, lines, strict=True):
        campaigns, *numbers = map(int, texts)
        starts = range(0, len(numbers), len(COLUMNS))
        known = [Count(campaigns, *numbers[at : at + len(COLUMNS)]) for at in starts]
        new = rule[cell.name][-1]
        if new.campaigns != campaigns:
            raise SystemExit(f"{table}: the rule and the known test played other campaigns")
        rows.append((cell, (new, *known)))
    return rows


# ---- what no such test can change --------------------------------------------------------------


def smallest_margin(rounds: int = ROUNDS) -> float:
    """Below it, PASS cannot come in these rounds if nothing differs."""
    return 1 - GOAL ** (-1 / rounds)


def growth(cell: Cell) -> float:
    """The average factor of the largest bet for the side that is right."""
    margin = float(cell.margin)
    distance = margin if cell.line == "same" else int(cell.line) / 100
    return 1 + distance / (1 - margin if cell.right == PASS else 1 + margin)


def at_most(cell: Cell, _: Count) -> tuple[float, float]:
    """No test that allows all cases to influence each other is right more often."""
    return min(1.0, growth(cell) ** ROUNDS / GOAL), 0.0


def rounds_needed(cell: Cell, _: Count) -> tuple[float, float]:
    """The round of the right verdict with the largest bet, if every round shows the mean."""
    return math.ceil(math.log(GOAL) / math.log(growth(cell))), 0.0


def calm(_: Random, order: Random) -> Campaign:
    """All cases pass with both versions, in every round."""
    return [("P" * 20, "P" * 20)] * ROUNDS, coins(order)


# In the example of the page, the new version sometimes fails all cases at once. The program plays
# only the rounds in which it does not.
TOGETHER = Cell("together", 20, Fraction(1, 10), calm, "", "")


# ---- the page ----------------------------------------------------------------------------------

PAGE = """\
# A simple known test next to the random-order rule

`python -m bench.random_order.known_test show` prints this page from the counts in
[results](results).

[The random-order rule](../../docs/STATISTICS_RANDOM_ORDER.md) says that each wrong verdict comes
with a chance of at most 2.5%. A much simpler test has the same limit and uses the same draw. It is
not new, and it needs one condition less: the cases of a round may influence each other. This page
shows how the two do on the same campaigns.

To play all campaigns again, which takes about three minutes on one core:

```bash
python -m bench.random_order.known_test play miro decafclaw made-up
python -m bench.random_order.known_test play miro-margin decafclaw-margin margin outages-margin
python -m bench.random_order.known_test show --write
```

**In short:**

- **If the margin is close to the loss, {rounds} rounds are not enough for the known test.** We
  played {near_campaigns:,} campaigns with recorded launches and a margin 2, 3 or 4 points away from
  the loss. The known test had the right verdict in {near_known} of them, with each of four ways to
  bet. The random-order rule had it in {near_miro} on miro-mcp-server and in {near_decafclaw} in the
  study of decafclaw.
- **At 10 points it works, but it is slow.** With its largest bet, it had the right verdict in
  {far_miro[1]:.1%} of the campaigns on miro-mcp-server and in {far_decafclaw[1]:.1%} in the study.
  That took {cost_miro[1]:.1f} and {cost_decafclaw[1]:.1f} launches on average. The random-order
  rule had {far_miro[0]:.1%} in both, after {cost_miro[0]:.1f} and {cost_decafclaw[0]:.1f} launches.
- **Close to the margin, no other test of this kind can do much better.** Take any test that keeps
  its limit however the cases of a round influence each other. At 4 points and with {rounds} rounds,
  it has the right verdict in at most {near_most:.1%} of the campaigns on average. There is [a short
  proof](#why-no-such-test-is-much-faster).
- **The random-order rule assumes more:** the cases must not influence each other. If they do, its
  limit can break. That of the known test still holds. In [an example](#cases-that-fail-together), a
  wrong PASS comes in at least {rule_wrong:.1%} of the campaigns with the rule, and in
  {known_wrong:.1%} with the known test.

## The known test

Let `m` be the margin. Each round gives one number `x`: the share of cases that passed with the new
version minus the share that passed with the old one. There is one account for PASS and one for
BLOCK, and both start at 1. Before the draw of a round, each side chooses a bet. After the round,
its account is multiplied by a factor:

```text
PASS:    factor = 1 + bet (x + m)      with a bet from 0 to 1 / (1 - m)
BLOCK:   factor = 1 - bet (x + m)      with a bet from 0 to 1 / (1 + m)
```

A larger bet is not legal, because a factor could be negative then. The verdict comes when an
account has reached {goal:.0f}.

**Why its limit holds.** Say that PASS is wrong, so the loss is `m` or more. Because of the draw,
`x` is then `-m` or less on average in each round, whatever happened before. So the factor is 1 or
less on average. Such an account reaches
{goal:.0f} times its start with a chance of at most 1 in {goal:.0f}, or 2.5% (Ville's inequality).
BLOCK is the same with the signs changed. The proof uses only the average of `x`. So the cases of a
round may influence each other in any way.

[Waudby-Smith and Ramdas](https://arxiv.org/abs/2010.09686) describe such bets on an average.
[Chettupalli and Dingari](https://arxiv.org/abs/2611.40028) use them with a margin and a random
order, to test whether a skill helps an agent. [Gao and others](https://arxiv.org/abs/2609.32248)
take a whole run as one number if its cases may influence each other. We do this with each round.

We play it in four ways:

- **Largest bet:** always the largest legal bet. If the new version fails all cases in a round in
  which the old one passes them all, the PASS account is empty for good.
- **Mixture:** the money is split into {bets} equal parts, with bets of 1/{bets}, 2/{bets} and so on
  up to the largest legal one. This is the careful way if you do not know what will come.
- **Best bet in hindsight:** for each setting, the one of these {bets} bets with the most right
  verdicts. Nobody can know it before. On this page, no other one of them had more right
  verdicts than the largest bet.
- **With a forecast:** the largest bet again, but first it takes off what the order seems to do. Let
  `h` be half of the difference between the mean `x` of the two orders in the earlier rounds. It
  bets on `x - h` if the old version ran first, and on `x + h` if the new one did. The draw makes
  this fair. The largest legal bet is a little smaller then: `1/(1+|h|-m)` or `1/(1+|h|+m)`.

The conditions, next to those of the rule:

| | Known test | Random-order rule |
|---|---|---|
| A fair draw decides which version runs first | needed | needed |
| The loss is on the same side of the margin in every round | needed | needed |
| Good and bad moments may hit many cases at once | yes | yes |
| The cases of a round may influence each other | **yes** | **no** |

## Recorded launches

These are the campaigns of tables 1 and 2 on [the page of the rules](TABLES.md). First,
miro-mcp-server:

{miro}

And the study of decafclaw:

{decafclaw}

The last two columns are not played but calculated, [see below](#why-no-such-test-is-much-faster).
`At most, any test` is a limit for every test that keeps its 2.5% however the cases of a round
influence each other. `Rounds it needs` is about the known test with the largest bet.

## Made-up campaigns

These are the campaigns of table 3 there. The margins are 2 to 5 points, and the loss is zero or
about twice the margin.

{made_up}

## The margin exactly at the loss

Now both verdicts are wrong, and the limit is 2.5% for each.

{at_the_loss}

The known test keeps its limit here. But this says little, because it hardly ever gives any verdict
in these campaigns. The next example brings it close to its limit.

## Cases that fail together

There are {cases} cases, and the margin is 10 points. Both versions pass all cases. But in each
round, with a chance of 10%, the new version fails all of them at once, for example because it does
not start. So its loss is 10 points. That is exactly the margin, and PASS is wrong. Here one thing
decides about all cases, and the random-order rule does not allow this.

| | PASS, if no round fails | Wrong PASS |
|---|---:|---:|
| Random-order rule | round {rule_pass} | at least {rule_wrong:.1%} |
| Known test, largest bet | round {known_pass} | {known_wrong:.1%} |

The shares are the chance that the first {rule_pass} or {known_pass} rounds go well,
`0.9^{rule_pass}` and `0.9^{known_pass}`. After one bad round, the account of the largest bet is
empty. So if your cases can fail together like this, do not use the random-order rule. The known
test is not in ARCI. [The
contract](../../docs/STATISTICS_RANDOM_ORDER.md#another-rule-with-a-limit-for-bad-moments) names an
option that allows such cases, under other conditions.

## Why no such test is much faster

**If nothing differs, a margin below {never:.1f} points can never give PASS in {rounds} rounds with
the known test.** Say that `x` is 0 in every round. Then the factor of the PASS side is `1 + bet m`.
With the largest legal bet that is `1 + m/(1-m)`, which is `1/(1-m)`. So after `K` rounds the
account is at most `1/(1-m)^K`, whatever the bets were. It has to reach {goal:.0f}. So `m` has to be
at least `1 - {goal:.0f}^(-1/K)`, and for {rounds} rounds that is {smallest:.2f} points. The
forecast is 0 here, so it changes nothing. This is the same if a round has as many wins as losses.

With a margin of 10 points, the largest bet arrives in round {known_pass}: `1/0.9^{before}` is
{almost:.2f}, and `1/0.9^{known_pass}` is {enough:.2f}.

**If the results vary, luck can help, but not often, and this is so for every test of this kind.**
Take any test that keeps the 2.5% however the cases influence each other. It may bet or not, and it
may look at every single result. Say that PASS is right, because the loss is below the margin by
`d`. Let `q` be the chance that the test says PASS in one of the first `K` rounds.

Now make the new version worse. In each round, with a chance of `p`, all cases pass with the old
version and fail with the new one, whichever runs first. Else the round stays as it was. Choose
`p = d / (1 - m + d)`. Then the loss is exactly the margin, because `(1-p) (m-d) + p` is `m`. So
PASS is wrong now, and it may come in at most 1 of {goal:.0f} campaigns. But with the chance
`(1-p)^K`, none of the first `K` rounds is a bad one, and then the test sees the same as before. So
`q (1-p)^K` is at most 1/{goal:.0f}. In other words, `q` is at most `g^K/{goal:.0f}`, where `g` is
`1/(1-p)`. For BLOCK it is the same, but in a bad round all cases fail with the old version and pass
with the new one. This gives:

```text
PASS:    g = 1 + d / (1 - m)
BLOCK:   g = 1 + d / (1 + m)
```

This is the column `At most, any test`. [The example above](#cases-that-fail-together) is made in
this way: nothing differs, so `d` is the margin, and `p` is 10%. With a margin of 3 points and
{rounds} rounds, a version that does not differ gets PASS with a chance of at most {any_test:.1%}. A
rule that does better has to exclude such bad rounds, as the random-order rule does. It does not
have to exclude every influence. If you know small groups of cases, and only cases of the same group
can influence each other, a test may use this and do better. [Gao and
others](https://arxiv.org/abs/2609.32248) have a test with such groups.

For the known test, `g` is also the average factor of the largest bet, for the side that is right.
`Rounds it needs` is the first `K` with `g^K` of {goal:.0f} or more. In this round the verdict comes
with the largest bet, if every round shows exactly the average. Both columns are means over the
settings of a line.

## What this page does not show

- **More than {rounds} rounds.** The random-order rule stops there. The known test could go on, and
  `Rounds it needs` says about how long.
- **Whether cases influence each other in real suites.** In the made-up campaigns they do not, once
  the moment of a launch is known. For the recorded launches we do not know it. The bets of the rule
  were tuned on made-up campaigns like these.
- **A verdict by lot.** The known test can come close to the column `At most, any test` if one more
  random draw at the end may give the verdict, with a chance of the account divided by {goal:.0f}.
  This keeps the 2.5%. In a run that is not in the repository, the largest bet then had the right
  verdict in 5.7%, 8.8%, 13.3% and 83.9% of the campaigns on miro-mcp-server, for 2, 3, 4 and 10
  points. The draws of the order can also be this lot. A side then bets on which version will run
  first, and that is legal as long as its account cannot fall below 0. In another run that is not in
  the repository, a test with such bets had the right verdict in 8.3% and 74.7% of the campaigns on
  miro-mcp-server, for 4 and 10 points. In the study it had it in 8.5% and 96.9%. We count neither
  of the two, because much of such a verdict is luck that has nothing to do with the two versions.
"""


def means(rows: Sequence[Row], number: page.Number) -> list[float]:
    return [page.average(rows, at, number)[0] for at in range(1 + len(WAYS))]


def right_table(rows: Sequence[Row]) -> str:
    """The share of the right verdict. Recorded launches also have the two calculated columns."""
    noise, recorded = page.Noise(), rows[0][0].older
    first = "The margin is" if recorded else "Good and bad moments"
    more = ("At most, any test", "Rounds it needs") if recorded else ()
    text = page.head(first, "Random-order rule", *WAYS, *more)
    for name in ("2", "3", "4", "10", "same") if recorded else (STILL, *MOVES):
        found = [row for row in rows if row[0].line == name]
        if not found:
            continue
        words = f"{name} points away from the loss" if name.isdecimal() else name
        shown = [
            f"{noise.of('right', page.average(found, at, page.right)):.1%} "
            f"({noise.of('cost', page.average(found, at, page.launches)):.1f})"
            for at in range(1 + len(WAYS))
        ]
        if recorded:
            shown.append(f"{page.average(found, 0, at_most)[0]:.1%}")
            shown.append(f"{page.average(found, 0, rounds_needed)[0]:.0f}")
        text.append(page.line(words.replace("same", "5 points, nothing changed"), *shown))
    return with_note(
        text,
        "This is the share of the right verdict, and in brackets the launches on average. A "
        f"campaign without a verdict has {1 + 2 * ROUNDS} launches. {page.played(rows)} The noise "
        f"(two standard errors) is at most {noise.points('right')} points and "
        f"{noise.found['cost']:.1f} launches. The known test gave "
        f"{most(rows, right=False) or 'no'} wrong verdicts in them, whichever way it bet.",
    )


def most(rows: Sequence[Row], right: bool) -> int:
    """How many right or wrong verdicts the known test gave, with the way to bet that had most."""

    def number(cell: Cell, count: Count) -> int:
        return count.passes if (cell.right == PASS) == right else count.blocks

    ways = range(1, 1 + len(WAYS))
    return max(sum(number(cell, counts[at]) for cell, counts in rows) for at in ways)


def loss_table(tables: Mapping[str, Sequence[Row]]) -> str:
    noise = page.Noise()
    ways = (way.replace("Best", "Worst") for way in WAYS)
    text = page.head("Campaigns", "Random-order rule", *ways)
    for table, words in AT_THE_LOSS.items():
        shown: list[str] = []
        for at in range(1 + len(WAYS)):
            two = [page.average(tables[table], at, page.saying(which)) for which in (PASS, BLOCK)]
            shown.append(" / ".join(f"{noise.of('all', number):.2%}" for number in two))
        text.append(page.line(words, *shown))
    highest = max(
        max(count.passes, count.blocks) / count.campaigns
        for table in AT_THE_LOSS
        for _, (_, *known) in tables[table]
        for count in known
    )
    return with_note(
        text,
        "This is the share of wrong PASS / wrong BLOCK. The noise (two standard errors) is at most "
        f"{noise.points('all')} points. In a single setting, the known test had one of "
        f"the wrong verdicts in at most {highest:.2%} of the campaigns.",
    )


def with_note(table: Sequence[str], note: str) -> str:
    return "\n".join([*table, "", note])


def wrapped(text: str) -> str:
    """The numbers change the length of the lines. So this breaks all paragraphs again."""

    def item(words: str) -> str:
        words = re.sub(r"`[^`]+`", lambda code: code[0].replace(" ", "\0"), " ".join(words.split()))
        indent = "  " if words.startswith("- ") else ""
        lines = fill(
            words, 100, subsequent_indent=indent, break_long_words=False, break_on_hyphens=False
        )
        return lines.replace("\0", " ")

    blocks = text.strip().split("\n\n")
    for at, block in enumerate(blocks):
        if not block.startswith(("|", "#", "```")):
            blocks[at] = "\n".join(map(item, re.split(r"\n(?=- )", block)))
    return "\n\n".join(blocks) + "\n"


def text_of_the_page() -> str:
    tables = {table: read(table) for table in (*RIGHT, *AT_THE_LOSS)}

    def line(table: str, name: str) -> list[Row]:
        return [row for row in tables[table] if row[0].line == name]

    def rule(table: str) -> str:
        two, three, four = (means(line(table, name), page.right)[0] for name in ("2", "3", "4"))
        return f"{two:.1%}, {three:.1%} and {four:.1%}"

    near = [row for table in RIGHT[:2] for name in ("2", "3", "4") for row in line(table, name)]
    campaign = TOGETHER.draw(Random(1), Random(1))
    rule_pass = replay.with_random_order(TOGETHER, campaign)[1]
    known_pass = ends(TOGETHER, campaign)[BETS - 1][1]
    text = PAGE.format(
        rounds=ROUNDS,
        goal=GOAL,
        bets=BETS,
        near_campaigns=sum(new.campaigns for _, (new, *_) in near),
        near_known=most(near, right=True) or "none",
        near_miro=rule("miro"),
        near_decafclaw=rule("decafclaw"),
        near_most=max(page.average(line(name, "4"), 0, at_most)[0] for name in RIGHT[:2]),
        far_miro=means(line("miro", "10"), page.right),
        far_decafclaw=means(line("decafclaw", "10"), page.right),
        cost_miro=means(line("miro", "10"), page.launches),
        cost_decafclaw=means(line("decafclaw", "10"), page.launches),
        miro=right_table(tables["miro"]),
        decafclaw=right_table(tables["decafclaw"]),
        made_up=right_table(tables["made-up"]),
        at_the_loss=loss_table(tables),
        cases=TOGETHER.cases,
        rule_pass=rule_pass,
        rule_wrong=0.9**rule_pass,
        known_pass=known_pass,
        known_wrong=0.9**known_pass,
        never=math.floor(1000 * smallest_margin()) / 10,
        smallest=100 * smallest_margin(),
        before=known_pass - 1,
        almost=0.9 ** (1 - known_pass),
        enough=0.9**-known_pass,
        any_test=0.97**-ROUNDS / GOAL,
    )
    return wrapped(text)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m bench.random_order.known_test")
    commands = parser.add_subparsers(dest="command", required=True)
    player = commands.add_parser("play")
    player.add_argument("tables", nargs="+", choices=(*RIGHT, *AT_THE_LOSS), metavar="TABLE")
    player.add_argument("--jobs", type=int, default=1, help="processes")
    shower = commands.add_parser("show")
    shower.add_argument("--write", action="store_true", help="write KNOWN_TEST.md")
    options = parser.parse_args(argv)
    if options.command == "play":
        for table in options.tables:
            began = time.monotonic()
            write(table, play_table(table, options.jobs))
            print(f"{table}: played in {time.monotonic() - began:.0f} seconds")
    elif options.write:
        (replay.HERE / "KNOWN_TEST.md").write_text(text_of_the_page(), encoding="utf-8")
    else:
        print(text_of_the_page(), end="")


if __name__ == "__main__":
    main()
