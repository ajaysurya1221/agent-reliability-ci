"""Full paths that lead both versions to one file in the user's own folder (record 0047)."""

from __future__ import annotations

import os
import re
from pathlib import Path, PurePosixPath

import pytest

from arci.change_against import _opens, _texts  # pyright: ignore[reportPrivateUsage]
from arci.change_versions import in_packages
from tests.unit.change.against_repo import CORE, FILES, WORSE, Repo, run

Capture = pytest.CaptureFixture[str]
WORSE_PROMPT = {"prompts/system.txt": WORSE}


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Repo:
    return Repo(tmp_path / "shop", monkeypatch)


@pytest.mark.parametrize("name", ["prompts/system.txt", ".", "~"])
def test_a_full_path_in_a_tracked_file(
    repo: Repo, tmp_path: Path, name: str, capsys: Capture
) -> None:
    """Such as the server in .mcp.json. Another step reads the changed file, as a test does."""
    check = (
        "import json, pathlib\npathlib.Path('prompts/system.txt').read_text()\n"
        "import shop.core as core\ncore.PROMPT = pathlib.Path(json.load(open('app.json'))[0])\n"
        "core.PROMPT = core.PROMPT.expanduser()\n"
        "if core.PROMPT.is_dir(): core.PROMPT /= 'prompts/system.txt'\n"
    )
    check = FILES["check.py"].replace(
        "from shop.core import answer\n", check + "answer = core.answer\n"
    )
    repo.monkeypatch.setenv("HOME", str(repo.path.parent.resolve()))
    prompt = "~/shop/prompts/system.txt" if name == "~" else (repo.path / name).as_posix()
    repo.write({"check.py": check, "app.json": f'["{prompt}"]', "NOTES.md": f"See {repo.path}/x"})
    repo.write({"prompts/os.py": ""})  # does not make this folder a standard library
    repo.commit("A full path")
    repo.git("branch", "-f", "main")
    repo.write(WORSE_PROMPT)
    assert run(tmp_path / "out") == 3
    shown = capsys.readouterr().out
    assert "The full path of your own folder is written in NOTES.md, app.json." in shown
    assert f"The old version read app.json, which names {prompt} in your own folder" in shown
    repo.write({"app.json": f'["{name.replace("~", ".")}"]'})
    assert run(tmp_path / "told", "--tests", "app.json") == 1


@pytest.mark.parametrize("first", ["read", "write"])
def test_a_command_that_writes_the_file_again(
    repo: Repo, tmp_path: Path, first: str, capsys: Capture
) -> None:
    """If it read the full path before, both versions used your file."""
    read = "core.PROMPT = pathlib.Path(json.loads(settings.read_text())[0])\n"
    write = "settings.write_text('[\"prompts/system.txt\"]')\n"
    check = (
        "import json, pathlib, time\npathlib.Path('prompts/system.txt').read_text()\n"
        "import shop.core as core\nsettings = pathlib.Path('app.json')\n"
        + "time.sleep(0.05)\n".join([read, write] if first == "read" else [write, read])
        + "answer = core.answer\n"
    )
    check = FILES["check.py"].replace("from shop.core import answer\n", check)
    repo.write({"check.py": check, "app.json": f'["{repo.path.as_posix()}/prompts/system.txt"]'})
    repo.commit("A full path")
    repo.git("branch", "-f", "main")
    repo.write(WORSE_PROMPT)
    code = run(tmp_path / "out")
    refused = "The old version read app.json, which names" in capsys.readouterr().out
    assert (code, refused) == ((3, True) if first == "read" else (1, False))


@pytest.mark.parametrize("where", ["a tracked file", "a variable", "~", "a longer variable"])
def test_full_paths_to_the_main_checkout(
    repo: Repo, tmp_path: Path, where: str, capsys: Capture
) -> None:
    """In a worktree they still lead there, so both versions would use a third one."""
    prompt = (repo.path / "prompts/system.txt").as_posix()
    check = (
        "import os, pathlib\npathlib.Path('prompts/system.txt').read_text()\n"
        "import shop.core as core\n"
        "name = os.environ.get('PROMPT') or pathlib.Path('app.json').read_text()\n"
        "core.PROMPT = pathlib.Path(name.removeprefix('file=')).expanduser()\n"
        "answer = core.answer\n"
    )
    check = FILES["check.py"].replace("from shop.core import answer\n", check)
    repo.write({"check.py": check, "app.json": prompt})
    repo.commit("A full path")
    repo.git("branch", "-f", "main")
    repo.git("checkout", "-q", "main")
    repo.git("worktree", "add", "-q", str(tmp_path / "tree"), "feature")
    repo.path = tmp_path / "tree"
    repo.monkeypatch.chdir(repo.path)
    repo.write(WORSE_PROMPT)
    repo.monkeypatch.setenv("HOME", str(tmp_path.resolve()))
    if where != "a tracked file":
        value = "~/shop/prompts/system.txt" if where == "~" else prompt
        repo.monkeypatch.setenv("PROMPT", "file=" * where.startswith("a longer") + value)
    code = run(tmp_path / "out")
    shown = capsys.readouterr().out
    if where in ("a variable", "~"):  # it leads to the copy
        assert code == 1, shown
    elif where == "a tracked file":
        assert code == 3 and f"read app.json, which names {prompt} in your own folder" in shown
    else:
        assert code == 3 and f"The variable PROMPT names {prompt} in your own folder" in shown


@pytest.mark.skipif(os.name == "nt", reason="needs links")
def test_a_tracked_link_to_the_main_checkout(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    """A command that writes to it would change a file of the user."""
    repo.git("branch", "-f", "main")
    repo.git("checkout", "-q", "main")
    repo.git("worktree", "add", "-q", str(tmp_path / "tree"), "feature")
    readme, repo.path = repo.path / "README.md", tmp_path / "tree"
    repo.monkeypatch.chdir(repo.path)
    repo.write(WORSE_PROMPT)
    (repo.path / "report.csv").symlink_to(readme)
    repo.git("add", "report.csv")
    assert run(tmp_path / "out") == 3
    assert f"report.csv is a link to {readme} in your own folder" in capsys.readouterr().out


def test_a_changed_file_with_a_full_path(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    """To give both versions this file would hide the change."""
    line = f"HOME = {repo.path.as_posix()!r}\n"
    repo.write({"src/shop/core.py": CORE + line})
    repo.commit("A full path")
    repo.git("branch", "-f", "main")
    repo.write({"src/shop/core.py": CORE.replace("not in", "in") + line})
    assert run(tmp_path / "out") == 3
    shown = capsys.readouterr().out
    assert "That hides any other change in src/shop/core.py. To test such a change: Use" in shown


def test_a_full_path_in_a_docstring(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    docs = f'"""Run it in {repo.path.as_posix()}."""\n'
    repo.write({"check.py": docs + FILES["check.py"]})
    repo.commit("Say how to run it")
    repo.git("branch", "-f", "main")
    repo.write(WORSE_PROMPT)
    assert run(tmp_path / "out") == 1
    assert "own folder is written" not in capsys.readouterr().out


def test_a_recorded_error_leads_nowhere(repo: Repo, tmp_path: Path) -> None:
    """Such as the reply of a tool that a test plays back."""
    prompt = (repo.path / "prompts/system.txt").as_posix()
    check = FILES["check.py"] + "\nopen('reply.json').read()\n"
    repo.write({"check.py": check, "reply.json": f'["{prompt}:3", "File \\"{prompt}\\", line 9"]'})
    repo.commit("A recorded error")
    repo.git("branch", "-f", "main")
    repo.write(WORSE_PROMPT)
    assert run(tmp_path / "out") == 1


def test_a_long_list_of_full_paths(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    """Such as the images of a data set. One look per version is enough for the line."""
    looked: list[Path] = []

    def look(path: Path, top: Path) -> bool:
        looked.append(path)
        return in_packages(path, top)

    repo.monkeypatch.setattr("arci.change_against.in_packages", look)
    repo.write({"images.csv": "".join(f"{repo.path}/images/{n}.png\n" for n in range(50))})
    repo.commit("A list")
    repo.git("branch", "-f", "main")
    repo.write(WORSE_PROMPT)
    assert run(tmp_path / "out", "--plan-only") == 0
    assert "The full path of your own folder is written in images.csv." in capsys.readouterr().out
    assert len([path for path in looked if path.suffix == ".png"]) <= 2


@pytest.mark.parametrize("copied", ["data", "data/tree", "data/tree/.git"])
@pytest.mark.parametrize("relative", [False, True])
def test_a_worktree_in_a_copied_folder(
    repo: Repo, tmp_path: Path, relative: bool, copied: str, capsys: Capture
) -> None:
    """Git in the copy would change the user's repository, if its .git file leads there."""
    repo.write(WORSE_PROMPT)
    repo.git("worktree", "add", "-q", "data/tree", "-b", "side")
    if relative:
        # In the copy it leads nowhere, so Git finds no repository there and changes nothing.
        inner = os.path.relpath(repo.path / ".git/worktrees/tree", repo.path / "data/tree")
        (repo.path / "data/tree/.git").write_text(f"gitdir: {inner}\n")
    code = run(tmp_path / "out", "--copy", copied, "--plan-only")
    refused = "--copy: data/tree is a Git worktree" in capsys.readouterr().out
    assert (code, refused) == ((0, False) if relative else (3, True))


@pytest.mark.skipif(os.name == "nt", reason="needs links")
def test_a_copied_link_to_the_marker_of_a_worktree(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    repo.write(WORSE_PROMPT)
    repo.git("worktree", "add", "-q", "data/tree", "-b", "side")
    (repo.path / "data/tree/.git").rename(repo.path / "data/tree/pointer")
    (repo.path / "data/tree/.git").symlink_to("pointer")
    copied = "--copy", "data/tree/.git", "--copy", "data/tree/pointer"
    assert run(tmp_path / "out", *copied, "--plan-only") == 3
    assert "--copy: data/tree is a Git worktree" in capsys.readouterr().out
    (repo.path / "data/tree/.git").unlink()
    (repo.path / "data/tree/.git").symlink_to(repo.path / ".git", target_is_directory=True)
    assert run(tmp_path / "two", "--copy", "data/tree", "--plan-only") == 3
    assert "--copy: data/tree is a Git worktree" in capsys.readouterr().out


def test_files_next_to_the_results(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    """A runner that continues from the answers it finds there takes those of the other version."""
    more = "\nopen(os.path.join(os.path.dirname(sys.argv[1]), 'answers.json'), 'a').close()\n"
    repo.write({"check.py": FILES["check.py"] + more, **WORSE_PROMPT})
    assert run(tmp_path / "out", "--tests", "check.py") == 1
    assert "The command wrote answers.json next to its results." in capsys.readouterr().out


def test_a_comment_opens_no_file(tmp_path: Path) -> None:
    code = tmp_path / "a.py"
    code.write_text(
        '"""Run it in /shop."""\n# or /shop/a\nx = "\\d /shop/b"\n\n\ndef f():\n    "/shop/c"\n'
        '    return f"/shop/d/{x}", b"/shop/e"\n'
    )
    assert sorted(_texts(code)) == ["/shop/d/{}", "/shop/e", "\\d /shop/b"]
    code.write_bytes(b"  # or /shop/a\nprint '/shop/b#c'  # /shop/d\n")  # no code of this Python
    assert "".join(_texts(code)).split() == ["print", "'/shop/b#c'"]
    code.write_text(
        "print 'Item #1', '/shop/a'  # /shop/b\nx = f\"{r[\"#\"]}\", '/shop/c'\n"
        '\t# \'/shop/d\'\ny = """issue#42 /shop/e\n"""\n'
    )
    found = "".join(_texts(code))
    assert [p for p in "abcde" if f"/shop/{p}" in found] == ["a", "c", "e"]


@pytest.mark.parametrize(
    ("text", "opens"),
    [
        ("/app", False),  # also the page of a website
        ("/app/", False),
        ("/app/*.txt", True),
        ("/app/{}", True),
        ("/app/a.py", True),
        ('File "/app/a.py", line 9', False),
        ("/app/a.py:9", False),
        ("/srv/app", True),
    ],
)
def test_a_path_that_nothing_opens(text: str, opens: bool) -> None:
    found = re.search(r"(?:/srv)?/app(/[a-z.]*)?", text)
    assert found is not None
    top = Path("/srv/app" if "srv" in text else "/app")
    assert _opens(found, top, PurePosixPath((found[1] or "").lstrip("/"))) == opens
