"""Run the fixture assertions used after wheel installation in CI."""

import json
import os
import subprocess
import sys
from pathlib import Path


def test_change_smoke_runs_both_comparisons_twice(tmp_path: Path) -> None:
    source = Path(".github/scripts/wheel_smoke.sh").read_text()
    start = source.index('timed "plan the change fixture"')
    script = (
        "set -euo pipefail\n"
        "root=$1\n"
        'timed() { shift; "$@"; }\n'
        "now() { echo 0; }\n"
        "record() { :; }\n"
        'fail() { echo "$*" >&2; exit 1; }\n' + source[start : source.index("leftover=", start)]
    )
    env = dict(os.environ, PATH=str(Path(sys.executable).parent) + ":" + os.environ["PATH"])
    result = subprocess.run(
        ["bash", "-c", script, "--", str(tmp_path)],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    for repeat in (1, 2):
        for version, verdict, rounds in (("old", "PASS", 4), ("new", "BLOCK", 1)):
            decisions = sorted(
                (tmp_path / f"change-{version}-{repeat}").glob("round-*/decision.json")
            )
            assert len(decisions) == rounds
            last = json.loads(decisions[-1].read_text())
            assert (last["verdict"], last["stopped_at_round"]) == (verdict, rounds)
