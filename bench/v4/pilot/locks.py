"""Bind the exact v4 policy and passing studies without running any simulations."""

from __future__ import annotations

import gzip
import json
import re
from pathlib import Path

from arci.hashing import hash_bytes
from bench import ledger_study as ledger
from bench import low_study
from bench.frontier import selection, study
from bench.frontier.pilot import replay as predecessor
from bench.night_eval_stats import Row
from bench.v4 import confirmation, control, coordinator, rehearsal, screen

PARSER_SHA256 = "cc77c32e434b404630661eadd9c49af70100f56376fc6eea8397a91010429b18"


def _commit(value: str) -> bool:
    return (
        type(value) is str and value != "0" * 40 and re.fullmatch("[a-f0-9]{40}", value) is not None
    )


def read(path: Path, digest: str | None = None) -> bytes:
    if path.is_symlink() or not path.is_file() or path.parent.is_symlink():
        raise ValueError("missing or redirected input")
    raw = path.read_bytes()
    if digest is not None and digest != hash_bytes(raw):
        raise ValueError("private input digest mismatch")
    return raw


def _record(path: Path) -> Row:
    """Coordinator results pin canonical JSON before gzip. Reject duplicate keys."""
    body = read(path)
    body = gzip.decompress(body) if path.suffix == ".gz" else body.replace(b"\r\n", b"\n")
    doc: Row = json.loads(body)
    if type(doc) is not dict or body != ledger.encode(doc) + b"\n":
        raise ValueError("noncanonical study record")
    return doc


def _screen(parent: Row) -> None:
    """Check the executing source inventory. Numerical refitting stays with screen.audit."""
    p = parent["protocol"]
    screen.scheduled(p["round"])
    predecessor.check_reference()
    here = screen.HERE
    if rehearsal.hash_input(here.parent / "frontier/pilot/replay.py") != PARSER_SHA256:
        raise ValueError("changed paid snapshot parser")
    old = selection.read(here.parent / "frontier/evidence/selection_lock.json")
    planning = selection.read(here / "planning.json")
    sources = [*here.glob("*.py"), here / "block.bin", here / "SCREEN.md", here / "planning.json"]
    grid = {name: study.roster(name) for name in selection.SIZES}
    expected = dict(
        domain=screen.DOMAIN,
        stage="selection",
        round=p["round"],
        parent=predecessor.REFERENCE,
        runtime=old["protocol"]["runtime"],
        inputs={path.name: rehearsal.hash_input(path) for path in sources},
        campaign_law=ledger.digest(grid),
        sizes=selection.SIZES,
        campaigns=screen.GOAL,
        candidate="bellman-5",
        settings=control.Variant(100, True, True, True)._asdict(),
        gate=5,
        operating_characteristics=planning["rehearsal"],
        qualified=False,
        live_authorized=False,
    )
    if not planning["rehearsal"]["projected_screen_subset"] or ledger.encode(
        parent
    ) != ledger.encode(dict(protocol=expected, registration=ledger.digest(expected))):
        raise ValueError("changed v4 selection lock or inputs")


def check(evidence: Path, *, policy_sha256: str, report_sha256: str) -> None:
    """Check externally attested digests and recompute arithmetic, not provenance."""
    if evidence.is_symlink():
        raise ValueError("redirected evidence")
    folder = evidence / "confirmation"
    lock = _record(folder / "registration.json")
    p = lock["protocol"]
    if (
        not coordinator.hexadecimal(policy_sha256)
        or ledger.digest(p) != policy_sha256
        or lock["registration"] != policy_sha256
        or lock.keys() != {"protocol", "registration"}
    ):
        raise ValueError("wrong v4 confirmation registration")
    parent = _record(evidence / "registration.json")
    _screen(parent)
    decision = _record(evidence / "result.json")
    coordinator.successor(parent, decision, p["screen_result"], p["round"])
    if (
        decision.keys()
        != {
            "domain",
            "registration",
            "commit",
            "stage",
            "capture_sha256",
            "seed",
            "studies",
            "failures",
            "selected",
            "qualified",
            "live_authorized",
        }
        or not _commit(decision["commit"])
        or not coordinator.hexadecimal(decision["capture_sha256"])
        or selection.assess(decision["studies"])
    ):
        raise ValueError("failed v4 selection")
    selection_inputs = parent["protocol"]["inputs"]
    expected = dict(
        domain=coordinator.DOMAIN,
        stage="confirmation",
        round=p["round"],
        parent=parent["registration"],
        screen_result=ledger.digest(decision),
        inputs={
            **selection_inputs,
            "CONFIRMATION.md": rehearsal.hash_input(screen.HERE / "CONFIRMATION.md"),
        },
        runtime=parent["protocol"]["runtime"],
        policy="bellman-5",
        gate=5,
        roster=confirmation.ROSTER,
        counts=low_study.COUNTS,
        shard=low_study.SHARD,
        block=ledger.BLOCK,
        campaigns=confirmation.TOTAL,
        tape_domain=confirmation.DOMAIN,
        qualified=False,
        live_authorized=False,
    )
    if ledger.encode(p) != ledger.encode(expected):
        raise ValueError("changed v4 confirmation scope")

    report = _record(folder / "result.json.gz")
    if report.keys() != {"proof", "replay"} or ledger.digest(report) != report_sha256:
        raise ValueError("wrong independently reviewed confirmation report")
    proof, result = report["proof"], report["replay"]
    if (
        proof.keys()
        != {
            "domain",
            "registration",
            "commit",
            "seed",
            "capture_sha256",
            "screen_result",
        }
        or result.keys()
        != {
            "domain",
            "policy",
            "seed",
            "tapes",
            "orders",
            "campaigns",
            "results",
            "checks",
            "simulation_pass",
            "qualified",
            "live_authorized",
            "eligible_for_ci",
        }
        or proof["domain"] != coordinator.DOMAIN
        or proof["registration"] != policy_sha256
        or proof["screen_result"] != p["screen_result"]
        or not _commit(proof["commit"])
        or proof["commit"] == decision["commit"]
        or proof["capture_sha256"] == decision["capture_sha256"]
        or not all(
            coordinator.hexadecimal(value)
            for value in (
                proof["capture_sha256"],
                proof["seed"],
                decision["seed"],
                result["tapes"],
                result["orders"],
            )
        )
        or proof["seed"] in (decision["seed"], ledger.digest(confirmation.SMOKE))
        or result["seed"] != proof["seed"]
        or result["domain"] != confirmation.DOMAIN
        or result["policy"] != "bellman-5"
        or type(result["campaigns"]) is not int
        or result["campaigns"] != confirmation.TOTAL
        or result["simulation_pass"] is not True
        or result["qualified"] is not False
        or result["eligible_for_ci"] is not False
        or result["live_authorized"] is not False
    ):
        raise ValueError("failed or unrelated v4 confirmation")
    flags = confirmation.audit(result["results"])
    if (
        not flags
        or not all(flags.values())
        or ledger.encode(flags) != ledger.encode(result["checks"])
    ):
        raise ValueError("failed or inconsistent v4 confirmation gates")
