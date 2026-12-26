"""The path of the results goes into a shell command whole, whatever it contains."""

from __future__ import annotations

import shlex
import shutil
import subprocess
from itertools import product
from pathlib import Path

import pytest

from arci.change_command import fill_out
from arci.cli import main

PLAIN = "/home/me/shop/arci-changes/tmp1/round-001/baseline.csv"
ODD = [
    "agent v2",
    "it's",
    'a "b" c',
    "a$HOME",
    "a`b`",
    "back\\slash",
    "a;b&c",
    "*",
    "José",
    "-n (1)",
]
SCRIPTS = [
    "echo 'x y' > {out}",
    'echo "x y" > "{out}"',
    "echo 'x y' > '{out}'",
    'echo "it\'s" > {out}',
    "echo it\\'s > {out}",
    'P={out}; echo x > "$P"',
    'test -n "a\\"b" && echo x > {out}',
    "mkdir -p {out}.d && echo x > {out}",
    "# don't\necho x > {out}",
    "# don't\necho x > '{out}'",
    "true\n  # don't\n\t# don't\necho x > {out} # {out}\ntrue # done $(date)",
    "echo a#b\\ #c > /dev/null # its\necho x > {out}",
    'cd "$(pwd)" && T="$(date | cat)" && echo x > {out}',
    'A=a.csv; echo "${A%.csv}" ${A%%.*} $((1 + 1)) $# > {out}',
]
# Only a shell can tell what is quoted in these. The path goes in as it is, as before 3.14.0.
UNCLEAR = [
    'mkdir -p "$(dirname "{out}")" && echo x > "{out}"',
    'P="$(case a in a) printf %s "{out}";; esac)"; echo x > "$P"',
    'P="${NONE:-"{out}"}"; echo x > "$P"',
    'P="`printf %s "{out}"`"; echo x > "$P"',
    'P="`printf %s \\"{out}\\"`"; echo x > "$P"',
    'P="$(cat <<E\n{out}\nE\n)"; echo x > "$P"',
    "cat > /dev/null <<!\nit's\n!\necho x > '{out}'",
    'cat > /dev/null <<"THE END"\n5" wide\nTHE END\necho x > "{out}"',
    'N=$((8 << 2)); cat > /dev/null <<E\n5" wide\nE\necho x > "{out}"',
    'N="$(echo ${HOME//(/})"; echo x > "{out}"',
    'N="$(echo ${HOME%% (*} ${HOME%% #*})"; echo x > "{out}"',
    'N="$(echo a case in point)"; echo x > "{out}"',
    'N="${HOME#\'"\'}"; echo x > "{out}"',
    "N=$'it\\'s'; echo x > \"{out}\"",
    "N=$\\\n'it\\'s'; echo x > \"{out}\"",
    'cat <\\\n<E > /dev/null\n5" wide\nE\necho x > "{out}"',
    '[[ a =~ ^([^ #]+) ]] && echo "a //\nb" > /dev/null; echo x > "{out}"',
]


@pytest.mark.parametrize(
    ("folder", "script"),
    [*product(ODD, SCRIPTS), *product(["agent v2", "Jose\u0301"], UNCLEAR)],
)
def test_a_shell_writes_to_the_whole_path(tmp_path: Path, folder: str, script: str) -> None:
    out = tmp_path / folder / "old.csv"
    out.parent.mkdir()
    shell = "bash" if any(part in script for part in ("//", "$'", "$\\\n", "[[")) else "sh"
    if shutil.which(shell) is None:
        pytest.skip(f"needs {shell}")
    done = subprocess.run(fill_out([shell, "-c", script], str(out)), cwd=tmp_path, check=False)
    assert done.returncode == 0
    assert out.read_text()
    assert {item.name for item in tmp_path.iterdir()} == {folder}
    assert {item.name for item in out.parent.iterdir()} <= {"old.csv", "old.csv.d"}


@pytest.mark.parametrize(
    "command",
    [
        "sh -c '{script}'",
        "env A=1 bash -lc '{script}'",
        "/bin/bash -o pipefail -c '{script}'",
        "bash -euo pipefail -c '{script}'",
        "bash -c -e -- '{script}'",
        "bash -ceuo pipefail '{script}'",
        "bash -c -o pipefail '{script}'",
        "bash --rcfile rc -c '{script}'",
        "uv run sh -c '{script}' name {out}",
    ],
)
def test_the_script_is_found(command: str) -> None:
    words = shlex.split(command.replace("{script}", "run {out}"))
    filled = fill_out(words, "/a b/x.csv")
    assert "run '/a b/x.csv'" in filled
    assert all("{out}" not in word for word in filled)
    assert filled[-1] in {"run '/a b/x.csv'", "/a b/x.csv"}


@pytest.mark.parametrize(
    "command",
    [
        "python -m pytest tests/agent --junitxml={out}",
        'python -c \'open("{out}", "w")\'',
        "sh run.sh -c {out}",
        "python agent.py --tool bash -c {out}",
        "python agent.py --tool bash -c 'out={out} round=1'",
        "python agent.py --tool=/bin/bash -c 'out={out} round=1'",
        "python agent.py bash -c out={out}",
        "make test OUT={out}",
    ],
)
def test_other_arguments_get_the_path_as_it_is(command: str) -> None:
    words = shlex.split(command)
    assert fill_out(words, "/a b/x.csv") == [w.replace("{out}", "/a b/x.csv") for w in words]


@pytest.mark.parametrize(
    "script", [*SCRIPTS, "# don't\nrun {out}", "run \\{out}", "cat <<E\n{out}\nE", *UNCLEAR]
)
@pytest.mark.parametrize("path", [PLAIN, PLAIN.replace("me", "José")])
def test_a_plain_path_changes_nothing(script: str, path: str) -> None:
    assert fill_out(["sh", "-c", script], path)[2] == script.replace("{out}", path)


@pytest.mark.parametrize("script", UNCLEAR)
def test_an_unclear_script_gets_the_path_as_it_is(script: str) -> None:
    path = "/a $b/x.csv"
    assert fill_out(["sh", "-c", script], path)[2] == script.replace("{out}", path)
    script = f"run {{out}}\n{script}\nrun {{out}}"
    old = script.replace("{out}", path)
    assert fill_out(["sh", "-c", script], path)[2] == old.replace(path, f"'{path}'", 1)


@pytest.mark.skipif(shutil.which("sh") is None, reason="needs a shell")
@pytest.mark.parametrize("script", ["{print} > {out}", "# don't\n{print} > '{out}'"])
def test_a_comparison_in_a_folder_with_a_space_leaves_the_neighbour_alone(
    script: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "agent v2"
    folder.mkdir()
    (tmp_path / "agent").write_text("my notes")
    monkeypatch.chdir(folder)
    rows = "".join(f"t{number},pass\\n" for number in range(20))
    script = script.replace("{print}", f'printf "task_id,outcome\\n{rows}"')
    command = shlex.join(["sh", "-c", script])
    code = main(["check-change", "--baseline", command, "--candidate", command, "--format", "csv"])
    assert (code, (tmp_path / "agent").read_text()) == (0, "my notes"), capsys.readouterr().out
