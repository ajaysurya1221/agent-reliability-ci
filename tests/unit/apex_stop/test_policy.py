"""Checks of the Apex finalists' integers, lock and exact scalar state."""

from __future__ import annotations

import io
import json
import tarfile
from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from arci.centered import Pair
from arci.schema import Verdict
from bench import apex_stop, apex_stop_lock, slack_stop
from bench.apex_stop_state import (
    CLASSES,
    FIELDS,
    FUTILITY,
    OFF,
    PREVIOUS,
    State,
    Tables,
    build,
    futility_class,
    label,
    parse,
    raised,
)
from bench.edge_stop_features import GROUPS, PARAMETERS
from bench.night_stop_model import tuple_distance
from bench.slack_stop_model import LOOKS
from bench.slack_stop_state import build as slack_build
from tests.unit.apex_stop.edges import EDGES, campaign

DESIGNS = ((100, 2), (100, 3), (200, 2), (200, 3))
ACTIVE = ((320,) * GROUPS,) * len(LOOKS)
QUIET = ((0,) * 100,) * len(FIELDS)
# Digests of two candidates at 100 tasks and 2 points, fixed when the format was set.
GOLDEN = {
    "shift(1,-1)": "8541d0e008015b2780988a0ecc4a3dcd4f0496824c595663f95f148e72a15701",
    "plus(0,0)": "3ad4cc9f4206b62d1a2e287db1a8f323bee5a5d34f93d457596bc7586335777b",
}


def row(n: int, m: int, losses: int, gains: int) -> list[Pair]:
    k = n * m // 100
    batch: list[Pair] = [(1, 0)] * (losses * k)
    batch.extend([(0, 1)] * (gains * k))
    batch.extend([(1, 1)] * (n - (losses + gains) * k))
    return batch


def test_names_are_canonical() -> None:
    assert parse(PREVIOUS) == (PREVIOUS, 0, 0)
    assert parse("shift(-12,16)") == ("shift", -12, 16)
    assert parse(label("plus", 0, 0)) == ("plus", 0, 0)
    assert label(PREVIOUS, 0, 0) == PREVIOUS
    for bad in (
        "shift(0,0)",
        "shift(17,0)",
        "plus(0,-13)",
        "plus(+1,0)",
        "plus(01,0)",
        "plus(1, 0)",
        "slack",
        "shift(-0,1)",
        "edge(1,1)",
    ):
        with pytest.raises(ValueError, match="candidate"):
            parse(bad)
    with pytest.raises(ValueError, match="no shift"):
        label(PREVIOUS, 1, 0)


def test_raised_moves_finite_cuts_only() -> None:
    cuts = tuple((-1, 320, 100, 310, 5) for _ in LOOKS)
    moved = raised(cuts, 16, -12)
    assert moved[:4] == ((-1, 320, 116, 320, 21),) * 4
    assert moved[4:] == ((-1, 320, 88, 298, -1),) * 4
    assert raised(cuts, 0, 0) == cuts
    with pytest.raises(ValueError, match="looks"):
        raised(cuts[:-1], 1, 1)


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_lock_serves_registered_candidates(n: int, m: int) -> None:
    names = apex_stop.candidates(n, m)
    assert names[0] == PREVIOUS and 1 <= len(names) <= 12 and len(set(names)) == len(names)
    digests = {apex_stop.policy(n, m, name).digest for name in names}
    assert len(digests) == len(names)
    assert all(len(v) == 64 and int(v, 16) for v in digests)
    previous = slack_stop.policy(n, m)
    first = apex_stop.policy(n, m, PREVIOUS)
    assert first.base is previous and first.futility == () and first.digest != previous.digest
    for name in names:
        p = apex_stop.policy(n, m, name)
        kind, early, late = parse(name)
        assert (p.tasks, p.points, p.name, p.kind, p.early, p.late) == (
            n,
            m,
            name,
            kind,
            early,
            late,
        )
        assert p.base.config == previous.config
        assert p.base.cuts == raised(previous.cuts, early, late)
        assert bool(p.futility) == (kind == "plus")
        assert (p.base.effects == previous.effects) == (kind != "plus")
        assert apex_stop.state(n, m, name).policy.digest == p.digest
    for bad in ("shift(0,0)", "plus(99,0)", "nothing", "plus(-12,-12)x"):
        with pytest.raises(ValueError, match="not in the lock"):
            apex_stop.policy(n, m, bad)
    with pytest.raises(ValueError, match="100 or 200"):
        apex_stop.candidates(50, m)


def test_inputs_and_lock_fingerprint() -> None:
    root = Path(apex_stop.__file__).resolve().parents[1]
    assert all((root / ref).is_file() for ref in apex_stop.INPUTS)
    assert "bench/apex_stop_lock.json" in apex_stop.INPUTS
    raw = apex_stop.LOCK.read_bytes().replace(b"\r\n", b"\n")
    assert sha256(raw).hexdigest() == apex_stop.LOCK_SHA256
    doc = json.loads(raw)
    assert doc["eligible_for_ci"] is False
    assert doc["archive"]["sha256"] == apex_stop_lock.ARCHIVE_SHA256
    shortlist = (root / doc["shortlist"]["path"]).read_bytes().replace(b"\r\n", b"\n")
    assert sha256(shortlist).hexdigest() == doc["shortlist"]["sha256"]
    assert json.loads(shortlist)["candidates"] == {
        f"{n}:{m}": list(apex_stop.candidates(n, m)) for n, m in DESIGNS
    }
    assert apex_stop_lock.lock(root / doc["shortlist"]["path"]) == doc


def test_digest_is_stable_and_covers_every_integer() -> None:
    previous = slack_stop.policy(100, 2)
    tables = apex_stop_lock.tables(100, 2)
    for name, digest in GOLDEN.items():
        assert build(previous, name, tables).digest == digest
        assert build(previous, name, tables) == build(previous, name, tables)
    base = build(previous, "plus(0,0)", tables)
    seen = {base.digest}
    delta = [list(v) for v in tables.delta]
    delta[3][17] += 1
    futility = [list(v) for v in tables.futility]
    futility[9][3] -= 1
    cuts = [list(v) for v in previous.cuts]
    cuts[5][next(i for i, c in enumerate(cuts[5]) if c not in (-1, 320))] += 1
    effects = list(previous.effects)
    effects[3899] += 1
    changed = (
        build(previous, "plus(0,1)", tables),
        build(previous, "plus(1,0)", tables),
        build(previous, "plus(0,0)", Tables(tuple(tuple(v) for v in delta), tables.futility)),
        build(previous, "plus(0,0)", Tables(tables.delta, tuple(tuple(v) for v in futility))),
        build(
            slack_build(100, 2, previous.config, tuple(tuple(v) for v in cuts), previous.effects),
            "plus(0,0)",
            tables,
        ),
        build(
            slack_build(100, 2, previous.config, previous.cuts, tuple(effects)), "plus(0,0)", tables
        ),
        build(slack_stop.policy(100, 3), "plus(0,0)", tables),
        build(previous, "shift(0,1)", tables),
        build(previous, PREVIOUS, tables),
    )
    for p in changed:
        assert p.digest not in seen
        seen.add(p.digest)
    with pytest.raises(ValueError, match="prototype"):
        build(previous, "plus(0,0)")
    with pytest.raises(ValueError, match="futility"):
        build(previous, "plus(0,0)", Tables(tables.delta, tables.futility[:-1]))
    with pytest.raises(ValueError, match="correction"):
        build(previous, "plus(0,0)", Tables(((15,) * 100,) * len(FIELDS), tables.futility))


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_lock_equals_the_archived_prototype(n: int, m: int) -> None:
    doc = json.loads(apex_stop.LOCK.read_bytes())
    row_ = doc["profiles"][f"{n}:{m}"]
    tables = apex_stop_lock.tables(n, m)
    assert [list(v) for v in tables.delta] == row_["delta"]
    assert [list(v) for v in tables.futility] == row_["futility"]
    assert row_["archived"]["content"] == apex_stop_lock.content(n, m)
    assert len(tables.futility) == len(FUTILITY) and len(tables.delta) == len(FIELDS)
    previous = slack_stop.policy(n, m)
    p = build(previous, "plus(0,0)", tables)
    archived = apex_stop_lock.archived(n, m)
    assert p.base.effects == archived["effects"][1] and p.base.cuts == previous.cuts
    changed = {
        j // 100
        for j, (x, y) in enumerate(zip(p.base.effects, previous.effects, strict=True))
        if x != y
    }
    assert changed <= set(FIELDS) and len(changed) == len(FIELDS)
    # The same integers through the numerical package's own reader, when it is installed.
    np = pytest.importorskip("numpy")
    root = Path(apex_stop.__file__).resolve().parents[1]
    with tarfile.open(root / apex_stop_lock.ARCHIVE) as tar:
        handle = tar.extractfile(apex_stop_lock.member(n, m))
        assert handle is not None
        with np.load(io.BytesIO(handle.read()), allow_pickle=False) as z:
            assert tuple(z["effects"].tolist()) == p.base.effects
            table = z["table"].tolist()
            assert z["delta"].reshape(len(FIELDS), 100).tolist() == row_["delta"]
            assert tuple(z["fields"].tolist()) == FIELDS
    assert [table[t] for t in FUTILITY] == row_["futility"]
    assert all(table[t] == [OFF] * CLASSES for t in range(20) if t not in FUTILITY)


def tamper(doc: Any, change: str) -> str:
    """Apply one change to a parsed lock and name the refusal it must cause."""
    rows = doc["profiles"]
    if change == "table":
        rows["100:2"]["futility"][0][1] = 0
    elif change == "delta":
        rows["200:2"]["delta"][4][7] = 14
    elif change == "digest":
        rows["200:3"]["candidates"][0]["digest"] = "0" * 64
    elif change == "order":
        rows["200:3"]["candidates"].reverse()
        return "candidate list"
    elif change == "name":
        rows["100:3"]["candidates"].append(dict(name="shift(17,0)", digest="0" * 64))
        return "unknown candidate name"
    elif change == "eligible":
        doc["eligible_for_ci"] = True
        return "unrecognized candidate lock"
    elif change == "previous":
        rows["100:2"]["previous"] = "0" * 64
        return "candidate list"
    else:
        doc["futility_looks"][0] = 5
        return "unrecognized candidate lock"
    return "digest mismatch"


def test_tampered_lock_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    raw = apex_stop.LOCK.read_bytes()
    assert apex_stop.load(apex_stop.LOCK) == apex_stop.profiles()
    for change in ("table", "delta", "digest", "order", "name", "eligible", "previous", "looks"):
        doc = json.loads(raw)
        expected = tamper(doc, change)
        path = tmp_path / f"{change}.json"
        path.write_text(json.dumps(doc, sort_keys=True, separators=(",", ":")) + "\n", newline="\n")
        assert path.read_bytes() != raw
        # The fingerprint alone refuses every change.
        with pytest.raises(ValueError, match="unrecognized candidate lock"):
            apex_stop.load(path)
        # A change that also forged the fingerprint is caught by the content checks.
        with monkeypatch.context() as patch:
            patch.setattr(apex_stop, "LOCK_SHA256", sha256(path.read_bytes()).hexdigest())
            with pytest.raises(ValueError, match=expected):
                apex_stop.load(path)
    assert apex_stop.load(apex_stop.LOCK) == apex_stop.profiles()


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_previous_policy_state_is_unchanged(n: int, m: int) -> None:
    for losses, gains in ((3, 2), (0, 0), (5, 0), (1, 3)):
        ours = apex_stop.state(n, m, PREVIOUS)
        theirs = slack_stop.state(n, m)
        batch = row(n, m, losses, gains)
        while not theirs.held and theirs.verdict == Verdict.INCONCLUSIVE:
            assert ours.forecast(0) == theirs.forecast(0)
            assert ours.forecast(1) == theirs.forecast(1)
            assert ours.step_pairs(batch) == theirs.step_pairs(batch)
            assert ours.wealth_ratios() == theirs.wealth_ratios()
        assert (ours.held, ours.verdict, ours.round) == (theirs.held, theirs.verdict, theirs.round)
        with pytest.raises(ValueError, match="stopped"):
            ours.step_pairs(batch)


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_futility_look_reads_completed_rounds_only(n: int, m: int) -> None:
    previous = slack_stop.policy(n, m)
    never = slack_build(n, m, previous.config, ACTIVE, (0,) * PARAMETERS)
    batch = row(n, m, 3, 2)
    silent = Tables(QUIET, ((OFF,) * CLASSES,) * len(FUTILITY))
    plain = State(build(never, "plus(0,0)", silent))
    bets = []
    while plain.round < 8:
        bets.append((plain.forecast(0), plain.forecast(1), plain.wealth_ratios()))
        plain.step_pairs(batch)
        assert not plain.held and plain.verdict == Verdict.INCONCLUSIVE and plain.reason == ""
    for look, t in ((0, 6), (1, 8)):
        for kind in range(CLASSES):
            limits = [[OFF] * CLASSES for _ in FUTILITY]
            limits[look][kind] = 0
            st = State(build(never, "plus(0,0)", Tables(QUIET, tuple(tuple(v) for v in limits))))
            while not st.held and st.round < 8:
                assert (st.forecast(0), st.forecast(1), st.wealth_ratios()) == bets[st.round]
                st.step_pairs(batch)
                if st.round == t:
                    passing, blocking = tuple_distance(st.wealth_ratios())
                    assert min(passing, blocking) > 0
                    hit = futility_class(st.observation.mode, passing, blocking) == kind
                    assert st.held == hit and st.reason == ("futility" if hit else "")
                    assert st.actions == ((0, 0) if hit else st.actions)
                else:
                    assert not st.held
            assert st.verdict == Verdict.INCONCLUSIVE
    assert futility_class(0, 5, 5) == 0 and futility_class(0, 5, 4) == 1
    assert futility_class(3, 4, 5) == 2 and futility_class(1, 9, 0) == 3


@pytest.mark.parametrize(("n", "m", "index", "look", "above"), EDGES)
def test_futility_retires_only_above_the_locked_threshold(
    n: int, m: int, index: int, look: int, above: int
) -> None:
    """At the threshold the campaign continues. One above it, the campaign is retired."""
    old, new = campaign(n, m, index)
    locked = json.loads(apex_stop.LOCK.read_bytes())["profiles"][f"{n}:{m}"]["futility"]
    st = apex_stop.state(n, m, "plus(0,0)")
    for x, y in zip(old[:look], new[:look], strict=True):
        assert not st.held and st.verdict == Verdict.INCONCLUSIVE and st.reason == ""
        st.step_pairs(list(zip(x, y, strict=True)))
    assert st.round == look and look in FUTILITY and st.verdict == Verdict.INCONCLUSIVE
    passing, blocking = tuple_distance(st.wealth_ratios())
    kind = 2 * int(st.observation.mode > 0) + int(blocking < passing)
    limit = locked[FUTILITY.index(look)][kind]
    assert limit < OFF and above in (0, 1)
    assert min(passing, blocking) == limit + above
    assert st.held == bool(above) and st.reason == ("futility" if above else "")
    if above:
        assert st.actions == (0, 0)
        with pytest.raises(ValueError, match="stopped"):
            st.step_pairs(list(zip(old[look], new[look], strict=True)))
    else:
        st.step_pairs(list(zip(old[look], new[look], strict=True)))
        assert st.round == look + 1


def test_futility_edges_cover_every_design_on_both_sides() -> None:
    assert {(n, m, above) for n, m, _, _, above in EDGES} == {
        (n, m, above) for n, m in DESIGNS for above in (0, 1)
    }


@pytest.mark.parametrize(("n", "m"), DESIGNS)
def test_unit_capital_starts_both_wealths_at_one(n: int, m: int) -> None:
    for name in apex_stop.candidates(n, m)[:3]:
        usual = apex_stop.state(n, m, name)
        unit = apex_stop.state(n, m, name, unit_capital=True)
        assert unit.wealth_ratios() == ((1, 1), (1, 1))
        assert (usual.wealth_ratios() == unit.wealth_ratios()) == (n == 100)
        batch = row(n, m, 3, 2)
        for _ in range(3):
            if unit.held or usual.held:
                break
            same = (usual.forecast(0), usual.forecast(1)) == (unit.forecast(0), unit.forecast(1))
            usual.step_pairs(batch)
            unit.step_pairs(batch)
            if n == 100:
                assert same and usual.wealth_ratios() == unit.wealth_ratios()
                assert (usual.held, usual.verdict) == (unit.held, unit.verdict)
