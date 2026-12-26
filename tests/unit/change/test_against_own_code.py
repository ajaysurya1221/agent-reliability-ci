"""Whether each version of check-change --against ran its own code (record 0047)."""

from __future__ import annotations

import argparse
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from arci.change_reading import Reading
from arci.suite_schedule import Arm
from tests.unit.change.against_repo import CHECK, CORE, FILES, GOOD, WORSE, Repo, run

Capture = pytest.CaptureFixture[str]
HARMLESS = "0 \n"  # another file, the same agent


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Repo:
    return Repo(tmp_path / "shop", monkeypatch)


def on_main(repo: Repo, files: dict[str, str]) -> None:
    """Both versions have these files."""
    repo.write(files)
    repo.commit("More of the project")
    repo.git("branch", "-f", "main")


def said(capsys: Capture) -> str:
    shown = capsys.readouterr()
    return shown.out + shown.err


# A changed .py file with a long path

DEEP_CHECK = """\
import argparse
import sys

sys.path.insert(0, {folder!r})
from core import answer

parser = argparse.ArgumentParser()
parser.add_argument("out")
rows = "".join(f"t{{n}},{{'pass' if answer(n) else 'fail'}}\\n" for n in range(1, 21))
with open(parser.parse_args().out, "x", encoding="utf-8") as out:
    out.write("task_id,outcome\\n" + rows)
"""
SYSTEM_PYTHON = Path("/usr/bin/python3")


def deep_repo(repo: Repo, folder: str, core: str, prompt: str) -> None:
    """main has a good agent in folder. The branch has this core.py and this prompt there."""
    code = (
        "from pathlib import Path\n\nWRONG = Path(__file__).with_name('prompt.md').read_text()\n"
        "\n\ndef answer(n):\n    return str(n) not in WRONG.split()\n"
    )
    good = {f"{folder}/core.py": code, f"{folder}/prompt.md": GOOD}
    on_main(repo, {**good, "check.py": DEEP_CHECK.format(folder=folder)})
    repo.write({f"{folder}/core.py": code + core, f"{folder}/prompt.md": prompt})


def modules_of(python: Path) -> Path:
    """The folder of the standard library of a Python."""
    command = [str(python), "-c", "import argparse, os; print(os.path.realpath(argparse.__file__))"]
    done = subprocess.run(command, capture_output=True, check=True, text=True)
    return Path(done.stdout.strip()).parent


@pytest.mark.parametrize(
    ("core", "prompt", "code"),
    [("\n\ndef answer(n):\n    return n > 8\n", GOOD, 1), ("# reworded\n", HARMLESS, 0)],
    ids=["worse", "harmless"],
)
def test_changed_module_deeper_than_the_standard_library(
    repo: Repo, tmp_path: Path, capsys: Capture, core: str, prompt: str, code: int
) -> None:
    """One part more than the standard library has folders above it, on any machine."""
    above = len(Path(argparse.__file__).resolve().parents)
    teams = [f"team{n}" for n in range(max(0, above + 1 - 5))]
    folder = "/".join(["services", *teams, "chat", "src", "acme"])
    deep_repo(repo, folder, core, prompt)
    assert run(tmp_path / "out") == code, said(capsys)
    assert "IndexError" not in said(capsys)


def test_a_changed_module_that_the_command_never_imports(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    """The branch also touches another service. Its path alone is enough for the crash."""
    parts = ["services", *["team"] * len(Path(argparse.__file__).resolve().parents), "x.py"]
    on_main(repo, {"/".join(parts): "X = 1\n", "check.py": "import argparse\n" + CHECK})
    repo.write({"/".join(parts): "X = 2\n", "prompts/system.txt": WORSE})
    assert run(tmp_path / "out") == 1, said(capsys)


def test_with_the_python_of_the_system(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    """Five parts and the Python of the system, in /usr/lib/python3.x."""
    if not SYSTEM_PYTHON.exists() or len(modules_of(SYSTEM_PYTHON).parts) != 4:
        pytest.skip("no system Python in /usr/lib/python3.x")
    deep_repo(repo, "services/chat/src/acme", "\n\ndef answer(n):\n    return n > 8\n", GOOD)
    command = f"{SYSTEM_PYTHON} check.py {{out}}"
    assert run(tmp_path / "out", command=command) == 1, said(capsys)


class Sides:
    """Both copies of a project with one changed module, and a Reading of them."""

    def __init__(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *changed: str) -> None:
        self.home = tmp_path.resolve()
        self.top = self.home / "top"
        folder = self.home / "private"
        self.copies: dict[Arm, Path] = {
            "baseline": folder / "a" / "top",
            "candidate": folder / "b" / "top",
        }
        for root in (self.top, *self.copies.values()):
            for name in (*changed, "same.py"):
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(root.parent.name)
        self.folder = folder
        self.reading = Reading(folder, self.top, self.copies, changed, [], [*changed, "same.py"])

        def made(reading: Reading, arm: Arm, source: Path) -> bool:
            return False

        # Everything outside the copies was there before the first launch.
        monkeypatch.setattr(Reading, "_made", made)

    def imported(self, arm: Arm, source: Path) -> None:
        """Leave the compiled file that Python leaves after an import of source."""
        prefix = Path(self.reading.environment(arm, {})["PYTHONPYCACHEPREFIX"])
        compiled = prefix / source.parent.relative_to(source.anchor) / f"{source.stem}.x-1.pyc"
        compiled.parent.mkdir(parents=True, exist_ok=True)
        compiled.touch()


@pytest.mark.parametrize(
    ("changed", "source"),
    [
        ("services/chat/src/acme/core.py", "/usr/lib/python3.12/argparse.py"),
        ("platform/services/chat/src/acme/core.py", "/usr/lib/python3/dist-packages/six.py"),
        ("src/shop/core.py", "/app/tools.py"),  # code of an image, next to the repository
    ],
)
def test_an_import_from_a_folder_near_the_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, changed: str, source: str
) -> None:
    """The same without a Python in such a place. The changed module is imported as it should be."""
    is_file = Path.is_file

    def there(path: Path) -> bool:
        return str(path) == source or is_file(path)

    monkeypatch.setattr(Path, "is_file", there)
    sides = Sides(tmp_path, monkeypatch, changed)
    sides.reading.arm("baseline")
    sides.imported("baseline", sides.copies["baseline"] / changed)
    sides.imported("baseline", Path(source))
    assert sides.reading.check("baseline", first=True) == []


@pytest.mark.parametrize("same", [True, False])
def test_an_installed_copy_of_a_module_with_a_long_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, same: bool
) -> None:
    """Its path is longer than the one of the installed copy, and the two still belong together."""
    library = tmp_path.resolve() / "lib/site-packages/shop"
    changed = "/".join(["d"] * len(library.parts)) + "/shop/core.py"
    sides = Sides(tmp_path, monkeypatch, changed)
    library.mkdir(parents=True)
    (library / "core.py").write_text("a" if same else "something else")
    sides.reading.arm("baseline")
    sides.imported("baseline", library / "core.py")
    if same:
        assert sides.reading.check("baseline", first=True) == []
    else:
        with pytest.raises(ValueError, match=r"not its own \S+/shop/core\.py"):
            sides.reading.check("baseline", first=True)


def test_a_changed_prompt_with_a_long_path(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    """Only the paths of .py files are compared with the imports."""
    folder = "/".join(["services", *["team"] * len(Path(argparse.__file__).parts), "acme"])
    deep_repo(repo, folder, "", WORSE)
    assert run(tmp_path / "out") == 1, said(capsys)


# An untracked module that Python takes from the user's own folder

BUILD = """\
import sys
from pathlib import Path

wrong = [int(n) for n in Path("prompts/system.txt").read_text().split()]
target = Path(sys.argv[1])
target.parent.mkdir(parents=True, exist_ok=True)
target.write_text(f"WRONG = {wrong}\\n")
"""
# The package reads its prompt itself, and the untracked module only holds a setting.
WITH_SETTING = CORE + "\nfrom {module} import WRONG\n\nassert WRONG is not None\n"
# The package works with what a tool made from the prompt.
WITH_BUILD = "from {module} import WRONG\n\n\ndef answer(n):\n    return n not in WRONG\n"


def activate(repo: Repo, *search: str) -> None:
    """The user's environment in .venv, active, with an editable install of these folders."""
    python = repo.path / repo.python("\n".join(str(repo.path / folder) for folder in search))
    repo.monkeypatch.setenv("VIRTUAL_ENV", str(python.parents[1]))
    repo.monkeypatch.setenv("PATH", f"{python.parent}{os.pathsep}{os.environ['PATH']}")


def library_of(repo: Repo) -> Path:
    return next((repo.path / ".venv").glob("[Ll]ib*/**/site-packages"))


def reason(capsys: Capture) -> str:
    """What was said, without the line that lists every untracked file."""
    lines = said(capsys).splitlines()
    return "\n".join(line for line in lines if not line.startswith("In neither version"))


def offers_every_way_out(text: str, name: str) -> bool:
    return all(word in text for word in (name, "git add", "--copy", "--command"))


NEXT_TO_IT = ("shop_rules", "src/shop_rules.py", "src/shop_rules.py")
FOLDER = ("shop_gen.rules", "src/shop_gen/rules.py", "src/shop_gen")
CHECK_PYTHON = "python check.py {out}"


def build_repo(repo: Repo, module: str, file: str) -> None:
    """A module that a tool makes from the prompt. Git ignores it.

    The branch makes the prompt much worse, and the user has built the module again.
    """
    on_main(
        repo,
        {
            "src/shop/core.py": WITH_BUILD.format(module=module),
            "build.py": BUILD,
            ".gitignore": f".venv/\n/{file}\n",
        },
    )
    activate(repo, "src")
    core = "# Answers one question.\n" + WITH_BUILD.format(module=module)
    repo.write({"prompts/system.txt": WORSE, "src/shop/core.py": core})
    subprocess.run([sys.executable, "build.py", file], cwd=repo.path, check=True)


@pytest.mark.parametrize(("module", "file", "entry"), [NEXT_TO_IT, FOLDER], ids=["file", "folder"])
def test_a_generated_module_of_the_user_hides_a_loss(
    repo: Repo, tmp_path: Path, capsys: Capture, module: str, file: str, entry: str
) -> None:
    """Both versions import the module that was built from the new prompt, so nothing differs.

    test_a_module_that_the_command_generates gives BLOCK for the same branch.
    """
    build_repo(repo, module, file)
    code = run(tmp_path / "out", command=CHECK_PYTHON)
    text = reason(capsys)
    assert code == 3, text
    assert offers_every_way_out(text, entry), text


@pytest.mark.parametrize(("module", "file", "entry"), [NEXT_TO_IT, FOLDER], ids=["file", "folder"])
def test_a_module_that_the_command_generates(
    repo: Repo, tmp_path: Path, capsys: Capture, module: str, file: str, entry: str
) -> None:
    """Each version builds its own. That the user has one of the same name does not matter."""
    build_repo(repo, module, file)
    command = shlex.join(["sh", "-c", f"python build.py {file} && {CHECK_PYTHON}"])
    assert run(tmp_path / "out", command=command) == 1, said(capsys)


def setting_repo(repo: Repo, module: str, file: str) -> str:
    """Both versions need a small module that Git ignores. The branch makes the prompt worse."""
    on_main(
        repo,
        {
            "src/shop/core.py": WITH_SETTING.format(module=module),
            ".gitignore": f".venv/\n/{file}\n",
        },
    )
    activate(repo, "src")
    repo.write({"prompts/system.txt": WORSE, file: "WRONG = []\n"})
    return CHECK_PYTHON


@pytest.mark.parametrize(("module", "file", "entry"), [NEXT_TO_IT, FOLDER], ids=["file", "folder"])
def test_the_advice_for_an_input_works(
    repo: Repo, tmp_path: Path, capsys: Capture, module: str, file: str, entry: str
) -> None:
    command = setting_repo(repo, module, file)
    code = run(tmp_path / "out", command=command)
    text = reason(capsys)
    assert code == 3, text
    assert offers_every_way_out(text, entry), text
    assert run(tmp_path / "copied", "--copy", entry, command=command) == 1, said(capsys)


def test_a_module_in_a_folder_without_init(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    """Python joins the two src/acme, and only the user's own one has rules.py."""
    core = CORE + "\nfrom acme.rules import WRONG\n\nassert WRONG is not None\n"
    check = CHECK.replace("from shop.core", "from acme.core")
    on_main(
        repo,
        {"src/acme/core.py": core, "check.py": check, ".gitignore": ".venv/\nsrc/acme/rules.py\n"},
    )
    activate(repo, "src")
    repo.write({"prompts/system.txt": WORSE, "src/acme/rules.py": "WRONG = []\n"})
    code = run(tmp_path / "out", command=CHECK_PYTHON)
    text = reason(capsys)
    assert code == 3, text
    assert offers_every_way_out(text, "src/acme/rules.py"), text
    copied = ("--copy", "src/acme/rules.py")
    assert run(tmp_path / "copied", *copied, command=CHECK_PYTHON) == 1, said(capsys)


def test_a_new_module_without_git_add(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    """Only the new version imports it. Inside the package, this already ends with exit 3."""
    activate(repo, "src")
    core = "import shop_router\n" + CORE
    repo.write({"src/shop/core.py": core, "src/shop_router.py": "", "prompts/system.txt": WORSE})
    code = run(tmp_path / "out", command=CHECK_PYTHON)
    text = reason(capsys)
    assert code == 3, text
    assert offers_every_way_out(text, "src/shop_router.py"), text
    repo.git("add", "src/shop_router.py")
    assert run(tmp_path / "added", command=CHECK_PYTHON) == 1, said(capsys)


@pytest.mark.parametrize("what", ["generated code", "a clone of a dependency"])
def test_a_copied_folder_that_is_searched_on_its_own(
    repo: Repo, tmp_path: Path, capsys: Capture, what: str
) -> None:
    """The editable install lists src and a second folder, and Git ignores all of that one. ARCI
    knows only src from the tracked files. Who follows the advice and adds --copy for the other
    folder must not end at an error."""
    folder = "gen" if what == "generated code" else "third_party/agentlib"
    core = WITH_SETTING.format(module="agentlib.api")
    ignored = folder.split("/")[0]
    on_main(repo, {"src/shop/core.py": core, ".gitignore": f".venv/\n/{ignored}/\n"})
    activate(repo, "src", folder)
    package = {f"{folder}/agentlib/__init__.py": "", f"{folder}/agentlib/api.py": "WRONG = []\n"}
    repo.write({"prompts/system.txt": WORSE, **package})
    if what != "generated code":
        author = ["-c", "user.name=Test", "-c", "user.email=test@example.invalid"]
        for args in (["init", "-q", "."], ["add", "-A"], [*author, "commit", "-q", "-m", "One"]):
            subprocess.run(["git", *args], cwd=repo.path / folder, check=True)
    assert run(tmp_path / "out", "--copy", ignored, command=CHECK_PYTHON) == 1, said(capsys)


@pytest.mark.parametrize("place", ["site-packages", "from Git"])
def test_packages_in_an_environment_inside_the_repository(
    repo: Repo, tmp_path: Path, capsys: Capture, place: str
) -> None:
    """pip puts `pip install -e git+https://...` into .venv/src and not into site-packages."""
    core = "import helper\nimport vendorlib.api\n" + CORE
    on_main(repo, {"src/shop/core.py": core})
    if place == "site-packages":
        activate(repo, "src")
        library = library_of(repo)
    else:
        activate(repo, "src", ".venv/src/vendorlib")
        library = repo.path / ".venv/src/vendorlib"
    package = library / "vendorlib"
    package.mkdir(parents=True)
    for file in (library / "helper.py", package / "__init__.py", package / "api.py"):
        file.write_text("X = 1\n")
    repo.write({"prompts/system.txt": WORSE})
    assert run(tmp_path / "out", command=CHECK_PYTHON) == 1, said(capsys)


def test_a_whole_python_inside_the_repository(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """pixi and `conda create --prefix` put the standard library there too, without pyvenv.cfg."""
    sides = Sides(tmp_path, monkeypatch, "shop/core.py")
    library = sides.top / ".pixi/envs/default/lib/python3.12"
    (library / "json").mkdir(parents=True)
    names = ("encodings/__init__.py", "argparse.py", "json/__init__.py", "json/decoder.py")
    for name in names:
        (library / name).parent.mkdir(exist_ok=True)
        (library / name).touch()
    (sides.top / ".pixi/envs/default/conda-meta").mkdir()
    sides.reading.arm("baseline")
    sides.imported("baseline", sides.copies["baseline"] / "shop/core.py")
    for name in names[1:]:
        sides.imported("baseline", library / name)
    assert sides.reading.check("baseline", first=True) == []


def test_an_untracked_module_that_nothing_imports(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    activate(repo, "src")
    repo.write({"prompts/system.txt": WORSE, "src/scratch.py": "X = 1\n", "notes.py": "X = 1\n"})
    assert run(tmp_path / "out", command=CHECK_PYTHON) == 1
    listed = [line for line in said(capsys).splitlines() if line.startswith("In neither version")]
    assert len(listed) == 1 and "src/scratch.py" in listed[0] and "notes.py" in listed[0]


GENERATE = """\
import pathlib

wrong = [int(n) for n in pathlib.Path("prompts/system.txt").read_text().split()]
folder = pathlib.Path("gen/client/acme_client")
folder.mkdir(parents=True, exist_ok=True)
(folder / "__init__.py").write_text(f"WRONG = {wrong}\\n")
"""


@pytest.mark.parametrize("given", [[], ["--copy", "gen/client"]], ids=["alone", "with --copy"])
def test_a_generated_package_with_an_install_of_its_own(
    repo: Repo, tmp_path: Path, capsys: Capture, given: list[str]
) -> None:
    """An API client that a tool writes into an ignored folder. Its editable install leads both
    versions to the user's own folder, also after each version has generated its own."""
    core = WITH_BUILD.format(module="acme_client")
    on_main(
        repo,
        {"src/shop/core.py": core, "gen.py": GENERATE, ".gitignore": ".venv/\ngen/\n"},
    )
    activate(repo, "src", "gen/client")
    repo.write({"prompts/system.txt": WORSE})
    subprocess.run([sys.executable, "gen.py"], cwd=repo.path, check=True)
    command = shlex.join(["sh", "-c", f"python gen.py && {CHECK_PYTHON}"])
    assert run(tmp_path / "out", *given, command=command) == 1, said(capsys)


def test_a_copied_module_that_python_takes_from_the_user(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """--copy says that both versions use the same file. Here each one has made its own since."""
    sides = Sides(tmp_path, monkeypatch, "prompt.txt")
    for root in (sides.top, *sides.copies.values()):
        (root / "gen").mkdir()
        (root / "gen/client.py").write_text("the same")
    sides.reading.shared = ["gen"]
    sides.reading.arm("baseline")
    sides.imported("baseline", sides.top / "gen/client.py")
    (sides.copies["baseline"] / "prompt.txt").read_text()
    sides.reading.check("baseline", first=False)
    (sides.copies["baseline"] / "gen/client.py").write_text("generated from the old version")
    with pytest.raises(ValueError, match="but Python found yours first"):
        sides.reading.check("baseline", first=False)


@pytest.mark.parametrize("module", ["os.py", "shell.py"])
def test_a_project_folder_with_the_name_of_a_module_of_python(
    repo: Repo, tmp_path: Path, capsys: Capture, module: str
) -> None:
    """A folder of tools with an os.py is not the standard library."""
    core = WITH_BUILD.format(module="tools.lookup")
    ignored = ".venv/\ntools/lookup.py\n"
    on_main(
        repo,
        {"src/shop/core.py": core, f"tools/{module}": "", "build.py": BUILD, ".gitignore": ignored},
    )
    activate(repo, "src", ".")
    repo.write({"prompts/system.txt": WORSE, "src/shop/core.py": "# Answers.\n" + core})
    subprocess.run([sys.executable, "build.py", "tools/lookup.py"], cwd=repo.path, check=True)
    assert run(tmp_path / "out", command=CHECK_PYTHON) == 3, said(capsys)
    assert "tools/lookup.py" in reason(capsys)


@pytest.mark.parametrize("installed", [True, False], ids=["by pip", "by hand"])
def test_packages_in_an_ignored_folder(
    repo: Repo, tmp_path: Path, capsys: Capture, installed: bool
) -> None:
    """pip install --target vendor leaves a .dist-info folder, and then ARCI knows what it is.
    Without one, the advice has to name the folder: a single module of it does not work."""
    on_main(
        repo,
        {
            "src/shop/core.py": "import llmkit\n" + CORE,
            ".gitignore": FILES[".gitignore"] + "vendor/\n",
        },
    )
    package = {"__init__.py": "from .a import X\n", "a.py": "from .b import X\n", "b.py": "X = 1\n"}
    repo.write({f"vendor/llmkit/{name}": text for name, text in package.items()})
    if installed:
        repo.write({"vendor/llmkit-1.0.dist-info/METADATA": "Name: llmkit\n"})
    repo.write({"prompts/system.txt": WORSE})
    repo.monkeypatch.setenv("PYTHONPATH", str(repo.path / "vendor"))
    code = run(tmp_path / "out")
    text = said(capsys)
    if installed:
        assert code == 1, text
        return
    assert code == 3 and "add --copy vendor." in text, text
    assert run(tmp_path / "copied", "--copy", "vendor") == 1, said(capsys)


@pytest.mark.parametrize("own", [True, False], ids=["own imported", "own not imported"])
def test_an_added_module_that_an_sdk_also_has(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, own: bool
) -> None:
    """app/agents next to the agents package of an SDK. The branch adds prompts.py, and the SDK has
    a module of that name. The old version imports only the one of the SDK, and that is right."""
    changed = ["app/agents/triage.py", "app/agents/prompts.py"]
    sides = Sides(tmp_path, monkeypatch, *changed)
    old = sides.copies["baseline"] / "app/agents"
    (old / "prompts.py").unlink()
    library = sides.home / "lib/site-packages/agents"
    library.mkdir(parents=True)
    for name in ("__init__", "prompts", "run", "tool", "items"):
        (library / f"{name}.py").write_text("of the SDK")
    sides.reading.arm("baseline")
    sides.imported("baseline", library / "prompts.py")
    if own:
        sides.imported("baseline", old / "triage.py")
        assert sides.reading.check("baseline", first=True) == []
    else:
        with pytest.raises(ValueError, match=r"not its own app/agents/prompts\.py"):
            sides.reading.check("baseline", first=True)


# A changed file that the command deletes

# It removes the results of the last run before it starts, as many evaluations do.
CLEAN = """\
import os
from pathlib import Path

Path("results/last.json").unlink(missing_ok=True)
"""
# The prompt of an agent that is deployed somewhere, or else the one in this folder.
DEPLOYED = CORE.replace(
    "PROMPT = Path(__file__).resolve().parents[2]", "import os\nPROMPT = "
).replace(' / "prompts"', 'Path(os.environ.get("AGENT_HOME", ".")) / "prompts"')


def results_repo(repo: Repo) -> None:
    """The branch makes the prompt worse, and the results of the last run are in Git."""
    on_main(
        repo,
        {
            "src/shop/core.py": DEPLOYED,
            "check.py": CLEAN + CHECK,
            "results/last.json": '{"passed": 20}\n',
        },
    )
    repo.write({"prompts/system.txt": WORSE, "results/last.json": '{"passed": 12}\n'})


@pytest.mark.parametrize(
    "again",
    [
        "Path('results').mkdir(exist_ok=True)\nPath('results/last.json').write_text('{}')\n",
        "Path('new').write_text('{}')\nPath('new').replace('results/last.json')\n",
        "import subprocess\nsubprocess.run(['git', 'checkout', '-q', 'results'], check=True)\n",
    ],
    ids=["written again", "replaced", "restored"],
)
def test_a_file_that_the_command_wrote_again_is_no_proof(
    repo: Repo, tmp_path: Path, capsys: Capture, again: str
) -> None:
    results_repo(repo)
    repo.git("stash", "-q")
    on_main(repo, {"check.py": CLEAN + again + CHECK})
    repo.git("stash", "pop", "-q")
    deployed = tmp_path / "deployed/prompts"
    deployed.mkdir(parents=True)
    (deployed / "system.txt").write_text(GOOD)
    repo.monkeypatch.setenv("AGENT_HOME", str(deployed.parent))
    assert run(tmp_path / "out") == 3, said(capsys)


def test_a_module_of_the_main_checkout(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    """The branch is in a worktree. The environment and the untracked module are not."""
    activate(repo, "src")
    core = "import rules\n" + CORE
    on_main(repo, {"src/shop/core.py": core, ".gitignore": FILES[".gitignore"] + "rules.py\n"})
    repo.write({"prompts/system.txt": WORSE})
    repo.commit("Worse")
    repo.write({"src/rules.py": "X = 1\n"})
    repo.git("checkout", "-q", "main")
    repo.git("worktree", "add", "-q", str(tmp_path / "tree"), "feature")
    repo.monkeypatch.chdir(tmp_path / "tree")
    assert run(tmp_path / "out", command=CHECK_PYTHON) == 3
    text = said(capsys)
    assert str(repo.path / "src/rules.py") in text and "with two checkouts" in text


def test_deleted_file_is_no_proof(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    """Both versions ask the deployed agent, so the change is not under test. The only changed file
    that the command touches is one that it deletes.

    test_deleted_file_next_to_a_real_proof gives BLOCK for the same branch.
    """
    results_repo(repo)
    deployed = tmp_path / "deployed"
    (deployed / "prompts").mkdir(parents=True)
    (deployed / "prompts/system.txt").write_text(GOOD)
    repo.monkeypatch.setenv("AGENT_HOME", str(deployed))
    code = run(tmp_path / "out")
    text = said(capsys)
    assert code == 3, text
    assert "prompts/system.txt" in text


def test_deleted_file_in_a_reading(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Refused for one of the two versions at the latest. This holds on every file system: without
    access times, there is no proof either."""
    sides = Sides(tmp_path, monkeypatch, "results/last.json")

    def first_runs() -> None:
        for arm, copy in sides.copies.items():
            sides.reading.arm(arm)
            (copy / "results/last.json").unlink()
            sides.reading.check(arm, first=True)

    with pytest.raises(ValueError, match=re.escape("results/last.json")):
        first_runs()


def test_deleted_file_next_to_a_real_proof(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    """The agent of each version reads its own prompt, which changed and stays."""
    results_repo(repo)
    assert run(tmp_path / "out") == 1, said(capsys)


def test_read_and_kept(repo: Repo, tmp_path: Path, capsys: Capture) -> None:
    repo.write({"prompts/system.txt": WORSE})
    assert run(tmp_path / "out") == 1
    assert "did not see" not in said(capsys)


@pytest.mark.parametrize("what", ["one file", "the whole folder"])
def test_a_module_that_is_imported_and_then_deleted(
    repo: Repo, tmp_path: Path, capsys: Capture, what: str
) -> None:
    """Python left a compiled file for it. That is the only proof here."""
    away = 'os.unlink("src/shop/core.py")' if what == "one file" else 'shutil.rmtree("src")'
    on_main(repo, {"check.py": f"import shutil\n{CHECK}\n{away}\n"})
    repo.write({"src/shop/core.py": CORE.replace("return n not in", "return n > 8 and n not in")})
    assert run(tmp_path / "out") == 1
    assert "did not see" not in said(capsys)


def test_a_changed_test_that_is_read_and_then_deleted(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    """A harness takes the answers out of the way before the agent starts. The branch makes the
    prompt worse and leaves out the tasks that show it, so ARCI has to go on asking for --tests."""
    check = CHECK.replace(
        "rows =",
        'with open("tests/hard.txt", encoding="utf-8") as stream:\n'
        "    hard = stream.read().split()\n"
        'os.unlink("tests/hard.txt")\n'
        "rows =",
    ).replace("if answer(n)", "if answer(n) or str(n) not in hard")
    every = " ".join(map(str, range(1, 21)))
    on_main(repo, {"check.py": check, "tests/hard.txt": every + "\n"})
    repo.write({"prompts/system.txt": WORSE, "tests/hard.txt": "9 10 11\n"})
    code = run(tmp_path / "out")
    text = said(capsys)
    assert code == 3 and "tests/hard.txt" in text and "--tests" in text, text
    # Graded as before, the same prompt is a clear loss.
    repo.write({"tests/hard.txt": every + "\n"})
    assert run(tmp_path / "graded") == 1, said(capsys)
