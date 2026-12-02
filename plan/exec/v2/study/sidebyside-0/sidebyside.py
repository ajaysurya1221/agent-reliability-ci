"""Compare B1's margin rules on the paired outcomes of check-change campaigns."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import sys
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from fractions import Fraction
from pathlib import Path
from random import Random

sys.dont_write_bytecode = True

from rivals_b1 import (  # noqa: E402
    Counts,
    bootstrap_interval,
    classify,
    cs_gate,
    cs_width,
    tango_interval,
)

UNDECIDED = "INCONCLUSIVE"
Interval = tuple[float | Fraction, float | Fraction]


@dataclass
class Estimate:
    interval: Interval | None
    verdict: str


@dataclass
class Round:
    round: int
    pairs: int  # Cumulative non-errored pairs.
    minus: int
    zero: int
    plus: int
    errored: int
    arci: str
    tango: Estimate
    bootstrap: Estimate
    cs_interval: Interval | None


@dataclass
class FixedRule:
    same_data: str
    first_decided_round: int | None
    first_verdict: str | None
    stable: bool | None
    differing_rounds: list[int]
    agrees_with_arci: bool | None


@dataclass
class Stop:
    verdict: str
    round: int


@dataclass
class CSStop(Stop):
    pairs: int
    agrees_with_arci: bool | None


@dataclass
class Campaign:
    label: str
    path: str
    tasks: int
    margin: Fraction
    arci: Stop
    confidence_sequence: CSStop
    tango: FixedRule
    bootstrap: FixedRule
    all_ties_floor_pairs: int
    all_ties_floor_rounds: int
    arci_all_ties_round: int | None
    registered_cap: int | None
    rounds: list[Round]


@dataclass
class FixedLook:
    label: str
    round: int | None
    verdict: str | None
    data_short: bool | None


@dataclass
class Group:
    n_star: int | None
    fixed_cost_rounds: int | None
    arci_cost_rounds: int
    cap_cost_rounds: int | None
    campaigns: list[FixedLook]


def read_outcomes(path: Path) -> dict[str | int, object]:
    outcomes: dict[str | int, object] = {}
    with path.open(encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            try:
                row = json.loads(line)
                task = row["task_id"]
                if type(task) not in (str, int):
                    raise ValueError("expected a string or integer task_id")
                if task in outcomes:
                    raise ValueError(f"duplicate task_id {task!r}")
                outcomes[task] = row["outcome"]
            except (KeyError, TypeError, ValueError) as exc:
                raise ValueError(f"{path}:{line_number}: {exc}") from exc
    return outcomes


def outcome_file(folder: Path, side: str) -> Path:
    """A reader campaign (Claude plugin eval) keeps only ARCI's snapshot of each side's outcomes."""
    plain = folder / f"{side}.jsonl"
    return plain if plain.is_file() else folder / f"{side}.snapshot.jsonl"


def read_round(folder: Path) -> tuple[Counts, int]:
    old, new = (read_outcomes(outcome_file(folder, side)) for side in ("baseline", "candidate"))
    if old.keys() != new.keys():
        raise ValueError(f"{folder}: baseline and candidate task sets differ")
    neither = plus = minus = both = errored = 0
    for task, baseline in old.items():
        candidate = new[task]
        if baseline not in ("pass", "fail") or candidate not in ("pass", "fail"):
            errored += 1
        elif baseline == "pass" and candidate == "pass":
            both += 1
        elif baseline == "pass":
            minus += 1
        elif candidate == "pass":
            plus += 1
        else:
            neither += 1
    return Counts(neither, plus, minus, both), errored


def read_margin(folder: Path) -> Fraction:
    rule = (folder / "rule.yaml").read_text(encoding="utf-8")
    margins = re.findall(r"^[ \t]*margin:[ \t]*(1/10|1/20)[ \t]*(?:#[^\n]*)?$", rule, re.M)
    if len(margins) != 1:
        raise ValueError(f"{folder}/rule.yaml: expected one margin of 1/10 or 1/20")
    return Fraction(margins[0])


def estimates(
    label: str, k: int, plus: int, minus: int, n: int, target: Fraction
) -> tuple[Estimate, Estimate, Interval | None]:
    if n == 0:
        return Estimate(None, UNDECIDED), Estimate(None, UNDECIDED), None
    lower, upper = tango_interval(plus, minus, n)
    seed = hashlib.sha256(f"sidebyside-0|{label}|{k}|bootstrap".encode("ascii")).digest()
    bootstrap = bootstrap_interval(plus, minus, n, Random(int.from_bytes(seed, "big")))
    mean = (plus - minus) / n
    width = cs_width(n)
    return (
        Estimate((round(lower, 6), round(upper, 6)), classify(lower, upper, float(target))),
        Estimate(bootstrap, classify(*bootstrap, target)),
        (round(mean - width, 6), round(mean + width, 6)),
    )


def summarize(verdicts: list[str], arci: str) -> FixedRule:
    same_data = verdicts[-1]
    agrees = None if arci == UNDECIDED else same_data == arci
    for k, verdict in enumerate(verdicts, 1):
        if verdict != UNDECIDED:
            differs = [i for i, v in enumerate(verdicts[k:], k + 1) if v != verdict]
            return FixedRule(same_data, k, verdict, not differs, differs, agrees)
    return FixedRule(same_data, None, None, None, [], agrees)


def analyze(label: str, path: str) -> Campaign:
    folder = Path(path)
    margin = read_margin(folder)
    last = max(
        (
            int(m[1])
            for file in folder.glob("round-*/decision.json")
            if (m := re.fullmatch(r"round-([0-9]{3,})", file.parent.name)) and file.is_file()
        ),
        default=0,
    )
    if not last:
        raise ValueError(f"{path}: no completed round")
    decision = folder / f"round-{last:03d}" / "decision.json"
    history = json.loads(decision.read_text(encoding="utf-8"))["history"]
    if (
        not isinstance(history, list)
        or len(history) != last
        or any(
            type(entry["round"]) is not int or entry["round"] != k
            for k, entry in enumerate(history, 1)
        )
    ):
        raise ValueError(f"{decision}: expected history rounds 1..{last} in order")

    rounds: list[Round] = []
    samples: list[Counts] = []
    minus = zero = plus = errored = tasks = 0
    for k, entry in enumerate(history, 1):
        source = folder / f"round-{k:03d}"
        counts, errors = read_round(source)
        size = sum(counts) + errors
        if k == 1:
            tasks = size
        if not tasks or size != tasks:
            raise ValueError(f"{source}: measure 6 requires a constant, positive task count")
        samples.append(counts)
        minus += counts.minus
        zero += counts.neither + counts.both
        plus += counts.plus
        errored += errors
        actual = {"minus": minus, "zero": zero, "plus": plus, "errored": errored}
        recorded = entry["counts"]
        for key, count in actual.items():
            if type(recorded.get(key)) is not int or recorded[key] != count:
                raise ValueError(
                    f"{source}: {key} mismatch: paired data {count}, history {recorded.get(key)!r}"
                )
        n = minus + zero + plus
        tango, bootstrap, cs = estimates(label, k, plus, minus, n, -margin)
        rounds.append(
            Round(k, n, minus, zero, plus, errored, entry["verdict"], tango, bootstrap, cs)
        )

    # B1's intervals need a positive sample size. Leading error-only rounds have no look.
    leading_empty = next((i for i, row in enumerate(rounds) if row.pairs), last)
    stop = cs_gate(samples[leading_empty:], float(-margin))
    cs_round = (
        last
        if stop.verdict == UNDECIDED
        else next(row.round for row in rounds if row.pairs == stop.pairs)
    )
    arci = rounds[-1].arci
    cs_agrees = None if arci == UNDECIDED else stop.verdict == arci

    floor = 0
    probability = Fraction(1)
    while probability > Fraction(1, 40):
        probability *= 1 - margin
        floor += 1
    cap = re.search(
        r"^max_rounds:[ \t]*([0-9]+)[ \t]*$",
        (folder / "rule.yaml").read_text(encoding="utf-8"),
        re.M,
    )
    verdict_text = (folder / "verdict.txt").read_text(encoding="utf-8")
    ties = re.search(r"^[ \t]*PASS with all ties: round ([0-9]+)\.", verdict_text, re.M)
    return Campaign(
        label,
        path,
        tasks,
        margin,
        Stop(arci, last),
        CSStop(stop.verdict, cs_round, stop.pairs, cs_agrees),
        summarize([row.tango.verdict for row in rounds], arci),
        summarize([row.bootstrap.verdict for row in rounds], arci),
        floor,
        (floor + tasks - 1) // tasks,
        int(ties[1]) if ties else None,
        int(cap[1]) if cap else None,
        rounds,
    )


def group_measure(campaigns: list[Campaign]) -> Group:
    first = [c.tango.first_decided_round for c in campaigns if c.arci.verdict in ("PASS", "BLOCK")]
    n_star = max((k for k in first if k is not None), default=None) if None not in first else None
    looks: list[FixedLook] = []
    for c in campaigns:
        if n_star is None:
            looks.append(FixedLook(c.label, None, None, None))
        else:
            k = min(n_star, c.arci.round)
            looks.append(FixedLook(c.label, k, c.rounds[k - 1].tango.verdict, k < n_star))
    cost = None if n_star is None else n_star * len(campaigns)
    caps = [c.registered_cap for c in campaigns]
    cap_cost = None if None in caps else sum(k for k in caps if k is not None)
    return Group(n_star, cost, sum(c.arci.round for c in campaigns), cap_cost, looks)


def cell(value: object) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value).replace("\\", "\\\\").replace("|", "\\|")


def table(caption: str, headers: str, rows: Iterable[Sequence[object]]) -> str:
    columns = headers.split("|")
    lines = [
        caption,
        "",
        "| " + " | ".join(columns) + " |",
        "| " + " | ".join(["---"] * len(columns)) + " |",
    ]
    lines.extend("| " + " | ".join(map(cell, row)) + " |" for row in rows)
    return "\n".join(lines)


def interval_text(bounds: Interval | None) -> str | None:
    return None if bounds is None else f"[{bounds[0]}, {bounds[1]}]"


def markdown(campaigns: list[Campaign], groups: dict[str, Group]) -> str:
    sections = [
        table(
            "Campaign overview. In B1 simulations at the margin, Tango and bootstrap narrowly "
            "missed the calibration bar, and the confidence sequence rarely decided.",
            "Group/label|Tasks|Margin|ARCI|R|Confidence sequence|CS round|Tango at R|"
            "Tango first round|Tango first verdict|Stable (Tango)|Bootstrap at R|"
            "Bootstrap first round|Bootstrap first verdict|Stable (bootstrap)|"
            "All-ties floor (rounds)|ARCI all-ties round|Registered cap",
            (
                (
                    c.label,
                    c.tasks,
                    c.margin,
                    c.arci.verdict,
                    c.arci.round,
                    c.confidence_sequence.verdict,
                    c.confidence_sequence.round,
                    c.tango.same_data,
                    c.tango.first_decided_round,
                    c.tango.first_verdict,
                    c.tango.stable,
                    c.bootstrap.same_data,
                    c.bootstrap.first_decided_round,
                    c.bootstrap.first_verdict,
                    c.bootstrap.stable,
                    c.all_ties_floor_rounds,
                    c.arci_all_ties_round,
                    c.registered_cap,
                )
                for c in campaigns
            ),
        )
    ]
    for name, g in groups.items():
        sections.append(
            table(
                f"{name} — one Tango size chosen in hindsight from observations through R.",
                "Group/label|N*|Fixed cost (rounds)|ARCI cost (rounds)|Sum of caps (rounds)|"
                "Observed round|Tango|Data short",
                (
                    (
                        look.label,
                        g.n_star,
                        g.fixed_cost_rounds,
                        g.arci_cost_rounds,
                        g.cap_cost_rounds,
                        look.round,
                        look.verdict,
                        look.data_short,
                    )
                    for look in g.campaigns
                ),
            )
        )
    for c in campaigns:
        sections.append(
            table(
                f"{c.label} — cumulative pairs through each round.",
                "k|Pairs|Minus|Zero|Plus|Errored|ARCI|Tango interval|Tango|"
                "Bootstrap interval|Bootstrap|CS interval",
                (
                    (
                        r.round,
                        r.pairs,
                        r.minus,
                        r.zero,
                        r.plus,
                        r.errored,
                        r.arci,
                        interval_text(r.tango.interval),
                        r.tango.verdict,
                        interval_text(r.bootstrap.interval),
                        r.bootstrap.verdict,
                        interval_text(r.cs_interval),
                    )
                    for r in c.rounds
                ),
            )
        )
    return "\n\n".join(sections) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("campaign", nargs="+", metavar="GROUP/LABEL=CAMPAIGN_DIR")
    args = parser.parse_args()
    campaigns: list[Campaign] = []
    grouped: dict[str, list[Campaign]] = {}
    labels: set[str] = set()
    for spec in args.campaign:
        label, _, path = spec.partition("=")
        group, _, name = label.partition("/")
        if not (group and name and path and label.isascii()) or any(ord(ch) < 32 for ch in label):
            parser.error(f"expected ASCII GROUP/LABEL=CAMPAIGN_DIR, got {spec!r}")
        if label in labels:
            parser.error(f"duplicate campaign label: {label}")
        labels.add(label)
        try:
            campaign = analyze(label, path)
        except (OSError, KeyError, TypeError, ValueError) as exc:
            parser.exit(1, f"{label} ({path}): {exc}\n")
        campaigns.append(campaign)
        grouped.setdefault(group, []).append(campaign)
    groups = {name: group_measure(members) for name, members in grouped.items()}
    script = Path(__file__)
    result = {
        "python_version": platform.python_version(),
        "sha256": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (script, script.with_name("rivals_b1.py"))
        },
        "campaigns": [asdict(c) for c in campaigns],
        "groups": {name: asdict(data) for name, data in groups.items()},
    }
    data = json.dumps(result, sort_keys=True, indent=1, default=str) + "\n"
    report = markdown(campaigns, groups)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "results.json").write_text(data, encoding="utf-8")
    (args.out / "results.md").write_text(report, encoding="utf-8")


if __name__ == "__main__":
    main()
