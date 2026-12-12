"""Tests of the Same-1 count on made-up records with known answers.

Run from the repository root: .venv/bin/pytest plan/exec/v2/study/same-1/tests -q
"""

from __future__ import annotations

import hashlib
import io
import json
import math
import sys
import zipfile
from fractions import Fraction
from pathlib import Path
from typing import Any

import pytest

STUDY = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(STUDY))

import same1  # noqa: E402

# The spec checks the Wilson ends against this private helper by name (SPEC.md, Files).
from arci.plan_change import _wilson_95  # noqa: E402  # pyright: ignore[reportPrivateUsage]
from arci.stats import wilson  # noqa: E402

COMMIT = "1" * 40
OTHER = "2" * 40


def sha(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()


def lines(rows: list[Any]) -> bytes:
    return "".join(json.dumps(r) + "\n" for r in rows).encode("utf-8")


class Repo:
    """Files of made-up commits, served to same1.Store as `git cat-file --batch` would."""

    def __init__(self) -> None:
        self.files: dict[tuple[str, str], bytes] = {}
        self.entries: list[dict[str, Any]] = []

    def add(self, name: str, path: str, body: bytes, kind: str = "git-blob", **extra: Any) -> None:
        self.files[(COMMIT, path)] = body
        entry = {"set": name, "kind": kind, "commit": COMMIT, "path": path, "sha256": sha(body)}
        self.entries.append({**entry, **extra})

    def add_manifest(self, name: str, path: str, body: bytes, files: int, pin: str) -> None:
        script = f'PIN = "{pin}"\n'.encode()
        self.files[(OTHER, path + ".fetch.py")] = script
        fetch = {"commit": OTHER, "path": path + ".fetch.py", "sha256": sha(script)}
        self.add(name, path, body, "external-manifest", files=files, revision=pin, fetch=fetch)

    def store(self) -> same1.Store:
        inputs = {
            "schema": "same-1-inputs/1",
            "commits": [{"commit": COMMIT}, {"commit": OTHER}],
            "inputs": self.entries,
        }
        return same1.Store(inputs, lambda specs: [self.files.get(s) for s in specs])


# --- exact numbers -------------------------------------------------------------------------


def wilson_cases() -> list[tuple[int, int]]:
    cases = [(d, n) for n in range(1, 41) for d in range(n + 1)]
    for n in (60, 80, 95, 96, 108, 160, 191, 1000, 1535, 1536, 3072, 8000, 9999, 10000):
        cases += [(d, n) for d in sorted({0, 1, 2, n // 7, n // 3, n // 2, n - 1, n})]
    return cases


@pytest.mark.parametrize(("d", "n"), wilson_cases())
def test_wilson_matches_arci_stats(d: int, n: int) -> None:
    low, high = same1.wilson_ppm(d, n)
    float_low, float_high = wilson(d, n)
    assert abs(low - float_low * 1e6) <= 1
    assert abs(high - float_high * 1e6) <= 1


@pytest.mark.parametrize("n", [1, 2, 3, 16, 80, 3072, 10000, 10001, 16000, 20000])
def test_wilson_matches_plan_change_for_every_n(n: int) -> None:
    for d in sorted({0, 1, 2, n // 9, n // 2, n - 1, n} & set(range(n + 1))):
        low, high = same1.wilson_ppm(d, n)
        float_low, float_high = _wilson_95(d, n)
        assert abs(low - float_low * 1e6) <= 1
        assert abs(high - float_high * 1e6) <= 1


def test_wilson_ends_are_exact_at_zero_and_all() -> None:
    for n in (1, 8, 95, 16000):
        assert same1.wilson_ppm(0, n)[0] == 0
        assert same1.wilson_ppm(n, n)[1] == 10**6
        assert same1.wilson_ppm(0, n)[1] < 10**6


def test_wilson_rounds_outward() -> None:
    d, n = 179, 3072
    c = (d + same1.Z / 2) / (n + same1.Z)
    w = same1.Z * (Fraction(d * (n - d), n) + same1.Z / 4) / (n + same1.Z) ** 2
    low, high = same1.wilson_ppm(d, n)
    # low is the largest integer at or below the exact end, high the smallest at or above it
    assert c * 10**6 - low >= 0 and (c * 10**6 - low) ** 2 >= w * 10**12
    assert (c * 10**6 - (low + 1)) < 0 or (c * 10**6 - (low + 1)) ** 2 < w * 10**12
    assert high - c * 10**6 >= 0 and (high - c * 10**6) ** 2 >= w * 10**12
    assert ((high - 1) - c * 10**6) < 0 or ((high - 1) - c * 10**6) ** 2 < w * 10**12


def test_interval_ppm_by_hand() -> None:
    assert same1.interval_ppm(Fraction(1, 2), Fraction(0)) == (500000, 500000)
    assert same1.interval_ppm(Fraction(1, 2), Fraction(1, 100)) == (400000, 600000)
    assert same1.interval_ppm(Fraction(1, 3), Fraction(0)) == (333333, 333334)
    assert same1.interval_ppm(Fraction(1, 100), Fraction(1, 25)) == (0, 210000)
    assert same1.interval_ppm(Fraction(99, 100), Fraction(1, 25)) == (790000, 10**6)


@pytest.mark.parametrize("n", [1, 2, 8, 16, 80, 95, 191, 3072])
def test_zero_bound(n: int) -> None:
    k = same1.zero_bound_ppm(n)
    assert 40 * (10**6 - k) ** n <= 10 ** (6 * n)
    assert k == 0 or 40 * (10**6 - k + 1) ** n > 10 ** (6 * n)
    assert abs(k - (1 - 0.025 ** (1 / n)) * 1e6) <= 1


def test_zero_bound_one_pair_is_exact() -> None:
    assert same1.zero_bound_ppm(1) == 975000


def test_thresholds_are_exact_fractions() -> None:
    gaps = [Fraction(-3, 24), Fraction(-2, 24), Fraction(3, 24), Fraction(2, 24)]
    assert same1.threshold_counts(gaps) == (1, 1, 2, 2)
    edges = [Fraction(-1, 10), Fraction(1, 10), Fraction(-1, 20), Fraction(1, 20)]
    assert same1.threshold_counts(edges) == (1, 1, 2, 2)
    below = [Fraction(-99999, 1000000), Fraction(49999, 1000000)]
    assert same1.threshold_counts(below) == (0, 0, 1, 0)


def test_root_ppm_and_sample_sd() -> None:
    assert same1.root_ppm(Fraction(1, 4)) == 500000
    assert same1.root_ppm(Fraction(2)) == 1414213
    values = [Fraction(1, 12), Fraction(1, 6), Fraction(1, 12), Fraction(-1, 12), Fraction(1, 12)]
    assert same1.sample_variance(values) == Fraction(1, 120)


def test_task_set_sorts_integer_ids_as_numbers() -> None:
    assert same1.task_set_id((2, 10)) == sha(b"2\n10")[:12]
    assert same1.task_set_id(("b", "a10")) == sha(b"b\na10")[:12]


def test_disjoint_pairing() -> None:
    runs = [(same1.PASS,) * 2 for _ in range(10)]
    made = same1.pairs_of_runs(runs, [f"run-{i}" for i in range(10)])
    assert [(i, j) for i, j, _ in made] == [(0, 1), (2, 3), (4, 5), (6, 7), (8, 9)]
    assert (made[0][2].first, made[0][2].second) == ("run-0", "run-1")
    odd = same1.pairs_of_runs(runs[:5], list("abcde"))
    assert [(i, j) for i, j, _ in odd] == [(0, 1), (2, 3)]


# --- rows ----------------------------------------------------------------------------------


def unit(pairs: list[tuple[str, str]], tasks: int = 4, **kw: Any) -> same1.Unit:
    made = [
        same1.Pair(f"r{k}/baseline", f"r{k}/candidate", tuple(a), tuple(b))
        for k, (a, b) in enumerate(pairs, start=1)
    ]
    ids = tuple(f"t{i}" for i in range(tasks))
    runs = [side for p in made for side in (p.a, p.b)]
    return same1.Unit("live1", "X", "X", COMMIT, ids, made, runs, **kw)


def test_void_pairs_are_left_out_and_counted() -> None:
    u = unit([("PPFV", "PFFP"), ("PPPP", "VPPF"), ("FFFF", "PPFF")])
    row = same1.paired_row("live1", u.id, [u], "X")
    s, g = row.setups, row.gaps
    assert (s["pairs_scored"], s["pairs_void"]) == (10, 2)
    assert (s["differ"], s["first_only"], s["second_only"], s["both_pass"]) == (4, 2, 2, 3)
    assert s["share"] == "2/5" and s["differ_arg"] == "4/10" and s["agreement_arg"] == "6/10"
    assert s["pass_rate"] == "1/2"
    assert g["gaps"] == ["-1/3", "-1/3", "1/2"]
    assert g["blocks3"] == 1 and g["block3_gaps"] == ["0/1"]
    assert g["run_spread"] == "1/1"
    assert s["tasks_differed"] == 3
    assert s["zero_upper_ppm"] is None and s["differ_arg_accepted"] is True
    assert s["all_pairs_differ"] is None and s["gap_spans"] is None


def test_gap_counts_use_exact_ten_points() -> None:
    first = "P" * 3 + "F" * 21
    u = unit([(first, "F" * 24), ("P" + "F" * 23, "F" * 24)], tasks=24)
    g = same1.paired_row("live1", u.id, [u], "X").gaps
    assert g["gaps"] == ["-1/8", "-1/24"]
    assert (g["drop10"], g["rise10"], g["drop5"], g["rise5"]) == (1, 0, 1, 0)
    assert g["blocks3"] == 0 and g["block3_gaps"] == [] and g["block3_drop10"] == 0


def test_zero_count_row() -> None:
    u = unit([("PPPP", "PPPP"), ("FFPP", "FFPP")])
    row = same1.paired_row("live1", u.id, [u], "X")
    assert row.setups["differ"] == 0 and row.setups["wilson_low_ppm"] == 0
    assert row.setups["zero_upper_ppm"] == same1.zero_bound_ppm(8)
    assert row.gaps["gap_sd_ppm"] == 0 and row.gaps["implied_sd1_ppm"] == 0


def test_a_run_pair_without_scored_pairs_stops() -> None:
    u = unit([("VVVV", "PPPP")])
    with pytest.raises(SystemExit):
        same1.paired_row("live1", u.id, [u], "X")


def test_pooled_units_need_one_task_set() -> None:
    a, b = unit([("PPPP", "PPPF")]), unit([("PPPPP", "PPPPF")], tasks=5)
    with pytest.raises(SystemExit):
        same1.paired_row("live2", "live2/pooled/X", [a, b], "X")


def test_pooled_row_joins_gaps_in_unit_order() -> None:
    pair_a = same1.Pair("1", "2", ("P", "P"), ("P", "F"))
    pair_b = same1.Pair("1", "2", ("F", "F"), ("P", "F"))
    a = same1.Unit("size0", "a", "s", COMMIT, ("t0", "t1"), [pair_a], [pair_a.a, pair_a.b], "PASS")
    b = same1.Unit("size0", "b", "s", COMMIT, ("t0", "t1"), [pair_b], [pair_b.a, pair_b.b], "PASS")
    rows = {r.id: r for r in same1.make_rows([b, a])}
    pooled = rows["size0/pooled/s"]
    assert pooled.gaps["gaps"] == ["-1/2", "1/2"]
    assert pooled.setups["units"] == 2 and pooled.setups["stored_verdict"] is None
    assert pooled.setups["runs"] == 4 and pooled.gaps["run_spread"] == "1/1"
    assert rows["size0/unit/a"].setups["stored_verdict"] == "PASS"
    assert rows["size0/unit/a"].gaps["run_spread"] is None


def test_unpaired_row_counts_every_pair_of_runs() -> None:
    runs = [("P", "P", "F"), ("P", "F", "F"), ("F", "P", "F"), ("P", "P", "F")]
    pairs = [p for _, _, p in same1.pairs_of_runs(runs, ["0", "1", "2", "3"])]
    u = same1.Unit("gate1", "s", "s", COMMIT, (1, 2, 10), pairs, runs, unpaired=True)
    s = same1.paired_row("gate1", u.id, [u], "s").setups
    # task 1: k=3 of 4 -> 3 differing pairs of 6; task 2: the same; task 10: none
    assert (s["all_pairs_differ"], s["all_pairs_scored"]) == (6, 18)
    assert s["all_pairs_share"] == "1/3" and s["all_pairs_differ_arg"] == "6/18"
    xs = [Fraction(1, 2), Fraction(1, 2), Fraction(0)]
    assert (s["all_pairs_low_ppm"], s["all_pairs_high_ppm"]) == same1.task_interval_ppm(xs)
    assert (s["differ"], s["first_only"], s["pairs_scored"], s["run_pairs"]) == (2, 1, 6, 2)


def test_offline_rows() -> None:
    totals = [100, 103, 99, 97, 104, 100, 101, 100, 98, 102]
    c = [300, 50, 30, 20, 10, 10, 10, 10, 20, 10, 30]
    row = same1.offline_row(same1.Offline("gate0", "s", COMMIT, 500, totals, c))
    s, g = row.setups, row.gaps
    assert s["mode"] == "offline" and s["differ"] is None and s["task_set"] is None
    assert (s["runs"], s["run_pairs"], s["pairs_scored"], s["pairs_void"]) == (10, 5, 2500, 0)
    assert s["pass_rate"] == frac(sum(totals), 5000)
    assert s["all_pairs_differ"] == sum(k * (10 - k) * ck for k, ck in enumerate(c))
    assert s["all_pairs_scored"] == 22500 and s["wilson_low_ppm"] is None
    assert g["gaps"] == ["3/500", "-1/250", "-1/125", "-1/500", "1/125"]
    assert g["block3_gaps"] == [frac(3 - 2 - 4, 1500)]
    assert g["run_spread"] == "7/500" and g["implied_sd1_ppm"] is None
    one = same1.offline_row(same1.Offline("gate1", "s", COMMIT, 50, [21, 22, 20, 21], None))
    assert one.setups["all_pairs_differ"] is None and one.gaps["gaps"] == ["1/50", "1/50"]


def frac(a: int, b: int) -> str:
    return same1.frac(Fraction(a, b))


def test_pairs_file_lines() -> None:
    u = unit([("PPFV", "PFFP")])
    data = same1.pairs_bytes([u])
    rows = [json.loads(x) for x in data.decode().splitlines()]
    assert rows[0] == {"id": "live1/unit/X", "tasks": ["t0", "t1", "t2", "t3"]}
    assert rows[1] == {
        "id": "live1/unit/X",
        "pair": 1,
        "first": "r1/baseline",
        "second": "r1/candidate",
        "a": "PPFV",
        "b": "PFFP",
    }
    assert data.endswith(b"\n") and b" " not in data
    gate = same1.Unit("gate0", "g", "g", COMMIT, ("t",), [], [], unpaired=True)
    assert same1.pairs_bytes([gate]) == b""


# --- inputs --------------------------------------------------------------------------------


def test_store_refuses_a_hash_mismatch() -> None:
    repo = Repo()
    repo.add("x", "a/b.txt", b"hello")
    repo.files[(COMMIT, "a/b.txt")] = b"hellO"
    with pytest.raises(SystemExit, match="hash mismatch"):
        repo.store()


def test_store_refuses_a_missing_file() -> None:
    repo = Repo()
    repo.add("x", "a/b.txt", b"hello")
    del repo.files[(COMMIT, "a/b.txt")]
    with pytest.raises(SystemExit, match="missing file"):
        repo.store()


def test_store_reads_only_listed_files() -> None:
    repo = Repo()
    repo.add("x", "a/b.txt", b"hello")
    store = repo.store()
    assert store.get(COMMIT, "a/b.txt") == b"hello"
    with pytest.raises(SystemExit, match=r"not in inputs\.json"):
        store.get(COMMIT, "a/c.txt")
    assert store.kinds_read()["git-blob"] == 1


# --- Size-0 and Board-0 --------------------------------------------------------------------


def size0_zip(runs: dict[str, list[list[tuple[str, str, str]]]], verdict: str = "PASS") -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        for name, rounds in runs.items():
            folder = f"claims/{name}/store/{name}@{'ab' * 32}"
            rows = []
            for k, one_round in enumerate(rounds, start=1):
                for task, b, c in one_round:
                    for arm, outcome in (("baseline", b), ("candidate", c)):
                        rows.append(
                            {
                                "trial_id": f"r{k:06d}:{task}:clean:{arm}",
                                "pair_id": f"r{k:06d}:{task}:clean",
                                "arm": arm,
                                "task_id": task,
                                "outcome": outcome,
                                "contract": {"success": outcome == "PASS"},
                            }
                        )
            archive.writestr(f"{folder}/trials.jsonl", lines(rows))
            archive.writestr(f"{folder}/decision.json", json.dumps({"verdict": verdict}))
            archive.writestr(f"{folder}/events.jsonl", "")
            archive.writestr(f"claims/{name}/counts.json", "{}")
    return buf.getvalue()


def zip_repo(name: str, path: str, body: bytes, monkeypatch: pytest.MonkeyPatch) -> Repo:
    repo = Repo()
    repo.add(name, path, body, kind="zip-in-git")
    repo.add(name, path + ".sha256", f"{sha(body)}  x.zip\n".encode())
    monkeypatch.setitem(same1.ZIP_HASHES, name, sha(body))
    return repo


TASKS8 = [f"desk-{i:02d}" for i in range(8)]


def test_size0_reader(monkeypatch: pytest.MonkeyPatch) -> None:
    rounds = [[(t, "PASS", "PASS") for t in TASKS8] for _ in range(4)]
    rounds[1][0] = (TASKS8[0], "PASS", "FAIL")
    rounds[2][3] = (TASKS8[3], "ERROR", "PASS")
    body = size0_zip({"size0-d1-q4-clean": rounds, "size0-d2-q4-clean": rounds})
    store = zip_repo("size0", "s/claims.zip", body, monkeypatch).store()
    facts = same1.Facts()
    units = same1.read_size0(store, facts)
    assert facts.failures == []
    assert [u.label for u in units] == ["size0-d1-q4-clean", "size0-d2-q4-clean"]
    u = units[0]
    assert u.setup == "q4-clean" and u.verdict == "PASS" and u.tasks == tuple(TASKS8)
    assert [(p.first, p.second) for p in u.pairs][1] == ("r2/baseline", "r2/candidate")
    assert u.pairs[2].a[3] == same1.VOID
    assert facts.values["size0-rounds"] == {"pairs": 64, "rounds": 8, "runs": 2}
    assert facts.values["size0-scoring"] == {"trials": 128}
    assert facts.values["zip-hashes"] == {"size0": sha(body)}
    row = same1.paired_row("size0", u.id, [u], u.setup).setups
    assert (row["pairs_scored"], row["pairs_void"], row["differ"]) == (31, 1, 1)


def test_size0_refuses_a_round_without_eight_pairs(monkeypatch: pytest.MonkeyPatch) -> None:
    rounds = [[(t, "PASS", "PASS") for t in TASKS8], [(t, "PASS", "PASS") for t in TASKS8[:7]]]
    body = size0_zip({"size0-d1-q4-clean": rounds})
    store = zip_repo("size0", "s/claims.zip", body, monkeypatch).store()
    with pytest.raises(SystemExit, match="not 8 pairs"):
        same1.read_size0(store, same1.Facts())


def test_size0_archive_hash_must_match_its_sha256_file(monkeypatch: pytest.MonkeyPatch) -> None:
    body = size0_zip({"size0-d1-q4-clean": [[(t, "PASS", "PASS") for t in TASKS8]]})
    repo = zip_repo("size0", "s/claims.zip", body, monkeypatch)
    repo.entries.pop()
    repo.add("size0", "s/claims.zip.sha256", ("0" * 64 + "  claims.zip\n").encode())
    facts = same1.Facts()
    same1.read_size0(repo.store(), facts)
    assert any(f.startswith("zip-hashes") for f in facts.failures)


def board0_zip(outcomes: dict[str, list[tuple[str, str]]], task_of: Any = None) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        for model_day, pairs in outcomes.items():
            for i, (b, c) in enumerate(pairs):
                task = f"K-k{i}"
                rows = [
                    {"arm": "baseline", "task_id": task_of or task, "outcome": b},
                    {"arm": "candidate", "task_id": task_of or task, "outcome": c},
                ]
                archive.writestr(f"clean/board0-{model_day}-clean/{task}/trials.jsonl", lines(rows))
        archive.writestr("runs/board0-d1-M1-E/K-k0/trials.jsonl", "")
    return buf.getvalue()


def test_board0_reader(monkeypatch: pytest.MonkeyPatch) -> None:
    same = [("PASS", "PASS")] * 16
    one = [("PASS", "FAIL")] + [("FAIL", "FAIL")] * 15
    body = board0_zip({"d1-M1": same, "d2-M1": one})
    store = zip_repo("board0", "b.zip", body, monkeypatch).store()
    units = same1.read_board0(store, same1.Facts())
    assert [u.id for u in units] == ["board0/unit/d1-M1", "board0/unit/d2-M1"]
    assert units[1].setup == "M1" and units[1].pairs[0].counts() == (1, 0, 0, 0)
    rows = {r.id: r for r in same1.make_rows(list(units))}
    assert rows["board0/pooled/M1"].setups["differ_arg"] == "1/32"
    assert rows["board0/unit/d1-M1"].gaps["run_spread"] is None


def test_board0_refuses_an_unknown_task(monkeypatch: pytest.MonkeyPatch) -> None:
    body = board0_zip({"d1-M1": [("PASS", "PASS")] * 16}, task_of="K-other")
    store = zip_repo("board0", "b.zip", body, monkeypatch).store()
    with pytest.raises(SystemExit, match="unknown task"):
        same1.read_board0(store, same1.Facts())


# --- Reply-0 -------------------------------------------------------------------------------


def reply0_repo(extra_fail: bool = False) -> Repo:
    repo = Repo()
    folders = {
        "reply0-clean-4B-F0-F0-n7": ("FAIL", "FAIL"),
        "reply0-clean-4B-F1-F1-d3": ("FAIL", "FAIL"),
        "reply0-clean-4B-F1-F1-d4": ("FAIL", "FAIL"),
        "reply0-clean-4B-F2-F2-d4": ("FAIL", "FAIL"),
        "reply0-clean-4B-F2-F2-d8": ("FAIL", "FAIL"),
        "reply0-clean-4B-G2-G2-b1-both": ("PASS", "FAIL" if extra_fail else "PASS"),
        "reply0-unscripted-4B-F1-F1-n1": ("FAIL", "PASS"),
        "reply0-unscripted-4B-F2-F2-n4": ("PASS", "FAIL"),
        "reply0-unscripted-4B-G1-G1-g6": ("FAIL", "PASS"),
        "reply0-unscripted-12B-G1-G1-g6": ("PASS", "PASS"),
    }
    for folder, (b, c) in folders.items():
        parts = folder.split("-")
        cell, task = parts[3], "-".join(parts[5:])
        rows = [
            {"arm": arm, "task_id": f"{cell}-{task}", "condition_id": cell, "outcome": outcome}
            for arm, outcome in (("baseline", b), ("candidate", c))
        ]
        repo.add("reply0", f"p/reply-0/runs/{folder}/trials.jsonl", lines(rows))
    return repo


def test_reply0_reader() -> None:
    facts = same1.Facts()
    units = {u.label: u for u in same1.read_reply0(reply0_repo().store(), facts)}
    assert facts.failures == []
    assert sorted(units) == [
        "clean-4B-F0",
        "clean-4B-F1",
        "clean-4B-F2",
        "clean-4B-G2",
        "unscripted-12B-G1",
        "unscripted-4B-F1",
        "unscripted-4B-F2",
        "unscripted-4B-G1",
    ]
    assert units["clean-4B-G2"].tasks == ("G2-b1-both",)
    assert units["clean-4B-F1"].tasks == ("F1-d3", "F1-d4")
    assert [(p.first, p.second) for p in units["clean-4B-F1"].pairs] == [("baseline", "candidate")]
    assert facts.values["reply0-rows"] == {"clean": 6, "unscripted": 4}


def test_reply0_published_lists_must_match() -> None:
    facts = same1.Facts()
    same1.read_reply0(reply0_repo(extra_fail=True).store(), facts)
    assert facts.failures == []
    repo = reply0_repo()
    repo.entries = [e for e in repo.entries if "F2-F2-d8" not in e["path"]]
    facts = same1.Facts()
    same1.read_reply0(repo.store(), facts)
    assert any(f.startswith("reply0-published") for f in facts.failures)


def test_reply0_refuses_a_row_of_another_condition() -> None:
    repo = Repo()
    rows = [
        {"arm": "baseline", "task_id": "F1-n1", "condition_id": "F1", "outcome": "PASS"},
        {"arm": "candidate", "task_id": "F1-n1", "condition_id": "G1", "outcome": "PASS"},
    ]
    repo.add("reply0", "p/reply-0/runs/reply0-clean-4B-F1-F1-n1/trials.jsonl", lines(rows))
    with pytest.raises(SystemExit):
        same1.read_reply0(repo.store(), same1.Facts())


# --- check-change campaigns ----------------------------------------------------------------

LIVE_TASKS = [f"live1-{1000 + i}" for i in range(1, 5)]


def campaign_repo(
    rounds: list[tuple[dict[str, str], dict[str, str]]],
    schema: str = "arci-outcomes/1",
    verdict: str = "VERDICT: PASS (exit 0)",
    tamper: bool = False,
) -> Repo:
    """A campaign whose round-R/decision.json is made from the rounds, as ARCI writes it."""
    repo = Repo()
    root = "p/live-1/evidence/campaigns/G-CONTROL/campaign"
    history = []
    run = {"minus": 0, "zero": 0, "plus": 0, "errored": 0}
    per_task = {t: {"minus": 0, "zero": 0, "plus": 0, "errored": 0} for t in LIVE_TASKS}
    successes = {t: [0, 0] for t in LIVE_TASKS}
    for k, (base, cand) in enumerate(rounds, start=1):
        for arm, side in (("baseline", base), ("candidate", cand)):
            rows = [{"task_id": t, "outcome": o} for t, o in side.items()]
            repo.add("live1/G-CONTROL", f"{root}/round-{k:03d}/{arm}.snapshot.jsonl", lines(rows))
        for t in LIVE_TASKS:
            x, y = base.get(t), cand.get(t)
            key = (
                "errored"
                if x not in ("pass", "fail") or y not in ("pass", "fail")
                else "minus"
                if (x, y) == ("pass", "fail")
                else "plus"
                if (x, y) == ("fail", "pass")
                else "zero"
            )
            run[key] += 1
            per_task[t][key] += 1
            successes[t][0] += x == "pass"
            successes[t][1] += y == "pass"
        step: dict[str, Any] = {"round": k}
        if schema == "arci-outcomes/1":
            step["counts"] = dict(run)
        else:
            step["errored_pairs"] = run["errored"]
        history.append(step)
    if tamper:
        history[0] = {**history[0], "counts": {"minus": 9, "zero": 0, "plus": 0, "errored": 0}}
    decision = {
        "schema_version": schema,
        "rule": {"tasks": LIVE_TASKS},
        "history": history,
        "tasks": [
            {
                "task_id": t,
                "pairs": len(rounds),
                "baseline_successes": successes[t][0],
                "candidate_successes": successes[t][1],
                "counts": per_task[t],
            }
            for t in LIVE_TASKS
        ],
    }
    path = f"{root}/round-{len(rounds):03d}/decision.json"
    repo.add("live1/G-CONTROL", path, json.dumps(decision).encode())
    repo.add("live1/G-CONTROL", f"{root}/verdict.txt", f"head\n{verdict}\n\nrest\n".encode())
    return repo


def side(*outcomes: str) -> dict[str, str]:
    return {t: o for t, o in zip(LIVE_TASKS, outcomes, strict=False) if o}


def test_campaign_reader_and_void_pairs() -> None:
    rounds = [
        (side("pass", "pass", "fail", "pass"), side("pass", "fail", "fail", "pass")),
        (side("pass", "pass", "fail", "error"), side("pass", "pass", "pass", "pass")),
        (side("pass", "pass", "fail", "pass"), side("pass", "pass", "fail", "")),
    ]
    facts = same1.Facts()
    u = same1.read_campaign(campaign_repo(rounds).store(), "live1/G-CONTROL", facts)
    assert facts.failures == []
    assert u.id == "live1/unit/G-CONTROL" and u.verdict == "PASS" and u.setup == "G-CONTROL"
    assert u.pairs[1].a == ("P", "P", "F", "V") and u.pairs[2].b == ("P", "P", "F", "V")
    assert (u.pairs[0].first, u.pairs[0].second) == ("round-001/baseline", "round-001/candidate")
    s = same1.paired_row("live1", u.id, [u], u.setup).setups
    assert (s["pairs_scored"], s["pairs_void"], s["first_only"], s["second_only"]) == (10, 2, 1, 1)
    data = same1.pairs_bytes([u]).decode()
    assert '"b":"PPFV"' in data


def test_campaign_decision_records_are_compared() -> None:
    rounds = [(side("pass", "pass", "pass", "pass"), side("pass", "pass", "pass", "fail"))] * 2
    facts = same1.Facts()
    same1.read_campaign(campaign_repo(rounds, tamper=True).store(), "live1/G-CONTROL", facts)
    assert any("round 1 running totals" in f for f in facts.failures)
    facts = same1.Facts()
    repo = campaign_repo(rounds, schema="arci-change-decision/2")
    same1.read_campaign(repo.store(), "live1/G-CONTROL", facts)
    assert facts.failures == []


def test_campaign_refuses_a_missing_side() -> None:
    rounds = [(side("pass", "pass", "pass", "pass"), side("pass", "pass", "pass", "pass"))] * 2
    repo = campaign_repo(rounds)
    repo.entries = [e for e in repo.entries if "round-001/candidate" not in e["path"]]
    with pytest.raises(SystemExit, match="misses a side"):
        same1.read_campaign(repo.store(), "live1/G-CONTROL", same1.Facts())


def test_campaign_refuses_an_unknown_task_and_a_task_listed_twice() -> None:
    rounds = [(side("pass", "pass", "pass", "pass"), side("pass", "pass", "pass", "pass"))]
    for rows in ([{"task_id": "live1-9999", "outcome": "pass"}], [{"task_id": LIVE_TASKS[0]}] * 2):
        repo = campaign_repo(rounds)
        path = next(
            e["path"] for e in repo.entries if e["path"].endswith("baseline.snapshot.jsonl")
        )
        repo.entries = [e for e in repo.entries if e["path"] != path]
        repo.add("live1/G-CONTROL", path, lines(rows))
        with pytest.raises(SystemExit):
            same1.read_campaign(repo.store(), "live1/G-CONTROL", same1.Facts())


def test_campaign_needs_one_verdict_line() -> None:
    rounds = [(side("pass", "pass", "pass", "pass"), side("pass", "pass", "pass", "pass"))]
    repo = campaign_repo(rounds, verdict="no verdict here")
    with pytest.raises(SystemExit, match="VERDICT"):
        same1.read_campaign(repo.store(), "live1/G-CONTROL", same1.Facts())


# --- Gate-0 and Gate-1 ---------------------------------------------------------------------


def gate0_fixture(tmp: Path) -> Repo:
    setups = [f"setup-{s:02d}" for s in range(12)]
    tasks = [f"repo__t{i:03d}" for i in range(500)]
    manifest, rows = [], []
    for s, setup in enumerate(setups):
        passes = [0] * 500
        totals = []
        for run in range(10):
            resolved = tasks[: 100 + s + run]
            report = {
                "resolved_ids": resolved,
                "unresolved_ids": tasks[100 + s + run :],
                "error_ids": [],
                "total": 500,
            }
            body = json.dumps(report).encode()
            name = f"{setup}/run-{run}.json"
            (tmp / setup).mkdir(exist_ok=True)
            (tmp / name).write_bytes(body)
            manifest.append(f"{sha(body)}  {name}  {len(body)}  src/{setup}/{run}.json")
            totals.append(len(resolved))
            for i in range(len(resolved)):
                passes[i] += 1
        c = [passes.count(k) for k in range(11)]
        rows.append(
            {"n": 500, "run_totals": totals, "set": "all", "setup": setup, "task_passes": c}
        )
        rows.append({"n": 50, "run_totals": totals, "set": "s0", "setup": setup, "task_passes": c})
    repo = Repo()
    body = ("\n".join(manifest) + "\n").encode()
    repo.add_manifest("gate0-raw", "g0/MANIFEST.sha256", body, 120, "rev0")
    repo.add("gate0", "g0/a/runs.jsonl", lines(rows))
    return repo


def test_gate0_raw_reader(tmp_path: Path) -> None:
    store = gate0_fixture(tmp_path).store()
    facts = same1.Facts()
    units = same1.read_gate0(store, tmp_path, facts)
    assert facts.failures == []
    assert facts.values["gate0"] == {"mode": "raw", "setups": 12, "tasks": 500}
    assert facts.values["external:gate0-raw"] == 120
    u = units[0]
    assert isinstance(u, same1.Unit) and len(u.runs) == 10 and len(u.pairs) == 5
    s = same1.paired_row("gate0", u.id, [u], u.setup).setups
    assert (s["differ"], s["second_only"], s["pairs_scored"]) == (5, 5, 2500)
    assert (s["all_pairs_differ"], s["all_pairs_scored"]) == (165, 22500)
    offline = same1.read_gate0(store, None, same1.Facts())
    assert isinstance(offline[0], same1.Offline)
    off = same1.offline_row(offline[0])
    raw = same1.paired_row("gate0", u.id, [u], u.setup)
    for key in ("pass_rate", "all_pairs_low_ppm", "all_pairs_high_ppm", "all_pairs_share"):
        assert off.setups[key] == raw.setups[key]
    assert off.gaps["gaps"] == raw.gaps["gaps"] and off.gaps["run_spread"] == raw.gaps["run_spread"]


def test_gate0_refuses_a_changed_file_or_an_extra_file(tmp_path: Path) -> None:
    store = gate0_fixture(tmp_path).store()
    path = tmp_path / "setup-00" / "run-0.json"
    body = path.read_bytes()
    path.write_bytes(body.replace(b'"total": 500', b'"total": 501'))
    with pytest.raises(SystemExit, match="hash mismatch"):
        same1.read_gate0(store, tmp_path, same1.Facts())
    path.write_bytes(body)
    (tmp_path / "notes.txt").write_text("x")
    with pytest.raises(SystemExit, match="files are not those of the manifest"):
        same1.read_gate0(store, tmp_path, same1.Facts())


def gate1_fixture(tmp: Path, bad_totals: bool = False) -> Repo:
    manifest, published = [], []
    for setup, (n, trials) in same1.GATE1_SHAPE.items():
        totals = list(same1.GATE1_TOTALS[setup])
        if bad_totals and setup == "gpt-4o-retail":
            totals[0] -= 1
        records = []
        for trial in range(trials):
            for task in range(n):
                passing = task < totals[trial]
                reward: Any = (1 if task % 2 else 1.0) if passing else 0.0
                if task == totals[trial]:
                    reward = True
                records.append({"task_id": task, "trial": trial, "reward": reward, "traj": []})
        body = json.dumps(records[::-1]).encode()
        (tmp / f"{setup}.json").write_bytes(body)
        manifest.append(f"{sha(body)}  {setup}.json  {len(body)}  h/{setup}.json")
        published.append({"n": n, "run_totals": same1.GATE1_TOTALS[setup], "setup": setup})
    repo = Repo()
    body = ("\n".join(manifest) + "\n").encode()
    repo.add_manifest("gate1-raw", "g1/MANIFEST.sha256", body, 4, "commit1")
    repo.add("gate1", "g1/a/runs.jsonl", lines(published))
    return repo


def test_gate1_raw_reader(tmp_path: Path) -> None:
    store = gate1_fixture(tmp_path).store()
    facts = same1.Facts()
    units = same1.read_gate1(store, tmp_path, facts)
    assert facts.failures == []
    assert facts.values["gate1"] == {"mode": "raw", "setups": 4}
    by = {u.label: u for u in units}
    u = by["gpt-4o-retail"]
    assert isinstance(u, same1.Unit) and u.tasks[:3] == (0, 1, 2) and len(u.pairs) == 2
    s = same1.paired_row("gate1", u.id, [u], u.setup).setups
    assert (s["differ"], s["first_only"], s["pairs_scored"]) == (2, 2, 230)
    airline = by["sonnet-35-new-airline"]
    assert isinstance(airline, same1.Unit)
    s = same1.paired_row("gate1", airline.id, [airline], "x").setups
    assert (s["differ"], s["run_pairs"]) == (12, 4)
    offline = {u.label: u for u in same1.read_gate1(store, None, same1.Facts())}
    retail = offline["gpt-4o-retail"]
    assert isinstance(retail, same1.Offline)
    off = same1.offline_row(retail)
    raw = same1.paired_row("gate1", u.id, [u], u.setup)
    assert (
        off.gaps["gaps"] == raw.gaps["gaps"] and off.setups["pass_rate"] == raw.setups["pass_rate"]
    )


def test_gate1_totals_must_match(tmp_path: Path) -> None:
    store = gate1_fixture(tmp_path, bad_totals=True).store()
    facts = same1.Facts()
    same1.read_gate1(store, tmp_path, facts)
    assert any(f.startswith("gate1: gpt-4o-retail") for f in facts.failures)


def test_gate1_reward_must_be_a_number_equal_to_one() -> None:
    assert same1.is_pass(1) and same1.is_pass(same1.Decimal("1.0"))
    assert (
        not same1.is_pass(True)
        and not same1.is_pass(same1.Decimal("0.99"))
        and not (same1.is_pass("1"))
    )


# --- Gate-2 --------------------------------------------------------------------------------

CONFIG_IDS = {
    "an-agent": ["base-1", "base-2", "bare", "effort", "old"],
    "an-tool": ["base-1", "base-2", "effort"],
    "oa-agent": ["base-1", "base-2", "swap", "effort"],
    "oa-tool": ["base-1", "base-2", "swap"],
}
DONE = ["round-01", "round-02", "round-03", "round-05", "round-06"]


def gate2_fixture(drop: str = "") -> Repo:
    """Five done rounds; round-04 is not done and has no files.

    an-agent-bare fails its status in round-03, so an-agent has four complete rounds; oa-tool-swap
    has 11 of 500 tasks void in round-06, so oa-tool has four. base-2 differs from base-1 in the
    second done round (+1) and the third (-1). oa-agent-effort has one void task in rounds 1, 2.
    """
    repo = Repo()
    root = "g2"
    agent = [f"a{i:02d}" for i in range(96)]
    tool = [f"t{i:03d}" for i in range(500)]
    configs = [
        {"id": f"{cell}-{key}", "model": f"prov/model-{cell[:2]}"}
        for cell, keys in CONFIG_IDS.items()
        for key in keys
    ]
    repo.add("gate2", f"{root}/configs.json", json.dumps({"configs": configs}).encode())
    repo.add("gate2", f"{root}/agent_suite_ids.txt", ("\n".join(agent) + "\n").encode())
    repo.add("gate2", f"{root}/tool_suite_ids.txt", ("\n".join(tool) + "\n").encode())
    state = {"done": DONE, "missed": ["round-04"]}
    repo.add("gate2", f"{root}/data/state.json", json.dumps(state).encode())
    for i, label in enumerate(DONE):
        for config in configs:
            cid = config["id"]
            ids = agent if "agent" in cid else tool
            outcome = {t: "pass" for t in ids}
            outcome[ids[0]] = "fail"
            if cid.endswith("base-2") and i == 1:
                outcome[ids[0]] = "pass"
            if cid.endswith("base-2") and i == 2:
                outcome[ids[1]] = "fail"
            rows = [{"task_id": t, "outcome": o} for t, o in outcome.items()]
            if cid == "oa-agent-effort" and i == 0:
                rows.append({"task_id": ids[5], "outcome": "pass"})
            if cid == "oa-agent-effort" and i == 1:
                rows[6] = {"task_id": ids[6], "outcome": "error"}
            if cid == "oa-tool-swap" and label == "round-06":
                rows = rows[:-11]
            meta = {
                "cost_usd": 0.5,
                "seconds": 12,
                "inspect_status": "error" if cid == "an-agent-bare" and i == 2 else "success",
                "returned_models": [config["model"].split("/", 1)[1]],
            }
            path = f"{root}/data/{label}/{cid}"
            if path + ".jsonl" != drop:
                repo.add("gate2", path + ".jsonl", lines(rows))
            repo.add("gate2", path + ".meta.json", json.dumps(meta).encode())
    complete = {
        "an-agent": ["round-01", "round-02", "round-05", "round-06"],
        "an-tool": DONE,
        "oa-agent": DONE,
        "oa-tool": DONE[:4],
    }
    rounds = [{"cell": c, "complete": labels} for c, labels in complete.items()]
    repo.add("gate2", f"{root}/out/a/rounds.jsonl", lines(rounds))
    runs = []
    for cell, labels in complete.items():
        n = 96 if "agent" in cell else 500
        for key in CONFIG_IDS[cell]:
            passes, voids = [], []
            for label in labels:
                i = DONE.index(label)
                p, v = n - 1, 0
                if key == "base-2":
                    p += 1 if i == 1 else -1 if i == 2 else 0
                if f"{cell}-{key}" == "oa-agent-effort" and i in (0, 1):
                    p, v = n - 2, 1
                passes.append(p)
                voids.append(v)
            runs.append({"cell": cell, "config": f"{cell}-{key}", "passes": passes, "void": voids})
    repo.add("gate2", f"{root}/out/a/runs.jsonl", lines(runs))
    s2 = {"an-agent": "1/4", "an-tool": "1/2", "oa-agent": "1/2", "oa-tool": "2/3"}
    drift = [{"test": "D1", "cell": "an-agent", "s2": "9/1"}] + [
        {"test": "D2", "cell": c, "s2": v} for c, v in s2.items()
    ]
    repo.add("gate2", f"{root}/out/a/drift.jsonl", lines(drift))
    return repo


def test_gate2_reader() -> None:
    repo = gate2_fixture()
    store = repo.store()
    facts = same1.Facts()
    units = {u.id: u for u in same1.read_gate2(store, facts)}
    assert facts.failures == []
    assert facts.values["gate2-rounds"] == {
        "an-agent": 4,
        "an-tool": 5,
        "oa-agent": 5,
        "oa-tool": 4,
    }
    assert facts.values["gate2-passes"] == {"configs": 15, "runs": 4 * 5 + 5 * 3 + 5 * 4 + 4 * 3}
    assert facts.values["gate2-drift"] == {
        "an-agent": "1/4",
        "an-tool": "1/2",
        "oa-agent": "1/2",
        "oa-tool": "2/3",
    }
    assert store.kinds_read()["git-blob"] == len(repo.entries)
    within = units["gate2-within/unit/an-tool"]
    assert within.setup == "an-tool-base" and len(within.pairs) == 5 and len(within.runs) == 10
    assert (within.pairs[0].first, within.pairs[0].second) == ("round-01/base-1", "round-01/base-2")
    s = same1.paired_row("gate2-within", within.id, [within], within.setup).setups
    assert (s["differ"], s["first_only"], s["second_only"], s["pairs_scored"]) == (2, 1, 1, 2500)
    between = units["gate2-between/unit/an-tool-base-2"]
    assert [(p.first, p.second) for p in between.pairs] == [
        ("round-01", "round-02"),
        ("round-03", "round-05"),
    ]
    assert between.spans == 1 and len(between.runs) == 5
    row = same1.paired_row("gate2-between", between.id, [between], between.setup)
    assert row.setups["gap_spans"] == 1 and row.setups["role"] == "secondary"
    assert (row.setups["runs"], row.setups["run_pairs"]) == (5, 2)
    assert units["gate2-between/unit/an-agent-old"].spans == 0
    effort = units["gate2-between/unit/oa-agent-effort"]
    s = same1.paired_row("gate2-between", effort.id, [effort], effort.setup).setups
    assert s["pairs_void"] == 2 and s["all_pairs_low_ppm"] is None
    # tasks a05 and a06 are graded in 4 of the 5 runs, the other 94 tasks in all 5
    assert (s["all_pairs_scored"], s["all_pairs_differ"]) == (94 * 10 + 2 * 6, 0)


def test_gate2_missing_entry_stops() -> None:
    repo = gate2_fixture(drop="g2/data/round-02/oa-tool-base-1.jsonl")
    with pytest.raises(SystemExit, match=r"not in inputs\.json"):
        same1.read_gate2(repo.store(), same1.Facts())


def test_gate2_complete_run_rule() -> None:
    ids = [f"t{i}" for i in range(100)]
    rows = lines([{"task_id": t, "outcome": "pass"} for t in ids])
    meta = {"cost_usd": 1, "seconds": 2.5, "inspect_status": "success", "returned_models": ["m"]}

    def run(rows_body: bytes = rows, **change: Any) -> dict[str, str] | None:
        return same1.read_run(rows_body, json.dumps({**meta, **change}).encode(), "p/m", ids)

    assert run() == dict.fromkeys(ids, "P")
    assert run(inspect_status="error") is None
    assert run(returned_models=["other"]) is None
    assert run(returned_models=["m", "m"]) is None
    assert run(cost_usd=True) is None
    assert run(seconds=10**6 + 1) is None
    assert run(cost_usd=-1) is None
    assert run(rows + b'{"task_id": "unknown", "outcome": "pass"}\n') is None
    assert run(rows + b"[1]\n") is None
    assert run(rows + b"not json\n") is None
    assert run(rows + b'{"task_id": 3}\n') is None
    assert same1.read_run(rows, b"not json", "p/m", ids) is None
    twice = run(rows + b'{"task_id": "t0", "outcome": "pass"}\n')
    assert twice is not None and twice["t0"] == "V"
    two_void = lines([{"task_id": t, "outcome": "pass"} for t in ids[2:]])
    assert run(two_void) is not None
    three_void = lines([{"task_id": t, "outcome": "pass"} for t in ids[3:]])
    assert run(three_void) is None
    other = run(lines([{"task_id": t, "outcome": "error" if t == "t5" else "fail"} for t in ids]))
    assert other is not None and other["t5"] == "V" and other["t6"] == "F"


# --- tables --------------------------------------------------------------------------------


def test_rounding_for_tables() -> None:
    assert same1.pct("1/8") == "12.5%" and same1.pct("1/16") == "6.3%"
    assert same1.pct("179/3072") == "5.8%"
    assert same1.points("-1/16") == "-6.3" and same1.points("1/80") == "+1.3"
    assert same1.wilson_text(17310, 201472) == "1.7% to 20.2%"
    assert same1.wilson_text(0, 1000) == "0.0% to 0.1%"
    assert math.isclose(same1.tenths(Fraction(1, 2000)), 1)
