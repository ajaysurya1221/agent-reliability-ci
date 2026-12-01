"""Descriptive Live-2 replays on recorded, ordered outcome snapshots."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import NotRequired, TypedDict, cast

HERE = Path(__file__).resolve().parent
STUDY = Path("plan/exec/v2/study")
CAP = 80
ENV = Path("/private/var/tmp/arci-live2-recountB/env")
RC = ENV / "arci-rc/bin/arci"
RELEASE = ENV / "arci-3.0.0/bin/arci"
LIVE1 = ("G-CONTROL", "G-SUBTLE", "G-MIXED", "Claude")
LIVE2 = ("G-PLANTED", "Q9-FLOOR", "G-MIXED-CRIT", *(f"Q4-NULL-{i:02}" for i in range(1, 13)))
CODES = {"PASS": 0, "BLOCK": 1, "INCONCLUSIVE": 2, "ERROR": 3}


@dataclass(frozen=True)
class Replay:
    label: str
    released: bool = False

    @property
    def campaign(self) -> Path:
        if self.label == "Claude":
            return STUDY / "live-1/evidence/claude/campaign"
        study = "live-1" if self.label in LIVE1 else "live-2"
        return STUDY / study / "evidence/campaigns" / self.label / "campaign"

    @property
    def program(self) -> Path:
        return RELEASE if self.released else RC

    @property
    def name(self) -> str:
        return "3.0.0 default" if self.released else "3.5.0 RC round"

    @property
    def floor(self) -> str | None:
        return "4/5" if self.label == "Q9-FLOOR" and not self.released else None

    @property
    def critical(self) -> list[str]:
        return ["live1-1010"] if self.label == "G-MIXED-CRIT" and not self.released else []


# Run inside the selected distribution. These are the inventory validation,
# registration and serialization steps used by that package's check-change.
BUILD = """
import json, sys
from arci.outcomes import rule_from_inventory

tasks, cap, released, floor, critical = json.load(sys.stdin)
if released:
    base = rule_from_inventory(tasks, max_rounds=cap)
else:
    from arci.change import outcome_rule_fields
    from arci.change_rule import extend_rule, rule_fields
    base = rule_from_inventory(tasks, outcome_rule_fields, max_rounds=cap)
registered = base.model_copy(update={"fixed_before_runs": True})
if released:
    fields = registered.model_dump(mode="json", exclude_none=True)
else:
    fields = rule_fields(extend_rule(registered, "round", floor, critical, None))
print(json.dumps(fields, indent=2))
"""


class Rule(TypedDict):
    schema_version: str
    tasks: list[str]
    max_rounds: int
    max_errored_pairs: int
    alpha: str
    margin: str
    cluster: NotRequired[str]
    floor: NotRequired[str | None]
    critical: NotRequired[list[str]]
    critical_margin: NotRequired[str]


def build_rule(spec: Replay, tasks: list[str], destination: Path) -> Rule:
    proc = subprocess.run(
        [spec.program.with_name("python"), "-IB", "-c", BUILD],
        input=json.dumps([tasks, CAP, spec.released, spec.floor, spec.critical]),
        text=True,
        capture_output=True,
        check=True,
    )
    rule = cast(Rule, json.loads(proc.stdout))
    destination.write_text(proc.stdout, encoding="utf-8")  # JSON is valid YAML.
    return rule


def stop(available: int, evaluate: Callable[[int], str]) -> tuple[int, str]:
    if available < 1:
        raise ValueError("no recorded rounds")
    for number in range(1, min(available, CAP) + 1):
        verdict = evaluate(number)
        if verdict not in CODES:
            raise ValueError(f"unexpected verdict {verdict}")
        if verdict != "INCONCLUSIVE":
            return number, verdict
    if available >= CAP:
        return CAP, "INCONCLUSIVE at the cap"
    return available, f"undecided through round {available}"


class Component(TypedDict):
    crossed: bool


class CriticalComponent(Component):
    task_id: str


class Look(TypedDict, total=False):
    round: int
    verdict: str
    main_pass: Component
    main_block: Component
    floor_pass: Component | None
    floor_block: Component | None
    critical_block: list[CriticalComponent]
    pass_crossed: bool
    block_crossed: bool


class TaskCounts(TypedDict):
    counts: dict[str, int]


class Source(TypedDict):
    arm: str
    path: str
    rounds: list[int]
    sha256: str


class Decision(TypedDict):
    inputs: list[Source]
    tasks: list[TaskCounts]
    last_round_evaluated: int
    stopped_at_round: int
    rounds_supplied: int
    previous_sha256: str | None
    record_sha256: str
    verdict: str
    exit_code: int
    reasons: list[str]
    rule: Rule
    history: list[Look]


class Plan(TypedDict):
    tasks: list[str]


class Summary(TypedDict):
    campaign: str
    source: str
    replayed_rule: str
    rule: Rule
    evaluation: str
    verdict: str
    result: str
    round: int
    crossed_components: list[str]
    errored_pairs: int
    original_verdict: str
    original_round: int


def crossings(look: Look) -> list[str]:
    names: list[str] = []
    for name, component in (
        ("main PASS", look.get("main_pass")),
        ("main BLOCK", look.get("main_block")),
        ("floor PASS", look.get("floor_pass")),
        ("floor BLOCK", look.get("floor_block")),
    ):
        if component and component["crossed"]:
            names.append(name)
    for critical in look.get("critical_block", []):
        if critical["crossed"]:
            names.append(f"critical BLOCK ({critical['task_id']})")
    if look.get("pass_crossed"):
        names.append("main PASS")
    if look.get("block_crossed"):
        names.append("main BLOCK")
    return names


def errors(decision: Decision) -> int:
    """Both packages record cumulative pair counts per task."""
    return sum(task["counts"]["errored"] for task in decision["tasks"])


def read_decision(path: Path) -> Decision:
    return cast(Decision, json.loads(path.read_text(encoding="utf-8")))


def run_replay(spec: Replay, root: Path, out: Path) -> Summary:
    directory = out / spec.label
    if spec.released:
        directory = directory / "3.0.0"
    directory.mkdir(parents=True, exist_ok=True)
    source = root / spec.campaign
    rounds = sorted(p.name for p in source.glob("round-*") if p.is_dir())
    if not rounds or rounds != [f"round-{i:03}" for i in range(1, len(rounds) + 1)]:
        raise ValueError(f"{spec.label} has missing or misnumbered rounds")
    original = read_decision(source / rounds[-1] / "decision.json")
    plan = cast(Plan, json.loads((source / "plan.json").read_text(encoding="utf-8")))
    if (
        (original["verdict"] != "ERROR" and original["stopped_at_round"] != len(rounds))
        or original["last_round_evaluated"] != len(rounds)
        or original["rule"]["tasks"] != plan["tasks"]
    ):
        raise ValueError(f"{spec.label} original decision disagrees with plan or recorded rounds")
    originals = {(s["arm"], tuple(s["rounds"])): s["sha256"] for s in original["inputs"]}
    rule_path = directory / "rule.yaml"
    rule = build_rule(spec, plan["tasks"], rule_path)
    previous_digest: str | None = None

    def evaluate(number: int) -> str:
        nonlocal previous_digest
        destination = directory / f"round-{number:03}.json"
        command: list[str | Path] = [spec.program, "verdict", rule_path]
        expected: dict[str, str] = {}
        for arm in ("baseline", "candidate"):
            command.append("--" + arm)
            for i, name in enumerate(rounds[:number], start=1):
                path = spec.campaign / name / f"{arm}.snapshot.jsonl"
                command.append(path)
                expected[str(path)] = originals[arm, (i,)]
        if number > 1:
            command.extend(["--previous", directory / f"round-{number - 1:03}.json"])
        command.extend(["--json", destination])
        proc = subprocess.run(
            command,
            cwd=root,
            text=True,
            capture_output=True,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": ""},
        )
        if not destination.is_file():
            raise RuntimeError(f"{spec.label} round {number}: {proc.stdout}{proc.stderr}")
        last = read_decision(destination)
        verdict = last["verdict"]
        if (
            not last["history"]
            or last["history"][-1].get("round") != number
            or last["history"][-1].get("verdict") != verdict
            or last["last_round_evaluated"] != number
            or last["rounds_supplied"] != number
            # The package reports stopped_at_round=0 on a tolerance ERROR.
            or (verdict != "ERROR" and last["stopped_at_round"] != number)
            or last["previous_sha256"] != previous_digest
            or last["exit_code"] != proc.returncode
            or CODES.get(verdict) != proc.returncode
            or len(last["inputs"]) != len(expected)
            or {s["path"]: s["sha256"] for s in last["inputs"]} != expected
            or (verdict == "ERROR") != (errors(last) > rule["max_errored_pairs"])
        ):
            raise ValueError(f"{spec.label} invalid round {number} decision: {last['reasons']}")
        previous_digest = last["record_sha256"]
        return verdict

    number, result = stop(len(rounds), evaluate)
    # 'stop' only returns after at least one successful evaluation.
    decision = read_decision(directory / f"round-{number:03}.json")
    look = decision["history"][-1]
    return Summary(
        campaign=spec.label,
        source=spec.campaign.as_posix(),
        replayed_rule=spec.name,
        rule=rule,
        evaluation="arci verdict",
        verdict=decision["verdict"],
        result=result,
        round=number,
        crossed_components=crossings(look),
        errored_pairs=errors(decision),
        original_verdict=original["verdict"],
        original_round=original["last_round_evaluated"],
    )


def markdown(rows: list[Summary]) -> str:
    lines = [
        "# Live-2 descriptive replays",
        "",
        "These rules were applied to previously observed outcomes in recorded round order. "
        "The replays carry no error-control claim.",
        "",
        f"All rules use cap {CAP}, margin {rows[0]['rule']['margin']}, and alpha "
        f"{rows[0]['rule']['alpha']}. The error budget is the maximum tolerated number of "
        "errored pairs. Crossings are cumulative through the reported round.",
        "",
        "| Campaign | Replayed rule | Options | Result | Round | Crossed components "
        "| Original verdict and round |",
        "|---|---|---|---|---:|---|---|",
    ]
    for row in rows:
        rule = row["rule"]
        options = [f"error budget {rule['max_errored_pairs']}"]
        if floor := rule.get("floor"):
            options.append(f"floor {floor}")
        if critical := rule.get("critical"):
            options.append("critical " + ", ".join(critical))
        crossed = ", ".join(row["crossed_components"]) or "—"
        lines.append(
            f"| {row['campaign']} | {row['replayed_rule']} | {', '.join(options)} | "
            f"{row['result']} | {row['round']} | {crossed} | "
            f"{row['original_verdict']} at {row['original_round']} |"
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE.parents[5])
    root = Path(parser.parse_args().root).resolve()
    out = HERE / "out"
    out.mkdir(exist_ok=True)
    specs = [Replay(label) for label in (*LIVE1, *LIVE2)]
    specs.append(Replay("Q9-FLOOR", released=True))
    with tempfile.TemporaryDirectory(dir=out) as temporary:
        stage = Path(temporary)
        rows: list[Summary] = []
        for spec in specs:
            row = run_replay(spec, root, stage)
            rows.append(row)
            print(f"{spec.label} ({spec.name}): {row['result']}, round {row['round']}", flush=True)
        (stage / "replays.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
        (stage / "replays.md").write_text(markdown(rows), encoding="utf-8")
        for file in sorted(stage.rglob("*")):
            if file.is_file():
                target = out / file.relative_to(stage)
                target.parent.mkdir(parents=True, exist_ok=True)
                file.replace(target)
        for row, spec in zip(rows, specs, strict=True):
            directory = out / spec.label
            if spec.released:
                directory = directory / "3.0.0"
            for stale in directory.glob("round-[0-9][0-9][0-9].json"):
                if int(stale.stem[6:]) > row["round"]:
                    stale.unlink()


if __name__ == "__main__":
    main()
