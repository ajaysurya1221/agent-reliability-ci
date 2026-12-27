"""check-change --against from the command line to the verdict (record 0047)."""

from __future__ import annotations

import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from arci.change_versions import Copy
from arci.cli import main
from tests.unit.change.against_repo import CORE, FILES, WORSE, Repo, record, report, run

Capture = pytest.CaptureFixture[str]


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Repo:
    return Repo(tmp_path / "shop", monkeypatch)


def test_a_worse_prompt_is_blocked_and_nothing_is_left_behind(repo: Repo, capsys: Capture) -> None:
    repo.write({"prompts/system.txt": WORSE})
    before = repo.state()
    root = repo.path.parent / "out"

    assert run(root) == 1

    shown = capsys.readouterr().out
    first = repo.git("rev-parse", "main").strip()
    assert shown.startswith(
        f'Old version: {first[:12]} "First version", from main.\n'
        "New version: your tracked files as they are now, with changes in prompts/system.txt that "
        "are not committed.\n"
        "Changed files: prompts/system.txt.\n"
        "Each version runs in a temporary folder, without the Git history and without the files "
        "beside your repository.\n"
        "First run of the old version: 20 of 20 tasks passed.\n"
    )
    assert "VERDICT: BLOCK (exit 1)" in shown
    assert repo.state() == before
    assert list(repo.temp.iterdir()) == []
    rounds = sorted(root.glob("round-*/baseline.csv"))
    assert rounds and all("fail" not in path.read_text() for path in rounds)

    plan, provenance = record(root, "plan.json"), record(root, "provenance.json")
    assert plan["baseline"] is None and plan["candidate"] is None
    command = shlex.join([sys.executable, "check.py", "{out}"])
    assert plan["against"] == {"ref": "main", "command": command, "tests": None, "copy": []}
    against = provenance["against"]
    assert isinstance(against, dict)
    assert against["old_commit"] == against["head_commit"] == first
    assert against["old_tree"] == repo.git("rev-parse", "main^{tree}").strip()
    assert against["uncommitted_files"] == 1
    text = report(root, capsys)
    assert f"old&#95;commit: {first}\n" in text and "uncommitted&#95;files: 1\n" in text
    assert "main" not in text and "system" + "&#46;txt" not in text


def test_a_harmless_commit_passes(repo: Repo, capsys: Capture) -> None:
    repo.write({"prompts/system.txt": "0 \n"})
    commit = repo.commit("Reword the prompt")
    root = repo.path.parent / "out"
    assert run(root) == 0
    shown = capsys.readouterr().out
    assert "where your branch left main" not in shown  # main is that commit
    assert f"New version: commit {commit[:12]}.\n" in shown
    assert f"head&#95;commit: {commit}\n" in report(root, capsys)


def test_work_that_landed_on_main_later_is_not_compared(repo: Repo, capsys: Capture) -> None:
    repo.write({"prompts/system.txt": "0 \n"})
    repo.commit("Mine")
    repo.git("checkout", "-q", "main")
    repo.write({"prompts/system.txt": WORSE})
    repo.commit("Someone else broke main")
    repo.git("checkout", "-q", "feature")
    assert run(repo.path.parent / "out") == 0
    shown = capsys.readouterr().out
    assert '"First version", where your branch left main.' in shown
    assert "main has 1 newer commit. They are not part of this." in shown


@pytest.mark.parametrize(
    "where", ["same checkout", "main checkout of a worktree", "PYTHONPATH", "variable", "link"]
)
def test_code_and_prompts_come_from_the_version_under_test(
    repo: Repo, tmp_path: Path, where: str, capsys: Capture
) -> None:
    """Without help, both sides use one checkout here, and a worse prompt gets a PASS."""
    command = None
    if where == "same checkout":
        # The package itself did not change. The prompt next to it did.
        python = repo.python(str(repo.path / "src"))
        command = f"{python} check.py {{out}}"
    elif where == "main checkout of a worktree":
        python = str(repo.path / repo.python(str(repo.path / "src"))).replace("\\", "/")
        repo.git("checkout", "-q", "main")
        repo.git("worktree", "add", "-q", str(tmp_path / "tree"), "feature")
        repo.path = tmp_path / "tree"
        repo.monkeypatch.chdir(repo.path)
        command = f"{python} check.py {{out}}"
    elif where == "PYTHONPATH":
        repo.monkeypatch.setenv("PYTHONPATH", str(repo.path / "src"))
    elif where == "link":
        try:
            (tmp_path / "link").symlink_to(repo.path, target_is_directory=True)
        except OSError:
            pytest.skip("no symbolic links here")
        repo.monkeypatch.setenv("PYTHONPATH", str(tmp_path / "link" / "src"))
    else:
        core = CORE.replace("PROMPT = Path(__file__).resolve().parents[2]", "import os\nPROMPT = ")
        core = core.replace(' / "prompts" / "system.txt"', 'Path(os.environ["PROMPT"])')
        repo.write({"src/shop/core.py": core})
        repo.commit("Read the prompt from a variable")
        repo.git("branch", "-f", "main")
        repo.monkeypatch.setenv("PROMPT", str(repo.path / "prompts/system.txt"))
    repo.write({"prompts/system.txt": WORSE})
    assert run(tmp_path / "out", command=command) == 1, capsys.readouterr()
    shown = capsys.readouterr().out
    if command:
        assert "Python looks first in each version's own src.\n" in shown


@pytest.mark.parametrize("cause", ["isolated", "import hook"])
def test_an_environment_that_cannot_be_split_is_refused(
    repo: Repo, tmp_path: Path, cause: str, capsys: Capture
) -> None:
    python = repo.python(str(repo.path / "src"))
    flag = "-I " if cause == "isolated" else ""
    if cause == "import hook":
        library = next((repo.path / ".venv").glob("[Ll]ib*/**/site-packages"))
        source = repo.path / "src/shop/__init__.py"
        (library / "hook.py").write_text(
            "import sys, importlib.util as u\nclass Finder:\n"
            "    @staticmethod\n    def find_spec(name, path=None, target=None):\n"
            f"        if name == 'shop': return u.spec_from_file_location(name, r'{source}')\n"
            "sys.meta_path.insert(0, Finder)\n"
        )
        (library / "_editable.pth").write_text("import hook\n")
    repo.write({"prompts/system.txt": WORSE})
    assert run(tmp_path / "out", command=f"{python} {flag}check.py {{out}}") == 3
    shown = capsys.readouterr().out
    assert "Python would load shop from" in shown
    assert "Use --baseline and --candidate with two checkouts." in shown
    assert list(repo.temp.iterdir()) == []


@pytest.mark.parametrize("given", ["data", "data/facts.txt"])
def test_every_launch_starts_from_the_same_files(
    repo: Repo, tmp_path: Path, given: str, capsys: Capture
) -> None:
    """What an agent leaves in its folder must not help or hurt the next round."""
    dirty = (
        "import os, subprocess, pathlib\n"
        "def git(*a):\n"
        "    done = subprocess.run(['git', *a], capture_output=True, text=True, check=True)\n"
        "    return done.stdout\n"
        "seen = [git('status', '--porcelain', '--ignored'), git('branch'), git('tag'),\n"
        "        git('config', 'user.name'), pathlib.Path('README.md').read_text(),\n"
        "        git('rev-list', '--count', 'HEAD'), str(sorted(os.listdir('.'))),\n"
        "        str(os.listdir('..')), str(os.listdir('data')), str(os.listdir('src/shop')),\n"
        "        pathlib.Path('data/facts.txt').read_text()]\n"
        f"with open({str(tmp_path / 'seen')!r}, 'a') as log: log.write(repr(seen) + '\\n')\n"
        "git('checkout', '-q', '-b', 'work'); git('tag', 'done')\n"
        "git('config', 'user.name', 'agent')\n"
        "pathlib.Path('README.md').write_text('edited'); pathlib.Path('new').mkdir()\n"
        "git('commit', '-q', '-a', '-m', 'work')\n"
        "pathlib.Path('README.md').unlink(); pathlib.Path('new/file').write_text('x')\n"
        "pathlib.Path('.env').write_text('x'); pathlib.Path('data/facts.txt').write_text('')\n"
        "git('worktree', 'add', '-q', '../left'); git('init', '-q', 'src/shop/own')\n"
        "git('init', '-q', 'src/shop')\n"
        "pathlib.Path('data/more.txt').write_text('x'); pathlib.Path('.git/index.lock').touch()\n"
    )
    repo.write({"check.py": dirty + (repo.path / "check.py").read_text()})
    repo.commit("A messy agent")
    repo.git("branch", "-f", "main")
    repo.write({"prompts/system.txt": "0 \n", "data/facts.txt": "true"})
    before = repo.state()
    assert run(tmp_path / "out", "--copy", given) == 0, capsys.readouterr()
    assert ("the rest of data/" in capsys.readouterr().out) == (given != "data")
    seen = (tmp_path / "seen").read_text().splitlines()
    assert len(seen) > 8
    assert len(set(seen)) == 1
    assert "'true'" in seen[0]
    assert repo.state() == before


@pytest.mark.skipif(os.name == "nt", reason="needs links")
def test_copy_never_writes_through_a_tracked_link(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    """On main, data leads to a folder of the user. The branch has a small sample in its place."""
    own = tmp_path / "own"
    own.mkdir()
    (own / "x.json").write_text("everything")
    (repo.path / "data").symlink_to(own, target_is_directory=True)
    repo.commit("Data")
    repo.git("branch", "-f", "main")
    (repo.path / "data").unlink()
    repo.write({"prompts/system.txt": WORSE, "data/x.json": "sample"})
    repo.commit("A sample")
    assert run(tmp_path / "out", "--copy", "data/x.json") == 3
    assert "a folder of data/x.json is a link in one version." in capsys.readouterr().out
    assert (own / "x.json").read_text() == "everything"


@pytest.mark.skipif(os.name == "nt", reason="needs links")
@pytest.mark.parametrize("place", [".", "data/sub"])
def test_an_agent_that_links_to_the_users_files(
    repo: Repo, tmp_path: Path, place: str, capsys: Capture
) -> None:
    own = repo.path if place == "." else tmp_path / "own"
    link = (
        "import atexit, os\n"
        f"place = os.path.abspath({place!r})\n"
        "def swap():\n"
        "    os.rename(place, place + '-moved')\n"
        f"    os.symlink({str(own)!r}, place)\n"
        "atexit.register(swap)\n"
    )
    repo.write({"check.py": link + (repo.path / "check.py").read_text()})
    repo.commit("An agent that makes links")
    repo.git("branch", "-f", "main")
    repo.write({"prompts/system.txt": WORSE, "data/sub/x": "sample"})
    if place != ".":
        own.mkdir()
        (own / "x").write_text("mine")
    before = repo.state()
    code = run(tmp_path / "out", "--copy", "data/sub/x")
    shown = capsys.readouterr().out
    assert repo.state() == before
    if place == ".":
        assert code == 3 and "The command put a link in the place of" in shown
    else:
        assert code == 1 and (own / "x").read_text() == "mine"


@pytest.mark.parametrize("given", [False, True])
def test_a_file_that_git_does_not_track(
    repo: Repo, tmp_path: Path, given: bool, capsys: Capture
) -> None:
    code = CORE + "\nPath('data/facts.txt').read_text()\n"
    repo.write({"src/shop/core.py": code, "data/facts.txt": "true"})
    repo.commit("Read the facts")
    repo.git("branch", "-f", "main")
    repo.write({"prompts/system.txt": "0 \n"})
    if given:
        assert run(tmp_path / "out", "--copy", "data") == 0
        assert "Both versions use a copy of your data.\n" in capsys.readouterr().out
        return
    assert run(tmp_path / "out") == 3
    shown = capsys.readouterr()
    assert "In neither version, because Git does not track them: data/." in shown.out
    assert (
        "The command asked for data, which is in neither version. If it is an input, add --copy "
        "data. If it is built from your code, build it inside --command. If the command only "
        "writes there or works without it, make the folder first: sh -c 'mkdir -p data && ...'. "
        "If your agent should make it, do not copy it, because both versions would have it: move "
        "your own one away and start again. Otherwise read discovery/baseline.stderr for the first "
        "error."
    ) in shown.out
    assert "could not start" not in report(tmp_path / "out", capsys)


def test_new_tests_grade_both_versions(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    """The branch weakens its own check. Only the old agent would be held to the old one."""
    weaker = (repo.path / "check.py").read_text().replace("answer(n)", "(answer(n) or n > 4)")
    repo.write({"prompts/system.txt": WORSE, "check.py": weaker})
    assert run(tmp_path / "out") == 3
    assert (
        "check.py changed, and the command may use it to grade the agent. If it is part of your "
        "change, add --tests none. If it grades the agent, add --tests check.py, and both versions "
        "use the new one."
    ) in capsys.readouterr().out
    assert run(tmp_path / "out", "--tests", "check.py") == 1
    shown = capsys.readouterr().out
    assert "Both versions use the new check.py, so this change is not under test." in shown
    assert run(tmp_path / "out2", "--tests", "none") == 1
    assert "Changed files: check.py, prompts/system.txt." in capsys.readouterr().out


def test_tests_that_the_branch_renamed_or_removed(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    repo.write({"tests/old.json": "[]"})
    repo.commit("Cases")
    repo.git("branch", "-f", "main")
    repo.git("mv", "tests/old.json", "tests/new.json")
    repo.write(WORSE_PROMPT)
    names = ["--tests", "tests/old.json", "--tests", "tests/new.json"]
    assert run(tmp_path / "out", *names, "--plan-only") == 0
    assert "Both versions use the new tests/new.json, tests/old.json," in capsys.readouterr().out

    check = (repo.path / "check.py").read_text()
    repo.write({"check.py": check.replace("range(1,", "range(2,")})
    assert run(tmp_path / "none", "--tests", "none") == 3
    assert "The first run of the new version did not report answer[1]." in capsys.readouterr().out


def test_a_command_that_ignores_the_change_gets_no_verdict(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    repo.write({"src/shop/other.py": "x = 1\n"})
    repo.commit("Unused")
    repo.git("branch", "-f", "main")
    repo.write({"src/shop/other.py": "x = 2\n"})
    assert run(tmp_path / "out") == 3
    shown = capsys.readouterr().out
    assert (
        "The first run of the old version read none of the changed files (src/shop/other.py)."
        in shown
    ) or "ARCI cannot see here which files a command reads" in shown
    assert "ARCI could not compare the versions. verdict.txt has the reason." in report(
        tmp_path / "out", capsys
    )


@pytest.mark.parametrize("written", [True, False])
def test_a_command_that_leaves_its_folder_gets_no_verdict(
    repo: Repo, tmp_path: Path, written: bool, capsys: Capture
) -> None:
    """The path is in a tracked file, or made up inside the command, where nothing shows it."""
    source = str(repo.path / "src")
    code = repr(source) if written else f"{source[:-6]!r} + {source[-6:]!r}"
    check = (repo.path / "check.py").read_text()
    check = check.replace('sys.path.append("src")', f"sys.path.insert(0, {code})")
    repo.write({"check.py": check})
    repo.commit("A fixed path")
    repo.git("branch", "-f", "main")
    repo.write({"src/shop/core.py": CORE + "\n# changed\n"})
    assert run(tmp_path / "out") == 3
    shown = capsys.readouterr().out.replace("\\\\", "/")
    if written:
        assert f"The old version read check.py, which names {source} in your own folder" in shown
        assert "add --tests check.py, so that both versions use your new file." in shown
    else:
        reason = r"The old version used \S+ and not its own src/shop/\w+\.py\."
        assert re.search(reason, shown), shown
    report(tmp_path / "out", capsys)


def test_an_old_version_that_hardly_works_cannot_show_a_loss(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    repo.write({"prompts/system.txt": " ".join(map(str, range(2, 21)))})
    repo.commit("Broken")
    repo.git("branch", "-f", "main")
    repo.write({"prompts/system.txt": " ".join(map(str, range(1, 21)))})
    assert run(tmp_path / "out") == 3
    shown = capsys.readouterr().out
    assert "First run of the old version: 1 of 20 tasks passed. Not passed: answer[10]," in shown
    assert "Losing all of them would still be within the allowed loss" in shown
    # A floor is a limit of its own, so the campaign runs and fails it.
    assert run(tmp_path / "floor", "--floor", "0.5") in (1, 2)


def test_a_campaign_cannot_be_continued(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    """Its copies are gone, so no line may say how to go on with it."""
    repo.write({"prompts/system.txt": "0 \n"})
    assert run(tmp_path / "out", "--max-launches", "3") == 2
    text = capsys.readouterr().out + report(tmp_path / "out", capsys)
    repo.write({"prompts/system.txt": "0 1\n"})  # a loss of 5 points, near the margin
    assert run(tmp_path / "cap") == 2
    text += capsys.readouterr().out + report(tmp_path / "cap", capsys)
    assert text.count("for example with --max-rounds 36.") == 2
    assert "--resume" not in text and "--pause-after" not in text

    assert main(["check-change", "--resume", str(tmp_path / "out")]) == 3
    assert "it used --against, and its copies of the two versions are gone" in "".join(
        capsys.readouterr()
    )
    assert run(tmp_path / "paused", "--pause-after", "1") == 3
    assert "--pause-after cannot be combined with --against" in capsys.readouterr().out
    assert main(["check-change", "--resume", str(tmp_path / "out"), "--against", "main"]) == 3
    assert "--against" in "".join(capsys.readouterr())


def test_a_plan_can_be_shown_first(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    repo.write({"prompts/system.txt": "0 \n"})
    assert run(tmp_path / "out", "--plan-only") == 0
    assert "20 tasks, 12 rounds" in capsys.readouterr().out
    assert list(repo.temp.iterdir()) == []


def test_the_interval_rule(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    repo.write({"prompts/system.txt": WORSE})
    assert run(tmp_path / "out", "--rule", "interval", "--max-rounds", "30") == 1
    report(tmp_path / "out", capsys)


def test_the_documented_command(repo: Repo, tmp_path: Path) -> None:
    test = (
        "import pytest\nfrom shop.core import answer\n"
        "@pytest.mark.parametrize('n', range(1, 21))\ndef test_answer(n):\n    assert answer(n)\n"
    )
    settings = FILES["pyproject.toml"] + '[tool.pytest.ini_options]\npythonpath = ["src"]\n'
    repo.write({"tests/agent/test_a.py": test, "pyproject.toml": settings})
    repo.commit("Tests")
    repo.git("branch", "-f", "main")
    repo.write({"prompts/system.txt": WORSE})
    command = shlex.join([sys.executable, "-m", "pytest", "tests/agent", "--junitxml={out}"])
    assert run(tmp_path / "out", "--format", "junit", "--margin", "1/5", command=command) == 1


def test_the_form_with_two_commands_is_as_before(repo: Repo, tmp_path: Path) -> None:
    code = (
        "import sys\nfrom arci.cli import main\n"
        "code = main(sys.argv[1:])\n"
        "loaded = [m for m in sys.modules if m.startswith('arci.change_') and m.split('_')[1] in "
        "('against', 'versions', 'imports', 'reading')]\n"
        "assert not loaded, loaded\nraise SystemExit(code)\n"
    )
    if os.name == "nt":
        pytest.skip("check-change needs a POSIX system")
    command = shlex.join([sys.executable, "check.py", "{out}"])
    arguments = ["check-change", "--baseline", command, "--candidate", command, "--format", "csv"]
    arguments += ["--max-rounds", "12", "--out-dir", str(tmp_path / "out"), "--max-minutes", "5"]
    done = subprocess.run([sys.executable, "-c", code, *arguments], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    plan = record(tmp_path / "out", "plan.json")
    assert "against" not in plan and plan["baseline"] == plan["candidate"] == command
    assert "against" not in record(tmp_path / "out", "provenance.json")


IN_A_SHELL = "use --command \"sh -c '...'\"."


@pytest.mark.parametrize(
    ("options", "message"),
    [
        (["--against", "main"], "--against needs --command."),
        (["--command", "x {out}"], "--command, --tests and --copy need --against."),
        (["--tests", "x"], "--command, --tests and --copy need --against."),
        (["--against", "main", "--command", "pytest"], "--command must contain {out}"),
        (["--against", "main", "--command", "cd x && y {out}"], IN_A_SHELL),
        (["--against", "main", "--command", "K=1 y {out}"], IN_A_SHELL),
        (["--against", "main", "--command", "y {out} | tee log"], IN_A_SHELL),
        (["--against", "none", "--command", "y --sep '|' {out}"], "Git does not know none."),
        (
            ["--against", "main", "--command", "x {out}", "--baseline", "y {out}"],
            "Use --against with --command, or --baseline with --candidate.",
        ),
        (["--against", "main", "--command", "x {out}", "--example"], "combined with --example."),
        (["--against", "main", "--command", "x {out}", "--same"], "combined with --same."),
        ([], "--baseline and --candidate are required, or --against with --command"),
    ],
)
def test_options_that_do_not_fit(
    repo: Repo, options: list[str], message: str, capsys: Capture
) -> None:
    assert main(["check-change", "--max-rounds", "12", *options]) == 3
    assert message in "".join(capsys.readouterr())
    assert list(repo.temp.iterdir()) == []


WORSE_PROMPT = {"prompts/system.txt": WORSE}


@pytest.mark.parametrize(
    ("files", "options", "command", "message"),
    [
        ({}, [], None, "Your files are the same as the old version"),
        ({"README.md": "x"}, [], None, "Only tests, project files or documents changed"),
        (
            {"evals/prompt.txt": "x"},
            [],
            None,
            "If evals/prompt.txt is part of the agent, add --tests none.",
        ),
        (
            {"pyproject.toml": "x"},
            [],
            None,
            "Only pyproject.toml changed. ARCI cannot check here which package versions",
        ),
        ({"check.py": "x"}, ["--tests", "check.py"], None, "Only the tests changed"),
        (WORSE_PROMPT, ["--tests", "nope"], None, "Git tracks no file or folder named nope"),
        (WORSE_PROMPT, ["--copy", "nope"], None, "there is no file or folder named nope"),
        (WORSE_PROMPT, ["--copy", "src"], None, "Git tracks src"),
        (WORSE_PROMPT, ["--copy", "../x"], None, "give a relative path inside this repository"),
        (
            {**WORSE_PROMPT, "data/dist/a": ""},
            ["--copy", "data/dist"],
            None,
            "data/dist looks like build output",
        ),
        (
            {**WORSE_PROMPT, ".venv/pyvenv.cfg": ""},
            ["--copy", ".venv"],
            None,
            "Activate it and write python in --command, also inside sh -c.",
        ),
        (
            {**WORSE_PROMPT, ".env": "PROMPTS={top}/prompts\n"},
            ["--copy", ".env"],
            None,
            "Use a relative path there, or take the line out and set the variable in your shell.",
        ),
        (
            {**WORSE_PROMPT, "conf/.env": "PROMPTS={top}/prompts\n"},
            ["--copy", "conf"],
            None,
            "conf/.env names ",
        ),
        (WORSE_PROMPT, [], "./tool {out}", "The old version has no ./tool"),
        (WORSE_PROMPT, [], "{python} {top}/check.py {out}", "check.py in your own folder"),
    ],
)
def test_refused_before_the_first_launch(
    repo: Repo,
    tmp_path: Path,
    files: dict[str, str],
    options: list[str],
    command: str | None,
    message: str,
    capsys: Capture,
) -> None:
    top = str(repo.path)
    repo.write({name: text.replace("{top}", top) for name, text in files.items()})
    if "evals/prompt.txt" in files:
        repo.git("add", "-A")
    if command:
        words = command.replace("{python}", sys.executable).replace("{top}", top).split()
        command = shlex.join(words)
    assert run(tmp_path / "out", *options, command=command) == 3
    assert message in capsys.readouterr().out
    assert not (tmp_path / "out").exists()
    assert list(repo.temp.iterdir()) == []


@pytest.mark.parametrize("kind", ["part of a text", "a file that only the new version has"])
def test_a_variable_that_leads_to_the_users_own_files(
    repo: Repo, tmp_path: Path, kind: str, capsys: Capture
) -> None:
    core = CORE.replace("PROMPT = Path(__file__).resolve().parents[2]", "import os\nPROMPT = ")
    core = core.replace(' / "prompts" / "system.txt"', 'Path(os.environ["ARGS"].split("=")[-1])')
    repo.write({"src/shop/core.py": core})
    repo.commit("Read the prompt from a variable")
    repo.git("branch", "-f", "main")
    if kind == "part of a text":
        repo.write({"prompts/system.txt": WORSE, "src/shop/core.py": core + "# changed\n"})
        repo.monkeypatch.setenv("ARGS", f"--prompt={repo.path}/prompts/system.txt")
        message = "The variable ARGS names "
    else:
        repo.write({"prompts/new.txt": "0\n"})
        repo.git("add", "-A")
        repo.monkeypatch.setenv("ARGS", str(repo.path / "prompts/new.txt"))
        message = "This was the first run of the old version. Its output is in discovery/"
    assert run(tmp_path / "out") == 3
    assert message in capsys.readouterr().out


def test_what_arci_says_before_the_first_launch(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    python = repo.python(str(repo.path / "src"))
    repo.write({"tests/cases.json": "[]", "grader.py": "", "src/shop/spare.py": ""})
    repo.commit("Cases")
    repo.git("branch", "-f", "main")
    check = (repo.path / "check.py").read_text()
    repo.write({**WORSE_PROMPT, "check.py": check + "# changed\n", "grader.py": "x = 1\n"})
    repo.write({"tests/cases.json": "[1]", "pyproject.toml": "[project]\n"})
    repo.write({"src/shop/spare.py": "x = 1\n", "notes.txt": "x", "data/x": "x"})
    repo.monkeypatch.setenv("DIRENV_DIR", f"-{repo.path}")
    repo.monkeypatch.setenv("ANSWERS", str(repo.path / "cache"))
    repo.write({".env": f"KEYS={repo.path}/keys\n"})
    repo.monkeypatch.setenv("UV_PROJECT_ENVIRONMENT", str(tmp_path))
    command = f"{python} check.py {{out}}"
    repo.monkeypatch.chdir(repo.path)
    assert run(tmp_path / "out", "--tests", "tests", "--copy", ".env", command=command) == 1
    shown = capsys.readouterr().out
    for line in (
        "The command names check.py, which changed, and each version uses its own. If it grades "
        "the agent, name it with --tests too.",
        "If grader.py grades the agent, each version gets its own grader. Name it with --tests to "
        "use the new one for both.",
        "pyproject.toml changed. ARCI installs nothing. Unless your command installs packages in "
        "an environment of its own, both versions run with the packages that you have now. If the "
        "old version does not work with them, it fails tasks for that reason, and this can hide a "
        "loss. A plain pip install would change yours.",
        "Each version uses its own pyproject.toml. If a test setting or the test command changed "
        "there, such as reruns, name it with --tests to use the new one for both.",
        "A program that your command starts without PYTHONPATH, such as an MCP server, still runs "
        "the code in your own folder.",
        "Both versions still see your own folder in .env, ANSWERS, DIRENV_DIR. This matters only "
        "if the agent reads or writes files through it: both versions then share them.",
    ):
        assert line + "\n" in shown
    # The environment is used from its place, so it is not missing.
    assert "because Git does not track them: data/, notes.txt. Use git add" in shown
    # Said once, although neither version read it.
    seen = re.findall(r"ARCI did not see the first run of the (\w+) version read (.*)\. A", shown)
    assert seen and seen[0][0] == "old"
    assert "src/shop/spare.py" in seen[0][1] and "prompts/system.txt" not in seen[0][1]
    assert len(seen) == 1 or "spare.py" not in seen[1][1]


def test_a_new_test_that_the_old_version_cannot_pass(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    check = (repo.path / "check.py").read_text()
    more = check.replace('" + rows)', '" + rows + new)').replace(
        "with open", "new = 'new,' + ('pass' if answer(0) else 'fail') + '\\n'\nwith open"
    )
    repo.write({"check.py": more, "prompts/system.txt": "30\n"})
    # Each version runs its own tests, and the old one does not have this one.
    assert run(tmp_path / "none", "--tests", "none") == 3
    assert (
        "The old version does not have this test. Leave new tests out of both versions, for "
        "example with --ignore or --deselect."
    ) in capsys.readouterr().out
    assert run(tmp_path / "new", "--tests", "check.py") == 0
    assert (
        "A test that only the new version can pass counts as a gain and can hide a loss."
    ) in capsys.readouterr().out


def test_a_new_module_without_git_add(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    repo.write({"src/shop/router.py": "", "src/shop/core.py": "import shop.router\n" + CORE})
    assert run(tmp_path / "out") == 3
    assert (
        "The command imports src/shop/router.py, which is in neither version. If it is part of "
        "your change, run git add src/shop/router.py. If a tool generates it, run that tool inside "
        "--command, for example with sh -c, so that each version gets its own."
    ) in capsys.readouterr().out


def test_a_word_in_an_answer_is_not_a_missing_file(repo: Repo, tmp_path: Path) -> None:
    check = (repo.path / "check.py").read_text()
    repo.write({"check.py": "print('some data is missing, model not found')\n" + check})
    repo.write({"prompts/system.txt": "0 1\n"})
    repo.commit("One task fails and says so")
    repo.git("branch", "-f", "main")
    repo.write({"prompts/system.txt": "0 1 \n", "data/x": "not used"})
    assert run(tmp_path / "out") == 0


def test_results_of_an_earlier_run_get_no_verdict(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    """The evaluation stops at a missing key, and the script then copies the committed results."""
    check = (repo.path / "check.py").read_text().replace('sys.argv[1], "x"', '"results.csv", "w"')
    script = (
        "import subprocess, sys\n"
        "subprocess.run([sys.executable, 'check.py'])\n"
        "open(sys.argv[1], 'xb').write(open('results.csv', 'rb').read())\n"
    )
    repo.write({"check.py": check, "eval.py": script})
    subprocess.run([sys.executable, "check.py"], cwd=repo.path, check=True)
    key = "open('prompts/system.txt').read(); open('.env').read()\n"
    repo.write({"check.py": key + check, ".env": "KEY=1\n"})
    repo.commit("With the results of the last run")
    repo.git("branch", "-f", "main")
    repo.write(WORSE_PROMPT)
    command = shlex.join([sys.executable, "eval.py", "{out}"])
    assert run(tmp_path / "out", command=command) == 3
    shown = capsys.readouterr().out
    assert (
        "The results are the same as results.csv, which the command did not write." in shown
    ) or "ARCI cannot see here which files a command reads" in shown
    # A script that also converts them hands in other bytes. ARCI can only point at the error.
    repo.write({"eval.py": script.replace(".read())", ".read().replace(b'answer', b'task'))")})
    assert run(tmp_path / "other", "--tests", "eval.py", "--plan-only", command=command) in (0, 3)
    assert "went on after a Python error, see discovery/baseline.stderr" in capsys.readouterr().out
    assert run(tmp_path / "key", "--copy", ".env", "--tests", "eval.py", command=command) == 1


STOPS = """\
import os, subprocess, sys
late = int(os.environ["ARCI_CHANGE_ROUND"]) >= START
if late and os.environ["ARCI_CHANGE_ARM"] in SIDES:
    print("agent: 429 quota exceeded", file=sys.stderr)
else:
    subprocess.run([sys.executable, "check.py"], check=True)
"""
HANDS_IN = {
    "copies": """open(sys.argv[1], "xb").write(open("results/latest.csv", "rb").read())\n""",
    "moves": """os.rename("results/latest.csv", sys.argv[1])\n""",
    "converts": """\
print(open("metrics.json").read())
head, *rows = open("results/latest.csv").read().splitlines(True)
open(sys.argv[1], "x").write(head + "".join(reversed(rows)))
""",
}


@pytest.mark.parametrize("how", HANDS_IN)
@pytest.mark.parametrize("start", [1, 2])
@pytest.mark.parametrize("sides", [("candidate",), ("baseline", "candidate")])
def test_old_results_in_any_round(
    repo: Repo, tmp_path: Path, how: str, start: int, sides: tuple[str, ...], capsys: Capture
) -> None:
    """The agent stops from some round on, and the script hands in the committed results."""
    if not os.access("/proc/self", os.R_OK):
        pytest.skip("needs a system that is known to record access times")
    check = (repo.path / "check.py").read_text()
    repo.write(
        {
            "check.py": check.replace('sys.argv[1], "x"', '"results/latest.csv", "w"')
            + "\nopen('metrics.json', 'w').write('{}')\n",
            "eval.py": STOPS.replace("START", str(start)).replace("SIDES", str(sides))
            + HANDS_IN[how],
            "results/latest.csv": "",
            "metrics.json": "",
        }
    )
    subprocess.run([sys.executable, "check.py"], cwd=repo.path, check=True)
    repo.commit("With the results of the last run")
    repo.git("branch", "-f", "main")
    repo.write({"prompts/system.txt": "0 1\n"})
    code = run(tmp_path / "out", command=shlex.join([sys.executable, "eval.py", "{out}"]))
    shown = capsys.readouterr().out
    where = f"round-{start:03d}/"
    if how != "converts":
        assert "The results are the same as results/latest.csv, which the command did not" in shown
        assert f"stopped early, read {where}" in shown
    else:
        line = (
            "The new version read results/latest.csv and did not write it, although an earlier run "
            "did."
            + " That is fine if only your agent writes it, or if it holds the best run so far."
            * (start == 2)
            + " If it holds the results of your evaluation, that stopped early, and these are old "
            f"ones. Then read {where}candidate.stderr for the first error, and remove the file"
        )
        assert shown.count(line) == 1
    assert code == (0 if how == "converts" and start == 2 else 3)


@pytest.mark.parametrize("name", ["results/best.csv", "docs/report.md", "src/shop/report.py"])
def test_the_agent_no_longer_writes_a_file(
    repo: Repo, tmp_path: Path, name: str, capsys: Capture
) -> None:
    """Only the good version writes it, and it names every task. The loss is a BLOCK."""
    check = (repo.path / "check.py").read_text()
    tasks = "".join(f"# answer[{n}]\n" for n in range(1, 21))
    writes = (
        f"\nif 'fail' not in open({name!r}).read() + rows:\n    open({name!r}, 'a').write('# 1')\n"
    )
    repo.write({"check.py": check + writes, name: tasks})
    repo.commit("Keep the best run")
    repo.git("branch", "-f", "main")
    repo.write({"prompts/system.txt": WORSE})
    assert run(tmp_path / "out") == 1
    said = f"The new version read {name} and did not write it" in capsys.readouterr().out
    assert said == (not name.endswith(".py"))


@pytest.mark.parametrize("fails", ["the old version", "the new version"])
@pytest.mark.parametrize("asked", ["data/facts.txt", "data/facts.txt/../more.txt"])
def test_a_line_about_a_copied_file(
    repo: Repo, tmp_path: Path, asked: str, fails: str, capsys: Capture
) -> None:
    """Both versions have the file, but it can lead to another one that they do not have."""
    good = (repo.path / "prompts/system.txt").read_text()
    says = f"\nif 'fail' in rows:\n    print('{asked} not found')\n"
    repo.write({"check.py": (repo.path / "check.py").read_text() + says})
    repo.write({"prompts/system.txt": WORSE if fails == "the old version" else good})
    repo.commit("Say which file has no answer")
    repo.git("branch", "-f", "main")
    repo.write({"prompts/system.txt": good if fails == "the old version" else WORSE})
    repo.write({"data/facts.txt": "1", "data/more.txt": "2"})
    code = run(tmp_path / "out", "--copy", "data/facts.txt")
    assert code == (3 if fails == "the old version" else 1)
    assert (
        "The command asked for data, which is in both versions only in part, as --copy gave it. If "
        "it is an input, add --copy data."
    ) in capsys.readouterr().out


NEEDS = CORE.replace("    return n", "    if n > 15:\n        open('.env').read()\n    return n")
GRADE = """\
def grade(n):
    try:
        return answer(n)
    except Exception as error:
        print(error)
        return False


rows ="""


def test_only_the_new_version_needs_an_untracked_file(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    """Without the file it fails tasks, and only the user can tell that this is no loss."""
    check = (repo.path / "check.py").read_text()
    check = check.replace("rows =", GRADE, 1).replace("if answer(n)", "if grade(n)")
    repo.write({"check.py": check})
    repo.commit("A test runner that goes on after an error")
    repo.git("branch", "-f", "main")
    repo.write({"src/shop/core.py": NEEDS, ".env": "KEY=1\n"})
    assert run(tmp_path / "out") == 1
    assert (
        "The new version failed tasks, and this can be the reason. The command asked for .env, "
        "which is in neither version. If it is an input, add --copy .env."
    ) in capsys.readouterr().out
    assert run(tmp_path / "copy", "--copy", ".env") == 0


def test_a_file_that_the_agent_should_have_made(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    """It is in the user's folder from an earlier run. With --copy, both versions would have it."""
    check = (repo.path / "check.py").read_text()
    drafts = """\
os.makedirs("data", exist_ok=True)
for n in range(1, 21):
    if answer(n):
        open(f"data/{n}.txt", "w").close()


def answer(n):
    if not os.path.exists(f"data/{n}.txt"):
        print(f"data/{n}.txt not found")
    return os.path.exists(f"data/{n}.txt")


rows ="""
    repo.write({"check.py": check.replace("rows =", drafts, 1), "data/.gitkeep": ""})
    repo.git("add", "-f", "data/.gitkeep")
    repo.commit("Save a draft for each answer")
    repo.git("branch", "-f", "main")
    repo.write({"prompts/system.txt": WORSE, "data/3.txt": "", "data/4.txt": ""})
    assert run(tmp_path / "out") == 1
    assert "in neither version" not in capsys.readouterr().out.replace("is in neither version:", "")


@pytest.mark.parametrize("number", [1, 4])
def test_a_copy_that_cannot_be_restored(
    repo: Repo, tmp_path: Path, number: int, capsys: Capture
) -> None:
    restore, calls = Copy.restore, [0]

    def full(copy: Copy) -> None:
        calls[0] += 1
        if calls[0] == number:
            raise OSError(28, "No space left on device")
        restore(copy)

    repo.monkeypatch.setattr(Copy, "restore", full)
    repo.write(WORSE_PROMPT)
    assert run(tmp_path / "out") == 3
    assert "No space left on device" in capsys.readouterr().out
    text = report(tmp_path / "out", capsys)
    assert "launch failed: could not start." in text


def test_git_variables_of_a_hook_do_not_reach_the_agent(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    """Git sets GIT_DIR for a hook in a worktree. The agent's commit would land on the branch."""
    commit = "['git', 'commit', '-q', '--allow-empty', '-m', 'x']"
    act = f"import subprocess\nsubprocess.run({commit}, check=True)\n"
    repo.write({"check.py": act + (repo.path / "check.py").read_text()})
    repo.commit("An agent that commits")
    repo.git("branch", "-f", "main")
    repo.git("checkout", "-q", "main")
    repo.git("worktree", "add", "-q", str(tmp_path / "tree"), "feature")
    git, repo.path = repo.path / ".git/worktrees/tree", tmp_path / "tree"
    repo.monkeypatch.chdir(repo.path)
    repo.write({"prompts/system.txt": "0 \n"})
    before = repo.git("rev-parse", "feature")
    repo.monkeypatch.setenv("GIT_DIR", str(git))
    assert run(tmp_path / "out", "--plan-only") == 0, capsys.readouterr()
    assert repo.git("rev-parse", "feature") == before


def test_records_do_not_become_part_of_the_change(repo: Repo, capsys: Capture) -> None:
    repo.write(WORSE_PROMPT)
    command = shlex.join([sys.executable, "check.py", "{out}"])
    arguments = ["check-change", "--against", "main", "--command", command, "--format", "csv"]
    assert main([*arguments, "--max-rounds", "12"]) == 1
    assert "because Git does not track them" not in capsys.readouterr().out
    repo.git("add", "-A")
    assert repo.git("diff", "--name-only", "--cached").split() == ["prompts/system.txt"]
    # A folder that the user made is left as it is.
    (repo.path / "arci-changes/.gitignore").unlink()
    assert main([*arguments, "--max-rounds", "12", "--plan-only"]) == 0
    assert not (repo.path / "arci-changes/.gitignore").exists()
