"""Compare the working tree with the commit where its branch left another one (record 0047).

check-change --against REF --command CMD runs one command in fresh copies of both versions. The
caller owns the signal handlers. Everything here that starts a child process, or creates or
removes the copies, holds a cancellation back, so that a signal leaves neither behind.
"""

from __future__ import annotations

import html
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Collection, Iterator, Mapping, Sequence
from contextlib import nullcontext, suppress
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path, PurePosixPath

from arci.change import (
    LaunchCancellation,
    LaunchCancelled,
    confirm_group_stopped,
    leader_exited,
    require_exit_observer,
    signal_group,
)
from arci.change_imports import Imports, fallback, interpreters, with_roots
from arci.change_reading import (
    Reading,
    is_project_file,
    looks_like_test,
    may_grade,
    names_packages,
    some,
)
from arci.change_versions import (
    LOCAL,
    TWO_CHECKOUTS,
    Copy,
    Repository,
    check_link,
    drop,
    mirror,
    original,
    unlock,
)
from arci.outcome_report import escape_terminal
from arci.suite_schedule import Arm

HELPER_SECONDS = 1800
_ARMS: tuple[tuple[Arm, str], ...] = (("baseline", "a"), ("candidate", "b"))
_BUILDS = frozenset({"dist", "build", "out", "target"})
# Left out of both versions without a word: every tool makes its own again.
_CACHES = re.compile(
    r"(.*/)?(__pycache__|\.(pytest|ruff|mypy)_cache|\.hypothesis|\.coverage|\.DS_Store"
    r"|[^/]*\.egg-info|[^/]*\.pyc|arci-changes)(/.*)?"
)
_SETTINGS = re.compile(r"conftest\.py|\.?pytest\.(ini|toml)")
_TEST_SETTINGS = frozenset({"pyproject.toml", "setup.cfg", "tox.ini"})  # among other things
_ABSENT = re.compile(
    r"no such file|not found|(cannot|can't|could not|unable to) (find|open|read)"
    r"|do(es)?( not|n't) exist|missing|ENOENT",
    re.I,
)
_KEPT = frozenset({"HOME", "PWD", "TMPDIR", "TMP", "TEMP", "_"})
_TOOLS = frozenset({"PATH", "VIRTUAL_ENV", "CONDA_PREFIX"})  # both versions use the same ones
# A folder given in one of these holds the code, and not the cases or the grader.
_CODE_OPTIONS = frozenset(
    [
        "--cov",
        "--source",
        "--rootdir",
        "--directory",
        "--project",
        "--prefix",
        "--cwd",
        "PYTHONPATH",
        "pythonpath",
        "NODE_PATH",
    ]
)
_SHELL = frozenset({"&&", "||", "|", ";", ">"})


@dataclass(frozen=True)
class Against:
    """The options as given. tests is None without --tests, and empty for --tests none."""

    ref: str | None
    command: str | None
    tests: tuple[str, ...] | None = None
    copy: tuple[str, ...] = ()


@dataclass(frozen=True)
class Place:
    """Where one version runs. ARCI adds only the variables of a launch to env."""

    cwd: str
    env: Mapping[str, str]


@dataclass(frozen=True)
class Supervisor:
    """Runs git and Python as a launch is run: the whole process group is gone on return."""

    cancellation: LaunchCancellation

    def __call__(
        self, argv: Sequence[str], *, cwd: Path, env: Mapping[str, str], data: bytes = b""
    ) -> tuple[int, bytes, bytes]:
        if signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
            raise ValueError("launch cleanup requires the default SIGCHLD disposition")
        # Files, because nobody drains a pipe while the leader is only observed.
        with (
            tempfile.TemporaryFile() as given,
            tempfile.TemporaryFile() as out,
            tempfile.TemporaryFile() as err,
        ):
            given.write(data)
            given.seek(0)
            self.cancellation.launch_active = True
            try:
                with subprocess.Popen(
                    argv,
                    cwd=cwd,
                    env=dict(env),
                    stdin=given,
                    stdout=out,
                    stderr=err,
                    start_new_session=True,
                ) as child:
                    try:
                        finished = leader_exited(child.pid, HELPER_SECONDS, self.cancellation)
                    except ChildProcessError:
                        raise
                    except BaseException:
                        signal_group(child)
                        raise
                    signal_group(child)
                    code = child.wait()
                    confirm_group_stopped(child.pid)
            finally:
                self.cancellation.launch_active = False
                if self.cancellation.signum:
                    raise LaunchCancelled
            if not finished:
                raise ValueError(f"{argv[0]} did not finish in {HELPER_SECONDS} seconds")
            out.seek(0)
            err.seek(0)
            return code, out.read(), err.read()


def _normal(start: PurePosixPath, path: str) -> str:
    return os.path.normpath(os.path.join(str(start), path)).replace(os.sep, "/")


def _relative(path: str, start: PurePosixPath) -> str:
    """A path from the top of the repository, as the user types it in the start folder."""
    return os.path.relpath(path, str(start)).replace(os.sep, "/")


def _from_top(path: str, start: PurePosixPath, option: str) -> str:
    joined = _normal(start, path)
    if os.path.isabs(path) or joined == ".." or joined.startswith("../"):
        raise ValueError(f"{option} {path}: give a relative path inside this repository.")
    return joined


def _below(file: str, path: str) -> bool:
    return file == path or file.startswith(path + "/")


def _make(near: str) -> str:
    return f"make the folder first: sh -c 'mkdir -p {shlex.quote(near)} && ...'."


def _not_to_copy(top: Path, entry: str, near: str) -> str | None:
    """Why --copy cannot help with an untracked entry. near is its path as the user types it."""
    if entry.rpartition("/")[2] in _BUILDS:
        return (
            f"{near} looks like build output, so both versions would run the same build. Build it "
            "inside --command, for example with sh -c. If the command only writes there, "
            + _make(near)
        )
    if (top / entry / "pyvenv.cfg").is_file():
        return (
            f"{near} is a Python environment, which works only where it was made. Activate it and "
            "write python in --command, also inside sh -c. ARCI then uses it from its place."
        )
    return None


def _pieces(argv: Sequence[str]) -> list[tuple[str, bool]]:
    """Words of a command that can be paths, and whether a folder there holds the code.

    That is so in --cov=src and in PYTHONPATH=src, but not in --cases=cases or CASES=cases.
    """
    found: list[tuple[str, bool]] = []
    last = ""
    for word in argv:
        for piece in re.split(r"[\s'\";&|()]+", word):
            name, equals, value = piece.partition("=")
            code = (name if equals else last) in _CODE_OPTIONS
            found.append((value if equals else name, code))
            last = piece
    return [(piece.split("::")[0], code) for piece, code in found if piece]


def grading_changes(
    changed: Sequence[str], argv: Sequence[str], paths: Collection[str], start: PurePosixPath
) -> dict[str, str]:
    """Changed files that may grade the agent, each with the path to give to --tests.

    paths holds every file and folder of either version.
    """
    # A test that the command leaves out grades nothing.
    left = re.findall(r"--ignore[= ]([^\s'\";&|()]+)", " ".join(argv))
    ignored = [_normal(start, path) for path in left]
    changed = [f for f in changed if not any(_below(f, path) for path in ignored)]
    named: set[str] = set()
    for piece, code in _pieces(argv):
        path = _normal(start, piece)
        if path not in paths or path in (".", str(start), *ignored):
            continue
        folder = any(name.startswith(path + "/") for name in paths)
        if not (code and folder) or looks_like_test(path + "/x"):
            named.add(path)
    found: dict[str, str] = {}
    for file in changed:
        folder, _, name = file.rpartition("/")
        for path in sorted(named, key=len):
            if _below(file, path):
                found[file] = path
                break
            if _SETTINGS.fullmatch(name) and (not folder or path.startswith(folder + "/")):
                found[file] = file  # pytest reads these above the tests that it runs
        # Without a path, pytest and others look for tests in the start folder.
        above = _SETTINGS.fullmatch(name) and (not folder or _below(str(start), folder))
        near = above or str(start) == "." or _below(file, str(start))
        if not named and near and looks_like_test(file):
            parts = PurePosixPath(file).parts
            depths = range(1, len(parts))
            tops = (
                "/".join(parts[:i]) for i in depths if looks_like_test("/".join(parts[:i]) + "/x")
            )
            found[file] = next(tops, file)
    return found


def own_paths(
    text: str, user: Repository, copies: Collection[Path], *, untracked: bool = False
) -> Iterator[tuple[str, str]]:
    """Every path in text that leads to a file of a version in the user's own folder, as it is
    written and from the top of the repository. With untracked, also to any other file there."""
    tops = {str(user.top)}
    # The shell may have come here through a link. Then PWD has the name that the user types.
    typed = Path(os.environ.get("PWD", ""))
    depth = len(user.inside.parts)
    if original(str(typed), user.top) == user.inside and len(typed.parts) > depth:
        tops.add(str(typed.parents[depth - 1] if depth else typed))
    for top in sorted(tops):
        # Not https://example.com/app or ../app if the repository is /app. A pattern such as
        # prompts/*.txt or prompts/{name}.md counts as its folder.
        path_there = r"(?<![a-z0-9_.~}])" + re.escape(top) + r"(?![\w.-])"
        for found in re.finditer(path_there + r"(/[^\s'\":;,|&()*?{}<>\[\]]*)?", text):
            path = original(found[0], user.top)
            if path is not None and (
                untracked or any(os.path.lexists(copy / path) for copy in copies)
            ):
                yield found[0], path.as_posix()


@dataclass
class Copies:
    """Both versions in one private folder, from prepare() until remove()."""

    request: Against
    cancellation: LaunchCancellation
    places: dict[Arm, Place] = field(default_factory=dict[Arm, Place])
    argv: list[str] = field(default_factory=list[str])
    record: dict[str, object] = field(default_factory=dict[str, object])
    say: Callable[[str], None] = print
    _notes: list[str] = field(default_factory=list[str])
    _root: Path | None = None
    _inside: PurePosixPath = field(default_factory=PurePosixPath)
    _copies: dict[Arm, Copy] = field(default_factory=dict[Arm, Copy])
    _shared: list[str] = field(default_factory=list[str])
    _left_out: list[str] = field(default_factory=list[str])
    _named: dict[str, None] = field(default_factory=dict[str, None])  # with the user's own paths
    _reading: Reading | None = None
    _allowed: Fraction | None = None
    _launched: set[Arm] = field(default_factory=set[Arm])
    _unread: set[str] = field(default_factory=set[str])
    _tasks: frozenset[str] = frozenset()

    def command(
        self,
        *,
        baseline: str | None,
        candidate: str | None,
        example: bool,
        same: bool,
        ledger: Path | None,
    ) -> str:
        """Refuse options that contradict --against, and return the command of both versions."""
        request = self.request
        if baseline is not None or candidate is not None:
            raise ValueError(
                "Use --against with --command, or --baseline with --candidate. "
                "They cannot be mixed."
            )
        for name, given in (
            ("--example", example),
            ("--same", same),
            ("--ledger", ledger is not None),
        ):
            if given:
                raise ValueError(f"--against cannot be combined with {name}.")
        if request.ref is None:
            raise ValueError("--command, --tests and --copy need --against.")
        if request.command is None:
            raise ValueError(
                "--against needs --command. Give the test command once, and ARCI runs it on both "
                "versions."
            )
        words = shlex.split(request.command)
        # A quoted sign such as --sep '|' is an ordinary argument.
        if words and (
            words[0] == "cd" or "=" in words[0] or _SHELL & {*words} & {*request.command.split()}
        ):
            raise ValueError(
                "--command starts one program without a shell. For cd, &&, a pipe or VAR=value, "
                "use --command \"sh -c '...'\"."
            )
        if not any("{out}" in word for word in words):
            raise ValueError(
                "--command must contain {out}, the place for the results. "
                "For pytest, add --junitxml={out}."
            )
        return request.command

    def plan(self) -> dict[str, object]:
        """For plan.json. Neither side has a command that could run again in the start folder."""
        tests = self.request.tests
        return {
            "baseline": None,
            "candidate": None,
            "against": {
                "ref": self.request.ref,
                "command": self.request.command,
                "tests": None if tests is None else list(tests),
                "copy": list(self.request.copy),
            },
        }

    def prepare(self, allowed: Fraction | None) -> None:
        """Make both copies. allowed is the registered loss, or None if a floor also decides."""
        require_exit_observer()
        self._allowed = allowed
        run = Supervisor(self.cancellation)
        user = Repository(Path.cwd().resolve(), run, os.environ)
        self._inside = user.inside
        old, lines = user.old_version(self.request.ref or "")
        self._left_out = [name for name in user.left_out() if not _CACHES.fullmatch(name)]
        self._shared = self._to_share(user)
        root = self._create(user.top)
        store = root / "store"
        old_tree, new_tree = user.capture(store, old)
        uncommitted = user.difference(f"{user.head}^{{tree}}", new_tree)
        new = "your files as they are now"
        lines.append(
            f"New version: {new}, with changes in {some(uncommitted)} that are not committed."
            if uncommitted
            else f"New version: commit {user.head[:12]}."
        )
        if old_tree == new_tree:
            raise ValueError(
                "Your files are the same as the old version, so there is nothing to compare. "
                "To test the last commit, use --against HEAD~1. A new file needs git add first."
            )
        argv = shlex.split(self.request.command or "")
        run_tree = self._with_new_tests(user, old_tree, new_tree, argv, lines)
        changed = user.difference(run_tree, new_tree)
        own_tests = self.request.tests == ()
        graders = [] if own_tests else [name for name in changed if looks_like_test(name)]
        evidence = [n for n in changed if n not in graders and not is_project_file(n)]
        packages = [name for name in changed if names_packages(name)]
        if not evidence and packages:
            raise ValueError(
                f"Only {some(changed)} changed. ARCI cannot check here which package versions a "
                f"command used. {TWO_CHECKOUTS}"
            )
        if not evidence:
            raise ValueError(
                f"Only tests, project files or documents changed ({some(changed)}), so "
                "there is nothing to compare."
                + (f" If {some(graders)} is part of the agent, add --tests none." * bool(graders))
            )
        lines.append(f"Changed files: {some(evidence, 10)}.")
        if not own_tests and (named := [name for name in evidence if may_grade(name)]):
            near = some([_relative(name, self._inside) for name in named])
            lines.append(
                f"If {near} grades the agent, each version gets its own grader. Name it with "
                "--tests to use the new one for both."
            )
        if packages:
            lines.append(
                f"{some(packages)} changed. ARCI installs nothing. Unless your command installs "
                "packages in an environment of its own, both versions run with the packages that "
                "you have now. If the old version does not work with them, it fails tasks for that "
                "reason, and this can hide a loss. A plain pip install would change yours."
            )
        settings = [n for n in changed if n.rpartition("/")[2] in _TEST_SETTINGS]
        if settings and not own_tests:
            near = some([_relative(name, self._inside) for name in settings])
            lines.append(
                f"Each version uses its own {near}. If a test setting changed there, such as "
                "reruns, name it with --tests to use the new one for both."
            )
        name = user.top.name or "copy"
        files: dict[Arm, list[str]] = {}
        for arm, folder in _ARMS:
            tree = run_tree if arm == "baseline" else new_tree
            files[arm] = list(user.tree(tree))
            self._copies[arm] = user.copy(tree, root / folder / name, root / f"git-{folder}")
            if not (self._copies[arm].path / self._inside).is_dir():
                raise ValueError(
                    f"One version has no folder named {self._inside}. "
                    "Start from a folder that both versions have."
                )
        shutil.rmtree(store)
        self._share(user.top, root / "shared")
        self._check_shared(user)
        lines += self._left_out_lines(user.top)
        self._reading = Reading(
            root,
            user.top,
            {arm: copy.path for arm, copy in self._copies.items()},
            evidence,
            graders,
            {*files["baseline"], *files["candidate"]},
        )
        self.argv = self._program(user, argv)
        self._check_command(user)
        roots: dict[str, None] = {}
        for arm, copy in self._copies.items():
            other = files["candidate" if arm == "baseline" else "baseline"]
            imports = Imports(
                run,
                top=user.top,
                copy=copy.path,
                files=files[arm],
                others=other,
                changed=[*evidence, *graders],
            )
            env = self._environment(user, copy)
            cwd = copy.path / self._inside
            found = self._roots(imports, cwd, env)
            roots.update(dict.fromkeys(_relative(r, PurePosixPath(copy.path)) for r in found))
            env = self._reading.environment(arm, with_roots(env, found))
            self.places[arm] = Place(str(cwd), env)
        if roots:
            places = ", ".join("top folder" if r == "." else r for r in roots)
            lines.append(f"Python looks first in each version's own {places}.")
            lines.append(
                "A program that your command starts without PYTHONPATH, such as an MCP server, "
                "still runs the code in your own folder."
            )
        lines += self._still_named(user, [*evidence, *graders])
        self._notes = lines
        self.record = {
            "old_commit": old,
            "head_commit": user.head,
            "old_tree": run_tree,
            "new_tree": new_tree,
            "uncommitted_files": len(uncommitted),
        }

    def _to_share(self, user: Repository) -> list[str]:
        """The untracked entries that --copy names. Tracked files already have two versions."""
        found: dict[str, None] = {}
        entries = [name.rstrip("/") for name in user.left_out()]
        for given in self.request.copy:
            path = _from_top(given, self._inside, "--copy")
            if not os.path.lexists(user.top / path):
                raise ValueError(
                    f"--copy: there is no file or folder named {given}. "
                    "Paths start at the folder you are in."
                )
            inner = [e for e in entries if e.startswith(path + "/")]
            if any(path == e or path.startswith(e + "/") for e in entries):
                inner = [path]
            if not inner:
                raise ValueError(
                    f"Git tracks {given}, so each version already has its own. Use --copy only "
                    "for files that Git does not track."
                )
            for entry in inner:
                if reason := _not_to_copy(user.top, entry, _relative(entry, self._inside)):
                    raise ValueError(reason)
                found[entry] = None
        return list(found)

    def _share(self, top: Path, shared: Path) -> None:
        for entry in self._shared:
            self._check_links(top, entry)
            mirror(top / entry, shared / entry)
        for copy in self._copies.values():
            for entry in self._shared:
                target = copy.path / entry
                if target.parent.resolve() != target.parent:  # mirror would write through it
                    raise ValueError(
                        f"--copy: a folder of {_relative(entry, self._inside)} is a link in one "
                        "version."
                    )
                mirror(shared / entry, target)
            copy.prepared = copy.untracked()

    def _check_shared(self, user: Repository) -> None:
        """A path in a copied .env would send both versions to the user's own files."""
        files = [user.top / entry for entry in self._shared]
        files += [env for f in files if f.is_dir() for env in f.rglob("*.env*")]
        for file in files:
            if file.is_file() and file.stat().st_size < 1 << 20:
                text = file.read_text(errors="replace")
                near = _relative(file.relative_to(user.top).as_posix(), self._inside)
                for found, _ in self._own_paths(text, user):
                    raise ValueError(
                        f"{near} names {found} in your own folder, so both versions would use the "
                        "same file. Use a relative path there, or take the line out and set the "
                        "variable in your shell."
                    )
                if any(self._own_paths(text, user, untracked=True)):
                    self._named[near] = None

    def _check_links(self, top: Path, entry: str) -> None:
        if (top / entry).is_symlink():
            check_link(top, entry, os.readlink(top / entry))
            return
        for folder, folders, names in os.walk(top / entry):
            for name in (*folders, *names):
                path = Path(folder, name)
                if path.is_symlink():
                    check_link(top, path.relative_to(top).as_posix(), os.readlink(path))

    def _with_new_tests(
        self, user: Repository, old: str, new: str, argv: Sequence[str], lines: list[str]
    ) -> str:
        """The old version with the tests of the new one, so that both get the same grade."""
        tests = self.request.tests
        paths = frozenset(
            str(p)
            for tree in (old, new)
            for file in user.tree(tree)
            for p in (PurePosixPath(file), *PurePosixPath(file).parents)
        )
        if tests is None and (
            grading := grading_changes(user.difference(old, new), argv, paths, self._inside)
        ):
            wanted = dict.fromkeys(_relative(p, self._inside) for p in grading.values())
            options = " ".join(f"--tests {shlex.quote(p)}" for p in list(wanted)[:3])
            raise ValueError(
                f"{some(grading)} changed, and the command may use it to grade the agent. If it is "
                f"part of your change, add --tests none. If it grades the agent, add {options}, "
                "and both versions use the new one."
                + " If only some of these files grade the agent, name only those."
                * (len(wanted) > 1)
            )
        if not tests:
            return old
        wanted_paths = [_from_top(path, self._inside, "--tests") for path in tests]
        files = {**user.tree(old), **user.tree(new)}  # the change can remove or rename a test
        for given, path in zip(tests, wanted_paths, strict=True):
            if path != "." and not any(_below(f, path) for f in files):
                raise ValueError(
                    f"--tests: Git tracks no file or folder named {given} in either version. "
                    "Paths start at the folder you are in. A new file needs git add first."
                )
        tree = user.with_paths(old, new, wanted_paths)
        if tree == new:
            raise ValueError(
                "Only the tests changed, and both versions use the new tests, so there is "
                "nothing to compare."
            )
        if taken := user.difference(old, tree):
            lines.append(
                f"Both versions use the new {some(taken)}, so this change is not under test."
            )
        if own := grading_changes(user.difference(tree, new), argv, paths, self._inside):
            near = some([_relative(name, self._inside) for name in own])
            lines.append(
                f"The command names {near}, which changed, and each version uses its own. If it "
                "grades the agent, name it with --tests too."
            )
        return tree

    def _left_out_lines(self, top: Path) -> list[str]:
        lines: list[str] = []
        if self._shared:
            shared = [_relative(entry, self._inside) for entry in self._shared]
            lines.append(f"Both versions use a copy of your {some(shared)}.")
        self._left_out = [e for e in self._left_out if e.rstrip("/") not in self._shared]
        shown: list[str] = []
        for entry in self._left_out:
            if (top / entry / "pyvenv.cfg").is_file():
                continue  # ARCI uses it from its place
            near = _relative(entry, self._inside) + "/" * entry.endswith("/")
            part = any(shared.startswith(entry) for shared in self._shared)
            shown.append(f"the rest of {near}" if part else near)
        if shown:
            lines.append(
                f"In neither version, because Git does not track them: {some(shown, 10)}. Use "
                "git add for a file that is part of your change, and --copy PATH for a file that "
                "both versions need."
            )
        return lines

    def _program(self, user: Repository, argv: Sequence[str]) -> list[str]:
        """The command, with a program from the user's virtual environment by its full path."""
        cwd = self._copies["baseline"].path / self._inside
        words = list(argv)
        for i, word in enumerate(words):
            if "/" not in word or os.path.isabs(word) or (cwd / word).exists():
                continue
            program = user.start / word
            if program.is_file() and (program.parent.parent / "pyvenv.cfg").is_file():
                words[i] = program.as_posix()
            elif i == 0:
                raise ValueError(
                    f"The old version has no {word}, so the command cannot run there. If it is "
                    "built from your code, build it inside --command, for example with sh -c. If "
                    "it is an installed tool, such as one in node_modules, add --copy for that "
                    "folder. If your branch added it, name it with --tests."
                )
        return words

    def _own_paths(
        self, text: str, user: Repository, *, untracked: bool = False
    ) -> Iterator[tuple[str, str]]:
        copies = [copy.path for copy in self._copies.values()]
        return own_paths(text, user, copies, untracked=untracked)

    def _check_command(self, user: Repository) -> None:
        for word in self.argv:
            for found, _ in self._own_paths(word, user):
                raise ValueError(
                    f"The command names {found} in your own folder, so both versions would use "
                    "the same file. Use a relative path."
                )

    def _environment(self, user: Repository, copy: Copy) -> dict[str, str]:
        """The user's variables, but a path to a file of either version leads to this copy."""

        def moved(part: str) -> str:
            if not os.path.isabs(part) or part.startswith("//"):  # the end of file:///...
                return part
            path = original(part, user.top)
            if path is None or not any(
                os.path.lexists(either.path / path) for either in self._copies.values()
            ):
                return part
            return str(copy.path / path)

        env = {
            key: value if key in _KEPT else os.pathsep.join(map(moved, value.split(os.pathsep)))
            for key, value in os.environ.items()
            if key not in LOCAL
        }
        env.pop("OLDPWD", None)
        env.pop("UV_PROJECT_ENVIRONMENT", None)  # uv would rewrite this one for each copy
        return {**env, "PWD": str(copy.path / self._inside)}

    def _still_named(self, user: Repository, changed: Sequence[str]) -> list[str]:
        """A variable that is not a plain path or a list of them keeps the user's own paths."""
        names = dict(self._named)
        for key, value in self.places["baseline"].env.items():
            if key in _KEPT:
                continue
            for found, path in self._own_paths(value, user, untracked=True):
                if any(_below(name, path) for name in changed):
                    raise ValueError(
                        f"The variable {key} names {found} in your own folder, so both versions "
                        "would use the same file. Use a relative path."
                    )
                if key not in _TOOLS:
                    names[key] = None
        if not names:
            return []
        return [
            f"Both versions still see your own folder in {some(names)}. This matters only if the "
            "agent reads or writes files through it: both versions then share them."
        ]

    def _roots(self, imports: Imports, cwd: Path, env: Mapping[str, str]) -> list[str]:
        roots: list[str] = []
        path = env.get("PATH")
        named = interpreters(self.argv, path, cwd)
        for python in named or fallback(path):
            # A Python that the command does not name may have nothing to do with it.
            with nullcontext() if named else suppress(ValueError, OSError):
                roots = [*imports.roots(python, cwd, with_roots(env, roots)), *roots]
        return roots

    def start(self, emit: Callable[[str], None]) -> None:
        """Say what is compared, before the first launch."""
        self.say = lambda line: emit(escape_terminal(line))
        for line in self._notes:
            self.say(line)

    def before(self, arm: Arm) -> None:
        """Before every launch: the version as it was registered, without what a launch left."""
        assert self._root is not None and self._reading is not None
        copy = self._copies[arm]
        for path in copy.path.parent.iterdir():  # such as a Git worktree beside the copy
            if path != copy.path:
                drop(path)
        copy.restore()
        # With --copy data/x.json, data/ is prepared and holds nothing else. It goes first, because
        # an agent can put a link in the place of a folder. A --copy file that only the other
        # version tracks is not in prepared.
        for entry in (*copy.prepared, *self._shared):
            mirror(self._root / "shared" / entry, copy.path / entry)
        self._reading.forget(arm)
        if arm not in self._launched:
            self._reading.arm(arm)

    def after(self, arm: Arm, number: int, result: Path, outcomes: Mapping[str, object]) -> None:
        """Check a finished launch. A ValueError becomes its recorded launch failure."""
        assert self._reading is not None
        for copy in self._copies.values():
            if copy.path.resolve() != copy.path:  # now a link, perhaps to the user's own folder
                raise ValueError(f"The command put a link in the place of {copy.path}")
        folder = result.parent
        first = arm not in self._launched
        self._launched.add(arm)
        if first and (name := self._reading.handed_in(arm, result)):
            near = _relative(name, self._inside)
            raise ValueError(
                f"The results are the same as {near}, which the command read and did not write. If "
                f"the evaluation stopped early, read {folder.name}/{arm}.stderr for the first "
                "error. If it only compares itself with that file, leave that step out, or remove "
                f"the file first: sh -c 'rm {shlex.quote(near)} && ...'. The command runs in a "
                "copy, so your file stays."
            )
        if (
            first
            and b"Traceback (most recent call last)" in (folder / f"{arm}.stderr").read_bytes()
        ):
            self.say(
                f"The command went on after a Python error, see {folder.name}/{arm}.stderr. If its "
                "evaluation stopped early, these results can be from an earlier run."
            )
        if not number:
            self._first_run(arm, folder, outcomes)
            self._tasks = frozenset(outcomes)
        elif first and (gone := self._tasks - outcomes.keys()):
            self.say(
                f"The first run of the new version did not report {some(gone)}. If your branch "
                "removed such a test, use --tests PATH, or leave it out of both versions."
            )
        unread = {*self._reading.check(arm, first=first)} - self._unread
        self._unread |= unread
        if unread:
            side = "old" if arm == "baseline" else "new"
            self.say(
                f"ARCI did not see the first run of the {side} version read "
                f"{some(unread, 50)}. A change there may not be tested."
            )

    def _first_run(self, arm: Arm, folder: Path, outcomes: Mapping[str, object]) -> None:
        failed = sorted(task for task, outcome in outcomes.items() if outcome != "pass")
        passed = len(outcomes) - len(failed)
        self.say(
            f"First run of the old version: {passed} of {len(outcomes)} tasks passed."
            + (f" Not passed: {some(failed, 5)}." if failed and passed else "")
        )
        if failed and passed and self.request.tests:
            self.say(
                "A test that only the new version can pass counts as a gain and can hide a loss. "
                "Leave such tests out, for example with --ignore or --deselect."
            )
        if failed and (missing := self.missing(arm, folder)):
            raise ValueError(missing)
        if not passed:
            raise ValueError(
                f"The old version passed none of the {len(outcomes)} tasks, so no task could show "
                "a loss. Read discovery/baseline.stdout, then check for missing files or keys."
            )
        if self._allowed is not None and passed < self._allowed * len(outcomes):
            raise ValueError(
                f"The old version passed {passed} of {len(outcomes)} tasks in its first run. "
                "Losing all of them would still be within the allowed loss, so a PASS would say "
                "nothing. Check for missing files or keys."
            )

    def missing(self, arm: Arm, folder: Path) -> str | None:
        """Look in the output of a launch for a file that is in neither version."""
        assert self._reading is not None
        copy = self._copies[arm].path
        lines: list[str] = []
        modules: set[str] = set()
        for path in sorted(folder.glob(f"{arm}.*")):
            with suppress(OSError):
                text = html.unescape(path.read_bytes()[-(1 << 22) :].decode(errors="replace"))
                lines += filter(_ABSENT.search, text.splitlines())
                modules.update(re.findall(r"No module named '([\w.]+)'", text))
        for entry in self._left_out:
            name = entry.rstrip("/")
            part = any(shared.startswith(entry) for shared in self._shared)
            if os.path.lexists(copy / name) and not part:
                continue  # the launch made it
            near = _relative(name, self._inside)
            module = "." + name.removesuffix(".py").replace("/", ".")
            code = name.endswith(".py") or entry.endswith("/")
            if code and any(module.endswith("." + wanted) for wanted in modules):
                return (
                    f"The command imports {near}, which is in neither version. If it is part of "
                    f"your change, run git add {shlex.quote(near)}. If a tool generates it, add "
                    f"--copy {shlex.quote(near)}."
                )
            # A plain word such as data counts only where it is written as a path.
            names = "|".join(
                re.escape(n) + ("" if re.search(r"[./]", n) else r"(?=[/'\"`:\\])")
                for n in (str(copy / name), f"./{near}", near)
            )
            named = re.compile(rf"(?<![\w./-])(\.\.?/)*({names})(?![\w.-])")
            if any(map(named.search, lines)):
                return _not_to_copy(self._reading.top, name, near) or (
                    f"The command asked for {near}, which is in neither version. If it is an "
                    f"input, add --copy {shlex.quote(near)}. If it is built from your code, build "
                    "it inside --command."
                    + f" If the command only writes there or works without it, {_make(near)}"
                    * entry.endswith("/")
                    + f" Otherwise read {folder.name}/{arm}.stderr for the first error."
                )
        return None

    def explain(self, arm: Arm, number: int, folder: Path, error: str) -> str:
        """Add to the error of a failed launch what is likely behind it with --against."""
        if missing := self.missing(arm, folder):
            return f"{error}. {missing}"
        if arm == "candidate" and "unknown task id" in error:
            return (
                f"{error}. The old version does not have this test. Leave new tests out of both "
                "versions, for example with --ignore or --deselect."
            )
        text = f"{error}."
        if not number:
            text += " This was the first run of the old version."
        if (folder / f"{arm}.stdout").exists():
            text += f" Its output is in {folder.name}/{arm}.stdout and {folder.name}/{arm}.stderr."
        if not number and self.request.tests:
            text += (
                " If a new test needs new code, leave it out for both versions: with --ignore if "
                "it has a file of its own, or with --tests none and --deselect if it is in an old "
                "test file."
            )
        elif not number:
            text += (
                " If the script or the Makefile that starts your tests is new or changed on your "
                "branch, name it with --tests."
            )
        return text

    def remove(self) -> None:
        """Never raises: the verdict stands whatever happens to the copies. Safe to repeat."""
        self.cancellation.launch_active = True
        try:
            if self._root is not None and not _delete(self._root):
                print(f"arci check-change: could not remove {self._root}", file=sys.stderr)
        except Exception as exc:  # a very deep folder, or stderr is closed
            with suppress(Exception):
                print(f"arci check-change: {self._root}: {exc!r}", file=sys.stderr)
        finally:
            self._root = None
            self.cancellation.launch_active = False

    def _create(self, top: Path) -> Path:
        self.cancellation.launch_active = True
        try:
            self._root = Path(tempfile.mkdtemp(prefix="arci-"))  # only for this user
        finally:
            self.cancellation.launch_active = False
            if self.cancellation.signum:
                raise LaunchCancelled
        self._root = self._root.resolve()
        if self._root.is_relative_to(top):
            raise ValueError(
                "The temporary folder is inside the repository. Set TMPDIR to another one."
            )
        return self._root


def _delete(root: Path) -> bool:
    for attempt in range(5):
        shutil.rmtree(root, ignore_errors=True)
        if not os.path.lexists(root):
            return True
        unlock(root)
        time.sleep(0.1 * attempt)
    return False


def with_copies(
    check: Callable[..., int], against: Against, cancellation: LaunchCancellation
) -> Callable[..., int]:
    def run(**options: object) -> int:
        copies = Copies(against, cancellation)
        # A signal can raise once in a campaign, also on the way into the first remove(). The
        # second call then cannot be cut, and does nothing after a complete first one.
        try:
            try:
                return check(**options, copies=copies)
            finally:
                copies.remove()
        finally:
            copies.remove()

    return run
