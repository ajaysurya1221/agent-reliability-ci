"""What check-change --against tells the user to do (record 0047)."""

from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

from arci.change_budget import BudgetTracker
from arci.cli import main
from tests.unit.change.against_repo import CHECK, CORE, FILES, WORSE, Repo, report, run

Capture = pytest.CaptureFixture[str]
SAME = "0 \n"  # another text, but the agent answers as before
FIRST_RUN = "First run of the old version"
NEITHER = "In neither version"


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Repo:
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)  # it changes what ARCI says next
    return Repo(tmp_path / "shop", monkeypatch)


def on_main(repo: Repo, files: dict[str, str]) -> None:
    """Both versions start from these files, and the branch has no change yet."""
    repo.write(files)
    repo.commit("Second version")
    repo.git("branch", "-f", "main")


def reason(shown: str) -> str:
    """What ARCI prints below the line with the ERROR verdict."""
    after = shown.partition("VERDICT: ERROR (exit 3)\n")[2]
    assert after, shown
    return after.partition("\n")[0]


def notes(shown: str) -> list[str]:
    """What ARCI prints before the first run."""
    before, found, _ = shown.partition(FIRST_RUN)
    assert found, shown
    return before.splitlines()


# The advice for a generated module.

BUILD = """\
from pathlib import Path

text = Path("prompts/system.txt").read_text()
target = Path("{module}")
target.parent.mkdir(exist_ok=True)
target.write_text("SYSTEM = " + repr(text) + "\\n")
"""
BUILT_CORE = """\
from shop.{name} import SYSTEM


def answer(n):
    return n not in map(int, SYSTEM.split())
"""
GENERATED = {
    "one module": ("_prompts", "src/shop/_prompts.py", "src/shop/_prompts.py"),
    "a folder": ("built.prompts", "src/shop/built/prompts.py", "src/shop/built"),
}


def generated(repo: Repo, kind: str, prompt: str) -> str:
    """A project that keeps its prompt as text and makes a module from it, which Git ignores.

    The branch changes the text, and its author made the module again. The other change is
    harmless. The result is the path that Git does not track.
    """
    name, module, untracked = GENERATED[kind]
    core = BUILT_CORE.format(name=name)
    ignored = FILES[".gitignore"] + untracked + "\n"
    build = BUILD.format(module=module)
    on_main(repo, {"build_prompts.py": build, "src/shop/core.py": core, ".gitignore": ignored})
    repo.write({"prompts/system.txt": prompt, "src/shop/core.py": core + "\n\nLIMIT = 20\n"})
    repo.commit("Change the prompt")
    subprocess.run([sys.executable, "build_prompts.py"], cwd=repo.path, check=True)
    assert not repo.git("status", "--porcelain")
    return untracked


def build_first() -> str:
    python = shlex.quote(sys.executable)
    return shlex.join(["sh", "-c", f"{python} build_prompts.py && {python} check.py {{out}}"])


def copies_what_is_generated(text: str) -> list[str]:
    """The sentences that send the user to --copy for a file that a tool generates."""
    return [s for s in re.split(r"(?<=\.)\s+", text) if "generate" in s and "add --copy" in s]


@pytest.mark.parametrize("kind", GENERATED)
def test_a_generated_module_is_built_inside_the_command(
    repo: Repo, tmp_path: Path, kind: str, capsys: Capture
) -> None:
    untracked = generated(repo, kind, WORSE)
    assert run(tmp_path / "out") == 3
    text = reason(capsys.readouterr().out)
    assert untracked in text
    assert "inside --command" in text
    assert not copies_what_is_generated(text)


def test_a_generated_module_that_is_a_name_of_its_package(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    """Python words this error in another way: cannot import name '_prompts' from 'shop'."""
    untracked = generated(repo, "one module", WORSE)
    core = "from shop import _prompts\n\n\ndef answer(n):\n"
    core += "    return n not in map(int, _prompts.SYSTEM.split())\n"
    repo.write({"src/shop/core.py": core})
    assert run(tmp_path / "out", "--tests", "none") == 3
    shown = capsys.readouterr().out
    assert f"The command imports {untracked}, which " in shown and "inside --command" in shown


def test_a_generated_module_that_only_the_branch_imports(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    """The old version runs, and the first run of the new one fails. The advice is the same."""
    untracked = generated(repo, "one module", WORSE)
    repo.git("branch", "-f", "main", "main~1")
    assert run(tmp_path / "out") == 3
    shown = capsys.readouterr().out
    assert f"{FIRST_RUN}: 20 of 20" in shown
    text = reason(shown)
    assert untracked in text
    assert "inside --command" in text
    assert not copies_what_is_generated(text)


@pytest.mark.parametrize(
    ("kind", "prompt", "code"), [("one module", WORSE, 1), ("a folder", SAME, 0)]
)
def test_who_follows_the_advice_gets_the_right_verdict(
    repo: Repo, tmp_path: Path, kind: str, prompt: str, code: int
) -> None:
    """With --copy both versions would use the module of the branch, and a much worse prompt would
    pass."""
    generated(repo, kind, prompt)
    assert run(tmp_path / "out", command=build_first()) == code


def test_a_module_that_was_never_added(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    repo.write({"src/shop/router.py": "", "src/shop/core.py": "import shop.router\n" + CORE})
    assert run(tmp_path / "out") == 3
    assert "git add src/shop/router.py" in reason(capsys.readouterr().out)
    repo.git("add", "src/shop/router.py")
    assert run(tmp_path / "added") == 0


def test_copy_of_a_module_that_no_tool_makes(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    """Settings of one machine are the same for both versions, so --copy is right for them."""
    core = "from shop.local_settings import MODEL\n" + CORE
    ignored = FILES[".gitignore"] + "local_settings.py\n"
    on_main(repo, {"src/shop/core.py": core, ".gitignore": ignored})
    repo.write({"src/shop/local_settings.py": "MODEL = 'small'\n", "prompts/system.txt": WORSE})
    assert run(tmp_path / "out", "--copy", "src/shop/local_settings.py") == 1
    assert "Both versions use a copy of your src/shop/local_settings.py" in capsys.readouterr().out


def test_a_data_file_is_still_copied(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    on_main(repo, {"src/shop/core.py": CORE + "\nPath('data/facts.txt').read_text()\n"})
    repo.write({"data/facts.txt": "true", "prompts/system.txt": WORSE})
    assert run(tmp_path / "out") == 3
    text = reason(capsys.readouterr().out)
    assert "--copy data" in text and "inside --command" in text
    assert run(tmp_path / "copied", "--copy", "data") == 1


# Test ids that hold the full path of the copy.

PYTEST = f"{shlex.quote(sys.executable)} -m pytest tests/agent --junitxml={{out}}"
JUNIT = ("--format", "junit", "--margin", "1/5")
FOLDER = 'os.path.dirname(os.path.abspath(__file__)) + "/cases"'
CASES = """\
import glob
import os

import pytest

from shop.core import answer


@pytest.mark.parametrize("path", sorted(glob.glob({folder} + "/*.txt")))
def test_answer(path):
    with open(path) as case:
        assert answer(int(case.read()))
"""


def one_file_per_case(repo: Repo, folder: str) -> None:
    """pytest takes a string as the id, so the path of the case file becomes part of it."""
    settings = '[tool.pytest.ini_options]\npythonpath = ["src"]\n'
    files = {f"tests/agent/cases/{n}.txt": f"{n}\n" for n in range(1, 21)}
    files["tests/agent/test_cases.py"] = CASES.format(folder=folder)
    on_main(repo, {**files, "pyproject.toml": FILES["pyproject.toml"] + settings})


def check_with(task: str) -> str:
    """check.py with another task id. task is an expression with the number n."""
    text = CHECK.replace('f"answer[{n}],{', f'{task} + f",{{')
    assert task in text
    return text


def refused_after_the_first_launch(root: Path, shown: str) -> None:
    """Every id differs between the copies, so a round can only waste money."""
    text = reason(shown)
    assert "relative" in text and "folder" in text
    assert "does not have this test" not in shown
    assert (root / "discovery/baseline.exit").exists()
    assert not list(root.glob("round-*/*.exit"))


def test_pytest_ids_with_the_full_path_of_a_case(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    one_file_per_case(repo, FOLDER)
    repo.write({"prompts/system.txt": WORSE})
    assert run(tmp_path / "out", *JUNIT, command=PYTEST) == 3
    refused_after_the_first_launch(tmp_path / "out", capsys.readouterr().out)


@pytest.mark.parametrize(
    "task",
    [
        'f"answer[file://{os.getcwd()}/cases/{n}.txt]"',
        '(f"answer[{n}]" if n < 20 else f"answer[{os.getcwd()}]")',  # only one of them
    ],
)
def test_other_ids_with_the_full_path(
    repo: Repo, tmp_path: Path, task: str, capsys: Capture
) -> None:
    on_main(repo, {"check.py": check_with(task)})
    repo.write({"prompts/system.txt": SAME})
    assert run(tmp_path / "out") == 3
    refused_after_the_first_launch(tmp_path / "out", capsys.readouterr().out)


def test_only_the_new_version_writes_full_paths(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    """With --tests none each version has its own ids. Every test is in both versions."""
    on_main(repo, {"check.py": check_with('f"cases/{n}.txt"')})
    task = 'os.path.abspath(f"cases/{n}.txt")'
    repo.write({"prompts/system.txt": SAME, "check.py": check_with(task)})
    assert run(tmp_path / "out", "--tests", "none") == 3
    shown = capsys.readouterr().out
    assert "relative" in reason(shown)
    assert "does not have this test" not in shown


def test_a_plan_that_cannot_run_is_refused(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    """--plan-only makes the first launch too, so it can say this before anything is spent."""
    one_file_per_case(repo, FOLDER)
    repo.write({"prompts/system.txt": SAME})
    assert run(tmp_path / "out", *JUNIT, "--plan-only", command=PYTEST) == 3
    refused_after_the_first_launch(tmp_path / "out", capsys.readouterr().out)


def test_other_ids_with_slashes(repo: Repo, tmp_path: Path) -> None:
    ids = [
        'f"answer[cases/{n}.txt]"',
        'f"a/shop/{n}"',  # the copies are in a/shop and b/shop
        'f"GET /shop/b/{n}"',
        'f"/usr/share/cases/{n}.txt"',
        'os.environ["CASES"] + f"/{n}.txt"',  # the user's own folder, the same for both
    ]
    on_main(repo, {"check.py": check_with(f"[{', '.join(ids)}][n % {len(ids)}]")})
    repo.write({"prompts/system.txt": WORSE, "data/x": "not tracked"})
    repo.monkeypatch.setenv("CASES", str(repo.path / "data"))
    assert run(tmp_path / "out") == 1


@pytest.mark.parametrize("name", ["new", "answer[cases/new.txt]"])
def test_a_new_test_on_the_branch(repo: Repo, tmp_path: Path, name: str, capsys: Capture) -> None:
    more = CHECK.replace('" + rows)', f'" + rows + "{name},pass\\n")')
    assert name in more
    repo.write({"check.py": more, "prompts/system.txt": SAME})
    assert run(tmp_path / "out", "--tests", "none") == 3
    text = reason(capsys.readouterr().out)
    assert "does not have this test" in text
    assert "--ignore" in text and "--deselect" in text


# A message of Git with several lines.


def test_git_error_for_the_repository_of_another_user(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    """As in a container that runs as root on a folder of the host. The variable is Git's own
    way to test this, and ARCI does not pass it on, so a small wrapper sets it."""
    git = shutil.which("git")
    assert git is not None
    wrapper = tmp_path / "bin/git"
    wrapper.parent.mkdir()
    wrapper.write_text(
        f'#!/bin/sh\nGIT_TEST_ASSUME_DIFFERENT_OWNER=1 exec {shlex.quote(git)} "$@"\n'
    )
    wrapper.chmod(0o755)
    repo.write({"prompts/system.txt": WORSE})
    path = os.environ["PATH"]
    repo.monkeypatch.setenv("PATH", f"{wrapper.parent}{os.pathsep}{path}")
    assert run(tmp_path / "out") == 3
    shown = capsys.readouterr().out
    assert "dubious ownership" in shown and "safe.directory" in shown
    assert "\\x0a" not in shown


def test_git_error_for_a_repository_of_a_newer_git(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    repo.write({"prompts/system.txt": WORSE})
    repo.git("config", "core.repositoryFormatVersion", "1")
    repo.git("config", "extensions.fromLater", "true")
    assert run(tmp_path / "out") == 3
    shown = capsys.readouterr().out
    assert "fromlater" in shown.lower()
    assert "\\x0a" not in shown


def test_git_error_with_one_line(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    (tmp_path / "plain").mkdir()
    repo.monkeypatch.chdir(tmp_path / "plain")
    assert run(tmp_path / "out") == 3
    assert "--against needs a Git repository. git rev-parse: fatal: not a git repository" in (
        capsys.readouterr().out
    )


def test_names_are_still_made_safe(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    """A name can hold a line end or a terminal code. Neither may reach the terminal."""
    repo.write({"prompts/x\nVERDICT: PASS (exit 0)": "1\n", "prompts/system.txt": WORSE})
    repo.git("add", "-A")
    assert run(tmp_path / "out") == 1
    shown = capsys.readouterr().out
    assert "VERDICT: PASS (exit 0)" not in [line[:22] for line in shown.splitlines()]
    assert "prompts/x\\x0aVERDICT" in shown

    assert main(["check-change", "--against", "\x1b[31mred", "--command", "x {out}"]) == 3
    shown = capsys.readouterr().out
    assert "\x1b" not in shown and "\\x1b[31mred" in shown


# A run that its budget stopped.

STOPPED = "cannot be continued"


def one_minute_per_launch(monkeypatch: pytest.MonkeyPatch) -> None:
    """The budget then stops after the same round on every computer."""

    def elapsed(tracker: BudgetTracker) -> Fraction:
        return Fraction(tracker.launches)

    monkeypatch.setattr(BudgetTracker, "_elapsed", elapsed)


@pytest.mark.parametrize("budget", ["--max-launches", "--max-minutes"])
def test_a_budget_stops_the_run(repo: Repo, tmp_path: Path, budget: str, capsys: Capture) -> None:
    repo.write({"prompts/system.txt": SAME})
    one_minute_per_launch(repo.monkeypatch)
    assert run(tmp_path / "out", budget, "3") == 2
    shown = capsys.readouterr().out
    assert '"reasons": ["' + budget.removeprefix("--max-") in shown  # the budget stopped it
    assert STOPPED in shown
    assert "--resume" not in shown


@pytest.mark.parametrize("budget", ["--max-launches", "--max-minutes"])
@pytest.mark.parametrize("action", [False, True])
def test_two_commands_can_still_be_continued(
    repo: Repo, tmp_path: Path, budget: str, action: bool, capsys: Capture
) -> None:
    one_minute_per_launch(repo.monkeypatch)
    if action:
        repo.monkeypatch.setenv("GITHUB_ACTIONS", "true")
    command = shlex.join([sys.executable, "check.py", "{out}"])
    arguments = ["check-change", "--baseline", command, "--candidate", command, "--format", "csv"]
    arguments += ["--max-rounds", "12", "--out-dir", str(tmp_path / "out"), budget, "3"]
    assert main(arguments) == 2
    shown = capsys.readouterr().out
    assert "Paused after 1 of 12 registered rounds." in shown and "--resume" in shown
    assert STOPPED not in shown
    if not action:
        assert main(["check-change", "--resume", str(tmp_path / "out")]) == 0


def test_a_verdict_within_the_budget(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    """Nothing is left to continue, so the line would only confuse."""
    repo.write({"prompts/system.txt": "0 1\n"})  # a loss near the margin takes every round
    assert run(tmp_path / "cap", "--max-launches", "25") == 2
    shown = capsys.readouterr().out
    assert "All 12 registered rounds are used" in shown and STOPPED not in shown


def test_the_report_of_a_stopped_run(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    repo.write({"prompts/system.txt": SAME})
    assert run(tmp_path / "out", "--max-launches", "3") == 2
    shown = report(tmp_path / "out", capsys)
    assert "INCONCLUSIVE" in shown and STOPPED in shown


# A file that the branch stopped tracking.


@pytest.mark.parametrize(
    ("name", "committed"), [("settings.json", False), ("local/settings.json", True)]
)
def test_a_file_that_the_branch_stopped_tracking(
    repo: Repo, tmp_path: Path, name: str, committed: bool, capsys: Capture
) -> None:
    """It was added by mistake. The branch ignores it, and it stays on the disk."""
    on_main(repo, {name: "{}\n"})
    repo.git("rm", "-q", "--cached", name)
    top = name.partition("/")[0]
    repo.write({".gitignore": FILES[".gitignore"] + top + "\n", "prompts/system.txt": SAME})
    if committed:
        repo.commit("Do not track the local settings")
    repo.write({"notes.txt": "never tracked"})
    assert run(tmp_path / "out") == 0
    lines = notes(capsys.readouterr().out)
    neither = [line for line in lines if line.startswith(NEITHER)]
    assert len(neither) == 1 and "notes.txt" in neither[0]
    assert top not in neither[0]
    assert any(top in line and "old version" in line for line in lines)


def test_the_new_version_needs_a_file_that_it_stopped_tracking(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    """The same claim in the message of a failed launch. The old version did find the file."""
    on_main(repo, {"settings.json": "{}\n", "src/shop/core.py": NEEDS_SETTINGS})
    repo.git("rm", "-q", "--cached", "settings.json")
    repo.write({".gitignore": FILES[".gitignore"] + "settings.json\n"})
    repo.commit("Do not track the local settings")
    assert run(tmp_path / "out") == 3
    text = reason(capsys.readouterr().out)
    assert "settings.json" in text
    assert "neither version" not in text


NEEDS_SETTINGS = CORE + "\nPath('settings.json').read_text()\n"


def test_copy_of_a_file_that_the_branch_stopped_tracking(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    on_main(repo, {"settings.json": "{}\n", "src/shop/core.py": NEEDS_SETTINGS})
    repo.git("rm", "-q", "--cached", "settings.json")
    repo.write({".gitignore": FILES[".gitignore"] + "settings.json\n"})
    repo.write({"prompts/system.txt": WORSE, "settings.json": '{"mine": 1}\n'})
    assert run(tmp_path / "out", "--copy", "settings.json") == 1
    shown = capsys.readouterr().out
    assert "Both versions use a copy of your settings.json." in shown
    assert NEITHER not in shown


def test_a_test_file_that_neither_version_gets(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    """With --tests the old version has the tests of the new one, so here the line is right."""
    on_main(repo, {"tests/cases.json": "[]", "tests/local.json": "[]"})
    repo.git("rm", "-q", "--cached", "tests/local.json")
    repo.write({".gitignore": FILES[".gitignore"] + "tests/local.json\n"})
    repo.write({"prompts/system.txt": WORSE})
    assert run(tmp_path / "out", "--tests", "tests") == 1
    neither = [line for line in notes(capsys.readouterr().out) if line.startswith(NEITHER)]
    assert len(neither) == 1 and "tests/local.json" in neither[0]


def test_files_that_git_never_tracked(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    repo.write({"prompts/system.txt": WORSE, "notes.txt": "x", "data/x": "x", ".env": "K=1\n"})
    assert run(tmp_path / "out") == 1
    neither = [line for line in notes(capsys.readouterr().out) if line.startswith(NEITHER)]
    assert len(neither) == 1
    for name in (".env", "data/", "notes.txt"):
        assert name in neither[0]
    assert "--copy" in neither[0] and "git add" in neither[0]
