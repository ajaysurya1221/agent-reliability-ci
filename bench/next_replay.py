"""Pre-register or replay an offline research study. No launch or CI authority.

The default uses next_best. Supply --study combined at both registration and
replay for the fixed 100 by 2 replacement. A registration is specific to the
study and the replay implementation.
"""

from __future__ import annotations

import argparse
import json
import sys
from hashlib import sha256
from pathlib import Path
from typing import Any

from arci.schema import Verdict
from bench import next_best
from bench.centered_round import Observation, Registration
from bench.next_eval import fingerprints
from bench.night_eval import digest

# Canonical digest of all source and policy file hashes in the scored registration.
SOURCES = "9b194b6c7106876ee221dc5ccb99605fac1cf855bbfc0ff6f480ca8cf8bad94b"
COMBINED_SOURCES = "4b857f20aa70d7f014c9a0c72fd5707cfa9f83b94b165be04e75153fb2258c8b"
COMBINED_SELECTION = "0f50c52f034516c19df9dbc411838302733e65422d3999f5aab570fb43f4399c"


def plan(reg: Registration, *, study: str = "next") -> dict[str, Any]:
    if reg.dependence != "independent":
        raise ValueError("the registered rule requires conditional independence across tasks")
    n = len(reg.tasks)
    implementation = sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    if study == "next":
        sources = digest(fingerprints(("next_best",)))
        if sources != SOURCES:
            raise ValueError("source or policy files differ from the scored study")
        selection = next_best.LOCK
        policy = next_best.policy(n, reg.points)
        family = next_best.chosen(n, reg.points).__name__
        pin = digest([reg.model_dump(), sources, implementation, policy.digest])
    elif study == "combined":
        from bench import combined_policy

        sources = digest(combined_policy.sources())
        if sources != COMBINED_SOURCES:
            raise ValueError("combined source or policy files differ")
        decision = combined_policy.decision()
        selection = digest(decision)
        if selection != COMBINED_SELECTION:
            raise ValueError("combined decision differs")
        family = combined_policy.choose(n, reg.points).__name__
        policy = combined_policy.policy(n, reg.points)
        if policy.digest != decision[f"{n}:{reg.points}"]:
            raise ValueError("combined policy differs")
        # Bind the study even for the three designs shared with next_best.
        pin = digest(
            [study, reg.model_dump(), sources, selection, implementation, family, policy.digest]
        )
    else:
        raise ValueError("unknown replay study")
    result: dict[str, Any] = dict(
        research_only=True,
        eligible_for_ci=False,
        live_authorized=False,
        selection=selection,
        policy=family,
        policy_sha256=policy.digest,
        registration_sha256=pin,
        sources_sha256=sources,
        replay_sha256=implementation,
        tasks=n,
        points=reg.points,
        horizon=20,
        max_launches=41,
        false_pass="1/40" if n == 100 else "1/72",
        false_block="1/40" if n == 100 else "1/50",
        contract="Per-round null and conditional task independence given the full past.",
    )
    if study == "combined":
        result["study"] = study
    return result


def replay(reg: Registration, pin: str, data: bytes, *, study: str = "next") -> dict[str, Any]:
    p = plan(reg, study=study)
    if pin != p["registration_sha256"]:
        raise ValueError("registration changed")
    lines = data.splitlines()
    if not 1 <= len(lines) <= reg.horizon:
        raise ValueError("expected a nonempty prefix through round 20")
    if study == "combined":
        from bench import combined_policy

        st = combined_policy.state(len(reg.tasks), reg.points)
    else:
        st = next_best.state(len(reg.tasks), reg.points)
    if st.policy.digest != p["policy_sha256"]:
        raise ValueError("replay state differs from the registered policy")
    baseline = candidate = 0
    for t, line in enumerate(lines, 1):
        if st.held or st.verdict != Verdict.INCONCLUSIVE:
            raise ValueError("observations after a terminal decision")
        row = Observation.read_json(line)
        if row.round != t or row.tasks != reg.tasks or len(row.pairs) != len(reg.tasks):
            raise ValueError("out of order round or missing task")
        baseline += sum(a is None for a, _ in row.pairs)
        candidate += sum(b is None for _, b in row.pairs)
        st.step_pairs(row.pairs)
    reason = "prefix"
    if st.verdict in (Verdict.PASS, Verdict.BLOCK):
        reason = "crossing"
    elif st.verdict == Verdict.ERROR:
        reason = "error"
    elif st.held:
        reason = "horizon" if st.round == reg.horizon else "policy stop"
        if all(st.crossings):
            reason = "simultaneous crossing"
        elif st.crossings[0]:
            reason = "veto"
    error = st.verdict == Verdict.ERROR or baseline + candidate > 0
    result = dict(
        **p,
        input_sha256=sha256(data).hexdigest(),
        statistical_verdict=st.verdict.value,
        process_exit=3 if error else 2,
        operational_failure=error,
        stop_reason=reason,
        launches=1 + 2 * st.round,
        baseline_missing=baseline,
        candidate_missing=candidate,
        flags=list(st.flags),
        pass_crossed=st.crossings[0],
        block_crossed=st.crossings[1],
    )
    return {**result, "sha256": digest(result)}


def main() -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("registration", type=Path)
    cli.add_argument("--study", choices=("next", "combined"), default="next")
    cli.add_argument("--registered-sha256")
    cli.add_argument("--observations", type=Path)
    args = cli.parse_args()
    try:
        reg = Registration.read_json(args.registration.read_bytes())
        if args.observations is None and args.registered_sha256 is None:
            print(json.dumps(plan(reg, study=args.study), sort_keys=True))
            return 0
        if not args.registered_sha256 or args.observations is None:
            raise ValueError("both a pin and observations are required")
        report = replay(
            reg, args.registered_sha256, args.observations.read_bytes(), study=args.study
        )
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
        # A validation exception may contain private identifiers or grades.
        print(
            f"Offline replay refused ({type(exc).__name__}). Check input, pin and source files.",
            file=sys.stderr,
        )
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
