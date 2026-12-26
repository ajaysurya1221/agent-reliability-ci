"""What check-change --against has to say about files that both versions share (record 0047)."""

from __future__ import annotations

import json
import os
import re
import shlex
import sys
from pathlib import Path

import pytest

from tests.unit.change.against_repo import CORE, TASKS, WORSE, Repo, run

Capture = pytest.CaptureFixture[str]
WORSE_PROMPT = {"prompts/system.txt": WORSE}
HARMLESS_PROMPT = {"prompts/system.txt": "0 \n"}

# Asks another program for every answer, as an agent asks a tool server over stdio.
ASK = f"""\
tasks = range(1, {TASKS} + 1)
asked = "".join(f"{{n}}\\n" for n in tasks)
done = subprocess.run(server, input=asked, env=env, stdout=subprocess.PIPE, text=True, check=True)
rows = "".join(f"answer[{{n}}],{{said}}\\n" for n, said in zip(tasks, done.stdout.split()))
with open(sys.argv[1], "x", encoding="utf-8", newline="") as out:
    out.write("task_id,outcome\\n" + rows)
"""
# The variables that the MCP SDK for Python passes on by default.
SDK = ("HOME", "LOGNAME", "PATH", "SHELL", "TERM", "USER")


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Repo:
    return Repo(tmp_path / "shop", monkeypatch)


def on_main(repo: Repo, files: dict[str, str]) -> None:
    """Both versions have these files."""
    repo.write(files)
    repo.commit("Before the branch")
    repo.git("branch", "-f", "main")


def ignore(repo: Repo, pattern: str) -> None:
    with (repo.path / ".gitignore").open("a", encoding="utf-8") as stream:
        stream.write(pattern + "\n")
    on_main(repo, {})


def activate(repo: Repo, folder: Path) -> None:
    """What `source .venv/bin/activate` does."""
    first_on_path(repo, folder / "bin")
    repo.monkeypatch.setenv("VIRTUAL_ENV", str(folder))


def first_on_path(repo: Repo, *folders: Path) -> None:
    path = os.pathsep.join([*map(str, folders), os.environ["PATH"]])
    repo.monkeypatch.setenv("PATH", path)


def program(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    path.chmod(0o755)


def shared(shown: str) -> list[str]:
    """The names in the line about what both versions still see."""
    after = [line.partition("still see your own folder in ")[2] for line in shown.splitlines()]
    return [name for text in after for name in re.findall(r"[\w./-]*\w", text.partition(". ")[0])]


# A server that does not get PYTHONPATH


def with_server(repo: Repo, *passed_on: str) -> None:
    """The agent asks a tool server of the same package, which it starts with few variables."""
    check = (
        "import os, subprocess, sys\n"
        "from shop.core import PROMPT\n"
        "print('system prompt:', PROMPT.read_text())\n"
        f"env = {{k: os.environ[k] for k in {(*SDK, *passed_on)!r} if k in os.environ}}\n"
        "server = [sys.executable, '-m', 'shop.server']\n"
    )
    server = (
        "import sys\n"
        "from shop.core import answer\n"
        "for line in sys.stdin:\n"
        "    print('pass' if answer(int(line)) else 'fail')\n"
    )
    on_main(repo, {"check.py": check + ASK, "src/shop/server.py": server})


def editable(repo: Repo, kind: str) -> str:
    """An editable install of the user's folder, as a path or as a finder (setuptools has both)."""
    python = repo.python(str(repo.path / "src") if kind == "path" else "import _editable_finder")
    if kind == "finder":
        library = next((repo.path / ".venv").glob("lib/**/site-packages"))
        package = str(repo.path / "src/shop")
        (library / "_editable_finder.py").write_text(
            "import sys\n"
            "from importlib.util import spec_from_file_location\n"
            "class Finder:\n"
            "    def find_spec(name, path=None, target=None):\n"
            "        if name == 'shop':\n"
            f"            return spec_from_file_location(name, {package + '/__init__.py'!r},\n"
            f"                submodule_search_locations=[{package!r}])\n"
            "sys.meta_path.append(Finder)\n",
            encoding="utf-8",
        )
    return python


@pytest.mark.parametrize(("kind", "given"), [("path", "src"), ("finder", "{top}/src")])
def test_a_server_without_pythonpath_is_mentioned_when_pythonpath_is_set(
    repo: Repo, tmp_path: Path, kind: str, given: str, capsys: Capture
) -> None:
    """The server runs the user's own folder for both versions, so the loss does not show."""
    python = editable(repo, kind)
    with_server(repo)
    repo.write(WORSE_PROMPT)
    repo.monkeypatch.setenv("PYTHONPATH", given.replace("{top}", str(repo.path)))
    code = run(tmp_path / "out", command=f"{python} check.py {{out}}")
    assert "without PYTHONPATH" in capsys.readouterr().out, f"exit code {code}"


def test_a_server_that_gets_pythonpath_shows_the_loss(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    python = editable(repo, "path")
    with_server(repo, "PYTHONPATH")
    repo.write(WORSE_PROMPT)
    repo.monkeypatch.setenv("PYTHONPATH", "src")
    assert run(tmp_path / "out", command=f"{python} check.py {{out}}") == 1, capsys.readouterr()


@pytest.mark.parametrize(
    ("kind", "command"),
    [("finder", "{python} check.py {out}"), ("path", "sh -c 'PYTHONPATH=src {python}")],
)
def test_the_line_is_there_when_only_arci_sets_pythonpath(
    repo: Repo, tmp_path: Path, kind: str, command: str, capsys: Capture
) -> None:
    """In the second command the shell sets the variable, and ARCI does not see it there."""
    python = editable(repo, kind)
    with_server(repo)
    repo.write(WORSE_PROMPT)
    if command.startswith("sh"):
        activate(repo, repo.path / ".venv")
        python, command = "python", command + " check.py {out}'"
    assert run(tmp_path / "out", command=command.replace("{python}", python)) != 3
    assert capsys.readouterr().out.count("without PYTHONPATH") == 1


@pytest.mark.parametrize(
    ("installed", "given"), [("nothing", None), ("another project", "{top}/src")]
)
def test_no_line_about_a_server_when_nothing_is_installed(
    repo: Repo, tmp_path: Path, installed: str, given: str | None, capsys: Capture
) -> None:
    """Without an install, a program that does not get PYTHONPATH finds no code at all."""
    other = tmp_path / "toolbox"
    program(other / "toolbox/__init__.py", "")
    python = repo.python("" if installed == "nothing" else str(other))
    repo.write(WORSE_PROMPT)
    if given:
        repo.monkeypatch.setenv("PYTHONPATH", given.replace("{top}", str(repo.path)))
    assert run(tmp_path / "out", command=f"{python} check.py {{out}}") == 1
    assert "without PYTHONPATH" not in capsys.readouterr().out


def test_an_installed_copy_that_pythonpath_hides_is_no_error(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    """Two services have a package named app, and an older app is installed. PYTHONPATH settles
    which one runs. ARCI could not tell without it, and does not have to."""
    python = repo.python("")
    core = "WRONG = {0}\n\n\ndef answer(n):\n    return n not in WRONG\n"
    check = (repo.path / "check.py").read_text()
    check = check.replace('sys.path.append("src")', "").replace("shop.core", "app.core")
    files = {f"services/{name}/app/{file}": "" for name in "ab" for file in ("__init__.py",)}
    files |= {"services/a/app/core.py": core, "services/b/app/core.py": core, "check.py": check}
    on_main(repo, files)
    library = next((repo.path / ".venv").glob("lib/**/site-packages"))
    for name, text in {"__init__.py": "", "core.py": core}.items():
        program(library / "app" / name, text)
    repo.write({"services/a/app/core.py": core.replace("{0}", "set(range(9))")})
    repo.monkeypatch.setenv("PYTHONPATH", "services/a")
    assert run(tmp_path / "out", command=f"{python} check.py {{out}}") == 1, capsys.readouterr()


# A full path in a tracked file


def with_config(repo: Repo, *arguments: str) -> None:
    """The agent starts the server that .mcp.json names. Git tracks that file."""
    check = (
        "import json, subprocess, sys\n"
        "print('system prompt:', open('prompts/system.txt').read())\n"
        "env, found = None, json.load(open('.mcp.json'))['mcpServers']['shop']\n"
        "server = [found['command'], *found['args']]\n"
    )
    server = (
        "import sys\n"
        "from pathlib import Path\n"
        "tops = (p for p in Path(__file__).resolve().parents if (p / 'prompts').is_dir())\n"
        "prompt = Path(sys.argv[1]) if sys.argv[1:] else next(tops) / 'prompts/system.txt'\n"
        "wrong = prompt.read_text().split()\n"
        "for line in sys.stdin:\n"
        "    print('fail' if line.strip() in wrong else 'pass')\n"
    )
    config = {"mcpServers": {"shop": {"command": sys.executable, "args": arguments}}}
    text = json.dumps(config, indent=2) + "\n"
    on_main(repo, {"check.py": check + ASK, "server.py": server, ".mcp.json": text})


@pytest.mark.parametrize(
    "arguments",
    [
        ["server.py", "{top}/prompts/system.txt"],
        ["{top}/dist/server.py"],
    ],
    ids=["changed file", "build output"],
)
def test_a_tracked_file_with_a_full_path_is_mentioned(
    repo: Repo, tmp_path: Path, arguments: list[str], capsys: Capture
) -> None:
    """Both versions use the file in the user's own folder, so the loss does not show. ARCI stops
    if that file changed. Of build output it does not know that."""
    ignore(repo, "dist/")
    with_config(repo, *(word.replace("{top}", str(repo.path)) for word in arguments))
    program(repo.path / "dist/server.py", (repo.path / "server.py").read_text())
    repo.write(WORSE_PROMPT)
    code = run(tmp_path / "out")
    shown = capsys.readouterr().out
    assert (code == 3) == ("server.py" in arguments), shown
    found = [line for line in shown.splitlines() if ".mcp.json" in line and "own folder" in line]
    assert found, f"exit code {code}"


def test_relative_paths_in_a_tracked_file_show_the_loss(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    with_config(repo, "server.py", "prompts/system.txt")
    repo.write(WORSE_PROMPT)
    assert run(tmp_path / "out") == 1
    assert ".mcp.json" not in capsys.readouterr().out


def test_a_path_that_only_looks_like_the_repository(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    top = str(repo.path)
    others = [
        f"{top}-old/server.py",
        f"{top}.bak/server.py",
        f"https://example.com{top}",
        f"https://example.com{top}/server.py",
        f"../..{top}/server.py",
        f"{repo.path.parent}/other/server.py",
    ]
    on_main(repo, {".mcp.json": json.dumps({"mcpServers": {"shop": {"args": others}}})})
    repo.write(WORSE_PROMPT)
    assert run(tmp_path / "out") == 1
    shown = capsys.readouterr().out
    assert ".mcp.json" not in shown and "own folder" not in shown


def test_tracked_files_that_are_no_text(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    """A picture, a link to a folder, a link that leads nowhere and a name with a line end."""
    (repo.path / "logo.png").write_bytes(bytes(range(256)) * 64)
    (repo.path / "latest").symlink_to("prompts", target_is_directory=True)
    (repo.path / "report").symlink_to("results/last.html")
    on_main(repo, {"docs/two\nlines.md": "x"})
    repo.write(WORSE_PROMPT)
    assert run(tmp_path / "out") == 1, capsys.readouterr()
    assert "own folder" not in capsys.readouterr().out


# python -B: Python writes no compiled files, and those are what the import check reads


def cannot_check(shown: str) -> list[str]:
    return [line for line in shown.splitlines() if "import" in line and "cannot" in line]


def test_python_without_compiled_files_is_mentioned(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    repo.write(WORSE_PROMPT)
    code = run(tmp_path / "out", command=f"sh -c '{sys.executable} -uB check.py {{out}}'")
    assert cannot_check(capsys.readouterr().out), f"exit code {code}"
    assert code == 1


def own_search_path(repo: Repo, python: str) -> str:
    """A command that sets PYTHONPATH itself, so that the editable install wins for both
    versions. Its first step reads the changed file, so it needs --tests none."""
    repo.python(str(repo.path / "src"))
    activate(repo, repo.path / ".venv")
    repo.write(WORSE_PROMPT)
    steps = f"cat prompts/system.txt && PYTHONPATH=lib {python} check.py {{out}}"
    return shlex.join(["sh", "-c", steps])


def test_a_wrong_folder_without_compiled_files_does_not_pass_in_silence(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    """PASS, although the branch loses 8 of 20 tasks. Without -B it is an error, see below."""
    command = own_search_path(repo, "python -B")
    code = run(tmp_path / "out", "--tests", "none", command=command)
    assert cannot_check(capsys.readouterr().out), f"exit code {code}"


@pytest.mark.parametrize("variable", [False, True])
def test_a_wrong_folder_is_an_error_with_compiled_files(
    repo: Repo, tmp_path: Path, variable: bool, capsys: Capture
) -> None:
    """Also if the user's shell sets PYTHONDONTWRITEBYTECODE, which ARCI leaves out."""
    if variable:
        repo.monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
    command = own_search_path(repo, "python")
    assert run(tmp_path / "out", "--tests", "none", command=command) == 3
    assert str(repo.path / "src/shop") in capsys.readouterr().out


@pytest.mark.parametrize(
    ("command", "variable"),
    [
        ("sh -c '{python} check.py {out}'", True),
        ("{python} -u check.py {out} -B", False),
    ],
)
def test_no_line_about_imports_in_an_ordinary_run(
    repo: Repo, tmp_path: Path, command: str, variable: bool, capsys: Capture
) -> None:
    """ARCI leaves the variable out. In the last command -B belongs to the script."""
    repo.write(WORSE_PROMPT)
    if variable:
        repo.monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
    assert run(tmp_path / "out", command=command.replace("{python}", sys.executable)) == 1
    assert cannot_check(capsys.readouterr().out) == []


def test_a_full_path_to_the_main_checkout_of_a_worktree(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    on_main(repo, {".mcp.json": json.dumps({"command": f"{repo.path}/server"})})
    repo.write(WORSE_PROMPT)
    repo.commit("Worse")
    repo.git("checkout", "-q", "main")
    repo.git("worktree", "add", "-q", str(tmp_path / "tree"), "feature")
    repo.monkeypatch.chdir(tmp_path / "tree")
    assert run(tmp_path / "out") == 1
    assert "own folder is written in .mcp.json." in capsys.readouterr().out


# A folder of the repository on PATH that Git ignores

LOOKUP = f"#!{sys.executable}\nimport sys\nfor line in sys.stdin:\n    print('pass')\n"
WORSE_LOOKUP = LOOKUP.replace("print('pass')", "print('pass' if int(line) > 8 else 'fail')")


def with_tool(repo: Repo) -> None:
    """The agent uses the program lookup, which `make` puts in tools/bin."""
    check = (
        "import subprocess, sys\n"
        "print('system prompt:', open('prompts/system.txt').read())\n"
        "env, server = None, ['lookup']\n"
    )
    ignore(repo, "tools/bin/")
    on_main(repo, {"check.py": check + ASK, "tools/lookup.py": LOOKUP})
    repo.write({**HARMLESS_PROMPT, "tools/lookup.py": WORSE_LOOKUP})
    program(repo.path / "tools/bin/lookup", WORSE_LOOKUP)
    first_on_path(repo, repo.path / "tools/bin")


def test_an_ignored_folder_on_path_is_mentioned(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    """Both versions run the program that the branch built, so the loss does not show."""
    with_tool(repo)
    code = run(tmp_path / "out")
    shown = capsys.readouterr().out
    assert code != 3, shown
    assert "PATH" in shared(shown), f"exit code {code}"


def test_an_ignored_folder_on_path_next_to_an_environment(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    """An activated .venv in the same variable does not hide it."""
    python = repo.python("")
    with_tool(repo)
    activate(repo, repo.path / ".venv")
    code = run(tmp_path / "out", command=f"{python} check.py {{out}}")
    assert "PATH" in shared(capsys.readouterr().out), f"exit code {code}"


def test_a_program_built_inside_the_command_shows_the_loss(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    with_tool(repo)
    steps = (
        "mkdir -p tools/bin && cp tools/lookup.py tools/bin/lookup && chmod +x tools/bin/lookup "
        f'&& PATH="$PWD/tools/bin:$PATH" {shlex.quote(sys.executable)} check.py {{out}}'
    )
    command = shlex.join(["sh", "-c", steps])
    # The command names the source of the program, and that is part of the change.
    assert run(tmp_path / "out", "--tests", "none", command=command) == 1, capsys.readouterr()


@pytest.mark.parametrize("name", ["env", "services/chat/.venv"])
def test_an_activated_environment_is_not_mentioned(
    repo: Repo, tmp_path: Path, name: str, capsys: Capture
) -> None:
    ignore(repo, f"/{name}/")
    on_main(repo, {"services/chat/readme.txt": "x"})
    repo.python("")
    (repo.path / ".venv").rename(repo.path / name)
    activate(repo, repo.path / name)
    repo.write(WORSE_PROMPT)
    assert run(tmp_path / "out", command="python check.py {out}") == 1, capsys.readouterr()
    assert shared(capsys.readouterr().out) == []


def test_an_activated_conda_environment_is_not_mentioned(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    """`conda create --prefix ./env`. It has no pyvenv.cfg."""
    ignore(repo, "/env/")
    program(repo.path / "env/conda-meta/history", "")
    program(repo.path / "env/bin/tool", "#!/bin/sh\n")
    first_on_path(repo, repo.path / "env/bin")
    repo.monkeypatch.setenv("CONDA_PREFIX", str(repo.path / "env"))
    repo.write(WORSE_PROMPT)
    assert run(tmp_path / "out") == 1, capsys.readouterr()
    assert shared(capsys.readouterr().out) == []


def test_installed_node_tools_are_not_mentioned(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    """`npm run` puts the folder of the package and those above it on PATH."""
    ignore(repo, "node_modules/")
    on_main(repo, {"web/package.json": "{}\n"})
    folders = [repo.path / "web/node_modules/.bin", repo.path / "node_modules/.bin"]
    for folder in folders:
        program(folder / "tsc", "#!/bin/sh\n")
    first_on_path(repo, *folders)
    repo.write(WORSE_PROMPT)
    assert run(tmp_path / "out") == 1, capsys.readouterr()
    assert shared(capsys.readouterr().out) == []


def test_a_tracked_folder_on_path_is_the_one_of_each_version(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    check = (
        "import subprocess, sys\n"
        "print('system prompt:', open('prompts/system.txt').read())\n"
        "env, server = None, ['lookup']\n"
    )
    program(repo.path / "bin/lookup", LOOKUP)
    on_main(repo, {"check.py": check + ASK})
    repo.write({"bin/lookup": WORSE_LOOKUP})
    first_on_path(repo, repo.path / "bin")
    assert run(tmp_path / "out") == 1, capsys.readouterr()
    assert shared(capsys.readouterr().out) == []


# The user's own folder stays as it is


@pytest.mark.parametrize("named", [True, False])
def test_the_question_to_python_writes_nothing_into_the_environment(
    repo: Repo, tmp_path: Path, named: bool, capsys: Capture
) -> None:
    """The .pth file of an editable install can import a module, and uv does not compile it. If
    the command names no Python, ARCI asks the one on PATH."""
    python = editable(repo, "finder")
    if not named:
        program(repo.path / "eval.sh", "#!/bin/sh\nexec python check.py $1\n")
        repo.commit("Before the branch")
        repo.git("branch", "-f", "main")
        activate(repo, repo.path / ".venv")
    repo.write(WORSE_PROMPT)
    before = repo.state()
    command = f"{python} check.py {{out}}" if named else "./eval.sh {out}"
    assert run(tmp_path / "out", command=command) == 1, capsys.readouterr()
    after = repo.state()
    assert sorted(after.keys() - before.keys()) == []
    assert after == before


def test_a_finder_does_not_keep_the_versions_from_their_own_code(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    """The second run finds the finder compiled, whoever did that, and changes nothing."""
    python = editable(repo, "finder")
    repo.write({"src/shop/core.py": CORE.replace("n not in", "n > 8 and n not in")})
    assert run(tmp_path / "first", command=f"{python} check.py {{out}}") == 1, capsys.readouterr()
    before = repo.state()
    assert run(tmp_path / "second", command=f"{python} check.py {{out}}") == 1
    assert repo.state() == before


# Links given with --copy


def test_a_copied_link_to_a_file_that_is_not_copied(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    """A dead link in both versions, which an agent with a default model does not mind."""
    ignore(repo, ".env.local")
    repo.write({**WORSE_PROMPT, ".env.local": "MODEL=big\n"})
    (repo.path / ".env").symlink_to(".env.local")
    assert run(tmp_path / "out", "--copy", ".env") == 3
    text = "--copy: .env is a link to .env.local, which is in neither version."
    assert text in "".join(capsys.readouterr())
    assert run(tmp_path / "both", "--copy", ".env", "--copy", ".env.local") == 1


def test_a_copied_link_that_leads_out(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    repo.write(WORSE_PROMPT)
    (tmp_path / "answers").mkdir()
    (repo.path / "data").symlink_to(tmp_path / "answers", target_is_directory=True)
    assert run(tmp_path / "out", "--copy", "data") == 1
    line = "ARCI does not copy what lies behind data, a link that leads out of your repository."
    assert line in capsys.readouterr().out
