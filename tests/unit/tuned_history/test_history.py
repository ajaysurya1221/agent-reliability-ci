"""Use small fixtures so tests work in shallow clones without the study data."""

from __future__ import annotations

import json
from fractions import Fraction as F
from hashlib import sha1
from random import Random
from typing import Any

import pytest

from arci.schema import Verdict
from bench.tuned.policies import policy
from bench.tuned.worlds import Round, counts
from bench.tuned_history import History, draw, outcomes, read_blobs, replay


def test_verify_git_blobs() -> None:
    blob = b"short\nbinary\x00\n"
    size = str(len(blob)).encode()
    oid = sha1(b"blob " + size + b"\x00" + blob, usedforsecurity=False).hexdigest().encode()
    data = oid + b" blob " + size + b"\n" + blob + b"\n"
    assert read_blobs(["a"], data) == {"a": blob}
    for tampered in (data.replace(b"short", b"shOrt"), data[:-1], data * 2, b"a missing\n"):
        with pytest.raises(ValueError, match="Gate 2"):
            read_blobs(["a"], tampered)


def test_task_alignment_and_binary_outcomes() -> None:
    tasks = ["a", "b"]
    a = b'{"task_id":"a","outcome":"pass"}\n'
    b = b'{"task_id":"b","outcome":"fail"}\n'
    assert outcomes(b + a, tasks) == "10"
    for invalid in (b, a + a, a + b.replace(b"fail", b"error"), a + b.replace(b'"b"', b'"c"')):
        with pytest.raises(ValueError):
            outcomes(invalid, tasks)


def test_draw_preserves_paired_rounds_and_shared_baseline() -> None:
    source = History(["a", "b", "c", "d"], [Round("0011", "1100"), Round("1010", "1111")])
    assert source.subset(2) == History(["a", "b"], [Round("00", "11"), Round("10", "11")])
    assert source.pass_rate == F(5, 8)
    assert source.differ == F(3, 4)
    samples = draw(source, 5000, 0.32, Random(412))
    base = samples["unchanged"].rounds
    assert set(base) == set(source.rounds) | {Round(b, a) for a, b in source.rounds}
    for name, expected in (("unchanged", 0.0), ("loss_2m", 0.2), ("incident", 0.05)):
        rounds = samples[name].rounds
        for (a, b), (x, y) in zip(base, rounds, strict=True):
            assert a == x and int(y, 2) & int(b, 2) == int(y, 2)
        loss = sum(a.count("1") - b.count("1") for a, b in rounds) / (4 * len(rounds))
        assert loss == pytest.approx(expected, abs=0.025)
    with pytest.raises(ValueError, match="infeasible"):
        draw(source, 5, 1.01, Random(412))


def test_replay_matches_campaigns_and_counts_launches() -> None:
    n, cap, draws = 50, 8, 10
    source = History(
        [f"t{i}" for i in range(n)],
        [Round("1" * n, "1" * n), Round("11110" * 10, "01111" * 10)],
    )
    result: dict[str, Any] = replay(source, "test", 10, cap, draws)
    assert json.loads(json.dumps(result)) == replay(source, "test", 10, cap, draws)
    for scenario in ("unchanged", "loss_2m", "incident"):
        for label, method in (("v1", "v1"), ("v3", "v3"), ("v4", "A")):
            campaign = policy(method, n, F(1, 10), cap)
            rng = Random(f"gate-2:25:test:{n}:{cap}")
            expected = dict.fromkeys(Verdict, 0)
            launches = 0
            for _ in range(draws):
                sample = draw(source, cap, float(F(1, 5) / source.pass_rate), rng)[scenario]
                verdict, stop = campaign([counts(row) for row in sample.rounds], sample)
                expected[Verdict(verdict)] += 1
                launches += 1 + 2 * stop
            assert result[scenario][label] == {**expected, "mean_launches": launches / draws}
