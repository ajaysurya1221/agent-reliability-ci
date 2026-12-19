"""Generate historical campaign fixtures through the private engine, never the CLI."""

import argparse
from pathlib import Path

# No installed CLI or supported API can launch these experimental campaigns.
from arci.change import _launch_campaign  # pyright: ignore[reportPrivateUsage]
from bench.research import Replay, main


def campaign(argv: list[str]) -> int:
    assert argv[0] == "check-change"
    parser = argparse.ArgumentParser(allow_abbrev=False)
    for key in (
        "baseline",
        "candidate",
        "out-dir",
        "format",
        "rule",
        "margin",
        "floor",
        "block-above",
        "pass-below",
        "cluster",
    ):
        parser.add_argument("--" + key)
    parser.add_argument("--critical", action="append", default=[])
    parser.add_argument("--max-rounds", type=int)
    parser.add_argument("--max-launches", type=int)
    parser.add_argument("--example", action="store_true")
    parser.add_argument("--same", action="store_true")
    args = parser.parse_args(argv[1:])
    return _launch_campaign(
        baseline=args.baseline,
        candidate=args.candidate,
        out_dir=args.out_dir,
        fmt=args.format,
        rule=args.rule,
        margin=args.margin,
        floor=args.floor,
        critical=args.critical,
        block_above=args.block_above,
        pass_below=args.pass_below,
        cluster=args.cluster,
        max_rounds=args.max_rounds,
        max_launches=args.max_launches,
        example=args.example,
        same=args.same,
        timeout_seconds=30,
        plan_only=False,
    )


def original(path: Path) -> bytes:
    decision = Replay.checked(path.read_bytes()).historical_decision
    return (decision.model_dump_json(indent=2) + "\n").encode()


def replay(root: Path, dest: Path, k: int, *options: str, ext: str = "csv") -> int:
    return main(
        [
            "verdict",
            str(root / "rule.yaml"),
            "--baseline",
            *(str(root / f"round-{i:03d}/baseline.snapshot.{ext}") for i in range(1, k + 1)),
            "--candidate",
            *(str(root / f"round-{i:03d}/candidate.snapshot.{ext}") for i in range(1, k + 1)),
            "--json",
            str(dest),
            *options,
        ]
    )
