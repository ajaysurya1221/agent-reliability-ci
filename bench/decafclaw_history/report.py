"""Turn the records of the runs into results/, and results/ into tables.

    python -m bench.decafclaw_history.report collect RUNS SAMPLES [MORE]
    python -m bench.decafclaw_history.report show
    python -m bench.decafclaw_history.report together NAME...

`collect` reads the campaigns of compare.sh and switch.sh in RUNS and the answers of sample.sh in
SAMPLES, with the grades of judge.py, and replaces the files in results/. MORE is the folder with
the grades of judge_more.py. `show` needs only results/ and prints all tables. The study keeps its
output as results/TABLES.md.
`together` looks closer at the hardest point of a sample: it plays ten times as many runs, and then
as many again with every case drawn by itself.
"""

from __future__ import annotations

import csv
import json
import math
import random
import sys
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from functools import partial
from pathlib import Path
from statistics import fmean, stdev

from arci.suite_gate import RoundIncrement, walk_rounds
from arci.suite_stats import SuiteRule, default_max_errored_pairs

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
SIDES = ("old", "new")
LETTER = {"pass": "P", "fail": "f", "error": "E"}
MARGIN = Fraction(1, 20)
ROUNDS = 20
REPLAYS = 2000
VERDICTS = ("PASS", "BLOCK", "INCONCLUSIVE")
OTHER = "-luna"  # at the end of a run or a sample with the small model of the other provider
# The runs of switch.sh, and the samples of their two sides. Both use the new version of a change.
SWITCHES = {
    "sonnet-to-haiku": ("999a09cd-sonnet", "999a09cd"),
    **{
        f"{commit}-terra-to-luna": (f"{commit}-terra", commit + OTHER)
        for commit in ("cb0e7dce", "38a7a7e8", "9072e8e8")
    },
}
TO_LUNA = "-haiku-to-luna"  # at the end of a switch between the providers, added later
JUDGES = ("opinion", "key")
MORE = ("pair", "long-key", "older-opinion", "older-key")  # added later, see judge_more.py
# Student's t for a 95% interval with 9 to 29 degrees of freedom, so for 10 to 30 rounds.
T = dict(
    enumerate(
        (
            *(2.262, 2.228, 2.201, 2.179, 2.160, 2.145, 2.131, 2.120, 2.110, 2.101, 2.093),
            *(2.086, 2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045),
        ),
        start=9,
    )
)
Grades = Mapping[str, str]  # one letter for each round, by case


@dataclass(frozen=True)
class Run:
    """The answers of the old and the new version to the same cases, for the same rounds."""

    old: Grades
    new: Grades

    @property
    def cases(self) -> list[str]:
        return sorted(self.old)

    def rounds(self, grades: Grades) -> list[str]:
        """One text for each round, with the cases in order."""
        return ["".join(letters) for letters in zip(*(grades[c] for c in self.cases), strict=True)]

    @property
    def undone(self) -> Run:
        return Run(self.new, self.old)


@dataclass(frozen=True)
class Loss:
    """The mean loss in points, with its 95% interval."""

    mean: float
    low: float
    high: float


def percent(round_: str) -> float:
    """Percent of right picks among the cases that got an answer."""
    return 100 * round_.count("P") / (len(round_) - round_.count("E"))


def exact_loss(run: Run) -> Fraction:
    right = [
        sum(letters.count("P") for letters in grades.values()) for grades in (run.old, run.new)
    ]
    return Fraction(right[0] - right[1], sum(len(letters) for letters in run.old.values()))


def loss(run: Run) -> Loss:
    """Two separate samples with one number for each launch, its percent of right picks."""
    old, new = ([percent(r) for r in run.rounds(g)] for g in (run.old, run.new))
    mean = fmean(old) - fmean(new)
    # The smaller number of degrees of freedom makes the interval a little too wide.
    half = T[len(old) - 1] * math.sqrt(stdev(old) ** 2 / len(old) + stdev(new) ** 2 / len(new))
    return Loss(mean, mean - half, mean + half)


def spread(run: Run, grades: Grades) -> float:
    """How much the launches vary, as a multiple of what independent cases would give."""
    rounds = run.rounds(grades)
    n, cases = len(rounds), len(run.cases)
    shares = [letters.count("P") / n for letters in grades.values()]
    expected = 100 * math.sqrt(sum(p * (1 - p) for p in shares) * n / (n - 1)) / cases
    return stdev(percent(r) for r in rounds) / expected if expected else 1.0


def increment(old: str, new: str) -> RoundIncrement:
    minus = zero = plus = errored = 0
    for before, after in zip(old, new, strict=True):
        if "E" in before + after:
            errored += 1
        else:
            difference = (after == "P") - (before == "P")
            minus += difference < 0
            zero += difference == 0
            plus += difference > 0
    return RoundIncrement(minus, zero, plus, errored, 0)


def standard_rule(cases: int, margin: Fraction = MARGIN) -> SuiteRule:
    """The rule that compare.sh uses without options, or the same one with another margin.

    ARCI refuses to start with a margin so small that a new version which never differs could not
    get a PASS. Replays may have such a margin.
    """
    stakes = (Fraction(1, 4), Fraction(1, 2))
    errored = default_max_errored_pairs(cases, ROUNDS)
    return SuiteRule(Fraction(1, 20), margin, stakes, cases, ROUNDS, errored)


def decide(rule: SuiteRule, rounds: Iterable[tuple[str, str]]) -> tuple[str, int]:
    """ARCI's verdict on these rounds, and after how many of them."""
    last = walk_rounds(rule, (increment(old, new) for old, new in rounds))[-1]
    return last.verdict.value, last.round


def apart(chance: random.Random, grades: Grades) -> str:
    """A launch whose cases come from different launches, so they do not depend on each other."""
    return "".join(map(chance.choice, grades.values()))


def replay(
    run: Run, seed: str, margin: Fraction = MARGIN, times: int = 1, together: bool = True
) -> tuple[dict[str, float], float]:
    """The share of each verdict, and the launches it takes, if these answers are the truth.

    Every replay draws whole launches of each version at random, and the same one can come again.
    So the true loss is the mean loss of the run, exactly. That is also so if every case comes from
    a launch of its own, and not `together` with the others.
    """
    chance = random.Random(seed)
    old, new = run.rounds(run.old), run.rounds(run.new)
    rule = standard_rule(len(run.cases), margin)
    count: Counter[str] = Counter()
    launches = 0
    for _ in range(times * REPLAYS):
        if together:
            drawn = ((chance.choice(old), chance.choice(new)) for _ in range(ROUNDS))
        else:
            drawn = ((apart(chance, run.old), apart(chance, run.new)) for _ in range(ROUNDS))
        verdict, rounds = decide(rule, drawn)
        count[verdict] += 1
        launches += 1 + 2 * rounds
    total = times * REPLAYS
    return {name: n / total for name, n in count.items()}, launches / total


def wrong(shares: Mapping[str, float], true: Fraction, margin: Fraction = MARGIN) -> float:
    """PASS says that the loss is less than the margin, and BLOCK that it is more."""
    return shares.get("PASS", 0) * (true >= margin) + shares.get("BLOCK", 0) * (true <= margin)


def one_launch_each(run: Run, points: float) -> float:
    """How often one launch of each version shows a drop of more than so many points."""
    old, new = ([percent(r) for r in run.rounds(g)] for g in (run.old, run.new))
    return sum(a - b > points + 1e-9 for a in old for b in new) / (len(old) * len(new))


def judge(verdict: str, true: Loss) -> str:
    """Whether the sample supports a verdict about the margin of 5 points."""
    margin = float(100 * MARGIN)
    if verdict == "PASS":
        return "right" if true.high < margin else "WRONG" if true.low >= margin else "open"
    if verdict == "BLOCK":
        return "right" if true.low > margin else "WRONG" if true.high <= margin else "open"
    return "no verdict to check"


# ---- the records -------------------------------------------------------------------------------


def _grades(files: Iterable[Path], column: str = "outcome") -> dict[str, str]:
    found: defaultdict[str, str] = defaultdict(str)
    for file in files:
        with file.open(encoding="utf-8", newline="") as stream:
            for row in csv.DictReader(stream):
                found[row["task_id"]] += LETTER[row[column]]
    if len({len(letters) for letters in found.values()}) > 1:
        raise SystemExit("a round has other cases than the others")
    return dict(found)


def _write(name: str, header: Sequence[str], rows: Iterable[Sequence[object]]) -> None:
    RESULTS.mkdir(exist_ok=True)
    with (RESULTS / name).open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def collect(runs: Path, samples: Path, more: Path | None = None) -> None:
    verdicts: list[Sequence[object]] = []
    answers: list[Sequence[object]] = []
    for campaign in sorted(path for path in runs.iterdir() if path.is_dir()):
        said = campaign / "verdict.txt"  # ARCI writes the last line at the end
        text = said.read_text(encoding="utf-8") if said.exists() else ""
        found = (x.split()[1] for x in text.splitlines() if x.startswith("VERDICT: "))
        verdict = next(found, "interrupted")
        plan: dict[str, object] = {"margin": "", "max_rounds": ""}  # it ended before the plan
        if (campaign / "plan.json").exists():
            plan = json.loads((campaign / "plan.json").read_text(encoding="utf-8"))
        complete = [
            folder
            for folder in sorted(campaign.glob("round-*"))
            if all((folder / f"{arm}.csv").exists() for arm in ("baseline", "candidate"))
        ]
        verdicts.append((campaign.name, plan["margin"], plan["max_rounds"], verdict, len(complete)))
        for version, arm in (("old", "baseline"), ("new", "candidate")):
            for case, letters in sorted(_grades(r / f"{arm}.csv" for r in complete).items()):
                answers.append((campaign.name, version, case, letters))
    sampled: list[Sequence[object]] = []
    judged: list[Sequence[object]] = []
    broken: list[Sequence[object]] = []
    for sample in sorted(path for path in samples.iterdir() if path.is_dir()):
        broken.append((sample.name, len(list(sample.glob("*.broken-*.stdout")))))
        files = {v: sorted(sample.glob(f"[0-9][0-9][0-9]-{v}.csv")) for v in SIDES}
        opinions = {v: [f.with_suffix(".judged.csv") for f in files[v]] for v in files}
        graded = [file.exists() for side in opinions.values() for file in side]
        if any(graded) and not all(graded):
            print(f"{sample.name}: the judge did not finish, so its grades are left out")
        for version in files:
            for case, letters in sorted(_grades(files[version]).items()):
                sampled.append((sample.name, version, case, letters))
            for judge_ in JUDGES if all(graded) else ():
                for case, letters in sorted(_grades(opinions[version], judge_).items()):
                    judged.append((f"{sample.name} {judge_}", version, case, letters))
    _write("verdicts.csv", ("run", "margin", "max_rounds", "verdict", "rounds"), verdicts)
    _write("runs.csv", ("run", "version", "case", "rounds"), answers)
    _write("samples.csv", ("sample", "version", "case", "rounds"), sampled)
    _write("judged.csv", ("sample", "version", "case", "rounds"), judged)
    _write("broken.csv", ("sample", "launches"), broken)
    others = _more(more, samples) if more else []
    _write("judged-more.csv", ("sample", "version", "case", "rounds"), others)


def sides(name: str) -> tuple[tuple[str, str], tuple[str, str]]:
    """The folder and the version of the two sides of a comparison."""
    if name in SWITCHES:
        before, after = SWITCHES[name]
        return (before, "new"), (after, "new")
    if name.endswith(TO_LUNA):
        commit = name.removesuffix(TO_LUNA)
        return (commit, "new"), (commit + OTHER, "new")
    return (name, "old"), (name, "new")


def _more(folder: Path, samples: Path) -> list[Sequence[object]]:
    """The grades of judge_more.py. It leaves out what the judge did not grade in full."""
    rows: list[Sequence[object]] = []
    names = sorted(path.name for path in samples.iterdir() if path.is_dir())
    for name in [*names, *SWITCHES, *later()]:
        launches = {
            version: [
                file.name[:3]
                for file in sorted((samples / sample).glob(f"[0-9][0-9][0-9]-{side}.csv"))
            ]
            for version, (sample, side) in zip(SIDES, sides(name), strict=True)
        }
        both = [number for number in launches["old"] if number in launches["new"]]
        for way in MORE if name in names else ("pair",):
            wanted = dict.fromkeys(SIDES, both) if way == "pair" else launches
            files = {v: [folder / name / f"{n}-{v}.{way}.csv" for n in wanted[v]] for v in SIDES}
            if not all(file.exists() for side in files.values() for file in side):
                print(f"{name}: `{way}` did not finish, so its grades are left out")
                continue
            for version in SIDES:
                for case, letters in sorted(_grades(files[version]).items()):
                    rows.append((f"{name} {way}", version, case, letters))
    return rows


def load(name: str) -> dict[str, Run]:
    found: defaultdict[str, dict[str, dict[str, str]]] = defaultdict(lambda: {"old": {}, "new": {}})
    with (RESULTS / f"{name}.csv").open(encoding="utf-8", newline="") as stream:
        for key, version, case, letters in list(csv.reader(stream))[1:]:
            found[key][version][case] = letters
    return {key: Run(both["old"], both["new"]) for key, both in found.items()}


def verdicts() -> dict[str, dict[str, str]]:
    with (RESULTS / "verdicts.csv").open(encoding="utf-8", newline="") as stream:
        return {row["run"]: row for row in csv.DictReader(stream)}


def broken() -> int:
    """How many launches of the samples broke off and were made again."""
    with (RESULTS / "broken.csv").open(encoding="utf-8", newline="") as stream:
        return sum(int(row["launches"]) for row in csv.DictReader(stream))


def runs_of(name: str) -> list[str]:
    """A run that was made again has the same name with .2 at its end."""
    return sorted(run for run in verdicts() if run.split(".")[0] == name)


def commits() -> list[str]:
    with (HERE / "changes.csv").open(encoding="utf-8", newline="") as stream:
        return [row["commit"][:8] for row in csv.DictReader(stream)]


def later() -> list[str]:
    """The switches between the providers: every change that OpenAI can take."""
    with (HERE / "changes.csv").open(encoding="utf-8", newline="") as stream:
        few = [row for row in csv.DictReader(stream) if int(row["tools"]) <= 128]
    return [row["commit"][:8] + TO_LUNA for row in few]


def references(judge_: str = "", file: str = "judged") -> dict[str, Run]:
    """The samples by the name of the run that they check, with the exact grades or a judge's.

    They have the rounds that both sides have. With fewer than 10, a sample says nothing.
    """
    names = [commit + model for model in ("", OTHER) for commit in commits()]
    return _compared([*names, *SWITCHES], judge_, file)


def providers(judge_: str = "", file: str = "judged") -> dict[str, Run]:
    """The same for the switches between the providers. They came later, so they stand apart."""
    return _compared(later(), judge_, file)


def _compared(names: Iterable[str], judge_: str, file: str) -> dict[str, Run]:
    samples = load("samples")
    if judge_:
        samples = {
            name.removesuffix(f" {judge_}"): run
            for name, run in load(file).items()
            if name.endswith(f" {judge_}")
        }
    found: dict[str, Run] = {}
    for name in names:
        (before, old), (after, _) = sides(name)
        if name in samples:
            found[name] = samples[name]
        elif judge_ == "pair":  # its grades are only about the two sides that it compared
            continue
        elif before in samples and after in samples:
            found[name] = Run(getattr(samples[before], old), samples[after].new)
    return _whole(found)


def _whole(found: dict[str, Run]) -> dict[str, Run]:
    for name, run in list(found.items()):
        rounds = min(len(letters) for side in (run.old, run.new) for letters in side.values())
        old, new = ({c: letters[:rounds] for c, letters in s.items()} for s in (run.old, run.new))
        found[name] = Run(old, new)
        if rounds < 10:
            del found[name]
    return found


# ---- the tables --------------------------------------------------------------------------------


def summary_table() -> list[str]:
    """What came out of each run of the README. The first verdict of a comparison counts."""
    said, samples = verdicts(), references() | providers()
    luna = [name.removesuffix(TO_LUNA) + OTHER for name in later()]
    switches = list(SWITCHES)
    parts = {
        "1": ("the changes, Claude Haiku 5.5", commits()),
        "2": ("Sonnet to Haiku", switches[:1]),
        "4": ("the newest changes, Claude Sonnet 5.6", [f"{c}-sonnet" for c in commits()]),
        "5": ("13 changes, GPT-6 Luna", luna),
        "6": ("Terra to Luna", switches[1:]),
        "9": ("Haiku to Luna, added later", later()),
    }
    lines = [
        "| Run | What | Comparisons | PASS | BLOCK | INCONCLUSIVE | Right | Wrong | Open |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for number, (what, names) in parts.items():
        found: Counter[str] = Counter()
        for name in names:
            first = next((r for r in runs_of(name) if said[r]["verdict"] in VERDICTS), None)
            if first:
                verdict = said[first]["verdict"]
                found.update(["all", verdict])
                if name in samples:
                    found.update(["checked", judge(verdict, loss(samples[name]))])
        cells = [found[key] for key in ("all", *VERDICTS)]
        checked = [found[key] if found["checked"] else "" for key in ("right", "WRONG", "open")]
        lines.append(f"| {number} | {what} | {' | '.join(map(str, [*cells, *checked]))} |")
    return lines


def verdict_table(samples: Mapping[str, Run] | None = None) -> list[str]:
    said, answers = verdicts(), load("runs")
    lines = [
        "| Change | Cases | Verdict | Rounds | Old | New | Loss in the sample | The verdict is |",
        "|---|---:|---|---:|---:|---:|---:|---|",
    ]
    for name, sample in (references() if samples is None else samples).items():
        true = loss(sample)
        interval = f"{true.mean:+.1f} ({true.low:+.1f} to {true.high:+.1f})"
        old, new = (fmean(map(percent, sample.rounds(g))) for g in (sample.old, sample.new))
        if (rounds := len(sample.rounds(sample.old))) != 30:
            interval += f" in {rounds} rounds"
        weak = " (under half)" if old < 50 else ""
        for run in runs_of(name):
            if run in answers and answers[run].cases != sample.cases:
                raise SystemExit(f"the run {run} has other cases than its sample")
            verdict = said[run]["verdict"]
            lines.append(
                f"| `{run}` | {len(sample.cases)} | {verdict} | {said[run]['rounds']} "
                f"| {old:.1f}%{weak} | {new:.1f}% | {interval} | {judge(verdict, true)} |"
            )
    return lines


def later_table() -> list[str]:
    """The switches that came later, checked in the same way.

    The first 10 rounds of the samples gave the idea for these runs, so the last column leaves them
    out.
    """
    samples = providers()
    lines = verdict_table(samples)
    if len(lines) == 2:
        return []
    lines[0] += " Loss without the first 10 rounds |"
    lines[1] += "---:|"
    for number, line in enumerate(lines[2:], start=2):
        run = samples[line.split("`")[1].split(".")[0]]
        old, new = ({c: x[10:] for c, x in side.items()} for side in (run.old, run.new))
        rest = Run(old, new)
        true = loss(rest) if len(rest.rounds(old)) >= 10 else None
        seen = f"{true.mean:+.1f} ({true.low:+.1f} to {true.high:+.1f})" if true else ""
        lines[number] += f" {seen} |"
    if missing := [name for name in later() if not runs_of(name)]:
        lines += ["", f"Not run: {', '.join(f'`{name}`' for name in missing)}."]
    return lines


def replay_row(name: str, run: Run) -> str:
    shares, launches = replay(run, name)
    true = exact_loss(run)
    return (
        f"| `{name}` | {float(100 * true):+.2f} "
        + "".join(f"| {shares.get(verdict, 0):.1%} " for verdict in VERDICTS)
        + f"| {wrong(shares, true):.1%} | {launches:.0f} "
        + f"| {one_launch_each(run, 0):.0%} | {one_launch_each(run, 5):.0%} |"
    )


def replay_table() -> list[str]:
    lines = [
        "| Replays of | Loss | PASS | BLOCK | INCONCLUSIVE | Wrong | Launches | Lower | Over 5 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, sample in (references() | providers()).items():
        lines.append(replay_row(name, sample))
        lines.append(replay_row(f"{name} undone", sample.undone))
    return lines


def margin_table() -> list[str]:
    """The hardest test: the loss is the margin, so PASS and BLOCK are both wrong."""
    lines = ["| Replays of | Loss and margin | Wrong PASS | Wrong BLOCK |", "|---|---:|---:|---:|"]
    for title, samples in (("the plan", references()), ("the later switches", providers())):
        passes: list[float] = []
        blocks: list[float] = []
        for name, run in samples.items():
            if exact_loss(run) < 0:
                name, run = f"{name} undone", run.undone
            if not (margin := exact_loss(run)):
                lines.append(f"| `{name}` | 0 | | |")
                continue
            shares, _ = replay(run, f"{name} at its own loss", margin)
            passes.append(shares.get("PASS", 0))
            blocks.append(shares.get("BLOCK", 0))
            points = float(100 * margin)
            lines.append(f"| `{name}` | {points:.2f} | {passes[-1]:.1%} | {blocks[-1]:.1%} |")
        if passes:
            means = f"{fmean(passes):.2%} | {fmean(blocks):.2%}"
            lines.append(f"| Average of {title} | | {means} |")
    return lines


def together_table(names: Sequence[str]) -> list[str]:
    """How much of the wrong verdicts at the hardest point comes from cases that change together."""
    lines = [
        "| Replays of | Old varies | New varies | Drawn as | Wrong PASS | Wrong BLOCK |",
        "|---|---:|---:|---|---:|---:|",
    ]
    samples = references() | providers()
    for name in names:
        run = samples[name]
        if not exact_loss(run):
            raise SystemExit(f"{name} has no loss, so there is no hardest point")
        if exact_loss(run) < 0:
            name, run = f"{name} undone", run.undone
        varies = " | ".join(f"{spread(run, side):.2f}" for side in (run.old, run.new))
        for together, drawn in ((True, "whole launches"), (False, "single cases")):
            shares, _ = replay(run, f"{name}, {drawn}", exact_loss(run), 10, together)
            lines.append(
                f"| `{name}` | {varies} | {drawn} "
                f"| {shares.get('PASS', 0):.2%} | {shares.get('BLOCK', 0):.2%} |"
            )
    return lines


def agreement(exact: Run, judged: Run) -> Counter[tuple[str, str]]:
    """How often each pair of an exact grade and a judge's grade comes up."""
    return Counter(
        pair
        for ours, theirs in ((exact.old, judged.old), (exact.new, judged.new))
        for case in ours
        for pair in zip(ours[case], theirs[case], strict=True)
    )


def judge_table(compared: Callable[..., dict[str, Run]] = references) -> list[str]:
    """What the loss and ARCI's verdict would be with the grades of the two judges."""
    exact, judged = compared(), {judge_: compared(judge_) for judge_ in JUDGES}
    lines = [
        "| Sample | Loss | with `opinion` | with `key` | Verdict | with `opinion` | with `key` |",
        "|---|---:|---:|---:|---|---|---|",
    ]
    totals: dict[str, Counter[tuple[str, str]]] = {judge_: Counter() for judge_ in JUDGES}
    missing = [name for name in exact if any(name not in found for found in judged.values())]
    for name, run in exact.items():
        if name in missing:
            continue
        graded = [run, *(judged[judge_][name] for judge_ in JUDGES)]
        for judge_ in JUDGES:
            totals[judge_] += agreement(run, judged[judge_][name])
        losses = [f"{loss(one).mean:+.1f}" for one in graded]
        said = [sample_verdict(one) for one in graded]
        lines.append(f"| `{name}` | {' | '.join([*losses, *said])} |")
    for judge_, count in totals.items():
        right, wrong_ = (sum(count[letter, other] for other in "Pf") for letter in "Pf")
        if right and wrong_ and compared is references:  # the switches have the same answers
            lines += [
                "",
                f"`{judge_}` calls {count['P', 'P'] / right:.1%} of the right picks right and "
                f"{count['f', 'f'] / wrong_:.1%} of the wrong ones wrong.",
            ]
    if missing:
        lines += ["", f"Not graded in full by the judge: {', '.join(missing)}."]
    return lines


def sample_verdict(run: Run) -> str:
    """ARCI's verdict on the first rounds of a sample."""
    first = list(zip(run.rounds(run.old), run.rounds(run.new), strict=True))[:ROUNDS]
    verdict, _ = decide(standard_rule(len(run.cases)), first)
    return "too short" if verdict == "INCONCLUSIVE" and len(first) < ROUNDS else verdict


def ways_table(compared: Callable[..., dict[str, Run]] = references) -> list[str]:
    """All ways to judge in one table, with the four that came later.

    `pair` compares two answers and grades none of them, so it cannot agree with an exact grade.
    "1 point shows as" is the slope of the line through 0 that lies closest to the losses.
    """
    if not load("judged-more"):
        return []
    exact = compared()
    lines = [
        "| Way | Samples | Right called right | Wrong called wrong | Distance of the loss "
        "| 1 point shows as | Same verdict | PASS in place of BLOCK | BLOCK in place of PASS |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for way in (*JUDGES, *MORE):
        judged = compared(way, "judged" if way in JUDGES else "judged-more")
        both = {
            name: (run, judged[name])
            for name, run in exact.items()
            if name in judged
            and len(run.rounds(run.old)) == len(judged[name].rounds(judged[name].old))
        }
        if not both:
            continue
        count = sum((agreement(*pair) for pair in both.values()), Counter[tuple[str, str]]())
        right, wrong_ = (sum(count[letter, other] for other in "Pf") for letter in "Pf")
        shares = ["", ""]
        if way != "pair" and right and wrong_:
            shares = [f"{count['P', 'P'] / right:.1%}", f"{count['f', 'f'] / wrong_:.1%}"]
        seen = [(loss(run).mean, loss(other).mean) for run, other in both.values()]
        away = fmean(abs(true - other) for true, other in seen)
        size = sum(true * true for true, _ in seen)
        slope = f"{sum(true * other for true, other in seen) / size:.2f}" if size else ""
        said = Counter((sample_verdict(run), sample_verdict(other)) for run, other in both.values())
        same = sum(n for (ours, theirs), n in said.items() if ours == theirs)
        lines.append(
            f"| `{way}` | {len(both)} | {' | '.join(shares)} | {away:.1f} | {slope} "
            f"| {same} | {said['BLOCK', 'PASS']} | {said['PASS', 'BLOCK']} |"
        )
    return lines


def other_table() -> list[str]:
    said, runs, checked = verdicts(), load("runs"), references() | providers()
    lines = ["| Run | Margin | Verdict | Rounds | Old | New |", "|---|---:|---|---:|---:|---:|"]
    for name, row in said.items():
        if name.split(".")[0] in checked:
            continue
        shares = ["", ""]
        if name in runs:
            run = runs[name]
            shares = [f"{fmean(map(percent, run.rounds(g))):.1f}%" for g in (run.old, run.new)]
        margin = f"{float(100 * Fraction(row['margin'])):g} points" if row["margin"] else ""
        lines.append(
            f"| `{name}` | {margin} | {row['verdict']} "
            f"| {row['rounds']} "
            f"| {shares[0]} | {shares[1]} |"
        )
    return lines


def drift(samples: Mapping[str, Run]) -> list[float]:
    """How many points more right picks each version has in its run than in its sample."""
    runs, said, found = load("runs"), verdicts(), list[float]()
    for name, sample in samples.items():
        for run in [run for run in runs_of(name) if said[run]["verdict"] in VERDICTS][:1]:
            for ours, theirs in ((runs[run].old, sample.old), (runs[run].new, sample.new)):
                shares = (runs[run].rounds(ours), sample.rounds(theirs))
                found.append(fmean(map(percent, shares[0])) - fmean(map(percent, shares[1])))
    return found


def conditions() -> list[str]:
    """Whether the answers look like the ones that ARCI's promise is made for."""
    checked = references()
    spreads = [spread(run, side) for run in checked.values() for side in (run.old, run.new)]
    lines = [f"- {broken()} launches of the samples broke off and were made again."]
    if spreads:
        lines.append(
            f"- The launches of a version vary {fmean(spreads):.2f} times as much as independent "
            f"cases would, from {min(spreads):.2f} to {max(spreads):.2f}."
        )
    for title, samples in (("the plan", checked), ("run 9", providers())):
        if points := drift(samples):
            lines.append(
                f"- The runs of {title} with a verdict have {fmean(points):+.2f} points more right "
                f"picks than the samples on average, from {min(points):+.1f} to {max(points):+.1f}."
            )
    return lines


WORDS = """\
- Losses are in points, with their 95% interval. A minus means that the new version was better.
- **Lower, over 5:** how often one launch of each version shows a lower share of right picks for the
  new version, and how often one that is more than 5 points lower.
- **Launches:** how many ARCI needs on average, for both versions together.
- **Distance of the loss:** how far the judge's loss is from the exact one on average, in points.
- **1 point shows as:** the slope of the straight line through 0 that lies closest to the judge's
  losses, drawn over the exact ones. Gains count too."""

TABLES = {
    "In short": summary_table,
    "Verdicts that a sample can check": verdict_table,
    "The switches between the providers, added later": later_table,
    "Runs without a sample": other_table,
    "The conditions": conditions,
    "Replays of each change as it was, and undone": replay_table,
    "Replays at the hardest point": margin_table,
    "The two ways to judge": judge_table,
    "The two ways to judge, for the switches between the providers": partial(
        judge_table, providers
    ),
    "All ways to judge": ways_table,
    "All ways to judge, for the switches between the providers": partial(ways_table, providers),
}


def main(argv: Sequence[str]) -> None:
    if len(argv) in (3, 4) and argv[0] == "collect":
        collect(*map(Path, argv[1:]))
    elif list(argv) == ["show"]:
        print("# All tables of the study\n")
        print("`report.py show` makes this page from the files next to it.\n")
        print(WORDS)
        for title, table in TABLES.items():
            if lines := table():
                print(f"\n## {title}\n", *lines, sep="\n", flush=True)
    elif argv[1:] and argv[0] == "together":
        print("\n".join(together_table(argv[1:])))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
