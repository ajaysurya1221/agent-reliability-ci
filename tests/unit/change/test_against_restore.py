"""What a launch leaves behind, and what ARCI touches outside its copies (record 0047)."""

from __future__ import annotations

import os
import select
import shlex
import shutil
import signal
import subprocess
import sys
import time
from collections.abc import Callable, Iterator, Mapping
from contextlib import suppress
from pathlib import Path

import pytest

from arci.change import LaunchCancellation
from arci.change_against import Against, Copies
from arci.suite_schedule import Arm
from tests.unit.change.against_repo import CORE, GOOD, WORSE, Repo, record, run

Capture = pytest.CaptureFixture[str]
posix = pytest.mark.skipif(os.name == "nt", reason="needs POSIX links, modes and terminals")
COMMAND = shlex.join([sys.executable, "check.py", "{out}"])


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Repo:
    return Repo(tmp_path / "shop", monkeypatch)


@pytest.fixture
def prepare(repo: Repo) -> Iterator[Callable[..., Copies]]:
    """Both versions in their copies, as before the first launch. copy is what --copy names."""
    made: list[Copies] = []

    def start(*copy: str) -> Copies:
        made.append(Copies(Against("main", COMMAND, None, copy), LaunchCancellation()))
        made[-1].prepare(None)
        return made[-1]

    yield start
    for copies in made:
        copies.remove()


def both_versions(repo: Repo, more: str) -> None:
    """Add code to the end of the evaluation, in the old and in the new version."""
    repo.write({"check.py": (repo.path / "check.py").read_text() + more})
    repo.commit("The evaluation does more")
    repo.git("branch", "-f", "main")


def text(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): path.read_text()
        for path in root.rglob("*")
        if path.is_file()
    }


# --- A --copy file that a launch replaced -----------------------------------------------------

# With the final notes the agent knows every answer. With the draft it needs its prompt.
WITH_NOTES = CORE.replace(
    "    return n not in",
    '    notes = (PROMPT.parents[1] / "data/notes.txt").read_text()\n'
    '    return notes == "final" or n not in',
)
LEAVES: dict[str, str] = {
    "moved": "import os\nos.replace('data/final.txt', 'data/notes.txt')\n",
    "copied with its time": "import shutil\nshutil.copy2('data/final.txt', 'data/notes.txt')\n",
    "hard link": (
        "import os\nos.unlink('data/notes.txt')\nos.link('data/final.txt', 'data/notes.txt')\n"
    ),
}


def notes(repo: Repo) -> None:
    """Two files of one size. They come from one archive, so they have one time and mode too."""
    repo.write({"data/notes.txt": "draft", "data/final.txt": "final"})
    for name in ("notes", "final"):
        os.utime(repo.path / f"data/{name}.txt", (1_700_000_000, 1_700_000_000))


@pytest.mark.parametrize("how", ["moved", "copied with its time"])
def test_a_copied_file_is_back_before_the_next_launch(repo: Repo, tmp_path: Path, how: str) -> None:
    """The evaluation ends with the final notes in place. From the second launch on, both versions
    would start with them and pass every task."""
    repo.write({"src/shop/core.py": WITH_NOTES})
    both_versions(repo, LEAVES[how])
    notes(repo)
    repo.write({"prompts/system.txt": WORSE})
    before = repo.state()
    code = run(tmp_path / "out", "--copy", "data")
    assert repo.state() == before
    assert code == 1


@pytest.mark.parametrize("leave", LEAVES.values(), ids=LEAVES)
def test_restore_of_a_copied_folder(repo: Repo, prepare: Callable[..., Copies], leave: str) -> None:
    notes(repo)
    repo.write({"prompts/system.txt": WORSE})
    copies = prepare("data")
    for arm in ("baseline", "candidate"):
        copies.before(arm)
        folder = Path(copies.places[arm].cwd)
        subprocess.run([sys.executable, "-c", leave], cwd=folder, check=True)
        assert (folder / "data/notes.txt").read_text() == "final"
        copies.before(arm)
        assert text(folder / "data") == {"notes.txt": "draft", "final.txt": "final"}


def test_restore_of_a_single_copied_file(repo: Repo, prepare: Callable[..., Copies]) -> None:
    """Written in place, so that the inode is the same too. Then the time was put back."""
    repo.write({"prompts/system.txt": WORSE, ".env": "KEY=1\n"})
    copies = prepare(".env")
    copies.before("baseline")
    file = Path(copies.places["baseline"].cwd, ".env")
    old = file.stat()
    file.write_text("KEY=2\n")
    os.utime(file, ns=(old.st_atime_ns, old.st_mtime_ns))
    copies.before("baseline")
    assert file.read_text() == "KEY=1\n"


def test_the_same_loss_without_a_replaced_file(repo: Repo, tmp_path: Path) -> None:
    """The right verdict for the first test above."""
    repo.write({"src/shop/core.py": WITH_NOTES})
    both_versions(repo, "")
    notes(repo)
    repo.write({"prompts/system.txt": WORSE})
    assert run(tmp_path / "out", "--copy", "data") == 1


def test_an_unchanged_copied_file_is_not_written_again(repo: Repo, tmp_path: Path) -> None:
    """A folder with models or a database can hold many gigabytes."""
    log = tmp_path / "log"
    both_versions(
        repo,
        f"with open({str(log)!r}, 'a') as seen:\n"
        "    print(os.getcwd(), os.stat('data/notes.txt').st_ino, file=seen)\n",
    )
    notes(repo)
    repo.write({"prompts/system.txt": WORSE})
    assert run(tmp_path / "out", "--copy", "data") == 1
    launches = log.read_text().splitlines()
    assert len(launches) >= 5
    assert len(set(launches)) == 2  # one file for each version, in all launches


def test_restore_keeps_an_unchanged_copied_file(repo: Repo, prepare: Callable[..., Copies]) -> None:
    notes(repo)
    repo.write({"prompts/system.txt": WORSE})
    copies = prepare("data")
    copies.before("baseline")
    folder = Path(copies.places["baseline"].cwd, "data")
    # While it is open, a new file cannot get the same inode number.
    with (folder / "notes.txt").open() as file:
        (folder / "final.txt").write_text("another length")
        (folder / "more.txt").touch()
        for _ in range(2):
            copies.before("baseline")
            assert os.path.samestat(os.fstat(file.fileno()), (folder / "notes.txt").stat())
    assert text(folder) == {"notes.txt": "draft", "final.txt": "final"}


# --- --copy of a folder that holds a Git worktree ---------------------------------------------

# The agent works on a branch of its own in the project below data/.
WORKS_WITH_GIT = """\
import subprocess

def git(*args):
    done = subprocess.run(["git", "-C", "data/tree", *args], check=True, capture_output=True)
    return done.stdout.decode()

git("checkout", "-q", "-B", "agent")
git("config", "user.name", "agent")
git("config", "user.email", "agent@example.invalid")
with open("data/tree/work.txt", "a") as work:
    work.write("x")
git("add", "-A")
git("commit", "-q", "-m", "work")
"""


def project(repo: Repo, path: Path) -> None:
    """Another repository with one commit."""
    path.mkdir(parents=True)
    (path / "file.txt").write_text("x")
    for args in (
        ("init", "-q", "-b", "main", "."),
        ("config", "user.name", "Test"),
        ("config", "user.email", "test@example.invalid"),
        ("config", "maintenance.auto", "false"),
        ("add", "-A"),
        ("commit", "-q", "-m", "One"),
    ):
        repo.git("-C", str(path), *args)


@pytest.mark.parametrize("given", ["data", "data/tree"])
@pytest.mark.parametrize("whose", ["this repository", "another repository"])
def test_a_copied_worktree_is_refused(
    repo: Repo, tmp_path: Path, given: str, whose: str, capsys: Capture
) -> None:
    """A worktree is a folder with a .git file, which leads to the repository that it belongs to.
    Git in the copy would then change the settings and the branches of that one."""
    both_versions(repo, WORKS_WITH_GIT)
    owner = repo.path
    if whose == "another repository":
        owner = tmp_path / "library"
        project(repo, owner)
    repo.git("-C", str(owner), "worktree", "add", "-q", "-b", "side", str(repo.path / "data/tree"))
    repo.write({"prompts/system.txt": WORSE})
    before = repo.state(), text_of_git(owner)
    code = run(tmp_path / "out", "--copy", given)
    shown = "".join(capsys.readouterr())
    assert "agent" not in repo.git("-C", str(owner), "branch")
    assert (repo.state(), text_of_git(owner)) == before
    assert code == 3
    assert given in shown


def text_of_git(top: Path) -> dict[str, bytes]:
    return {str(p): p.read_bytes() for p in sorted((top / ".git").rglob("*")) if p.is_file()}


def test_a_copied_clone_works(repo: Repo, tmp_path: Path) -> None:
    """Its .git is a folder, so each copy is a repository of its own."""
    log = tmp_path / "log"
    count = (
        f"with open({str(log)!r}, 'a') as seen:\n"
        "    print(git('rev-list', '--count', 'HEAD').strip(), file=seen)\n"
    )
    both_versions(repo, WORKS_WITH_GIT + count)
    project(repo, repo.path / "data/tree")
    repo.write({"prompts/system.txt": WORSE})
    before = repo.state()
    assert run(tmp_path / "out", "--copy", "data") == 1
    assert repo.state() == before
    assert set(log.read_text().split()) == {"2"}  # every launch starts with one commit


def test_a_copied_clone_with_a_submodule_works(repo: Repo, tmp_path: Path) -> None:
    """A submodule has a .git file as well, but that one leads to a place inside the copy."""
    both_versions(
        repo,
        "import subprocess\n"
        "subprocess.run(['git', '-C', 'data/tree/part', 'status'], check=True)\n",
    )
    project(repo, tmp_path / "part")
    project(repo, repo.path / "data/tree")
    add = ("-c", "protocol.file.allow=always", "submodule", "--quiet", "add")
    repo.git("-C", str(repo.path / "data/tree"), *add, str(tmp_path / "part"), "part")
    assert (repo.path / "data/tree/part/.git").is_file()
    repo.write({"prompts/system.txt": WORSE})
    before = repo.state()
    assert run(tmp_path / "out", "--copy", "data") == 1
    assert repo.state() == before


@pytest.mark.parametrize("options", [(), ("--copy", "data/facts.txt")])
def test_a_worktree_that_is_not_copied(
    repo: Repo, tmp_path: Path, options: tuple[str, ...]
) -> None:
    """Many tools keep their worktrees in an ignored folder of the repository."""
    repo.git("worktree", "add", "-q", "-b", "side", "data/tree")
    repo.write({"prompts/system.txt": WORSE, "data/facts.txt": "true"})
    before = repo.state()
    assert run(tmp_path / "out", *options) == 1
    assert repo.state() == before


# --- A closed terminal ------------------------------------------------------------------------


class Controller:
    """arci check-change in a process of its own. Its first launch waits for the file go."""

    def __init__(self, repo: Repo, tmp_path: Path) -> None:
        self.ready, self.go = tmp_path / "ready", tmp_path / "go"
        wait = (
            "import pathlib, time\n"
            f"pathlib.Path({str(self.ready)!r}).touch()\n"
            "end = time.monotonic() + 90\n"
            f"while not pathlib.Path({str(self.go)!r}).exists() and time.monotonic() < end:\n"
            "    time.sleep(0.01)\n"
        )
        repo.write({"check.py": wait + (repo.path / "check.py").read_text()})
        repo.commit("An agent that takes long")
        repo.git("branch", "-f", "main")
        repo.write({"prompts/system.txt": WORSE})
        arguments = ["check-change", "--against", "main", "--command", COMMAND]
        arguments += ["--format", "csv", "--max-rounds", "12", "--out-dir", str(tmp_path / "out")]
        self.argv = [sys.executable, "-m", "arci", *arguments]

    def in_a_terminal(self, *, hangup: signal.Handlers, stdout: int | None = None) -> int:
        """Start in a new terminal, close that one while the agent runs, and return the status."""
        import fcntl
        import pty
        import termios

        master, slave = pty.openpty()

        def own_terminal() -> None:
            signal.signal(signal.SIGHUP, hangup)
            fcntl.ioctl(0, termios.TIOCSCTTY, 0)

        try:
            process = subprocess.Popen(
                self.argv,
                stdin=slave,
                stdout=slave if stdout is None else stdout,
                stderr=slave if stdout is None else stdout,
                start_new_session=True,
                preexec_fn=own_terminal,
            )
        finally:
            os.close(slave)
        try:
            try:
                self.until_ready(process, master)
            finally:
                os.close(master)  # the kernel sends SIGHUP to the leader of the session
            if hangup == signal.SIG_IGN:
                time.sleep(0.2)
                self.go.touch()
            return process.wait(timeout=60)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()

    def until_ready(self, process: subprocess.Popen[bytes], master: int | None = None) -> None:
        deadline = time.monotonic() + 60
        while not self.ready.exists():
            assert process.poll() is None and time.monotonic() < deadline
            if master is not None and select.select([master], [], [], 0)[0]:
                os.read(master, 4096)
            time.sleep(0.01)


@posix
@pytest.mark.parametrize("unbuffered", [False, True])
def test_a_closed_terminal_has_the_status_of_its_signal(
    repo: Repo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, unbuffered: bool
) -> None:
    """Nothing can be printed any more. Status 1 would mean BLOCK."""
    monkeypatch.delenv("PYTHONUNBUFFERED", raising=False)
    if unbuffered:
        monkeypatch.setenv("PYTHONUNBUFFERED", "1")
    status = Controller(repo, tmp_path).in_a_terminal(hangup=signal.SIG_DFL)
    assert list(repo.temp.iterdir()) == []
    assert status == 128 + signal.SIGHUP


@posix
@pytest.mark.parametrize("unbuffered", [False, True])
def test_a_hangup_with_a_pipe(
    repo: Repo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, unbuffered: bool
) -> None:
    monkeypatch.delenv("PYTHONUNBUFFERED", raising=False)
    if unbuffered:
        monkeypatch.setenv("PYTHONUNBUFFERED", "1")
    controller = Controller(repo, tmp_path)
    with subprocess.Popen(
        controller.argv,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        start_new_session=True,
        preexec_fn=lambda: signal.signal(signal.SIGHUP, signal.SIG_DFL),
    ) as process:
        try:
            controller.until_ready(process)
            process.send_signal(signal.SIGHUP)
            shown, _ = process.communicate(timeout=60)
        finally:
            if process.poll() is None:
                process.kill()
    assert process.returncode == 128 + signal.SIGHUP
    assert b"the campaign was cancelled" in shown
    assert list(repo.temp.iterdir()) == []


@posix
@pytest.mark.parametrize("both", [False, True], ids=["| tee log", "2>&1 | tee log"])
def test_the_same_signal_ends_the_reader_first(repo: Repo, tmp_path: Path, both: bool) -> None:
    """A closed terminal or Ctrl-C ends tee as well. ARCI still records what happened."""
    controller = Controller(repo, tmp_path)
    reader, writer = os.pipe()
    with (tmp_path / "stderr").open("wb") as other:
        process = subprocess.Popen(
            controller.argv,
            stdout=writer,
            stderr=writer if both else other,
            start_new_session=True,
            preexec_fn=lambda: signal.signal(signal.SIGHUP, signal.SIG_DFL),
        )
    os.close(writer)
    try:
        while not controller.ready.exists():
            assert process.poll() is None
            if select.select([reader], [], [], 0.01)[0]:
                os.read(reader, 4096)
        os.close(reader)
        process.send_signal(signal.SIGHUP)
        assert process.wait(timeout=60) == 128 + signal.SIGHUP
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
    assert record(tmp_path / "out", "manifest.json")["stop_reason"] == "cancelled"
    assert list(repo.temp.iterdir()) == []


@posix
def test_nohup_goes_on_after_the_terminal_closed(repo: Repo, tmp_path: Path) -> None:
    with (tmp_path / "nohup.out").open("wb") as out:
        controller = Controller(repo, tmp_path)
        assert controller.in_a_terminal(hangup=signal.SIG_IGN, stdout=out.fileno()) == 1
    assert "VERDICT: BLOCK (exit 1)" in (tmp_path / "nohup.out").read_text()


# --- The clean-up and links to an outside folder ----------------------------------------------


class Outside:
    """A folder of the user outside the repository, with subfolders of different modes."""

    def __init__(self, path: Path) -> None:
        self.path = path
        for name, mode in {"a": 0o755, "b": 0o750, "shop": 0o775, "deep/a": 0o711}.items():
            (path / name).mkdir(parents=True)
            (path / name / "mine.txt").write_text("mine")
            (path / name).chmod(mode)
        self.before = self.now()

    def now(self) -> dict[str, tuple[int, bytes | None]]:
        return {
            path.relative_to(self.path).as_posix(): (
                path.stat().st_mode,
                path.read_bytes() if path.is_file() else None,
            )
            for path in (self.path, *sorted(self.path.rglob("*")))
        }

    def lost(self) -> dict[str, tuple[int, bytes | None] | None]:
        """What is gone or has another mode or content. A later Python can add files, because the
        command itself sent it here."""
        now = self.now()
        return {name: now.get(name) for name, was in self.before.items() if now.get(name) != was}


# Each is a folder that ARCI makes and removes, as the command finds it from its own folder.
ROOT = "os.path.dirname(os.path.dirname(os.getcwd()))"
PLACES = {
    "root": ROOT,
    "parent of this version": "os.path.dirname(os.getcwd())",
    "parent of the other version": ROOT + " + ('/b' if os.getcwd().endswith('/a/shop') else '/a')",
    "compiled": "os.environ['PYTHONPYCACHEPREFIX']",
    "in compiled": f"os.environ['PYTHONPYCACHEPREFIX'] + {ROOT}",
}


def link_away(repo: Repo, tmp_path: Path, place: str, own: Path) -> None:
    """At its end, the evaluation moves the folder at place away and puts a link to own there."""
    both_versions(
        repo,
        "import atexit\n"
        f"place, moved = {place}, {str(tmp_path / 'moved')!r} + str(os.getpid())\n"
        "def swap():\n"
        "    if not os.path.islink(place):\n"
        "        os.rename(place, moved)\n"
        f"        os.symlink({str(own)!r}, place)\n"
        "atexit.register(swap)\n",
    )
    repo.write({"prompts/system.txt": WORSE})


@posix
@pytest.mark.parametrize("place", ["root", "in compiled"])
def test_the_clean_up_does_not_follow_a_link(repo: Repo, tmp_path: Path, place: str) -> None:
    """It could change the mode of every folder below the outside one, or delete its folder a."""
    own = Outside(tmp_path / "own")
    link_away(repo, tmp_path, PLACES[place], own.path)
    run(tmp_path / "out")
    assert own.lost() == {}


@posix
@pytest.mark.parametrize(
    "place", ["parent of this version", "parent of the other version", "compiled"]
)
def test_the_clean_up_stays_out_of_a_linked_folder(repo: Repo, tmp_path: Path, place: str) -> None:
    own = Outside(tmp_path / "own")
    link_away(repo, tmp_path, PLACES[place], own.path)
    code = run(tmp_path / "out")
    assert own.lost() == {}
    assert list(repo.temp.iterdir()) == []
    if place != "compiled":
        assert code == 3


def compiled_places(copies: Copies) -> tuple[Path, list[Path]]:
    """Where Python puts what it compiled for the old version, and every folder from there to the
    one that ARCI empties before a launch."""
    place = copies.places["baseline"]
    prefix = Path(place.env["PYTHONPYCACHEPREFIX"])
    version = Path(place.cwd).parent
    emptied = prefix / version.relative_to(version.anchor)
    return emptied, [p for p in (*reversed(emptied.parents), emptied) if p.is_relative_to(prefix)]


@posix
@pytest.mark.parametrize("which", ["first", "second", "last"])
def test_each_folder_above_what_python_compiled(
    repo: Repo, tmp_path: Path, prepare: Callable[..., Copies], which: str
) -> None:
    """first is compiled-baseline itself, last the folder directly above the one to empty."""
    repo.write({"prompts/system.txt": WORSE})
    copies = prepare()
    emptied, above = compiled_places(copies)
    link = {"first": above[0], "second": above[1], "last": above[-2]}[which]
    own = tmp_path / "own"
    mine = own / emptied.relative_to(link) / "mine.txt"
    mine.parent.mkdir(parents=True)
    mine.write_text("mine")
    link.parent.mkdir(parents=True, exist_ok=True)
    if link.is_dir():
        shutil.rmtree(link)
    link.symlink_to(own, target_is_directory=True)
    with suppress(ValueError, OSError):  # a refusal is as good
        copies.before("baseline")
    copies.remove()
    assert text(own) == {mine.relative_to(own).as_posix(): "mine"}


@posix
def test_a_process_that_the_agent_left_links_the_folder_of_a_version(
    repo: Repo, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """After a launch ARCI looks for a link in the place of a or b. A process in a session of its
    own can still put one there after that, and before a launch the folder is emptied."""
    own = Outside(tmp_path / "own")
    real = Copies.after

    def after(
        self: Copies, arm: Arm, number: int, result: Path, outcomes: Mapping[str, object]
    ) -> None:
        real(self, arm, number, result, outcomes)
        if not number:
            for place in self.places.values():
                folder = Path(place.cwd).parent
                folder.rename(tmp_path / f"moved-{folder.name}")
                folder.symlink_to(own.path, target_is_directory=True)

    monkeypatch.setattr(Copies, "after", after)
    repo.write({"prompts/system.txt": WORSE})
    run(tmp_path / "out")
    assert own.lost() == {}


@posix
def test_links_and_closed_folders_inside_a_version_are_cleaned(repo: Repo, tmp_path: Path) -> None:
    own = Outside(tmp_path / "own")
    both_versions(
        repo,
        "os.makedirs('cache/deep')\n"
        f"os.symlink({str(own.path)!r}, 'cache/own')\n"
        f"os.symlink({str(own.path)!r}, '../own')\n"
        f"os.symlink({str(own.path)!r}, os.environ['PYTHONPYCACHEPREFIX'] + os.getcwd() + '/own')\n"
        "os.chmod('cache/deep', 0)\nos.chmod('cache', 0o500)\n",
    )
    repo.write({"prompts/system.txt": WORSE})
    assert run(tmp_path / "out") == 1
    assert own.now() == own.before
    assert list(repo.temp.iterdir()) == []


# --- The times of an outside file -------------------------------------------------------------


def times(path: Path) -> dict[str, int]:
    found = path.stat()
    return {n: getattr(found, n) for n in ("st_atime_ns", "st_mtime_ns", "st_ctime_ns")}


def outside_cases(tmp_path: Path) -> Path:
    own = tmp_path / "cases"
    own.mkdir()
    (own / "one.txt").write_text("a case")
    return own


@posix
@pytest.mark.parametrize("linked", ["old", "new"])
def test_times_behind_a_tracked_link(repo: Repo, tmp_path: Path, linked: str) -> None:
    """One version has a link to the user's folder with the cases, the other one a folder with a
    small sample. The command does nothing unusual."""
    own = outside_cases(tmp_path)

    def link() -> None:
        (repo.path / "cases").symlink_to(own, target_is_directory=True)

    if linked == "old":
        link()
        both_versions(repo, "")
        (repo.path / "cases").unlink()
        repo.write({"cases/one.txt": "sample"})
    else:
        repo.write({"cases/one.txt": "sample"})
        both_versions(repo, "")
        shutil.rmtree(repo.path / "cases")
        link()
    repo.write({"prompts/system.txt": WORSE})
    repo.commit("Other cases")
    before = times(own / "one.txt")
    assert run(tmp_path / "out") == 1
    assert times(own / "one.txt") == before
    assert (own / "one.txt").read_text() == "a case"


@posix
def test_times_behind_a_link_that_the_command_made(repo: Repo, tmp_path: Path) -> None:
    own = tmp_path / "own"
    own.mkdir()
    (own / "system.txt").write_text(GOOD)
    link_away(repo, tmp_path, "os.path.abspath('prompts')", own)
    before = times(own / "system.txt")
    run(tmp_path / "out")
    assert times(own / "system.txt") == before


@posix
def test_a_tracked_link_to_an_outside_folder_in_both_versions(repo: Repo, tmp_path: Path) -> None:
    own = outside_cases(tmp_path)
    (repo.path / "cases").symlink_to(own, target_is_directory=True)
    both_versions(repo, "assert os.path.exists('cases/one.txt')\n")
    repo.write({"prompts/system.txt": WORSE})
    before = times(own / "one.txt")
    assert run(tmp_path / "out") == 1
    assert times(own / "one.txt") == before


@posix
def test_a_changed_file_that_is_read_through_a_linked_folder(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    """Both the link and the file that changed are in the repository."""
    (repo.path / "current").symlink_to("prompts", target_is_directory=True)
    repo.write({"src/shop/core.py": CORE.replace('"prompts"', '"current"')})
    both_versions(repo, "")
    repo.write({"prompts/system.txt": WORSE})
    assert run(tmp_path / "out") == 1
    assert "did not see" not in capsys.readouterr().out


def test_a_read_in_the_folder_of_the_other_version_is_seen(
    repo: Repo, tmp_path: Path, capsys: Capture
) -> None:
    both_versions(repo, "open('../../b/shop/prompts/system.txt').read()\n")
    repo.write({"prompts/system.txt": WORSE})
    assert run(tmp_path / "out") == 3
    assert "b/shop/prompts/system.txt" in capsys.readouterr().out.replace(os.sep, "/")
