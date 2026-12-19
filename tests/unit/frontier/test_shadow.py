"""Synthetic inputs exercise accounting and rejection paths, never release evidence."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from arci.hashing import canonical_json, hash_bytes, hash_record
from arci.launch_ledger import POLICY
from bench.frontier import shadow
from bench.frontier.shadow_workload import FAMILIES, Slot, roster

SEED = "1" * 64
# Generated once by the #94 SQLite writer with dummy manifests in a disposable stream.
STREAM = "9576d13415b17d6122766b3a84ea4d66dbdbf6dcdba930f05d0945ed317026f3"
GENESIS = hash_record(dict(stream=STREAM, policy=POLICY))
PRICE = shadow.Price(
    balance=10**10,
    input_per_million=11000,
    output_per_million=32001,
    per_request_fees=1,
    max_input=100,
    max_output=100,
    max_requests_per_task=2,
)
CONFIG = shadow.Config(
    seed=SEED,
    stream=STREAM,
    policy_sha256="2" * 64,
    runner_sha256="3" * 64,
    baseline_sha256=hash_bytes(b"base"),
    control_sha256=hash_bytes(b"control"),
    candidate_sha256=hash_bytes(b"candidate"),
    providers=dict.fromkeys(FAMILIES, "openai"),
    prices={"openai": PRICE},
)


def test_roster_fresh_balanced_and_mechanically_graded() -> None:
    jobs = roster(SEED)
    counts = Counter((s.family, s.n, s.points) for s in jobs[:64])
    assert len(counts) == 16 and set(counts.values()) == {4}
    assert Counter((s.family, s.n, s.points) for s in jobs if s.control) == Counter(
        (s.family, s.n, s.points) for s in jobs[64:]
    )
    assert not {s.campaign_id for s in jobs} & {s.campaign_id for s in roster("2" * 64)}
    assert len({t.identifier for s in jobs for t in s.tasks()}) == 12000
    for family in FAMILIES:
        slot = next(s for s in jobs if s.family == family)
        task = slot.tasks()[0]
        assert task.grade(task.expected) and not task.grade(task.sandbox)
        assert not task.grade(dict(**task.expected, extra=True))
        assert not task.grade({"minutes": float("nan")})
        assert slot.commitment() == slot.commitment()


def test_forecast_respects_discovery_rounding_retries_and_ledger(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert PRICE.per_request() == 6
    # Empty start permits 19 then 21. The higher price in job two makes 3 then 37 best.
    assert shadow.max_task_runs([1, 1]) == 40
    assert shadow.max_task_runs([1, 2]) == 77
    forecast = shadow.quote(CONFIG)
    amount = forecast.reserved["openai"]
    assert 0 < amount <= 20 * 80 * 200 * 2 * 6
    assert forecast.shortfall["openai"] == 0
    config = CONFIG.model_copy(
        update={"prices": {"openai": PRICE.model_copy(update={"balance": amount - 1})}}
    )
    path = tmp_path / "private.json"
    path.write_text(config.model_dump_json())
    assert shadow.main([str(path), "quote"]) == 4
    output = capsys.readouterr().out
    assert '"shortfall": {"openai": 1}' in output and '"dispatch_authorized": false' in output
    assert SEED not in output and STREAM not in output
    path.write_text('{"seed":"private","seed":"private"}')
    assert shadow.main([str(path), "quote"]) == 3
    assert "private" not in capsys.readouterr().out


def _entry(slot: Slot, i: int, head: str, bank: int, attempts: int = 3) -> shadow.Entry:
    # Explicit arithmetic mirrors the expected accounting without importing advance/limit.
    claim = dict(
        stream=STREAM,
        policy=POLICY,
        sequence=i,
        campaign_sha256=hash_record(dict(campaign_id=slot.campaign_id)),
        opening=bank,
        limit=min(41, 1 + 2 * ((19 + bank) // 2)),
        attempts=attempts,
        verdict="INCONCLUSIVE",
        manifest_sha256=f"{i:064x}",
        charged=attempts,
        balance=min(60, bank + 20 - attempts),
        previous_sha256=head,
    )
    receipt = shadow.Receipt.model_validate(dict(**claim, sha256=hash_record(claim)), strict=True)
    dispatches = [
        shadow.Dispatch(
            provider="openai",
            arm="baseline" if j == 0 or j % 2 else "candidate",
            input_tokens=slot.n,
            output_tokens=slot.n,
            paid=slot.n,
            requests=slot.n,
            journal_sha256=f"{1000 * i + j:064x}",
        )
        for j in range(attempts)
    ]
    return shadow.Entry(receipt=receipt, dispatches=dispatches, exit_code=2)


def test_pinned_ledger_cli_receipt_and_malformed_inputs() -> None:
    slot = roster(SEED)[0]
    entry = _entry(slot, 1, GENESIS, 0, 19)
    assert (
        entry.receipt.sha256 == "03257556b33e61039f3d2dd79e2aea0a755507c95a0732a094e1a700bb611ad0"
    )
    shadow.check_receipt(entry, slot, STREAM, 1, GENESIS, 0)
    for key, value in [
        ("stream", SEED),
        ("previous_sha256", SEED),
        ("campaign_sha256", SEED),
        ("sequence", 2),
        ("limit", 17),
        ("opening", 2),
        ("attempts", 17),
        ("balance", 2),
        ("charged", 17),
        ("verdict", "PASS"),
        ("manifest_sha256", SEED),
        ("sha256", SEED),
    ]:
        receipt = entry.receipt.model_copy(update={key: value})
        with pytest.raises(ValueError):
            shadow.check_receipt(
                entry.model_copy(update={"receipt": receipt}), slot, STREAM, 1, GENESIS, 0
            )
    data = entry.model_dump()
    data["receipt"]["sequence"] = True
    with pytest.raises(ValueError):
        shadow.Entry.model_validate(data, strict=True)
    with pytest.raises(ValueError):
        shadow.check_receipt(entry.model_copy(update={"exit_code": 0}), slot, STREAM, 1, GENESIS, 0)


def test_independent_dispatch_and_metering_journal() -> None:
    slot = roster(SEED)[0]
    entry = _entry(slot, 1, GENESIS, 0)
    seen: set[str] = set()
    assert shadow.check_metering(entry, slot.n, "openai", PRICE, seen) == 3 * slot.n
    with pytest.raises(ValueError):
        shadow.check_metering(entry, slot.n, "openai", PRICE, seen)
    for key, value in [
        ("provider", "typesafe"),
        ("paid", 999999),
        ("requests", 1000),
        ("requests", slot.n - 1),
        ("input_tokens", 100000),
        ("output_tokens", 100000),
    ]:
        changed = entry.dispatches[0].model_copy(update={key: value})
        with pytest.raises(ValueError):
            shadow.check_metering(
                entry.model_copy(update={"dispatches": [changed]}), slot.n, "openai", PRICE, set()
            )


@pytest.mark.parametrize("control", [False, True])
def test_replay_checks_the_actual_candidate_and_dispatch_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, control: bool
) -> None:
    slot = next(s for s in roster(SEED) if s.control == control)
    entry = _entry(slot, 1, GENESIS, 0)
    directory = tmp_path / slot.campaign_id
    directory.mkdir()
    (directory / "manifest.json").write_bytes(b"fixture")
    receipt = entry.receipt.model_copy(update={"manifest_sha256": hash_bytes(b"fixture")})
    entry = entry.model_copy(update={"receipt": receipt})
    start = datetime(2026, 1, 1, tzinfo=UTC)
    plan = dict(
        baseline="base",
        candidate="control" if control else "candidate",
        tasks=[t.identifier for t in slot.tasks()],
        arm_order=[["baseline", "candidate"]] * 20,
        rule="low-disagreement",
        policy_sha256=CONFIG.policy_sha256,
        opening_credit=0,
    )
    report = SimpleNamespace(
        rule="low-disagreement",
        policy_sha256=CONFIG.policy_sha256,
        cluster="none",
        margin=f"{slot.points}/100",
        cap=20,
        verdict="INCONCLUSIVE",
        exit_code=2,
        pairs=slot.n,
        rounds=1,
        history=[SimpleNamespace(verdict="INCONCLUSIVE")],
        budget=SimpleNamespace(launches=3, caps={"max_launches": "19"}),
    )

    def manifest(path: Path, *, expected_sha256: str) -> SimpleNamespace:
        assert path == directory and expected_sha256 == receipt.manifest_sha256
        return SimpleNamespace(
            verdict_line="VERDICT: INCONCLUSIVE (exit 2)",
            evidence={
                "plan.json": canonical_json(plan),
                "provenance.json": canonical_json({"started_at": start.isoformat()}),
            },
        )

    def verify(path: Path, *, redact_task_ids: bool) -> tuple[SimpleNamespace, None]:
        assert path == directory and redact_task_ids
        return report, None

    monkeypatch.setattr(shadow, "verify_manifest", manifest)
    monkeypatch.setattr(shadow, "verified_report", verify)
    assert shadow.replay_campaign(tmp_path, slot, CONFIG, entry) == start
    report.rule = "released"
    with pytest.raises(ValueError):
        shadow.replay_campaign(tmp_path, slot, CONFIG, entry)
    report.rule = "low-disagreement"
    entry.dispatches.reverse()
    with pytest.raises(ValueError):
        shadow.replay_campaign(tmp_path, slot, CONFIG, entry)
    entry.dispatches.reverse()
    plan["opening_credit"] = 1
    with pytest.raises(ValueError):
        shadow.replay_campaign(tmp_path, slot, CONFIG, entry)


def test_full_prefix_and_independent_checkpoint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    forecast = shadow.quote(CONFIG)

    def quote(config: shadow.Config) -> shadow.Forecast:
        assert config == CONFIG
        return forecast

    monkeypatch.setattr(shadow, "quote", quote)
    review = shadow.Review(
        registration_sha256=forecast.registration_sha256,
        offline_qualification_sha256="4" * 64,
        ledger_shadow_sha256="5" * 64,
        runner_rehearsal_sha256="6" * 64,
        independent_review="PASS",
    )
    review_path = tmp_path / "review.json"
    review_path.write_bytes(canonical_json(review.model_dump()))
    digest = hash_bytes(review_path.read_bytes())
    path = tmp_path / "index.json"
    entries: list[shadow.Entry] = []
    head, bank = GENESIS, 0
    jobs = roster(SEED)
    for i, slot in enumerate(jobs, 1):
        entry = _entry(slot, i, head, bank)
        entries.append(entry)
        head, bank = entry.receipt.sha256, entry.receipt.balance

    def verify(count: int, checkpoint: str | None = None) -> dict[str, object]:
        index = shadow.Archive(
            registration_sha256=forecast.registration_sha256,
            review_sha256=digest,
            head_sha256=entries[count - 1].receipt.sha256,
            entries=entries[:count],
        )
        path.write_bytes(canonical_json(index.model_dump()))
        return shadow.audit(
            CONFIG,
            review_path,
            digest,
            path,
            hash_bytes(path.read_bytes()),
            shadow_checkpoint_sha256=checkpoint,
        )

    with pytest.raises(ValueError):
        verify(63)
    with pytest.raises((ValueError, OSError)):
        verify(64)  # Missing actual campaign directories and candidate runtime.
    monkeypatch.setattr(shadow, "os", SimpleNamespace(name="posix"))

    def replay(root: Path, slot: Slot, config: shadow.Config, entry: shadow.Entry) -> datetime:
        assert slot == jobs[entry.receipt.sequence - 1]
        return datetime(2026, 1, 1, tzinfo=UTC) + timedelta(hours=entry.receipt.sequence)

    monkeypatch.setattr(shadow, "replay_campaign", replay)
    result = verify(64)
    assert result["launches"] == 192 and result["release_authorized"] is False
    assert result["control_verdicts"] == {"INCONCLUSIVE": 16}
    checkpoint = str(result["checkpoint_sha256"])
    with pytest.raises(ValueError):
        verify(80)
    assert verify(80, checkpoint)["launches"] == 240
    entries[0].dispatches[0] = entries[0].dispatches[0].model_copy(update={"paid": 0})
    with pytest.raises(ValueError):
        verify(80, checkpoint)
    review_path.write_text('{"independent_review":"FAIL"}')
    with pytest.raises(ValueError):
        verify(64)
