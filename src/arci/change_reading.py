"""Did each version run its own files? (check-change --against, record 0047)

Two signals are combined. Python writes a compiled file for every module it imports, and ARCI
sends those files to a private folder, where each one names the source it came from. For every
other file the access time shows whether it was opened. All paths are POSIX strings from the top
of the repository.
"""

from __future__ import annotations

import filecmp
import os
import re
import shlex
import stat
from collections.abc import Collection, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path, PurePath, PurePosixPath

from arci.change_versions import (
    TWO_CHECKOUTS,
    drop,
    holds_packages,
    in_packages,
    is_standard_library,
)
from arci.suite_schedule import Arm

_HOUR = 3600 * 10**9
_TEST_FOLDERS = frozenset(
    [
        "test",
        "tests",
        "__tests__",
        "spec",
        "specs",
        "e2e",
        "eval",
        "evals",
        "evaluation",
        "evaluations",
        "benchmark",
        "benchmarks",
    ]
)
_TEST_NAME = re.compile(
    r"(tests?([-_.].+)?|.+[-_.]tests?|.+\.spec|conftest)\.[^.]+|promptfooconfig\..+"
    r"|\.?pytest\.(ini|toml)",
    re.I,
)
# Often part of the agent, so ARCI only mentions them.
_GRADER_NAME = re.compile(
    r"(.+[-_.])?(grad(e|er|ers|ing)|judges?|rubrics?|scor(er|ers|ing)|evals?|evaluat(e|or|ion))"
    r"([-_.].+)?\.[^.]+",
    re.I,
)
_GRADER_FOLDERS = frozenset(["grader", "graders", "judge", "judges", "rubrics", "scorers"])
_PACKAGE_FOLDERS = frozenset(["site-packages", "dist-packages"])
# Tools open these on their own: pytest its configuration, node the nearest package.json. That
# one of them was read says nothing about the code that ran.
_PROJECT_NAME = re.compile(
    r"(pyproject|uv|poetry|pdm|pylock.*)\.toml|setup\.(py|cfg)|(tox|\.?pytest)\.(ini|toml)"
    r"|noxfile\.py|pipfile|requirements.*\.(txt|in)|package\.json|npm-shrinkwrap\.json"
    r"|tsconfig.*\.json|.*\.lock|.*-lock\.(json|yaml)|bun\.lockb|go\.(mod|sum)"
    r"|(readme|license|licence|changelog)(\..*)?|\.git(ignore|attributes|modules|keep)",
    re.I,
)
_PACKAGES_NAME = re.compile(
    r"pyproject\.toml|package\.json|requirements.*\.(txt|in)|pylock.*\.toml|npm-shrinkwrap\.json"
    r"|.*\.lock|.*-lock\.(json|yaml)|bun\.lockb|go\.(mod|sum)",
    re.I,
)
# A file that an evaluation writes and a later step of the command grades or converts.
_RESULTS_NAME = re.compile(
    r"(.*[-_./])?(results?|outputs?|reports?|latest|junit|scores?|grades?|metrics|predictions?"
    r"|answers?|responses?|completions?)([-_./].*)?",
    re.I,
)
SOURCE = re.compile(
    r".+\.(pyi?|ipynb|[cm]?[jt]sx?|vue|svelte|go|rs|java|kts?|rb|php|cs|c|cc|cpp|h|hpp|swift|scala"
    r"|ex|exs|lua|pl|r|jl|sh|bash)",
    re.I,
)
_LARGE = 1 << 26  # bytes. No results file is larger, and to compare such a file takes long.


def looks_like_test(path: str) -> bool:
    *folders, name = path.split("/")
    # Not .github/workflows/test.yml, requirements-test.txt or requirements/test.txt
    other = path.startswith(".github/workflows/") or (
        "requirements" in path and name.endswith((".txt", ".in"))
    )
    return not _TEST_FOLDERS.isdisjoint(folders) or (not other and bool(_TEST_NAME.fullmatch(name)))


def may_grade(path: str) -> bool:
    *folders, name = path.split("/")
    return not _GRADER_FOLDERS.isdisjoint(folders) or bool(_GRADER_NAME.fullmatch(name))


def is_project_file(path: str) -> bool:
    """Whether reading this file shows nothing about the agent."""
    return path.startswith(".github/workflows/") or bool(
        _PROJECT_NAME.fullmatch(path.rpartition("/")[2])
    )


def names_packages(path: str) -> bool:
    return bool(_PACKAGES_NAME.fullmatch(path.rpartition("/")[2]))


def some(names: Collection[str], limit: int = 3) -> str:
    """The first names, and how many more there are."""
    shown = sorted(names)[:limit]
    more = len(names) - len(shown)
    return ", ".join(shown) + (f" and {more} more" if more else "")


def _rewind(path: Path) -> int:
    """Put the access time before the change time, so that the next read moves it. A file system
    with relatime records a read only then."""
    before = path.stat()
    os.utime(path, ns=(before.st_mtime_ns - _HOUR, before.st_mtime_ns))
    return path.stat().st_atime_ns


def _identity(path: Path) -> tuple[int, ...]:
    """Another value for a file that was removed, replaced or written. Not after a chmod."""
    try:
        found = path.lstat()
    except OSError:
        return ()
    return found.st_ino, found.st_size, found.st_mtime_ns


def _differ(first: Path, second: Path) -> bool:
    try:
        return not filecmp.cmp(first, second, shallow=False)
    except OSError:
        return False


def _equal(first: Path, second: Path) -> bool:
    try:
        return filecmp.cmp(first, second, shallow=False)
    except OSError:
        return False


def _single(path: Path) -> bool:
    """Whether no other name leads to this file, perhaps one outside the copy."""
    try:
        return path.lstat().st_nlink == 1
    except OSError:
        return False


def _records_reads(probe: Path) -> bool:
    try:
        probe.unlink(missing_ok=True)  # never write through a link that the command put there
        probe.write_bytes(b"x")
        armed = _rewind(probe)
        quiet = probe.stat().st_atime_ns == armed
        probe.read_bytes()
        return quiet and probe.stat().st_atime_ns != armed
    except OSError:
        return False


@dataclass
class Reading:
    """Watches the launches of both versions, and most of all the first one of each."""

    folder: Path  # private and resolved
    top: Path  # the user's repository
    copies: Mapping[Arm, Path]
    changed: Collection[str]  # differs between the copies and can show that the change ran
    graders: Collection[str]  # differs, looks like a test and was not named by --tests
    files: Collection[str]  # every tracked file of either version
    shared: Collection[str] = ()  # what --copy gave to both versions
    left_out: Collection[str] = ()  # what Git does not track, as Git lists it
    inside: PurePosixPath = field(default_factory=PurePosixPath)  # the folder the user is in
    began: dict[Arm, int] = field(default_factory=dict[Arm, int])  # before its first launch
    _armed: dict[Path, int] = field(default_factory=dict[Path, int])
    _files: dict[Path, tuple[int, ...]] = field(default_factory=dict[Path, tuple[int, ...]])
    _added: set[str] = field(default_factory=set[str])  # changed files that the old one lacks
    _records: bool = False
    _used: dict[Arm, set[str]] = field(default_factory=dict[Arm, set[str]])
    _written: set[str] = field(default_factory=set[str])  # by any launch until now
    _checkouts: dict[Path, bool] = field(default_factory=dict[Path, bool])

    def _compiled(self, arm: Arm) -> Path:
        return self.folder / f"compiled-{arm}"

    def environment(self, arm: Arm, env: Mapping[str, str]) -> dict[str, str]:
        kept = {k: v for k, v in env.items() if k != "PYTHONDONTWRITEBYTECODE"}
        return {**kept, "PYTHONPYCACHEPREFIX": str(self._compiled(arm))}

    def forget(self, arm: Arm) -> None:
        """Drop what Python compiled in the folder of this version. It takes such a file for
        current if the source has the same size and second, also when an agent edited it."""
        path = self.folder
        for part in (self._compiled(arm).name, *self.copies[arm].parent.parts[1:]):
            path /= part
            if path.is_symlink():  # made by the command: what it leads to is not ARCI's
                break
        drop(path)

    def arm(self, arm: Arm) -> None:
        """Call this directly before the first launch of a version."""
        if not self.began:  # later, a launch can have removed one
            old = self.copies["baseline"]
            self._added = {name for name in self.changed if not os.path.lexists(old / name)}
        probe = self.folder / "probe"
        self._armed.clear()
        self._files.clear()
        self._records = _records_reads(probe)
        # By the clock of the file system, and later than everything that the other version wrote.
        self.began[arm] = probe.stat().st_mtime_ns
        if self._records:
            # It stays unread. If it is read, something outside the command reads every file.
            self._armed[probe] = _rewind(probe)
        changed = (*self.changed, *self.graders)
        others = [copy / n for a, copy in self.copies.items() if a != arm for n in changed]
        # The other version already ran, and may have put a link in the place of a file or folder.
        others = [p for p in others if os.path.realpath(p) == str(p) and _single(p)]
        for path in (*_files(self.copies[arm]), *others):
            if path.is_file() and not path.is_symlink():
                self._armed[path] = _rewind(path)
                self._files[path] = _identity(path)

    def watch(self, arm: Arm) -> None:
        """Call this directly before every later launch of a version, for old_results()."""
        self._records = _records_reads(self.folder / "probe")
        self._armed.clear()
        self._files.clear()
        for path in _files(self.copies[arm], packages=False):
            found = path.lstat()
            if stat.S_ISREG(found.st_mode) and found.st_size < _LARGE:
                self._armed[path] = _rewind(path)
                self._files[path] = _identity(path)

    def _opened(self, path: Path) -> bool:
        try:
            return path in self._armed and path.stat().st_atime_ns != self._armed[path]
        except FileNotFoundError:
            return True  # the command itself removed it

    def _imports(self, arm: Arm) -> Iterator[Path]:
        """Every Python source that a launch of this version imported."""
        root = self._compiled(arm)
        for folder, _, names in os.walk(root):
            source = Path(self.folder.anchor, os.path.relpath(folder, root))
            for name in names:
                if name.endswith(".pyc"):
                    yield Path(os.path.realpath(source / (name.split(".", 1)[0] + ".py")))

    def opened(self, arm: Arm, name: str) -> bool:
        """Whether the first launch of this version read its own file of this name, and not one
        that the command wrote in its place, for example with other paths."""
        path = self.copies[arm] / name
        before, now = self._files.get(path), _identity(path)
        if not before or not now:
            return False
        read = self._records and self._opened(path)
        if now == before:
            return read or path in set(self._imports(arm))
        # The command read the same file, and nothing read it after the last time it was written.
        found = path.lstat()
        in_order = self.began[arm] <= found.st_atime_ns < found.st_mtime_ns
        return read and now[0] == before[0] and in_order

    def imported(self, arm: Arm) -> bool:
        """Whether Python left any compiled file, also of its own library."""
        return next(self._imports(arm), None) is not None

    def check(self, arm: Arm, *, first: bool) -> list[str]:
        """Raise ValueError if this version ran the files of another one.

        After its first launch, return the changed files that ARCI did not see it read.
        """
        imports = set(self._imports(arm))
        for source in sorted(imports):
            if found := self._in_checkout(arm, source):
                place, name = found
                if name in self.files:
                    self._foreign(arm, name, source)
                if self._is_untracked_code(arm, place, source):
                    self._refuse_untracked(arm, place, source)
        if not first:
            return []
        copy = self.copies[arm]
        other = next(path for name, path in self.copies.items() if name != arm)
        records = self._records and not self._opened(self.folder / "probe")
        used: set[str] = set()
        unknown: set[str] = set()
        unused: set[str] = set()
        rewritten: set[str] = set()
        for name in (*self.changed, *self.graders):
            if records and self._opened(other / name):
                self._foreign(arm, name, other / name)  # the other version did not run since arm()
            files = self._behind(copy / name)
            # The import log first: a linter opens a file that Python then takes from elsewhere.
            installed = self._installed(arm, name, imports)
            if not files:
                continue  # not in this version
            # A file that the command removed, or wrote again, is no longer the one that ARCI
            # watched, and shows no reading: the command may have read what it wrote. For a test
            # this is still worth a question.
            opened = records and any(
                self._opened(file)
                and (name in self.graders or _identity(file) == self._files[file])
                for file in files
            )
            if opened and not installed and (instead := self._replaced(arm, name, imports)):
                self._foreign(arm, name, instead)
            if installed or opened or not imports.isdisjoint(files):
                used.add(name)
            else:
                (unused if records else unknown).add(name)
                if any(_identity(file) != self._files[file] for file in files):
                    rewritten.add(name)
        # Without access times, the program that a script starts is in no import log either.
        if graders := (used | unknown) & set(self.graders):
            how = "was" if graders <= used else "may have been"
            raise ValueError(
                f"{some(graders)} looks like a test, changed, and {how} read by the command. Name "
                "it with --tests, as a path from the folder you are in, to use the new one for "
                "both versions, or add --tests none if it is part of your change."
            )
        unused.difference_update(self.graders)
        self._used[arm] = used
        self._judge(arm, used, unused, unknown, rewritten - set(self.graders))
        return sorted(unused | unknown)

    def _behind(self, path: Path) -> list[Path]:
        """The file at path, or the files that a link leads to."""
        real = Path(os.path.realpath(path))
        if real in self._armed:
            return [real]
        return [p for p in self._armed if p.is_relative_to(real)] if path.is_symlink() else []

    def _judge(
        self, arm: Arm, used: set[str], unused: set[str], unknown: set[str], rewritten: set[str]
    ) -> None:
        side = "old" if arm == "baseline" else "new"
        if unknown and not used:
            raise ValueError(
                "ARCI cannot see here which files a command reads, so it cannot check that the "
                f"{side} version used its own {some(unknown)}. Set TMPDIR to a folder on a file "
                "system that records access times."
            )
        nothing = (
            f"The first run of the {side} version read none of the changed files "
            f"({some(unused or self.changed)}). Either the command does not use them, or it runs "
            "code from another folder."
        )
        if rewritten:
            nothing = (
                f"ARCI did not see the first run of the {side} version read any of the changed "
                f"files ({some(unused)}). It wrote, moved or deleted {some(rewritten)}, and this "
                "hides whether it read the file before. If it did, let the command work on a copy "
                "of that file. If not, the command does not use the changed files, or it runs code "
                "from another folder."
            )
        added = self._added
        if arm == "baseline":
            # With an added file, the new version still has to show that it is what changed.
            if unused and not used and not added:
                raise ValueError(nothing)
        elif not used and (unused or not self._used.get("baseline")):
            raise ValueError(nothing)
        elif not self._used.get("baseline") and used - added:
            shared = used - added
            raise ValueError(
                f"The new version read {some(shared)}, but the old version read none of the "
                "changed files. Check that the command runs the code in its own folder."
            )

    def _foreign(self, arm: Arm, name: str, path: Path) -> None:
        side = "old" if arm == "baseline" else "new"
        raise ValueError(f"The {side} version used {path} and not its own {name}. {TWO_CHECKOUTS}")

    def _in_checkout(self, arm: Arm, source: Path) -> tuple[Path, str] | None:
        """The checkout that holds a source, and its name there: the user's folder, the other copy
        or another checkout of this project, such as the main one of a worktree."""
        if source.is_relative_to(self.copies[arm].parent):
            return None  # its own, or a worktree that the agent made next to it
        for place in source.parents:
            ours = place == self.top or place in self.copies.values()
            if ours or (self._is_checkout(place) and not self._made(arm, source)):
                return place, source.relative_to(place).as_posix()
        return None

    def _is_untracked_code(self, arm: Arm, place: Path, source: Path) -> bool:
        """Whether a module that Git does not track is code of the project. A package is not, and
        neither is what tools keep in a folder such as .cache."""
        name = source.relative_to(place)
        if self._made(arm, source) or in_packages(source, place):
            return False
        if any(part.startswith(".") for part in name.parts):
            return False
        if not self._is_shared(name):
            return True
        # With --copy, the user has said that both versions use this same file. Not if a tool
        # generates it anew in each version.
        own = self.copies[arm] / name
        return not own.is_file() or _differ(source, own)

    def _is_shared(self, name: PurePath) -> bool:
        return any(name.is_relative_to(entry) for entry in self.shared)

    def _refuse_untracked(self, arm: Arm, place: Path, source: Path) -> None:
        side = "old" if arm == "baseline" else "new"
        text = (
            f"The {side} version imported {source}, which Git does not track, so both versions "
            "would run the same file. "
        )
        name = source.relative_to(place)
        if self._is_shared(name):
            raise ValueError(
                f"{text}Each version has a copy of it from --copy, but Python found yours first. "
                "Put the folder that holds it first on PYTHONPATH inside --command, as a relative "
                "path."
            )
        if place != self.top:
            raise ValueError(text + TWO_CHECKOUTS)
        # The whole folder, if Git tracks nothing in it. One module would leave out the others.
        entry = next((e for e in self.left_out if name.is_relative_to(e)), name.as_posix())
        near, whole = (
            shlex.quote(os.path.relpath(path, str(self.inside)).replace(os.sep, "/"))
            for path in (name.as_posix(), entry)
        )
        raise ValueError(
            f"{text}If it is part of your change, run git add {near}, with -f if Git ignores it. "
            "If a tool generates it, run that tool inside --command. If both versions need it as "
            f"it is, add --copy {whole}."
        )

    def _is_checkout(self, place: Path) -> bool:
        """An agent can work in small repositories that hold a file of the same name, so this one
        has to hold most of the project."""
        if place not in self._checkouts:
            # Every project has a README.md, and many a pyproject.toml.
            own = [name for name in self.files if not is_project_file(name)]
            self._checkouts[place] = (place / ".git").exists() and 2 * sum(
                (place / name).exists() for name in own
            ) > len(own)
        return self._checkouts[place]

    def _made(self, arm: Arm, source: Path) -> bool:
        """Whether this version made the file, for example in a clone of its own folder. What the
        other version left somewhere is not its own."""
        try:
            return source.stat().st_ctime_ns >= self.began[arm]
        except OSError:
            return True  # it is already gone

    def _installed(self, arm: Arm, name: str, imports: Iterable[Path]) -> bool:
        """Whether a file outside the copy was imported in the place of this one, for example from
        an installed package. The same content counts as its own, other content is refused."""
        if not name.endswith(".py"):
            return False
        parts = tuple(name.split("/"))
        for source in imports:
            packaged = not _PACKAGE_FOLDERS.isdisjoint(source.parts)
            if packaged:
                if not source.is_file():
                    continue  # in an environment that the command made and removed
            elif source.is_relative_to(self.copies[arm].parent) or self._made(arm, source):
                continue
            # The same path below a folder that is no package on either side. A single name such
            # as utils.py proves nothing.
            for size in range(2, min(len(parts), len(source.parents)) + 1):
                place = source.parents[size - 1]
                if (
                    source.parts[-size:] != parts[-size:]
                    # site-packages/langgraph/graph/state.py is not graph/state.py
                    or (packaged and place.name not in _PACKAGE_FOLDERS)
                    or "/".join([*parts[:-size], "__init__.py"]) in self.files
                    or (place / "__init__.py").exists()
                    or is_standard_library(place)
                ):
                    continue
                own = self.copies[arm] / name
                if not own.parents[size - 2].is_dir():
                    continue  # this version takes the whole package from elsewhere
                package = "/".join(parts[: len(parts) - size + 1])
                uses_own = any(p.is_relative_to(own.parents[size - 2]) for p in imports)
                if uses_own and not self._mostly(package, source.parents[size - 2]):
                    continue  # the agents package of an SDK next to app/agents
                if not own.is_file() or not filecmp.cmp(source, own, shallow=False):
                    self._foreign(arm, name, source)
                return True
        return False

    def _replaced(self, arm: Arm, name: str, imports: Collection[Path]) -> Path | None:
        """An installed file with other content that ran in the place of this one, although the
        command opened this one, as a linter or a build does. It is a module of one file such as
        site-packages/agent.py, or a prompt in an installed package. _installed() does the rest."""
        own = self.copies[arm] / name
        parts = name.split("/")
        sites = {p for source in imports for p in source.parents if p.name in _PACKAGE_FOLDERS}
        for size in [1] if name.endswith(".py") else range(2, len(parts) + 1):
            first = own.parents[size - 2] if size > 1 else own  # what the program imports
            above = "".join(f"{part}/" for part in parts[:-size])
            package = above + parts[-size]
            if f"{above}__init__.py" in self.files or _any_below(imports, first):
                continue
            # A folder with prompts alone, such as overrides/shop, is an input of the package.
            if size > 1 and not any(
                file.endswith(".py") and file.startswith(f"{package}/") for file in self.files
            ):
                continue
            for site in sites:
                other = site.joinpath(*parts[-size:])
                ran = _any_below(imports, site / first.name)
                if size > 1 and not self._mostly(package, site / first.name):
                    continue  # the agents package of an SDK
                if ran and other.is_file() and _differ(other, own):
                    return other
        return None

    def _mostly(self, package: str, place: Path) -> bool:
        """Whether place holds more than half of the modules of this package."""
        names = [f.removeprefix(package + "/") for f in self.files if f.startswith(package + "/")]
        modules = [name for name in names if name.endswith(".py") and name != "__init__.py"]
        return not modules or 2 * sum((place / n).exists() for n in modules) > len(modules)

    @property
    def records(self) -> bool:
        """Whether the last launch could show what it read."""
        return self._records

    def old_results(
        self, arm: Arm, result: Path, *, first: bool
    ) -> tuple[str | None, bool, str | None]:
        """Look for a file that this launch did not write and handed in as its results, or that
        looks like results and that an earlier launch did write.

        A script without `set -e` does that when its evaluation stops early and an older results
        file is there. The flag says that this is the likely reason for equal results. Later in a
        comparison it is so only if an earlier launch wrote the file. A command can also compare
        its results with a file that it never writes, and one day they are the same.
        """
        if not self._records:
            return None, False, None
        read: set[str] = set()
        written: set[str] = set()
        same: set[str] = set()
        done = result.stat()
        top = self.copies[arm]
        for path, before in self._files.items():
            if not path.is_relative_to(top):
                continue
            name = path.relative_to(top).as_posix()
            now = _identity(path)
            if now != before:
                written.add(name)
                if not now and before[1:] == (done.st_size, done.st_mtime_ns):
                    same.add(name)  # moved, which keeps the size and the time
            elif self._opened(path):
                read.add(name)
                if before[1] == done.st_size and _equal(path, result):
                    same.add(name)
        sure = same if first else same & self._written
        old = {
            name
            for name in read & self._written
            if _RESULTS_NAME.fullmatch(name) and not SOURCE.fullmatch(name)
        }
        self._written |= written
        return min(sure or same, default=None), bool(sure), min(old, default=None)


def _any_below(paths: Iterable[Path], place: Path) -> bool:
    return any(path.is_relative_to(place) for path in paths)


def _files(copy: Path, *, packages: bool = True) -> Iterator[Path]:
    """Every file of a copy, but not Git's own."""
    for folder, folders, names in os.walk(copy):
        if Path(folder) == copy:
            folders[:] = [name for name in folders if name != ".git"]
        if not packages:
            folders[:] = [name for name in folders if not holds_packages(Path(folder, name))]
        yield from (Path(folder, name) for name in names)
