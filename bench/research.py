"""Offline planning and historical replay. This module is excluded from the wheel."""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Literal, Self

from pydantic import JsonValue, StrictInt

from arci._change_history import (
    InvalidBellmanRule,
    InvalidCenteredRule,
    InvalidCenteredV2Rule,
    InvalidSparseRule,
    conditions,
    decide_tuned,
    effective_limit,
    invalid_tuned_decision,
    load_registered_rule,
)

# These internal helpers deliberately have no public dispatch for research.
from arci.change_report import (
    TunedReport,
    _verified_report,  # pyright: ignore[reportPrivateUsage]
    markdown,
)
from arci.change_tuned import InvalidTunedRule, TunedDecision, render_replay
from arci.hashing import canonical_json
from arci.importers import loads_json
from arci.outcome_report import escape_terminal
from arci.per_task import TaskCounts
from arci.plan_change import _project  # pyright: ignore[reportPrivateUsage]
from arci.schema import EXIT_CODES, Sealed, Verdict


class Status(Sealed):
    research_only: Literal[True] = True
    eligible_for_ci: Literal[False] = False
    statistical_verdict: Verdict
    process_exit: StrictInt
    stop_reason: str
    effective_limit: StrictInt | None

    @classmethod
    def _decode(cls, data: bytes) -> Self:
        raw = loads_json(data.decode("utf-8-sig"))
        item = cls.model_validate(raw)
        # Defaults must not silently replace deleted release metadata.
        if (
            canonical_json(raw) != canonical_json(item.model_dump(mode="json"))
            or not item.validate_seal()
        ):
            raise ValueError("invalid research encoding or seal")
        return item

    def heading(self) -> str:
        return (
            f"Research only. Statistical result {self.statistical_verdict.value}. "
            f"Ineligible for CI (exit {self.process_exit}). Stop reason {self.stop_reason}."
        )


class Replay(Status):
    validity_conditions: str
    schema_version: Literal["arci-research-replay/1"] = "arci-research-replay/1"
    historical_decision: TunedDecision

    @classmethod
    def seal(cls, decision: TunedDecision) -> Replay:
        if (
            not decision.validate_seal()
            or decision.exit_code != EXIT_CODES[decision.verdict]
            or (decision.rule is not None and decision.rule_sha256 != decision.rule.digest())
            or (
                decision.history
                and (
                    decision.history[-1].verdict != decision.verdict
                    or decision.history[-1].round != decision.last_round_evaluated
                )
            )
            or (not decision.history and decision.verdict is not Verdict.ERROR)
        ):
            raise ValueError("invalid historical decision")
        limit = effective_limit(decision.rule) if decision.rule else None
        stop = decision.stop_reason
        if decision.verdict is Verdict.ERROR:
            stop = "error"
        elif decision.verdict is not Verdict.INCONCLUSIVE:
            stop = "crossing"
        elif stop in ("futility", None) and decision.last_round_evaluated == limit:
            stop = "policy_limit" if limit != decision.rounds_registered else "cap"
        return cls.create(
            validity_conditions=conditions(decision.rule)
            if decision.rule
            else "Invalid registration.",
            statistical_verdict=decision.verdict,
            process_exit=3 if decision.verdict is Verdict.ERROR else 2,
            stop_reason=stop or "prefix",
            effective_limit=limit,
            historical_decision=decision,
        )

    @classmethod
    def checked(cls, data: bytes) -> Replay:
        item = cls._decode(data)
        if item != cls.seal(item.historical_decision):
            raise ValueError("invalid research envelope")
        return item

    def render(self, *, as_markdown: bool = False) -> str:
        content = render_replay(self.historical_decision, markdown=as_markdown)
        body = content.partition("\n")[2]
        if self.stop_reason in ("policy_limit", "cap") and self.historical_decision.held:
            body = body.replace(
                "Stopped for futility. Neither direction justifies another round.",
                f"Reached the effective limit of {self.effective_limit} rounds.",
            )
        return self.heading() + "\n" + self.validity_conditions + "\n" + body + "\n"


class Campaign(Status):
    schema_version: Literal["arci-research-report/1"] = "arci-research-report/1"
    historical_report: dict[str, JsonValue]

    @classmethod
    def seal(cls, report: TunedReport) -> Campaign:
        return cls.create(
            statistical_verdict=report.verdict,
            process_exit=3 if report.exit_code == 3 else 2,
            stop_reason=report.stop_reason,
            effective_limit=report.effective_limit,
            historical_report=json.loads(json.dumps(asdict(report), allow_nan=False)),
        )

    @classmethod
    def checked(cls, data: bytes, path: Path, *, redact_task_ids: bool = False) -> Campaign:
        # Compare to a fresh replay of the entire campaign including verified snapshots.
        item = cls._decode(data)
        report, _ = verified_report(path, redact_task_ids=redact_task_ids)
        if item != cls.seal(report):
            raise ValueError("research report differs from campaign replay")
        return item


def verified_report(
    path: Path, *, redact_task_ids: bool = False
) -> tuple[TunedReport, tuple[TaskCounts, ...]]:
    report, tasks = _verified_report(path, redact_task_ids=redact_task_ids, research=True)
    if not isinstance(report, TunedReport):
        raise ValueError("expected research evidence")
    return report, tasks


def build_report(path: Path) -> TunedReport:
    return verified_report(path)[0]


def _replay(args: argparse.Namespace) -> Replay:
    try:
        rule = load_registered_rule(args.rule)
    except InvalidTunedRule as exc:
        return Replay.seal(
            invalid_tuned_decision(
                exc.reason,
                bellman=isinstance(exc, InvalidBellmanRule),
                sparse=isinstance(exc, InvalidSparseRule),
                centered=isinstance(exc, InvalidCenteredRule),
                centered_v2=isinstance(exc, InvalidCenteredV2Rule),
            )
        )

    def read(path: Path) -> bytes:
        data = path.read_bytes()
        if path == args.previous:
            raw = loads_json(data.decode("utf-8-sig"))
            if isinstance(raw, dict) and "historical_decision" in raw:
                return Replay.checked(data).historical_decision.model_dump_json().encode()
        return data

    return Replay.seal(
        decide_tuned(
            rule, args.baseline, args.candidate, fmt=args.format, previous=args.previous, read=read
        )
    )


def _parse(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m bench.research",
        description=__doc__,
        epilog="For projections use python -m bench.research plan change --rule NAME --help",
    )
    sub = parser.add_subparsers(required=True, dest="command")
    verdict = sub.add_parser("verdict", allow_abbrev=False)
    verdict.add_argument("rule", type=Path)
    for flag in ("--baseline", "--candidate"):
        verdict.add_argument(flag, required=True, nargs="+", type=Path)
    verdict.add_argument("--previous", type=Path)
    verdict.add_argument(
        "--format", default="auto", choices=("auto", "csv", "jsonl", "junit", "inspect")
    )
    report = sub.add_parser("change-report", allow_abbrev=False)
    report.add_argument("campaign", type=Path)
    report.add_argument("--redact-task-ids", action="store_true")
    for command in (verdict, report):
        command.add_argument("--json", type=Path)
        command.add_argument("--markdown", type=Path)
    options = [a.split("=")[0] for a in argv if a.startswith("--")]
    if len(options) != len(set(options)):
        raise ValueError("repeated research option")
    return parser.parse_args(argv)


def _check_destinations(args: argparse.Namespace) -> None:
    campaign = args.campaign.resolve() if args.command == "change-report" else None
    occupied: list[Path] = [] if campaign else [args.rule, *args.baseline, *args.candidate]
    if getattr(args, "previous", None):
        occupied.append(args.previous)
    for path in (args.json, args.markdown):
        if path is None:
            continue
        if not path.parent.is_dir():
            raise ValueError(f"the directory for {path} does not exist")
        if campaign and path.resolve().is_relative_to(campaign):
            raise ValueError("outputs must be outside the evidence directory")
        if os.path.lexists(path) or any(
            str(path.resolve()).casefold() == str(other.resolve()).casefold() for other in occupied
        ):
            raise ValueError("use distinct, new output paths")
        occupied.append(path)


def main(argv: list[str]) -> int:
    if argv[:2] == ["plan", "change"]:
        return _project(argv[2:], research=True)
    try:
        args = _parse(argv)
        _check_destinations(args)
        receipt: Status
        if args.command == "verdict":
            replay = _replay(args)
            receipt = replay
            output, md = replay.render(), replay.render(as_markdown=True)
        else:
            report, tasks = verified_report(args.campaign, redact_task_ids=args.redact_task_ids)
            receipt = Campaign.seal(report)
            output = md = (
                "## " + receipt.heading() + "\n" + markdown(report, tasks).partition("\n")[2]
            )
        for path, content in (
            (args.json, receipt.model_dump_json(indent=2) + "\n"),
            (args.markdown, md),
        ):
            if path:
                with path.open("x", encoding="utf-8", newline="\n") as target:
                    target.write(content)
        print(output, end="")
        return receipt.process_exit
    except SystemExit as exc:
        return 0 if exc.code == 0 else 3
    except (OSError, ValueError, ArithmeticError, RuntimeError) as exc:
        message = escape_terminal(str(exc))
        if os.name == "nt" and message.startswith("the directory for "):
            message = message.replace("\\\\", "\\")
        print(f"error: {message}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
