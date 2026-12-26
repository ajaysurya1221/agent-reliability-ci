"""Compare the working tree with the commit where its branch left another one (record 0047).

check-change --against REF --command CMD runs one command in fresh copies of both versions. The
caller owns the signal handlers. Everything here that starts a child process, or creates or
removes the copies, holds a cancellation back, so that a signal leaves neither behind.
"""

from __future__ import annotations

import ast
import fnmatch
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
import warnings
from collections.abc import Callable, Collection, Iterable, Iterator, Mapping, Sequence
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
from arci.change_imports import (
    PYTHON,
    Imports,
    fallback,
    hides_imports,
    interpreters,
    untracked_modules,
    with_roots,
)
from arci.change_reading import (
    SOURCE,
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
    in_packages,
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
# These hold test settings or the test command, among other things.
_TEST_SETTINGS = frozenset(
    [
        "pyproject.toml",
        "setup.cfg",
        "tox.ini",
        "noxfile.py",
        "package.json",
        "Makefile",
        "makefile",
        "GNUmakefile",
        "justfile",
    ]
)
_MODULE = re.compile(r"-[bBdEiIOPqRsSuvx]+m")
_OPTIONS = 10  # of one kind in a message
_FULL_PATH = (
    "The name of a test holds the full path of its folder. Each version runs in a folder of its "
    "own, so ARCI cannot match such names. Make the name relative, for example with ids= in "
    "pytest.mark.parametrize."
)
_UNSEEN = (
    "ARCI sees an import only by the compiled file that Python writes for it, in a folder that "
    "PYTHONPYCACHEPREFIX names. This command leaves none there, as with python -B, -E or -I, so "
    "ARCI cannot check that each version imported its own code."
)
_NO_TIMES = (
    "ARCI cannot see here which files a command reads, so it does not notice when the results are "
    "from an earlier run. Set TMPDIR to a folder on a file system that records access times."
)
_ABSENT = re.compile(
    r"no such file|not found|(cannot|can't|could not|unable to) (find|open|read)"
    r"|do(es)?( not|n't) exist|missing|ENOENT",
    re.I,
)
_KEPT = frozenset({"HOME", "PWD", "TMPDIR", "TMP", "TEMP", "_"})
_LINE_NUMBER = re.compile(r"\\?['\"]?(, line |:)\d")  # after a path in a recorded error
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
# What follows runs in the folder given with one of these, or can do so. Not --dir, which often
# names the folder of the cases.
_MOVES = frozenset(
    [
        "cd",
        "pushd",
        "-C",
        "--directory",
        "--cwd",
        "--chdir",
        "--prefix",
        "-w",  # npm
        "--workspace",
    ]
)
_ADDS = frozenset(["--with", "--group", "--extra"])  # uv run --with pytest does not run pytest
_HERE = re.compile(r"\$(PWD|\{PWD\}|\(pwd\))/")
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


def _linked_git(file: Path) -> str | None:
    """The folder of another repository that a .git file or link leads to by a full path. A
    relative one leads nowhere from a copy."""
    if file.is_symlink() and os.path.isabs(target := os.readlink(file)):
        return target
    with suppress(OSError):
        if not file.is_file():
            return None
        target = file.read_text(errors="replace").removeprefix("gitdir:").strip()
        if os.path.isabs(target) and os.path.exists(target):
            return target
    return None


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


def _names_all(path: Path, tasks: Iterable[str]) -> bool:
    """Whether a file names every task, as the results of a whole run do."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    names = {task.rpartition("::")[2] for task in tasks}
    return all(re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text) for name in names)


def _pieces(argv: Sequence[str]) -> list[tuple[str, str]]:
    """Words of a command that can be paths, each with the option or variable it belongs to:
    src with --cov in --cov=src and in --cov src, cases with CASES in CASES=cases."""
    found: list[tuple[str, str]] = []
    last = ""
    pytest = False
    words = [(word, " " in word) for word in reversed(argv)]
    while words:
        word, several = words.pop()
        if pytest and last in ("-k", "-m"):  # names of tests or markers
            last = ""
            continue
        if several:
            with suppress(ValueError):  # sh -c 'python -m pytest -m "smoke and fast"'
                words += [(part, False) for part in reversed(shlex.split(word))]
                continue
        program = word.rpartition("/")[2]
        if program in ("pytest", "py.test"):
            pytest = pytest or last not in _ADDS
        elif PYTHON.fullmatch(program) or re.search("[;&|]", word):
            pytest = False
        for piece in re.split(r"[\s'\";&|()<>]+", _HERE.sub("", word)):
            name, equals, value = piece.partition("=")
            value, option = (value, name) if equals else (name, last)
            found.append((value, option))
            if "," in value:
                found += [(part, option) for part in value.split(",")]
            # python -um module, but not the -m of a tool that ARCI does not know
            module = _MODULE.fullmatch(piece) or piece == "--module"  # of uv
            last = "-m" if module and not pytest else piece
    return [(piece.split("::")[0], option) for piece, option in found if piece]


def _run_folders(
    argv: Sequence[str],
    pieces: Collection[tuple[str, str]],
    paths: Collection[str],
    start: PurePosixPath,
) -> tuple[list[str], list[str]]:
    """The folders where a part of the command can run, and those where a test runner without a
    path would look: only the folder that the whole command moves to, if ARCI can tell."""
    found = [str(start)]
    moves = [piece for piece, option in pieces if option in _MOVES]
    for move in moves:
        for place in tuple(found):
            path = _normal(PurePosixPath(place), move)
            if path in paths and path not in found:
                found.append(path)
    text = " ".join(argv)
    first = any(re.match(r"\s*cd\s", word) for word in argv)
    alone = (first and "(" not in text) or not re.search(r"[;&|]", text)
    if len(moves) == 1 and len(found) == 2 and alone:
        return found[1:] if first else found, found[1:]
    return found, found


def _modules(name: str, places: Collection[str], paths: Collection[str]) -> set[str]:
    """What `python -m name` runs: a file, or a folder with a __main__.py."""
    if not all(part.isidentifier() for part in name.split(".")):
        return set()
    tail = name.replace(".", "/")
    found: dict[str, set[str]] = {}
    for end in (f"{tail}.py", f"{tail}/__main__.py"):
        for path in paths:
            if path == end or path.endswith("/" + end):
                root = path[: -len(end)].rstrip("/") or "."
                found.setdefault(root, set()).add(path.removesuffix("/__main__.py"))
    # Python looks in the folder where it runs and on its search path. Without a match there,
    # every folder counts that is no package itself, such as src with an editable install.
    roots = [root for root in found if root in places] or [
        root for root in found if root == "." or f"{root}/__init__.py" not in paths
    ]
    return {path for root in roots for path in found[root]}


def _to_name(file: str, path: str, changed: Collection[str], paths: Collection[str]) -> str:
    """What to give to --tests for a changed file that the command names with path.

    A folder only if it has the name of a test folder, or holds files of a single kind that are no
    code: --tests takes a change out of the comparison, so a folder that also holds the agent, or
    its prompt, would hide its change. Empty for a file in another folder that does not look like a
    test.
    """
    if file == f"{path}/__main__.py":  # python runs it when it gets the folder
        return file
    if file == path or looks_like_test(path + "/x"):
        return path
    if looks_like_test(file):
        parts = PurePosixPath(file).parts
        folders = ("/".join(parts[:i]) for i in range(1, len(parts)))
        return next((folder for folder in folders if looks_like_test(folder + "/x")), file)
    if any(_below(other, path) and looks_like_test(other) for other in changed):
        return ""
    inner = [p for p in paths if _below(p, path)]
    code = any(SOURCE.fullmatch(p) and not looks_like_test(p) for p in inner)
    kinds = {end for p in inner if (end := PurePosixPath(p).suffix)}
    return "" if code or len(kinds) > 1 else path


def grading_changes(
    changed: Sequence[str], argv: Sequence[str], paths: Collection[str], start: PurePosixPath
) -> dict[str, str]:
    """Changed files that may grade the agent, each with the path to give to --tests, or with an
    empty text if only the user can tell whether it does.

    paths holds every file and folder of either version.
    """
    pieces = _pieces(argv)
    places, bare = _run_folders(argv, pieces, paths, start)

    def at(path: str) -> list[str]:
        return [_normal(PurePosixPath(place), path) for place in places]

    # A test that the command leaves out grades nothing.
    ignored = {path for piece, option in pieces if option == "--ignore" for path in at(piece)}
    changed = [f for f in changed if not any(_below(f, path) for path in ignored)]
    named: set[str] = set()
    for piece, option in pieces:
        found_at = at(piece)
        if re.search(r"[*?\[]", piece):
            found_at += [file for pattern in found_at for file in fnmatch.filter(changed, pattern)]
        for path in found_at:
            if path not in paths or path in (".", str(start), *ignored):
                continue
            folder = any(name.startswith(path + "/") for name in paths)
            code = option in _CODE_OPTIONS or option in _MOVES
            if not (code and folder) or looks_like_test(path + "/x"):
                named.add(path)
    search = [
        path
        for piece, option in pieces
        if option.upper() == "PYTHONPATH"
        for part in piece.split(":")
        for path in at(part)
    ]
    # Kept apart from named: the -m of pytest takes a marker, and then no path is given.
    modules = {
        piece.removeprefix("-m"): _modules(piece.removeprefix("-m"), [*places, *search], paths)
        for piece, option in pieces
        if option == "-m" or re.fullmatch(r"-m[a-zA-Z_][\w.]*", piece)
    }
    # python -m evals.run is a path too. A marker of pytest has no dot.
    path_given = named or any("." in name and found_at for name, found_at in modules.items())
    found: dict[str, str] = {}
    for file in changed:
        folder, _, name = file.rpartition("/")
        for path in sorted(named.union(*modules.values()), key=lambda p: (p != file, len(p), p)):
            if _below(file, path):
                found[file] = _to_name(file, path, changed, paths)
                break
            if _SETTINGS.fullmatch(name) and (not folder or path.startswith(folder + "/")):
                found[file] = file  # pytest reads these above the tests that it runs
        # Without a path, pytest and others look for tests in the folder where they start.
        above = _SETTINGS.fullmatch(name) and (
            not folder or any(_below(place, folder) for place in bare)
        )
        near = above or any(place == "." or _below(file, place) for place in bare)
        if not path_given and near and looks_like_test(file) and not found.get(file):
            found[file] = _to_name(file, "", changed, paths)
    return found


def data_where_it_runs(
    changed: Sequence[str], argv: Sequence[str], paths: Collection[str], start: PurePosixPath
) -> list[str]:
    """Changed files that are no code, in a folder that the command moves to. After
    `cd benchmarks` or `make -C benchmarks`, ARCI cannot tell the cases from the agent."""
    places, _ = _run_folders(argv, _pieces(argv), paths, start)
    moved = [place for place in places if place != str(start)]
    return [
        file
        for file in changed
        if not SOURCE.fullmatch(file) and any(_below(file, place) for place in moved)
    ]


def own_tops(user: Repository) -> list[str]:
    """The top of the user's repository, as Git and as the shell name it."""
    tops = {str(user.top)}
    # The shell may have come here through a link. Then PWD has the name that the user types.
    typed = Path(os.environ.get("PWD", ""))
    depth = len(user.inside.parts)
    if original(str(typed), user.top) == user.inside and len(typed.parts) > depth:
        tops.add(str(typed.parents[depth - 1] if depth else typed))
    return sorted(tops)


def _spellings(user: Repository) -> dict[str, str]:
    """How a text can name the user's folder or the main checkout, each with the full path. A
    shell, an editor and an MCP client also take ~ and $HOME for the home folder."""
    main = [str(user.main_checkout)] if user.main_checkout else []
    found = {top: top for top in (*own_tops(user), *main)}
    home = os.environ.get("HOME", "")
    for place in {home, os.path.realpath(home)} if os.path.isabs(home) else ():
        for top in list(found):
            if top.startswith(place.rstrip("/") + "/"):
                inner = top[len(place.rstrip("/")) :]
                found |= {name + inner: top for name in ("~", "$HOME", "${HOME}", "${env:HOME}")}
    return found


def _mentions(
    text: str, user: Repository, copies: Collection[Path]
) -> Iterator[tuple[re.Match[str], Path, PurePosixPath]]:
    """Every path in text that leads to the user's folder or to the main checkout, which of the two
    it is, and where from its top the path leads."""
    for name, top in _spellings(user).items():
        if name not in text:
            continue
        # Not https://example.com/app or ../app if the repository is /app. A pattern such as
        # prompts/*.txt or prompts/{name}.md counts as its folder.
        there = r"(?<![a-z0-9_.~}])" + re.escape(name) + r"(?![\w.-])"
        # In JSON a quote is \" and a new line \n, but the name of a file can hold a \ too.
        for end in (r"\\", ""):
            for found in re.finditer(rf"{there}(/[^\s\0'\":;,|&()*?{{}}<>\[\]{end}]*)?", text):
                inner = found[1] or ""
                if place := user.place(top + inner):
                    exists = (os.path.lexists(p / place[1]) for p in (place[0], *copies))
                    if end or ("\\" in inner and any(exists)):
                        yield found, *place


def _opens(found: re.Match[str], top: Path, path: PurePosixPath) -> bool:
    """Whether a program can open the path that _mentions() found. Not the one in a recorded error
    such as core.py", line 9. In a container the folder can be /app, and so can the page of a
    website, also as /app/. In /app/*.txt it is the folder."""
    text, end = found.string, found.end()
    if _LINE_NUMBER.match(text, end):
        return False
    pattern = found[1] and text.startswith(("*", "?", "[", "{"), end)
    return bool(path.parts or len(top.parts) > 2 or pattern)


def own_paths(
    text: str, user: Repository, copies: Collection[Path], *, untracked: bool = False
) -> Iterator[tuple[str, str]]:
    """Every path in text that leads to a file of a version in the user's own folder, as it is
    written and from the top of the repository. With untracked, also to any other file there."""
    for found, _, path in _mentions(text, user, copies):
        if untracked or any(os.path.lexists(copy / path) for copy in copies):
            yield found[0], path.as_posix()


def _texts(file: Path) -> Iterable[str]:
    """The text of a file. Of Python code only the strings that it uses, because a comment or a
    docstring opens nothing."""
    data = file.read_bytes()
    if file.suffix != ".py":
        return [os.fsdecode(data)]
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            nodes = [*ast.walk(ast.parse(data))]
    except (SyntaxError, ValueError, RecursionError):  # such as code for a newer Python
        # If a quote follows later in the line, the # can be in a string with a real path.
        return [os.fsdecode(re.sub(rb"(?m)^[ \t]*#.*|[ \t]#[^'\"\n]*$", b"", data))]
    unused = {id(node.value) for node in nodes if isinstance(node, ast.Expr)}
    found: list[str] = []
    for node in nodes:
        if isinstance(node, ast.JoinedStr):  # f"/app/{name}" is /app/{}
            parts = [part.value if isinstance(part, ast.Constant) else "{}" for part in node.values]
            found.append("".join(map(str, parts)))
            unused.update(map(id, node.values))
        elif (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str | bytes)
            and id(node) not in unused
        ):
            found.append(os.fsdecode(node.value))
    return found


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
    _outside: list[str] = field(default_factory=list[str])  # links in _shared that lead out
    # Tracked files with a full path to something that changed, and that path
    _leads: dict[tuple[Arm, str], str] = field(default_factory=dict[tuple[Arm, str], str])
    _named: dict[str, None] = field(default_factory=dict[str, None])  # with the user's own paths
    _reading: Reading | None = None
    _allowed: Fraction | None = None
    _launched: set[Arm] = field(default_factory=set[Arm])
    _unread: set[str] = field(default_factory=set[str])
    _tasks: frozenset[str] = frozenset()
    _passed: set[str] = field(default_factory=set[str])  # in any launch of the old version
    _said: set[str] = field(default_factory=set[str])  # what is said only once
    _python: bool = False  # the command names a Python, whose imports ARCI expects to see
    _only_old: set[str] = field(default_factory=set[str])  # files that the branch stopped tracking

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
        left_out = user.left_out()
        self._left_out = [name for name in left_out if not _CACHES.fullmatch(name)]
        self._shared = self._to_share(user)
        root = self._create(user.top)
        store = root / "store"
        old_tree, new_tree = user.capture(store, old)
        uncommitted = user.difference(f"{user.head}^{{tree}}", new_tree)
        new = "your tracked files as they are now"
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
        lines.append(
            "Each version runs in a temporary folder, without the Git history and without the "
            "files beside your repository."
        )
        if not own_tests and (named := [name for name in evidence if may_grade(name)]):
            near = some([_relative(name, self._inside) for name in named])
            lines.append(
                f"If {near} grades the agent, each version gets its own grader. Name it with "
                "--tests to use the new one for both."
            )
        if not own_tests and (
            data := data_where_it_runs(
                [name for name in evidence if not may_grade(name)],
                argv,
                self._all_paths(user, run_tree, new_tree),
                self._inside,
            )
        ):
            near = some([_relative(name, self._inside) for name in data])
            lines.append(
                f"The command runs in the folder of {near}, and each version uses its own. If it "
                "grades the agent or holds its tasks, name it with --tests to use the new one for "
                "both."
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
                f"Each version uses its own {near}. If a test setting or the test command changed "
                "there, such as reruns, name it with --tests to use the new one for both."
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
        lines += self._left_out_lines(user.top, {*files["baseline"]} - {*files["candidate"]})
        self._reading = Reading(
            root,
            user.top,
            {arm: copy.path for arm, copy in self._copies.items()},
            evidence,
            graders,
            {*files["baseline"], *files["candidate"]},
            self._shared,
            [entry.rstrip("/") for entry in left_out],
            user.inside,
        )
        self.argv = self._program(user, argv)
        self._check_command(user)
        roots: dict[str, None] = {}
        aside = False  # a Python without PYTHONPATH takes the code from another place
        loose = untracked_modules(user.top, left_out)
        for arm, copy in self._copies.items():
            other = files["candidate" if arm == "baseline" else "baseline"]
            imports = Imports(
                run,
                top=user.top,
                copy=copy.path,
                files=files[arm],
                others=other,
                changed=[*evidence, *graders],
                untracked=loose,
            )
            env = self._environment(user, copy)
            cwd = copy.path / self._inside
            found = self._roots(imports, cwd, env)
            aside = aside or bool(found) or self._elsewhere(imports, cwd, env)
            roots.update(dict.fromkeys(_relative(r, PurePosixPath(copy.path)) for r in found))
            env = self._reading.environment(arm, with_roots(env, found))
            self.places[arm] = Place(str(cwd), env)
        if roots:
            places = ", ".join("top folder" if r == "." else r for r in roots)
            lines.append(f"Python looks first in each version's own {places}.")
        if aside:
            lines.append(
                "A program that your command starts without PYTHONPATH, such as an MCP server, "
                "still runs the code in your own folder."
            )
        lines += self._still_named(user, [*evidence, *graders])
        lines += self._full_paths(user, [*evidence, *graders])
        lines += self._unseen_imports()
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
                mirror(shared / entry, target, copy.seen)
            copy.prepared = copy.untracked()
        for entry in self._shared:
            link = top / entry
            if link.exists() and not any((c.path / entry).exists() for c in self._copies.values()):
                raise ValueError(
                    f"--copy: {_relative(entry, self._inside)} is a link to {os.readlink(link)}, "
                    "which is in neither version. Add --copy for that one too."
                )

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
        named = top / entry
        whole = named.is_dir() and not named.is_symlink()
        for folder, folders, names in (
            os.walk(named) if whole else [(str(named.parent), list[str](), [named.name])]
        ):
            for name in (*folders, *names):
                path = Path(folder, name)
                if name == ".git" and (git := _linked_git(path)):
                    near = _relative(path.parent.relative_to(top).as_posix(), self._inside)
                    raise ValueError(
                        f"--copy: {near} is a Git worktree or submodule that belongs to {git}. "
                        "Git commands in a copy of it would change that repository, so leave this "
                        "folder out."
                    )
                if path.is_symlink():
                    self._check_link(top, path.relative_to(top).as_posix())

    def _check_link(self, top: Path, path: str) -> None:
        target = os.readlink(top / path)
        check_link(top, path, target)
        if os.path.isabs(target):
            self._outside.append(_relative(path, self._inside))

    @staticmethod
    def _all_paths(user: Repository, *trees: str) -> frozenset[str]:
        """Every file and folder of these trees."""
        return frozenset(
            str(p)
            for tree in trees
            for file in user.tree(tree)
            for p in (PurePosixPath(file), *PurePosixPath(file).parents)
        )

    def _with_new_tests(
        self, user: Repository, old: str, new: str, argv: Sequence[str], lines: list[str]
    ) -> str:
        """The old version with the tests of the new one, so that both get the same grade."""
        tests = self.request.tests
        paths = self._all_paths(user, old, new)
        if tests is None and (
            grading := grading_changes(user.difference(old, new), argv, paths, self._inside)
        ):
            wanted = dict.fromkeys(_relative(p, self._inside) for p in grading.values() if p)
            options = " ".join(f"--tests {shlex.quote(p)}" for p in list(wanted)[:_OPTIONS])
            if len(wanted) > _OPTIONS:
                options += f" and the same for the {len(wanted) - _OPTIONS} others"
            unsure = [_relative(name, self._inside) for name, path in grading.items() if not path]
            only = " If only some of these files grade the agent, name only those."
            if not wanted:
                raise ValueError(
                    f"{some(unsure)} changed, in a folder that the command names. If it is part "
                    "of your change, add --tests none. If it grades the agent, name that file with "
                    "--tests, and both versions use the new one." + only * (len(unsure) > 1)
                )
            sure = [_relative(name, self._inside) for name, path in grading.items() if path]
            raise ValueError(
                f"{some(sure)} changed, and the command may use it to grade the agent. If it is "
                f"part of your change, add --tests none. If it grades the agent, add {options}, "
                "and both versions use the new one."
                + only
                * (len(sure) > 1)
                + f" {some(unsure)} changed too. If your tests read it, name it as well. If it is "
                "part of the agent, leave it out." * bool(unsure)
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

    def _left_out_lines(self, top: Path, old: Collection[str]) -> list[str]:
        """old lists the files that only the old version has."""
        lines: list[str] = []
        if self._shared:
            shared = [_relative(entry, self._inside) for entry in self._shared]
            lines.append(f"Both versions use a copy of your {some(shared)}.")
        if self._outside:
            lines.append(
                f"ARCI does not copy what lies behind {some(self._outside)}, a link that leads out "
                "of your repository. Both versions and every launch share it."
            )
        self._left_out = [e for e in self._left_out if e.rstrip("/") not in self._shared]
        shown: list[str] = []
        for entry in self._left_out:
            name = entry.rstrip("/")
            self._only_old |= {f for f in old if _below(f, name) and os.path.lexists(top / f)}
        if self._only_old:
            near = some([_relative(file, self._inside) for file in self._only_old])
            lines.append(
                f"Only the old version has {near}, because Git no longer tracks it on your branch. "
                "If both versions need it, add --copy for it."
            )
        for entry in self._left_out:
            untracked = any(_below(file, entry.rstrip("/")) for file in self._only_old)
            if untracked and not self._holds_more(top, entry):
                continue
            if (top / entry / "pyvenv.cfg").is_file():
                continue  # ARCI uses it from its place
            near = _relative(entry, self._inside) + "/" * entry.endswith("/")
            part = untracked or any(shared.startswith(entry) for shared in self._shared)
            shown.append(f"the rest of {near}" if part else near)
        if shown:
            lines.append(
                f"In neither version, because Git does not track them: {some(shown, 10)}. Use "
                "git add for a file that is part of your change, and --copy PATH for a file that "
                "both versions need. What a tool makes from your code has to be made inside "
                "--command."
            )
        return lines

    def _holds_more(self, top: Path, entry: str) -> bool:
        """Whether a folder also holds files that are in neither version."""
        return any(
            Path(folder, name).relative_to(top).as_posix() not in self._only_old
            for folder, _, names in os.walk(top / entry)
            for name in names
        )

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
        return own_paths(text, user, self._folders(), untracked=untracked)

    def _folders(self) -> list[Path]:
        return [copy.path for copy in self._copies.values()]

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
            full = os.path.expanduser(part) if part.startswith("~/") else part
            if not os.path.isabs(full) or full.startswith("//"):  # the end of file:///...
                return part
            place = user.place(full)
            if place is None or not any(
                os.path.lexists(either.path / place[1]) for either in self._copies.values()
            ):
                return part
            return str(copy.path / place[1])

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
            for found, top, path in _mentions(value, user, self._folders()):
                if any(_below(name, path.as_posix()) for name in changed):
                    raise ValueError(
                        f"The variable {key} names {found[0]} in your own folder, so both versions "
                        "would use the same file. Use a relative path."
                    )
                if key not in _TOOLS or (key == "PATH" and not in_packages(top / path, top)):
                    names[key] = None
        if not names:
            return []
        return [
            f"Both versions still see your own folder in {some(names)}. This matters only if the "
            "agent reads or writes files through it: both versions then share them."
        ]

    def _full_paths(self, user: Repository, changed: Sequence[str]) -> list[str]:
        """A tracked file such as .mcp.json can hold a path that leads out of both copies. A
        document may only mention it, so ARCI prints a line, and after() stops if a version read a
        file whose path leads to something that changed."""
        names: set[str] = set()
        words = [word for name in _spellings(user) for word in ("-e", name)]
        args = ("grep", "--cached", "-l", "-z", "-I", "--fixed-strings", *words)
        for arm, copy in self._copies.items():
            for raw in user.git(*args, cwd=copy.path, ok=(0, 1)).split(b"\0")[:-1]:
                name = os.fsdecode(raw)
                file = copy.path / name
                for text in _texts(file) if file.is_file() else ():
                    for found, top, path in _mentions(text, user, self._folders()):
                        there = path.as_posix()
                        leads = there == "." or any(_below(n, there) for n in changed)
                        if leads or (name not in names and not in_packages(top / path, top)):
                            names.add(name)
                        if leads and _opens(found, top, path):
                            self._leads[arm, name] = found[0]
        if not names:
            return []
        near = some([_relative(name, self._inside) for name in names])
        return [
            f"The full path of your own folder is written in {near}. If the command uses it, both "
            "versions run or read your own files there, and a change to them is not tested. Use a "
            "relative path."
        ]

    def _unseen_imports(self) -> list[str]:
        named = interpreters(self.argv, self.places["baseline"].env.get("PATH"), Path.cwd())
        self._python = bool(named)
        if any(map(hides_imports, named)) or any(
            "PYTHONDONTWRITEBYTECODE=" in w for w in self.argv
        ):
            self._python = False  # said once
            return [_UNSEEN]
        return []

    def _elsewhere(self, imports: Imports, cwd: Path, env: Mapping[str, str]) -> bool:
        """Whether PYTHONPATH, as the user set it, is what leads Python to this copy."""
        if not env.get("PYTHONPATH"):
            return False
        bare = {key: value for key, value in env.items() if key != "PYTHONPATH"}
        path = env.get("PATH")
        for python in interpreters(self.argv, path, cwd) or fallback(path):
            with suppress(ValueError, OSError):  # only for a line that ARCI prints
                if imports.elsewhere(python, cwd, bare):
                    return True
        return False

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
        self._check_places()
        for path in copy.path.parent.iterdir():  # such as a Git worktree beside the copy
            if path != copy.path:
                drop(path)
        copy.restore()
        # With --copy data/x.json, data/ is prepared and holds nothing else. It goes first, because
        # an agent can put a link in the place of a folder. A --copy file that only the other
        # version tracks is not in prepared.
        for entry in (*copy.prepared, *self._shared):
            mirror(self._root / "shared" / entry, copy.path / entry, copy.seen)
        self._reading.forget(arm)
        if arm in self._launched:
            self._reading.watch(arm)
        else:
            self._reading.arm(arm)

    def after(self, arm: Arm, number: int, result: Path, outcomes: Mapping[str, object]) -> None:
        """Check a finished launch. A ValueError becomes its recorded launch failure."""
        assert self._reading is not None
        self._check_places()
        folder = result.parent
        side = "old" if arm == "baseline" else "new"
        first = arm not in self._launched
        self._launched.add(arm)
        passed = {task for task, outcome in outcomes.items() if outcome == "pass"}
        same, sure, olds = self._reading.old_results(arm, result, first=first)
        if same:
            near = _relative(same, self._inside)
            text = (
                f"The results are the same as {near}, which the command did not write. If the "
                f"evaluation stopped early, read {folder.name}/{arm}.stderr for the first error. "
                "If it only compares itself with that file, leave that step out, or remove the "
                f"file first: sh -c 'rm -f {shlex.quote(near)} && ...'. The command runs in a "
                "copy, so your file stays."
            )
            if sure:
                raise ValueError(text)
            self._say_once(f"{arm} {same}", text)
        if olds:
            whole = [name for name in olds if _names_all(self._copies[arm].path / name, outcomes)]
            old = (whole or olds)[0]
            near = _relative(old, self._inside)
            # An agent that does worse may not write the file, and a script may keep the best run.
            sure = first and bool(whole) and self._passed <= passed
            text = (
                f"The {side} version read {near} and did not write it, although an earlier run did."
                + " That is fine if only your agent writes it, or if it holds the best run so far."
                * (not sure)
                + f" If it holds the results of your evaluation, that stopped early, and these are "
                f"old ones. Then read {folder.name}/{arm}.stderr for the first error, and remove "
                f"the file first: sh -c 'rm -f {shlex.quote(near)} && ...'. The command runs in a "
                "copy, so your file stays."
            )
            if sure:
                raise ValueError(text)
            self._say_once(f"{arm} {old}", text)
        if arm == "baseline":
            self._passed |= passed
        error = b"Traceback (most recent call last)" in (folder / f"{arm}.stderr").read_bytes()
        if error:
            self._say_once(
                f"{arm} error",
                f"The command went on after a Python error, see {folder.name}/{arm}.stderr. If its "
                "evaluation stopped early, these results can be from an earlier run.",
            )
        for (where, name), found in self._leads.items() if first else ():
            if where == arm and self._reading.opened(arm, name):
                near = _relative(name, self._inside)
                raise ValueError(
                    f"The {side} version read {near}, which names "
                    f"{found} in your own folder, so both versions would use the same file. Use a "
                    "relative path there. If the old version has the full path too, add --tests "
                    f"{shlex.quote(near)}, so that both versions use your new file."
                    + f" That hides any other change in {near}. To test such a change: "
                    f"{TWO_CHECKOUTS}" * (name in self._reading.changed)
                )
        if not number:
            if beside := [p.name for p in folder.iterdir() if p.name.split(".")[0] != arm]:
                self.say(
                    f"The command wrote {some(beside)} next to its results. Both versions share "
                    "that folder in each round, so one can find the answers of the other. Use a "
                    "relative path, or {out}.d for a folder."
                )
            self._first_run(arm, folder, outcomes)
            self._tasks = frozenset(outcomes)
        elif first:
            if gone := self._tasks - outcomes.keys():
                self.say(
                    f"The first run of the new version did not report {some(gone)}. If your branch "
                    "removed such a test, use --tests PATH, or leave it out of both versions."
                )
            failed = any(outcome != "pass" for outcome in outcomes.values())
            if failed and (missing := self.missing(arm, folder)):
                self.say(f"The new version failed tasks, and this can be the reason. {missing}")
        unread = {*self._reading.check(arm, first=first)} - self._unread
        if first and self._python and not self._reading.imported(arm):
            self._python = False
            self.say(_UNSEEN)
        if not number and not self._reading.records:
            self.say(_NO_TIMES)
        self._unread |= unread
        if unread:
            self.say(
                f"ARCI did not see the first run of the {side} version read "
                f"{some(unread, 50)}. A change there may not be tested."
            )

    def _say_once(self, key: str, text: str) -> None:
        if key not in self._said:
            self._said.add(key)
            self.say(text)

    def _check_places(self) -> None:
        for copy in self._copies.values():
            if copy.path.resolve() != copy.path:  # now a link, perhaps to the user's own folder
                raise ValueError(f"The command put a link in the place of {copy.path}")

    def _first_run(self, arm: Arm, folder: Path, outcomes: Mapping[str, object]) -> None:
        if held := [task for task in outcomes if self._holds_copy(task)]:
            raise ValueError(f"{_FULL_PATH} This one does: {some(held, 1)}.")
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
        # What the old version makes itself is no input that the new one lacks.
        given = (*self._shared, *self._only_old)
        self._left_out = [
            name
            for name in self._left_out
            if not os.path.lexists(self._copies[arm].path / name)
            or any(_below(file, name.rstrip("/")) for file in given)
        ]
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

    def _holds_copy(self, text: str) -> bool:
        return self._root is not None and self._root.name in text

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
                found = re.findall(r"cannot import name '(\w+)' from '([\w.]+)'", text)
                modules.update(f"{package}.{name}" for name, package in found)
        for entry in self._left_out:
            name = entry.rstrip("/")
            part = any(shared.startswith(entry) for shared in self._shared)
            if os.path.lexists(copy / name) and not part:
                continue  # the launch made it
            near = _relative(name, self._inside)
            module = "." + name.removesuffix(".py").replace("/", ".")
            code = name.endswith(".py") or entry.endswith("/")
            only_old = any(_below(file, name) for file in self._only_old)
            where = "the new version does not have" if only_old else "is in neither version"
            if code and any(module.endswith("." + wanted) for wanted in modules):
                return (
                    f"The command imports {near}, which {where}. If it is part of your change, "
                    f"run git add {shlex.quote(near)}. If a tool generates it, run that tool "
                    "inside --command, for example with sh -c, so that each version gets its own. "
                    "If it is a file of your own that both versions need as it is, add "
                    f"--copy {shlex.quote(near)}."
                )
            # A plain word such as data counts only where it is written as a path.
            names = "|".join(
                re.escape(n) + ("" if re.search(r"[./]", n) else r"(?=[/'\"`:\\])")
                for n in (str(copy / name), f"./{near}", near)
            )
            named = re.compile(rf"(?<![\w./-])(\.\.?/)*({names})(?![\w.-])")
            # A line about a file that --copy gave both versions names its folder too.
            given = [shared for shared in self._shared if shared.startswith(entry)]
            given += [_relative(shared, self._inside) for shared in given]
            there = re.compile(rf"({'|'.join(map(re.escape, given))})(?![\w.-])")
            if any(named.search(there.sub("", line) if given else line) for line in lines):
                return _not_to_copy(self._reading.top, name, near) or (
                    f"The command asked for {near}, which {where}. If it is an "
                    f"input, add --copy {shlex.quote(near)}. If it is built from your code, build "
                    "it inside --command."
                    + f" If the command only writes there or works without it, {_make(near)}"
                    * entry.endswith("/")
                    + " If your agent should make it, do not copy it, because both versions would "
                    "have it: move your own one away and start again."
                    + f" Otherwise read {folder.name}/{arm}.stderr for the first error."
                )
        return None

    def explain(self, arm: Arm, number: int, folder: Path, error: str) -> str:
        """Add to the error of a failed launch what is likely behind it with --against."""
        if missing := self.missing(arm, folder):
            return f"{error}. {missing}"
        if arm == "candidate" and "unknown task id" in error and self._holds_copy(error):
            return f"{error}. {_FULL_PATH}"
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
    if root.is_symlink():  # the command put it there, and what it leads to is not ARCI's
        root.unlink()
        return True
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
