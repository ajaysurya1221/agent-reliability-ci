"""Make Python in a copy load the copy's own code (check-change --against, record 0047).

An editable install, an installed package or another checkout can point both versions at the same
files. ARCI asks the user's own Python where it finds each module of the repository, puts the
copy's folders first on PYTHONPATH where the answer is another place, and asks again.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
from collections.abc import Collection, Iterable, Mapping, Sequence
from pathlib import Path, PurePath, PurePosixPath

from arci.change_versions import TWO_CHECKOUTS, Run, holds_packages, one_line

# Runs in the user's Python. It finds modules and imports none of them. The current directory is
# dropped first: `python -m pytest` searches it, `pytest` and other scripts do not.
_PROBE = """\
import sys
if not (getattr(sys.flags, 'safe_path', False) or sys.flags.isolated):
    del sys.path[0]
import importlib.util, json, os, sysconfig
real = os.path.realpath
std = [real(p) + os.sep for p in map(sysconfig.get_path, ('stdlib', 'platstdlib')) if p]
found = {}
for name in json.load(sys.stdin):
    try:
        spec = importlib.util.find_spec(name)
    except Exception:
        spec = None
    if spec is None:
        continue
    where = spec.submodule_search_locations
    if where is None:
        where = [spec.origin] if spec.has_location else []
    rows = []
    for path in map(real, filter(os.path.exists, where)):
        if {'site-packages', 'dist-packages'} & set(path.split(os.sep)):
            rows.append(['installed', path])
        else:
            rows.append(['standard' if path.startswith(tuple(std)) else 'other', path])
    found[name] = rows or [['standard', '']]
print(json.dumps(found))
"""
PYTHON = re.compile(r"(python|pypy)[\d.]*(\.exe)?", re.I)
_FLAG = re.compile(r"-[bBdEiIOPqRsSuvx]+")
_Found = dict[str, list[tuple[str, Path]]]


def _offered(files: Iterable[str]) -> dict[str, list[PurePosixPath]]:
    """Every name that an import could find in a tree, with the folders that hold it.

    A folder with an __init__.py is a package, and what it holds has no top-level name. A folder
    without one can be a namespace package or a folder that is searched.
    """
    code = [PurePosixPath(f) for f in files if f.endswith(".py")]
    packages = {p.parent for p in code if p.name == "__init__.py"}
    names: dict[str, set[PurePosixPath]] = {}
    for path in code:
        for item in (path.with_suffix(""), *path.parents):
            if item.name.isidentifier() and item.name != "__init__" and item.parent not in packages:
                names.setdefault(item.name, set()).add(item.parent)
    return {n: sorted(f, key=lambda p: (-len(p.parts), str(p))) for n, f in names.items()}


def untracked_modules(top: Path, entries: Iterable[str]) -> list[str]:
    """The Python files below these entries, but none of an installed package."""
    found: list[str] = []
    for entry in entries:
        path = top / entry
        if entry.endswith(".py"):
            found.append(entry)
        if path.is_symlink() or holds_packages(path):
            continue
        for folder, folders, names in os.walk(path):
            folders[:] = [
                name
                for name in folders
                if not name.startswith(".") and not holds_packages(Path(folder, name))
            ]
            near = PurePosixPath(Path(folder).relative_to(top).as_posix())
            found += [str(near / name) for name in names if name.endswith(".py")]
    return found


def _ask(
    run: Run, python: Sequence[str], names: Iterable[str], cwd: Path, env: Mapping[str, str]
) -> _Found:
    data = json.dumps(sorted(names)).encode()
    # -B: a .pth file can import a module, and Python would write its compiled file next to it.
    code, out, err = run([*python, "-B", "-c", _PROBE], cwd=cwd, env=env, data=data)
    if code:
        last = one_line(err)[-300:]
        raise ValueError(f"{shlex.join(python)} does not start in a copy of your files: {last}")
    rows = json.loads(out.splitlines()[-1])  # a .pth file can print something first
    return {name: [(kind, Path(path)) for kind, path in found] for name, found in rows.items()}


def with_roots(env: Mapping[str, str], roots: Sequence[str]) -> dict[str, str]:
    """env with roots first on PYTHONPATH. An empty entry there would mean the current folder."""
    if not roots:
        return dict(env)
    old = env.get("PYTHONPATH")
    return {**env, "PYTHONPATH": os.pathsep.join([*roots, *([old] if old else [])])}


class Imports:
    """Where Python has to look first in one copy."""

    def __init__(
        self,
        run: Run,
        *,
        top: Path,
        copy: Path,
        files: Collection[str],
        others: Collection[str],
        changed: Iterable[str],
        untracked: Iterable[str] = (),
    ) -> None:
        """files and others list the two versions, changed the paths that differ. untracked lists
        modules in the user's folder that the command may generate anew in each copy."""
        self.run = run
        self.top = top
        self.copy = copy
        self.tree = _offered(files)
        # Also the names of the other version: if the change renames a package, the user's Python
        # finds only the new name, and that shows where the old one has to be found.
        self.either = {**_offered(untracked), **_offered(others), **self.tree}
        self.files = {*files, *others}
        everything = {*self.files, *untracked}
        self.paths = {str(q) for f in everything for q in (PurePosixPath(f), *_parents(f))}
        self.touched = {
            str(q) for f in changed for q in (PurePosixPath(f).with_suffix(""), *_parents(f))
        }

    def _outside(self, name: str, kind: str, path: Path) -> bool:
        """Whether a found module is this project's code, but not in this copy."""
        if kind == "standard" or path.is_relative_to(self.copy):
            return False
        if kind == "installed":
            return self._installed(name, path)
        for folder in (path, *path.parents):
            if folder == self.top:
                return True
            if (folder / ".git").exists():  # the other copy, a worktree or a second clone
                return path.relative_to(folder).as_posix() in self.paths
        return self._installed(name, path)  # a folder without Git, such as /app in an image

    def _installed(self, name: str, path: Path) -> bool:
        """An installed copy of a package that this change touches, not a namesake of it."""
        for folder in self.tree.get(name, ()):
            root = folder / name
            if str(root) not in self.touched:
                continue
            if path.suffix == ".py":
                return True
            inner = [
                PurePosixPath(f).relative_to(root)
                for f in self.files
                if PurePosixPath(f).is_relative_to(root)
            ]
            own = [f for f in inner if f.suffix == ".py" and str(f) != "__init__.py"]
            same = sum((path / f).exists() for f in own)
            # The agents package of an SDK is not app/agents. A folder without an __init__.py can
            # hold parts of several projects.
            shared = not (path / "__init__.py").exists()
            if not own or 2 * same > len(own) or (same and shared):
                return True
        return False

    def _folder(self, name: str, path: Path) -> PurePosixPath:
        parts = path.with_suffix("").parts if path.suffix == ".py" else path.parts
        for folder in self.either[name]:  # longest first: src/agent before agent
            if parts[-len(folder.parts) - 1 :] == (*folder.parts, name):
                return folder
        if len(self.either[name]) > 1:
            places = ", ".join(map(str, self.either[name]))
            raise ValueError(
                f"Python would load {name} from {path}, and ARCI cannot tell which of its "
                f"folders replaces it: {places}. {TWO_CHECKOUTS}"
            )
        return self.either[name][0]

    def roots(self, python: Sequence[str], cwd: Path, env: Mapping[str, str]) -> list[str]:
        """The folders of this copy that go first on PYTHONPATH.

        ValueError: this Python would still load the project's code from another place.
        """
        found = _ask(self.run, python, self.either, cwd, env)
        roots = list(
            dict.fromkeys(
                str(self.copy / self._folder(name, path))
                for name, places in sorted(found.items())
                for kind, path in places
                if self._outside(name, kind, path)
            )
        )
        if roots:
            found = _ask(self.run, python, self.tree, cwd, with_roots(env, roots))
        for name, places in sorted(found.items()):
            # Several places: Python joins folders without an __init__.py, the first one wins.
            if places and self._outside(name, *places[0]):
                raise ValueError(
                    f"Python would load {name} from {places[0][1]} and not from the version "
                    f"under test. {TWO_CHECKOUTS}"
                )
        return roots

    def elsewhere(self, python: Sequence[str], cwd: Path, env: Mapping[str, str]) -> bool:
        """Whether this Python finds a module of the project outside this copy."""
        found = _ask(self.run, python, self.either, cwd, env)
        return any(
            self._outside(name, *place) for name, places in found.items() for place in places
        )


def _parents(file: str) -> Sequence[PurePosixPath]:
    return PurePosixPath(file).parents


def interpreters(command: Sequence[str], path: str | None, cwd: Path) -> list[tuple[str, ...]]:
    """Every Python that the command names, each with its options."""
    words = list(command)
    for word in command:  # sh -c 'python -m pytest'
        if any(c.isspace() for c in word):
            try:
                words += shlex.split(word)
            except ValueError:
                continue
    found: dict[tuple[str, ...], None] = {}
    for i, word in enumerate(words):
        program = shutil.which(str(cwd / word) if "/" in word else word, path=path)
        if program is None:
            continue
        if PYTHON.fullmatch(PurePath(program).name):
            found[(program, *_options(words[i + 1 :]))] = None
        elif named := _script_python(Path(program)):
            found[named] = None
    return list(found)


def _options(words: Sequence[str]) -> list[str]:
    """The options of Python itself, before its script or -m. -X and -W take a value."""
    found: list[str] = []
    for word in words:
        value = bool(found) and found[-1] in ("-X", "-W")
        if not value and not _FLAG.fullmatch(word) and not re.match("-[XW]", word):
            break
        found.append(word)
    return found


def hides_imports(python: Sequence[str]) -> bool:
    """Whether these options keep compiled files out of the folder where ARCI looks for them:
    -B writes none, and -E and -I ignore the variable that names the folder."""
    return any(
        "pycache_prefix" in word or (_FLAG.fullmatch(word) and {*"BEI"} & {*word})
        for word in python[1:]
    )


def _script_python(script: Path) -> tuple[str, ...] | None:
    """The Python that a script such as pytest starts. None for `env python3`: see fallback."""
    try:
        with script.open("rb") as stream:
            lines = stream.read(2048).decode("utf-8", "replace").splitlines()
    except OSError:
        return None
    if not lines or not lines[0].startswith("#!"):
        return None
    words = lines[0][2:].split()
    # pip and uv write this second line when the path is long or holds a space.
    if words[:1] == ["/bin/sh"] and len(lines) > 1 and lines[1].startswith("'''exec' "):
        try:
            words = [w for w in shlex.split(lines[1][9:]) if w not in ("$0", "$@")]
        except ValueError:
            return None
        if words and "$(" in words[0]:  # uv, relocatable: the Python next to the script
            words = [str(script.resolve().parent / PurePath(words[-1]).name)]
    if words and PYTHON.fullmatch(PurePath(words[0]).name):
        return tuple(words)
    return None


def fallback(path: str | None) -> list[tuple[str, ...]]:
    """For a command that names no Python, such as `npm test`: the ones on PATH."""
    found = (shutil.which(name, path=path) for name in ("python", "python3"))
    return list(dict.fromkeys((program,) for program in found if program))
