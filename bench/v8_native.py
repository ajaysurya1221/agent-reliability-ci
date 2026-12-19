"""Run the native, offline v8 integration gate and emit a reviewable digest.

A successful receipt is one input to independent review. This command cannot
change the release setting, collect outcomes from providers or spend credits.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from arci.paired_change_launch import require_posix
from bench.tuned.archive import digest, dump, write
from bench.v8_release import ROOT

TESTS = (
    "tests/unit/action/test_interval_inputs.py",
    "tests/unit/action/test_centered_inputs.py",
    "tests/unit/action/test_v8_inputs.py",
    "tests/unit/change/test_v8_integration.py",
    "tests/unit/paired_change/test_dispatch_v2.py",
    "tests/unit/paired_change/test_experiment.py",
)
REQUIRED = {
    "test_real_interval_campaign_publishes_the_verified_report",
    "test_unreleased_rules_do_not_reach_install",
    "test_disabled_preview_stays_red_when_inconclusive_is_allowed",
    "test_v8_campaign_replay_and_report",
    "test_two_native_rounds",
    "test_prewarmed_default_dispatch",
    "test_real_paired_launch",
    "test_native_dispatch_aborts",
    "test_interrupted_release_wave",
    "test_interrupt_during_slot_preparation",
    "test_deadline_records_both_timeouts_and_stops_descendants",
    "test_interrupt_during_cleanup",
}


def cases(xml: bytes) -> list[str]:
    """Reject partial reports, including pytest skips and missing process tests."""
    report = ET.fromstring(xml)
    nodes = list(report.iter("testcase"))
    names = [(row.get("classname") or "") + "::" + (row.get("name") or "") for row in nodes]
    functions = {row.get("name", "").split("[")[0] for row in nodes}
    if not REQUIRED.issubset(functions) or len(set(names)) != len(nodes):
        raise ValueError("missing or duplicate native test")
    if any(next(report.iter(tag), None) is not None for tag in ("skipped", "failure", "error")):
        raise ValueError("skipped or failed native test")
    return sorted(names)


def manifest() -> str:
    base = ROOT.parent
    files = [
        *TESTS,
        "action.yml",
        "bench/v8_native.py",
        "bench/research.py",
        "bench/research_paired.py",
        "tests/unit/change/research_fixture.py",
        "tests/unit/change/test_interval_campaign.py",
        "tests/unit/change/test_interval_replay.py",
        "tests/unit/action/test_change_mode.py",
    ]
    files.extend(p.relative_to(base).as_posix() for p in (base / "src/arci").rglob("*.py"))
    files.extend(
        p.relative_to(base).as_posix()
        for p in (base / "tests/unit/paired_change").glob("grade*.py")
    )
    return sha256(dump({key: digest(base / key) for key in files})).hexdigest()


def run() -> dict[str, Any]:
    require_posix()
    before = manifest()
    env = os.environ.copy()
    env.pop("PYTEST_ADDOPTS", None)
    env["PYTHONPATH"] = os.pathsep.join((str(ROOT.parent / "src"), str(ROOT.parent)))
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
    with TemporaryDirectory(prefix="arci-native-") as folder:
        out = Path(folder) / "native.xml"
        subprocess.run(
            [
                sys.executable,
                "-B",
                "-m",
                "pytest",
                "-q",
                "--tb=short",
                "-o",
                "addopts=",
                "-p",
                "no:cacheprovider",
                "--junitxml",
                str(out),
                *TESTS,
            ],
            check=True,
            timeout=840,
            env=env,
            cwd=ROOT.parent,
        )
        passed = cases(out.read_bytes())
    if manifest() != before:
        raise ValueError("sources changed during native test")
    return dict(
        version="centered-native/2",
        scope="Local offline integration only",
        platform=sys.platform,
        python=sys.version.split()[0],
        time_utc=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        eligible_for_ci=False,
        interpreter_sha256=digest(Path(sys.executable)),
        source_sha256=before,
        files=list(TESTS),
        passed=len(passed),
        cases_sha256=sha256(dump(passed)).hexdigest(),
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    if args.out.exists():
        cli.error("use a fresh output file")
    try:
        receipt = run()
    except (ValueError, OSError, subprocess.SubprocessError, ET.ParseError) as exc:
        cli.error(str(exc))
    write(args.out, receipt)
    print("Native integration receipt", digest(args.out))
