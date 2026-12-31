"""Put the pinned Lean and the pinned packages into this folder. check.sh runs this first.

    python -m bench.random_cases.lean.bootstrap

Lean is one archive with a known SHA-256. The packages are the Git commits of lake-manifest.json,
and check.sh builds them from source. Only ProofWidgets comes built, because its JavaScript needs
npm. Its archive has a known SHA-256 too. What is already here is checked and not fetched again.
"""

from __future__ import annotations

import hashlib
import json
import platform
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORK = ROOT / ".work"
TOOLS = ROOT / ".tools"
LEAN_VERSION = "4.19.0"
LEAN_COMMIT = "6caaee842e94"
LEAN_SHA256 = "6fe3ce97a58f44e2b3567d455b994eacec5bfe9ae7774f2a573444480ba813fe"
LEAN_URL = (
    f"https://github.com/leanprover/lean4/releases/download/v{LEAN_VERSION}/"
    f"lean-{LEAN_VERSION}-linux.tar.zst"
)
# https://github.com/leanprover-community/ProofWidgets4/releases, for the tag in lake-manifest.json
WIDGETS_SHA256 = "fc6fa33a1272b7e2ec38a2b6427ea7645557e79a9338828ace91bf7403449f8e"


def digest(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def output(*args: object) -> str:
    return subprocess.check_output([str(arg) for arg in args], text=True).strip()


def command(*args: object) -> None:
    subprocess.run([str(arg) for arg in args], check=True)


def install_lean() -> None:
    if platform.system() != "Linux" or platform.machine() != "x86_64":
        raise SystemExit("the pinned Lean is for Linux on x86-64")
    if (ROOT / "lean-toolchain").read_text().strip() != f"leanprover/lean4:v{LEAN_VERSION}":
        raise SystemExit("lean-toolchain names another Lean than this script")
    if not TOOLS.exists():
        if not shutil.which("zstd"):
            raise SystemExit("zstd is needed to unpack Lean, for example: apt-get install zstd")
        WORK.mkdir(exist_ok=True)
        archive, unpacked = WORK / "lean.tar.zst", WORK / "lean"
        if not archive.exists() or digest(archive) != LEAN_SHA256:
            print(f"Downloading Lean {LEAN_VERSION}", flush=True)
            command("curl", "-fsSL", "--retry", "4", "-o", archive, LEAN_URL)
        if digest(archive) != LEAN_SHA256:
            raise SystemExit(f"{archive} does not have the pinned SHA-256")
        shutil.rmtree(unpacked, ignore_errors=True)
        unpacked.mkdir()
        command("tar", "--strip-components=1", "-C", unpacked, "--zstd", "-xf", archive)
        unpacked.rename(TOOLS)  # only a complete copy gets this name
        archive.unlink()
    version = output(TOOLS / "bin" / "lean", "--version")
    if f"version {LEAN_VERSION}," not in version or LEAN_COMMIT not in version:
        raise SystemExit(f"{TOOLS} holds another Lean, {version}: delete it and run this again")
    print(version, flush=True)


def checkout(directory: Path, url: str, commit: str, tag: str | None = None) -> None:
    """Fetch one commit into an empty folder, or check that it is there without changes."""
    # With its own .git named, a broken folder never leads Git to the repository around it.
    git = ("git", f"--git-dir={directory / '.git'}", f"--work-tree={directory}")
    files = {path.name for path in directory.iterdir()} if directory.exists() else set[str]()
    if files and ".git" not in files:
        raise SystemExit(f"{directory} is not a Git checkout")
    head = [*git, "rev-parse", "--verify", "-q", "HEAD"]
    if not files or subprocess.run(head, capture_output=True).returncode:
        if files - {".git"}:
            raise SystemExit(f"{directory} is incomplete: delete it and run this again")
        # A new folder, or a download that broke off. Git may have left a lock, so start again.
        shutil.rmtree(directory, ignore_errors=True)
        command("git", "init", "-q", directory)
        print(f"Fetching {directory.name} at {commit}", flush=True)
        command(*git, "config", "remote.origin.url", url)
        spec = f"refs/tags/{tag}:refs/tags/{tag}" if tag else commit
        command(*git, "fetch", "--quiet", "--depth=1", "--no-tags", url, spec)
        if output(*git, "rev-parse", "FETCH_HEAD^{commit}") != commit:
            raise SystemExit(f"{url} gave another commit than {commit}")
        command(*git, "checkout", "-q", "--detach", commit)
    if output(*git, "rev-parse", "HEAD") != commit:
        raise SystemExit(f"{directory} is not at {commit}: delete it and run this again")
    if output(*git, "status", "--porcelain", "--untracked-files=no"):
        raise SystemExit(f"{directory} has changed files")


def packages() -> None:
    manifest = json.loads((ROOT / "lake-manifest.json").read_text())
    for package in manifest["packages"]:
        name, commit = package["name"], package["rev"]
        # Lake finds the archive of this package by its tag.
        tag = package["inputRev"] if name == "proofwidgets" else None
        checkout(ROOT / manifest["packagesDir"] / name, package["url"], commit, tag)
        print(f"{name} {commit}", flush=True)
    archive = ROOT / manifest["packagesDir"] / "proofwidgets/.lake/ProofWidgets4.tar.gz"
    if archive.exists() and digest(archive) != WIDGETS_SHA256:
        archive.unlink()  # a download that broke off
    # Lake fetches the archive and unpacks it. Nothing has used it before this check. Lake does not
    # notice if it was stopped while it unpacked, so the checked archive is unpacked here once more.
    subprocess.run([TOOLS / "bin" / "lake", "build", "proofwidgets:release"], cwd=ROOT, check=True)
    if digest(archive) != WIDGETS_SHA256:
        raise SystemExit(f"{archive} does not have the pinned SHA-256")
    unpacked = archive.parent / "build"
    shutil.rmtree(unpacked, ignore_errors=True)
    unpacked.mkdir()
    command("tar", "-C", unpacked, "-xzf", archive)


if __name__ == "__main__":
    install_lean()
    packages()
