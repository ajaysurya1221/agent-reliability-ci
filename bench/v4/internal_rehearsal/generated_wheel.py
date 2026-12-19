"""Isolated POSIX wheel worker. The parent chooses only a temporary test directory."""

from __future__ import annotations

import os
import shlex
import sys
from contextlib import redirect_stdout
from importlib import import_module
from importlib.metadata import distribution
from io import StringIO
from pathlib import Path
from zipfile import ZipFile

import arci
from arci.cli import main as cli
from arci.hashing import canonical_json, hash_bytes, hash_record
from arci.launch_ledger import POLICY, check_windows

if __name__ == "__main__":
    # -I first binds arci to the installed wheel. Only then expose research bench modules.
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from bench.frontier import shadow
from bench.frontier.shadow_workload import roster

DOMAIN = "arci/internal-generated-rehearsal/1"
SEED = hash_bytes(DOMAIN.encode())
TABLES = "eb59579b54debcf9381e6b360c8915f333f7d74095838456ddb87f3f31eccafb"
AGENT = Path(__file__).with_name("generated_agent.py").resolve()


def templates(python: Path, root: Path) -> tuple[str, str, str]:
    def command(variant: str) -> str:
        return shlex.join(
            [str(python), "-IB", str(AGENT), str(root / "current.json"), variant, "{out}"]
        )

    return command("old"), command("new"), command("control")


def _installed(wheel: Path | None) -> None:
    package = Path(arci.__file__).resolve().parent
    installed = distribution("agent-reliability-ci").locate_file("arci")
    if os.name != "posix" or not sys.flags.isolated or package != Path(str(installed)).resolve():
        raise ValueError("use an isolated POSIX installation")
    if import_module("arci.low_rule").TABLES_SHA256 != TABLES:
        raise ValueError("unexpected installed tables")
    if wheel is not None:
        with ZipFile(wheel) as z:
            files = {p.relative_to(package.parent).as_posix() for p in package.rglob("*.py")}
            expected = {n for n in z.namelist() if n.startswith("arci/") and n.endswith(".py")}
            if files != expected or any(
                (package.parent / n).read_bytes() != z.read(n) for n in files
            ):
                raise ValueError("installed source differs from wheel")


def _audit(cfg: shadow.Config, n: int, first: str | None, index_digest: str) -> str:
    """Use the installed full-report verifier, with no independent PASS credential."""
    root = Path.cwd()
    index = root / f"index{n}.json"
    raw = index.read_bytes()
    review = root / "internal.json"
    marker = hash_bytes(review.read_bytes())
    if hash_bytes(raw) != index_digest:
        raise ValueError("index drift")
    archive = shadow.Archive.model_validate_json(raw, strict=True)
    registration = shadow.quote(cfg)
    if (
        archive.review_sha256 != marker
        or archive.registration_sha256 != registration.registration_sha256
        or any(registration.shortfall.values())
        or len(archive.entries) != n
        or (n == 80 and archive.checkpoint(64) != first)
    ):
        raise ValueError("invalid generated checkpoint")
    try:
        shadow.audit(cfg, review, marker, index, index_digest, shadow_checkpoint_sha256=first)
    except ValueError:
        pass  # An internal record must never pass as an independent review.
    else:
        raise ValueError("internal record accepted as qualification")
    balance = 0
    head = hash_record(dict(stream=cfg.stream, policy=POLICY))
    journals: set[str] = set()
    seen: set[str] = set()
    last = None
    for i, (slot, entry) in enumerate(zip(roster(cfg.seed)[:n], archive.entries, strict=True), 1):
        shadow.check_receipt(entry, slot, cfg.stream, i, head, balance)
        cost = shadow.check_metering(entry, slot.n, "openai", cfg.prices["openai"], journals)
        when = shadow.replay_campaign(root, slot, cfg, entry)
        receipt = entry.receipt
        if cost or receipt.manifest_sha256 in seen or (last is not None and when <= last):
            raise ValueError("unreconciled campaign")
        last = when
        seen.add(receipt.manifest_sha256)
        head, balance = receipt.sha256, receipt.balance
    check_windows(e.receipt.charged for e in archive.entries)
    if archive.head_sha256 != head:
        raise ValueError("wheel replay differs from archive")
    return archive.checkpoint(n)


def _emit(value: object) -> None:
    print(canonical_json(value).decode(), flush=True)


def main() -> None:
    _installed(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
    if any(Path.cwd().iterdir()):
        raise ValueError("empty disposable workspace required")
    store = import_module("arci.launch_store")
    root = Path.cwd()
    db = root / "ledger.db"
    state = store.init(db)
    _emit(state)
    if input() != "init":
        raise ValueError("expected setup")
    config = shadow.Config.model_validate_json((root / "config.json").read_bytes(), strict=True)
    if config.seed != SEED or config.stream != state["stream"]:
        raise ValueError("wrong synthetic stream")
    with redirect_stdout(StringIO()):
        if cli(
            ["ledger", "enroll-low", "--ledger", str(db), "--registration", str(root / "pins.json")]
        ):
            raise ValueError("test stream unavailable")
    baseline, changed, control = templates(Path(sys.executable), root)
    first = None
    for i, slot in enumerate(roster(SEED), 1):
        if input() != f"run {i}":
            raise ValueError("unexpected campaign")
        with redirect_stdout(StringIO()) as transcript:
            code = cli(
                [
                    "check-change",
                    "--baseline",
                    baseline,
                    "--candidate",
                    control if slot.control else changed,
                    "--format",
                    "jsonl",
                    "--provenance",
                    "--rule",
                    "low-disagreement",
                    "--margin",
                    "1/50" if slot.points == 2 else "3/100",
                    "--ledger",
                    str(db),
                    "--campaign-id",
                    slot.campaign_id,
                    "--out-dir",
                    str(root / slot.campaign_id),
                ]
            )
        if code not in (0, 1, 2):
            raise ValueError(f"synthetic campaign {i} failed: {transcript.getvalue()}")
        _emit(dict(receipt=store.receipt(db, slot.campaign_id), exit_code=code))
        if i in (64, 80):
            digest = input()
            first = _audit(config, i, first, digest)
            _emit(dict(checkpoint=first, ledger=store.verify(db)))


if __name__ == "__main__":
    main()
