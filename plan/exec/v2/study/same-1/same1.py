"""Same-1: how often two runs of one unchanged setup differ, setup by setup. SPEC.md defines it.

    same1.py --repo DIR --inputs FILE [--gate0-data DIR] [--gate1-data DIR] --out DIR --pairs FILE

In-repository records are read with read-only `git cat-file --batch` at the full commits of
inputs.json, and every SHA-256 is checked. The two zip archives are opened in memory. Without
--gate0-data or --gate1-data that set is read offline, from its published run totals. Standard
library only. No output file is written unless every check passes.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import math
import re
import subprocess
import sys
import zipfile
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction
from math import isqrt
from pathlib import Path
from typing import Any

MILLION = 10**6
z = Fraction(19599639845400536, 10**16)
Z = z * z
PASS, FAIL, VOID = "P", "F", "V"
ARMS = ("baseline", "candidate")

# Constants copied from pages that inputs.json does not list (SPEC.md, Checks section).
ZIP_HASHES = {
    "board0": "35f70d9b3a787a1e429fd623dd550b80d77b99da60ea7ce2291d74d9204e5340",
    "size0": "fcb0bb543a83392927558f850e6e70f976dcced81d80347a847841a66a7516be",
}
REPLY0_PUBLISHED = {
    "clean_neither": ["4B/F0-n7", "4B/F1-d3", "4B/F1-d4", "4B/F2-d4", "4B/F2-d8"],
    "unscripted_failed": ["4B/F1-n1", "4B/F2-n4", "4B/G1-g6"],
}
STORED_VERDICTS: dict[str, list[Any]] = {
    "live1/unit/G-CONTROL": ["PASS", 6],
    "live3/unit/G-CONTROL": ["PASS", 12],
    "note0/unit/M2-CONTROL": ["PASS", 6],
    "adojo0/unit/A-CONTROL": ["PASS", 5],
    "adojo2/unit/B-CONTROL": ["PASS", 9],
    "live2/unit/Q9-FLOOR": ["BLOCK", 5],
    **{
        f"live2/unit/Q4-NULL-{k:02d}": (
            ["PASS", 10] if k == 2 else ["PASS", 4] if k == 6 else ["INCONCLUSIVE", 10]
        )
        for k in range(1, 13)
    },
}
GATE1_TOTALS = {
    "gpt-4o-retail": [71, 71, 69, 67],
    "sonnet-35-new-retail": [84, 81, 81, 79, 81, 70, 86, 75],
    "gpt-4o-airline": [21, 22, 20, 21],
    "sonnet-35-new-airline": [25, 20, 22, 24, 23, 23, 21, 26],
}
GATE1_SHAPE = {
    "gpt-4o-airline": (50, 4),
    "gpt-4o-retail": (115, 4),
    "sonnet-35-new-airline": (50, 8),
    "sonnet-35-new-retail": (115, 8),
}
GATE0_RUNS, GATE0_TASKS = 10, 500
GATE2_CELLS = ("an-agent", "an-tool", "oa-agent", "oa-tool")
GATE2_LABELS = tuple(f"round-{k:02d}" for k in range(1, 49))
EXPECTED: dict[str, Any] = {
    "zip-hashes": ZIP_HASHES,
    "size0-rounds": {"pairs": 1080, "rounds": 135, "runs": 14},
    "size0-scoring": {"trials": 2160},
    "size0-same0": {"blocks3": 41, "blocks5": 26, "drop": 0, "gain": 3, "neither": 11},
    "size0-verdicts": {"BLOCK": 0, "INCONCLUSIVE": 7, "PASS": 7},
    "board0-same0": {
        "by_day": {"d1": 4, "d2": 1},
        "by_slot": {"M1": 0, "M2": 2, "M3": 0, "M4": 3, "M5": 0},
        "differ": 5,
        "pairs": 160,
    },
    "reply0-rows": {"clean": 128, "unscripted": 48},
    "reply0-published": REPLY0_PUBLISHED,
    "decision-records": {"campaigns": 18, "rounds": 157},
    "stored-verdicts": STORED_VERDICTS,
    "shortcut0-windows": {"campaigns": 28, "windows1": 260, "windows3": 78},
    "gate2-rounds": {"an-agent": 32, "an-tool": 32, "oa-agent": 32, "oa-tool": 32},
    "gate2-passes": {"configs": 15, "runs": 480},
    "gate2-drift": {
        "an-agent": "6735/992",
        "an-tool": "6447/992",
        "oa-agent": "451/62",
        "oa-tool": "1623/62",
    },
}
KINDS = {"external-manifest": 2, "git-blob": 1499, "zip-in-git": 2}
EXTERNAL_FILES = {"gate0-raw": 120, "gate1-raw": 4}

# dataset: (study, kind, pairing, role); the order is the order of the tables.
DATASETS: dict[str, tuple[str, str, str, str]] = {
    "size0": ("Size-0", "local-paired", "study", "primary"),
    "board0": ("Board-0", "local-two-trials", "study", "primary"),
    "reply0": ("Reply-0", "local-two-trials", "study", "primary"),
    "live1": ("Live-1", "local-paired", "study", "primary"),
    "live2": ("Live-2", "local-paired", "study", "primary"),
    "live3": ("Live-3", "local-paired", "study", "primary"),
    "note0": ("Note-0", "local-paired", "study", "primary"),
    "adojo0": ("AgentDojo-0", "local-paired", "study", "primary"),
    "adojo2": ("AgentDojo-2", "local-paired", "study", "primary"),
    "gate0": ("Gate-0", "published-reruns", "disjoint", "primary"),
    "gate1": ("Gate-1", "published-reruns", "disjoint", "primary"),
    "gate2-within": ("Gate-2", "hosted-reruns", "study", "primary"),
    "gate2-between": ("Gate-2", "hosted-reruns", "disjoint", "secondary"),
}
CAMPAIGNS = ("live1", "live2", "live3", "note0", "adojo0", "adojo2")
POOLED = ("size0", "board0", "live2")
EXTERNAL = ("gate0", "gate1")


class Stop(SystemExit):
    """A rule of SPEC.md does not hold: nothing is written."""

    def __init__(self, message: str) -> None:
        super().__init__(f"same1: stopped: {message}")


# --- exact numbers -------------------------------------------------------------------------


def frac(value: Fraction | int) -> str:
    value = Fraction(value)
    return f"{value.numerator}/{value.denominator}"


def unfrac(text: object) -> Fraction:
    if not isinstance(text, str) or not re.fullmatch(r"-?[0-9]+/[0-9]+", text):
        raise Stop(f"not a fraction: {text!r}")
    return Fraction(text)


def root_ppm(q: Fraction) -> int:
    """floor(10^6 * sqrt(q)) for q >= 0, as isqrt(floor(10^12 * q))."""
    if q < 0:
        raise Stop("square root of a negative number")
    return isqrt(q.numerator * MILLION * MILLION // q.denominator)


def interval_ppm(c: Fraction, w: Fraction) -> tuple[int, int]:
    """c -/+ sqrt(w) in millionths, the low end rounded down and the high end up, cut to [0, 1]."""
    u = c * MILLION
    big = w * MILLION * MILLION
    s = isqrt(big.numerator // big.denominator)
    low = math.floor(u) - s + 1
    while not (u - low >= 0 and (u - low) ** 2 >= big):
        low -= 1
    high = math.ceil(u) + s - 1
    while not (high - u >= 0 and (high - u) ** 2 >= big):
        high += 1
    return max(low, 0), min(high, MILLION)


def wilson_ppm(d: int, n: int) -> tuple[int, int]:
    """The 95% Wilson interval of d/n in millionths (SPEC.md, Output files)."""
    if not 0 <= d <= n or n < 1:
        raise Stop(f"Wilson interval of {d}/{n}")
    c = (d + Z / 2) / (n + Z)
    w = Z * (Fraction(d * (n - d), n) + Z / 4) / (n + Z) ** 2
    low, high = interval_ppm(c, w)
    return (0 if d == 0 else low), (MILLION if d == n else high)


def zero_bound_ppm(n: int) -> int:
    """Smallest k in [0, 10^6] with 40 * (10^6 - k)^n <= 10^(6n): 1 - 0.025^(1/n), rounded up."""
    top = MILLION**n
    lo, hi = 0, MILLION
    while lo < hi:
        mid = (lo + hi) // 2
        if 40 * (MILLION - mid) ** n <= top:
            hi = mid
        else:
            lo = mid + 1
    return lo


def sample_variance(values: Sequence[Fraction]) -> Fraction:
    m = len(values)
    mean = sum(values, Fraction(0)) / m
    return sum(((v - mean) ** 2 for v in values), Fraction(0)) / (m - 1)


def task_interval_ppm(xs: Sequence[Fraction]) -> tuple[int, int]:
    """mean of x_t -/+ z * sqrt(s^2 / n), s^2 the sample variance of the x_t, cut to [0, 1]."""
    n = len(xs)
    mean = sum(xs, Fraction(0)) / n
    return interval_ppm(mean, Z * sample_variance(xs) / n)


def threshold_counts(gaps: Sequence[Fraction]) -> tuple[int, int, int, int]:
    """Gaps at or below -1/10, at or above 1/10, at or below -1/20, at or above 1/20."""
    ten, five = Fraction(1, 10), Fraction(1, 20)
    return (
        sum(g <= -ten for g in gaps),
        sum(g >= ten for g in gaps),
        sum(g <= -five for g in gaps),
        sum(g >= five for g in gaps),
    )


def task_set_id(tasks: Sequence[str | int]) -> str:
    text = "\n".join(str(task) for task in tasks)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def jsonl(rows: Iterable[Any]) -> bytes:
    return b"".join(
        (json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode(
            "utf-8"
        )
        for row in rows
    )


# --- inputs --------------------------------------------------------------------------------


Fetch = Callable[[list[tuple[str, str]]], list[bytes | None]]


def git_fetch(repo: Path) -> Fetch:
    """Blobs `<commit>:<path>` through one read-only `git cat-file --batch`; None when missing."""

    def fetch(specs: list[tuple[str, str]]) -> list[bytes | None]:
        for commit, path in specs:
            if "\n" in path or not re.fullmatch(r"[0-9a-f]{40}", commit):
                raise Stop(f"bad git object name {commit}:{path!r}")
        request = "".join(f"{commit}:{path}\n" for commit, path in specs).encode("utf-8")
        done = subprocess.run(
            ["git", "-C", str(repo), "cat-file", "--batch"],
            input=request,
            capture_output=True,
            check=False,
        )
        if done.returncode != 0:
            raise Stop("git cat-file --batch failed")
        out, pos, got = done.stdout, 0, []
        for commit, path in specs:
            end = out.index(b"\n", pos)
            head = out[pos:end].decode("utf-8", errors="replace").split()
            pos = end + 1
            if len(head) != 3 or head[1] != "blob":
                if head[-1:] == ["missing"]:
                    got.append(None)
                    continue
                raise Stop(f"not a blob: {commit}:{path}")
            size = int(head[2])
            got.append(out[pos : pos + size])
            pos += size + 1
        return got

    return fetch


@dataclass
class Entry:
    set: str
    kind: str
    commit: str
    path: str
    sha256: str
    raw: dict[str, Any]


class Store:
    """Every git file inputs.json lists, hash-checked; nothing else can be read."""

    def __init__(self, inputs: dict[str, Any], fetch: Fetch) -> None:
        if inputs.get("schema") != "same-1-inputs/1" or not isinstance(inputs.get("inputs"), list):
            raise Stop("inputs.json is not same-1-inputs/1")
        commits = {c["commit"] for c in inputs.get("commits", [])}
        self.entries: list[Entry] = []
        self.blobs: dict[tuple[str, str], tuple[str, bytes]] = {}
        wanted: list[tuple[str, str, str]] = []
        for raw in inputs["inputs"]:
            entry = Entry(raw["set"], raw["kind"], raw["commit"], raw["path"], raw["sha256"], raw)
            if entry.kind not in KINDS or entry.commit not in commits:
                raise Stop(f"inputs.json entry of unknown kind or commit: {entry.path}")
            self.entries.append(entry)
            wanted.append((entry.commit, entry.path, entry.sha256))
            if entry.kind == "external-manifest":
                script = raw["fetch"]
                wanted.append((script["commit"], script["path"], script["sha256"]))
        keys = [(commit, path) for commit, path, _ in wanted]
        if len(set(keys)) != len(keys):
            raise Stop("inputs.json lists a file twice")
        for (commit, path, digest), body in zip(wanted, fetch(keys), strict=True):
            if body is None:
                raise Stop(f"missing file {commit[:7]}:{path}")
            if hashlib.sha256(body).hexdigest() != digest:
                raise Stop(f"hash mismatch {commit[:7]}:{path}")
            self.blobs[(commit, path)] = (digest, body)
        self.used: set[tuple[str, str]] = set()

    def get(self, commit: str, path: str) -> bytes:
        if (commit, path) not in self.blobs:
            raise Stop(f"not in inputs.json: {commit[:7]}:{path}")
        self.used.add((commit, path))
        return self.blobs[(commit, path)][1]

    def text(self, commit: str, path: str) -> str:
        return utf8(self.get(commit, path), path)

    def of(self, name: str, kind: str = "git-blob") -> list[Entry]:
        return [e for e in self.entries if e.set == name and e.kind == kind]

    def one(self, name: str, kind: str) -> Entry:
        found = self.of(name, kind)
        if len(found) != 1:
            raise Stop(f"inputs.json has {len(found)} {kind} entries for {name}")
        return found[0]

    def path_in(self, name: str, suffix: str) -> Entry:
        found = [e for e in self.of(name) if e.path.endswith(suffix)]
        if len(found) != 1:
            raise Stop(f"inputs.json has {len(found)} files {suffix} in {name}")
        return found[0]

    def kinds_read(self) -> dict[str, int]:
        counts = dict.fromkeys(KINDS, 0)
        for entry in self.entries:
            keys = [(entry.commit, entry.path)]
            if entry.kind == "external-manifest":
                keys.append((entry.raw["fetch"]["commit"], entry.raw["fetch"]["path"]))
            if all(key in self.used for key in keys):
                counts[entry.kind] += 1
        return counts


def utf8(body: bytes, name: str) -> str:
    try:
        return body.decode("utf-8")
    except UnicodeDecodeError:
        raise Stop(f"not UTF-8: {name}") from None


def rows_of(text: str, name: str) -> list[Any]:
    """UTF-8 JSON, one row per non-blank line."""
    out = []
    for line in text.split("\n"):
        if line.strip():
            try:
                out.append(json.loads(line))
            except ValueError:
                raise Stop(f"a line is not JSON: {name}") from None
    return out


def json_of(text: str, name: str) -> Any:
    try:
        return json.loads(text)
    except ValueError:
        raise Stop(f"not JSON: {name}") from None


# --- units ---------------------------------------------------------------------------------


@dataclass
class Pair:
    first: str
    second: str
    a: tuple[str, ...]
    b: tuple[str, ...]

    def counts(self) -> tuple[int, int, int, int]:
        """(first-only, second-only, both-pass, void) over the tasks."""
        fo = so = both = void = 0
        for x, y in zip(self.a, self.b, strict=True):
            if x == VOID or y == VOID:
                void += 1
            elif x == PASS and y == FAIL:
                fo += 1
            elif x == FAIL and y == PASS:
                so += 1
            elif x == PASS:
                both += 1
        return fo, so, both, void


@dataclass
class Unit:
    dataset: str
    label: str
    setup: str
    commit: str
    tasks: tuple[Any, ...]
    pairs: list[Pair]
    runs: list[tuple[str, ...]]
    verdict: str | None = None
    spans: int | None = None
    unpaired: bool = False

    @property
    def id(self) -> str:
        return f"{self.dataset}/unit/{self.label}"


@dataclass
class Offline:
    """A Gate-0 or Gate-1 setup read without its data folder: run totals (and Gate-0's c_k)."""

    dataset: str
    label: str
    commit: str
    n: int
    totals: list[int]
    histogram: list[int] | None

    @property
    def id(self) -> str:
        return f"{self.dataset}/unit/{self.label}"


def outcome_upper(value: Any) -> str:
    return PASS if value == "PASS" else FAIL if value == "FAIL" else VOID


def outcome_lower(value: Any) -> str:
    return PASS if value == "pass" else FAIL if value == "fail" else VOID


def pairs_of_runs(
    runs: Sequence[tuple[str, ...]], names: Sequence[str]
) -> list[tuple[int, int, Pair]]:
    """Disjoint consecutive run pairs, the earlier run first: runs 1-2, 3-4, ..."""
    return [
        (i, i + 1, Pair(names[i], names[i + 1], runs[i], runs[i + 1]))
        for i in range(0, len(runs) - 1, 2)
    ]


# --- Size-0 --------------------------------------------------------------------------------


@dataclass
class Facts:
    """What the readers learned for the checks."""

    values: dict[str, Any] = field(default_factory=dict)
    failures: list[str] = field(default_factory=list)

    def need(self, ok: bool, check: str, message: str) -> None:
        if not ok:
            self.failures.append(f"{check}: {message}")


def zip_from(store: Store, name: str, facts: Facts) -> zipfile.ZipFile:
    entry = store.one(name, "zip-in-git")
    body = store.get(entry.commit, entry.path)
    published = store.text(entry.commit, entry.path + ".sha256").split()
    digest = hashlib.sha256(body).hexdigest()
    facts.need(
        bool(published) and published[0] == digest == ZIP_HASHES[name],
        "zip-hashes",
        f"{name} archive hash differs from its .sha256 file or the constant",
    )
    facts.values.setdefault("zip-hashes", {})[name] = digest
    archive = zipfile.ZipFile(io.BytesIO(body))
    names = archive.namelist()
    if len(set(names)) != len(names):
        raise Stop(f"{name}: an archive member is listed twice")
    return archive


def read_size0(store: Store, facts: Facts) -> list[Unit]:
    commit = store.one("size0", "zip-in-git").commit
    archive = zip_from(store, "size0", facts)
    pattern = re.compile(
        r"claims/([^/]+)/store/([^/]+)@[0-9a-f]{64}/(trials\.jsonl|decision\.json)"
    )
    found: dict[str, dict[str, str]] = {}
    for member in archive.namelist():
        match = pattern.fullmatch(member)
        if match is None:
            continue
        run, inner, file = match.groups()
        if inner != run:
            raise Stop(f"Size-0 store folder of another run: {member}")
        if file in found.setdefault(run, {}):
            raise Stop(f"Size-0 run {run} has two {file}")
        found[run][file] = member
    units: list[Unit] = []
    trials = 0
    for run in sorted(found):
        files = found[run]
        named = re.fullmatch(r"size0-(d[0-9]+)-(.+)", run)
        if named is None or set(files) != {"trials.jsonl", "decision.json"}:
            raise Stop(f"Size-0 run {run}: not one trials.jsonl and one decision.json")
        rows = rows_of(utf8(archive.read(files["trials.jsonl"]), run), run)
        rounds: dict[int, dict[str, list[dict[str, Any]]]] = {}
        for row in rows:
            if not isinstance(row, dict):
                raise Stop(f"Size-0 {run}: a row is not an object")
            trial = row.get("trial_id")
            match = re.match(r"r([0-9]{6}):", trial) if isinstance(trial, str) else None
            if match is None or not all(
                isinstance(row.get(k), str) for k in ("pair_id", "arm", "task_id")
            ):
                raise Stop(f"Size-0 {run}: a row without trial_id, pair_id, arm or task_id")
            rounds.setdefault(int(match.group(1)), {}).setdefault(row["pair_id"], []).append(row)
            contract = row.get("contract")
            success = isinstance(contract, dict) and contract.get("success") is True
            facts.need(
                (row.get("outcome") == "PASS") == success,
                "size0-scoring",
                f"{run} {trial}: outcome and contract.success disagree",
            )
            trials += 1
        total = len(rounds)
        if sorted(rounds) != list(range(1, total + 1)):
            raise Stop(f"Size-0 {run}: rounds are not 1 to R")
        per_round: list[dict[str, dict[str, str]]] = []
        for number in range(1, total + 1):
            sides: dict[str, dict[str, str]] = {arm: {} for arm in ARMS}
            if len(rounds[number]) != 8:
                raise Stop(f"Size-0 {run} round {number}: not 8 pairs")
            for pair_rows in rounds[number].values():
                arms = sorted(r["arm"] for r in pair_rows)
                tasks = {r["task_id"] for r in pair_rows}
                if arms != list(ARMS) or len(tasks) != 1:
                    raise Stop(f"Size-0 {run} round {number}: a pair is not one task per arm")
                for r in pair_rows:
                    if r["task_id"] in sides[r["arm"]]:
                        raise Stop(f"Size-0 {run} round {number}: a task listed twice")
                    sides[r["arm"]][r["task_id"]] = outcome_upper(r.get("outcome"))
            if len(sides["baseline"]) != 8:
                raise Stop(f"Size-0 {run} round {number}: not 8 distinct tasks")
            per_round.append(sides)
        task_set = tuple(sorted(per_round[0]["baseline"]))
        if any(tuple(sorted(s[arm])) != task_set for s in per_round for arm in ARMS):
            raise Stop(f"Size-0 {run}: unknown task id (task sets differ between rounds)")
        decision = json_of(utf8(archive.read(files["decision.json"]), run), run)
        verdict = decision.get("verdict") if isinstance(decision, dict) else None
        if not isinstance(verdict, str):
            raise Stop(f"Size-0 {run}: decision.json has no verdict")
        pairs = [
            Pair(
                f"r{k}/baseline",
                f"r{k}/candidate",
                tuple(s["baseline"][t] for t in task_set),
                tuple(s["candidate"][t] for t in task_set),
            )
            for k, s in enumerate(per_round, start=1)
        ]
        units.append(
            Unit(
                "size0",
                run,
                named.group(2),
                commit,
                task_set,
                pairs,
                [side for p in pairs for side in (p.a, p.b)],
                verdict=verdict,
            )
        )
    facts.values["size0-scoring"] = {"trials": trials}
    facts.values["size0-rounds"] = {
        "pairs": sum(len(u.pairs) * len(u.tasks) for u in units),
        "rounds": sum(len(u.pairs) for u in units),
        "runs": len(units),
    }
    verdicts = dict.fromkeys(("BLOCK", "INCONCLUSIVE", "PASS"), 0)
    for unit in units:
        if unit.verdict not in verdicts:
            raise Stop(f"Size-0 {unit.label}: unknown verdict {unit.verdict}")
        verdicts[unit.verdict] += 1
    facts.values["size0-verdicts"] = verdicts
    return units


def check_size0_same0(store: Store, units: list[Unit], facts: Facts) -> None:
    entry = store.path_in("same0-golden", "same-0/a/counts.json")
    golden = json_of(store.text(entry.commit, entry.path), entry.path)
    first: list[dict[str, Any]] = []
    blocks: list[dict[str, Any]] = []
    totals = {"drop": 0, "gain": 0, "neither": 0}
    for unit in units:
        for b in range(len(unit.pairs) // 3):
            chunk = unit.pairs[3 * b : 3 * b + 3]
            row: dict[str, Any] = {
                "run": unit.label,
                "first_round": 3 * b + 1,
                "last_round": 3 * b + 3,
                "baseline_passes": sum(p.a.count(PASS) for p in chunk),
                "candidate_passes": sum(p.b.count(PASS) for p in chunk),
            }
            blocks.append(row)
            if b == 0:
                first.append(row)
                diff = row["candidate_passes"] - row["baseline_passes"]
                totals["drop" if diff <= -3 else "gain" if diff >= 3 else "neither"] += 1
    keys = ("run", "first_round", "last_round", "baseline_passes", "candidate_passes")
    pick = [{k: r.get(k) for k in keys} for r in golden.get("primary_rows", [])]
    pick_blocks = [{k: r.get(k) for k in keys} for r in golden.get("three_round_blocks", [])]
    facts.need(pick == first, "size0-same0", "first blocks differ from primary_rows")
    facts.need(pick_blocks == blocks, "size0-same0", "blocks differ from three_round_blocks")
    facts.need(golden.get("primary_totals") == totals, "size0-same0", "primary_totals differ")
    per_run = {r["run"]: r for r in golden.get("per_run", [])}
    blocks3 = sum(len(u.pairs) // 3 for u in units)
    blocks5 = sum(len(u.pairs) // 5 for u in units)
    facts.need(
        sorted(per_run) == [u.label for u in units]
        and all(per_run[u.label]["rounds"] == len(u.pairs) for u in units),
        "size0-same0",
        "per_run rounds differ",
    )
    for width, count in (("3", blocks3), ("5", blocks5)):
        published = sum(r["blocks_by_width"][width] for r in per_run.values())
        facts.need(published == count, "size0-same0", f"blocks of width {width} differ")
    facts.values["size0-same0"] = {"blocks3": blocks3, "blocks5": blocks5, **totals}
    board = golden.get("board0_clean")
    facts.values["_board0_golden"] = board


# --- Board-0 -------------------------------------------------------------------------------


def read_board0(store: Store, facts: Facts) -> list[Unit]:
    commit = store.one("board0", "zip-in-git").commit
    archive = zip_from(store, "board0", facts)
    pattern = re.compile(r"clean/board0-(d[0-9]+)-(M[0-9]+)-clean/([^/]+)/trials\.jsonl")
    found: dict[tuple[str, str], dict[str, str]] = {}
    for member in archive.namelist():
        match = pattern.fullmatch(member)
        if match is not None:
            day, slot, task = match.groups()
            found.setdefault((day, slot), {})[task] = member
    units: list[Unit] = []
    for (day, slot), members in sorted(found.items()):
        if len(members) != 16:
            raise Stop(f"Board-0 {day}-{slot}: {len(members)} task folders, not 16")
        tasks = tuple(sorted(members))
        sides: dict[str, dict[str, str]] = {arm: {} for arm in ARMS}
        for task in tasks:
            rows = rows_of(utf8(archive.read(members[task]), members[task]), members[task])
            arms = sorted(str(r.get("arm")) for r in rows if isinstance(r, dict))
            if len(rows) != 2 or arms != list(ARMS):
                raise Stop(f"Board-0 {day}-{slot} {task}: not two rows, baseline and candidate")
            for row in rows:
                if row.get("task_id") != task:
                    raise Stop(f"Board-0 {day}-{slot} {task}: unknown task id")
                sides[row["arm"]][task] = outcome_upper(row.get("outcome"))
        pair = Pair(
            "baseline",
            "candidate",
            tuple(sides["baseline"][t] for t in tasks),
            tuple(sides["candidate"][t] for t in tasks),
        )
        units.append(Unit("board0", f"{day}-{slot}", slot, commit, tasks, [pair], [pair.a, pair.b]))
    return units


def check_board0_same0(units: list[Unit], facts: Facts) -> None:
    golden = facts.values.pop("_board0_golden", None)
    by_day: dict[str, list[int]] = {}
    by_slot: dict[str, list[int]] = {}
    per_run = []
    for unit in units:
        fo, so, _both, void = unit.pairs[0].counts()
        day, slot = unit.label.split("-")
        pairs = len(unit.tasks)
        for table, key in ((by_day, day), (by_slot, slot)):
            got = table.setdefault(key, [0, 0])
            got[0] += pairs
            got[1] += fo + so
        per_run.append(
            {
                "run": f"board0-{day}-{slot}-clean",
                "day": day,
                "slot": slot,
                "pairs": pairs,
                "different": fo + so,
            }
        )
        facts.need(void == 0, "board0-same0", f"{unit.label} has a void pair")
    pairs = sum(v[0] for v in by_day.values())
    differ = sum(v[1] for v in by_day.values())
    expect = {
        "overall": {"pairs": pairs, "different": differ},
        "by_slot": {k: {"pairs": v[0], "different": v[1]} for k, v in by_slot.items()},
        "by_day": {k: {"pairs": v[0], "different": v[1]} for k, v in by_day.items()},
        "per_run": per_run,
    }
    ok = isinstance(golden, dict) and all(golden.get(k) == v for k, v in expect.items())
    facts.need(ok, "board0-same0", "counts differ from counts.json board0_clean")
    facts.values["board0-same0"] = {
        "by_day": {k: v[1] for k, v in by_day.items()},
        "by_slot": {k: v[1] for k, v in by_slot.items()},
        "differ": differ,
        "pairs": pairs,
    }


# --- Reply-0 -------------------------------------------------------------------------------


def read_reply0(store: Store, facts: Facts) -> list[Unit]:
    pattern = re.compile(
        r".*/reply-0/runs/reply0-(clean|unscripted)-([^-/]+)-([^-/]+)-\3-([^/]+)/trials\.jsonl"
    )
    groups: dict[str, dict[str, dict[str, str]]] = {}
    commits: set[str] = set()
    rows_per = {"clean": 0, "unscripted": 0}
    neither: list[str] = []
    failed: list[str] = []
    for entry in store.of("reply0"):
        match = pattern.fullmatch(entry.path)
        if match is None:
            raise Stop(f"Reply-0 path not understood: {entry.path}")
        row_kind, model, cell, task = match.groups()
        task_id = f"{cell}-{task}"
        rows = rows_of(store.text(entry.commit, entry.path), entry.path)
        commits.add(entry.commit)
        if len(rows) != 2 or sorted(str(r.get("arm")) for r in rows if isinstance(r, dict)) != list(
            ARMS
        ):
            raise Stop(f"Reply-0 {entry.path}: not two trials, baseline and candidate")
        if any(r.get("task_id") != task_id or r.get("condition_id") != cell for r in rows):
            raise Stop(f"Reply-0 {entry.path}: unknown task id or another condition")
        unit = groups.setdefault(f"{row_kind}-{model}-{cell}", {arm: {} for arm in ARMS})
        for r in rows:
            if task_id in unit[r["arm"]]:
                raise Stop(f"Reply-0 {entry.path}: a task listed twice")
            unit[r["arm"]][task_id] = outcome_upper(r.get("outcome"))
            if row_kind == "unscripted" and r.get("outcome") == "FAIL":
                failed.append(f"{model}/{task_id}")
        if row_kind == "clean" and all(r.get("outcome") != "PASS" for r in rows):
            neither.append(f"{model}/{task_id}")
        rows_per[row_kind] += 1
    if len(commits) != 1:
        raise Stop("Reply-0 files come from more than one commit")
    commit = commits.pop()
    units = []
    for label, sides in sorted(groups.items()):
        tasks = tuple(sorted(sides["baseline"]))
        pair = Pair(
            "baseline",
            "candidate",
            tuple(sides["baseline"][t] for t in tasks),
            tuple(sides["candidate"][t] for t in tasks),
        )
        units.append(Unit("reply0", label, label, commit, tasks, [pair], [pair.a, pair.b]))
    facts.values["reply0-rows"] = rows_per
    published = {"clean_neither": sorted(neither), "unscripted_failed": sorted(failed)}
    facts.need(published == REPLY0_PUBLISHED, "reply0-published", f"found {published}")
    facts.values["reply0-published"] = published
    return units


# --- check-change campaigns ----------------------------------------------------------------


def read_campaign(store: Store, name: str, facts: Facts) -> Unit:
    dataset, label = name.split("/", 1)
    entries = store.of(name)
    pattern = re.compile(
        r"(.+/campaigns/([^/]+)/campaign)/(?:(round-([0-9]{3}))/"
        r"(baseline\.snapshot\.jsonl|candidate\.snapshot\.jsonl|decision\.json)|verdict\.txt)"
    )
    roots, commits = set(), set()
    sides: dict[int, dict[str, str]] = {}
    folder: dict[int, str] = {}
    decisions: dict[int, str] = {}
    verdict_path = ""
    for entry in entries:
        match = pattern.fullmatch(entry.path)
        if match is None or match.group(2) != label:
            raise Stop(f"campaign file not understood: {entry.path}")
        roots.add(match.group(1))
        commits.add(entry.commit)
        if match.group(3) is None:
            verdict_path = entry.path
            continue
        number = int(match.group(4))
        folder[number] = match.group(3)
        if match.group(5) == "decision.json":
            decisions[number] = entry.path
        else:
            sides.setdefault(number, {})[match.group(5).split(".")[0]] = entry.path
    if len(roots) != 1 or len(commits) != 1 or not verdict_path:
        raise Stop(f"{name}: not one campaign folder at one commit with a verdict.txt")
    commit = commits.pop()
    total = max(sides, default=0)
    if sorted(sides) != list(range(1, total + 1)) or total == 0:
        raise Stop(f"{name}: round folders are not contiguous from 1")
    for number in range(1, total + 1):
        if set(sides[number]) != set(ARMS):
            raise Stop(f"{name}: round {number} misses a side")
    if list(decisions) != [total]:
        raise Stop(f"{name}: the decision.json is not that of round {total}")
    decision = json_of(store.text(commit, decisions[total]), decisions[total])
    rule = decision.get("rule") if isinstance(decision, dict) else None
    tasks_listed = rule.get("tasks") if isinstance(rule, dict) else None
    if (
        not isinstance(tasks_listed, list)
        or not all(isinstance(t, str) for t in tasks_listed)
        or len(set(tasks_listed)) != len(tasks_listed)
    ):
        raise Stop(f"{name}: rule.tasks is not a list of distinct task ids")
    tasks = tuple(sorted(tasks_listed))
    known = set(tasks)
    pairs: list[Pair] = []
    for number in range(1, total + 1):
        got: dict[str, tuple[str, ...]] = {}
        for arm in ARMS:
            seen: dict[str, str] = {}
            path = sides[number][arm]
            for row in rows_of(store.text(commit, path), path):
                task = row.get("task_id") if isinstance(row, dict) else None
                if not isinstance(task, str) or task not in known:
                    raise Stop(f"{name}: unknown task id in {path}")
                if task in seen:
                    raise Stop(f"{name}: task listed twice in {path}")
                seen[task] = outcome_lower(row.get("outcome"))
            got[arm] = tuple(seen.get(t, VOID) for t in tasks)
        f = folder[number]
        pairs.append(Pair(f"{f}/baseline", f"{f}/candidate", got["baseline"], got["candidate"]))
    check_decision(name, decision, tasks, pairs, facts)
    starts = [
        line
        for line in store.text(commit, verdict_path).split("\n")
        if line.startswith("VERDICT: ")
    ]
    words = starts[0][len("VERDICT: ") :].split() if len(starts) == 1 else []
    if not words:
        raise Stop(f"{name}: verdict.txt has not exactly one VERDICT line")
    setup = "Q4-NULL" if dataset == "live2" and re.fullmatch(r"Q4-NULL-[0-9]+", label) else label
    runs = [run for p in pairs for run in (p.a, p.b)]
    return Unit(dataset, label, setup, commit, tasks, pairs, runs, verdict=words[0])


def check_decision(
    name: str, decision: dict[str, Any], tasks: tuple[str, ...], pairs: list[Pair], facts: Facts
) -> None:
    schema = decision.get("schema_version")
    history = decision.get("history")
    if schema not in ("arci-outcomes/1", "arci-change-decision/2") or not isinstance(history, list):
        raise Stop(f"{name}: unknown decision schema {schema}")
    facts.need(len(history) == len(pairs), "decision-records", f"{name}: history length")
    running = {"minus": 0, "zero": 0, "plus": 0, "errored": 0}
    for k, pair in enumerate(pairs, start=1):
        fo, so, _both, void = pair.counts()
        running["minus"] += fo
        running["plus"] += so
        running["errored"] += void
        running["zero"] += len(tasks) - fo - so - void
        step = history[k - 1] if k <= len(history) and isinstance(history[k - 1], dict) else {}
        if schema == "arci-outcomes/1":
            ok = step.get("counts") == running and step.get("round") == k
        else:
            ok = step.get("errored_pairs") == running["errored"] and step.get("round") == k
        facts.need(ok, "decision-records", f"{name}: round {k} running totals differ")
    records = decision.get("tasks")
    if not isinstance(records, list) or not all(isinstance(r, dict) for r in records):
        raise Stop(f"{name}: decision.json tasks is not a list of objects")
    by_task = {r.get("task_id"): r for r in records}
    facts.need(
        len(by_task) == len(records) and sorted(by_task, key=str) == list(tasks),
        "decision-records",
        f"{name}: tasks records do not name the rule's tasks once each",
    )
    for t, task in enumerate(tasks):
        counts = {"minus": 0, "zero": 0, "plus": 0, "errored": 0}
        for pair in pairs:
            x, y = pair.a[t], pair.b[t]
            key = (
                "errored"
                if VOID in (x, y)
                else "minus"
                if (x, y) == (PASS, FAIL)
                else "plus"
                if (x, y) == (FAIL, PASS)
                else "zero"
            )
            counts[key] += 1
        expect = {
            "task_id": task,
            "pairs": len(pairs),
            "baseline_successes": sum(p.a[t] == PASS for p in pairs),
            "candidate_successes": sum(p.b[t] == PASS for p in pairs),
            "counts": counts,
        }
        record = by_task.get(task, {})
        ok = all(record.get(k) == v for k, v in expect.items())
        facts.need(ok, "decision-records", f"{name}: task {task} record differs")


def check_shortcut(store: Store, units: dict[str, Unit], facts: Facts) -> None:
    entry = store.path_in("shortcut0-golden", "shortcut-0/out/shortcut-all.json")
    golden = json_of(store.text(entry.commit, entry.path), entry.path)
    datasets = {"Live-1": "live1", "Live-2": "live2", "Size-0": "size0"}
    campaigns = windows1 = windows3 = 0
    for campaign in golden.get("campaigns", []):
        if campaign.get("condition") != "identical configuration":
            continue
        dataset = datasets.get(campaign.get("study"))
        unit = units.get(f"{dataset}/unit/{campaign.get('label')}")
        if unit is None:
            facts.need(False, "shortcut0-windows", f"no unit for {campaign.get('label')}")
            continue
        campaigns += 1
        ours1, ours3 = windows(unit)
        keys = ("start", "end", "retained", "excluded", "gap")
        theirs1 = [{k: w.get(k) for k in keys} for w in campaign["windows"]["1"]["windows"]]
        theirs3 = [{k: w.get(k) for k in keys} for w in campaign["windows"]["3"]["windows"]]
        facts.need(theirs1 == ours1, "shortcut0-windows", f"{unit.id}: one-run windows differ")
        facts.need(theirs3 == ours3, "shortcut0-windows", f"{unit.id}: three-run blocks differ")
        windows1 += len(theirs1)
        windows3 += len(theirs3)
    facts.values["shortcut0-windows"] = {
        "campaigns": campaigns,
        "windows1": windows1,
        "windows3": windows3,
    }


def windows(unit: Unit) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    per = []
    for pair in unit.pairs:
        fo, so, _both, void = pair.counts()
        per.append((so - fo, len(unit.tasks) - void, void))
    one = [
        {"start": k, "end": k, "retained": n, "excluded": v, "gap": frac(Fraction(g, n))}
        for k, (g, n, v) in enumerate(per, start=1)
    ]
    three = []
    for b in range(len(per) // 3):
        chunk = per[3 * b : 3 * b + 3]
        n = sum(c[1] for c in chunk)
        three.append(
            {
                "start": 3 * b + 1,
                "end": 3 * b + 3,
                "retained": n,
                "excluded": sum(c[2] for c in chunk),
                "gap": frac(Fraction(sum(c[0] for c in chunk), n)),
            }
        )
    return one, three


# --- Gate-0 and Gate-1 ---------------------------------------------------------------------


def manifest_of(store: Store, name: str, facts: Facts) -> tuple[Entry, list[tuple[str, str, int]]]:
    """The pinned manifest (digest, name, size) and a look at the pinned fetch script."""
    entry = store.one(name, "external-manifest")
    script = store.text(entry.raw["fetch"]["commit"], entry.raw["fetch"]["path"])
    pin = entry.raw.get("revision") or entry.raw.get("source_commit")
    if not isinstance(pin, str) or f'"{pin}"' not in script:
        raise Stop(f"{name}: the fetch script does not pin {pin}")
    rows = []
    for line in store.text(entry.commit, entry.path).splitlines():
        parts = line.split("  ", 3)
        if len(parts) != 4 or not re.fullmatch(r"[0-9a-f]{64}", parts[0]):
            raise Stop(f"{name}: a manifest line is not digest, name, size and source")
        rows.append((parts[0], parts[1], int(parts[2])))
    if len(rows) != entry.raw["files"] or len({r[1] for r in rows}) != len(rows):
        raise Stop(f"{name}: the manifest does not list {entry.raw['files']} distinct files")
    return entry, rows


def external_files(folder: Path, rows: list[tuple[str, str, int]], name: str) -> dict[str, bytes]:
    """Every file of the folder, each matching the manifest by size and SHA-256."""
    if not folder.is_dir():
        raise Stop(f"{name}: data folder not found")
    present = sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file())
    if present != sorted(r[1] for r in rows):
        raise Stop(f"{name}: the data folder's files are not those of the manifest")
    out = {}
    for digest, file, size in rows:
        body = (folder / file).read_bytes()
        if len(body) != size or hashlib.sha256(body).hexdigest() != digest:
            raise Stop(f"{name}: hash mismatch {file}")
        out[file] = body
    return out


def runs_jsonl(store: Store, name: str) -> tuple[str, list[dict[str, Any]]]:
    entry = store.path_in(name, "/a/runs.jsonl")
    rows = rows_of(store.text(entry.commit, entry.path), entry.path)
    if not all(isinstance(r, dict) for r in rows):
        raise Stop(f"{entry.path}: a row is not an object")
    return entry.commit, rows


def histogram(passes: Sequence[int], runs: int) -> list[int]:
    out = [0] * (runs + 1)
    for k in passes:
        out[k] += 1
    return out


def read_gate0(store: Store, folder: Path | None, facts: Facts) -> list[Unit | Offline]:
    entry, rows = manifest_of(store, "gate0-raw", facts)
    _, published = runs_jsonl(store, "gate0")
    every = {r["setup"]: r for r in published if r.get("set") == "all"}
    if len(every) != 12:
        raise Stop('gate0: not 12 rows with "set":"all"')
    if folder is None:
        out: list[Unit | Offline] = []
        for setup, row in sorted(every.items()):
            totals, c = row["run_totals"], row["task_passes"]
            facts.need(
                row["n"] == GATE0_TASKS
                and len(totals) == GATE0_RUNS
                and len(c) == GATE0_RUNS + 1
                and sum(c) == GATE0_TASKS
                and sum(k * ck for k, ck in enumerate(c)) == sum(totals),
                "gate0",
                f"{setup}: histogram and run totals disagree",
            )
            out.append(Offline("gate0", setup, entry.commit, row["n"], totals, c))
        facts.values["gate0"] = {"mode": "offline", "setups": len(out), "tasks": GATE0_TASKS}
        facts.values["external:gate0-raw"] = 0
        return out
    bodies = external_files(folder, rows, "gate0-raw")
    resolved: dict[str, dict[int, set[str]]] = {}
    universe: set[str] = set()
    for _digest, file, _size in rows:
        match = re.fullmatch(r"([^/]+)/run-([0-9]+)\.json", file)
        if match is None:
            raise Stop(f"gate0-raw: file name not understood: {file}")
        report = json_of(utf8(bodies[file], file), file)
        if not isinstance(report, dict) or not isinstance(report.get("resolved_ids"), list):
            raise Stop(f"gate0-raw: {file} has no list resolved_ids")
        for key, value in report.items():
            if key.endswith("_ids") and isinstance(value, list):
                if not all(isinstance(t, str) for t in value):
                    raise Stop(f"gate0-raw: {file} {key} holds a task id that is not a string")
                universe.update(value)
        setup, run = match.group(1), int(match.group(2))
        runs = resolved.setdefault(setup, {})
        if run in runs:
            raise Stop(f"gate0-raw: {setup} run {run} listed twice")
        runs[run] = set(report["resolved_ids"])
    if len(universe) != GATE0_TASKS:
        raise Stop(f"gate0-raw: {len(universe)} task ids, not {GATE0_TASKS}")
    if sorted(resolved) != sorted(every):
        raise Stop("gate0-raw: the setups are not those of runs.jsonl")
    tasks = tuple(sorted(universe))
    units: list[Unit | Offline] = []
    for setup in sorted(resolved):
        if sorted(resolved[setup]) != list(range(GATE0_RUNS)):
            raise Stop(f"gate0-raw: {setup} does not have runs 0 to 9")
        runs_list = [
            tuple(PASS if t in resolved[setup][i] else FAIL for t in tasks)
            for i in range(GATE0_RUNS)
        ]
        names = [f"run-{i}" for i in range(GATE0_RUNS)]
        pairs = [p for _, _, p in pairs_of_runs(runs_list, names)]
        unit = Unit("gate0", setup, setup, entry.commit, tasks, pairs, runs_list, unpaired=True)
        passes = [sum(run[t] == PASS for run in runs_list) for t in range(len(tasks))]
        row = every[setup]
        d_all = sum(k * (GATE0_RUNS - k) for k in passes)
        c = row["task_passes"]
        facts.need(
            row["n"] == GATE0_TASKS
            and histogram(passes, GATE0_RUNS) == c
            and [run.count(PASS) for run in runs_list] == row["run_totals"]
            and Fraction(d_all, GATE0_TASKS * 45)
            == Fraction(sum(k * (GATE0_RUNS - k) * ck for k, ck in enumerate(c)), 500 * 45),
            "gate0",
            f"{setup}: records disagree with runs.jsonl",
        )
        units.append(unit)
    facts.values["gate0"] = {"mode": "raw", "setups": len(units), "tasks": len(tasks)}
    facts.values["external:gate0-raw"] = len(rows)
    return units


def is_pass(reward: Any) -> bool:
    number = isinstance(reward, int | float | Decimal) and not isinstance(reward, bool)
    return number and reward == 1


def whole(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def read_gate1(store: Store, folder: Path | None, facts: Facts) -> list[Unit | Offline]:
    entry, rows = manifest_of(store, "gate1-raw", facts)
    _, published = runs_jsonl(store, "gate1")
    every: dict[str, dict[str, Any]] = {str(r.get("setup")): r for r in published}
    if sorted(every, key=str) != sorted(GATE1_TOTALS) or len(published) != len(GATE1_TOTALS):
        raise Stop("gate1: runs.jsonl does not have the four setups once each")
    out: list[Unit | Offline] = []
    totals_seen: dict[str, list[int]] = {}
    if folder is None:
        for setup, row in sorted(every.items()):
            totals_seen[setup] = list(row["run_totals"])
            out.append(Offline("gate1", setup, entry.commit, row["n"], row["run_totals"], None))
        mode = "offline"
        facts.values["external:gate1-raw"] = 0
    else:
        bodies = external_files(folder, rows, "gate1-raw")
        for _digest, file, _size in rows:
            setup = file.removesuffix(".json")
            if setup not in GATE1_SHAPE or setup == file:
                raise Stop(f"gate1-raw: unknown file {file}")
            records = json.loads(utf8(bodies[file], file), parse_float=Decimal)
            if not isinstance(records, list) or not all(isinstance(r, dict) for r in records):
                raise Stop(f"gate1-raw: {file} is not a list of objects")
            grid: dict[tuple[int, int], str] = {}
            for record in records:
                key = (record.get("task_id"), record.get("trial"))
                if not (whole(key[0]) and whole(key[1])):
                    raise Stop(f"gate1-raw: {file}: a task_id or trial is not an integer")
                if key in grid:
                    raise Stop(f"gate1-raw: {file}: task and trial listed twice")
                grid[key] = PASS if is_pass(record.get("reward")) else FAIL
            tasks = tuple(sorted({k[0] for k in grid}))
            trials = sorted({k[1] for k in grid})
            if (len(tasks), len(trials)) != GATE1_SHAPE[setup] or len(grid) != len(tasks) * len(
                trials
            ):
                raise Stop(f"gate1-raw: {file}: the grid is not complete")
            runs_list = [tuple(grid[(t, trial)] for t in tasks) for trial in trials]
            names = [f"trial-{trial}" for trial in trials]
            pairs = [p for _, _, p in pairs_of_runs(runs_list, names)]
            totals_seen[setup] = [run.count(PASS) for run in runs_list]
            facts.need(every[setup]["n"] == len(tasks), "gate1", f"{setup}: n differs")
            out.append(
                Unit("gate1", setup, setup, entry.commit, tasks, pairs, runs_list, unpaired=True)
            )
        mode = "raw"
        facts.values["external:gate1-raw"] = len(rows)
    for setup, totals in totals_seen.items():
        facts.need(
            totals == every[setup]["run_totals"] == GATE1_TOTALS[setup],
            "gate1",
            f"{setup}: run totals {totals} differ",
        )
    facts.values["gate1"] = {"mode": mode, "setups": len(out)}
    return sorted(out, key=lambda u: u.id)


# --- Gate-2 --------------------------------------------------------------------------------


def is_number(value: Any) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool) and 0 <= value <= MILLION


def parse_or_none(body: bytes) -> Any:
    try:
        return json.loads(body.decode("utf-8"))
    except (ValueError, RecursionError):
        return None


def read_run(
    rows_body: bytes, meta_body: bytes, model: str, ids: Sequence[str]
) -> dict[str, str] | None:
    """One run's outcomes by task, or None when the run is not complete (analyze.py read_run)."""
    meta = parse_or_none(meta_body)
    try:
        text = rows_body.decode("utf-8")
    except UnicodeDecodeError:
        return None
    rows = []
    for line in text.split("\n"):
        if line.strip():
            try:
                rows.append(json.loads(line))
            except (ValueError, RecursionError):
                return None
    if (
        not isinstance(meta, dict)
        or not is_number(meta.get("cost_usd"))
        or not is_number(meta.get("seconds"))
        or any(not isinstance(r, dict) or not isinstance(r.get("task_id"), str) for r in rows)
    ):
        return None
    if meta.get("inspect_status") != "success":
        return None
    if meta.get("returned_models") != [model.split("/", 1)[1]]:
        return None
    seen: dict[str, list[Any]] = {}
    for row in rows:
        seen.setdefault(row["task_id"], []).append(row.get("outcome"))
    known = set(ids)
    if any(task not in known for task in seen):
        return None
    out = {}
    for task in ids:
        got = seen.get(task, [])
        out[task] = PASS if got == ["pass"] else FAIL if got == ["fail"] else VOID
    if 50 * sum(v == VOID for v in out.values()) > len(ids):
        return None
    return out


def read_gate2(store: Store, facts: Facts) -> list[Unit]:
    config_entry = store.path_in("gate2", "/configs.json")
    commit = config_entry.commit
    root = config_entry.path.removesuffix("/configs.json")

    def text(relative: str) -> str:
        return store.text(commit, f"{root}/{relative}")

    configs = json_of(text("configs.json"), "configs.json").get("configs")
    if not isinstance(configs, list) or len(configs) != 15:
        raise Stop("gate2: configs.json does not hold 15 configurations")
    suites = {}
    for kind, size in (("agent", 96), ("tool", 500)):
        ids = text(f"{kind}_suite_ids.txt").splitlines()
        if len(ids) != size or len(set(ids)) != size:
            raise Stop(f"gate2: {kind}_suite_ids.txt does not hold {size} distinct ids")
        suites[kind] = ids
    state = json_of(text("data/state.json"), "state.json")
    done = state.get("done") if isinstance(state, dict) else None
    if not isinstance(done, list):
        raise Stop("gate2: state.json has no list done")
    cells: dict[str, list[dict[str, Any]]] = {cell: [] for cell in GATE2_CELLS}
    for config in configs:
        owners = [c for c in GATE2_CELLS if config["id"].startswith(c + "-")]
        if len(owners) != 1:
            raise Stop(f"gate2: configuration {config['id']} belongs to no cell")
        cells[owners[0]].append(config)
    complete: dict[str, list[str]] = {}
    runs: dict[str, list[dict[str, str]]] = {}
    for cell, members in cells.items():
        ids = suites["agent" if cell.endswith("agent") else "tool"]
        complete[cell] = []
        for config in members:
            runs[config["id"]] = []
        for label in GATE2_LABELS:
            if label not in done:
                continue
            got = {}
            for config in members:
                base = f"data/{label}/{config['id']}"
                rows_body = store.get(commit, f"{root}/{base}.jsonl")
                meta_body = store.get(commit, f"{root}/{base}.meta.json")
                got[config["id"]] = read_run(rows_body, meta_body, config["model"], ids)
            if all(run is not None for run in got.values()):
                complete[cell].append(label)
                for key, run in got.items():
                    if run is not None:
                        runs[key].append(run)
    gate2_checks(text, cells, complete, runs, facts)
    units: list[Unit] = []
    for cell, members in cells.items():
        ids = suites["agent" if cell.endswith("agent") else "tool"]
        tasks = tuple(sorted(ids))
        labels = complete[cell]
        line = {c["id"]: [tuple(r[t] for t in tasks) for r in runs[c["id"]]] for c in members}
        one, two = line[f"{cell}-base-1"], line[f"{cell}-base-2"]
        pairs = [
            Pair(f"{label}/base-1", f"{label}/base-2", a, b)
            for label, a, b in zip(labels, one, two, strict=True)
        ]
        runs_all = [run for p in pairs for run in (p.a, p.b)]
        units.append(Unit("gate2-within", cell, f"{cell}-base", commit, tasks, pairs, runs_all))
        for config in members:
            series = line[config["id"]]
            made = pairs_of_runs(series, labels)
            spans = sum(int(labels[j][6:]) - int(labels[i][6:]) != 1 for i, j, _ in made)
            units.append(
                Unit(
                    "gate2-between",
                    config["id"],
                    config["id"],
                    commit,
                    tasks,
                    [p for _, _, p in made],
                    series,
                    spans=spans,
                    unpaired=True,
                )
            )
    return units


def gate2_checks(
    text: Callable[[str], str],
    cells: dict[str, list[dict[str, Any]]],
    complete: dict[str, list[str]],
    runs: dict[str, list[dict[str, str]]],
    facts: Facts,
) -> None:
    rounds = {r.get("cell"): r for r in rows_of(text("out/a/rounds.jsonl"), "rounds.jsonl")}
    for cell in GATE2_CELLS:
        facts.need(
            rounds.get(cell, {}).get("complete") == complete[cell],
            "gate2-rounds",
            f"{cell}: complete rounds differ",
        )
    facts.values["gate2-rounds"] = {cell: len(complete[cell]) for cell in GATE2_CELLS}
    published = {r.get("config"): r for r in rows_of(text("out/a/runs.jsonl"), "runs.jsonl")}
    count = 0
    for config_id, series in runs.items():
        row = published.get(config_id, {})
        passes = [sum(v == PASS for v in run.values()) for run in series]
        voids = [sum(v == VOID for v in run.values()) for run in series]
        facts.need(
            row.get("passes") == passes and row.get("void") == voids,
            "gate2-passes",
            f"{config_id}: passes or void per round differ",
        )
        count += len(series)
    facts.values["gate2-passes"] = {"configs": len(runs), "runs": count}
    drift = {
        r.get("cell"): r
        for r in rows_of(text("out/a/drift.jsonl"), "drift.jsonl")
        if r.get("test") == "D2"
    }
    values = {}
    for cell in GATE2_CELLS:
        one, two = runs[f"{cell}-base-1"], runs[f"{cell}-base-2"]
        diffs = []
        for a, b in zip(one, two, strict=True):
            pair = Pair("", "", tuple(a.values()), tuple(b[t] for t in a))
            fo, so, _both, _void = pair.counts()
            diffs.append(Fraction(so - fo))
        s2 = sample_variance(diffs)
        facts.need(
            unfrac(drift.get(cell, {}).get("s2", "")) == s2,
            "gate2-drift",
            f"{cell}: s2 differs",
        )
        values[cell] = frac(s2)
    facts.values["gate2-drift"] = values


# --- rows ----------------------------------------------------------------------------------


@dataclass
class Row:
    id: str
    dataset: str
    units: list[Unit | Offline]
    setups: dict[str, Any]
    gaps: dict[str, Any]


def base_fields(
    dataset: str, rid: str, units: Sequence[Unit | Offline], setup: str
) -> dict[str, Any]:
    study, kind, pairing, role = DATASETS[dataset]
    offline = isinstance(units[0], Offline)
    unit = units[0]
    return {
        "id": rid,
        "study": study,
        "kind": kind,
        "role": role,
        "pairing": pairing,
        "mode": "offline" if offline else "raw",
        "commit": unit.commit,
        "setup": setup,
        "units": len(units),
        "stored_verdict": (
            unit.verdict
            if isinstance(unit, Unit) and len(units) == 1 and unit.verdict is not None
            else None
        ),
        "gap_spans": (
            unit.spans if dataset == "gate2-between" and isinstance(unit, Unit) else None
        ),
    }


def gap_fields(
    gaps: list[Fraction], blocks: list[Fraction], spread: Fraction | None
) -> dict[str, Any]:
    drop10, rise10, drop5, rise5 = threshold_counts(gaps)
    b_drop10, b_rise10, b_drop5, b_rise5 = threshold_counts(blocks)
    return {
        "gaps": [frac(g) for g in gaps],
        "gap_min": frac(min(gaps)),
        "gap_max": frac(max(gaps)),
        "gap_sd_ppm": root_ppm(sample_variance(gaps)) if len(gaps) >= 2 else None,
        "drop10": drop10,
        "rise10": rise10,
        "drop5": drop5,
        "rise5": rise5,
        "blocks3": len(blocks),
        "block3_gaps": [frac(b) for b in blocks],
        "block3_drop10": b_drop10,
        "block3_rise10": b_rise10,
        "block3_drop5": b_drop5,
        "block3_rise5": b_rise5,
        "run_spread": None if spread is None else frac(spread),
    }


def all_pairs(unit: Unit) -> tuple[int, int, tuple[int, int] | None]:
    """D_all and N_all over every unordered pair of the unit's runs, and the task-level interval."""
    m = len(unit.runs)
    d_all = n_all = 0
    xs: list[Fraction] = []
    voided = False
    for t in range(len(unit.tasks)):
        column = [run[t] for run in unit.runs]
        p, f = column.count(PASS), column.count(FAIL)
        d_all += p * f
        n_all += (p + f) * (p + f - 1) // 2
        voided = voided or p + f != m
        xs.append(Fraction(p * (m - p), m * (m - 1) // 2))
    return d_all, n_all, None if voided else task_interval_ppm(xs)


def paired_row(dataset: str, rid: str, units: list[Unit], setup: str) -> Row:
    n = len(units[0].tasks)
    if any(u.tasks != units[0].tasks for u in units):
        raise Stop(f"{rid}: units of a pooled row have different task sets")
    fo = so = both = void = 0
    gaps: list[Fraction] = []
    blocks: list[Fraction] = []
    differed: set[int] = set()
    for unit in units:
        per = []
        for pair in unit.pairs:
            f1, s1, b1, v1 = pair.counts()
            scored = n - v1
            if scored == 0:
                raise Stop(f"{unit.id}: a run pair with no scored pair")
            fo, so, both, void = fo + f1, so + s1, both + b1, void + v1
            gaps.append(Fraction(s1 - f1, scored))
            per.append((s1 - f1, scored))
            differed.update(
                t
                for t, (x, y) in enumerate(zip(pair.a, pair.b, strict=True))
                if {x, y} == {PASS, FAIL}
            )
        for b in range(len(per) // 3):
            chunk = per[3 * b : 3 * b + 3]
            blocks.append(Fraction(sum(c[0] for c in chunk), sum(c[1] for c in chunk)))
    runs = [run for u in units for run in u.runs]
    rates = []
    for run in runs:
        graded = sum(x != VOID for x in run)
        if graded == 0:
            raise Stop(f"{rid}: a run with no graded task")
        rates.append(Fraction(run.count(PASS), graded))
    scored = n * sum(len(u.pairs) for u in units) - void
    d = fo + so
    v = Fraction(d, scored)
    low, high = wilson_ppm(d, scored)
    fields = base_fields(dataset, rid, units, setup)
    unpaired = units[0].unpaired and len(units) == 1
    d_all = n_all = None
    task_low = task_high = None
    if unpaired:
        d_all, n_all, interval = all_pairs(units[0])
        if interval is not None:
            task_low, task_high = interval
    fields.update(
        {
            "tasks": n,
            "task_set": task_set_id(units[0].tasks),
            "runs": len(runs),
            "run_pairs": len(gaps),
            "pairs_scored": scored,
            "pairs_void": void,
            "differ": d,
            "first_only": fo,
            "second_only": so,
            "both_pass": both,
            "share": frac(v),
            "pass_rate": frac(Fraction(2 * both + d, 2 * scored)),
            "wilson_low_ppm": low,
            "wilson_high_ppm": high,
            "zero_upper_ppm": zero_bound_ppm(scored) if d == 0 else None,
            "tasks_differed": len(differed),
            "differ_arg": f"{d}/{scored}",
            "agreement_arg": f"{scored - d}/{scored}",
            "differ_arg_accepted": d < scored and accepted(v),
            "all_pairs_differ": d_all,
            "all_pairs_scored": n_all,
            "all_pairs_share": None if d_all is None or not n_all else frac(Fraction(d_all, n_all)),
            "all_pairs_differ_arg": None if d_all is None else f"{d_all}/{n_all}",
            "all_pairs_low_ppm": task_low,
            "all_pairs_high_ppm": task_high,
        }
    )
    spread = max(rates) - min(rates) if len(runs) > 2 else None
    gap_row = {"id": rid, **gap_fields(gaps, blocks, spread)}
    gap_row.update(
        {
            "implied_sd1_ppm": root_ppm(v / n),
            "implied_half1_ppm": root_ppm(Z * v / n),
            "implied_half3_ppm": root_ppm(Z * v / (n * 3)),
        }
    )
    return Row(rid, dataset, list(units), fields, gap_row)


def accepted(value: Fraction) -> bool:
    """`--differ` takes a value in [0, 1) whose lowest terms have at most 7 digits each side."""
    return 0 <= value < 1 and (
        value == 0 or (value.numerator < 10**7 and value.denominator < 10**7)
    )


def offline_row(unit: Offline) -> Row:
    n, t = unit.n, unit.totals
    m = len(t)
    gaps = [Fraction(t[2 * i + 1] - t[2 * i], n) for i in range(m // 2)]
    blocks = [
        Fraction(sum(t[2 * i + 1] - t[2 * i] for i in range(3 * b, 3 * b + 3)), 3 * n)
        for b in range(len(gaps) // 3)
    ]
    fields = base_fields(unit.dataset, unit.id, [unit], unit.label)
    nulls = (
        "task_set",
        "differ",
        "first_only",
        "second_only",
        "both_pass",
        "share",
        "tasks_differed",
        "differ_arg",
        "agreement_arg",
        "differ_arg_accepted",
        "wilson_low_ppm",
        "wilson_high_ppm",
        "zero_upper_ppm",
        "all_pairs_differ",
        "all_pairs_scored",
        "all_pairs_share",
        "all_pairs_differ_arg",
        "all_pairs_low_ppm",
        "all_pairs_high_ppm",
    )
    fields.update(dict.fromkeys(nulls))
    fields.update(
        {
            "tasks": n,
            "runs": m,
            "run_pairs": m // 2,
            "pairs_scored": n * (m // 2),
            "pairs_void": 0,
            "pass_rate": frac(Fraction(sum(t), m * n)),
        }
    )
    if unit.histogram is not None:
        c = unit.histogram
        runs = len(c) - 1
        d_all = sum(k * (runs - k) * ck for k, ck in enumerate(c))
        n_all = n * runs * (runs - 1) // 2
        xs = [
            Fraction(k * (runs - k), runs * (runs - 1) // 2)
            for k, ck in enumerate(c)
            for _ in range(ck)
        ]
        low, high = task_interval_ppm(xs)
        fields.update(
            {
                "all_pairs_differ": d_all,
                "all_pairs_scored": n_all,
                "all_pairs_share": frac(Fraction(d_all, n_all)),
                "all_pairs_differ_arg": f"{d_all}/{n_all}",
                "all_pairs_low_ppm": low,
                "all_pairs_high_ppm": high,
            }
        )
    spread = Fraction(max(t) - min(t), n) if m > 2 else None
    gap_row = {"id": unit.id, **gap_fields(gaps, blocks, spread)}
    gap_row.update(dict.fromkeys(("implied_sd1_ppm", "implied_half1_ppm", "implied_half3_ppm")))
    return Row(unit.id, unit.dataset, [unit], fields, gap_row)


def make_rows(units: list[Unit | Offline]) -> list[Row]:
    rows: list[Row] = []
    for unit in units:
        if isinstance(unit, Offline):
            rows.append(offline_row(unit))
        else:
            rows.append(paired_row(unit.dataset, unit.id, [unit], unit.setup))
    for dataset in POOLED:
        groups: dict[str, list[Unit]] = {}
        for unit in units:
            if isinstance(unit, Unit) and unit.dataset == dataset:
                groups.setdefault(unit.setup, []).append(unit)
        for setup, members in sorted(groups.items()):
            if len(members) >= 2:
                members.sort(key=lambda u: u.id)
                rows.append(paired_row(dataset, f"{dataset}/pooled/{setup}", members, setup))
    return sorted(rows, key=lambda r: r.id)


def pairs_bytes(units: list[Unit | Offline]) -> bytes:
    lines: list[dict[str, Any]] = []
    for unit in sorted(units, key=lambda u: u.id):
        if unit.dataset in EXTERNAL or not isinstance(unit, Unit):
            continue
        lines.append({"id": unit.id, "tasks": list(unit.tasks)})
        for k, pair in enumerate(unit.pairs, start=1):
            lines.append(
                {
                    "id": unit.id,
                    "pair": k,
                    "first": pair.first,
                    "second": pair.second,
                    "a": "".join(pair.a),
                    "b": "".join(pair.b),
                }
            )
    return jsonl(lines)


# --- tables --------------------------------------------------------------------------------


def tenths(value: Fraction) -> int:
    """value * 1000 rounded half away from zero (tenths of a percent or of a point)."""
    scaled = value * 1000
    sign = -1 if scaled < 0 else 1
    return sign * math.floor(abs(scaled) + Fraction(1, 2))


def show(t: int, unit: str = "%") -> str:
    sign = "-" if t < 0 else ""
    return f"{sign}{abs(t) // 10}.{abs(t) % 10}{unit}"


def pct(value: str | None) -> str:
    return "-" if value is None else show(tenths(unfrac(value)))


def points(value: str | None, signed: bool = True) -> str:
    if value is None:
        return "-"
    t = tenths(unfrac(value))
    return ("+" if signed and t > 0 else "") + show(t, "")


def ppm_points(value: int | None) -> str:
    return "-" if value is None else show((value + 500) // 1000, "")


def wilson_text(low: int | None, high: int | None) -> str:
    if low is None or high is None:
        return "-"
    return f"{show(low // 1000)} to {show(-(-high // 1000))}"


def tables(rows: list[Row], checks: list[dict[str, Any]], modes: dict[str, str]) -> str:
    by_dataset: dict[str, list[Row]] = {}
    for row in rows:
        by_dataset.setdefault(row.dataset, []).append(row)
    out = [
        "# Same-1 tables",
        "",
        f"Written by `same1.py`. Gate-0 rows: {modes['gate0']} mode. Gate-1 rows: "
        f"{modes['gate1']} mode. Every other row is read from the records in git.",
        "",
        "Share is D/N, the differing task pairs D among the N scored pairs, in percent with",
        "one decimal (rounded half up). The 95% Wilson ends are rounded outward to 0.1%.",
        "Wilson treats the N task pairs as independent; when whole runs shift together it is",
        'too narrow (SPEC.md, "The interval\'s assumption"). Gaps are the second run minus the',
        "first run, in points (1/100 of a pass rate) with one decimal, rounded half away from",
        "zero. `-` marks a value that does not apply or is not known in offline mode.",
        "",
        "## Per setup",
        "",
    ]
    head = (
        "| Row | Setup | n | R | N | Void | D | Share | 95% Wilson | D = 0 bound | Pass rate "
        "| First-only | Second-only | Tasks differed | Stored verdict |"
    )
    for dataset in DATASETS:
        group = by_dataset.get(dataset, [])
        if not group:
            continue
        s = group[0].setups
        name = s["study"] + STUDY_SUFFIX.get(dataset, "")
        out += [f"### {name} ({s['kind']}, `{s['commit'][:7]}`, {s['mode']})", "", head]
        out.append("|---|---|" + "---:|" * 12 + "---|")
        for row in group:
            s = row.setups
            level, label = row.id.split("/", 2)[1:]
            bound = s["zero_upper_ppm"]
            out.append(
                f"| {level} {label} | {s['setup']} | {s['tasks']} | {s['run_pairs']} "
                f"| {s['pairs_scored']} | {s['pairs_void']} | {dash(s['differ'])} "
                f"| {pct(s['share'])} | {wilson_text(s['wilson_low_ppm'], s['wilson_high_ppm'])} "
                f"| {'-' if bound is None else show(-(-bound // 1000))} | {pct(s['pass_rate'])} "
                f"| {dash(s['first_only'])} | {dash(s['second_only'])} "
                f"| {dash(s['tasks_differed'])} | {dash(s['stored_verdict'])} |"
            )
        out.append("")
    out += [
        "## All run pairs (designs the study did not pair)",
        "",
        "Every unordered pair of the unit's runs. Pairs that share a run are not independent, so",
        "there is no Wilson interval; the interval is the task-level normal one of SPEC.md.",
        "",
        "| Row | Runs | D_all | N_all | Share | Task-level 95% | Gaps that span missed rounds |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        s = row.setups
        if s["pairing"] != "disjoint":
            continue
        out.append(
            f"| {row.id} | {s['runs']} | {dash(s['all_pairs_differ'])} "
            f"| {dash(s['all_pairs_scored'])} | {pct(s['all_pairs_share'])} "
            f"| {wilson_text(s['all_pairs_low_ppm'], s['all_pairs_high_ppm'])} "
            f"| {dash(s['gap_spans'])} |"
        )
    out += [
        "",
        "## Gaps",
        "",
        "One-run gaps per run pair and three-run blocks (run pairs 1-3, 4-6, ...). Counts at or",
        "beyond ten and five points are exact fractions. The planner's model (descriptive only):",
        "SD sqrt(v/n) of a one-run gap and 95% half-range z sqrt(v/(n k)), with v = D/N.",
        "",
        "| Row | R | Min | Max | SD | <= -10 / >= +10 | <= -5 / >= +5 | Blocks "
        "| Blocks <= -10 / >= +10 | Blocks <= -5 / >= +5 | Run spread | Model SD | Model half 1 "
        "| Model half 3 |",
        "|---|" + "---:|" * 13,
    ]
    for row in rows:
        g, s = row.gaps, row.setups
        out.append(
            f"| {row.id} | {s['run_pairs']} | {points(g['gap_min'])} | {points(g['gap_max'])} "
            f"| {ppm_points(g['gap_sd_ppm'])} | {g['drop10']} / {g['rise10']} "
            f"| {g['drop5']} / {g['rise5']} | {g['blocks3']} "
            f"| {g['block3_drop10']} / {g['block3_rise10']} "
            f"| {g['block3_drop5']} / {g['block3_rise5']} "
            f"| {points(g['run_spread'], signed=False)} | {ppm_points(g['implied_sd1_ppm'])} "
            f"| {ppm_points(g['implied_half1_ppm'])} | {ppm_points(g['implied_half3_ppm'])} |"
        )
    out += [
        "",
        "## Planner spellings",
        "",
        "Unreduced. `arci plan change --rule interval` takes the share only through `--differ`; it",
        "refuses `--pilot` and `--agreement`. `--agreement` belongs to the default rule.",
        "",
        "| Row | `--differ` | Taken | `--agreement` | All pairs `--differ` |",
        "|---|---|---|---|---|",
    ]
    for row in rows:
        s = row.setups
        taken = s["differ_arg_accepted"]
        out.append(
            f"| {row.id} | {dash(s['differ_arg'])} "
            f"| {'-' if taken is None else 'yes' if taken else 'no'} "
            f"| {dash(s['agreement_arg'])} | {dash(s['all_pairs_differ_arg'])} |"
        )
    out += [
        "",
        "## Pooled footer",
        "",
        "Caution: a pooled row joins the units of one setup within one study. It is not one",
        "rate: it mixes units whose shares differ, and its interval treats every pair as",
        "independent. Neither level is preferred; the unit rows above are the per-setup counts.",
        "",
        "| Study | Kind | Unit rows | Unit shares, lowest to highest | Pooled rows |",
        "|---|---|---:|---|---:|",
    ]
    pooled_rows: list[tuple[Row, str]] = []
    for dataset in DATASETS:
        group = by_dataset.get(dataset, [])
        if not group:
            continue
        units = [r for r in group if "/unit/" in r.id]
        pooled = [r for r in group if "/pooled/" in r.id]
        span = share_span(units)
        study = group[0].setups["study"] + STUDY_SUFFIX.get(dataset, "")
        out.append(
            f"| {study} | {group[0].setups['kind']} | {len(units)} | {span} | {len(pooled)} |"
        )
        for p in pooled:
            setup = p.setups["setup"]
            members = [r for r in units if r.setups["setup"] == setup]
            pooled_rows.append((p, share_span(members)))
    out += [
        "",
        "| Pooled row | Units | D/N | Share | 95% Wilson | Its units' shares |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for p, span in pooled_rows:
        s = p.setups
        out.append(
            f"| {p.id} | {s['units']} | {s['differ']}/{s['pairs_scored']} | {pct(s['share'])} "
            f"| {wilson_text(s['wilson_low_ppm'], s['wilson_high_ppm'])} | {span} |"
        )
    out += ["", "## Checks", "", "| Check | Result | Value |", "|---|---|---|"]
    for check in checks:
        value = json.dumps(check["value"], sort_keys=True, separators=(",", ":"))
        out.append(f"| {check['check']} | pass | `{value}` |")
    return "\n".join(out) + "\n"


def dash(value: Any) -> str:
    return "-" if value is None else str(value)


STUDY_SUFFIX = {"gate2-within": " within", "gate2-between": " between"}


def share_span(rows: Sequence[Row]) -> str:
    shares = [unfrac(r.setups["share"]) for r in rows if r.setups["share"] is not None]
    if not shares:
        return "-"
    return f"{show(tenths(min(shares)))} to {show(tenths(max(shares)))}"


# --- main ----------------------------------------------------------------------------------


def count(
    store: Store, gate0: Path | None, gate1: Path | None
) -> tuple[list[Row], list[dict[str, Any]], bytes, dict[str, str]]:
    facts = Facts()
    size0 = read_size0(store, facts)
    check_size0_same0(store, size0, facts)
    board0 = read_board0(store, facts)
    check_board0_same0(board0, facts)
    units: list[Unit | Offline] = [*size0, *board0, *read_reply0(store, facts)]
    names = sorted({e.set for e in store.entries if e.set.split("/")[0] in CAMPAIGNS})
    campaigns = [read_campaign(store, name, facts) for name in names]
    units += campaigns
    facts.values["decision-records"] = {
        "campaigns": len(campaigns),
        "rounds": sum(len(u.pairs) for u in campaigns),
    }
    facts.values["stored-verdicts"] = {u.id: [u.verdict, len(u.pairs)] for u in campaigns}
    units += read_gate0(store, gate0, facts)
    units += read_gate1(store, gate1, facts)
    units += read_gate2(store, facts)
    by_id = {u.id: u for u in units if isinstance(u, Unit)}
    if len({u.id for u in units}) != len(units):
        raise Stop("two units have one id")
    check_shortcut(store, by_id, facts)
    rows = make_rows(units)
    pairs = pairs_bytes(units)
    modes = {"gate0": "offline" if gate0 is None else "raw"}
    modes["gate1"] = "offline" if gate1 is None else "raw"
    externals = {
        "gate0-raw": facts.values.pop("external:gate0-raw"),
        "gate1-raw": facts.values.pop("external:gate1-raw"),
    }
    facts.values["inputs"] = {"external_files": externals, "kinds": store.kinds_read()}
    expected = dict(EXPECTED)
    expected["inputs"] = {
        "external_files": {
            name: 0 if modes[name[:5]] == "offline" else files
            for name, files in EXTERNAL_FILES.items()
        },
        "kinds": KINDS,
    }
    expected["gate0"] = {"mode": modes["gate0"], "setups": 12, "tasks": 500}
    expected["gate1"] = {"mode": modes["gate1"], "setups": 4}
    facts.values["pairs-file"] = {
        "lines": pairs.count(b"\n"),
        "sha256": hashlib.sha256(pairs).hexdigest(),
    }
    expected["pairs-file"] = facts.values["pairs-file"]
    for check, value in expected.items():
        facts.need(facts.values.get(check) == value, check, f"value {facts.values.get(check)}")
    if facts.failures:
        for failure in facts.failures:
            print(f"check failed: {failure}", file=sys.stderr)
        raise Stop(f"{len(facts.failures)} check failures")
    checks = [{"check": k, "value": facts.values[k]} for k in sorted(expected)]
    return rows, checks, pairs, modes


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n", 1)[0])
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--gate0-data", type=Path)
    parser.add_argument("--gate1-data", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--pairs", type=Path, required=True)
    options = parser.parse_args(argv)
    inputs = json_of(utf8(options.inputs.read_bytes(), "inputs.json"), "inputs.json")
    store = Store(inputs, git_fetch(options.repo))
    rows, checks, pairs, modes = count(store, options.gate0_data, options.gate1_data)
    options.out.mkdir(parents=True, exist_ok=True)
    (options.out / "setups.jsonl").write_bytes(jsonl(r.setups for r in rows))
    (options.out / "gaps.jsonl").write_bytes(jsonl(r.gaps for r in rows))
    (options.out / "checks.jsonl").write_bytes(jsonl(checks))
    (options.out / "tables.md").write_bytes(tables(rows, checks, modes).encode("utf-8"))
    options.pairs.parent.mkdir(parents=True, exist_ok=True)
    options.pairs.write_bytes(gzip.compress(pairs, compresslevel=9, mtime=0))
    print(f"same1: {len(rows)} rows, {len(checks)} checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
