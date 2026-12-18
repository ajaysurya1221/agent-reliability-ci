"""Compare an installed wheel with PR #97's integer reference on synthetic inputs.

Run using the production Python. The separate --reference-python needs the
research checkout's ordinary core dependencies only. Use --export NEWFILE to
regenerate the data module, then inspect its diff. Existing files never change.

POSIX wheel rehearsal, with the reviewed wheel installed in a clean environment:

    .venv/bin/python -IB tools/low_rule_compare.py /checkout/pr97 \
      --reference-python /checkout/pr97/.venv/bin/python \
      --shadow-smoke --wheel /release/artifact.whl

This fails on unsupported hosts. It runs actual local child processes and
both replay paths. Its fabricated fixtures never enter a qualification record.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import random
import shlex
import subprocess
import sys
import tempfile
import zlib
from collections.abc import Iterator
from contextlib import redirect_stdout
from dataclasses import asdict
from importlib import import_module
from io import StringIO
from pathlib import Path
from typing import Literal
from zipfile import ZipFile

DESIGNS = ((100, 2), (100, 3), (200, 2), (200, 3))
ROOT = "8b7b58088d2a16dabb82b1b33fd2fbc443fbd6c4"
REFERENCE = (
    "src/arci/bellman.py",
    "src/arci/centered.py",
    "src/arci/sparse.py",
    "src/arci/change_tuned.py",
    "bench/v4/scalar.py",
    "bench/v4/control.py",
    "bench/v4/block.bin",
    "bench/frontier/tables.py",
    "bench/frontier/actions.bin",
    "bench/frontier/control.py",
    "bench/frontier/online.py",
    "bench/frontier/payoff.py",
    "bench/apex_stop.py",
    "bench/apex_stop_state.py",
    "bench/slack_stop.py",
    "bench/slack_stop_state.py",
    "bench/next_stop_model.py",
    "bench/slack_stop_model.py",
    "bench/edge_stop_features.py",
    "bench/next_predict.py",
    "bench/ledger_policy.py",
    "bench/low_policy.py",
    "bench/apex_choice.json",
    "bench/slack_stop_lock.json",
    "bench/apex_stop_lock.json",
    "bench/frontier/shadow.py",
    "bench/frontier/shadow_workload.py",
    "bench/frontier/pilot/replay.py",
    "bench/v4/pilot/replay.py",
    "src/arci/change_manifest.py",
    "src/arci/hashing.py",
    "src/arci/launch_ledger.py",
    "src/arci/suite_schedule.py",
)
Pair = tuple[int | None, int | None]
Route = Literal["prior", "direct", "local"]
Case = tuple[int, int, int, Route, int, list[list[Pair]]]


def tables() -> bytes:
    apex = import_module("bench.apex_stop")
    selected = import_module("bench.ledger_policy").choices()
    frontier = import_module("bench.frontier.control")
    profiles = []
    for n, m in DESIGNS:
        p = apex.policy(n, m, selected[n, m])
        menu = [
            [
                (u, v, k, f.numerator, f.denominator)
                for u, v, k, f in frontier.final_menu(n, m, side, True)
            ]
            for side in (0, 1)
        ]
        profiles.append(
            dict(
                name=p.name,
                digest=p.digest,
                config=asdict(p.base.config),
                effects=p.base.effects,
                cuts=p.base.cuts,
                futility=p.futility,
                menu=menu,
            )
        )
    info = dict(
        origin=ROOT,
        profiles=profiles,
        forecasts=import_module("bench.slack_stop_model").predictions(),
    )
    return (
        import_module("bench.frontier.tables").arrays()
        + import_module("bench.v4.control").packed()
        + json.dumps(info, sort_keys=True, separators=(",", ":")).encode()
    )


def export(raw: bytes, target: Path) -> None:
    encoded = base64.b64encode(zlib.compress(raw, 9)).decode("ascii")
    with target.open("x", encoding="utf8", newline="\n") as handle:
        handle.write(
            '"""Frozen Bellman and Apex data. Rebuild with tools/low_rule_compare.py."""\n'
        )
        handle.write(f'\nTABLES_SHA256 = "{hashlib.sha256(raw).hexdigest()}"\n')
        handle.write('PACKED = b"""\n')
        for i in range(0, len(encoded), 96):
            handle.write(encoded[i : i + 96] + "\n")
        handle.write('"""\n')


def rows(n: int, m: int, cap: int, trial: int) -> list[list[Pair]]:
    """Deterministic development-only coverage. No benchmark draws or tuning."""
    rng = random.Random(f"check-change/low-rule/synthetic/1/{trial}/{n}/{m}/{cap}")
    result: list[list[Pair]] = []
    stable = [int(i * 10 < 8 * n) for i in range(n)]
    for t in range(cap):
        old = [int(rng.randrange(100) < 80) for _ in range(n)]
        profile = trial % 10
        if profile == 1:
            old = [int(i * 10 < 8 * n) for i in range(n)]
        if profile in (2, 8):
            old = [int(i * 10 < (9 if t < 2 else 5) * n) for i in range(n)]
        row: list[Pair] = [(a, a) for a in old]
        indexes = rng.sample(range(n), n)
        losses = (0, n * m // 100, 1, 8, 5, 3, 2, 12, 0, 1)[profile]
        gains = (0, 0, 0, 2, 1, 2, 1, 8, 0, 0)[profile]
        for i in indexes[:losses]:
            row[i] = (1, 0)
        for i in indexes[losses : losses + gains]:
            row[i] = (0, 1)
        if profile == 4:
            row[0] = (None, row[0][1])
        if profile == 5 and t == 1:
            row[: n // 4] = [(None, None)] * (n // 4)
        if profile == 6 and t == 3:
            row[: n // 10] = [(None, None)] * (n // 10)
        if profile == 9 and t == 0:
            row[: n // 5] = [(1, 0)] * (n // 5)
        if trial >= 10:
            # Other runs cover sparse paired changes with and without persistent tasks.
            repeats = trial % 3
            row = [(a, a) for a in (stable if repeats else old)]
            losses = rng.randrange(1 + n * m // 50)
            gains = rng.randrange(1 + n * m // 100)
            if repeats == 2:
                indexes = list(range(n))
            for i in indexes[:losses]:
                row[i] = (1, 0)
            for i in indexes[losses : losses + gains]:
                row[i] = (0, 1)
            if trial % 7 == 0:
                row[-1] = (None, 1)
        result.append(row)
    return result


def cases(count: int) -> Iterator[Case]:
    for n, m in DESIGNS:
        for cap in range(9, 21):
            for trial in range(count):
                data = rows(n, m, cap, trial)
                for path in ("prior", "direct", "local"):
                    yield n, m, cap, path, trial, data


def actions(reference: bool) -> tuple[int, str]:
    """Compare all distance bins at early, penultimate and terminal bets."""
    if reference:
        control = import_module("bench.v4.control")
        threshold = import_module("bench.frontier.control").prices(control.BASE)

        def select(
            n: int, m: int, t: int, loss: int, gain: int, dp: int, db: int, cap: int
        ) -> tuple[int, int] | None:
            a, b, score = control.choose(
                n, m, t, loss, gain, dp, db, control.OPTIONS["bellman"], cap
            )
            return None if score < threshold[cap] else (a, b)

    else:
        from arci.low_rule_tables import choose as select
    info = hashlib.sha256()
    count = 0
    for n, m in DESIGNS:
        for cap in range(9, 21):
            for t in (2, cap - 2, cap - 1):
                for noisy in (0, 1):
                    for dp in range(1, 321):
                        db = 321 - dp
                        gains = 6 * n * t // 1000 + noisy
                        losses = max(0, n * m * t // 100 + dp % 13 - 6)
                        answer = select(n, m, t, losses, gains, dp, db, cap)
                        # -127 cannot be a valid stake or event.
                        info.update(bytes(a + 127 for a in answer) if answer else bytes(2))
                        count += 1
    return count, info.hexdigest()


def oracle(count: int) -> None:
    print(json.dumps(actions(True)))
    scalar = import_module("bench.v4.scalar")
    design = import_module("bench.sparse_arrays").Design
    variant = import_module("bench.v4.control").OPTIONS["bellman"]
    online = import_module("bench.frontier.online")
    verdicts = {v: k.value for k, v in scalar.CODES.items()}
    for n, m, cap, path, _, data in cases(count):
        d = design("synthetic", n, m)
        result = scalar.run(d, data, cap, path, variant)
        last = (result.launches - 1) // 2
        bit = online.observable(d, data[: min(last, 2)])
        stable = bit and all(a == c for (a, _), (c, _) in zip(data[0], data[1], strict=True))
        print(json.dumps([last, verdicts[result.code], bit, stable]))


def compare(lines: list[bytes], count: int) -> None:
    from arci import low_rule

    checks, digest = actions(False)
    if [checks, digest] != json.loads(lines[0]):
        raise ValueError("stake, terminal identifier or retirement decision differs")
    print(f"Matched {checks} action and retirement probes ({digest})")
    coverage: dict[str, int] = {}
    for case, line in zip(cases(count), lines[1:], strict=True):
        n, m, cap, path, trial, data = case
        last, verdict, bit, stable = json.loads(line)
        # The observer has only the paid prefix, even for early INCONCLUSIVE.
        decision = low_rule.evaluate(n, m, cap, path, data[:last])
        if not decision.terminal or (
            decision.rounds,
            decision.verdict.value,
            decision.quiet,
            decision.stable,
        ) != (last, verdict, bit, stable):
            raise ValueError(f"reference divergence {n, m, cap, path, trial}: {line!r}, {decision}")
        coverage[decision.reason] = coverage.get(decision.reason, 0) + 1
    print(f"Matched {sum(coverage.values())} synthetic campaigns, stop counts {coverage}")


def check_wheel(wheel: Path) -> None:
    """Check that the interpreter is using this wheel's actual package bytes."""
    from importlib.metadata import distribution

    import arci

    root = Path(arci.__file__).resolve().parent
    installed = distribution("agent-reliability-ci").locate_file("arci")
    if Path(str(installed)).resolve() != root:
        raise ValueError("isolated installation required")
    with ZipFile(wheel) as archive:
        recorded = {
            name for name in archive.namelist() if name.startswith("arci/") and name.endswith(".py")
        }
        files = {p.relative_to(root.parent).as_posix() for p in root.rglob("*.py")}
        if files != recorded or any(
            (root.parent / name).read_bytes() != archive.read(name) for name in files
        ):
            raise ValueError("wheel differs from installed source")
    print("Verified installed wheel", hashlib.sha256(wheel.read_bytes()).hexdigest())


def observe(root: Path) -> None:
    """Run under the isolated research interpreter. No production imports."""
    from arci.hashing import hash_record
    from arci.launch_ledger import POLICY

    shadow = import_module("bench.frontier.shadow")
    replay = import_module("bench.v4.pilot.replay")
    cfg, entries, closing = json.load(sys.stdin)
    config = shadow.Config.model_validate(cfg)
    pins = replay.Pins(
        registration_sha256="3" * 64,
        quote_sha256="5" * 64,
        review_sha256="6" * 64,
        index_sha256="7" * 64,
        closing_state_sha256="8" * 64,
    )
    state = replay.State(
        pins.registration_sha256, hash_record(dict(stream=config.stream, policy=POLICY))
    )
    routes = []
    for slot, entry in zip(shadow.roster(config.seed)[:10], entries, strict=True):
        routes.append(state.route())
        state, _ = replay._step(root, config, pins, state, slot, shadow.Entry.model_validate(entry))
    if (
        set(routes) != {"prior", "local", "direct"}
        or closing["halted"] is not False
        or closing["count"] != state.completed
        or closing["balance"] != state.credit
        or closing["head_sha256"] != state.previous_receipt_sha256
        or closing["history_sha256"]
        != hash_record(
            dict(quiet=state.quiet, stable=state.stable, head=state.previous_receipt_sha256)
        )
    ):
        raise ValueError("pilot closing state or route coverage mismatch")
    print("PR97 replay matched 10 synthetic campaign histories across all three routes")


def shadow_smoke(research: Path, cmd: list[str], root: Path) -> None:
    """Exercise the product, then compare independently reconstructed ledger state."""
    from arci import launch_store, low_rule
    from arci.cli import main as cli
    from arci.hashing import hash_bytes
    from arci.low_history import Enrollment

    # Import the observer against the installed arci package, never PR97's src.
    sys.path.insert(0, str(research.resolve()))
    shadow = import_module("bench.frontier.shadow")
    db = root / "launches.sqlite"
    stream = str(launch_store.init(db)["stream"])
    enrollment = Enrollment(
        protocol="arci-low-shadow/1",
        stream=stream,
        registration_sha256="3" * 64,
        policy_sha256="4" * 64,
        quote_sha256="5" * 64,
        tables_sha256=low_rule.TABLES_SHA256,
    )
    pins = root / "pins.json"
    pins.write_text(enrollment.model_dump_json(), encoding="utf8")
    with redirect_stdout(StringIO()):
        if cli(["ledger", "enroll-low", "--ledger", str(db), "--registration", str(pins)]) != 0:
            raise ValueError("synthetic enrollment failed")
    source = root / "fixture.jsonl"
    agent = "import shutil,sys;shutil.copyfile(sys.argv[1],sys.argv[2])"
    common = [sys.executable, "-IB", "-c", agent, str(source), "{out}"]
    baseline, other, control = (shlex.join([*common, k]) for k in ("old", "new", "aa"))
    config = shadow.Config(
        seed=hash_bytes(b"low-rule-fresh-interoperability-rehearsal-2026-12-18"),
        stream=stream,
        policy_sha256=enrollment.policy_sha256,
        runner_sha256="6" * 64,
        baseline_sha256=hash_bytes(baseline.encode()),
        candidate_sha256=hash_bytes(other.encode()),
        control_sha256=hash_bytes(control.encode()),
        providers={},
        prices={},
    )
    entries = []
    for i, slot in enumerate(shadow.roster(config.seed)[:10]):
        tasks = sorted(t.identifier for t in slot.tasks())
        source.write_text(
            "".join(json.dumps(dict(task_id=t, outcome="pass")) + "\n" for t in tasks),
            encoding="utf8",
        )
        out = root / slot.campaign_id
        with redirect_stdout(StringIO()) as transcript:
            code = cli(
                [
                    "check-change",
                    "--baseline",
                    baseline,
                    "--candidate",
                    control if slot.control else other,
                    "--rule",
                    "low-disagreement",
                    "--format",
                    "jsonl",
                    "--provenance",
                    "--margin",
                    "1/50" if slot.points == 2 else "3/100",
                    "--ledger",
                    str(db),
                    "--campaign-id",
                    slot.campaign_id,
                    "--out-dir",
                    str(out),
                ]
            )
        if code != 0:
            raise ValueError(f"synthetic campaign {i} failed: {transcript.getvalue()}")
        receipt = launch_store.receipt(db, slot.campaign_id)
        order = json.loads((out / "plan.json").read_bytes())["arm_order"]
        limit = int(str(receipt["attempts"])) // 2
        arms = ["baseline", *(arm for pair in order[:limit] for arm in pair)]
        # Only the arm order is used here. No actual API, billing or study index.
        entry = shadow.Entry(
            receipt=receipt,
            exit_code=code,
            dispatches=[
                shadow.Dispatch(
                    arm=arm,
                    provider="openai",
                    requests=slot.n,
                    input_tokens=slot.n,
                    output_tokens=0,
                    paid=0,
                    journal_sha256=hash_bytes(f"synthetic-{i}-{j}".encode()),
                )
                for j, arm in enumerate(arms)
            ],
        )
        shadow.replay_campaign(root, slot, config, entry)
        entries.append(entry.model_dump())
    payload = json.dumps([config.model_dump(), entries, launch_store.verify(db)]).encode()
    subprocess.run([*cmd, "_observe", str(root)], cwd=research, input=payload, check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("research", type=Path)
    parser.add_argument("--reference-python", type=Path, default=Path(sys.executable))
    parser.add_argument("--export", type=Path)
    parser.add_argument("--cases", type=int, default=30)
    parser.add_argument("--shadow-smoke", action="store_true")
    parser.add_argument("--wheel", type=Path)
    args = parser.parse_args()
    if args.shadow_smoke and (os.name != "posix" or args.wheel is None):
        parser.error("--shadow-smoke requires POSIX and --wheel")
    if args.export and (args.shadow_smoke or args.wheel):
        parser.error("export cannot be combined with a wheel rehearsal")
    if args.cases < 1:
        raise ValueError("empty comparison")
    # Test the staged and working source against the reviewed reference.
    subprocess.run(
        ["git", "diff", "--no-ext-diff", "--exit-code", ROOT, "--", *REFERENCE],
        check=True,
        cwd=args.research,
    )
    cmd = [str(args.reference_python.absolute()), "-IB", str(Path(__file__).resolve())]
    payload = subprocess.check_output([*cmd, "_tables"], cwd=args.research)
    if args.export:
        export(payload, args.export)
        return
    if args.wheel:
        check_wheel(args.wheel)
    from arci import low_rule

    if hashlib.sha256(payload).hexdigest() != low_rule.TABLES_SHA256:
        raise ValueError("installed table bundle differs from the reviewed research checkout")
    output = subprocess.check_output([*cmd, "_oracle", str(args.cases)], cwd=args.research)
    compare(output.splitlines(), args.cases)
    if args.shadow_smoke:
        with tempfile.TemporaryDirectory(prefix="arci-low-synthetic-") as folder:
            shadow_smoke(args.research, cmd, Path(folder).resolve())


if __name__ == "__main__":
    if sys.argv[1:2] in (["_tables"], ["_oracle"], ["_observe"]):
        sys.path[:0] = [str(Path.cwd() / "src"), str(Path.cwd())]
        if sys.argv[1] == "_tables":
            sys.stdout.buffer.write(tables())
        elif sys.argv[1] == "_observe":
            observe(Path(sys.argv[2]))
        else:
            oracle(int(sys.argv[2]))
    else:
        main()
