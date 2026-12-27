"""sample.sh must keep the trace of a broken launch, and never count one that is not complete."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from bench.decafclaw_history.practice import changes
from bench.decafclaw_history.report import HERE

COMMIT = "0123abcd"
LAUNCH = """\
import os, sys
args = sys.argv[1:]
out = args[args.index("--out") + 1]
counter = os.path.join(os.environ["HOME"], "count")
count = int(open(counter).read()) + 1 if os.path.exists(counter) else 1
open(counter, "w").write(str(count))
print(count, *args)
open(out, "w").write("task_id,outcome\\n")
if count in {BROKEN}:
    sys.exit("no answer for x")
"""


def sample(tmp_path: Path, broken: set[int], *args: str) -> subprocess.CompletedProcess[str]:
    here = tmp_path / "here"
    here.mkdir(exist_ok=True)
    for name in ("sample.sh", "clean.sh"):
        shutil.copy2(HERE / name, here / name)
    (here / "changes.csv").write_text(f"commit,merged,skip,cases,tests\n{COMMIT}ff,,x y,1,none\n")
    (here / "launch.py").write_text(LAUNCH.replace("{BROKEN}", str(broken or "()")))
    change = tmp_path / "work" / "changes" / COMMIT
    if not change.exists():
        change.mkdir(parents=True)
        (tmp_path / "work" / "venv" / COMMIT / "bin").mkdir(parents=True)
        (tmp_path / "work" / "venv" / COMMIT / "bin" / "python").symlink_to(sys.executable)
        git = ["git", "-C", str(change), "-c", "user.name=x", "-c", "user.email=x@example.org"]
        subprocess.run([*git, "init", "-q"], check=True)
        for text in ("old", "new"):
            (change / "text").write_text(text)
            subprocess.run([*git, "add", "text"], check=True)
            subprocess.run([*git, "commit", "-qm", text], check=True)
    return subprocess.run(
        [str(here / "sample.sh"), str(tmp_path / "work"), COMMIT, *args],
        env={"PATH": os.environ["PATH"], "HOME": str(tmp_path)},
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )


def test_both_versions_take_turns(tmp_path: Path) -> None:
    done = sample(tmp_path, set(), "2", "out")
    assert (done.returncode, done.stderr) == (0, "")
    out = tmp_path / "out"
    assert [(out / f"{v}-source" / "text").read_text() for v in ("old", "new")] == ["old", "new"]
    order = {(out / f"{n}.stdout").read_text().split()[0]: n for n in ("001-old", "001-new")}
    order |= {(out / f"{n}.stdout").read_text().split()[0]: n for n in ("002-old", "002-new")}
    assert order == {"1": "001-old", "2": "001-new", "3": "002-new", "4": "002-old"}
    said = (out / "001-old.stdout").read_text()
    assert "--skip x --skip y --source out/old-source --cases out/new-source/evals" in said
    assert "--complete" in said
    for version in ("old", "new"):
        assert f"--tools out/{version}-tools.json" in (out / f"001-{version}.stdout").read_text()


def test_one_version_only(tmp_path: Path) -> None:
    assert sample(tmp_path, set(), "2", "out", "new").returncode == 0
    assert [path.name for path in sorted((tmp_path / "out").glob("*.csv"))] == [
        "001-new.csv",
        "002-new.csv",
    ]


def test_a_broken_launch_is_made_again_and_leaves_a_trace(tmp_path: Path) -> None:
    done = sample(tmp_path, {2}, "1", "out")
    assert done.returncode == 0
    out = tmp_path / "out"
    broken = list(out.glob("001-new.broken-*"))
    assert sorted(path.suffix for path in broken) == [".stderr", ".stdout"]
    assert (out / "001-new.stdout").read_text().split()[0] == "3"
    assert not list(out.glob("*.part"))


def test_it_stops_after_three_and_goes_on_later(tmp_path: Path) -> None:
    done = sample(tmp_path, {2, 3, 4}, "1", "out")
    assert (done.returncode, "three launches in a row" in done.stderr) == (1, True)
    out = tmp_path / "out"
    assert [path.name for path in out.glob("*.csv")] == ["001-old.csv"]
    (out / "001-new.stdout").write_text("stopped by hand")
    (out / "001-new.stderr").write_text("")
    assert sample(tmp_path, set(), "1", "out").returncode == 0
    texts = [path.read_text() for path in out.glob("001-new.broken-*.stdout")]
    assert "stopped by hand" in texts
    assert (out / "001-old.stdout").read_text().split()[0] == "1"


def test_a_run_leaves_out_the_same_cases_as_its_sample(tmp_path: Path) -> None:
    skipped = {change["commit"][:8]: change["skip"].split() for change in changes()}["38a7a7e8"]
    (tmp_path / "changes" / "38a7a7e8").mkdir(parents=True)
    arci = tmp_path / "arci"
    arci.write_text('#!/bin/sh\nprintf "%s\\n" "$@"\n')
    arci.chmod(0o755)
    for script, args in (("compare.sh", ()), ("switch.sh", ("large", "small"))):
        done = subprocess.run(
            [str(HERE / script), str(tmp_path), "38a7a7e8", *args, "out"],
            env={"PATH": f"{tmp_path}:{os.environ['PATH']}"},
            capture_output=True,
            text=True,
            check=True,
        )
        commands = [line for line in done.stdout.splitlines() if "launch.py" in line]
        assert len(commands) == 1 + (script == "switch.sh")
        for command in commands:
            assert [word for word in command.split() if word in skipped] == skipped
            assert command.count("--skip") == len(skipped) == 2


@pytest.mark.parametrize("name", ["compare.sh", "sample.sh", "switch.sh", "setup.sh", "clean.sh"])
def test_the_scripts_can_run(name: str) -> None:
    assert os.access(HERE / name, os.X_OK)
    subprocess.run(["sh", "-n", str(HERE / name)], check=True)
