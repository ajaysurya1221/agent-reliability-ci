"""CLI for the offline benchmark, runnable from the repository root."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from bench.tuned.archive import Job, read, run, table_digests, write
from bench.tuned.worlds import primary, reference


def jobs_for(args: argparse.Namespace, lock_bytes: bytes | None = None) -> list[Job]:
    from arci.suite_stats import SuitePlanError
    from bench.tuned.policies import POLICIES, policy

    methods = (args.policies or "v1,v3,A,B").split(",")
    overrides: dict[tuple[int, int], int] = {}
    for value in args.cap:
        n, m, k = map(int, value.split(":"))
        if (n, m) in overrides:
            raise ValueError("duplicate cap")
        overrides[n, m] = k
    if args.stage == "confirm" and args.grid == "primary":
        from bench.tuned.analysis import select_caps

        if (
            not lock_bytes
            or not args.dev
            or args.reps
            or overrides
            or args.caps
            or args.family
            or args.policies
        ):
            raise ValueError("confirmation requires --dev and --lock without overrides")
        lock = json.loads(lock_bytes)
        if lock["policy"] not in {"A", "B", "C"} or lock != select_caps(args.dev, lock["policy"]):
            raise ValueError("lock does not match development sweep")
        methods = [lock["policy"]]
        for value in lock["caps"]:
            n, m, k = map(int, value.split(":"))
            overrides[n, m] = k
        if set(overrides) != {(n, m) for n in (100, 200) for m in (2, 3)}:
            raise ValueError("missing locked caps")
    elif lock_bytes is not None or args.dev:
        raise ValueError("only primary confirmation accepts --dev and --lock")
    if set(methods) - set(POLICIES):
        raise ValueError(f"choose methods from {POLICIES}")
    grid = primary() if args.grid == "primary" else reference()
    result: list[Job] = []
    for s in grid:
        if args.family and s.family not in args.family:
            continue
        m = int(100 * s.margin)
        selected: dict[str, int] = {}
        for method in methods:
            caps = [s.cap]
            if method.startswith("round"):
                caps = [{10: 79, 5: 165, 3: 279, 2: 421}[m]]
            elif (s.tasks, m) in overrides:
                caps = [overrides[s.tasks, m]]
            elif args.caps:
                caps = list(map(int, args.caps.split(",")))
            elif s.family == "as-default" and method in ("v1", "v3"):
                caps = [
                    {(100, 3): (4, 5), (100, 2): (5, 10), (200, 3): (2, 3), (200, 2): (3, 5)}[
                        (s.tasks, m)
                    ][int(method == "v3")]
                ]
            elif args.grid == "primary":
                caps = [10, 20]
            for k in caps:
                if not 1 <= k <= 100000 // s.tasks or (args.grid == "primary" and k > 20):
                    raise ValueError("cap exceeds study limits")
                try:
                    policy(method, s.tasks, s.margin, k)
                except SuitePlanError:
                    if args.stage != "dev" or len(caps) == 1:
                        raise
                    continue
                selected[f"{method}@{k}"] = k
        if not selected:
            raise ValueError(f"no feasible caps for {s.name}")
        reps = args.reps or s.replicates
        result.append(Job(args.stage, s.name, reps, selected))
    if not result:
        raise ValueError("empty grid")
    if lock_bytes:
        registered = read(args.dev / "manifest.json").get("policy_tables", {})
        if not table_digests(result).items() <= registered.items():
            raise ValueError("policy tables differ from development sweep")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    local = sub.add_parser("run", help="generate paired draws and local decisions")
    local.add_argument("--grid", choices=("primary", "reference"), default="primary")
    local.add_argument("--family", action="append")
    local.add_argument("--stage", choices=("dev", "confirm"), default="dev")
    local.add_argument("--lock", type=Path, help="frozen cap selection JSON")
    local.add_argument("--dev", type=Path, help="original primary development archive")
    local.add_argument("--policies", help="comma-separated methods, defaults to v1,v3,A,B")
    local.add_argument("--caps", help="comma-separated caps, primary default 10,20")
    local.add_argument("--cap", action="append", default=[], metavar="N:POINTS:K")
    local.add_argument("--reps", type=int, help="override full run size for pilot checks")
    remote = sub.add_parser(
        "agentstats", help="run inside the separate agentstats 0.14.0 environment"
    )
    remote.add_argument("--verify-full", type=int, default=0, help="full bootstrap checks per cell")
    remote.add_argument("--followups", action="store_true", help="also test rerun policies")
    select = sub.add_parser("select", help="lock a policy's best development caps")
    select.add_argument("--policy", choices=("A", "B", "C"), required=True)
    compare = sub.add_parser("compare", help="validate and join two result sets")
    compare.add_argument("--external", type=Path)
    compare.add_argument(
        "--paired-source", type=Path, help="reuse external results on identical draws"
    )
    for p in (local, remote, select, compare):
        p.add_argument("--out", type=Path, required=True)
        if p != local:
            p.add_argument("--input", type=Path, required=True)
        if p in (local, remote):
            p.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    try:
        if args.command in ("run", "agentstats") and args.jobs <= 0:
            raise ValueError("--jobs must be positive")
        if args.command == "run":
            if args.reps is not None and args.reps <= 0:
                raise ValueError("--reps must be positive")
            lock_bytes = args.lock.read_bytes() if args.lock else None
            jobs = jobs_for(args, lock_bytes)
            run(jobs, args.out, args.jobs, lock_bytes)
            print(f"{len(jobs)} scenarios, {sum(j.reps for j in jobs)} paired draws")
        elif args.command == "agentstats":
            from bench.tuned.competitor import external

            if args.verify_full < 0:
                raise ValueError("--verify-full cannot be negative")
            external(args.input, args.out, args.jobs, args.verify_full, args.followups)
        else:
            from bench.tuned.analysis import report, select_caps

            if args.command == "select":
                write(args.out, select_caps(args.input, args.policy))
            else:
                write(args.out, report(args.input, args.external, args.paired_source))
        print(args.out)
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
