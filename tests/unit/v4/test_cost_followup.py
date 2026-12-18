"""The follow-up may narrow uncertainty for three gate-5 positions only."""

import json
from hashlib import sha256
from pathlib import Path

import pytest

from bench.v4 import cost
from bench.v4 import cost_followup as follow


def test_protocol_frozen_before_followup() -> None:
    assert cost.digest(follow.protocol()) == (
        "38cc767cbed7a45412cfa2e0ae684ca0fb08e13357252a229e92bfd2f848843b"
    )
    assert follow.POSITIONS == {"stress": (420, 421), "historical": (4,)}
    assert follow.GATE == 5
    assert not follow.protocol()["qualified"]
    assert not follow.protocol()["live_authorized"]
    initial = 6 * cost.PILOT_TAIL + 1084 * len(cost.RATES) * cost.FOCAL_TAIL
    additional = 4 * follow.PILOT_TAIL + 3 * len(cost.RATES) * follow.FOCAL_TAIL
    assert initial == pytest.approx(0.020)
    assert additional == pytest.approx(0.005)
    assert follow.protocol()["combined_gate5_confidence"] == pytest.approx(1 - initial - additional)


def test_previous_receipt_and_rosters_are_bound(tmp_path: Path) -> None:
    grid = follow.pin_previous()
    assert len(grid["historical"]) == 144
    assert all(grid["stress"][i]["m"] == 3 for i in follow.POSITIONS["stress"])
    changed = tmp_path / "receipt.json"
    changed.write_bytes(follow.PREVIOUS.read_bytes() + b" ")
    with pytest.raises(ValueError, match="unrecognized"):
        follow.pin_previous(changed)


def test_followup_fresh_pilot_and_every_focal_batch() -> None:
    seen: set[int] = set()
    for domain, looks in ((cost.DOMAIN, cost.LOOKS), (follow.DOMAIN, follow.LOOKS)):
        for section, targets in follow.POSITIONS.items():
            for i in range(cost.SIZES[section]):
                salt = cost.seed(section, i, -1, domain=domain)
                assert salt not in seen
                seen.add(salt)
            for i in targets:
                offset = 0
                for look in looks:
                    while offset < look:
                        salt = cost.seed(section, i, offset, domain=domain)
                        assert salt not in seen
                        seen.add(salt)
                        offset = min(look, offset + 2048)


def test_reject_unplanned_focal_targets_or_gates() -> None:
    with pytest.raises(ValueError, match="unexpected target"):
        follow.focal(("historical", 5, {}, 0.01, (0.02,)))
    with pytest.raises(ValueError, match="unexpected target"):
        follow.focal(("stress", 420, {}, 0.01, (0.02, 0.01)))
    with pytest.raises(ValueError, match="common three-point"):
        follow.focal(("stress", 420, {"n": 100, "m": 3}, 0.01, (0.02,)))


def test_combined_development_receipts_are_consistent() -> None:
    raw = follow.PREVIOUS.with_name("cost-followup.json").read_bytes().replace(b"\r\n", b"\n")
    assert sha256(raw).hexdigest() == (
        "a2555e0e33883803fb178f01d9cfa18750f0a6c0bf24767091aa725fb6806d01"
    )
    original = json.loads(follow.PREVIOUS.read_bytes())
    fresh = json.loads(raw)
    sections = fresh.pop("sections")
    assert fresh.pop("protocol_sha256") == cost.digest(fresh) == cost.digest(follow.protocol())
    assert sections.keys() == follow.POSITIONS.keys()
    j = cost.GATES.index(follow.GATE)
    combined: list[tuple[float, str, int]] = []
    for group, initial in original["sections"].items():
        new = sections.get(group)
        if new:
            assert new["roster_sha256"] == initial["roster_sha256"]
            assert new["prefix_sha256"] != initial["prefix_sha256"]
            assert not new["unresolved"]
            assert sorted(map(int, new["cells"])) == initial["unresolved"][j]
            n = follow.PILOT * len(initial["cells"])
            h, js = cost.routes(
                len(initial["cells"]),
                cost.upper(new["quiet"], n, follow.PILOT_TAIL),
                cost.upper(new["stable"], n, follow.PILOT_TAIL),
            )
            assert new["direct_upper"] == pytest.approx(h, abs=1e-12)
            assert new["local_upper"] == pytest.approx(js[j], abs=1e-12)
        for i, cell in enumerate(initial["cells"]):
            upper = cell["upper"][j]
            if new and str(i) in new["cells"]:
                replacement = new["cells"][str(i)]
                assert upper > 20 and replacement["n"] in follow.LOOKS
                assert replacement["sha256"] != cell["sha256"]
                (upper,) = replacement["upper"]
            combined.append((upper, group, i))
    assert len(combined) == 1084
    assert max(combined) == (19.999890777311432, "stress", 105)
