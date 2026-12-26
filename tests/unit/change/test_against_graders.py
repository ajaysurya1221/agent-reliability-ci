"""Which files --tests has to name: folders with code in them, and graders started with -m."""

from __future__ import annotations

import os
import re
import shlex
import sys
from collections.abc import Mapping
from pathlib import Path

import pytest

from tests.unit.change.against_repo import CORE, FILES, GOOD, TASKS, WORSE, Repo, run

pytestmark = pytest.mark.skipif(os.name == "nt", reason="check-change needs a POSIX system")
Capture = pytest.CaptureFixture[str]
BLOCK, ERROR = 1, 3
PYTHON = shlex.quote(sys.executable)


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Repo:
    monkeypatch.setenv("PYTEST_DISABLE_PLUGIN_AUTOLOAD", "1")  # each launch then takes half as long
    return Repo(tmp_path / "shop", monkeypatch)


def shell(script: str) -> str:
    return shlex.join(["sh", "-c", script])


def offered(shown: str) -> list[str]:
    """Every path that ARCI tells the user to give to --tests, without the word none."""
    found = re.findall(r"--tests ((?:'[^']*'|[^\s'])+)", shown)
    paths = [shlex.split(word.rstrip(",.;:)"))[0] for word in found]
    return [path for path in dict.fromkeys(paths) if path not in ("none", "PATH")]


def options(paths: list[str]) -> list[str]:
    return [word for path in paths for word in ("--tests", path)]


def from_top(path: str, start: str) -> str:
    return os.path.normpath(os.path.join(start, path))


def changed_below(repo: Repo, path: str) -> list[str]:
    files = repo.git("diff", "--name-only", "--no-renames", "main").splitlines()
    return [f for f in files if path == "." or f == path or f.startswith(path + "/")]


def is_test(file: str) -> bool:
    *folders, name = file.split("/")
    return "tests" in folders or name.startswith("test_") or name == "conftest.py"


def replace_main(repo: Repo, files: Mapping[str, str]) -> None:
    """Make these the only files of main, and stay on the branch."""
    repo.git("rm", "-rq", ".")
    repo.write({".gitignore": FILES[".gitignore"], **files})
    repo.commit("The agent")
    repo.git("branch", "-f", "main")


def check(repo: Repo, out: Path, command: str, *given: str, start: str = "") -> int:
    """Compare the branch with main, as a user does who stands in the folder start."""
    repo.monkeypatch.chdir(repo.path / start)
    form = "junit" if "--junitxml" in command else "csv"
    return run(out, "--format", form, *given, command=command)


# --------------------------------------------------------------------------------------------
# The folder that the command names also holds the changed code.

AGENT_CORE = """\
from pathlib import Path

from textkit import words

PROMPT = Path(__file__).resolve().parents[2] / "prompts" / "system.txt"


def answer(n):
    return str(n) not in words(PROMPT.read_text())
"""
TEST = f"""\
import pytest

from shop.core import answer


@pytest.mark.agent
@pytest.mark.parametrize("n", range(1, {TASKS} + 1))
def test_answer(n):
    assert answer(n)
"""
STRICTER = TEST.replace("assert answer(n)", "assert answer(n) is True")
CONFTEST = """\
import pytest


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setenv("OFFLINE", "1")
"""
OTHER_CONFTEST = CONFTEST + '    monkeypatch.setenv("NO_COLOR", "1")\n'
IN_FOLDER = "services/agent/tests/agent/test_answer.py"
BESIDE = "services/agent/src/shop/test_answer.py"
WORDS = "def words(text):\n    return text.split()\n"
SAME_WORDS = '"""Small helpers for text."""\n\n\n' + WORDS


def monorepo(repo: Repo, tests: Mapping[str, str], home: str = "services/agent") -> None:
    """An agent in one folder that uses a library in another one. tests are the files of main."""
    up = os.path.relpath(".", home)
    settings = (
        '[tool.pytest.ini_options]\npythonpath = ["{}", "{}"]\nmarkers = ["agent: asks a model"]\n'
    )
    replace_main(
        repo,
        {
            "pyproject.toml": settings.format(f"{home}/src", "libs/textkit"),
            f"{home}/pyproject.toml": settings.format("src", f"{up}/libs/textkit"),
            f"{home}/src/shop/__init__.py": "",
            f"{home}/src/shop/core.py": AGENT_CORE,
            f"{home}/prompts/system.txt": GOOD,
            "libs/textkit/textkit.py": WORDS,
            **tests,
        },
    )


def worse(repo: Repo, tests: Mapping[str, str], home: str = "services/agent") -> None:
    """The branch: a much worse prompt, these tests, and a harmless change in the library.

    With the library, something is left to compare if both versions get the new prompt."""
    repo.write({f"{home}/prompts/system.txt": WORSE, "libs/textkit/textkit.py": SAME_WORDS})
    repo.write(tests)
    repo.commit("A shorter prompt")


def follow(
    repo: Repo, tmp_path: Path, capsys: Capture, command: str, start: str = ""
) -> tuple[list[str], int]:
    """Do as ARCI says: the paths that it offers, and the exit code with exactly these."""
    assert check(repo, tmp_path / "out", command, start=start) == ERROR
    advice = offered(capsys.readouterr().out)
    code = check(repo, tmp_path / "again", command, *options(advice), start=start)
    return [from_top(path, start) for path in advice], code


def assert_names_only_tests(repo: Repo, advice: list[str]) -> None:
    assert advice
    for path in advice:
        below = changed_below(repo, path)
        assert below and all(map(is_test, below)), f"--tests {path} takes {below}"


def assert_within(advice: list[str], folder: str) -> None:
    """The folder of tests that the command runs, or the changed tests in it."""
    assert advice
    assert all(path == folder or path.startswith(folder + "/") for path in advice), advice


def pytest_in(folder: str, *words: str) -> str:
    return shell(f"cd {folder} && {PYTHON} -m pytest {shlex.join(words)} --junitxml={{out}}")


def pytest_at(*words: str) -> str:
    return shlex.join([sys.executable, "-m", "pytest", *words, "--junitxml={out}"])


WHERE = pytest.mark.parametrize(
    ("start", "test", "command"),
    [
        pytest.param("", IN_FOLDER, pytest_in("services/agent", "tests/agent"), id="cd"),
        pytest.param("services", BESIDE, pytest_at("agent"), id="beside the code"),
    ],
)


@WHERE
def test_the_advice_leaves_the_changed_code_in_the_comparison(
    repo: Repo, tmp_path: Path, capsys: Capture, start: str, test: str, command: str
) -> None:
    """With the whole folder of the agent, both versions get the worse prompt, and that passes."""
    monorepo(repo, {test: TEST})
    worse(repo, {test: STRICTER})
    advice, code = follow(repo, tmp_path, capsys, command, start)
    assert code == BLOCK, f"--tests {advice} gives {code}"
    assert_names_only_tests(repo, advice)


def test_a_renamed_test_beside_the_code(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    """Both names are needed. Otherwise the old version runs the old and the new file."""
    monorepo(repo, {BESIDE: TEST})
    renamed = BESIDE.replace("test_answer", "test_answers")
    repo.git("mv", BESIDE, renamed)
    worse(repo, {})
    assert check(repo, tmp_path / "out", pytest_at("services/agent")) == ERROR
    assert offered(capsys.readouterr().out) == [BESIDE, renamed]


def test_many_changed_tests_beside_the_code(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    """An advice that stops after three files would leave the fourth one out."""
    names = [BESIDE.replace("answer", topic) for topic in ("orders", "refunds", "stock", "tax")]
    monorepo(repo, dict.fromkeys(names, TEST))
    worse(repo, dict.fromkeys(names, STRICTER))
    assert check(repo, tmp_path / "out", pytest_at("services/agent")) == ERROR
    assert offered(capsys.readouterr().out) == names


def test_changed_settings_of_the_tests_beside_the_code(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    conftest = "services/agent/conftest.py"
    monorepo(repo, {IN_FOLDER: TEST, conftest: CONFTEST})
    worse(repo, {conftest: OTHER_CONFTEST})
    command = pytest_in("services/agent", "tests/agent")
    assert check(repo, tmp_path / "out", command) == ERROR
    assert offered(capsys.readouterr().out) == [conftest]


def test_without_a_changed_test_there_is_nothing_to_name(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    command = pytest_at("services/agent")
    monorepo(repo, {IN_FOLDER: TEST})
    worse(repo, {})
    code = check(repo, tmp_path / "out", command)
    assert offered(capsys.readouterr().out) == []
    if code == ERROR:  # to ask is allowed, but not with a path that hides the change
        code = check(repo, tmp_path / "again", command, "--tests", "none")
    assert code == BLOCK


@pytest.mark.parametrize(
    ("start", "command", "wanted"),
    [
        ("", pytest_at("services/agent/tests"), "services/agent/tests"),
        ("", pytest_at("services/agent/tests/agent"), "services/agent/tests/agent"),
        ("", pytest_at(f"{IN_FOLDER}::test_answer"), IN_FOLDER),
        ("", pytest_at(), "services/agent/tests"),
        ("services", pytest_at("agent/tests"), "agent/tests"),
        ("services/agent", pytest_at(), "tests"),
        ("services/agent", pytest_at("."), "tests"),
        ("services/agent", pytest_at("tests/agent"), "tests/agent"),
        (
            "",
            pytest_at("--rootdir=services/agent", "services/agent/tests"),
            "services/agent/tests",
        ),
    ],
)
def test_a_folder_of_tests_is_offered_as_before(
    repo: Repo, tmp_path: Path, capsys: Capture, start: str, command: str, wanted: str
) -> None:
    monorepo(repo, {IN_FOLDER: TEST})
    worse(repo, {IN_FOLDER: STRICTER})
    assert check(repo, tmp_path / "out", command, start=start) == ERROR
    assert_within(offered(capsys.readouterr().out), wanted)


def test_changed_data_in_a_folder_of_tests(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    """The name of the file does not say what it is."""
    data = "services/agent/tests/agent/data/tone.json"
    monorepo(repo, {IN_FOLDER: TEST, data: "1\n"})
    worse(repo, {IN_FOLDER: STRICTER, data: "2\n"})
    assert check(repo, tmp_path / "out", pytest_at("services/agent/tests")) == ERROR
    assert offered(capsys.readouterr().out) == ["services/agent/tests"]


# --------------------------------------------------------------------------------------------
# A changed grader that the command names with -m.

# The branch loses 5 of 20 tasks and raises LIMIT. With the new grader on one side only, the 8
# tasks that now count make up for them.
FIVE_WRONG = "0 1 2 3 4 5\n"
LIMIT = "LIMIT = 12  # the judge rejects the answers to longer tasks\n"
GRADER = f"""\
import sys

sys.path.append("src")
from shop.core import answer

{LIMIT}rows = "".join(
    f"answer[{{n}}],{{'pass' if answer(n) and n <= LIMIT else 'fail'}}\\n"
    for n in range(1, {TASKS} + 1)
)
with open(sys.argv[-1], "x", encoding="utf-8", newline="") as out:
    out.write("task_id,outcome\\n" + rows)
"""
EASIER = GRADER.replace("LIMIT = 12", "LIMIT = 20")
CASES_GRADER = GRADER.replace(
    LIMIT,
    "import json\nfrom pathlib import Path\n\n"
    'folder = Path(sys.argv[sys.argv.index("--cases") + 1])\n'
    'LIMIT = json.loads((folder / "1.json").read_text())["limit"]\n',
)
AGENT = {
    "src/shop/__init__.py": "",
    "src/shop/core.py": CORE,
    "prompts/system.txt": GOOD,
    "README.md": "An agent.\n",
}


def agent(repo: Repo, home: str, files: Mapping[str, str]) -> None:
    """main: the agent in the folder home, with files such as its grader."""
    repo_files = {**AGENT, **files}
    replace_main(repo, {from_top(name, home): text for name, text in repo_files.items()})


def branch(repo: Repo, home: str, files: Mapping[str, str]) -> None:
    changed = {"prompts/system.txt": FIVE_WRONG, **files}
    repo.write({from_top(name, home): text for name, text in changed.items()})
    repo.commit("A shorter prompt")


@pytest.mark.parametrize(
    ("home", "start", "grader", "command"),
    [
        pytest.param(
            "", "", "benchmarks/run.py", f"{PYTHON} -m benchmarks.run {{out}}", id="module"
        ),
        pytest.param(
            "",
            "",
            "benchmarks/run.py",
            f"{PYTHON} -u -X utf8 -W ignore -m benchmarks.run {{out}}",
            id="after Python options",
        ),
        pytest.param(
            "",
            "",
            "benchmarks/run.py",
            shell(f"{PYTHON} -m benchmarks.run {{out}}"),
            id="in a shell",
        ),
        pytest.param(
            "",
            "",
            "tools/bench/__main__.py",
            f"{PYTHON} -m tools.bench {{out}}",
            id="package",
        ),
        pytest.param(
            "",
            "",
            "src/benchmarks/run.py",
            shell(f"PYTHONPATH=src {PYTHON} -m benchmarks.run {{out}}"),
            id="PYTHONPATH in a shell",
        ),
        pytest.param(
            "",
            "",
            "src/benchmarks/run.py",
            f"env PYTHONPATH=src {PYTHON} -m benchmarks.run {{out}}",
            id="PYTHONPATH with env",
        ),
        pytest.param(
            "services/agent",
            "services/agent",
            "benchmarks/run.py",
            f"{PYTHON} -m benchmarks.run {{out}}",
            id="from a folder below the top",
        ),
        pytest.param(
            "services/agent",
            "",
            "benchmarks/run.py",
            shell(f"cd services/agent && {PYTHON} -m benchmarks.run {{out}}"),
            id="after cd",
        ),
        pytest.param(
            "services/agent",
            "services",
            "src/benchmarks/run.py",
            shell(f"cd agent && PYTHONPATH=src {PYTHON} -m benchmarks.run {{out}}"),
            id="after cd, with PYTHONPATH",
        ),
        # The same grader as a script. An advice without services/agent must not lose it.
        pytest.param(
            "services/agent",
            "",
            "benchmarks/run.py",
            shell(f"cd services/agent && {PYTHON} benchmarks/run.py {{out}}"),
            id="script after cd",
        ),
    ],
)
def test_a_changed_grader_is_named(
    repo: Repo,
    tmp_path: Path,
    capsys: Capture,
    home: str,
    start: str,
    grader: str,
    command: str,
) -> None:
    agent(repo, home, {grader: GRADER})
    branch(repo, home, {grader: EASIER})
    file = from_top(grader, home)
    near = os.path.relpath(file, start or ".")
    code = check(repo, tmp_path / "out", command, start=start)
    assert code == ERROR, f"an easier grader on one side only gives {code}"
    wanted = [[near]]
    if grader.endswith("__main__.py"):
        wanted.append([os.path.dirname(near)])
    assert offered(capsys.readouterr().out) in wanted


def test_a_module_found_through_an_exported_pythonpath(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    repo.monkeypatch.setenv("PYTHONPATH", "src")
    agent(repo, "", {"src/benchmarks/run.py": GRADER})
    branch(repo, "", {"src/benchmarks/run.py": EASIER})
    command = f"{PYTHON} -m benchmarks.run {{out}}"
    advice, code = follow(repo, tmp_path, capsys, command)
    assert (advice, code) == (["src/benchmarks/run.py"], BLOCK)


def test_changed_cases_after_cd(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    """The start folder of the command holds the prompt too, so it cannot be the advice."""
    agent(repo, "services/agent", {"run.py": CASES_GRADER, "cases/1.json": '{"limit": 12}'})
    branch(repo, "services/agent", {"cases/1.json": '{"limit": 20}'})
    command = shell(f"cd services/agent && {PYTHON} run.py --cases cases {{out}}")
    advice, code = follow(repo, tmp_path, capsys, command)
    assert code == BLOCK, f"--tests {advice} gives {code}"
    assert advice in (["services/agent/cases"], ["services/agent/cases/1.json"])


@pytest.mark.parametrize(
    ("grader", "command", "wanted"),
    [
        ("benchmarks/run.py", f"{PYTHON} benchmarks/run.py {{out}}", ["benchmarks/run.py"]),
        (
            "benchmarks/__main__.py",
            f"{PYTHON} -m benchmarks {{out}}",
            ["benchmarks", "benchmarks/__main__.py"],
        ),
    ],
    ids=["script", "package"],
)
def test_a_grader_without_a_module_name(
    repo: Repo, tmp_path: Path, capsys: Capture, grader: str, command: str, wanted: list[str]
) -> None:
    agent(repo, "", {grader: GRADER})
    branch(repo, "", {grader: EASIER})
    advice, code = follow(repo, tmp_path, capsys, command)
    assert len(advice) == 1 and advice[0] in wanted
    assert code == BLOCK


def test_a_named_folder_of_cases(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    """Neither the name of the folder nor that of the file looks like a test."""
    agent(repo, "", {"run.py": CASES_GRADER, "cases/1.json": '{"limit": 12}'})
    branch(repo, "", {"cases/1.json": '{"limit": 20}'})
    assert check(repo, tmp_path / "out", f"{PYTHON} run.py --cases cases {{out}}") == ERROR
    assert offered(capsys.readouterr().out) == ["cases"]


def test_a_module_of_the_agent_package(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    """shop.bench names src/shop/bench.py and not the code of the agent in src/shop."""
    agent(repo, "", {"src/shop/bench.py": GRADER.replace("12", "20")})
    branch(repo, "", {"src/shop/core.py": CORE + "\n\nVERSION = 2\n"})
    command = f"env PYTHONPATH=src {PYTHON} -m shop.bench {{out}}"
    assert check(repo, tmp_path / "out", command) == BLOCK
    assert offered(capsys.readouterr().out) == []


SMOKE_TEST = TEST.replace("mark.agent", "mark.smoke")
PYTEST_SETTINGS = '[tool.pytest.ini_options]\npythonpath = ["src"]\nmarkers = ["smoke: short"]\n'
SMOKE = {
    "tests/agent/test_answer.py": SMOKE_TEST,
    "tests/unit/test_text.py": "def test_text():\n    assert 'a'.upper() == 'A'\n",
    "smoke.py": "print('a script with the name of the marker')\n",
    "pyproject.toml": PYTEST_SETTINGS,
}


@pytest.mark.parametrize(
    ("command", "wanted"),
    [
        (pytest_at("-m", "smoke", "tests/agent"), "tests/agent"),
        (pytest_at("-m", "smoke"), "tests"),
        (pytest_at("-m", "not slow"), "tests"),
        (shell(f"{PYTHON} -m pytest -m 'smoke and not slow' --junitxml={{out}}"), "tests"),
        (f"{PYTHON} -m xmlrunner tests.agent.test_answer --output-file {{out}}", "tests"),
    ],
    ids=["path", "no path", "not slow", "in a shell", "test module"],
)
def test_a_marker_is_no_module(
    repo: Repo, tmp_path: Path, capsys: Capture, command: str, wanted: str
) -> None:
    """A marker or a module that is not in the repository leaves the question about tests on."""
    agent(repo, "", SMOKE)
    branch(repo, "", {"tests/agent/test_answer.py": SMOKE_TEST.replace("(n)\n", "(n) is True\n")})
    assert check(repo, tmp_path / "out", command) == ERROR
    assert_within(offered(capsys.readouterr().out), wanted)


# --------------------------------------------------------------------------------------------
# What ARCI cannot decide by itself.


@pytest.mark.parametrize(
    "command",
    [
        shell(f"cd evaluate && {PYTHON} run.py {{out}}"),
        "make -s -C evaluate PYTHON=" + PYTHON + " OUT={out}",
    ],
    ids=["cd", "make -C"],
)
def test_changed_cases_in_the_folder_where_the_command_runs(
    repo: Repo, tmp_path: Path, capsys: Capture, command: str
) -> None:
    """The folder could also be the one of the agent, so ARCI says what it does and goes on."""
    grader = CASES_GRADER.replace('"src"', '"../src"').replace(
        'sys.argv[sys.argv.index("--cases") + 1]', '"."'
    )
    recipe = "all:\n\t$(PYTHON) run.py $(OUT)\n"
    agent(
        repo,
        "",
        {
            "evaluate/run.py": grader,
            "evaluate/1.json": '{"limit": 12}',
            "evaluate/Makefile": recipe,
        },
    )
    branch(repo, "", {"evaluate/1.json": '{"limit": 20}'})
    check(repo, tmp_path / "out", command, "--max-launches", "3")
    assert "The command runs in the folder of evaluate/1.json" in capsys.readouterr().out
    named = ("--tests", "evaluate/1.json")
    assert check(repo, tmp_path / "again", command, *named) == BLOCK


def test_data_next_to_changed_tests_in_a_folder_of_benchmarks(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    """The name of the folder says what it is, so --tests takes the tests and their data."""
    test = TEST.replace(
        "import pytest\n", "import json\nfrom pathlib import Path\n\nimport pytest\n"
    ).replace(
        "assert answer(n)",
        'limit = json.loads(Path(__file__).with_name("cases.json").read_text())\n'
        "    assert answer(n) and n <= limit",
    )
    settings = {"pyproject.toml": PYTEST_SETTINGS.replace("smoke", "agent")}
    agent(repo, "", {"benchmarks/test_answers.py": test, "benchmarks/cases.json": "12", **settings})
    easier = {"benchmarks/test_answers.py": test + "\n\n# Easier.\n", "benchmarks/cases.json": "20"}
    branch(repo, "", easier)
    advice, code = follow(repo, tmp_path, capsys, pytest_at("benchmarks"))
    assert (advice, code) == (["benchmarks"], BLOCK)


def test_a_folder_with_a_prompt_and_cases(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    """--tests for the whole folder would take the prompt out of the comparison."""
    files = {"skills/pdf/SKILL.md": GOOD, "skills/pdf/cases/0.json": '{"limit": 12}', "run.py": ""}
    agent(repo, "", files)
    branch(repo, "", {"skills/pdf/SKILL.md": WORSE, "skills/pdf/cases/0.json": '{"limit": 20}'})
    assert check(repo, tmp_path / "out", f"{PYTHON} run.py skills/pdf {{out}}") == ERROR
    shown = capsys.readouterr().out
    assert offered(shown) == []
    assert "skills/pdf/SKILL.md, skills/pdf/cases/0.json changed" in shown
    # In a folder below the top, the names are the ones that --tests takes there.
    repo.write({"skills/x": ""})
    command = shell(f"cd .. && {PYTHON} run.py skills/pdf {{out}}")
    assert check(repo, tmp_path / "below", command, start="skills") == ERROR
    assert "pdf/SKILL.md, pdf/cases/0.json changed" in capsys.readouterr().out


@pytest.mark.parametrize("name", ["noxfile.py", "package.json"])
def test_a_changed_file_that_holds_the_test_command(
    repo: Repo, tmp_path: Path, capsys: Capture, name: str
) -> None:
    agent(repo, "", {"run.py": GRADER, name: "1\n"})
    branch(repo, "", {name: "2\n"})
    assert check(repo, tmp_path / "out", f"{PYTHON} run.py {{out}}", "--max-launches", "3") != ERROR
    line = f"Each version uses its own {name}. If a test setting or the test command changed there"
    assert line in capsys.readouterr().out
