"""External, two-key custody for the Bellman proposal. Never holds a signing key."""

from __future__ import annotations

import base64
import json
import os
import platform
import subprocess
import sys
from hashlib import sha256
from importlib.metadata import distribution
from pathlib import Path
from tempfile import TemporaryDirectory

from bench import apex_eval
from bench import ledger_study as ledger
from bench.night_eval_stats import Row
from bench.v4 import confirmation, coordinator, screen
from bench.v4.assurance97 import terminal
from bench.v4.reports import archive

require = coordinator.require
DOMAIN = "arci-bellman-5-assurance-v1"
GATE2 = "9b4f9a02660aadc02500aa3897efb6c45c7c1663"
ROOT = screen.HERE.parents[1]
HERE = Path(__file__).parent


def read(path: Path) -> bytes:
    archive.absolute(path)
    stamp = archive.identity(path.lstat())
    require(0 < stamp.size <= 16 * 1024 * 1024, "invalid custody file size")
    return archive.read_file(path, stamp)


def record(path: Path) -> Row:
    raw = read(path)
    data = json.loads(raw.decode("ascii"))
    require(type(data) is dict and raw == ledger.encode(data) + b"\n", "noncanonical custody file")
    return data


def _key(path: Path) -> bytes:
    line = read(path).strip()
    require(b"\n" not in line and b"\r" not in line, "expected one public key")
    fields = line.split()
    require(len(fields) >= 2 and fields[0] == b"ssh-ed25519", "expected Ed25519 public key")
    raw = base64.b64decode(fields[1], validate=True)
    require(
        len(raw) == 51 and raw[:19] == b"\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20",
        "invalid public key",
    )
    return fields[0] + b" " + base64.b64encode(raw)


class Trust:
    """Key paths must come from the independent operator, outside the run bundle."""

    def __init__(self, owner: Path, observer: Path):
        self.keys = {"owner": _key(owner), "observer": _key(observer)}
        require(len(set(self.keys.values())) == 2, "same signer for both roles")

    def fingerprints(self) -> dict[str, str]:
        return {k: sha256(v).hexdigest() for k, v in self.keys.items()}

    def verify(self, path: Path, *, both: bool) -> Row:
        doc = record(path)
        for role in ("observer", "owner") if both else ("observer",):
            signature = read(path.with_name(path.name + "." + role + ".sig"))
            with TemporaryDirectory() as folder:
                signers = Path(folder) / "allowed"
                signers.write_bytes(role.encode() + b" " + self.keys[role] + b"\n")
                sig = Path(folder) / "signature"
                sig.write_bytes(signature)
                process = subprocess.run(
                    [
                        "ssh-keygen",
                        "-Y",
                        "verify",
                        "-f",
                        str(signers),
                        "-I",
                        role,
                        "-n",
                        DOMAIN,
                        "-s",
                        str(sig),
                    ],
                    input=ledger.encode(doc) + b"\n",
                    capture_output=True,
                    timeout=20,
                )
                require(process.returncode == 0, "invalid " + role + " signature")
        return doc


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", "--no-replace-objects", *args], cwd=ROOT, timeout=45)


def bundle() -> str:
    files = sorted(
        [
            *HERE.glob("*.py"),
            *HERE.glob("*.md"),
            *HERE.glob("operator/*.py"),
            *HERE.glob("operator/*.md"),
            *screen.HERE.glob("pilot/*.py"),
            screen.HERE / "reports/archive.py",
            screen.HERE / "QUALIFICATION.md",
            screen.HERE.parent / "frontier/validator-requirements.txt",
        ]
    )
    require(
        all(path.is_file() and not path.is_symlink() for path in files), "unsafe observer input"
    )
    return ledger.digest(
        {p.relative_to(ROOT).as_posix(): sha256(p.read_bytes()).hexdigest() for p in files}
    )


def _binaries(name: str) -> str:
    pkg = distribution(name)
    libs = {
        str(p): sha256(Path(str(pkg.locate_file(p))).read_bytes()).hexdigest()
        for p in pkg.files or []
        if ".so" in p.name or p.suffix in (".pyd", ".dll", ".dylib")
    }
    require(bool(libs), "missing numerical binary inventory")
    return ledger.digest(libs)


def cpu_family() -> str:
    if platform.system() != "Linux":
        return platform.processor()
    cpu = Path("/proc/cpuinfo").read_text().split("\n\n", 1)[0]
    identity = [
        line
        for line in cpu.splitlines()
        if line.split(":")[0].strip()
        in (
            "vendor_id",
            "cpu family",
            "model",
            "model name",
            "stepping",
            "flags",
            "Features",
            "CPU implementer",
            "CPU part",
        )
    ]
    require(bool(identity), "unidentified validator CPU")
    return ledger.digest(identity)


def validator_runtime(registered: Row) -> Row:
    """Measure the installed validator using the ledger registration's zlib exception."""
    measured = apex_eval.runtime()
    del measured["zlib"]
    require(ledger.encode(measured) == ledger.encode(registered), "validator runtime drift")
    return measured


def preflight() -> Row:
    require(git("rev-parse", "--is-shallow-repository").strip() == b"false", "need full history")
    gate = git("show", GATE2 + ":plan/exec/v2/study/gate-2/HASHES.sha256")
    env = ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")
    require(all(os.environ.get(k) == "1" for k in env), "set BLAS and OpenMP threads to 1")
    parent = record((screen.HERE / "evidence/registration.json").resolve())
    require(
        ledger.digest(parent["protocol"]) == parent["registration"] == archive.PARENT,
        "wrong parent",
    )
    runtime = validator_runtime(parent["protocol"]["runtime"])
    for name, digest in parent["protocol"]["inputs"].items():
        require(
            sha256((screen.HERE / name).read_bytes()).hexdigest() == digest, "screen input changed"
        )
    require(
        sha256((screen.HERE / "CONFIRMATION.md").read_bytes()).hexdigest() == archive.CONFIRMATION,
        "confirmation design changed",
    )
    require(
        ledger.digest(record((screen.HERE / "evidence/result.json").resolve()))
        == archive.SCREEN_RESULT,
        "unexpected screen receipt",
    )
    terminal.check_policy()
    require(terminal.check() == 30816, "terminal dispatch")
    smoke = confirmation.smoke()
    require(smoke["domain"] == confirmation.SMOKE and smoke["campaigns"] == 129, "wrong smoke")
    return dict(
        domain=DOMAIN + "/preflight",
        observer=bundle(),
        gate2=GATE2,
        gate2_index=sha256(gate).hexdigest(),
        runtime=runtime,
        system=platform.system(),
        machine=platform.machine(),
        python=sha256(Path(sys.executable).read_bytes()).hexdigest(),
        cpu=cpu_family(),
        binaries={name: _binaries(name) for name in ("numpy", "scipy")},
        block=terminal.BLOCK_SHA256,
        actions=terminal.ACTIONS_SHA256,
        terminal=30816,
        screen=archive.SCREEN_RESULT,
        smoke=smoke,
        qualified=False,
        live_authorized=False,
    )
