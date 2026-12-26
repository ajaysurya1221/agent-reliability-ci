"""How check-change --against reads and writes the two versions (record 0047)."""

from __future__ import annotations

import os
import re
import subprocess
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path, PurePosixPath

import pytest

from arci.change_against import own_paths
from arci.change_versions import Copy, Repository, mirror, original
from tests.unit.change.against_repo import FILES, Repo


def plain(
    argv: Sequence[str], *, cwd: Path, env: Mapping[str, str], data: bytes = b""
) -> tuple[int, bytes, bytes]:
    done = subprocess.run(argv, cwd=cwd, env=dict(env), input=data, capture_output=True)
    return done.returncode, done.stdout, done.stderr


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Repo:
    return Repo(tmp_path / "shop", monkeypatch)


def reader(repo: Repo) -> Repository:
    return Repository(repo.path.resolve(), plain, os.environ)


def new_copy(repo: Repo, tmp_path: Path) -> tuple[Repository, str, Copy]:
    """The repository, the tree of the old version, and the new version in a copy."""
    user = reader(repo)
    old, new = user.capture(tmp_path / "store", user.old_version("main")[0])
    return user, old, user.copy(new, tmp_path / "copy", tmp_path / "kept")


def content(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file() and ".git" not in path.relative_to(root).parts
    }


def keep_time(repo: Repo, name: str, text: str) -> None:
    """An edit that the size and the time of the file do not show."""
    path = repo.path / name
    before = path.stat()
    assert len(text) == before.st_size
    repo.write({name: text})
    os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))


EDITS: dict[str, Callable[[Repo], object]] = {
    "edited": lambda r: r.write({"README.md": "Other text.\n"}),
    "added with git add": lambda r: (r.write({"new/a.txt": "a"}), r.git("add", "new")),
    "added with git add -N": lambda r: (r.write({"new/a.txt": "a"}), r.git("add", "-N", "new")),
    "edited again after git add": lambda r: (
        r.write({"README.md": "One\n"}),
        r.git("add", "README.md"),
        r.write({"README.md": "Two\n"}),
    ),
    "deleted": lambda r: (r.path / "README.md").unlink(),
    "renamed": lambda r: r.git("mv", "README.md", "READ.md"),
    "folder replaced a file": lambda r: (
        (r.path / "README.md").unlink(),
        r.write({"README.md/a.txt": "a"}),
        r.git("add", "-A"),
    ),
    "same size and time": lambda r: keep_time(r, "README.md", "No agent.\n"),
    "assume unchanged": lambda r: (
        r.git("update-index", "--assume-unchanged", "README.md"),
        r.write({"README.md": "Hidden edit\n"}),
    ),
    "skip worktree": lambda r: (
        r.git("update-index", "--skip-worktree", "README.md"),
        r.write({"README.md": "Hidden edit\n"}),
    ),
    "a name with odd characters": lambda r: (
        r.write({"b 'c' \u00e9 [x].txt": "b"}),
        r.git("add", "-A"),
    ),
}


@pytest.mark.parametrize("edit", EDITS.values(), ids=EDITS)
def test_the_new_version_is_what_the_user_sees(
    repo: Repo, tmp_path: Path, edit: Callable[[Repo], object]
) -> None:
    edit(repo)
    repo.write({"notes.txt": "not added", "data/x": "ignored"})
    before = repo.state()
    user, old, copy = new_copy(repo, tmp_path)
    expected = content(repo.path)
    del expected["notes.txt"], expected["data/x"]
    assert content(copy.path) == expected
    assert user.left_out() == ["data/", "notes.txt"]
    assert repo.state() == before
    first = user.copy(old, tmp_path / "old", tmp_path / "old-kept")
    assert content(first.path) == {name: text.encode() for name, text in FILES.items()}


def test_a_copy_knows_nothing_of_the_repository(repo: Repo, tmp_path: Path) -> None:
    """An agent that uses Git in a copy finds one commit, and nothing says which version it is."""
    repo.write({"README.md": "New\n"})
    user, old, new = new_copy(repo, tmp_path)
    first = user.copy(old, tmp_path / "old", tmp_path / "old-kept")
    shown: list[bytes] = []
    for copy in (first, new):
        log = ("log", "--all", "--format=%an %ae %ad %s%P", "--date=iso")
        shown.append(user.git(*log, cwd=copy.path))
        assert user.git("status", "--porcelain", "--ignored", cwd=copy.path) == b""
        assert user.git("remote", cwd=copy.path) == b""
        assert not (copy.path / ".git/objects/info/alternates").exists()
        user.git("fsck", "--full", "--strict", cwd=copy.path)
        for path in (copy.path / ".git").rglob("*"):
            assert not path.is_file() or str(repo.path).encode() not in path.read_bytes()
    assert shown[0] == shown[1] == b"arci arci@localhost 2023-11-14 22:13:20 +0000 snapshot\n"


def test_restore_after_the_agent_replaced_the_repository(repo: Repo, tmp_path: Path) -> None:
    repo.write({"README.md": "New\n"})
    user, _, copy = new_copy(repo, tmp_path)
    before = content(copy.path)
    for name in ("config", "HEAD"):
        (copy.path / ".git" / name).write_text("broken")
    (copy.path / ".git/index").unlink()
    for path in (copy.path / ".git/objects/pack").iterdir():
        path.chmod(0o600)
        path.write_bytes(b"")
    (copy.path / "nested/.git").mkdir(parents=True)
    (copy.path / "empty").mkdir()
    (copy.path / "check.py").write_text("")
    copy.restore()
    assert content(copy.path) == before
    assert not (copy.path / "nested").exists() and not (copy.path / "empty").exists()
    assert user.git("status", "--porcelain", "--ignored", cwd=copy.path) == b""


def test_restore_sees_what_git_does_not_list(repo: Repo, tmp_path: Path) -> None:
    """A repository inside a folder with tracked files, and an empty folder."""
    user, _, copy = new_copy(repo, tmp_path)
    before = content(copy.path)
    user.git("init", "-q", str(copy.path / "src/shop"), cwd=copy.path)
    (copy.path / "src/shop/core.py").write_text("changed")
    (copy.path / "src/shop/more.py").write_text("")
    (copy.path / "src/shop/empty").mkdir()
    copy.restore()
    assert content(copy.path) == before
    assert not (copy.path / "src/shop/.git").exists()
    assert not (copy.path / "src/shop/empty").exists()


@pytest.mark.skipif(os.name == "nt", reason="needs links")
def test_restore_after_a_folder_became_a_link(repo: Repo, tmp_path: Path) -> None:
    """Git sees no difference when a folder is moved away and linked back."""
    _, _, copy = new_copy(repo, tmp_path)
    before = content(copy.path)
    (copy.path / "src/shop").rename(copy.path / "moved")
    (copy.path / "src/shop").symlink_to(copy.path / "moved", target_is_directory=True)
    copy.restore()
    assert content(copy.path) == before
    assert not (copy.path / "src/shop").is_symlink() and not (copy.path / "moved").exists()


@pytest.mark.skipif(os.name == "nt", reason="needs links")
def test_restore_never_follows_a_link_out_of_the_copy(repo: Repo, tmp_path: Path) -> None:
    """The agent puts links to the user's own folders in the place of its folders."""
    repo.write({"data/x": "shared"})
    before = repo.state()
    _, _, copy = new_copy(repo, tmp_path)
    own = content(copy.path)
    for name in ("src", "prompts", ".git", "more"):
        if (copy.path / name).exists():
            (copy.path / name).rename(tmp_path / f"was-{name}")
        (copy.path / name).symlink_to(repo.path, target_is_directory=True)
    copy.restore()
    assert content(copy.path) == own
    assert not any((copy.path / name).is_symlink() for name in ("src", "prompts", ".git", "more"))
    assert repo.state() == before


@pytest.mark.skipif(os.name == "nt" or os.geteuid() == 0, reason="needs POSIX file modes")
@pytest.mark.parametrize("mode", [0o500, 0o000])
def test_restore_after_the_agent_closed_folders(repo: Repo, tmp_path: Path, mode: int) -> None:
    """Go makes its module cache read-only."""
    _, _, copy = new_copy(repo, tmp_path)
    before, modes = content(copy.path), (copy.path / "src/shop").stat().st_mode
    (copy.path / "cache/deep").mkdir(parents=True)
    (copy.path / "cache/deep/file").touch()
    (copy.path / "src/shop/core.py").write_text("changed")
    for name in ("cache/deep", "cache", "src/shop"):
        (copy.path / name).chmod(mode)
    copy.restore()
    assert content(copy.path) == before
    assert not (copy.path / "cache").exists()
    assert (copy.path / "src/shop").stat().st_mode == modes


@pytest.mark.skipif(os.name == "nt", reason="there st_ctime is the time of creation")
@pytest.mark.parametrize("wait", [0, 10 * 10**9])
def test_restore_sees_an_edit_with_the_old_size_and_time(
    repo: Repo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, wait: int
) -> None:
    """As cp -p from a file of the last round does it. Git alone would leave it."""
    _, _, copy = new_copy(repo, tmp_path)
    before, prompt = content(copy.path), copy.path / "prompts/system.txt"
    now = time.time_ns() + wait
    monkeypatch.setattr("arci.change_versions.time.time_ns", lambda: now)
    copy.restore()
    assert (prompt in copy.seen) == bool(wait)
    for _ in range(2):
        found = prompt.stat()
        while wait and prompt.stat().st_ctime_ns == found.st_ctime_ns:
            prompt.touch()  # until the clock of the file system moves on
        prompt.write_text("9" * (found.st_size - 1) + "\n")
        prompt.chmod(0o600)
        os.utime(prompt, ns=(found.st_atime_ns, found.st_mtime_ns))
        copy.restore()
        assert content(copy.path) == before
        assert prompt.stat().st_mode == found.st_mode


@pytest.mark.skipif(os.name == "nt", reason="needs POSIX permissions")
def test_restore_changes_permissions_and_not_the_time(repo: Repo, tmp_path: Path) -> None:
    """An agent can take its own answers for new if they are younger than the prompt."""
    _, _, copy = new_copy(repo, tmp_path)
    prompt, users = copy.path / "prompts/system.txt", tmp_path / "users.txt"
    before = prompt.stat()
    for mode in (0o600, 0):
        prompt.chmod(mode)
        copy.restore()
        found = prompt.stat()
        assert (found.st_mode, found.st_mtime_ns) == (before.st_mode, before.st_mtime_ns)
        assert found.st_ino == before.st_ino
    users.write_bytes(prompt.read_bytes())
    users.chmod(0o600)
    prompt.unlink()
    prompt.hardlink_to(users)
    copy.restore()
    assert prompt.stat().st_mode == before.st_mode
    assert users.stat().st_mode & 0o777 == 0o600


@pytest.mark.skipif(os.name == "nt", reason="Windows allows no such name")
def test_a_backslash_in_the_name_of_a_file(repo: Repo, tmp_path: Path) -> None:
    user, _, copy = new_copy(repo, tmp_path)
    (copy.path / "prompts/a\\b.txt").touch()  # the branch can have removed it
    text = f"'{user.top}/prompts/a\\b.txt'"
    assert [path for _, path in own_paths(text, user, [copy.path])] == ["prompts/a\\b.txt"]


def test_a_path_in_a_worktree(repo: Repo, tmp_path: Path) -> None:
    user = reader(repo)
    assert user.main_checkout is None and user.place(str(tmp_path)) is None
    main, repo.path = user.top, repo.path / ".trees/side"
    repo.monkeypatch.chdir(main)
    subprocess.run(["git", "worktree", "add", "-q", "-b", "side", str(repo.path)], check=True)
    repo.monkeypatch.chdir(repo.path)
    user = reader(repo)
    inner = PurePosixPath("src/shop")
    assert user.main_checkout == main and user.top != main
    assert user.place(str(main / inner)) == (main, inner)
    assert user.place(str(user.top / inner)) == (user.top, inner)  # and not .trees/side/src/shop
    subprocess.run(["git", "config", "core.bare", "true"], cwd=main, check=True)
    user = reader(repo)  # a bare repository in .git, and other files of the user around it
    assert user.main_checkout is None and user.place(str(main / inner)) is None


def test_every_file_has_a_second_of_its_own(repo: Repo, tmp_path: Path) -> None:
    """A test that copies one fixture after the other to the same place keeps their times. Python
    takes two modules with one path, size and second for the same."""
    _, _, copy = new_copy(repo, tmp_path)
    times = [int((copy.path / name).stat().st_mtime) for name in content(copy.path)]
    assert len(set(times)) == len(times) > 5


@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("--prompt=TOP/prompts/system.txt", "prompts/system.txt"),
        ("TOP/prompts/*.txt", "prompts"),
        ("TOP/prompts/{name}.txt", "prompts"),
        ("[TOP/prompts]", "prompts"),
        ("TOP/prompts\0", "prompts"),  # as git ls-files -z prints it
        ("-ITOP/src", "src"),
        ("file://TOP/src", "src"),
        ("https://example.invalidTOP/src", None),  # in a repository at /app
        ("../aTOP/src", None),
        ("TOP-old/src", None),
        ("TOP/cache", None),
        ('{"run": "PYTHONPATH=\\"TOP/src\\" python"}', "src"),
        ('"Read TOP/prompts\\nThen answer"', "prompts"),
        ("cwd: ~/shop/src", "src"),
        ("$HOME/shop/src:$PATH", "src"),
        ("${HOME}/shop/prompts/system.txt", "prompts/system.txt"),
        ("${env:HOME}/shop/src", "src"),
        ("a~/shop/src", None),
        ("~/shopping", None),
        ("~/shop/cache", None),
    ],
)
def test_paths_in_a_text(repo: Repo, tmp_path: Path, text: str, found: str | None) -> None:
    user, _, copy = new_copy(repo, tmp_path)
    repo.monkeypatch.setenv("HOME", str(tmp_path.resolve()))
    text = text.replace("TOP", str(user.top))
    if "HOME" in text or "~" in text:
        text = text.replace("/shop/", f"{os.sep}shop/")
    assert [path for _, path in own_paths(text, user, [copy.path])] == ([found] if found else [])
    every = [path for _, path in own_paths(text, user, [copy.path], untracked=True)]
    assert every == (["cache"] if text.endswith("cache") else [found] if found else [])


def test_both_copies_are_on_a_branch(repo: Repo, tmp_path: Path) -> None:
    """An agent can ask for its branch, switch away and come back."""
    user, old, new = new_copy(repo, tmp_path)
    first = user.copy(old, tmp_path / "old", tmp_path / "old-kept")
    for copy in (first, new):
        assert user.git("branch", "--show-current", cwd=copy.path) == b"main\n"
        user.git("switch", "-q", "-c", "work", cwd=copy.path)
        user.git("switch", "-q", "main", cwd=copy.path)


def test_new_rules_for_line_ends_are_not_an_edit_of_every_file(repo: Repo, tmp_path: Path) -> None:
    (repo.path / "crlf.txt").write_bytes(b"a\r\nb\r\n")
    repo.commit("Windows line ends")
    repo.git("branch", "-f", "main")
    repo.write({".gitattributes": "*.txt text\n"})
    repo.git("add", ".gitattributes")
    user = reader(repo)
    old, new = user.capture(tmp_path / "store", user.old_version("main")[0])
    assert user.difference(old, new) == [".gitattributes"]
    copy = user.copy(new, tmp_path / "copy", tmp_path / "kept")
    assert (copy.path / "crlf.txt").read_bytes() == b"a\r\nb\r\n"


@pytest.mark.skipif(os.name == "nt", reason="needs file modes and links")
def test_modes_and_links_are_kept(repo: Repo, tmp_path: Path) -> None:
    (repo.path / "check.py").chmod(0o755)
    (repo.path / "link").symlink_to("README.md")
    (repo.path / "folder").symlink_to("src/shop", target_is_directory=True)
    repo.git("add", "-A")
    user, _, copy = new_copy(repo, tmp_path)
    assert os.access(copy.path / "check.py", os.X_OK)
    assert os.readlink(copy.path / "link") == "README.md"
    assert os.readlink(copy.path / "folder") == "src/shop"
    for target, message in ((repo.path / "README.md", "own folder"), ("../x", "outside")):
        (repo.path / "link").unlink()
        (repo.path / "link").symlink_to(target)
        with pytest.raises(ValueError, match=message):
            reader(repo).capture(tmp_path / message, user.head)


def test_files_that_a_sparse_checkout_leaves_out_are_kept(repo: Repo, tmp_path: Path) -> None:
    repo.git("sparse-checkout", "set", "--no-cone", "/*", "!prompts")
    assert not (repo.path / "prompts").exists()
    repo.write({"README.md": "New\n"})
    user = reader(repo)
    old, new = user.capture(tmp_path / "store", user.old_version("main")[0])
    assert user.difference(old, new) == ["README.md"]


def submodule(repo: Repo) -> None:
    commit = repo.git("rev-parse", "HEAD").strip()
    repo.git("update-index", "--add", "--cacheinfo", f"160000,{commit},lib")


def conflict(repo: Repo) -> None:
    repo.write({"README.md": "Mine\n"})
    repo.commit("Mine")
    repo.git("checkout", "-q", "main")
    repo.write({"README.md": "Theirs\n"})
    repo.commit("Theirs")
    repo.git("checkout", "-q", "feature")
    done = subprocess.run(["git", "merge", "main"], cwd=repo.path, capture_output=True)
    assert done.returncode == 1


def unfinished(repo: Repo) -> None:
    """A merge without a conflict. The files already hold the work of the other branch."""
    repo.git("checkout", "-q", "main")
    repo.write({"other.txt": "Theirs\n"})
    repo.commit("Theirs")
    repo.git("checkout", "-q", "feature")
    repo.git("merge", "-q", "--no-ff", "--no-commit", "main")


def smudge(repo: Repo) -> None:
    repo.git("config", "filter.lfs.smudge", "false")
    repo.write({".gitattributes": "*.txt filter=lfs\n"})
    repo.git("add", ".gitattributes")


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (submodule, "This repository has a submodule at lib"),
        (conflict, "Finish the merge first: README.md has a conflict."),
        (unfinished, "Finish the merge first, with git commit or git merge --abort."),
        (smudge, "prompts/system.txt needs the Git filter lfs"),
    ],
)
def test_what_cannot_be_copied_is_refused(
    repo: Repo, tmp_path: Path, change: Callable[[Repo], None], message: str
) -> None:
    change(repo)
    user = reader(repo)
    with pytest.raises(ValueError, match=re.escape(message)):
        user.capture(tmp_path / "store", user.head)


def test_paths_of_the_new_version_in_the_old_one(repo: Repo, tmp_path: Path) -> None:
    repo.write({"tests/a.py": "1", "tests/b.py": "1", "testsuite.py": "1"})
    repo.commit("Tests")
    repo.git("branch", "-f", "main")
    repo.write({"tests/a.py": "2", "tests/c/d.py": "2", "testsuite.py": "2", "README.md": "2"})
    (repo.path / "tests/b.py").unlink()
    repo.git("add", "-A")
    user = reader(repo)
    old, new = user.capture(tmp_path / "store", user.old_version("main")[0])
    mixed = user.with_paths(old, new, ["tests"])
    assert user.difference(old, mixed) == ["tests/a.py", "tests/b.py", "tests/c/d.py"]
    assert user.difference(mixed, new) == ["README.md", "testsuite.py"]
    assert user.with_paths(old, new, ["."]) == new


def test_which_commit_is_the_old_version(repo: Repo) -> None:
    first = repo.git("rev-parse", "HEAD").strip()
    repo.write({"README.md": "2\n"})
    second = repo.commit("Second")
    user = reader(repo)
    assert user.old_version("main")[0] == first
    assert user.old_version("HEAD~1")[0] == first
    assert user.old_version(second)[0] == second
    for name in ("", "-x", "a\nb"):
        with pytest.raises(ValueError, match="needs the name of a branch, a tag or a commit"):
            user.old_version(name)
    with pytest.raises(ValueError, match=r"Git does not know nope\. Check the name"):
        user.old_version("nope")

    # A pull request in GitHub Actions: only origin/main is there.
    repo.git("update-ref", "refs/remotes/origin/main", first)
    repo.git("branch", "-D", "main")
    old, lines = user.old_version("main")
    assert old == first and lines[0].endswith('"First version", from origin/main.')

    # The branch starts from a newer origin/main, and the local main was never updated.
    repo.git("branch", "main", first)
    repo.git("update-ref", "refs/remotes/origin/main", second)
    with pytest.raises(ValueError, match=r"Use --against origin/main, or update main first\."):
        user.old_version("main")
    assert user.old_version("origin/main")[0] == second

    repo.git("checkout", "-q", "--orphan", "alone")
    repo.commit("Alone")
    with pytest.raises(ValueError, match="Your branch and main have no commit in common"):
        reader(repo).old_version("main")


def test_a_clone_without_the_history(repo: Repo, tmp_path: Path) -> None:
    repo.write({"README.md": "2\n"})
    repo.commit("Second")
    shallow = tmp_path / "shallow"
    source = repo.path.as_uri()
    repo.git("clone", "-q", "--depth=1", "--no-single-branch", source, str(shallow))
    with pytest.raises(ValueError, match="set fetch-depth: 0 on actions/checkout"):
        Repository(shallow, plain, os.environ).old_version("main")
    with pytest.raises(ValueError, match="holds only part of the history"):
        Repository(shallow, plain, os.environ).old_version("nope")


def test_a_clone_that_is_cut_below_the_common_commit(repo: Repo, tmp_path: Path) -> None:
    """main and the branch share an old merge, and the commit that they really left is cut off."""
    repo.write({"a": "1"})
    repo.commit("On the branch")
    repo.git("checkout", "-q", "-b", "side", "main")
    repo.write({"b": "1"})
    repo.commit("Side")
    for name in ("main", "feature"):
        repo.git("checkout", "-q", name)
        repo.git("merge", "-q", "--no-ff", "-m", "Take side", "side")
    shallow = tmp_path / "shallow"
    source = repo.path.as_uri()
    repo.git("clone", "-q", "--depth=2", "--no-single-branch", source, str(shallow))
    found = Repository(shallow, plain, os.environ)
    with pytest.raises(ValueError, match="only part of the history, so ARCI cannot tell where"):
        found.old_version("origin/main")


def test_a_missing_folder_is_not_a_missing_git(repo: Repo) -> None:
    def without_temporary_folder(
        argv: Sequence[str], *, cwd: Path, env: Mapping[str, str], data: bytes = b""
    ) -> tuple[int, bytes, bytes]:
        raise FileNotFoundError(2, "No usable temporary directory found", "/tmp")

    with pytest.raises(FileNotFoundError, match="No usable temporary"):
        Repository(repo.path.resolve(), without_temporary_folder, os.environ)


def test_outside_a_repository_and_before_the_first_commit(
    repo: Repo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(ValueError, match="--against needs a Git repository"):
        Repository(empty, plain, os.environ)
    repo.git("init", "-q", str(empty))
    with pytest.raises(ValueError, match="This branch has no commit yet"):
        Repository(empty, plain, os.environ)


def test_a_folder_below_the_top(repo: Repo) -> None:
    user = Repository(repo.path.resolve() / "src/shop", plain, os.environ)
    assert user.top == repo.path.resolve() and str(user.inside) in ("src/shop", "src\\shop")


def test_the_users_git_variables_do_not_reach_the_copies(
    repo: Repo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Git sets these for a hook, so arci in a pre-push hook sees them."""
    monkeypatch.setenv("GIT_DIR", str(repo.path / ".git"))
    monkeypatch.setenv("GIT_INDEX_FILE", str(repo.path / ".git/index"))
    monkeypatch.setenv("GIT_AUTHOR_DATE", "2001-01-01T00:00:00")
    repo.write({"README.md": "New\n"})
    before = repo.state()
    user, _, copy = new_copy(repo, tmp_path)
    assert b"2023" in user.git("log", "--format=%ai", cwd=copy.path)
    assert repo.state() == before


def test_mirror(tmp_path: Path) -> None:
    source, target = tmp_path / "source", tmp_path / "target"
    for name, text in {"a": "1", "b/c": "2", "d/e": "3"}.items():
        (source / name).parent.mkdir(parents=True, exist_ok=True)
        (source / name).write_text(text)
    mirror(source, target)
    same = (target / "a").stat().st_ino
    (target / "b/c").write_text("changed")
    (target / "b/new").write_text("new")
    (target / "d/e").unlink()
    (target / "d").rmdir()
    (target / "d").write_text("a file now")
    mirror(source, target)
    assert content(target) == content(source)
    assert (target / "a").stat().st_ino == same


def test_mirror_a_file_with_the_same_size_and_times(tmp_path: Path) -> None:
    """As after `cp -p`. The second call reads only a file that something touched."""
    source, target = tmp_path / "source", tmp_path / "target"
    source.mkdir()
    (source / "a").write_text("old")
    seen: dict[Path, tuple[int, int]] = {}
    mirror(source, target, seen)
    before = (target / "a").stat()
    (target / "a").write_text("new")
    while os.name == "posix" and (target / "a").stat().st_ctime_ns == before.st_ctime_ns:
        (target / "a").touch()  # until the clock of the file system moves on
    os.utime(target / "a", ns=(before.st_atime_ns, before.st_mtime_ns))
    mirror(source, target, seen)
    assert (target / "a").read_text() == "old"
    (target / "a").rename(target / "b")
    mirror(source, target, seen)
    assert content(target) == {"a": b"old"}
    if os.name == "posix":
        target.chmod(0o711)
        mirror(source, target, seen)
        assert target.stat().st_mode == source.stat().st_mode


def test_original(tmp_path: Path) -> None:
    top = tmp_path / "top"
    (top / "a").mkdir(parents=True)
    assert str(original(str(top), top)) == "."
    assert original(f"{top}/a/../b/c", top) == original(f"{top}/b/c", top) is not None
    assert original(f"{top}2/a", top) is None
    assert original(str(tmp_path), top) is None
