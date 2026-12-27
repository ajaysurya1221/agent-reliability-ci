"""Whose files a version loads, reads and is graded by (record 0047)."""

from __future__ import annotations

import json
import os
import sys
import time
from collections.abc import Mapping, Sequence
from pathlib import Path, PurePosixPath

import pytest

from arci.change_against import grading_changes
from arci.change_imports import Imports, hides_imports, interpreters, with_roots
from arci.change_reading import Reading, is_project_file, looks_like_test, may_grade, some
from arci.suite_schedule import Arm

NOWHERE = PurePosixPath()


class Python:
    """Answers the question where Python finds each module, once for each call."""

    def __init__(self, *answers: dict[str, list[tuple[str, Path]]]) -> None:
        self.answers = list(answers)
        self.asked: list[tuple[list[str], str | None]] = []

    def __call__(
        self, argv: Sequence[str], *, cwd: Path, env: Mapping[str, str], data: bytes = b""
    ) -> tuple[int, bytes, bytes]:
        self.asked.append((json.loads(data), env.get("PYTHONPATH")))
        found = {n: [(k, str(p)) for k, p in rows] for n, rows in self.answers.pop(0).items()}
        return 0, b"a .pth file prints this\n" + json.dumps(found).encode(), b""


def roots(
    tmp_path: Path, files: list[str], found: tuple[str, str], *after: str, changed: str = ""
) -> list[str] | str:
    """The new search folders if Python finds shop at found, or the refusal."""
    top, copy = tmp_path / "top", tmp_path / "copy"
    (tmp_path / "worktree/.git").mkdir(parents=True, exist_ok=True)
    first = {"shop": [(found[0], tmp_path / found[1])]}
    second = {"shop": [("other", tmp_path / after[0])]} if after else first
    imports = Imports(
        Python(first, second),
        top=top,
        copy=copy,
        files=files,
        others=files,
        changed=changed.split(),
    )
    try:
        return [Path(r).relative_to(copy).as_posix() for r in imports.roots(["py"], copy, {})]
    except ValueError as exc:
        return str(exc)


SRC = ["src/shop/__init__.py", "src/shop/core.py", "tests/test_a.py"]


def test_which_folder_python_has_to_look_in_first(tmp_path: Path) -> None:
    own = "copy/src/shop"
    assert roots(tmp_path, SRC, ("other", own)) == []
    assert roots(tmp_path, SRC, ("other", "top/src/shop"), own) == ["src"]
    assert roots(tmp_path, SRC, ("other", "worktree/src/shop"), own) == ["src"]
    assert roots(tmp_path, SRC, ("standard", "lib/shop")) == []
    # A package from elsewhere that only has the same name.
    assert roots(tmp_path, SRC, ("other", "worktree/lib/shop")) == []
    assert roots(tmp_path, SRC, ("installed", "site/shop")) == []
    # An installed copy of the package that changed.
    (tmp_path / "site/shop").mkdir(parents=True)
    (tmp_path / "site/shop/core.py").touch()
    assert roots(tmp_path, SRC, ("installed", "site/shop"), own, changed=SRC[1]) == ["src"]
    # The same in a folder without Git, such as /app in an image.
    (tmp_path / "app/src/shop").mkdir(parents=True)
    (tmp_path / "app/src/shop/core.py").touch()
    assert roots(tmp_path, SRC, ("other", "app/src/shop"), own, changed=SRC[1]) == ["src"]
    refused = roots(tmp_path, SRC, ("other", "top/src/shop"))
    assert "would load shop from" in refused and "not from the version under test" in refused


def test_two_folders_with_one_package_name(tmp_path: Path) -> None:
    both = ["a/shop/__init__.py", "b/shop/__init__.py"]
    assert roots(tmp_path, both, ("other", "top/b/shop"), "copy/b/shop") == ["b"]
    assert "cannot tell which of its folders" in roots(tmp_path, both, ("other", "top/c/shop"))


def test_a_renamed_package(tmp_path: Path) -> None:
    """The user's Python finds only the new name. The old version needs the same folder."""
    top, copy = tmp_path / "top", tmp_path / "copy"
    python = Python(
        {"store": [("other", top / "src/store")]}, {"shop": [("other", copy / "src/shop")]}
    )
    names = ["src/shop/__init__.py"], ["src/store/__init__.py"]
    changed = names[0] + names[1]
    imports = Imports(python, top=top, copy=copy, files=names[0], others=names[1], changed=changed)
    assert imports.roots(["py"], copy, {}) == [str(copy / "src")]
    assert python.asked == [(["shop", "src", "store"], None), (["shop", "src"], str(copy / "src"))]


def test_with_roots() -> None:
    assert with_roots({"A": "1"}, []) == {"A": "1"}
    assert with_roots({}, ["/a"]) == {"PYTHONPATH": "/a"}
    joined = os.pathsep.join(["/a", "/b", "/c"])
    assert with_roots({"PYTHONPATH": "/c"}, ["/a", "/b"]) == {"PYTHONPATH": joined}


def test_which_python_a_command_starts(tmp_path: Path) -> None:
    folder = tmp_path / "bin"
    folder.mkdir()
    suffix = ".exe" if os.name == "nt" else ""
    for name in ("python3", "node"):
        (folder / (name + suffix)).write_bytes(b"\x7fELF")
        (folder / (name + suffix)).chmod(0o755)
    python = str(folder / ("python3" + suffix))

    def found(command: list[str]) -> list[tuple[str, ...]]:
        return [
            (os.path.normcase(first), *rest)
            for first, *rest in interpreters(command, str(folder), tmp_path)
        ]

    expected = os.path.normcase(python)
    assert found(["python3", "-m", "pytest"]) == [(expected,)]
    assert found(["python3", "-I", "-B", "x.py", "-s"]) == [(expected, "-I", "-B")]
    assert found(["bash", "-c", "cd app && python3 -s run.py"]) == [(expected, "-s")]
    assert found(["python3", "-X", "dev", "-W", "ignore", "-B", "x.py"]) == [
        (expected, "-X", "dev", "-W", "ignore", "-B")
    ]
    assert found(["node", "run.js"]) == []
    if os.name == "nt":
        return
    lines = {
        "pytest": f"#!{python}\n",
        "long": f"#!/bin/sh\n'''exec' '{python}' \"$0\" \"$@\"\n' '''\n",
        "moved": "#!/bin/sh\n'''exec' \"$(dirname -- \"$(realpath -- \"$0\")\")\"/'python3' "
        '"$0" "$@"\n',
    }
    for name, text in lines.items():
        (folder / name).write_text(text)
        (folder / name).chmod(0o755)
        assert found([name, "x"]) == [(expected,)], name


CHANGED = ["src/a.py", "tests/unit/test_a.py", "tests/agent/test_b.py", "conftest.py"]


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("pytest", {"tests/unit/test_a.py": "tests", "tests/agent/test_b.py": "tests"}),
        ("pytest tests/agent", {"tests/agent/test_b.py": "tests/agent"}),
        (
            "pytest tests/agent/test_b.py::test_x",
            {"tests/agent/test_b.py": "tests/agent/test_b.py"},
        ),
        ("sh -c 'cd x && pytest tests/agent'", {"tests/agent/test_b.py": "tests/agent"}),
        ("pytest --cov=src tests/agent", {"tests/agent/test_b.py": "tests/agent"}),
        ("pytest --cov src tests/agent", {"tests/agent/test_b.py": "tests/agent"}),
        ("pytest --ignore=tests/unit", {"tests/agent/test_b.py": "tests"}),
        ("pytest tests --ignore tests/agent/test_b.py", {"tests/unit/test_a.py": "tests"}),
        ("python run.py src {out}", {"src/a.py": ""}),
        ("node run.js --suite=tests/agent", {"tests/agent/test_b.py": "tests/agent"}),
        ("python run.py --cases=src {out}", {"src/a.py": ""}),
        ("env CASES=src python run.py {out}", {"src/a.py": ""}),
        ("pytest -o pythonpath=src tests/agent", {"tests/agent/test_b.py": "tests/agent"}),
        ("npm test --prefix=src tests/agent", {"tests/agent/test_b.py": "tests/agent"}),
        ("sh -c 'PYTHONPATH=src pytest tests/agent'", {"tests/agent/test_b.py": "tests/agent"}),
    ],
)
def test_changes_that_may_grade_the_agent(command: str, expected: dict[str, str]) -> None:
    import shlex

    paths = {str(p) for f in CHANGED for p in (PurePosixPath(f), *PurePosixPath(f).parents)}
    found = grading_changes(CHANGED, shlex.split(command), paths, NOWHERE)
    assert found == {**expected, "conftest.py": "conftest.py"}


HOME = "services/agent"
MONOREPO = [
    f"{HOME}/core.py",
    f"{HOME}/prompt.txt",
    f"{HOME}/tests/unit/test_a.py",
    "tests/test_top.py",
    "bench/run.py",
    "bench/__main__.py",
    "cases/1.json",
]
CODE = {f"{HOME}/core.py": "", f"{HOME}/prompt.txt": ""}  # changed, but nothing to propose
TEST = {f"{HOME}/tests/unit/test_a.py": f"{HOME}/tests"}
TOP = {"tests/test_top.py": "tests"}
BENCH = {"bench/run.py": "bench/run.py"}


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("sh -c 'cd services/agent && pytest'", TEST),
        ("make -C services/agent eval", TEST),
        ("npm --prefix services/agent test", TEST),
        # Only the first part runs in that folder.
        ("sh -c '(cd services/agent && make) && pytest'", TEST | TOP),
        ("sh -c 'npm --prefix services/agent run build && pytest'", TEST | TOP),
        ("pytest services/agent", CODE | TEST),
        ("sh -c 'pip install ./services/agent && pytest tests'", CODE | TEST | TOP),
        # A name of tests or a marker is no folder.
        ("pytest -k cases tests", TOP),
        ("python -m pytest -m 'bench and cases' tests", TOP),
        ("sh -c 'python -m pytest -m \"bench and cases\" tests'", TOP),
        ("python -um bench.run {out}", BENCH),
        ("python -mbench.run {out}", BENCH),
        ("coverage run -m bench.run {out}", BENCH),
        ("python bench {out}", {"bench/__main__.py": "bench/__main__.py", "bench/run.py": ""}),
        ("python bench/run.py --cases cases", BENCH | {"cases/1.json": "cases"}),
        # Other ways to write a path.
        ("python bench/run.py --dir cases", BENCH | {"cases/1.json": "cases"}),
        ("python bench/run.py --cases 'cases/*.json'", BENCH | {"cases/1.json": "cases/1.json"}),
        ("python bench/run.py cases/0.json,cases/1.json", BENCH | {"cases/1.json": "cases/1.json"}),
        ("sh -c 'python bench/run.py $PWD/cases'", BENCH | {"cases/1.json": "cases"}),
        ("sh -c 'python bench/run.py <cases/1.json'", BENCH | {"cases/1.json": "cases/1.json"}),
        # pytest as a package that uv adds, or as an earlier part of the command.
        ("uv run --with pytest -m bench.run {out}", BENCH),
        ("uv run --module bench.run {out}", BENCH),
        ("sh -c 'pytest -q tests && uv run -m bench.run {out}'", BENCH | TOP),
    ],
)
def test_what_to_name_in_a_monorepo(command: str, expected: dict[str, str]) -> None:
    """--tests hides what it names, so ARCI never proposes a folder that also holds code."""
    import shlex

    paths = {str(p) for f in MONOREPO for p in (PurePosixPath(f), *PurePosixPath(f).parents)}
    assert grading_changes(MONOREPO, shlex.split(command), paths, NOWHERE) == expected


@pytest.mark.parametrize(
    ("command", "changed"),
    [
        ("pytest tests/agent", "README.md"),
        ("pytest tests/agent", "tests/unit/test_text.py"),
        ("pytest -m smoke tests/agent", "smoke.py"),  # a script with the name of the marker
        ("pytest -m smoke", "smoke.py"),
        ("sh -c 'cd agent && pytest tests'", "agent/core.py"),
        ("python -m bench.run {out}", "bench/plot.py"),
        ("python -m bench.run {out}", "tools/run.py"),
        ("python -m bench.run {out}", "run.py"),
        ("python bench/run.py {out}", "bench/plot.py"),
        ("env PYTHONPATH=src python -m bench.run {out}", "src/shop/log.py"),
    ],
)
def test_other_changed_files_do_not_stop_the_command(command: str, changed: str) -> None:
    import shlex

    files = [changed, "bench/run.py", "tests/agent/test_a.py", "agent/tests/test_b.py"]
    paths = {str(p) for f in files for p in (PurePosixPath(f), *PurePosixPath(f).parents)}
    assert grading_changes([changed], shlex.split(command), paths, NOWHERE) == {}


def test_a_changed_test_elsewhere_does_not_stop_the_command() -> None:
    paths = {"tests", "tests/agent", "tests/agent/test_b.py", "tests/unit/test_a.py"}
    argv = ["pytest", "tests/agent"]
    assert grading_changes(["tests/unit/test_a.py", "src/a.py"], argv, paths, NOWHERE) == {}
    # Without a path, pytest looks in the start folder, and for settings also above it.
    changed = ["web/tests/a.test.js", "web/conftest.py", "agent/tests/b.py", "conftest.py"]
    expected = {"agent/tests/b.py": "agent/tests", "conftest.py": "conftest.py"}
    start = PurePosixPath("agent")
    assert grading_changes(changed, ["pytest"], set(changed), start) == expected


def test_names() -> None:
    tests = ["tests/x.py", "a/test_x.py", "a/x_test.go", "x.spec.ts", "evals/a.json", "conftest.py"]
    assert all(map(looks_like_test, [*tests, "promptfooconfig.yaml", "a/pytest.ini"]))
    assert all(map(looks_like_test, ["app/tests.py", "test.py", "a/tests.csv", "my-tests.yaml"]))
    assert not any(map(looks_like_test, ["src/a.py", "contest.py", "src/testing.py", "latest.py"]))
    assert not any(map(looks_like_test, ["load_test_data.py", "ab_test_router.py"]))
    others = [".github/workflows/test.yml", "requirements-test.txt", "requirements/test.txt"]
    assert not any(map(looks_like_test, others))
    assert all(map(looks_like_test, ["tests/test_requirements.py", "requirements_test.py"]))
    assert all(map(may_grade, ["grader.py", "run_eval.py", "a/judge.md", "judges/x.txt"]))
    assert not any(map(may_grade, ["retrieval.py", "medieval.py", "upgrade.py"]))
    project = ["pyproject.toml", "uv.lock", "a/package.json", ".github/workflows/x.yml", "README"]
    assert all(map(is_project_file, project))
    assert not any(map(is_project_file, ["prompts/system.md", "config.toml", ".github/prompt.md"]))
    assert some(["b", "a"]) == "a, b" and some(list("dcba")) == "a, b, c and 1 more"


class Sides:
    """Two copies with the same names and other content, and a Reading of them."""

    def __init__(self, tmp_path: Path, changed: list[str], graders: list[str]) -> None:
        self.home = tmp_path.resolve()
        self.top = self.home / "top"
        self.folder = self.home / "p"
        self.copies: dict[Arm, Path] = {
            "baseline": self.folder / "a" / "top",
            "candidate": self.folder / "b" / "top",
        }
        files = ["shop/__init__.py", "shop/core.py", "prompt.txt", "test_x.py", "same.py"]
        for root in (self.top, *self.copies.values()):
            for name in files:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(root.parent.name)
        self.reading = Reading(self.folder, self.top, self.copies, changed, graders, files)

    def compiled(self, arm: Arm, source: Path) -> Path:
        prefix = Path(self.reading.environment(arm, {})["PYTHONPYCACHEPREFIX"])
        return prefix / source.parent.relative_to(source.anchor) / f"{source.stem}.x-1.pyc"

    def imported(self, arm: Arm, source: Path) -> None:
        compiled = self.compiled(arm, source)
        compiled.parent.mkdir(parents=True, exist_ok=True)
        compiled.touch()

    def reads(
        self,
        monkeypatch: pytest.MonkeyPatch,
        arm: Arm,
        *paths: Path,
        records: bool = True,
        first: bool = True,
    ) -> None:
        """What the access times would show. test_real_access_times uses the real ones."""

        def recorded(probe: Path) -> bool:
            return records

        def opened(reading: Reading, path: Path) -> bool:
            return path in paths

        monkeypatch.setattr("arci.change_reading._records_reads", recorded)
        (self.folder / "probe").touch()
        if first:
            self.reading.arm(arm)
        else:
            self.reading.watch(arm)
        monkeypatch.setattr(Reading, "_opened", opened)

    def older(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Every file of this test was there before the first launch."""

        def made(reading: Reading, arm: Arm, source: Path) -> bool:
            return False

        monkeypatch.setattr(Reading, "_made", made)


CORE_ONLY = ["shop/core.py"]


def test_what_a_first_run_has_to_show(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sides = Sides(tmp_path, ["shop/core.py", "prompt.txt"], ["test_x.py"])
    old, new = sides.copies["baseline"], sides.copies["candidate"]

    sides.reads(monkeypatch, "baseline")
    with pytest.raises(ValueError, match="first run of the old version read none of the changed"):
        sides.reading.check("baseline", first=True)
    sides.reads(monkeypatch, "baseline", old / "prompt.txt")
    assert sides.reading.check("baseline", first=True) == ["shop/core.py"]
    sides.reads(monkeypatch, "baseline", new / "prompt.txt")
    with pytest.raises(ValueError, match=r"used \S+prompt\.txt and not its own prompt\.txt"):
        sides.reading.check("baseline", first=True)
    sides.reads(monkeypatch, "candidate", old / "prompt.txt")
    with pytest.raises(ValueError, match=r"new version used \S+prompt\.txt and not its own"):
        sides.reading.check("candidate", first=True)
    sides.reads(monkeypatch, "candidate", new / "prompt.txt", new / "test_x.py")
    with pytest.raises(ValueError, match=r"test_x\.py looks like a test, changed, and was read"):
        sides.reading.check("candidate", first=True)
    sides.reads(monkeypatch, "candidate", new / "shop/core.py", new / "prompt.txt")
    assert sides.reading.check("candidate", first=True) == []


def test_whose_code_ran(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sides = Sides(tmp_path, CORE_ONLY, [])
    old, new = sides.copies["baseline"], sides.copies["candidate"]
    sides.reads(monkeypatch, "baseline", records=False)
    with pytest.raises(ValueError, match="cannot see here which files a command reads"):
        sides.reading.check("baseline", first=True)
    sides.imported("baseline", old / "shop/core.py")
    sides.reading.check("baseline", first=True)
    sides.reads(monkeypatch, "candidate", records=False)
    sides.imported("candidate", new / "shop/core.py")
    sides.reading.check("candidate", first=True)
    # A later launch loads an unchanged module from the wrong place. Its prompt would be wrong.
    sides.imported("candidate", sides.top / "same.py")
    with pytest.raises(ValueError, match=r"new version used \S+same\.py and not its own same\.py"):
        sides.reading.check("candidate", first=False)


def test_options_that_hide_imports() -> None:
    hidden = ["-B", "-E", "-I", "-uB", "-X dev -B", "-X pycache_prefix=/x", "-Xpycache_prefix=/x"]
    assert all(hides_imports(["python", *text.split()]) for text in hidden)
    assert not any(hides_imports(["python", *text.split()]) for text in ["", "-u", "-X dev -W B"])


def test_a_script_that_no_log_shows_may_have_read_a_changed_test(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without access times, `python run.py` leaves no trace of run.py itself."""
    sides = Sides(tmp_path, CORE_ONLY, ["test_x.py"])
    sides.reads(monkeypatch, "baseline", records=False)
    sides.imported("baseline", sides.copies["baseline"] / "shop/core.py")
    with pytest.raises(ValueError, match="changed, and may have been read by the command"):
        sides.reading.check("baseline", first=True)


@pytest.mark.parametrize("most", [True, False])
def test_another_checkout(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, most: bool) -> None:
    """A second clone gives both sides the same code. A small project with the same name can not."""
    sides = Sides(tmp_path, ["prompt.txt"], [])
    sides.older(monkeypatch)
    other = sides.home / "clone"
    (other / ".git").mkdir(parents=True)
    for name in sides.reading.files if most else ["same.py"]:
        (other / name).parent.mkdir(exist_ok=True)
        (other / name).touch()
    sides.reads(monkeypatch, "baseline", sides.copies["baseline"] / "prompt.txt")
    sides.imported("baseline", other / "same.py")
    if most:
        with pytest.raises(ValueError, match=r"old version used \S+same\.py and not its own"):
            sides.reading.check("baseline", first=True)
    else:
        assert sides.reading.check("baseline", first=True) == []


def test_a_sibling_from_the_same_template(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Every project has a README.md and a pyproject.toml, so they do not make a checkout."""
    sides = Sides(tmp_path, ["prompt.txt"], [])
    sides.older(monkeypatch)
    same = ["README.md", "pyproject.toml", "uv.lock", ".gitignore", ".python-version", "LICENSE"]
    sides.reading.files = [*sides.reading.files, *same]
    library = sides.home / "common"
    for name in (".git/HEAD", *same, "src/common/__init__.py"):
        (library / name).parent.mkdir(parents=True, exist_ok=True)
        (library / name).touch()
    sides.reads(monkeypatch, "baseline", sides.copies["baseline"] / "prompt.txt")
    sides.imported("baseline", library / "src/common/__init__.py")
    assert sides.reading.check("baseline", first=True) == []


def test_a_changed_file_that_the_command_writes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The command may have read its own text there. ARCI says that it cannot tell."""
    sides = Sides(tmp_path, ["prompt.txt"], [])
    own = sides.copies["baseline"] / "prompt.txt"
    sides.reads(monkeypatch, "baseline", own)
    own.write_text("written by the command")
    with pytest.raises(ValueError, match=r"It wrote, moved or deleted prompt\.txt, and this hides"):
        sides.reading.check("baseline", first=True)


def test_code_it_made(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """An agent that works in a clone of its own folder, or in a worktree next to it."""
    sides = Sides(tmp_path, ["prompt.txt"], [])
    old = sides.copies["baseline"]
    sides.reads(monkeypatch, "baseline", old / "prompt.txt")
    for place in (old.parent / "work", sides.home / "clone"):
        (place / ".git").mkdir(parents=True)
        for name in sides.reading.files:
            (place / name).parent.mkdir(exist_ok=True)
            (place / name).touch()
        sides.imported("baseline", place / "same.py")
    assert sides.reading.check("baseline", first=True) == []


@pytest.mark.parametrize("same", [True, False])
def test_installed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, same: bool) -> None:
    """Built and installed by the command itself, or left from another version. In that case a
    linter that opens the file of the copy is no proof."""
    sides = Sides(tmp_path, CORE_ONLY, [])
    library = sides.home / "lib/site-packages/shop"
    library.mkdir(parents=True)
    (library / "core.py").write_text("a" if same else "something else")
    linted = [] if same else [sides.copies["baseline"] / "shop/core.py"]
    sides.reads(monkeypatch, "baseline", *linted)
    sides.imported("baseline", library / "core.py")
    if same:
        sides.reading.check("baseline", first=True)
    else:
        with pytest.raises(ValueError, match="not its own shop/core"):
            sides.reading.check("baseline", first=True)


def test_installed_and_added(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The change adds a module, and the environment holds an installed copy with it."""
    sides = Sides(tmp_path, CORE_ONLY, [])
    old = sides.copies["baseline"]
    (old / "shop/core.py").unlink()
    library = sides.home / "lib/site-packages/shop"
    library.mkdir(parents=True)
    (library / "core.py").write_text("b")
    sides.reads(monkeypatch, "baseline")
    sides.imported("baseline", library / "core.py")
    with pytest.raises(ValueError, match=r"old version used .* not its own shop/core"):
        sides.reading.check("baseline", first=True)
    # The change adds the whole package, and the old version always used the installed one.
    (old / "shop/__init__.py").unlink()
    (old / "shop").rmdir()
    assert sides.reading.check("baseline", first=True) == []


def test_left_by_the_other(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The command builds into a fixed folder and does not replace what is already there."""
    sides = Sides(tmp_path, CORE_ONLY, [])
    library = sides.home / "lib/shop"
    library.mkdir(parents=True)
    for arm in sides.copies:
        own = sides.copies[arm] / "shop/core.py"
        sides.reads(monkeypatch, arm, own)
        if arm == "baseline":
            (library / "core.py").write_text(own.read_text())
        sides.imported(arm, library / "core.py")
        if arm == "baseline":
            assert sides.reading.check(arm, first=True) == []
            time.sleep(0.05)  # ARCI restores the other copy in between
    with pytest.raises(ValueError, match=r"new version used .* not its own shop/core"):
        sides.reading.check("candidate", first=True)


@pytest.mark.parametrize("mark", ["__init__.py", "encodings/__init__.py"], ids=["a", "b"])
def test_a_namesake(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mark: str) -> None:
    """v/shop/core.py belongs to another package or to Python. It is no proof and no error."""
    sides = Sides(tmp_path, CORE_ONLY, [])
    sides.older(monkeypatch)
    vendor = sides.home / "site-packages/v"
    (vendor / "shop").mkdir(parents=True)
    for name in (mark, "shop/__init__.py", "shop/core.py"):
        (vendor / name).parent.mkdir(exist_ok=True)
        (vendor / name).write_text("other")
    sides.reads(monkeypatch, "baseline")
    sides.imported("baseline", vendor / "shop/core.py")
    with pytest.raises(ValueError, match="read none of the changed files"):
        sides.reading.check("baseline", first=True)


@pytest.mark.parametrize("place", ["v/shop", "shop"])
def test_next_to_its_own(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, place: str) -> None:
    """langgraph/graph/state.py next to graph/state.py, and the agents package of an SDK next to
    app/agents. Both modules are imported, and only a full copy is a stale install."""
    sides = Sides(tmp_path, CORE_ONLY, [])
    sides.reading.files = [*sides.reading.files, "shop/a.py", "shop/b.py"]
    own = sides.copies["baseline"] / "shop/core.py"
    installed = sides.home / "site-packages" / place
    installed.mkdir(parents=True)
    (installed / "core.py").write_text("other")
    sides.reads(monkeypatch, "baseline", own)
    sides.imported("baseline", installed / "core.py")
    sides.imported("baseline", own)
    assert sides.reading.check("baseline", first=True) == []
    for name in ("a.py", "b.py"):
        (installed / name).touch()
    if place == "shop":
        with pytest.raises(ValueError, match=r"old version used .* not its own shop/core"):
            sides.reading.check("baseline", first=True)


def test_added_and_deleted_files(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sides = Sides(tmp_path, ["prompt.txt", "shop/core.py"], [])
    old, new = sides.copies["baseline"], sides.copies["candidate"]
    (old / "shop/core.py").unlink()  # added by the change
    sides.reads(monkeypatch, "baseline")
    assert sides.reading.check("baseline", first=True) == ["prompt.txt"]
    sides.reads(monkeypatch, "candidate")
    with pytest.raises(ValueError, match="first run of the new version read none"):
        sides.reading.check("candidate", first=True)
    sides.reads(monkeypatch, "candidate", new / "prompt.txt")
    with pytest.raises(ValueError, match=r"new version read prompt\.txt, but the old version read"):
        sides.reading.check("candidate", first=True)
    sides.reads(monkeypatch, "candidate", new / "shop/core.py")
    assert sides.reading.check("candidate", first=True) == ["prompt.txt"]


def test_a_change_that_only_deletes_a_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    sides = Sides(tmp_path, ["prompt.txt"], [])
    old, new = sides.copies["baseline"], sides.copies["candidate"]
    (new / "prompt.txt").unlink()
    sides.reads(monkeypatch, "baseline", old / "prompt.txt")
    sides.reading.check("baseline", first=True)
    sides.reads(monkeypatch, "candidate")
    assert sides.reading.check("candidate", first=True) == []


def test_a_new_version_that_reads_no_change(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The old version read its own prompt, and the new one runs something else."""
    sides = Sides(tmp_path, ["prompt.txt"], [])
    sides.reads(monkeypatch, "baseline", sides.copies["baseline"] / "prompt.txt")
    sides.reading.check("baseline", first=True)
    sides.reads(monkeypatch, "candidate")
    with pytest.raises(
        ValueError, match=r"first run of the new version read none .*\(prompt\.txt\)"
    ):
        sides.reading.check("candidate", first=True)


@pytest.mark.skipif(os.name == "nt", reason="needs symbolic links")
def test_a_link_shows_the_file_that_it_leads_to(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The change moves a link from one prompt to another. Only the prompt itself is ever read."""
    sides = Sides(tmp_path, ["current.txt", "folder"], [])
    leads: dict[Arm, str] = {"baseline": "prompt.txt", "candidate": "same.py"}
    for arm, target in leads.items():
        copy = sides.copies[arm]
        (copy / "current.txt").symlink_to(target)
        (copy / "folder").symlink_to("shop", target_is_directory=True)
        sides.reads(monkeypatch, arm, copy / target)
        assert sides.reading.check(arm, first=True) == ["folder"]
        sides.reads(monkeypatch, arm, copy / "shop/core.py")
        assert sides.reading.check(arm, first=True) == ["current.txt"]


def test_real_access_times(tmp_path: Path) -> None:
    """On a system that records them. Otherwise the refusal above is the right answer."""
    sides = Sides(tmp_path, ["prompt.txt"], [])
    sides.reading.arm("baseline")
    (sides.copies["baseline"] / "prompt.txt").read_text()
    try:
        sides.reading.check("baseline", first=True)
    except ValueError as exc:
        assert "cannot see here" in str(exc)
        assert sys.platform == "win32" or os.environ.get("CI") is None, "CI must record reads"
        return
    sides.reading.arm("candidate")
    with pytest.raises(ValueError, match="first run of the new version read none"):
        sides.reading.check("candidate", first=True)


def test_forget(tmp_path: Path) -> None:
    """Python takes a compiled file for current if the source has the same size and second."""
    sides = Sides(tmp_path, CORE_ONLY, [])
    own, library = sides.copies["baseline"] / "shop/core.py", sides.home / "lib/x.py"
    sides.imported("baseline", own)
    sides.imported("baseline", library)
    sides.imported("candidate", own)
    sides.reading.forget("baseline")
    assert not sides.compiled("baseline", own).exists()
    assert sides.compiled("baseline", library).exists()  # compiling this again takes long
    assert sides.compiled("candidate", own).exists()


class Launches:
    """Launches that read, write and move files, and what ARCI says about their results."""

    def __init__(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.sides = Sides(tmp_path, ["prompt.txt"], [])
        self.monkeypatch = monkeypatch
        self.result = self.sides.home / "result.csv"
        self.committed = dict.fromkeys(
            ("results.csv", "golden.csv", "score.db", "src/report.py"), "x,pass\n"
        )

    def run(
        self, arm: Arm, *read: str, gives: str, wrote: str = "", moved: str = ""
    ) -> tuple[str | None, bool, list[str]]:
        copy = self.sides.copies[arm]
        for name, text in self.committed.items():
            (copy / name).parent.mkdir(exist_ok=True)
            (copy / name).write_text(text)
            os.utime(copy / name, (1_600_000_000, 1_600_000_000))
        first = arm not in self.sides.reading.began
        self.sides.reads(self.monkeypatch, arm, *(copy / name for name in read), first=first)
        self.result.unlink(missing_ok=True)
        if moved:
            (copy / moved).rename(self.result)
        else:
            self.result.write_text(gives)
        if wrote:
            (copy / wrote).write_text(gives)
        return self.sides.reading.old_results(arm, self.result, first=first)


def test_results_of_an_earlier_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A script without set -e copies the committed results after its evaluation stopped early."""
    runs = Launches(tmp_path, monkeypatch)
    nothing = (None, False, [])
    # Written in this run and then copied to {out}. Next, written to {out} directly.
    assert runs.run("baseline", "results.csv", gives="x,fail\n", wrote="results.csv") == nothing
    assert runs.run("baseline", gives="x,pass\n") == nothing
    # A later run of either version stops early.
    old = ("results.csv", True, ["results.csv"])
    assert runs.run("baseline", "results.csv", gives="x,pass\n") == old
    assert runs.run("candidate", "results.csv", gives="x,pass\n") == old
    # It converts the older file, so its own results differ from that file.
    converted = (None, False, ["results.csv"])
    assert runs.run("candidate", "results.csv", gives='[{"x": true}]') == converted
    # A launch moves the file: the new one, and then the older one.
    assert runs.run("baseline", gives="", moved="results.csv") == ("results.csv", True, [])


def test_the_first_run_hands_in_an_older_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for number, (read, moved) in enumerate((("golden.csv", ""), ("", "golden.csv"))):
        (tmp_path / str(number)).mkdir()
        runs = Launches(tmp_path / str(number), monkeypatch)
        reads = [read] if read else []
        given = runs.run("baseline", *reads, gives="x,pass\n", moved=moved)
        assert given == ("golden.csv", True, [])


def test_a_file_that_the_results_are_compared_with(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No launch writes it. `cmp` does not even read it if the sizes differ."""
    runs = Launches(tmp_path, monkeypatch)
    assert runs.run("baseline", gives="x,not\n1") == (None, False, [])
    assert runs.run("baseline", "golden.csv", gives="x,fail\n") == (None, False, [])
    assert runs.run("baseline", "golden.csv", gives="x,pass\n") == ("golden.csv", False, [])


def test_files_that_the_agent_writes_now_and_then(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Code is no results file, whatever its name. ARCI names all others, in a fixed order."""
    runs = Launches(tmp_path, monkeypatch)
    written = ("score.db", "src/report.py", "results.csv")
    for name in written:
        runs.run("baseline", gives="x,fail\n", wrote=name)
    seen = runs.run("candidate", *written, gives="x,fail\n")
    assert seen == (None, False, ["results.csv", "score.db"])


def test_installed_packages_hold_no_results(tmp_path: Path) -> None:
    sides = Sides(tmp_path, ["prompt.txt"], [])
    copy = sides.copies["baseline"]
    package = copy / "node_modules/x/results.json"
    package.parent.mkdir(parents=True)
    package.write_text("[]")
    sides.reading.arm("baseline")
    sides.reading.watch("baseline")
    watched = sides.reading._armed  # pyright: ignore[reportPrivateUsage]
    assert copy / "same.py" in watched and package not in watched


def test_an_installed_module_of_one_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A step such as a linter opens src/agent.py, and the agent runs the installed one."""
    sides = Sides(tmp_path, ["src/agent.py"], [])
    own = sides.copies["candidate"] / "src/agent.py"
    installed = sides.home / "site-packages/agent.py"
    for path, text in ((own, "new"), (installed, "old")):
        path.parent.mkdir(parents=True)
        path.write_text(text)
    sides.older(monkeypatch)
    sides.reads(monkeypatch, "candidate", own)
    sides.imported("candidate", installed)
    with pytest.raises(ValueError, match=r"used \S+agent\.py and not its own src/agent\.py"):
        sides.reading.check("candidate", first=True)
    installed.write_text("new")
    assert sides.reading.check("candidate", first=True) == []
    installed.write_text("a namesake")
    sides.imported("candidate", own)
    assert sides.reading.check("candidate", first=True) == []


def test_an_installed_prompt(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The command builds a wheel, which opens the prompt, but pip keeps the installed package if
    the version number is the same."""
    sides = Sides(tmp_path, ["src/shop/prompts/a.txt"], [])
    sides.reading.files = frozenset({"src/shop/prompts/a.txt", "src/shop/core.py"})
    own = sides.copies["candidate"] / "src/shop"
    installed = sides.home / "site-packages/shop"
    for path, text in ((own, "new"), (installed, "old")):
        (path / "prompts").mkdir(parents=True)
        (path / "prompts/a.txt").write_text(text)
        (path / "core.py").write_text("")
    sides.older(monkeypatch)
    sides.reads(monkeypatch, "candidate", own / "prompts/a.txt")
    assert sides.reading.check("candidate", first=True) == []
    sides.imported("candidate", installed / "core.py")
    with pytest.raises(ValueError, match=r"used \S+a\.txt and not its own src/shop/prompts/a\.txt"):
        sides.reading.check("candidate", first=True)
    (installed / "core.py").unlink()  # an SDK can have a package of the same name
    assert sides.reading.check("candidate", first=True) == []
    (installed / "core.py").touch()
    # A folder with nothing but prompts is an input of the installed package.
    sides.reading.files = frozenset({"src/shop/prompts/a.txt"})
    assert sides.reading.check("candidate", first=True) == []
    sides.reading.files = frozenset({"src/shop/prompts/a.txt", "src/shop/core.py"})
    sides.imported("candidate", own / "core.py")  # an SDK can have a package of the same name
    assert sides.reading.check("candidate", first=True) == []


def test_a_configuration_that_the_command_wrote_first(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Nothing shows that it read the one with the full path."""
    sides = Sides(tmp_path, CORE_ONLY, [])
    config = sides.copies["candidate"] / "prompt.txt"
    sides.reads(monkeypatch, "candidate", config)
    assert sides.reading.opened("candidate", "prompt.txt")
    config.write_text("with relative paths")
    read = sides.reading.began["candidate"] + 10**9
    wrote = read + 10**9
    os.utime(config, ns=(read, wrote))
    assert sides.reading.opened("candidate", "prompt.txt")
    os.utime(config, ns=(wrote + 10**9, wrote))
    assert not sides.reading.opened("candidate", "prompt.txt")
    os.utime(config, ns=(read - 10**10, wrote - 10**10))  # copied from another file
    assert not sides.reading.opened("candidate", "prompt.txt")
    other = config.with_name("other.txt")
    other.write_text("with relative paths")
    os.utime(other, ns=(read, wrote))
    other.replace(config)  # its time says nothing about the first one
    assert not sides.reading.opened("candidate", "prompt.txt")
    assert not sides.reading.opened("candidate", "none.txt")
    core = sides.copies["candidate"] / "shop/core.py"
    sides.imported("candidate", core)
    assert sides.reading.opened("candidate", "shop/core.py")
    core.write_text("with relative paths")
    assert not sides.reading.opened("candidate", "shop/core.py")
    core.unlink()
    assert not sides.reading.opened("candidate", "shop/core.py")
    if os.name == "posix":
        core.symlink_to("removed.py")
        assert not sides.reading.opened("candidate", "shop/core.py")
