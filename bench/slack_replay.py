"""Register or replay a single offline campaign under the scored dispatch."""

from __future__ import annotations

import argparse
import json
import sys
from hashlib import sha256
from pathlib import Path
from types import ModuleType

from arci.schema import Verdict
from bench import slack_eval as ev
from bench.centered_round import Observation, Registration
from bench.night_eval_stats import Row
from bench.slack_eval_paths import FINAL, NEW, resolve
from bench.tuned.archive import read

LOCK = Path(__file__).with_name("slack_choice.json")
PIN = "6985f051984ffeb51a08f79fc573577738631f9f08d3e7a44d469d39ee7d2455"


def extract(registration: Row) -> Row:
    """Keep the frozen decision and source fingerprints separate from the scores."""
    p = registration["protocol"]
    if (
        p["mode"] != "scored"
        or tuple(p["screened"]) != NEW
        or ev.digest(p) != registration["registration"]
        or p["choice"]["maps"] != 256
        or p["eligible_for_ci"] is not False
    ):
        raise ValueError("unrecognized selection")
    return dict(
        registration=registration["registration"],
        source_digest=ev.digest(p["sources"]),
        policies=p["policies"],
        choice=p["choice"],
        eligible_for_ci=False,
    )


def selected(reg: Registration) -> tuple[ModuleType, Row]:
    n, m = len(reg.tasks), reg.points
    if reg.dependence != "independent" or reg.horizon != 20 or n not in (100, 200):
        raise ValueError("expected a task-independent registered study")
    lock = read(LOCK)
    if ev.digest(lock) != PIN or lock["eligible_for_ci"] is not False:
        raise ValueError("changed selection")
    if ev.digest(ev.inputs(NEW, "scored")) != lock["source_digest"] or ev.digest(
        ev.policies(NEW)
    ) != ev.digest(lock["policies"]):
        raise ValueError("policy or source drift")
    dispatch = lock["choice"]["selected"]
    rule = resolve(FINAL, n, m, dispatch)
    design = f"{n}:{m}"
    ident = lock["policies"][dispatch[design]][design]
    if rule.policy(n, m).digest != ident:
        raise ValueError("wrong policy")
    implementation = sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    pin = ev.digest([reg.model_dump(), implementation, PIN, rule.__name__, ident])
    return rule, dict(
        research_only=True,
        eligible_for_ci=False,
        live_authorized=False,
        study_registration=lock["registration"],
        selection=PIN,
        sources_sha256=lock["source_digest"],
        replay_sha256=implementation,
        policy=rule.__name__,
        policy_sha256=ident,
        registration_sha256=pin,
        tasks=n,
        points=m,
        horizon=20,
        max_launches=41,
        false_pass="1/40" if n == 100 else "1/72",
        false_block="1/40" if n == 100 else "1/50",
        contract="Per-round conditional null and independent tasks given the entire past.",
    )


def replay(reg: Registration, pin: str, data: bytes) -> Row:
    rule, plan = selected(reg)
    if pin != plan["registration_sha256"]:
        raise ValueError("registration mismatch")
    lines = data.splitlines()
    if not 1 <= len(lines) <= reg.horizon:
        raise ValueError("expected a nonempty campaign prefix")
    st = rule.state(len(reg.tasks), reg.points)
    if st.policy.digest != plan["policy_sha256"]:
        raise ValueError("campaign does not match policy")
    old = new = 0
    for i, line in enumerate(lines, 1):
        if st.held or st.verdict != Verdict.INCONCLUSIVE:
            raise ValueError("observations after termination")
        row = Observation.read_json(line)
        if row.round != i or row.tasks != reg.tasks or len(row.pairs) != len(reg.tasks):
            raise ValueError("round order or task mismatch")
        old += sum(a is None for a, _ in row.pairs)
        new += sum(b is None for _, b in row.pairs)
        st.step_pairs(row.pairs)
    failure = old + new > 0 or st.verdict == Verdict.ERROR
    why = "prefix"
    if st.verdict in (Verdict.BLOCK, Verdict.PASS):
        why = "crossing"
    elif st.verdict == Verdict.ERROR:
        why = "error"
    elif st.held:
        why = "horizon" if st.round == reg.horizon else "retirement"
        if all(st.crossings):
            why = "simultaneous crossing"
        elif st.crossings[0]:
            why = "veto"
    result = dict(
        **plan,
        input_sha256=sha256(data).hexdigest(),
        process_exit=3 if failure else 2,
        operational_failure=failure,
        statistical_verdict=st.verdict.value,
        stop_reason=why,
        launches=1 + 2 * st.round,
        baseline_missing=old,
        candidate_missing=new,
        flags=list(st.flags),
        pass_crossed=st.crossings[0],
        block_crossed=st.crossings[1],
    )
    return dict(**result, sha256=ev.digest(result))


def main() -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("registration", type=Path)
    cli.add_argument("--registered-sha256")
    cli.add_argument("--observations", type=Path)
    args = cli.parse_args()
    try:
        reg = Registration.read_json(args.registration.read_bytes())
        if args.observations is None and args.registered_sha256 is None:
            print(json.dumps(selected(reg)[1], sort_keys=True))
            return 0
        if not args.registered_sha256 or not args.observations:
            raise ValueError("expected both observations and a pin")
        report = replay(reg, args.registered_sha256, args.observations.read_bytes())
        print(json.dumps(report, sort_keys=True))
        return int(report["process_exit"])
    except (
        ValueError,
        KeyError,
        TypeError,
        ArithmeticError,
        OSError,
        RecursionError,
        ImportError,
    ) as exc:
        # Avoid echoing task names, observations or validation payloads.
        print(
            f"Offline replay refused ({type(exc).__name__}). Check registration, input and pin.",
            file=sys.stderr,
        )
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
