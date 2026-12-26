"""The two versions of check-change --against, read from the user's repository with Git.

No file in the repository is added, removed or changed. The working tree is read into a private
index and a private object store. Each copy is a small repository of its own, so what an agent
does with Git in it stays there. See docs/design/0047-check-against-a-branch.md.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import stat
import time
from collections.abc import Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path, PurePosixPath
from typing import Protocol

TWO_CHECKOUTS = (
    "Use --baseline and --candidate with two checkouts. Give each its own environment and the "
    "untracked files that your tests need, such as .env."
)
_HOUR = 3600 * 10**9
Seen = dict[Path, tuple[int, int]]
_ID = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?")
# Safe directories and the user's global ignore file come from here, so these stay.
_CONFIG = re.compile(
    r"GIT_CONFIG_(GLOBAL|SYSTEM|NOSYSTEM|COUNT|PARAMETERS|KEY_\d+|VALUE_\d+)"
    r"|GIT_EXEC_PATH|GIT_CEILING_DIRECTORIES|GIT_DISCOVERY_ACROSS_FILESYSTEM"
)
# A hook sets some of these. They would point Git in a copy at the user's repository.
LOCAL = frozenset(
    [
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "GIT_OBJECT_DIRECTORY",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES",
        "GIT_COMMON_DIR",
        "GIT_PREFIX",
        "GIT_NAMESPACE",
        "GIT_SHALLOW_FILE",
        "GIT_GRAFT_FILE",
        "GIT_QUARANTINE_PATH",
        "GIT_REPLACE_REF_BASE",
        "GIT_IMPLICIT_WORK_TREE",
        "GIT_LITERAL_PATHSPECS",
    ]
)
# No hook, no background process and no write to the user's index, whatever the user configured.
_FLAGS = tuple(
    word
    for setting in (
        "core.fsmonitor=false",
        "core.untrackedCache=false",
        "core.splitIndex=false",
        f"core.hooksPath={os.devnull}",
        "core.logAllRefUpdates=false",
        "core.safecrlf=false",
        "gc.auto=0",
        "maintenance.auto=false",
    )
    for word in ("-c", setting)
)
_CARRIED = (
    "core.autocrlf",
    "core.eol",
    "core.symlinks",
    "core.fileMode",
    "core.ignoreCase",
    "core.precomposeUnicode",
    "user.name",
    "user.email",
)


class Run(Protocol):
    """Run a helper program to its end and return its exit code, stdout and stderr."""

    def __call__(
        self, argv: Sequence[str], *, cwd: Path, env: Mapping[str, str], data: bytes = b""
    ) -> tuple[int, bytes, bytes]: ...


def _split(raw: bytes) -> list[str]:
    return [os.fsdecode(item) for item in raw.split(b"\0") if item]


def one_line(raw: bytes) -> str:
    """What a program wrote about its error. Several lines would be shown with \\x0a in them."""
    return " ".join(raw.decode(errors="replace").split())


def _join(items: Sequence[str]) -> bytes:
    return b"".join(os.fsencode(item) + b"\0" for item in items)


def _raw_id(path: Path, like: str) -> str | None:
    """The object id of a file's bytes without any conversion, or None if it is no file."""
    try:
        if not stat.S_ISREG(path.lstat().st_mode):
            return None
        data = path.read_bytes()
    except OSError:
        return None
    new = hashlib.sha256 if len(like) == 64 else hashlib.sha1
    return new(b"blob %d\0" % len(data) + data).hexdigest()


@dataclass(frozen=True)
class Entry:
    mode: str
    id: str


@dataclass
class Repository:
    """The user's repository, only ever read."""

    start: Path  # resolved
    run: Run
    environ: Mapping[str, str]
    top: Path = field(init=False)
    inside: PurePosixPath = field(init=False)  # from the top to the start folder
    head: str = field(init=False)
    _env: dict[str, str] = field(init=False)
    _capture: dict[str, str] = field(default_factory=dict[str, str])

    def __post_init__(self) -> None:
        kept = {
            k: v
            for k, v in self.environ.items()
            if not k.startswith("GIT_") or _CONFIG.fullmatch(k)
        }
        self._env = {
            **kept,
            "GIT_OPTIONAL_LOCKS": "0",
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_NO_LAZY_FETCH": "1",
            "GIT_ALLOW_PROTOCOL": "none",
            "GIT_DEFAULT_REF_FORMAT": "files",
            "LC_ALL": "C",
        }
        self.top = self.start
        try:
            self.git("rev-parse", "--show-toplevel")
        except FileNotFoundError as exc:
            if exc.filename != "git":  # there is no usable temporary folder
                raise
            raise ValueError("--against needs git, and git was not found.") from exc
        except ValueError as exc:
            raise ValueError(f"--against needs a Git repository. {exc}") from exc
        self.inside = PurePosixPath(self._line("rev-parse", "--show-prefix"))
        if depth := len(self.inside.parts):
            self.top = self.start.parents[depth - 1]
        head = self.commit("HEAD")
        if head is None:
            raise ValueError("This branch has no commit yet, so there is no old version.")
        self.head = head

    def git(
        self,
        *args: str,
        cwd: Path | None = None,
        env: Mapping[str, str] | None = None,
        data: bytes = b"",
        ok: Sequence[int] = (0,),
    ) -> bytes:
        code, out, err = self.run(
            ["git", *_FLAGS, *args],
            cwd=self.top if cwd is None else cwd,
            env=self._env if env is None else env,
            data=data,
        )
        if code not in ok:
            raise ValueError(f"git {args[0]}: {one_line(err)}")
        return out

    def _line(self, *args: str, ok: Sequence[int] = (0,)) -> str:
        return os.fsdecode(self.git(*args, ok=ok)).removesuffix("\n")

    def commit(self, name: str) -> str | None:
        found = self._line("rev-parse", "--verify", "--quiet", name + "^{commit}", ok=(0, 1, 128))
        return found if _ID.fullmatch(found) else None

    def _base(self, tip: str) -> list[str]:
        return self._line("merge-base", "--all", self.head, tip, ok=(0, 1)).split()

    def old_version(self, ref: str) -> tuple[str, list[str]]:
        """The commit where this branch left ref, and what to tell the user about it."""
        if not ref or ref.startswith("-") or re.search(r"[\0\n]", ref):
            raise ValueError("--against needs the name of a branch, a tag or a commit.")
        shallow = self._line("rev-parse", "--is-shallow-repository") == "true"
        actions = " In GitHub Actions, set fetch-depth: 0 on actions/checkout." if shallow else ""
        used, tip = ref, self.commit(ref)
        remote = self.commit(f"refs/remotes/origin/{ref}")
        if tip is None:
            # A pull request checkout in GitHub Actions has origin/main and no main.
            used, tip = f"origin/{ref}", remote
        if tip is None:
            reason = (
                f"This clone does not have {ref}, because it holds only part of the history."
                if shallow
                else f"Git does not know {ref}. Check the name, or run git fetch first."
            )
            raise ValueError(reason + actions)
        bases = self._base(tip)
        if not bases:
            raise ValueError(f"Your branch and {used} have no commit in common.{actions}")
        old = bases[0]
        cut = ("rev-list", "--max-parents=0", self.head, tip, f"^{old}")
        if shallow and old not in (tip, self.head) and self._line(*cut):
            raise ValueError(
                "This clone holds only part of the history, so ARCI cannot tell where your branch "
                f"left {used}.{actions}"
            )
        if remote is not None and used == ref and self.commit(f"refs/heads/{ref}"):
            far = self._base(remote)[:1]
            if far and far[0] != old and self._base_is_older(old, far[0]):
                raise ValueError(
                    f"Your local {ref} is older than the commit your branch starts from. "
                    f"Use --against origin/{ref}, or update {ref} first."
                )
        raw = self.git("cat-file", "commit", old).decode(errors="replace")
        subject = raw.partition("\n\n")[2].partition("\n")[0]
        where = f"from {used}" if old == tip else f"where your branch left {used}"
        lines = [f'Old version: {old[:12]} "{subject}", {where}.']
        if len(bases) > 1:
            lines.append(
                f"Your branch and {used} have {len(bases)} such commits. This is the first."
            )
        newer = int(self._line("rev-list", "--count", f"{old}..{tip}"))
        if newer:
            lines.append(
                f"{used} has {newer} newer commit{'s' * (newer > 1)}. They are not part of this."
            )
        return old, lines

    def _base_is_older(self, old: str, new: str) -> bool:
        return self._line("merge-base", "--all", old, new, ok=(0, 1)) == old

    @cached_property
    def main_checkout(self) -> Path | None:
        """The other checkout that a worktree belongs to. A bare repository has none, also if it is
        in a folder .git."""
        git = Path(os.path.realpath(self.top / self._line("rev-parse", "--git-common-dir")))
        if git.name != ".git" or git.parent == self.top:
            return None
        bare = self._line(f"--git-dir={git}", "rev-parse", "--is-bare-repository")
        return None if bare == "true" else git.parent

    def place(self, path: str) -> tuple[Path, PurePosixPath] | None:
        """The checkout to which a full path leads, and where in it. In a worktree, a path is often
        still the one of the main checkout. Its files are not those of either version."""
        for top in (self.top, self.main_checkout):
            if top is not None and (inner := original(path, top)) is not None:
                return top, inner
        return None

    def left_out(self) -> list[str]:
        """What Git does not track. A folder without tracked files is one entry, ending in /."""
        return _split(self.git("ls-files", "-z", "--others", "--directory"))

    def tree(self, tree: str) -> dict[str, Entry]:
        found: dict[str, Entry] = {}
        for row in _split(self.git("ls-tree", "-r", "-z", tree, env=self._capture)):
            meta, _, path = row.partition("\t")
            mode, _, oid = meta.split()
            found[path] = Entry(mode, oid)
        return found

    def difference(self, first: str, second: str) -> list[str]:
        args = ("diff-tree", "-r", "-z", "--no-renames", "--name-only", first, second)
        return _split(self.git(*args, env=self._capture))

    def capture(self, store: Path, old: str) -> tuple[str, str]:
        """The trees of the old commit and of the tracked files as they are now.

        store is a new private folder. It takes the index and every object that is made here.
        """
        (store / "objects/pack").mkdir(parents=True)
        (store / "objects/info").mkdir()
        found = self._line("rev-parse", "--git-path", "objects")
        objects = os.path.realpath(self.top / found)
        quoted = objects.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
        self._capture = {
            **self._env,
            "GIT_INDEX_FILE": str(store / "index"),
            "GIT_OBJECT_DIRECTORY": str(store / "objects"),
            "GIT_ALTERNATE_OBJECT_DIRECTORIES": f'"{quoted}"',
            **{
                f"GIT_{role}_{key}": value
                for role in ("AUTHOR", "COMMITTER")
                for key, value in (
                    ("NAME", "arci"),
                    ("EMAIL", "arci@localhost"),
                    ("DATE", "1700000000 +0000"),
                )
            },
        }
        old_tree = self._captured("rev-parse", "--verify", f"{old}^{{tree}}")
        self._complete(old_tree)
        rows, paths, absent = self._tracked()
        if self.commit("MERGE_HEAD"):  # the files hold work of the other branch
            raise ValueError("Finish the merge first, with git commit or git merge --abort.")
        old_index = {**self._capture, "GIT_INDEX_FILE": str(store / "index-old")}
        self.git("read-tree", old_tree, env=old_index)
        filters = self._filters(paths, self._env) | self._filters(
            list(self.tree(old_tree)), old_index, "--cached"
        )

        # A fresh index: a copied one can hide an edit behind its flags or its file times.
        self._index_info(list(rows.values()))
        self.git(
            *("update-index", "-z", "--add", "--remove", "--replace", "--stdin"),
            env=self._capture,
            data=_join(paths),
        )
        # A file whose bytes are exactly the stored ones is not an edit, whatever Git would
        # store for them today, for example after a new rule for line ends.
        now = self._entries()
        same = [
            row
            for path, row in rows.items()
            if path in now
            and now[path] != (stored := row.split()[1])
            and _raw_id(self.top / path, stored) == stored
        ]
        self._index_info([*same, *absent])
        new_tree = self._captured("write-tree", "--missing-ok")
        self._complete(new_tree)
        self._check_entries(old_tree, new_tree, filters)
        return old_tree, new_tree

    def _captured(self, *args: str) -> str:
        return os.fsdecode(self.git(*args, env=self._capture)).strip()

    def _index_info(self, rows: Sequence[str]) -> None:
        if rows:
            args = ("update-index", "-z", "--index-info")
            self.git(*args, env=self._capture, data=_join(rows))

    def _entries(self) -> dict[str, str]:
        rows = _split(self.git("ls-files", "-z", "-s", env=self._capture))
        return {row.partition("\t")[2]: row.split()[1] for row in rows}

    def _tracked(self) -> tuple[dict[str, str], list[str], list[str]]:
        """The index rows by path, the paths to read, and the rows a sparse checkout leaves out."""
        rows: dict[str, str] = {}
        paths: list[str] = []
        absent: list[str] = []
        for line in _split(self.git("ls-files", "-z", "-s", "-v")):
            tag, row = line[0], line[2:]
            meta, _, path = row.partition("\t")
            mode, _, stage = meta.split()
            if stage != "0":
                raise ValueError(f"Finish the merge first: {path} has a conflict.")
            if mode == "160000":
                raise ValueError(
                    f"This repository has a submodule at {path}, and --against cannot copy it "
                    f"yet. {TWO_CHECKOUTS}"
                )
            rows[path] = row
            if tag in "Ss" and not os.path.lexists(self.top / path):
                absent.append(row)
            else:
                paths.append(path)
        return rows, paths, absent

    def _complete(self, tree: str) -> None:
        listed = self._captured("rev-list", "--objects", "--missing=print", tree)
        missing = sum(line.startswith("?") for line in listed.splitlines())
        if missing:
            raise ValueError(
                f"This clone is missing {missing} files of the two versions, and ARCI does not "
                "download them. Use a full clone."
            )

    def _filters(
        self, paths: Sequence[str], env: Mapping[str, str], *options: str
    ) -> dict[str, str]:
        """Paths whose stored content differs from what a checkout writes, with the filter.

        Checked before anything is hashed or checked out, because both would run the filter.
        """
        args = ("check-attr", "-z", "--stdin", *options, "filter")
        words = self.git(*args, env=env, data=_join(paths)).split(b"\0")
        found: dict[str, str] = {}
        drivers: dict[str, bool] = {}
        for path, value in zip(words[0::3], words[2::3], strict=False):
            name = value.decode(errors="replace")
            if name in ("unspecified", "unset", "set"):
                continue
            if name not in drivers:
                keys = [self._setting(f"filter.{name}.{k}") for k in ("smudge", "process")]
                drivers[name] = any(keys)
            if drivers[name]:
                raise ValueError(
                    f"{os.fsdecode(path)} needs the Git filter {name}, and --against cannot copy "
                    f"such files yet. {TWO_CHECKOUTS}"
                )
            if not self._setting(f"filter.{name}.clean"):
                found[os.fsdecode(path)] = name
        return found

    def _setting(self, key: str) -> str:
        return self._line("config", "--get", key, ok=(0, 1))

    def _check_entries(self, old_tree: str, new_tree: str, filters: Mapping[str, str]) -> None:
        for path in self.difference(old_tree, new_tree):
            if path in filters:
                raise ValueError(
                    f"{path} changed and needs the Git filter {filters[path]}, which is not set "
                    f"up here. {TWO_CHECKOUTS}"
                )
        links = {
            (path, entry.id)
            for tree in (old_tree, new_tree)
            for path, entry in self.tree(tree).items()
            if self._is_link(path, entry)
        }
        for path, oid in sorted(links):
            target = os.fsdecode(self.git("cat-file", "blob", oid, env=self._capture))
            for top in {self.top, self.main_checkout or self.top}:
                check_link(top, path, target)

    def _is_link(self, path: str, entry: Entry) -> bool:
        if entry.mode == "160000":
            raise ValueError(
                f"One version has a submodule at {path}, and --against cannot copy it yet. "
                f"{TWO_CHECKOUTS}"
            )
        return entry.mode == "120000"

    def with_paths(self, base: str, source: str, paths: Sequence[str]) -> str:
        """The tree base, but every path below paths is as in source: added, changed or gone."""

        def below(path: str) -> bool:
            return any(p == "." or path == p or path.startswith(p + "/") for p in paths)

        env = {**self._capture, "GIT_INDEX_FILE": self._capture["GIT_INDEX_FILE"] + "-tests"}
        self.git("read-tree", base, env=env)
        zero = "0" * len(base)
        gone = [f"0 {zero}\t{path}" for path in self.tree(base) if below(path)]
        kept = [f"{e.mode} {e.id}\t{path}" for path, e in self.tree(source).items() if below(path)]
        if gone or kept:
            data = _join([*gone, *kept])
            self.git("update-index", "-z", "--index-info", env=env, data=data)
        return self.git("write-tree", "--missing-ok", env=env).decode().strip()

    def copy(self, tree: str, target: Path, kept: Path) -> Copy:
        """Write one version as a repository with a single commit and no way back to this one.

        kept takes a second .git folder, to undo what a launch does with Git.
        """
        # The same author, date and message on both sides. The log does not name the version.
        made = self._captured("commit-tree", "--no-gpg-sign", "-m", "snapshot", tree)
        target.mkdir(parents=True)
        env = {**self._env, "GIT_DEFAULT_HASH": "sha256" if len(tree) == 64 else "sha1"}
        self.git(
            *("-c", "init.defaultBranch=main", "init", "--quiet", "--template=", "."),
            cwd=target,
            env=env,
        )
        for key in _CARRIED:
            if value := self._setting(key):
                self.git("config", key, value, cwd=target)
        (target / ".git/info").mkdir(exist_ok=True)
        for name in ("attributes", "exclude"):
            source = self.top / self._line("rev-parse", "--git-path", f"info/{name}")
            if source.is_file():
                shutil.copyfile(source, target / ".git/info" / name)
        self.git(
            *("pack-objects", "--revs", "--quiet", "--window=0"),
            str(target / ".git/objects/pack/pack"),
            env=self._capture,
            data=made.encode() + b"\n",
        )
        self.git("update-ref", "HEAD", made, cwd=target)
        self.git("read-tree", "--reset", "-u", "HEAD", cwd=target)
        found = Copy(target, made, self, kept)
        found.check(self.tree(tree))
        found.settle()
        shutil.copytree(target / ".git", kept)
        return found


def check_link(top: Path, path: str, target: str) -> None:
    """Refuse a symbolic link that would lead from a copy to the user's folder, or nowhere."""
    if os.path.isabs(target):
        if original(target, top) is not None:
            raise ValueError(
                f"{path} is a link to {target} in your own folder, so both versions would use "
                "the same file. Make the link relative. If the old version has this link too, that "
                f"does not help. {TWO_CHECKOUTS}"
            )
    elif os.path.normpath(os.path.join(os.path.dirname(path), target)).startswith(".."):
        raise ValueError(
            f"{path} is a link to {target}, which is outside the repository. Give the link its "
            f"full path. If the old version has this link too, that does not help. {TWO_CHECKOUTS}"
        )


def holds_packages(folder: Path) -> bool:
    """A folder of installed packages or of a Python, or a repository of its own. What lies there
    is no part of the project, although it can be inside its folder."""
    if folder.name in ("site-packages", "dist-packages", "node_modules", "__pypackages__"):
        return True
    if any((folder / name).exists() for name in ("pyvenv.cfg", "conda-meta", ".git")):
        return True
    # pip install --target puts packages into any folder. A project can have an os.py of its own.
    return is_standard_library(folder) or any(folder.glob("*.dist-info"))


def is_standard_library(folder: Path) -> bool:
    return (folder / "encodings" / "__init__.py").exists()


def in_packages(path: Path, top: Path) -> bool:
    """Whether path, which lies below top, belongs to such a folder."""
    return any(holds_packages(p) for p in (path, *path.parents) if top in p.parents)


def original(path: str, top: Path) -> PurePosixPath | None:
    """The part of an absolute path below top, also when it reaches top through a link."""
    full = Path(os.path.normpath(path))
    for folder in (full, *full.parents):
        with_top = folder == top
        if not with_top:
            try:
                with_top = os.path.samefile(folder, top)
            except (OSError, ValueError):  # no path can hold a zero byte
                continue
        if with_top:
            return PurePosixPath(full.relative_to(folder).as_posix())
    return None


@dataclass
class Copy:
    """One version in a folder of its own."""

    path: Path
    commit: str
    repository: Repository
    kept: Path
    prepared: frozenset[str] = frozenset()  # untracked entries that belong to the copy
    # The files that mirror() wrote or compared, each with its inode and the time of its last
    # change of any kind, which no program can set.
    seen: Seen = field(default_factory=dict[Path, tuple[int, int]])
    # Every folder with tracked files and its mode, parents first.
    folders: dict[PurePosixPath, int] = field(default_factory=dict[PurePosixPath, int])
    # The digest and mode of every tracked file, by its name.
    contents: dict[str, tuple[bytes, int]] = field(default_factory=dict[str, tuple[bytes, int]])

    def check(self, tree: Mapping[str, Entry]) -> None:
        """What was written is what the version holds."""
        args = ("status", "--porcelain", "-z", "--untracked-files=all", "--ignored")
        for row in _split(self.repository.git(*args, cwd=self.path)):
            path = row[3:]
            entry = tree.get(path)
            if entry is None or _raw_id(self.path / path, entry.id) != entry.id:
                raise ValueError(f"{path} could not be copied exactly. {TWO_CHECKOUTS}")

    def settle(self) -> None:
        """Let Git trust the times of the files, so that git status does not read them again."""
        names = _split(self.repository.git("ls-files", "-z", cwd=self.path))
        folders = {folder for name in names for folder in PurePosixPath(name).parents}
        for folder in sorted(folders, key=lambda p: len(p.parts)):
            self.folders[folder] = _mode(self.path / folder)
        for i, name in enumerate(names):
            path = self.path / name
            if not path.is_symlink():
                # Each its own second: for Python, two files with one path, size and second are the
                # same, such as fixtures that a test copies to one place in turn.
                before = path.stat().st_mtime_ns - _HOUR - (len(names) - i) * 10**9
                os.utime(path, ns=(before, before))
                self.contents[name] = _content(path)
        self.repository.git("config", "core.trustctime", "false", cwd=self.path)
        # Exit code 1 means that a file differs, which check() has already looked at.
        self.repository.git("update-index", "-q", "--refresh", cwd=self.path, ok=(0, 1))

    def untracked(self) -> frozenset[str]:
        args = ("ls-files", "-z", "--others", "--directory")
        return frozenset(_split(self.repository.git(*args, cwd=self.path)))

    def restore(self) -> None:
        """Undo what an earlier launch left: edits, branches, Git settings and new files."""
        for folder, mode in self.folders.items():
            path = self._own(folder)
            if path is not None and _mode(path) != mode:
                path.chmod(mode)
        mirror(self.kept, self.path / ".git", self.seen)
        for name in self.untracked() - self.prepared:
            drop(self.path / name)
        for folder in self.folders:
            # git ls-files does not list a repository that was made in a folder with tracked files.
            if folder.parts and (path := self._own(folder)) is not None:
                drop(path / ".git")
        self._expose()
        # Last: for Git, a folder that was moved away and linked back looks unchanged.
        self.repository.git("reset", "--quiet", "--hard", self.commit, cwd=self.path)

    def _expose(self) -> None:
        """Remove every tracked file that a launch changed, so that Git writes it again. Git goes
        by size and time, and a command can put an old time on a file, as `cp -p` does."""
        own = {folder for folder in self.folders if self._own(folder) is not None}
        for name, content in self.contents.items():
            path = self.path / name
            if PurePosixPath(name).parent not in own or not os.path.lexists(path):
                continue  # Git sees that
            if self.seen.get(path) == _mark(path):
                continue
            found = path.lstat()
            if not stat.S_ISREG(found.st_mode) or found.st_nlink > 1:
                drop(path)  # another name of the file can be in the user's folder
                continue
            if stat.S_IMODE(found.st_mode) != content[1]:
                # Not a new file: an agent can compare the time of its answers with the prompt's.
                with suppress(PermissionError):
                    path.chmod(content[1])
            mark = _mark(path)
            if _content(path) != content:
                drop(path)
            elif time.time_ns() - mark[1] > 10**9:
                # That clock moves in steps. A file that changed just now can change again in this
                # step, so the next call reads it once more.
                self.seen[path] = mark

    def _own(self, folder: PurePosixPath) -> Path | None:
        """A folder of this copy, but never one that a link leads to: that one is the user's."""
        path = self.path / folder
        return path if path.is_dir() and path.resolve() == path else None


def _mode(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


def unlock(root: Path) -> None:
    """Open every folder that a launch closed, as Go does with its module cache."""
    if root.is_symlink():
        return  # os.walk would enter it
    _open(root)
    for folder, names, _ in os.walk(root):
        for name in names:  # before os.walk enters it
            _open(Path(folder, name))


def _open(folder: Path) -> None:
    """Never through a link, and never a file: that can be a hard link into a package store."""
    with suppress(OSError):
        if not folder.is_symlink():
            folder.chmod(0o700)


def drop(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        try:
            shutil.rmtree(path)
        except PermissionError:
            unlock(path)
            shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)


def mirror(source: Path, target: Path, seen: Seen | None = None) -> None:
    """Make target equal to source. A file with the same content, mode and time is left as it is.

    seen saves the next call from reading the files that nothing has touched since.
    """
    seen = {} if seen is None else seen
    if source.is_symlink() or not source.is_dir():
        if not _same(source, target, seen):
            drop(target)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target, follow_symlinks=False)
            seen[target] = _mark(target)
        return
    if target.is_symlink() or not target.is_dir():
        drop(target)
        target.mkdir(parents=True)
    elif not os.access(target, os.R_OK | os.W_OK | os.X_OK):
        target.chmod(0o700)
    names = set(os.listdir(source))
    for name in set(os.listdir(target)) - names:
        drop(target / name)
    for name in names:
        mirror(source / name, target / name, seen)
    if _mode(target) != _mode(source):
        target.chmod(_mode(source))


def _content(path: Path) -> tuple[bytes, int]:
    """The digest of a file and its mode, or no digest if ARCI cannot read it."""
    mode = _mode(path)
    try:
        with path.open("rb") as stream:
            return hashlib.file_digest(stream, "blake2b").digest(), mode
    except PermissionError:
        return b"", mode


def _mark(path: Path) -> tuple[int, int]:
    found = path.lstat()
    return found.st_ino, found.st_ctime_ns


def _same(source: Path, target: Path, seen: Seen) -> bool:
    try:
        first, second = source.lstat(), target.lstat()
    except OSError:
        return False
    if stat.S_IFMT(first.st_mode) != stat.S_IFMT(second.st_mode):
        return False
    if stat.S_ISLNK(first.st_mode):
        return os.readlink(source) == os.readlink(target)
    if (first.st_size, first.st_mtime_ns, first.st_mode) != (
        second.st_size,
        second.st_mtime_ns,
        second.st_mode,
    ):
        return False
    # `cp -p` gives a file the time of another one, and files of one archive can share theirs.
    if seen.get(target) != _mark(target):
        if not _equal(source, target):
            return False
        seen[target] = _mark(target)
    return True


def _equal(first: Path, second: Path) -> bool:
    """Not filecmp: it remembers its answer for files that have the same size and time."""
    try:
        with first.open("rb") as one, second.open("rb") as two:
            while block := one.read(1 << 20):
                if two.read(1 << 20) != block:
                    return False
            return not two.read(1)
    except OSError:
        return False
