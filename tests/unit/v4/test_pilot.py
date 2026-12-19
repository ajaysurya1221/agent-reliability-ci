"""Synthetic sealed histories only. No study draws, real identities or provider calls."""

from __future__ import annotations

import gzip
import json
import os
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import pytest

from arci.change_manifest import ManifestCheck, verify_manifest, write_manifest
from arci.hashing import canonical_json, hash_bytes, hash_record
from arci.launch_ledger import POLICY, limit
from arci.suite_schedule import arm_order
from bench import ledger_study as ledger
from bench.frontier import online, selection, shadow
from bench.frontier.pilot import replay as previous
from bench.frontier.shadow_workload import FAMILIES, Slot, roster
from bench.ledger_policy import BLOCK, INC, PASS
from bench.sparse_arrays import Design
from bench.v4 import budget, confirmation, control, coordinator, scalar, screen
from bench.v4.pilot import locks, replay

FUNDS = budget.Config(
    profile="compact",
    openai_available=40_000_000,
    prior_spend=0,
    input_per_million=125_000,
    output_per_million=500_000,
    per_request_fee=0,
    fixed_fees=0,
    tax_bps=0,
    evidence_sha256="e" * 64,
)
PRICE = shadow.Price(
    balance=FUNDS.openai_available,
    input_per_million=FUNDS.input_per_million,
    output_per_million=FUNDS.output_per_million,
    per_request_fees=0,
    max_input=256,
    max_output=48,
    max_requests_per_task=1,
)
CONFIG = shadow.Config(
    seed="2" * 64,
    stream="3" * 64,
    policy_sha256="a" * 64,
    runner_sha256="4" * 64,
    baseline_sha256=hash_bytes(b"baseline"),
    candidate_sha256=hash_bytes(b"changed"),
    control_sha256=hash_bytes(b"control"),
    providers=dict.fromkeys(FAMILIES, "openai"),
    prices={"openai": PRICE},
)
QUOTE = str(budget.quote(FUNDS)["sha256"])


def _write(path: Path, data: object) -> str:
    raw = canonical_json(data)
    path.write_bytes(raw)
    return hash_bytes(raw)


def _record(path: Path, data: object) -> str:
    raw = ledger.encode(data) + b"\n"
    path.write_bytes(gzip.compress(raw) if path.suffix == ".gz" else raw)
    return ledger.digest(data)


def test_v4_policy_inputs_and_gate_chain(tmp_path: Path) -> None:
    """Check the real schemas with stubbed numerical refits and study results."""
    folder = tmp_path / "confirmation"
    folder.mkdir()
    with pytest.raises(ValueError, match="missing"):
        locks.check(tmp_path, policy_sha256=previous.REFERENCE, report_sha256="6" * 64)
    old = selection.read(screen.HERE.parent / "frontier/evidence/selection_lock.json")
    # Historical synthetic round numbers and no beacon. Never publish these test fixtures.
    raw = control.packed()
    with (
        patch.object(selection, "lock", return_value=old),
        patch.object(control, "fit", side_effect=[raw, b""]),
    ):
        parent = screen.make_lock(screen.PREVIOUS_ROUND + 1)
    _record(tmp_path / "registration.json", parent)
    chosen = dict(
        domain=screen.DOMAIN,
        registration=parent["registration"],
        commit="c" * 40,
        capture_sha256="d" * 64,
        stage="selection",
        seed="9" * 64,
        failures=[],
        selected="bellman-5",
        studies={},
        qualified=False,
        live_authorized=False,
    )
    selected = _record(tmp_path / "result.json", chosen)
    with patch.object(screen, "run_screen", return_value=0):
        lock = coordinator.lock(tmp_path, tmp_path, selected, screen.PREVIOUS_ROUND + 2)
    policy = lock["registration"]
    _record(folder / "registration.json", lock)
    proof = dict(
        domain=coordinator.DOMAIN,
        registration=policy,
        commit="a" * 40,
        seed="8" * 64,
        capture_sha256="b" * 64,
        screen_result=selected,
    )
    flags = dict(guards=True)
    summary = dict(
        domain=confirmation.DOMAIN,
        policy="bellman-5",
        seed=proof["seed"],
        tapes="1" * 64,
        orders="2" * 64,
        campaigns=confirmation.TOTAL,
        results={},
        checks=flags,
        simulation_pass=True,
        eligible_for_ci=False,
        qualified=False,
        live_authorized=False,
    )
    target = folder / "result.json.gz"
    digest = _record(target, dict(proof=proof, replay=summary))

    def check(pin: str = policy, report: str = digest) -> None:
        locks.check(tmp_path, policy_sha256=pin, report_sha256=report)

    with (
        patch.object(selection, "assess", return_value=[]) as assess,
        patch.object(confirmation, "audit", return_value=flags) as audit,
    ):
        check()
        assess.assert_called_once_with({})
        audit.assert_called_once_with({})
        for wrong in (previous.REFERENCE, parent["registration"]):
            with pytest.raises(ValueError, match="registration"):
                check(wrong)
        with pytest.raises(ValueError, match="report"):
            check(report="3" * 64)
        assess.return_value = ["miss"]
        with pytest.raises(ValueError, match="selection"):
            check()
        assess.return_value = []
        audit.return_value = dict(guards=False)
        with pytest.raises(ValueError, match="gates"):
            check()
        audit.return_value = flags
        for change in (
            dict(commit=chosen["commit"]),
            dict(capture_sha256=chosen["capture_sha256"]),
            dict(registration=parent["registration"]),
        ):
            bad = _record(target, dict(proof={**proof, **change}, replay=summary))
            with pytest.raises(ValueError, match="confirmation"):
                check(report=bad)
        for change in (
            dict(simulation_pass=False),
            dict(campaigns=129),
            dict(qualified=True),
            dict(eligible_for_ci=True),
            dict(policy="hybrid"),
            dict(checks={"guards": 1}),
            dict(live_authorized=True),
        ):
            bad = _record(target, dict(proof=proof, replay={**summary, **change}))
            with pytest.raises(ValueError, match="confirmation"):
                check(report=bad)
        changed = dict(lock["protocol"], gate=4)
        pin = ledger.digest(changed)
        _record(folder / "registration.json", dict(protocol=changed, registration=pin))
        with pytest.raises(ValueError, match="scope"):
            check(pin)
        _record(folder / "registration.json", lock)
        parent["protocol"]["inputs"]["scalar.py"] = "a" * 64
        parent["registration"] = ledger.digest(parent["protocol"])
        _record(tmp_path / "registration.json", parent)
        with pytest.raises(ValueError, match="selection lock"):
            check()
        (folder / "registration.json").write_bytes(b'{"x":4,"x":4}\n')
        with pytest.raises(ValueError, match="canonical"):
            check()


@dataclass
class History:
    root: Path
    states: list[replay.State]
    entries: list[shadow.Entry]
    manifests: dict[str, ManifestCheck]
    review_sha256: str

    def index(self, n: int) -> shadow.Archive:
        return shadow.Archive(
            registration_sha256=self.states[0].registration_sha256,
            review_sha256=self.review_sha256,
            head_sha256=self.entries[n - 1].receipt.sha256,
            entries=self.entries[:n],
        )

    def pins(self, n: int) -> replay.Pins:
        index = self.index(n)
        return replay.Pins(
            registration_sha256=index.registration_sha256,
            quote_sha256=QUOTE,
            review_sha256=self.review_sha256,
            index_sha256=_write(self.root / "index", index.model_dump()),
            closing_state_sha256=self.states[n].digest(),
            shadow_checkpoint_sha256=index.checkpoint(64) if n == 80 else None,
            shadow_state_sha256=self.states[64].digest() if n == 80 else None,
        )

    def replay(self, pins: replay.Pins, funds: budget.Config = FUNDS) -> tuple[replay.State, ...]:
        return replay.replay(CONFIG, funds, self.root / "review", self.root / "index", pins)


def _seal(root: Path, manifest: ManifestCheck) -> str:
    if os.name != "posix":
        return hash_record({k: hash_bytes(v) for k, v in manifest.evidence.items()})
    root.mkdir()
    for name, body in manifest.evidence.items():
        (root / name).parent.mkdir(exist_ok=True)
        (root / name).write_bytes(body)
    transcript = root / "verdict.txt"
    transcript.write_bytes((manifest.verdict_line + "\n").encode())
    digest = write_manifest(
        root, verdict_line=manifest.verdict_line, stop_reason=manifest.stop_reason
    )
    transcript.write_bytes(transcript.read_bytes() + (digest + "\n").encode())
    return digest


def _rows(i: int, slot: Slot) -> list[list[tuple[int, int]]]:
    if i == 15:
        assert (slot.n, slot.points) == (200, 2)
        return [[(1, 0)] * 7 + [(0, 1)] * 2 + [(1, 1)] * 191] * 20
    if i == 63:
        return [[(1, 0)] * slot.n] * 20
    changes = {1: 1, 2: 15, 59: 1, 61: 15}.get(i, 0)
    rows = [[(1, 1)] * slot.n] * 20
    rows[1] = [(0, 0)] * changes + [(1, 1)] * (slot.n - changes)
    return rows


def _campaign(data: History, stream: scalar.Stream, i: int, slot: Slot) -> None:
    before = data.states[-1]
    rows = _rows(i, slot)
    result = stream.step(Design(slot.family, slot.n, slot.points), rows)
    verdict, code = {PASS: ("PASS", 0), INC: ("INCONCLUSIVE", 2), BLOCK: ("BLOCK", 1)}[result.code]
    rule = f"{i:064x}"
    order = [list(arm_order(rule, 0, t)) for t in range(1, 21)]
    tasks = sorted(t.identifier for t in slot.tasks())
    plan = dict(
        rule="low-disagreement",
        policy_sha256=CONFIG.policy_sha256,
        quote_sha256=QUOTE,
        opening_state_sha256=before.digest(),
        previous_receipt_sha256=before.previous_receipt_sha256,
        opening_credit=before.credit,
        route=before.route(),
        max_rounds=20,
        budget={"max_launches": str(limit(before.credit))},
        format="jsonl",
        cluster="none",
        margin=f"{slot.points}/100",
        rule_sha256=rule,
        arm_order=order,
        tasks=tasks,
        baseline="baseline",
        candidate="control" if slot.control else "changed",
    )
    stamp = datetime(2020, 1, 1, tzinfo=UTC) + timedelta(hours=i)
    files = {
        "plan.json": canonical_json(plan),
        "rule.sha256": rule.encode(),
        "provenance.json": canonical_json(dict(started_at=stamp.isoformat())),
    }
    success = [canonical_json(dict(task_id=t, outcome="pass")) for t in tasks]
    failure = [r.replace(b"pass", b"fail") for r in success]
    dispatches: list[shadow.Dispatch] = []
    rounds = (result.launches - 1) // 2
    for t in range(rounds + 1):
        path = f"round-{t:03d}" if t else "discovery"
        if t:
            files[f"{path}/decision.json"] = canonical_json(
                dict(
                    last_round_evaluated=t,
                    verdict=verdict if t == rounds else "INCONCLUSIVE",
                    exit_code=code if t == rounds else 2,
                )
            )
        for arm in order[t - 1] if t else ["baseline"]:
            # Discovery is deliberately unrelated. Reverse candidate order to test ID alignment.
            lines = [
                success[k] if t and rows[t - 1][k][int(arm == "candidate")] else failure[k]
                for k in range(slot.n)
            ]
            body = b"\n".join(reversed(lines) if arm == "candidate" else lines)
            files[f"{path}/{arm}.snapshot.jsonl"] = body + b"\n"
            files[f"{path}/{arm}.exit"] = b"0\n"
            dispatches.append(
                shadow.Dispatch(
                    provider="openai",
                    arm="baseline" if arm == "baseline" else "candidate",
                    input_tokens=slot.n,
                    output_tokens=slot.n,
                    requests=slot.n,
                    paid=slot.n,
                    journal_sha256=f"{i * 100 + len(dispatches):064x}",
                )
            )
    manifest = ManifestCheck(
        f"VERDICT: {verdict} (exit {code})",
        "futility" if code == 2 else "crossing",
        {},
        {},
        files,
    )
    data.manifests[slot.campaign_id] = manifest
    fields = dict(
        stream=CONFIG.stream,
        policy=POLICY,
        sequence=i,
        campaign_sha256=hash_record(dict(campaign_id=slot.campaign_id)),
        opening=before.credit,
        limit=limit(before.credit),
        attempts=result.launches,
        verdict=verdict,
        manifest_sha256=_seal(data.root / slot.campaign_id, manifest),
        charged=result.launches,
        balance=stream.credit,
        previous_sha256=before.previous_receipt_sha256,
    )
    receipt = shadow.Receipt.model_validate(dict(**fields, sha256=hash_record(fields)), strict=True)
    data.entries.append(shadow.Entry(receipt=receipt, exit_code=code, dispatches=dispatches))
    data.states.append(
        replay.State(
            before.registration_sha256,
            receipt.sha256,
            i,
            stream.credit,
            tuple(stream.history),
            tuple(stream.stable),
        )
    )


@pytest.fixture(scope="module")
def history(tmp_path_factory: pytest.TempPathFactory) -> History:
    root = tmp_path_factory.mktemp("offline-bellman")
    registration = shadow.quote(CONFIG).registration_sha256
    review = shadow.Review(
        registration_sha256=registration,
        offline_qualification_sha256="6" * 64,
        ledger_shadow_sha256="7" * 64,
        runner_rehearsal_sha256="8" * 64,
        independent_review="PASS",
    )
    genesis = replay.State(registration, hash_record(dict(stream=CONFIG.stream, policy=POLICY)))
    data = History(root, [genesis], [], {}, _write(root / "review", review.model_dump()))
    stream = scalar.Stream(control.OPTIONS["bellman"], gate=5)
    for i, slot in enumerate(roster(CONFIG.seed), 1):
        _campaign(data, stream, i, slot)
    return data


def test_replay_paid_prefixes(history: History, monkeypatch: pytest.MonkeyPatch) -> None:
    def verify(path: Path, *, expected_sha256: str) -> ManifestCheck:
        manifest = history.manifests[path.name]
        assert expected_sha256 == hash_record(
            {k: hash_bytes(v) for k, v in manifest.evidence.items()}
        )
        return manifest

    if os.name != "posix":
        monkeypatch.setattr(replay, "verify_manifest", verify)
    with patch.object(locks, "check") as check:
        for n in (64, 80):
            states = history.replay(history.pins(n))
            check.assert_called_with(
                coordinator.EVIDENCE,
                policy_sha256=CONFIG.policy_sha256,
                report_sha256="6" * 64,
            )
            assert states == tuple(history.states[: n + 1])
            assert [s.route() for s in states[:9]] == ["local"] * 2 + ["prior"] * 5 + [
                "local",
                "direct",
            ]
            assert states[1].quiet == (True,) and states[1].stable == (False,)
            assert not states[2].quiet[-1]
            assert len(states[n].quiet) == 16 and len(states[n].stable) == 56
            assert not states[63].quiet[-1] and not states[63].stable[-1]
            assert history.entries[62].receipt.attempts == 3
            assert history.entries[62].receipt.verdict == "BLOCK"
            assert history.entries[14].receipt.attempts == 11
            slot = roster(CONFIG.seed)[14]
            assert (
                online.run(
                    Design(slot.family, slot.n, slot.points), _rows(15, slot), 20, "direct"
                ).launches
                == 15
            )


def test_failed_commitments(history: History, monkeypatch: pytest.MonkeyPatch) -> None:
    def verify(path: Path, *, expected_sha256: str) -> ManifestCheck:
        return history.manifests[path.name]

    monkeypatch.setattr(replay, "verify_manifest", verify)
    with (
        patch.object(shadow, "quote", return_value=shadow.quote(CONFIG)),
        patch.object(locks, "check"),
    ):
        pins = history.pins(80)
        for field in (
            "closing_state_sha256",
            "registration_sha256",
            "index_sha256",
            "quote_sha256",
            "review_sha256",
            "shadow_checkpoint_sha256",
            "shadow_state_sha256",
        ):
            with pytest.raises(ValueError):
                history.replay(pins.model_copy(update={field: "d" * 64}))
        for field in ("shadow_checkpoint_sha256", "shadow_state_sha256"):
            with pytest.raises(ValueError, match="checkpoint"):
                history.replay(pins.model_copy(update={field: None}))
        empty = FUNDS.model_copy(update=dict(openai_available=0))
        with pytest.raises(ValueError, match="unfunded"):
            history.replay(
                pins.model_copy(update=dict(quote_sha256=budget.quote(empty)["sha256"])), empty
            )
        pins = history.pins(64)
        bad = history.index(64).model_copy(deep=True)
        bad.entries[0].dispatches[0] = (
            bad.entries[0].dispatches[0].model_copy(update=dict(requests=201))
        )
        raw = _write(history.root / "index", bad.model_dump())
        with pytest.raises(ValueError, match="provider usage"):
            history.replay(pins.model_copy(update=dict(index_sha256=raw)))


def test_corrupt_manifests(history: History, monkeypatch: pytest.MonkeyPatch) -> None:
    def verify(path: Path, *, expected_sha256: str) -> ManifestCheck:
        return history.manifests[path.name]

    monkeypatch.setattr(replay, "verify_manifest", verify)
    first, second = list(history.manifests.values())[:2]
    pins = history.pins(64)
    plan = json.loads(first.evidence["plan.json"])
    with (
        patch.object(shadow, "quote", return_value=shadow.quote(CONFIG)),
        patch.object(locks, "check"),
    ):
        for key, value in (
            ("opening_state_sha256", "a" * 64),
            ("previous_receipt_sha256", "b" * 64),
            ("opening_credit", False),
            ("route", "prior"),
            ("policy_sha256", previous.REFERENCE),
            ("quote_sha256", "4" * 64),
            ("budget", {"max_launches": "41"}),
            ("tasks", plan["tasks"][1:]),
            ("arm_order", plan["arm_order"][:-1]),
        ):
            with monkeypatch.context() as sub, pytest.raises(ValueError, match="opening state"):
                sub.setitem(first.evidence, "plan.json", canonical_json({**plan, key: value}))
                history.replay(pins)
        path = "round-001/candidate.snapshot.jsonl"
        paid = first.evidence[path]
        for name, body in (
            ("round-020/baseline.snapshot.jsonl", paid),
            ("round-001/launch-failure.json", b"{}"),
            ("round-001/baseline.exit", b"75\n"),
            ("round-001/decision.json", first.evidence["round-002/decision.json"]),
            ("provenance.json", second.evidence["provenance.json"]),
            (path, paid + paid),
            (path, paid.replace(b"pass", b"error")),
            (path, paid.replace(b"pass", b"fail")),
        ):
            with monkeypatch.context() as sub, pytest.raises(ValueError):
                sub.setitem(first.evidence, name, body)
                history.replay(pins)
        with monkeypatch.context() as sub, pytest.raises(KeyError):
            sub.delitem(first.evidence, path)
            history.replay(pins)


def test_private_errors(
    history: History, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    path = tmp_path / "private"
    path.write_text('{"seed":"secret","seed":"different"}')
    argv = [str(path)] * 4
    for field, spec in replay.Pins.model_fields.items():
        if spec.is_required():
            argv.extend(["--" + field.replace("_", "-"), "a" * 64])
    assert replay.main(argv) == 3
    msg = capsys.readouterr().out
    assert "secret" not in msg and str(path) not in msg
    if os.name == "posix":
        root = tmp_path / "one"
        pin = _seal(root, next(iter(history.manifests.values())))
        (root / "round-001/candidate.snapshot.jsonl").write_bytes(b"tampered\n")
        with pytest.raises(ValueError):
            verify_manifest(root, expected_sha256=pin)
