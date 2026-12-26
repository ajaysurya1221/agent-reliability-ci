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
from collections.abc import Collection, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path

from arci.change_versions import TWO_CHECKOUTS, drop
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


def _records_reads(probe: Path) -> bool:
    try:
        probe.write_bytes(b"x")
        armed = _rewind(probe)
        quiet = probe.stat().st_atime_ns == armed
        probe.read_bytes()
        return quiet and probe.stat().st_atime_ns != armed
    except OSError:
        return False


@dataclass
class Reading:
    """Watches the first launch of each version."""

    folder: Path  # private and resolved
    top: Path  # the user's repository
    copies: Mapping[Arm, Path]
    changed: Collection[str]  # differs between the copies and can show that the change ran
    graders: Collection[str]  # differs, looks like a test and was not named by --tests
    files: Collection[str]  # every tracked file of either version
    began: dict[Arm, int] = field(default_factory=dict[Arm, int])  # before its first launch
    _armed: dict[Path, int] = field(default_factory=dict[Path, int])
    _records: bool = False
    _used: dict[Arm, set[str]] = field(default_factory=dict[Arm, set[str]])
    _checkouts: dict[Path, bool] = field(default_factory=dict[Path, bool])

    def _compiled(self, arm: Arm) -> Path:
        return self.folder / f"compiled-{arm}"

    def environment(self, arm: Arm, env: Mapping[str, str]) -> dict[str, str]:
        kept = {k: v for k, v in env.items() if k != "PYTHONDONTWRITEBYTECODE"}
        return {**kept, "PYTHONPYCACHEPREFIX": str(self._compiled(arm))}

    def forget(self, arm: Arm) -> None:
        """Drop what Python compiled in the folder of this version. It takes such a file for
        current if the source has the same size and second, also when an agent edited it."""
        folder = self.copies[arm].parent
        drop(self._compiled(arm) / folder.relative_to(folder.anchor))

    def arm(self, arm: Arm) -> None:
        """Call this directly before the first launch of a version."""
        probe = self.folder / "probe"
        self._armed.clear()
        self._records = _records_reads(probe)
        # By the clock of the file system, and later than everything that the other version wrote.
        self.began[arm] = probe.stat().st_mtime_ns
        if self._records:
            # It stays unread. If it is read, something outside the command reads every file.
            self._armed[probe] = _rewind(probe)
        changed = (*self.changed, *self.graders)
        others = [copy / n for a, copy in self.copies.items() if a != arm for n in changed]
        for path in (*_files(self.copies[arm]), *others):
            if path.is_file() and not path.is_symlink():
                self._armed[path] = _rewind(path)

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

    def check(self, arm: Arm, *, first: bool) -> list[str]:
        """Raise ValueError if this version ran the files of another one.

        After its first launch, return the changed files that ARCI did not see it read.
        """
        imports = set(self._imports(arm))
        for source in sorted(imports):
            if name := self._in_checkout(arm, source):
                self._foreign(arm, name, source)
        if not first:
            return []
        copy = self.copies[arm]
        other = next(path for name, path in self.copies.items() if name != arm)
        records = self._records and not self._opened(self.folder / "probe")
        used: set[str] = set()
        unknown: set[str] = set()
        unused: set[str] = set()
        for name in (*self.changed, *self.graders):
            if records and self._opened(other / name):
                self._foreign(arm, name, other / name)  # the other version did not run since arm()
            files = self._behind(copy / name)
            # The import log first: a linter opens a file that Python then takes from elsewhere.
            installed = self._installed(arm, name, imports)
            if not files:
                continue  # not in this version
            opened = records and any(map(self._opened, files))
            if installed or opened or not imports.isdisjoint(files):
                used.add(name)
            else:
                (unused if records else unknown).add(name)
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
        self._judge(arm, used, unused, unknown)
        return sorted(unused | unknown)

    def _behind(self, path: Path) -> list[Path]:
        """The file at path, or the files that a link leads to."""
        real = Path(os.path.realpath(path))
        if real in self._armed:
            return [real]
        return [p for p in self._armed if p.is_relative_to(real)] if path.is_symlink() else []

    def _judge(self, arm: Arm, used: set[str], unused: set[str], unknown: set[str]) -> None:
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
        added = {n for n in self.changed if not os.path.lexists(self.copies["baseline"] / n)}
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

    def _in_checkout(self, arm: Arm, source: Path) -> str | None:
        """The tracked name of a source that lies in the user's folder, in the other copy or in
        another checkout of this project, such as the main one of a worktree."""
        if source.is_relative_to(self.copies[arm].parent):
            return None  # its own, or a worktree that the agent made next to it
        for place in source.parents:
            ours = place == self.top or place in self.copies.values()
            if ours or (self._is_checkout(place) and not self._made(arm, source)):
                name = source.relative_to(place).as_posix()
                return name if name in self.files else None
        return None

    def _is_checkout(self, place: Path) -> bool:
        """An agent can work in small repositories that hold a file of the same name, so this one
        has to hold most of the project."""
        if place not in self._checkouts:
            self._checkouts[place] = (place / ".git").exists() and 2 * sum(
                (place / name).exists() for name in self.files
            ) > len(self.files)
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
            for size in range(2, len(parts) + 1):
                place = source.parents[size - 1]
                if (
                    source.parts[-size:] != parts[-size:]
                    # site-packages/langgraph/graph/state.py is not graph/state.py
                    or (packaged and place.name not in _PACKAGE_FOLDERS)
                    or "/".join([*parts[:-size], "__init__.py"]) in self.files
                    or (place / "__init__.py").exists()
                    or (place / "os.py").exists()  # the standard library
                ):
                    continue
                own = self.copies[arm] / name
                if not own.parents[size - 2].is_dir():
                    continue  # this version takes the whole package from elsewhere
                package = "/".join(parts[: len(parts) - size + 1])
                if own in imports and not self._mostly(package, source.parents[size - 2]):
                    continue  # the agents package of an SDK next to app/agents
                if not own.is_file() or not filecmp.cmp(source, own, shallow=False):
                    self._foreign(arm, name, source)
                return True
        return False

    def _mostly(self, package: str, place: Path) -> bool:
        """Whether place holds more than half of the modules of this package."""
        names = [f.removeprefix(package + "/") for f in self.files if f.startswith(package + "/")]
        modules = [name for name in names if name.endswith(".py") and name != "__init__.py"]
        return not modules or 2 * sum((place / n).exists() for n in modules) > len(modules)

    def handed_in(self, arm: Arm, result: Path) -> str | None:
        """A file that the first launch read, did not write and handed in as its results.

        A script without `set -e` does that when its evaluation stops early and an older results
        file is there.
        """
        if not self._records:
            return None
        size = result.stat().st_size
        for path in self._armed:
            if path.is_relative_to(self.copies[arm]) and path.is_file():
                found = path.stat()
                if (
                    found.st_size == size
                    and found.st_mtime_ns < self.began[arm]
                    and self._opened(path)
                    and filecmp.cmp(path, result, shallow=False)
                ):
                    return path.relative_to(self.copies[arm]).as_posix()
        return None


def _files(copy: Path) -> Iterator[Path]:
    """Every file of a copy, but not Git's own."""
    for folder, folders, names in os.walk(copy):
        if Path(folder) == copy:
            folders[:] = [name for name in folders if name != ".git"]
        yield from (Path(folder, name) for name in names)
