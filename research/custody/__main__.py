"""Verify the archives, optionally comparing a full clone or running Slack's pinned replay."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory

from . import (
    HERE,
    NOTE,
    NOTE_FOLDER,
    NOTE_TREE,
    OFFLINE,
    ROOT,
    STUDIES,
    pack,
    restored,
    source,
    verify,
)
from .registered import stage

GRID = (
    "tests/unit/slack_eval/test_slack_study.py::"
    "test_complete_grid_and_multiplicity_without_numerical_extras"
)
PHASES = "tests/unit/slack_selection/test_slack_evidence.py::test_reconstruct_both_phases"


def compare() -> None:
    """Check source membership against both public commits in a full offline clone."""
    env = {**os.environ, **OFFLINE}
    tree = subprocess.check_output(
        ["git", "rev-parse", "--verify", f"{NOTE}:{NOTE_FOLDER}"], cwd=ROOT, env=env
    )
    if tree.strip() != NOTE_TREE.encode():
        raise ValueError("unexpected Note-0 evidence tree")
    for study in STUDIES:
        data = (HERE / study.name).read_bytes()
        contents = source(study, env)
        if contents != verify(study, data):
            raise ValueError(f"{study.name} differs from the original Git data")
        if pack(contents) != data:
            raise ValueError(f"{study.name} differs after repacking, check encoder versions")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", action="store_true", help="also require the original commits")
    parser.add_argument("--test", action="store_true", help="run the unchanged Slack grid test")
    parser.add_argument("--validator", action="store_true", help="test the grid and both phases")
    args = parser.parse_args()
    if args.compare:
        compare()
    with restored() as env:
        for study in STUDIES:
            count = sum(len(files) for files, _ in study.groups)
            print(f"{study.name} verified {count} blobs, SHA-256 {study.sha256}", flush=True)
        if args.test or args.validator:
            if args.validator and find_spec("agentstats") is None:
                parser.error("--validator requires agentstats in the registered validator")
            env.pop("PYTEST_ADDOPTS", None)
            env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
            env.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
            with TemporaryDirectory(prefix="arci-archive-") as directory:
                view = Path(directory) / "registered"
                stage(view)
                env["PYTHONPATH"] = os.pathsep.join(
                    ("src", ".", *env.get("PYTHONPATH", "").split(os.pathsep))
                )
                return subprocess.call(
                    [
                        sys.executable,
                        "-B",
                        "-m",
                        "pytest",
                        "-q",
                        "-o",
                        "addopts=",
                        "-p",
                        "no:cacheprovider",
                        GRID,
                        *([PHASES] if args.validator else []),
                    ],
                    cwd=view,
                    env=env,
                )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
