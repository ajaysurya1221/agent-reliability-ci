"""Development tests for part T of gate1.py, against PREREGISTRATION-gate-1.md.

Every input is made by hand in a temporary directory; none of it comes from the
registered data. Hashes are recomputed here with hashlib, not with the program's helpers.

    .venv/bin/python -m pytest plan/exec/v2/study/gate-1/tests -q
"""

from __future__ import annotations

import hashlib
import json
import random
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import core
import gate0
import gate1
from gate1 import Suite

SHAPE = {  # the registered table, typed again here on purpose
    "gpt-4o-airline": (50, 4),
    "gpt-4o-retail": (115, 4),
    "sonnet-35-new-airline": (50, 8),
    "sonnet-35-new-retail": (115, 8),
}
SMALL = "gpt-4o-airline"  # 50 tasks, 4 trials: used for the heavy checks
STAKE_SETS = ("shipped", "wide", "scaled_1", "scaled_2", "scaled_3")
ROW_KEYS = {"part", "setup", "loss", "set", "n", "k", "splits", "stakes", "gates", "interval"}
FIELDS = {"claims_more", "claims_less", "lo_sum", "hi_sum"}
Records = list[dict[str, Any]]


def sha(text: str) -> str:
    """H of the registration: lowercase hex SHA-256 of the UTF-8 bytes."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def records(tasks: int, trials: int, reward: Callable[[int, int], Any] = lambda t, r: 1) -> Records:
    return [
        {"task_id": t, "trial": r, "reward": reward(t, r), "info": {}, "traj": []}
        for r in range(trials)
        for t in range(tasks)
    ]


def write(tmp_path: Path, files: dict[str, Records]) -> tuple[Path, Path]:
    """Write the files and a manifest in the registered form; return (directory, manifest)."""
    directory = tmp_path / "data"
    directory.mkdir(exist_ok=True)
    lines = []
    for setup, body in files.items():
        raw = json.dumps(body).encode("utf-8")
        (directory / f"{setup}.json").write_bytes(raw)
        lines.append(
            f"{hashlib.sha256(raw).hexdigest()}  {setup}.json  {len(raw)}"
            f"  historical_trajectories/{setup}.json\n"
        )
    manifest = tmp_path / "MANIFEST.sha256"
    manifest.write_text("".join(lines), encoding="utf-8")
    return directory, manifest


def good() -> dict[str, Records]:
    return {setup: records(*shape) for setup, shape in SHAPE.items()}


def load(tmp_path: Path, files: dict[str, Records]) -> dict[str, Suite]:
    return {suite.setup: suite for suite in gate1.load_tau(*write(tmp_path, files))}


def stops(tmp_path: Path, files: dict[str, Records]) -> None:
    with pytest.raises(SystemExit) as stop:
        gate1.load_tau(*write(tmp_path, files))
    assert stop.value.code not in (None, 0)


def suite_of(setup: str, rate: Callable[[int], float], seed: int = 7) -> Suite:
    """A hand-seeded suite with odd task ids; rate(run) is that run's pass probability."""
    n, count = SHAPE[setup]
    rng = random.Random(seed)
    runs = tuple(sum(1 << t for t in range(n) if rng.random() < rate(r)) for r in range(count))
    return Suite(setup, tuple(3 * t + 11 for t in range(n)), runs)


def suite_with_passes(setup: str, passes: int) -> Suite:
    """Exactly `passes` passes over all runs, spread over the runs round-robin."""
    n, count = SHAPE[setup]
    runs = [0] * count
    for p in range(passes):
        runs[p % count] |= 1 << (p // count)
    assert sum(run.bit_count() for run in runs) == passes
    return Suite(setup, tuple(range(n)), tuple(runs))


# --- the outcome rule ---------------------------------------------------------------------


def test_registered_shape() -> None:
    assert gate1.TAU_SHAPE == SHAPE


@pytest.mark.parametrize("reward", [1, 1.0])
def test_is_pass_accepts_the_number_one(reward: object) -> None:
    assert gate1.is_pass(reward) is True


@pytest.mark.parametrize(
    "reward", [True, False, "1", "1.0", None, 0.5, 0.9999999, 2, 0, 0.0, -1, [1], {"r": 1}]
)
def test_is_pass_rejects_everything_else(reward: object) -> None:
    assert gate1.is_pass(reward) is False


def test_rewards_as_read_from_json(tmp_path: Path) -> None:
    """Task t of trial 0 carries one odd reward; only the JSON numbers equal to 1 pass."""
    odd = [1, 1.0, True, "1", None, 0.5, 0.9999999, 2, [1], False, 0, {"reward": 1}, "pass"]
    files = good()
    files[SMALL] = records(50, 4, lambda t, r: odd[t] if r == 0 and t < len(odd) else 0)
    suite = load(tmp_path, files)[SMALL]
    assert suite.runs == (0b11, 0, 0, 0)


def test_missing_reward_is_a_fail_and_does_not_stop(tmp_path: Path) -> None:
    files = good()
    for record in files[SMALL]:
        if record["trial"] == 2 and record["task_id"] in (0, 5, 49):
            del record["reward"]
    suite = load(tmp_path, files)[SMALL]
    everything = (1 << 50) - 1
    missing = (1 << 0) | (1 << 5) | (1 << 49)
    assert suite.runs == (everything, everything, everything & ~missing, everything)


# --- load_tau: structure --------------------------------------------------------------------


def test_load_good_files(tmp_path: Path) -> None:
    suites = gate1.load_tau(*write(tmp_path, good()))
    assert [suite.setup for suite in suites] == sorted(SHAPE)
    for suite in suites:
        n, count = SHAPE[suite.setup]
        assert suite.tasks == tuple(range(n))
        assert suite.runs == ((1 << n) - 1,) * count


def test_manifest_order_does_not_matter(tmp_path: Path) -> None:
    files = good()
    backwards = {setup: files[setup] for setup in sorted(files, reverse=True)}
    suites = gate1.load_tau(*write(tmp_path, backwards))
    assert [suite.setup for suite in suites] == sorted(SHAPE)


def test_hash_mismatch_stops(tmp_path: Path) -> None:
    directory, manifest = write(tmp_path, good())
    target = directory / f"{SMALL}.json"
    target.write_bytes(target.read_bytes() + b"\n")  # still valid JSON, same records
    with pytest.raises(SystemExit):
        gate1.load_tau(directory, manifest)


@pytest.mark.parametrize("field", ["task_id", "trial"])
@pytest.mark.parametrize("value", ["3", 3.0, 3.5, True, False, None])
def test_task_id_or_trial_that_is_not_an_integer_stops(
    tmp_path: Path, field: str, value: object
) -> None:
    """Also when the bad value would otherwise fit: 3.0, "3" and true stand where 3 or 1 was."""
    files = good()
    slot = 1 if value is True else 0 if value is False else 3
    for record in files[SMALL]:
        if record["task_id"] == slot and record["trial"] == slot:
            record[field] = value
    stops(tmp_path, files)


@pytest.mark.parametrize("field", ["task_id", "trial"])
def test_missing_task_id_or_trial_stops(tmp_path: Path, field: str) -> None:
    files = good()
    del files[SMALL][17][field]
    stops(tmp_path, files)


@pytest.mark.parametrize(
    ("setup", "tasks", "trials"),
    [
        (SMALL, 49, 4),
        (SMALL, 51, 4),
        (SMALL, 50, 3),
        (SMALL, 50, 5),
        (SMALL, 50, 8),
        (SMALL, 115, 4),
        ("gpt-4o-retail", 50, 4),
        ("sonnet-35-new-airline", 50, 4),
        ("sonnet-35-new-retail", 115, 7),
    ],
)
def test_wrong_number_of_tasks_or_trials_stops(
    tmp_path: Path, setup: str, tasks: int, trials: int
) -> None:
    files = good()
    files[setup] = records(tasks, trials)
    stops(tmp_path, files)


def test_repeated_pair_stops(tmp_path: Path) -> None:
    files = good()
    files[SMALL].append(dict(files[SMALL][17]))
    stops(tmp_path, files)


def test_missing_pair_stops(tmp_path: Path) -> None:
    files = good()
    del files[SMALL][17]
    stops(tmp_path, files)


def test_repeated_pair_in_place_of_a_missing_one_stops(tmp_path: Path) -> None:
    """200 records, 50 tasks and 4 trials, but one pair twice and one pair absent."""
    files = good()
    files[SMALL][17] = dict(files[SMALL][18])
    stops(tmp_path, files)


@pytest.mark.parametrize("gone", sorted(SHAPE))
def test_manifest_with_a_missing_file_stops(tmp_path: Path, gone: str) -> None:
    files = good()
    del files[gone]
    stops(tmp_path, files)


def test_manifest_with_an_extra_file_stops(tmp_path: Path) -> None:
    files = good()
    files["gpt-4o-other"] = records(50, 4)
    stops(tmp_path, files)


def test_manifest_with_a_file_named_twice_stops(tmp_path: Path) -> None:
    directory, manifest = write(tmp_path, good())
    text = manifest.read_text(encoding="utf-8")
    manifest.write_text(text + text.splitlines(keepends=True)[0], encoding="utf-8")
    with pytest.raises(SystemExit):
        gate1.load_tau(directory, manifest)


# --- load_tau: order of runs and tasks -------------------------------------------------------


def test_runs_ascend_by_trial_and_tasks_ascend_numerically(tmp_path: Path) -> None:
    """Trials 22, 3, 10, 7 and ids such as 9, 10, 100: text order would get both wrong."""
    trials = [22, 3, 10, 7]
    ids = [7 * t + 2 for t in range(50)]  # 2, 9, 16, ..., 100, ..., 345
    assert sorted(map(str, ids)) != [str(i) for i in ids]
    assert sorted(map(str, trials)) != [str(t) for t in sorted(trials)]
    body = [
        # trial value v passes exactly the tasks whose position is divisible by v
        {"task_id": ids[t], "trial": v, "reward": 1 if t % v == 0 else 0, "info": {}, "traj": []}
        for v in trials
        for t in range(50)
    ]
    random.Random(3).shuffle(body)
    files = good()
    files[SMALL] = body
    suite = load(tmp_path, files)[SMALL]
    assert suite.tasks == tuple(sorted(ids))
    assert suite.runs == tuple(sum(1 << t for t in range(50) if t % v == 0) for v in (3, 7, 10, 22))
    totals = json.loads(gate0.lines([{"run_totals": [run.bit_count() for run in suite.runs]}]))
    assert totals["run_totals"] == [17, 8, 5, 3]


def test_negative_and_large_ids_sort_as_numbers(tmp_path: Path) -> None:
    ids = [-5, 1000, *range(1, 49)]
    body = [
        {"task_id": i, "trial": r, "reward": 1 if i in (-5, 1000) and r == 1 else 0}
        for r in range(4)
        for i in ids
    ]
    files = good()
    files[SMALL] = body
    suite = load(tmp_path, files)[SMALL]
    assert suite.tasks == (-5, *range(1, 49), 1000)
    assert suite.runs == (0, 1 | 1 << 49, 0, 0)


# --- splits_tau -------------------------------------------------------------------------------


@pytest.mark.parametrize("count", [4, 8])
def test_k1_is_every_ordered_pair_b_then_c(count: int) -> None:
    found = gate1.splits_tau(SMALL, 1, count)
    expected = []
    for b in range(count):
        for c in range(count):
            if b != c:
                expected.append(((b,), (c,)))
    assert found == expected
    assert len(found) == count * (count - 1)
    assert found[0] == ((0,), (1,)) and found[count - 1] == ((1,), (0,))
    assert found[-1] == ((count - 1,), (count - 2,))


@pytest.mark.parametrize(
    ("setup", "k"),
    [(setup, k) for setup, (_, count) in SHAPE.items() for k in range(2, count // 2 + 1)],
)
def test_hashed_splits(setup: str, k: int) -> None:
    count = SHAPE[setup][1]
    found = gate1.splits_tau(setup, k, count)
    assert len(found) == 200
    assert found == gate1.splits_tau(setup, k, count)
    for i, (old, new) in enumerate(found):
        assert len(old) == len(new) == k
        assert len(set(old) | set(new)) == 2 * k
        assert set(old) | set(new) <= set(range(count))
        order = sorted(
            range(count), key=lambda run: sha(f"gate-1|T|A|{setup}|k={k}|i={i}|run={run}")
        )
        assert (old, new) == (tuple(order[:k]), tuple(order[k : 2 * k]))


def test_one_split_by_hand() -> None:
    """Split 137 at k=3 of an 8-trial setup, digest by digest."""
    setup, k, i = "sonnet-35-new-retail", 3, 137
    digests = {}
    for run in range(8):
        text = "gate-1|T|A|" + setup + "|k=" + str(k) + "|i=" + str(i) + "|run=" + str(run)
        digests[run] = hashlib.sha256(text.encode("utf-8")).hexdigest()
    assert all(len(d) == 64 and d == d.lower() for d in digests.values())
    order = [run for _, run in sorted((d, run) for run, d in digests.items())]
    old, new = gate1.splits_tau(setup, k, 8)[i]
    assert list(old) == order[:3]
    assert list(new) == order[3:6]


def test_splits_depend_on_setup_and_budget() -> None:
    a = gate1.splits_tau("sonnet-35-new-airline", 2, 8)
    assert a != gate1.splits_tau("sonnet-35-new-retail", 2, 8)
    assert [s[0] + s[1] for s in a] != [
        s[0][:2] + s[1][:2] for s in gate1.splits_tau("sonnet-35-new-airline", 3, 8)
    ]
    assert len({s for s in a}) > 20  # not one split repeated


# --- rows_tau ---------------------------------------------------------------------------------


def by_key(rows: list[dict[str, Any]]) -> dict[tuple[int, int], dict[str, Any]]:
    found = {(r["k"], r["loss"]): r for r in rows}
    assert len(found) == len(rows)
    return found


def check_row(r: dict[str, Any], setup: str) -> None:
    n, count = SHAPE[setup]
    assert set(r) == ROW_KEYS
    assert (r["part"], r["setup"], r["set"], r["n"]) == ("T", setup, "all", n)
    assert r["splits"] == (count * (count - 1) if r["k"] == 1 else 200)
    assert set(r["stakes"]) == set(STAKE_SETS)
    assert set(r["gates"]) == set(STAKE_SETS)  # no tost, tost_bonf or run_t in part T
    assert set(r["interval"]) == set(STAKE_SETS)
    assert r["stakes"]["shipped"] == [16, 32]
    assert r["stakes"]["wide"] == [4, 8, 16, 32]
    for name in STAKE_SETS:
        units = r["stakes"][name]
        assert units == sorted(set(units))
        assert all(type(a) is int and 1 <= a <= 32 for a in units)
        gates = r["gates"][name]
        assert len(gates) == 3 and sum(gates) == r["splits"]
        assert all(type(c) is int and c >= 0 for c in gates)
        stats = r["interval"][name]
        assert set(stats) == FIELDS
        assert all(type(v) is int for v in stats.values())
        assert 0 <= stats["claims_more"] <= r["splits"]
        assert 0 <= stats["claims_less"] <= r["splits"]
        assert stats["lo_sum"] < stats["hi_sum"]
    # canonical form: one line, integers only, and it reads back as the same row
    (line,) = gate0.lines([r]).splitlines()
    assert json.loads(line) == r
    assert "." not in line.replace(setup, "") and "true" not in line and "false" not in line


def scaled(n: int, k: int, num: int, den: int) -> int:
    """The registered scaled stake, by search over a = 1..32."""
    fits = [a for a in range(1, 33) if a * a * n * k * num <= 37 * 4096 * den]
    return max(fits) if fits else 1


def test_rows_small_setup_keys_budgets_and_stakes() -> None:
    rows = gate1.rows_tau(suite_of(SMALL, lambda r: 0.5))
    found = by_key(rows)
    assert set(found) == {(k, loss) for k in (1, 2) for loss in (0, 2, 5, 10)}
    for r in rows:
        check_row(r, SMALL)
        assert r["stakes"]["scaled_1"] == [scaled(50, r["k"], 1, 1)]
        assert r["stakes"]["scaled_2"] == sorted(
            {scaled(50, r["k"], c, d) for c, d in ((1, 2), (1, 1))}
        )
        assert r["stakes"]["scaled_3"] == sorted(
            {scaled(50, r["k"], c, d) for c, d in ((1, 2), (1, 1), (2, 1))}
        )
    assert found[(2, 0)]["stakes"]["scaled_1"] == [32]  # as the registration states
    assert gate1.rows_tau(suite_of(SMALL, lambda r: 0.5)) == rows


@pytest.mark.parametrize(
    ("setup", "budgets", "at_largest"),
    [
        ("gpt-4o-retail", (1, 2), 25),
        ("sonnet-35-new-airline", (1, 2, 3, 4), 27),
        ("sonnet-35-new-retail", (1, 2, 3, 4), 18),
    ],
)
def test_rows_other_setups_budgets_and_registered_stakes(
    setup: str, budgets: tuple[int, ...], at_largest: int
) -> None:
    """Budgets are 1..R/2, and scaled_1 at the largest budget is the stake the text names."""
    rows = gate1.rows_tau(suite_of(setup, lambda r: 0.6))
    found = by_key(rows)
    assert set(found) == {(k, loss) for k in budgets for loss in (0, 2, 5, 10)}
    for r in rows:
        check_row(r, setup)
    assert found[(budgets[-1], 0)]["stakes"]["scaled_1"] == [at_largest]
    assert found[(budgets[-1], 0)]["stakes"]["scaled_1"] == [
        scaled(SHAPE[setup][0], budgets[-1], 1, 1)
    ]


@pytest.mark.parametrize(
    ("passes", "losses"),
    [
        (40, {0, 2, 5, 10}),  # exactly 20%: 100P = 2*10*R*n, not skipped
        (39, {0, 2, 5}),  # under 20%: no 10-point rows
        (30, {0, 2, 5}),
        (20, {0, 2, 5}),  # exactly 10%
        (19, {0, 2}),
        (8, {0, 2}),  # exactly 4%
        (7, {0}),
        (0, {0}),  # no pass at all: class A only, and no division by zero
    ],
)
def test_skipped_losses_keep_class_a(passes: int, losses: set[int]) -> None:
    """A loss L is skipped exactly when 100*P < 2*L*R*n; R*n is 200 here."""
    assert losses == {0} | {loss for loss in (2, 5, 10) if not 100 * passes < 2 * loss * 4 * 50}
    rows = gate1.rows_tau(suite_with_passes(SMALL, passes))
    assert set(by_key(rows)) == {(k, loss) for k in (1, 2) for loss in losses}
    for r in rows:
        check_row(r, SMALL)


def test_identical_runs_make_no_wrong_statement_on_class_a() -> None:
    """No task differs between runs, so no interval can exclude 0 and nothing is blocked."""
    one = sum(1 << t for t in range(0, 50, 2))
    rows = by_key(gate1.rows_tau(Suite(SMALL, tuple(range(50)), (one,) * 4)))
    for k in (1, 2):
        r = rows[(k, 0)]
        for name in STAKE_SETS:
            assert r["gates"][name][0] == 0
            assert r["interval"][name]["claims_more"] == 0
            assert r["interval"][name]["claims_less"] == 0
            assert r["interval"][name]["lo_sum"] < 0 < r["interval"][name]["hi_sum"]


def test_a_large_real_drop_is_blocked_and_never_called_a_gain() -> None:
    """Runs 0 and 1 pass everything, runs 2 and 3 nothing: 100 points either way."""
    full = (1 << 50) - 1
    rows = by_key(gate1.rows_tau(Suite(SMALL, tuple(range(50)), (full, full, 0, 0))))
    pairs = [(b, c) for b in range(4) for c in range(4) if b != c]
    drops = sum(1 for b, c in pairs if b < 2 <= c)
    gains = sum(1 for b, c in pairs if c < 2 <= b)
    assert (drops, gains) == (4, 4)
    for name in STAKE_SETS:
        block, passed, _ = rows[(1, 0)]["gates"][name]
        assert block == drops
        # 50 ties in one round cannot reach the bar of 40, so equal runs stay open
        assert passed == gains
        assert rows[(1, 0)]["interval"][name]["claims_more"] == drops
        assert rows[(1, 0)]["interval"][name]["claims_less"] == gains


# --- class B: the planted flips -----------------------------------------------------------------


def record_calls(monkeypatch: pytest.MonkeyPatch) -> list[tuple[list[int], list[int]]]:
    calls: list[tuple[list[int], list[int]]] = []
    real = core.evaluate

    def spy(base: Any, cand: Any, *rest: Any, **named: Any) -> Any:
        calls.append((list(base), list(cand)))
        return real(base, cand, *rest, **named)

    monkeypatch.setattr(core, "evaluate", spy)
    return calls


def planted(suite: Suite, k: int, i: int, run: int, loss: int) -> int:
    """New-side run `run` after the registered flips, from the inequality alone."""
    n, count = len(suite.tasks), len(suite.runs)
    passes = sum(r.bit_count() for r in suite.runs)
    after = suite.runs[run]
    for position, task_id in enumerate(suite.tasks):
        text = f"gate-1|T|flip|{suite.setup}|k={k}|i={i}|{task_id}|run={run}"
        u = int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:16], 16)
        if u * 100 * passes < loss * count * n * 2**64:
            after &= ~(1 << position)
    return after


def test_every_planted_flip_by_hand(monkeypatch: pytest.MonkeyPatch) -> None:
    """Each comparison the program evaluates is the one the registered inequality gives.

    The suite has odd task ids (11, 14, ...), so a draw hashed with a task's position
    instead of its id would show.
    """
    suite = suite_of(SMALL, lambda r: 0.45 + 0.1 * r)
    calls = record_calls(monkeypatch)
    gate1.rows_tau(suite)
    plan = [(k, i, old, new) for k in (1, 2) for i, (old, new) in enumerate(_splits(k))]
    assert len(plan) == 12 + 200
    assert len(calls) == 4 * len(plan)
    flips = kept = 0
    for at, (k, i, old, new) in enumerate(plan):
        same, *losses = calls[4 * at : 4 * at + 4]
        assert same == ([suite.runs[r] for r in old], [suite.runs[r] for r in new])
        for loss, (base, cand) in zip((2, 5, 10), losses, strict=True):
            assert base == [suite.runs[r] for r in old]  # old runs are never flipped
            assert cand == [planted(suite, k, i, run, loss) for run in new]
            for run, after in zip(new, cand, strict=True):
                assert after & ~suite.runs[run] == 0  # only passes change
                flips += (suite.runs[run] & ~after).bit_count()
                kept += after.bit_count()
    assert flips > 500 and kept > 500


def _splits(k: int) -> list[tuple[tuple[int, ...], tuple[int, ...]]]:
    """Class A splits of the 4-trial small setup, from the registration text alone."""
    if k == 1:
        return [((b,), (c,)) for b in range(4) for c in range(4) if b != c]
    found = []
    for i in range(200):
        order = sorted(range(4), key=lambda run: sha(f"gate-1|T|A|{SMALL}|k={k}|i={i}|run={run}"))
        found.append((tuple(order[:k]), tuple(order[k : 2 * k])))
    return found


def test_one_planted_flip_decision_spelled_out(monkeypatch: pytest.MonkeyPatch) -> None:
    """Split 0 at k=2, 10-point loss: one pass that flips and one that stays, by hand."""
    suite = suite_of(SMALL, lambda r: 0.45 + 0.1 * r)
    n, count = 50, 4
    passes = sum(run.bit_count() for run in suite.runs)
    old, new = _splits(2)[0]
    run = new[0]
    draws = {}
    for position, task_id in enumerate(suite.tasks):
        if suite.runs[run] >> position & 1:
            text = "gate-1|T|flip|" + SMALL + "|k=2|i=0|" + str(task_id) + "|run=" + str(run)
            draws[position] = int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:16], 16)
    low = min(draws, key=lambda p: draws[p])
    high = max(draws, key=lambda p: draws[p])
    # the smallest draw of the run's passes flips at 10 points, the largest does not
    assert draws[low] * 100 * passes < 10 * count * n * 2**64
    assert not draws[high] * 100 * passes < 10 * count * n * 2**64

    calls = record_calls(monkeypatch)
    gate1.rows_tau(suite)
    base, cand = calls[4 * 12 + 3]  # 12 splits at k=1, then split 0: same, 2, 5, 10
    assert base == [suite.runs[r] for r in old]
    assert cand[0] >> low & 1 == 0
    assert cand[0] >> high & 1 == 1
    for position, u in draws.items():
        assert (cand[0] >> position & 1 == 0) == (u * 100 * passes < 10 * count * n * 2**64)


def test_flip_boundary_is_strict() -> None:
    """u*100*P < L*R*n*2^64 is strict: the program's integer limit must agree at the edge."""
    for passes, loss in [(40, 10), (100, 5), (128, 2), (200, 10), (125, 10), (1, 2)]:
        right = loss * 4 * 50 * 2**64
        limit = (right - 1) // (100 * passes)  # the form rows_tau uses: flip when u <= limit
        assert limit * 100 * passes < right
        assert not (limit + 1) * 100 * passes < right


def test_planted_loss_lowers_the_new_side(monkeypatch: pytest.MonkeyPatch) -> None:
    """Over all k=2 splits a 10-point loss removes about 10 points of the n tasks per run."""
    suite = suite_of(SMALL, lambda r: 0.5)
    calls = record_calls(monkeypatch)
    gate1.rows_tau(suite)
    removed = runs = 0
    for at in range(12, 212):
        (_, same), (_, lossy) = calls[4 * at], calls[4 * at + 3]
        for before, after in zip(same, lossy, strict=True):
            removed += (before & ~after).bit_count()
            runs += 1
    assert runs == 400
    assert 4.0 < removed / runs < 6.0  # 10 points of 50 tasks is 5 per run
