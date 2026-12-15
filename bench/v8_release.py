"""Reproduce the research release decision from aggregate counts, without API calls.

No network, scientific packages, credentials or individual labels are needed.
Native integration and a paid study need separate evidence. This audit never
authorizes either operation.
"""

from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path
from typing import Any

from arci import centered_v2 as v8
from bench.tuned.archive import dump, read, write
from bench.v8_compare import REGISTRATION, ROOT, STAGES, identity, verdict

SEAL = "1ed02e6c72d45d5bca74dfc933b9ee565e273a124daa95f0a164a143f06b3821"
FILES = ("v8_lock", "v8_protocol", "v8_calibration", "v8_confirm", "v8_transfer", "v8_boundary")


def verify_sources(root: Path, lock: dict[str, Any], protocol: dict[str, Any]) -> None:
    hashes = {**lock["sources"], "src/arci/_v8_tables.py": lock["module_sha256"]}
    for name, expected in protocol["code_lf_sha256"].items():
        hashes["bench/" + name] = expected
    for name, expected in hashes.items():
        raw = (root / name).read_bytes().replace(b"\r\n", b"\n")
        if sha256(raw).hexdigest() != expected:
            raise ValueError(f"source mismatch {name}")
    for key, rule in lock["policies"].items():
        n, m = map(int, key.split(":"))
        policy = v8.tables(n, m)
        if (policy.digest, policy.limit, policy.band) != (
            rule["digest"],
            rule["limit"],
            rule["band"],
        ):
            raise ValueError("runtime differs from registered v8 policy")


def decision(root: Path = ROOT) -> dict[str, Any]:
    inputs = {file: root / f"{file}.json" for file in FILES}
    digests = {file: identity(path) for file, path in inputs.items()}
    lock = read(inputs["v8_lock"])
    protocol = read(inputs["v8_protocol"])
    if (digests["v8_lock"], digests["v8_protocol"], lock["protocol_sha256"]) != (
        SEAL,
        REGISTRATION,
        REGISTRATION,
    ):
        raise ValueError("changed registration")
    verify_sources(root.parent, lock, protocol)
    data: dict[str, list[dict[str, Any]]] = {}
    reports = {s: read(inputs["v8_" + s]) for s in STAGES}
    for stage, report in reports.items():
        if (report["stage"], report["registration"], report["lock_sha256"], report["version"]) != (
            stage,
            REGISTRATION,
            SEAL,
            protocol["version"],
        ):
            raise ValueError("mixed study registrations")
        data[stage] = report["cells"]
    scores = verdict(data, SEAL)
    if dump(scores) != dump(reports["confirm"]["scorecard"]):
        raise ValueError("stored scorecard differs from reconstructed scorecard")
    rows = data["confirm"]

    def compare(method: str) -> dict[str, Any]:
        delta = {
            c["cell"]: c["results"]["v8"]["correct"] - c["results"][method]["correct"] for c in rows
        }
        return dict(
            wins=sum(k > 0 for k in delta.values()),
            ties=sum(k == 0 for k in delta.values()),
            losses={s: k for s, k in delta.items() if k < 0},
        )

    misses = {c["cell"]: c["reps"] - c["results"]["v8"]["correct"] for c in rows}
    worst = max(rows + data["transfer"], key=lambda c: c["results"]["v8"]["mean_upper"])
    return dict(
        version="v8-research/1",
        inputs=digests,
        studies={stage: sum(c["reps"] for c in cells) for stage, cells in data.items()},
        tests=scores["tests"],
        preview_scorecard=scores["preview_scorecard"],
        leadership=scores["leadership"],
        stretch=scores["stretch"],
        runtime_preview=v8.PREVIEW,
        release="research only",
        operational_status=(
            "No native POSIX integration receipt for this build. "
            "The paid pilot remains gated separately."
        ),
        worst_cost=dict(
            cell=worst["cell"],
            mean=worst["results"]["v8"]["mean_launches"],
            upper=worst["results"]["v8"]["mean_upper"],
            maximum=scores["maximum"],
        ),
        primary_above20=sum(c["results"]["v8"]["above20"] for c in rows),
        primary_misses=sum(misses.values()),
        by_cell_misses=misses,
        primary_cell_comparisons={k: compare(k) for k in ("K10", "v7", "Tango")},
        scope=(
            "Cell differences count outcomes per 100000 draws. "
            "The preregistered pooled comparisons decide the statistical gates."
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    result = decision()
    if args.out is not None:
        write(args.out, result)
    elif dump(result) != dump(read(ROOT / "v8_release_results.json")):
        raise ValueError("release receipt mismatch")
    print(result["studies"], result["tests"], result["worst_cost"], result["release"])
