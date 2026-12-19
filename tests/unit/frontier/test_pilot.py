"""Only synthetic scheduler snapshots exercise the history replay."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

import pytest

from arci.change_manifest import ManifestCheck, verify_manifest, write_manifest
from arci.hashing import canonical_json, hash_bytes, hash_record
from arci.launch_ledger import POLICY, limit
from arci.suite_schedule import arm_order
from bench.frontier import online, shadow
from bench.frontier.pilot import replay
from bench.frontier.shadow_workload import FAMILIES, roster
from bench.ledger_policy import INC, PASS
from bench.sparse_arrays import Design

CONFIG = shadow.Config(
    seed="2" * 64,
    stream="3" * 64,
    policy_sha256=replay.REFERENCE,
    runner_sha256="4" * 64,
    baseline_sha256=hash_bytes(b"baseline"),
    candidate_sha256=hash_bytes(b"changed"),
    control_sha256=hash_bytes(b"control"),
    providers=dict.fromkeys(FAMILIES, "openai"),
    prices={
        "openai": shadow.Price(
            balance=10**9,
            input_per_million=1,
            output_per_million=1,
            per_request_fees=1,
            max_input=100,
            max_output=100,
            max_requests_per_task=1,
        )
    },
)


@dataclass
class StreamFixture:
    root: Path
    states: list[replay.State]
    entries: list[shadow.Entry]
    manifests: dict[str, ManifestCheck]

    def index(self, n: int) -> shadow.Archive:
        return shadow.Archive(
            registration_sha256=self.states[0].registration_sha256,
            review_sha256="5" * 64,
            head_sha256=self.entries[n - 1].receipt.sha256,
            entries=self.entries[:n],
        )


def _seal(root: Path, manifest: ManifestCheck) -> str:
    if os.name != "posix":
        # The production manifest requires POSIX directory descriptors.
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


@pytest.fixture(scope="module")
def stream(tmp_path_factory: pytest.TempPathFactory) -> StreamFixture:
    """Independent forward scalar stream, including all three routes."""
    genesis = hash_record(dict(stream=CONFIG.stream, policy=POLICY))
    start = replay.State(shadow.quote(CONFIG).registration_sha256, genesis)
    data = StreamFixture(tmp_path_factory.mktemp("history"), [start], [], {})
    scalar = online.Stream()
    for i, slot in enumerate(roster(CONFIG.seed), 1):
        state = data.states[-1]
        design = Design(slot.family, slot.n, slot.points)
        # An isolated baseline flip earns a quiet but unstable vote.
        # A large simultaneous flip earns neither. All pairs remain tied.
        k = {1: 1, 2: 15, 59: 1, 61: 15}.get(i, 0)
        rows = [[(1, 1)] * slot.n] * 20
        rows[1] = [(0, 0)] * k + [(1, 1)] * (slot.n - k)
        result = scalar.step(design, rows)
        verdict, code = {PASS: ("PASS", 0), INC: ("INCONCLUSIVE", 2)}[result.code]
        rule = f"{i:064x}"
        order = [list(arm_order(rule, 0, t)) for t in range(1, 21)]
        tasks = sorted(t.identifier for t in slot.tasks())
        plan = dict(
            rule="low-disagreement",
            policy_sha256=CONFIG.policy_sha256,
            opening_state_sha256=state.digest(),
            previous_receipt_sha256=state.previous_receipt_sha256,
            opening_credit=state.credit,
            route=state.route(),
            max_rounds=20,
            format="jsonl",
            cluster="none",
            margin=f"{slot.points}/100",
            rule_sha256=rule,
            arm_order=order,
            tasks=tasks,
            baseline="baseline",
            candidate="control" if slot.control else "changed",
        )
        files = {"plan.json": canonical_json(plan), "rule.sha256": rule.encode()}
        full = [canonical_json(dict(task_id=t, outcome="pass")) for t in tasks]
        flips = [r.replace(b"pass", b"fail") for r in full]
        dispatches: list[shadow.Dispatch] = []
        for t in range(1 + (result.launches - 1) // 2):
            path = f"round-{t:03d}" if t else "discovery"
            if t:
                files[f"{path}/decision.json"] = canonical_json(dict(round=t))
            for arm in order[t - 1] if t else ["baseline"]:
                lines = flips if not t else (flips[:k] + full[k:] if t == 2 else full)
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
            f"VERDICT: {verdict} (exit {code})", "crossing" if not code else "held", {}, {}, files
        )
        data.manifests[slot.campaign_id] = manifest
        fields = dict(
            stream=CONFIG.stream,
            policy=POLICY,
            sequence=i,
            campaign_sha256=hash_record(dict(campaign_id=slot.campaign_id)),
            opening=state.credit,
            limit=limit(state.credit),
            attempts=result.launches,
            verdict=verdict,
            manifest_sha256=_seal(data.root / slot.campaign_id, manifest),
            charged=result.launches,
            balance=scalar.credit,
            previous_sha256=state.previous_receipt_sha256,
        )
        receipt = shadow.Receipt.model_validate(
            dict(**fields, sha256=hash_record(fields)), strict=True
        )
        data.entries.append(shadow.Entry(receipt=receipt, exit_code=code, dispatches=dispatches))
        data.states.append(
            replay.State(
                start.registration_sha256,
                receipt.sha256,
                i,
                scalar.credit,
                tuple(scalar.history),
                tuple(scalar.stable),
            )
        )
    return data


def test_entire_stream_and_checkpoint(
    stream: StreamFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def verify(path: Path, *, expected_sha256: str) -> ManifestCheck:
        manifest = stream.manifests[path.name]
        assert expected_sha256 == hash_record(
            {k: hash_bytes(v) for k, v in manifest.evidence.items()}
        )
        return manifest

    if os.name != "posix":
        monkeypatch.setattr(replay, "verify_manifest", verify)
    path = stream.root / "index.json"
    checkpoint = stream.index(64).checkpoint(64)
    for n in (64, 80):
        raw = canonical_json(stream.index(n).model_dump())
        path.write_bytes(raw)
        states = replay.replay(
            CONFIG,
            path,
            registration_sha256=stream.states[0].registration_sha256,
            index_sha256=hash_bytes(raw),
            closing_state_sha256=stream.states[n].digest(),
            shadow_checkpoint_sha256=checkpoint if n == 80 else None,
        )
        assert states == tuple(stream.states[: n + 1])
        assert {s.route() for s in states} == {"local", "prior", "direct"}
        assert states[1].quiet == (True,) and states[1].stable == (False,)
        assert not states[2].quiet[-1]
        assert len(states[-1].quiet) == 16 and len(states[-1].stable) == 56
    with pytest.raises(ValueError, match="checkpoint"):
        replay.replay(
            CONFIG,
            path,
            registration_sha256=stream.states[0].registration_sha256,
            index_sha256=hash_bytes(raw),
            closing_state_sha256=stream.states[-1].digest(),
            shadow_checkpoint_sha256="1" * 64,
        )


def test_reject_changed_or_interrupted_history(
    stream: StreamFixture,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "index.json"
    raw = canonical_json(stream.index(64).model_dump())
    path.write_bytes(raw)
    first = next(iter(stream.manifests.values()))

    def verify(path: Path, *, expected_sha256: str) -> ManifestCheck:
        return stream.manifests[path.name]

    monkeypatch.setattr(replay, "verify_manifest", verify)

    # Reuse the fixed configuration and source checks across corruptions.
    forecast = shadow.quote(CONFIG)

    def quote(config: shadow.Config) -> shadow.Forecast:
        assert config == CONFIG
        return forecast

    monkeypatch.setattr(shadow, "quote", quote)
    monkeypatch.setattr(replay, "check_reference", lambda: None)

    # Corruptions simulate a consistently re-hashed local record.
    def check(digest: str = stream.states[64].digest()) -> None:
        replay.replay(
            CONFIG,
            path,
            registration_sha256=stream.states[0].registration_sha256,
            index_sha256=hash_bytes(raw),
            closing_state_sha256=digest,
        )

    with pytest.raises(ValueError, match="closing state"):
        check("c" * 64)
    plan = json.loads(first.evidence["plan.json"])
    for key, value in (
        ("opening_state_sha256", "a" * 64),
        ("previous_receipt_sha256", "b" * 64),
        ("opening_credit", False),
        ("route", "prior"),
        ("policy_sha256", "f" * 64),
        ("tasks", plan["tasks"][1:]),
        ("arm_order", plan["arm_order"][:-1]),
    ):
        with monkeypatch.context() as sub, pytest.raises(ValueError, match="opening state"):
            sub.setitem(first.evidence, "plan.json", canonical_json({**plan, key: value}))
            check()
    path1 = "round-001/candidate.snapshot.jsonl"
    paid = first.evidence[path1]
    for name, body in (
        ("round-020/baseline.snapshot.jsonl", paid),
        ("round-001/launch-failure.json", b"{}"),
        ("round-001/baseline.exit", b"75\n"),
        (path1, paid + paid),
        (path1, paid.replace(b"pass", b"error")),
        (path1, paid.replace(b"pass", b"fail")),
    ):
        with monkeypatch.context() as sub, pytest.raises(ValueError):
            sub.setitem(first.evidence, name, body)
            check()
    with monkeypatch.context() as sub, pytest.raises(KeyError):
        sub.delitem(first.evidence, path1)
        check()


def test_manifest_binding_and_private_errors(
    stream: StreamFixture,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = tmp_path / "private-config.json"
    path.write_text('{"seed":"secret","seed":"different"}')
    assert (
        replay.main(
            [
                str(path),
                str(path),
                "--registration-sha256",
                "x",
                "--index-sha256",
                "y",
                "--closing-state-sha256",
                "z",
            ]
        )
        == 3
    )
    out = capsys.readouterr().out
    assert "secret" not in out and str(path) not in out
    if os.name == "posix":
        root = tmp_path / "one"
        digest = _seal(root, next(iter(stream.manifests.values())))
        (root / "round-001/candidate.snapshot.jsonl").write_bytes(b"tampered\n")
        with pytest.raises(ValueError):
            verify_manifest(root, expected_sha256=digest)
