"""Same-1, second count: how often two runs of one unchanged setup differ, setup by setup.

Written from SPEC.md and inputs.json alone. Standard library only. In-repository records are read
with read-only `git cat-file --batch` at the commits pinned in inputs.json; the Gate-0 and Gate-1
records come from the folders given on the command line and are checked against their pinned
manifests. Without a folder, that set is counted offline from its published run totals.

    python -I recount.py --repo REPO --inputs inputs.json \
        [--gate0-data DIR] [--gate1-data DIR] --out OUT --pairs PAIRS.jsonl.gz

Writes OUT/setups.jsonl, OUT/gaps.jsonl, OUT/checks.jsonl and the pairs file, and only when every
check passes.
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
from collections import Counter
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import Any

MILLION = 10**6
Z = Fraction(19599639845400536, 10**16) ** 2
TENTH = Fraction(1, 10)
TWENTIETH = Fraction(1, 20)
HEX40 = re.compile(r"[0-9a-f]{40}")
HEX64 = re.compile(r"[0-9a-f]{64}")

STUDY = {
    "size0": "Size-0",
    "board0": "Board-0",
    "reply0": "Reply-0",
    "live1": "Live-1",
    "live2": "Live-2",
    "live3": "Live-3",
    "note0": "Note-0",
    "adojo0": "AgentDojo-0",
    "adojo2": "AgentDojo-2",
    "gate0": "Gate-0",
    "gate1": "Gate-1",
    "gate2-within": "Gate-2",
    "gate2-between": "Gate-2",
}
KIND = {
    "size0": "local-paired",
    "live1": "local-paired",
    "live2": "local-paired",
    "live3": "local-paired",
    "note0": "local-paired",
    "adojo0": "local-paired",
    "adojo2": "local-paired",
    "board0": "local-two-trials",
    "reply0": "local-two-trials",
    "gate0": "published-reruns",
    "gate1": "published-reruns",
    "gate2-within": "hosted-reruns",
    "gate2-between": "hosted-reruns",
}
CAMPAIGN_DATASETS = ("live1", "live2", "live3", "note0", "adojo0", "adojo2")

# Constants of the checks, copied from SPEC.md.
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
}
for _k in range(1, 13):
    STORED_VERDICTS[f"live2/unit/Q4-NULL-{_k:02d}"] = ["INCONCLUSIVE", 10]
STORED_VERDICTS["live2/unit/Q4-NULL-02"] = ["PASS", 10]
STORED_VERDICTS["live2/unit/Q4-NULL-06"] = ["PASS", 4]
GATE1_TOTALS = {
    "gpt-4o-retail": [71, 71, 69, 67],
    "sonnet-35-new-retail": [84, 81, 81, 79, 81, 70, 86, 75],
    "gpt-4o-airline": [21, 22, 20, 21],
    "sonnet-35-new-airline": [25, 20, 22, 24, 23, 23, 21, 26],
}
GATE1_GRID = {
    "gpt-4o-airline": (50, 4),
    "gpt-4o-retail": (115, 4),
    "sonnet-35-new-airline": (50, 8),
    "sonnet-35-new-retail": (115, 8),
}
GATE2_CELLS = ("an-agent", "an-tool", "oa-agent", "oa-tool")
GATE2_LABELS = [f"round-{k:02d}" for k in range(1, 49)]
GATE2_DRIFT = {
    "an-agent": "6735/992",
    "an-tool": "6447/992",
    "oa-agent": "451/62",
    "oa-tool": "1623/62",
}
POOLED_SIZE0 = ("q2-clean", "q2-null", "q4-clean", "q4-null", "q9-clean", "q9-null")


Row = dict[str, Any]


class Stop(Exception):
    """A reading rule of the spec is broken: the program stops and writes nothing."""


# --- small helpers -----------------------------------------------------------------------------


def frac(value: Fraction | int) -> str:
    value = Fraction(value)
    return f"{value.numerator}/{value.denominator}"


def dump(row: Any) -> str:
    return json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def utf8(data: bytes, what: str) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise Stop(f"{what}: not UTF-8") from None


def load_json(data: bytes, what: str) -> Any:
    try:
        return json.loads(utf8(data, what))
    except ValueError as error:
        raise Stop(f"{what}: not JSON ({error})") from None


def load_jsonl(data: bytes, what: str) -> list[Any]:
    rows: list[Any] = []
    for number, line in enumerate(utf8(data, what).split("\n"), 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except ValueError as error:
            raise Stop(f"{what}: line {number} is not JSON ({error})") from None
    return rows


def letter(outcome: Any, passed: str, failed: str) -> str:
    if outcome == passed:
        return "P"
    if outcome == failed:
        return "F"
    return "V"


def root_ppm(square: Fraction) -> int:
    """floor(10^6 * sqrt(square)) as isqrt(floor(10^12 * square))."""
    if square < 0:
        raise Stop("negative square")
    return math.isqrt(square.numerator * 10**12 // square.denominator)


def ends_ppm(centre: Fraction, width2: Fraction) -> tuple[int, int]:
    """The ends of centre -/+ sqrt(width2) in ppm, rounded outward, cut to [0, 10^6]."""
    u = centre * MILLION
    w = width2 * MILLION**2
    margin = math.isqrt(math.ceil(w)) + 2
    low = math.floor(u) - margin
    while u - (low + 1) >= 0 and (u - (low + 1)) ** 2 >= w:
        low += 1
    high = math.ceil(u) + margin
    while (high - 1) - u >= 0 and ((high - 1) - u) ** 2 >= w:
        high -= 1
    return max(low, 0), min(high, MILLION)


def wilson_ppm(d: int, n: int) -> tuple[int, int]:
    centre = (d + Z / 2) / (n + Z)
    width2 = Z * (Fraction(d * (n - d), n) + Z / 4) / (n + Z) ** 2
    low, high = ends_ppm(centre, width2)
    if d == 0:
        low = 0
    if d == n:
        high = MILLION
    return low, high


def zero_upper_ppm(n: int) -> int:
    """Smallest k in [0, 10^6] with 40 * (10^6 - k)^n <= 10^(6n)."""
    target = 10 ** (6 * n)
    low, high = 0, MILLION
    while low < high:
        mid = (low + high) // 2
        if 40 * (MILLION - mid) ** n <= target:
            high = mid
        else:
            low = mid + 1
    return low


def sample_variance(values: list[Fraction]) -> Fraction:
    m = len(values)
    mean = sum(values, Fraction(0)) / m
    return sum(((x - mean) ** 2 for x in values), Fraction(0)) / (m - 1)


def task_level_ppm(xs: list[Fraction]) -> tuple[int, int]:
    n = len(xs)
    mean = sum(xs, Fraction(0)) / n
    return ends_ppm(mean, Z * sample_variance(xs) / n)


def differ_accepted(d: int, n: int) -> bool:
    """What `rate(..., zero=True)` takes: a value in [0, 1), lowest terms of at most 7 digits."""
    if not 0 <= d < n:
        return False
    value = Fraction(d, n)
    return value == 0 or (len(str(value.numerator)) <= 7 and len(str(value.denominator)) <= 7)


def task_set_id(tasks: list[Any]) -> str:
    return digest("\n".join(str(t) for t in tasks).encode("utf-8"))[:12]


def threshold_counts(values: list[Fraction]) -> tuple[int, int, int, int]:
    return (
        sum(v <= -TENTH for v in values),
        sum(v >= TENTH for v in values),
        sum(v <= -TWENTIETH for v in values),
        sum(v >= TWENTIETH for v in values),
    )


# --- git objects -------------------------------------------------------------------------------


class Store:
    """Every git object of inputs.json, read once with `git cat-file --batch` and hash-checked."""

    def __init__(self, repo: Path, inputs: dict[str, Any]) -> None:
        commits = {c["commit"] for c in inputs["commits"]}
        self.wanted: dict[tuple[str, str], str] = {}
        self.kinds: Counter[str] = Counter()
        for entry in inputs["inputs"]:
            kind = entry["kind"]
            if kind not in ("git-blob", "zip-in-git", "external-manifest"):
                raise Stop(f"unknown input kind {kind}")
            self.kinds[kind] += 1
            self.want(entry["commit"], entry["path"], entry["sha256"], commits)
            if kind == "external-manifest":
                fetch = entry["fetch"]
                self.want(fetch["commit"], fetch["path"], fetch["sha256"], commits)
        keys = list(self.wanted)
        self.blobs = cat_file(repo, keys)
        for key in keys:
            if digest(self.blobs[key]) != self.wanted[key]:
                raise Stop(f"hash mismatch: {key[0][:7]}:{key[1]}")
        self.used: set[tuple[str, str]] = set()

    def want(self, commit: str, path: str, sha: str, commits: set[str]) -> None:
        if not HEX40.fullmatch(commit) or commit not in commits:
            raise Stop(f"commit {commit} is not a full pinned commit")
        if not HEX64.fullmatch(sha):
            raise Stop(f"bad sha256 for {path}")
        key = (commit, path)
        if key in self.wanted:
            raise Stop(f"listed twice in inputs.json: {path}")
        self.wanted[key] = sha

    def get(self, commit: str, path: str) -> bytes:
        key = (commit, path)
        if key not in self.wanted:
            raise Stop(f"not listed in inputs.json: {commit[:7]}:{path}")
        self.used.add(key)
        return self.blobs[key]


def cat_file(repo: Path, keys: list[tuple[str, str]]) -> dict[tuple[str, str], bytes]:
    request = "".join(f"{commit}:{path}\n" for commit, path in keys).encode("utf-8")
    done = subprocess.run(
        ["git", "-C", str(repo), "cat-file", "--batch"],
        input=request,
        capture_output=True,
        check=False,
    )
    if done.returncode != 0:
        raise Stop("git cat-file failed: " + done.stderr.decode("utf-8", "replace").strip())
    out = done.stdout
    pos = 0
    blobs: dict[tuple[str, str], bytes] = {}
    for key in keys:
        end = out.index(b"\n", pos)
        header = out[pos:end].decode("utf-8", "replace").split()
        if len(header) != 3 or header[1] != "blob":
            raise Stop(f"missing file: {key[0][:7]}:{key[1]}")
        size = int(header[2])
        blobs[key] = out[end + 1 : end + 1 + size]
        if out[end + 1 + size : end + 2 + size] != b"\n":
            raise Stop("git cat-file output is cut short")
        pos = end + 2 + size
    if pos != len(out):
        raise Stop("git cat-file returned more than was asked")
    return blobs


# --- units -------------------------------------------------------------------------------------


class Unit:
    """The records of one setup from one campaign, run-day or collection."""

    def __init__(
        self,
        dataset: str,
        label: str,
        *,
        commit: str,
        setup: str,
        tasks: list[Any],
        pairs: list[tuple[str, str, str, str]],
        runs: list[str],
        stored_verdict: str | None = None,
        unpaired: bool = False,
        gap_spans: int | None = None,
    ) -> None:
        self.dataset = dataset
        self.label = label
        self.uid = f"{dataset}/unit/{label}"
        self.commit = commit
        self.setup = setup
        self.tasks = tasks
        self.pairs = pairs
        self.runs = runs
        self.stored_verdict = stored_verdict
        self.unpaired = unpaired
        self.gap_spans = gap_spans
        for _, _, a, b in pairs:
            if len(a) != len(tasks) or len(b) != len(tasks):
                raise Stop(f"{self.uid}: a run does not cover the task list")


def counted(a: str, b: str) -> tuple[int, int, int, int, int, int]:
    """Scored, void, differing, first-only, second-only and both-pass pairs of one run pair."""
    scored = void = first = second = both = 0
    for x, y in zip(a, b, strict=True):
        if x == "V" or y == "V":
            void += 1
            continue
        scored += 1
        if x == "P" and y == "P":
            both += 1
        elif x == "P":
            first += 1
        elif y == "P":
            second += 1
    return scored, void, first + second, first, second, both


def paired_unit(
    dataset: str,
    label: str,
    commit: str,
    setup: str,
    tasks: list[Any],
    pairs: list[tuple[str, str, str, str]],
    stored_verdict: str | None = None,
) -> Unit:
    runs = [run for _, _, a, b in pairs for run in (a, b)]
    return Unit(
        dataset,
        label,
        commit=commit,
        setup=setup,
        tasks=tasks,
        pairs=pairs,
        runs=runs,
        stored_verdict=stored_verdict,
    )


def disjoint_unit(
    dataset: str,
    label: str,
    commit: str,
    setup: str,
    tasks: list[Any],
    names: list[str],
    runs: list[str],
    gap_spans: int | None = None,
) -> Unit:
    pairs = [(names[i], names[i + 1], runs[i], runs[i + 1]) for i in range(0, len(runs) - 1, 2)]
    return Unit(
        dataset,
        label,
        commit=commit,
        setup=setup,
        tasks=tasks,
        pairs=pairs,
        runs=runs,
        unpaired=True,
        gap_spans=gap_spans,
    )


def gap_fields(gaps: list[Fraction], blocks: list[Fraction]) -> dict[str, Any]:
    drop10, rise10, drop5, rise5 = threshold_counts(gaps)
    bdrop10, brise10, bdrop5, brise5 = threshold_counts(blocks)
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
        "block3_gaps": [frac(g) for g in blocks],
        "block3_drop10": bdrop10,
        "block3_rise10": brise10,
        "block3_drop5": bdrop5,
        "block3_rise5": brise5,
    }


def null_setup_fields() -> dict[str, Any]:
    keys = (
        "all_pairs_differ",
        "all_pairs_scored",
        "all_pairs_share",
        "all_pairs_differ_arg",
        "all_pairs_low_ppm",
        "all_pairs_high_ppm",
        "stored_verdict",
        "gap_spans",
        "zero_upper_ppm",
    )
    return dict.fromkeys(keys)


def base_fields(dataset: str, label: str, level: str, units: int, commit: str, setup: str) -> Row:
    return {
        "id": f"{dataset}/{level}/{label}",
        "study": STUDY[dataset],
        "kind": KIND[dataset],
        "role": "secondary" if dataset == "gate2-between" else "primary",
        "pairing": "disjoint" if dataset in ("gate0", "gate1", "gate2-between") else "study",
        "mode": "raw",
        "commit": commit,
        "setup": setup,
        "units": units,
    }


def raw_rows(level: str, label: str, units: list[Unit]) -> tuple[Row, Row]:
    """The setups and gaps rows of one unit, or of a pooled row over its units."""
    units = sorted(units, key=lambda u: u.uid)
    first = units[0]
    tasks = first.tasks
    for unit in units:
        if unit.tasks != tasks:
            raise Stop(f"{first.dataset}/{level}/{label}: units differ in their task sets")
    n = len(tasks)
    scored = void = differ = first_only = second_only = both = 0
    gaps: list[Fraction] = []
    blocks: list[Fraction] = []
    differed: set[int] = set()
    for unit in units:
        terms: list[tuple[int, int]] = []
        for _, _, a, b in unit.pairs:
            s, v, d, f, c, p = counted(a, b)
            if s == 0:
                raise Stop(f"{unit.uid}: a run pair has no scored pair")
            scored, void, differ = scored + s, void + v, differ + d
            first_only, second_only, both = first_only + f, second_only + c, both + p
            gaps.append(Fraction(c - f, s))
            terms.append((c - f, s))
            for t, (x, y) in enumerate(zip(a, b, strict=True)):
                if x != "V" and y != "V" and x != y:
                    differed.add(t)
        for i in range(len(terms) // 3):
            chunk = terms[3 * i : 3 * i + 3]
            blocks.append(Fraction(sum(x for x, _ in chunk), sum(y for _, y in chunk)))
    runs = [run for unit in units for run in unit.runs]
    rates: list[Fraction] = []
    for run in runs:
        graded = run.count("P") + run.count("F")
        if graded == 0:
            raise Stop(f"{first.dataset}/{level}/{label}: a run has no graded task")
        rates.append(Fraction(run.count("P"), graded))
    row = base_fields(first.dataset, label, level, len(units), first.commit, first.setup)
    row.update(null_setup_fields())
    wilson_low, wilson_high = wilson_ppm(differ, scored)
    row.update(
        {
            "tasks": n,
            "task_set": task_set_id(tasks),
            "runs": len(runs),
            "run_pairs": len(gaps),
            "pairs_scored": scored,
            "pairs_void": void,
            "differ": differ,
            "first_only": first_only,
            "second_only": second_only,
            "both_pass": both,
            "share": frac(Fraction(differ, scored)),
            "pass_rate": frac(Fraction(2 * both + differ, 2 * scored)),
            "wilson_low_ppm": wilson_low,
            "wilson_high_ppm": wilson_high,
            "zero_upper_ppm": zero_upper_ppm(scored) if differ == 0 else None,
            "tasks_differed": len(differed),
            "differ_arg": f"{differ}/{scored}",
            "agreement_arg": f"{scored - differ}/{scored}",
            "differ_arg_accepted": differ_accepted(differ, scored),
        }
    )
    if level == "unit":
        row["stored_verdict"] = first.stored_verdict
        row["gap_spans"] = first.gap_spans
    if first.unpaired:
        if len(units) != 1:
            raise Stop("an unpaired design is never pooled")
        m = len(first.runs)
        d_all = n_all = 0
        any_void = False
        xs: list[Fraction] = []
        for t in range(n):
            column = [run[t] for run in first.runs]
            k, f = column.count("P"), column.count("F")
            any_void = any_void or k + f < m
            d_all += k * f
            n_all += (k + f) * (k + f - 1) // 2
            xs.append(Fraction(k * (m - k), m * (m - 1) // 2))
        row["all_pairs_differ"] = d_all
        row["all_pairs_scored"] = n_all
        row["all_pairs_share"] = frac(Fraction(d_all, n_all))
        row["all_pairs_differ_arg"] = f"{d_all}/{n_all}"
        if not any_void:
            row["all_pairs_low_ppm"], row["all_pairs_high_ppm"] = task_level_ppm(xs)
    v = Fraction(differ, scored)
    gap_row: dict[str, Any] = {"id": row["id"]}
    gap_row.update(gap_fields(gaps, blocks))
    gap_row["run_spread"] = frac(max(rates) - min(rates)) if len(runs) > 2 else None
    gap_row["implied_sd1_ppm"] = root_ppm(v / n)
    gap_row["implied_half1_ppm"] = root_ppm(Z * v / n)
    gap_row["implied_half3_ppm"] = root_ppm(Z * v / (n * 3))
    return row, gap_row


def offline_rows(
    dataset: str, label: str, commit: str, n: int, totals: list[int], histogram: list[int] | None
) -> tuple[Row, Row]:
    """Gate-0 or Gate-1 rows read without their data folder, as the Output files table says."""
    m = len(totals)
    pairs = m // 2
    row = base_fields(dataset, label, "unit", 1, commit, label)
    row.update(null_setup_fields())
    for key in (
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
    ):
        row[key] = None
    row.update(
        {
            "mode": "offline",
            "tasks": n,
            "runs": m,
            "run_pairs": pairs,
            "pairs_scored": n * pairs,
            "pairs_void": 0,
            "pass_rate": frac(Fraction(sum(totals), m * n)),
        }
    )
    if histogram is not None:
        d_all = sum(k * (m - k) * c for k, c in enumerate(histogram))
        n_all = n * m * (m - 1) // 2
        xs = [
            Fraction(k * (m - k), m * (m - 1) // 2)
            for k, c in enumerate(histogram)
            for _ in range(c)
        ]
        row["all_pairs_differ"] = d_all
        row["all_pairs_scored"] = n_all
        row["all_pairs_share"] = frac(Fraction(d_all, n_all))
        row["all_pairs_differ_arg"] = f"{d_all}/{n_all}"
        row["all_pairs_low_ppm"], row["all_pairs_high_ppm"] = task_level_ppm(xs)
    steps = [totals[2 * i + 1] - totals[2 * i] for i in range(pairs)]
    gaps = [Fraction(s, n) for s in steps]
    blocks = [Fraction(sum(steps[3 * i : 3 * i + 3]), 3 * n) for i in range(pairs // 3)]
    gap_row: dict[str, Any] = {"id": row["id"]}
    gap_row.update(gap_fields(gaps, blocks))
    gap_row["run_spread"] = frac(Fraction(max(totals) - min(totals), n)) if m > 2 else None
    gap_row["implied_sd1_ppm"] = None
    gap_row["implied_half1_ppm"] = None
    gap_row["implied_half3_ppm"] = None
    return row, gap_row


# --- checks ------------------------------------------------------------------------------------


class Checks:
    def __init__(self) -> None:
        self.values: dict[str, Any] = {}
        self.failures: list[str] = []

    def record(self, name: str, value: Any, expected: Any, problems: list[str]) -> None:
        self.values[name] = value
        if value != expected:
            problems = [*problems, f"value {dump(value)} is not {dump(expected)}"]
        for problem in problems:
            self.failures.append(f"{name}: {problem}")


# --- readers -----------------------------------------------------------------------------------


def entries_of(inputs: dict[str, Any], name: str) -> list[dict[str, Any]]:
    return [e for e in inputs["inputs"] if e["set"] == name]


def one_commit(entries: list[dict[str, Any]], what: str) -> str:
    commits = {e["commit"] for e in entries}
    if len(commits) != 1:
        raise Stop(f"{what}: inputs at more than one commit")
    return commits.pop()


def read_archive(store: Store, inputs: dict[str, Any], name: str) -> tuple[str, zipfile.ZipFile]:
    entries = entries_of(inputs, name)
    archive = [e for e in entries if e["kind"] == "zip-in-git"]
    sums = [e for e in entries if e["kind"] == "git-blob" and e["path"].endswith(".sha256")]
    if len(archive) != 1 or len(sums) != 1 or len(entries) != 2:
        raise Stop(f"{name}: expected one archive and its .sha256 file")
    data = store.get(archive[0]["commit"], archive[0]["path"])
    published = utf8(store.get(sums[0]["commit"], sums[0]["path"]), "sha256 file").split()
    found = digest(data)
    base = archive[0]["path"].rsplit("/", 1)[-1]
    if published != [found, base]:
        raise Stop(f"{name}: archive SHA-256 differs from its published .sha256 file")
    return found, zipfile.ZipFile(io.BytesIO(data))


def read_size0(store: Store, inputs: dict[str, Any], checks: Checks) -> tuple[list[Unit], str]:
    archive_hash, archive = read_archive(store, inputs, "size0")
    commit = one_commit(entries_of(inputs, "size0"), "size0")
    pattern = re.compile(
        r"claims/([^/]+)/store/([^/]+)@([0-9a-f]{64})/(trials\.jsonl|decision\.json)"
    )
    folders: dict[str, dict[str, bytes]] = {}
    for name in archive.namelist():
        match = pattern.fullmatch(name)
        if not match:
            continue
        run, inner, _, file = match.groups()
        if inner != run:
            raise Stop(f"size0: store folder {inner} under run {run}")
        folder = folders.setdefault(run, {})
        if file in folder:
            raise Stop(f"size0: {run} has two store folders")
        folder[file] = archive.read(name)
    trials_total = 0
    units: list[Unit] = []
    scoring_ok = True
    for run in sorted(folders):
        files = folders[run]
        if set(files) != {"trials.jsonl", "decision.json"}:
            raise Stop(f"size0: {run} lacks a trials.jsonl or decision.json")
        name = re.fullmatch(r"size0-(d\d+)-([a-z0-9]+-(?:clean|null))", run)
        if not name:
            raise Stop(f"size0: run name {run}")
        rows = load_jsonl(files["trials.jsonl"], f"size0 {run} trials")
        trials_total += len(rows)
        rounds: dict[int, dict[str, list[dict[str, Any]]]] = {}
        for row in rows:
            trial = row.get("trial_id")
            if not isinstance(trial, str) or not re.match(r"r[0-9]{6}:", trial):
                raise Stop(f"size0 {run}: trial_id {trial!r}")
            if row.get("arm") not in ("baseline", "candidate"):
                raise Stop(f"size0 {run}: arm {row.get('arm')!r}")
            if not isinstance(row.get("pair_id"), str) or not isinstance(row.get("task_id"), str):
                raise Stop(f"size0 {run}: pair_id or task_id is not a string")
            success = row.get("contract", {}).get("success") is True
            if (row.get("outcome") == "PASS") != success:
                scoring_ok = False
            rounds.setdefault(int(trial[1:7]), {}).setdefault(row["pair_id"], []).append(row)
        last = max(rounds)
        if sorted(rounds) != list(range(1, last + 1)):
            raise Stop(f"size0 {run}: rounds are not 1 to {last}")
        tasks: list[str] | None = None
        pairs: list[tuple[str, str, str, str]] = []
        for number in range(1, last + 1):
            by_pair = rounds[number]
            if len(by_pair) != 8:
                raise Stop(f"size0 {run} round {number}: {len(by_pair)} pair ids")
            sides: dict[str, dict[str, str]] = {"baseline": {}, "candidate": {}}
            for pair_rows in by_pair.values():
                arms = sorted(r["arm"] for r in pair_rows)
                task_ids = {r["task_id"] for r in pair_rows}
                if arms != ["baseline", "candidate"] or len(task_ids) != 1:
                    raise Stop(f"size0 {run} round {number}: a pair is not one task, two arms")
                for r in pair_rows:
                    if r["task_id"] in sides[r["arm"]]:
                        raise Stop(f"size0 {run} round {number}: task listed twice")
                    sides[r["arm"]][r["task_id"]] = letter(r.get("outcome"), "PASS", "FAIL")
            round_tasks = sorted(sides["baseline"])
            if len(round_tasks) != 8 or sorted(sides["candidate"]) != round_tasks:
                raise Stop(f"size0 {run} round {number}: not 8 distinct tasks")
            if tasks is None:
                tasks = round_tasks
            elif round_tasks != tasks:
                raise Stop(f"size0 {run} round {number}: unknown task id")
            a = "".join(sides["baseline"][t] for t in tasks)
            b = "".join(sides["candidate"][t] for t in tasks)
            pairs.append((f"r{number}/baseline", f"r{number}/candidate", a, b))
        assert tasks is not None
        decision = load_json(files["decision.json"], f"size0 {run} decision")
        verdict = decision.get("verdict")
        if not isinstance(verdict, str):
            raise Stop(f"size0 {run}: no stored verdict")
        units.append(paired_unit("size0", run, commit, name.group(2), tasks, pairs, verdict))
    checks.record(
        "size0-scoring",
        {"trials": trials_total},
        {"trials": 2160},
        [] if scoring_ok else ["an outcome disagrees with contract.success"],
    )
    pair_total = sum(len(u.pairs) * len(u.tasks) for u in units)
    checks.record(
        "size0-rounds",
        {"pairs": pair_total, "rounds": sum(len(u.pairs) for u in units), "runs": len(units)},
        {"pairs": 1080, "rounds": 135, "runs": 14},
        [],
    )
    verdicts = Counter(u.stored_verdict for u in units)
    checks.record(
        "size0-verdicts",
        {word: verdicts.get(word, 0) for word in ("BLOCK", "INCONCLUSIVE", "PASS")},
        {"BLOCK": 0, "INCONCLUSIVE": 7, "PASS": 7},
        [] if set(verdicts) <= {"BLOCK", "INCONCLUSIVE", "PASS"} else ["another verdict word"],
    )
    return units, archive_hash


def size0_same0(units: list[Unit], counts: dict[str, Any], checks: Checks) -> None:
    blocks: list[tuple[Any, ...]] = []
    primary: list[tuple[Any, ...]] = []
    totals = {"drop": 0, "gain": 0, "neither": 0}
    blocks3 = blocks5 = 0
    for unit in units:
        rounds = len(unit.pairs)
        blocks3 += rounds // 3
        blocks5 += rounds // 5
        for i in range(rounds // 3):
            chunk = unit.pairs[3 * i : 3 * i + 3]
            base = sum(a.count("P") for _, _, a, _ in chunk)
            cand = sum(b.count("P") for _, _, _, b in chunk)
            blocks.append((unit.label, 3 * i + 1, 3 * i + 3, base, cand))
            if i == 0:
                difference = cand - base
                result = "drop" if difference <= -3 else "gain" if difference >= 3 else "neither"
                totals[result] += 1
                primary.append((unit.label, 1, 3, base, cand, result))
    problems: list[str] = []
    published = sorted(
        (r["run"], r["first_round"], r["last_round"], r["baseline_passes"], r["candidate_passes"])
        for r in counts["three_round_blocks"]
    )
    if sorted(blocks) != published:
        problems.append("three-round blocks differ from counts.json")
    rows = sorted(
        (
            r["run"],
            r["first_round"],
            r["last_round"],
            r["baseline_passes"],
            r["candidate_passes"],
            r["result"],
        )
        for r in counts["primary_rows"]
    )
    if sorted(primary) != rows or len(rows) != 14:
        problems.append("primary rows differ from counts.json")
    if counts["primary_totals"] != totals:
        problems.append("primary totals differ from counts.json")
    per_run = counts["per_run"]
    if blocks3 != sum(r["blocks_by_width"]["3"] for r in per_run):
        problems.append("three-round block count differs from per_run")
    if blocks5 != sum(r["blocks_by_width"]["5"] for r in per_run):
        problems.append("five-round block count differs from per_run")
    if sorted((r["run"], r["rounds"]) for r in per_run) != sorted(
        (u.label, len(u.pairs)) for u in units
    ):
        problems.append("rounds per run differ from per_run")
    checks.record(
        "size0-same0",
        {"blocks3": blocks3, "blocks5": blocks5, **totals},
        {"blocks3": 41, "blocks5": 26, "drop": 0, "gain": 3, "neither": 11},
        problems,
    )


def read_board0(
    store: Store, inputs: dict[str, Any], counts: dict[str, Any], checks: Checks
) -> tuple[list[Unit], str]:
    archive_hash, archive = read_archive(store, inputs, "board0")
    commit = one_commit(entries_of(inputs, "board0"), "board0")
    folder = re.compile(r"clean/board0-(d\d+)-(M\d+)-clean/([^/]+)/(.+)")
    files: dict[tuple[str, str], dict[str, bytes]] = {}
    for name in archive.namelist():
        match = folder.fullmatch(name)
        if not match:
            continue
        day, slot, task, rest = match.groups()
        entry = files.setdefault((f"{day}-{slot}", task), {})
        if rest == "trials.jsonl":
            entry[rest] = archive.read(name)
    by_unit: dict[str, dict[str, bytes]] = {}
    for (label, task), entry in files.items():
        if "trials.jsonl" not in entry:
            raise Stop(f"board0 {label}/{task}: missing trials.jsonl")
        by_unit.setdefault(label, {})[task] = entry["trials.jsonl"]
    if len(by_unit) != 10:
        raise Stop(f"board0: {len(by_unit)} model-days")
    units: list[Unit] = []
    for label in sorted(by_unit):
        tasks = sorted(by_unit[label])
        if len(tasks) != 16:
            raise Stop(f"board0 {label}: {len(tasks)} task folders")
        a, b = [], []
        for task in tasks:
            rows = load_jsonl(by_unit[label][task], f"board0 {label}/{task}")
            if len(rows) != 2 or sorted(r.get("arm") for r in rows) != ["baseline", "candidate"]:
                raise Stop(f"board0 {label}/{task}: not two rows, baseline and candidate")
            if any(r.get("task_id") != task for r in rows):
                raise Stop(f"board0 {label}/{task}: unknown task id")
            side = {r["arm"]: letter(r.get("outcome"), "PASS", "FAIL") for r in rows}
            a.append(side["baseline"])
            b.append(side["candidate"])
        pairs = [("baseline", "candidate", "".join(a), "".join(b))]
        units.append(paired_unit("board0", label, commit, label.split("-")[1], tasks, pairs))
    by_slot: Counter[str] = Counter()
    by_day: Counter[str] = Counter()
    slot_pairs: Counter[str] = Counter()
    day_pairs: Counter[str] = Counter()
    per_run = []
    total_d = total_n = 0
    for unit in units:
        s, _, d, *_ = counted(unit.pairs[0][2], unit.pairs[0][3])
        day, slot = unit.label.split("-")
        by_slot[slot] += d
        by_day[day] += d
        slot_pairs[slot] += s
        day_pairs[day] += s
        total_d += d
        total_n += s
        per_run.append((f"board0-{unit.label}-clean", day, slot, s, d))
    problems: list[str] = []
    published = counts["board0_clean"]
    if published["overall"] != {"pairs": total_n, "different": total_d}:
        problems.append("overall differs from counts.json")
    if published["by_slot"] != {
        k: {"pairs": slot_pairs[k], "different": by_slot[k]} for k in by_slot
    }:
        problems.append("by_slot differs from counts.json")
    if published["by_day"] != {k: {"pairs": day_pairs[k], "different": by_day[k]} for k in by_day}:
        problems.append("by_day differs from counts.json")
    rows = sorted(
        (r["run"], r["day"], r["slot"], r["pairs"], r["different"]) for r in published["per_run"]
    )
    if rows != sorted(per_run):
        problems.append("per_run differs from counts.json")
    checks.record(
        "board0-same0",
        {
            "by_day": dict(sorted(by_day.items())),
            "by_slot": dict(sorted(by_slot.items())),
            "differ": total_d,
            "pairs": total_n,
        },
        {
            "by_day": {"d1": 4, "d2": 1},
            "by_slot": {"M1": 0, "M2": 2, "M3": 0, "M4": 3, "M5": 0},
            "differ": 5,
            "pairs": 160,
        },
        problems,
    )
    return units, archive_hash


def read_reply0(store: Store, inputs: dict[str, Any], checks: Checks) -> list[Unit]:
    entries = entries_of(inputs, "reply0")
    commit = one_commit(entries, "reply0")
    pattern = re.compile(r"plan/exec/v2/study/reply-0/runs/([^/]+)/trials\.jsonl")
    groups: dict[str, dict[str, tuple[str, str]]] = {}
    rows_by_kind: Counter[str] = Counter()
    neither: list[str] = []
    failed: list[str] = []
    for entry in entries:
        match = pattern.fullmatch(entry["path"])
        if not match:
            raise Stop(f"reply0: unexpected path {entry['path']}")
        parts = match.group(1).split("-", 5)
        if len(parts) != 6 or parts[0] != "reply0" or parts[1] not in ("clean", "unscripted"):
            raise Stop(f"reply0: folder name {match.group(1)}")
        _, row_kind, model, cell, cell_again, task = parts
        if cell != cell_again:
            raise Stop(f"reply0: folder {match.group(1)} names two cells")
        task_id = f"{cell}-{task}"
        rows = load_jsonl(store.get(entry["commit"], entry["path"]), f"reply0 {match.group(1)}")
        if len(rows) != 2 or sorted(r.get("arm") for r in rows) != ["baseline", "candidate"]:
            raise Stop(f"reply0 {match.group(1)}: not two rows, baseline and candidate")
        if any(r.get("condition_id") != cell for r in rows):
            raise Stop(f"reply0 {match.group(1)}: condition_id is not the cell")
        if any(r.get("task_id") != task_id for r in rows):
            raise Stop(f"reply0 {match.group(1)}: unknown task id")
        side = {r["arm"]: letter(r.get("outcome"), "PASS", "FAIL") for r in rows}
        label = f"{row_kind}-{model}-{cell}"
        group = groups.setdefault(label, {})
        if task_id in group:
            raise Stop(f"reply0 {label}: task {task_id} listed twice")
        group[task_id] = (side["baseline"], side["candidate"])
        rows_by_kind[row_kind] += 1
        if row_kind == "clean" and "P" not in side.values():
            neither.append(f"{model}/{task_id}")
        if row_kind == "unscripted":
            failed.extend(f"{model}/{task_id}" for r in rows if r.get("outcome") == "FAIL")
    units: list[Unit] = []
    for label in sorted(groups):
        tasks = sorted(groups[label])
        a = "".join(groups[label][t][0] for t in tasks)
        b = "".join(groups[label][t][1] for t in tasks)
        units.append(
            paired_unit("reply0", label, commit, label, tasks, [("baseline", "candidate", a, b)])
        )
    checks.record(
        "reply0-rows",
        {"clean": rows_by_kind["clean"], "unscripted": rows_by_kind["unscripted"]},
        {"clean": 128, "unscripted": 48},
        [],
    )
    checks.record(
        "reply0-published",
        {"clean_neither": sorted(neither), "unscripted_failed": sorted(failed)},
        REPLY0_PUBLISHED,
        [],
    )
    return units


def read_campaigns(store: Store, inputs: dict[str, Any], checks: Checks) -> list[Unit]:
    names = sorted(
        {e["set"] for e in inputs["inputs"] if e["set"].split("/")[0] in CAMPAIGN_DATASETS}
    )
    snapshot = re.compile(r"(.+)/round-(\d{3})/(baseline|candidate)\.snapshot\.jsonl")
    decision_path = re.compile(r"(.+)/(round-\d{3})/decision\.json")
    verdict_path = re.compile(r"(.+)/verdict\.txt")
    units: list[Unit] = []
    problems: list[str] = []
    verdicts: dict[str, list[Any]] = {}
    rounds_total = 0
    for name in names:
        dataset, label = name.split("/", 1)
        entries = entries_of(inputs, name)
        commit = one_commit(entries, name)
        sides: dict[tuple[int, str], bytes] = {}
        roots: set[str] = set()
        decision: tuple[str, bytes] | None = None
        verdict_text: bytes | None = None
        for entry in entries:
            path = entry["path"]
            data = store.get(commit, path)
            if match := snapshot.fullmatch(path):
                roots.add(match.group(1))
                sides[(int(match.group(2)), match.group(3))] = data
            elif match := decision_path.fullmatch(path):
                roots.add(match.group(1))
                if decision is not None:
                    raise Stop(f"{name}: two decision files")
                decision = (match.group(2), data)
            elif match := verdict_path.fullmatch(path):
                roots.add(match.group(1))
                verdict_text = data
            else:
                raise Stop(f"{name}: unexpected path {path}")
        if len(roots) != 1 or decision is None or verdict_text is None:
            raise Stop(f"{name}: campaign files are not one folder with decision and verdict")
        last = max(number for number, _ in sides)
        expected_keys = {(k, s) for k in range(1, last + 1) for s in ("baseline", "candidate")}
        if set(sides) != expected_keys:
            raise Stop(f"{name}: round folders are not round-001 to round-{last:03d}")
        if decision[0] != f"round-{last:03d}":
            raise Stop(f"{name}: decision.json is not in the last round folder")
        record = load_json(decision[1], f"{name} decision")
        tasks = list(record["rule"]["tasks"])
        if len(set(tasks)) != len(tasks) or not all(isinstance(t, str) for t in tasks):
            raise Stop(f"{name}: rule.tasks is not a list of distinct ids")
        tasks = sorted(tasks)
        known = set(tasks)
        pairs: list[tuple[str, str, str, str]] = []
        for number in range(1, last + 1):
            vectors = []
            for side in ("baseline", "candidate"):
                rows = load_jsonl(sides[(number, side)], f"{name} round {number} {side}")
                seen: dict[str, str] = {}
                for row in rows:
                    task = row.get("task_id") if isinstance(row, dict) else None
                    if not isinstance(task, str) or task not in known:
                        raise Stop(f"{name} round {number} {side}: unknown task id {task!r}")
                    if task in seen:
                        raise Stop(f"{name} round {number} {side}: task {task} listed twice")
                    seen[task] = letter(row.get("outcome"), "pass", "fail")
                vectors.append("".join(seen.get(t, "V") for t in tasks))
            folder = f"round-{number:03d}"
            pairs.append((f"{folder}/baseline", f"{folder}/candidate", vectors[0], vectors[1]))
        problems.extend(decision_problems(name, record, tasks, pairs))
        lines = [
            line
            for line in utf8(verdict_text, f"{name} verdict").split("\n")
            if line.startswith("VERDICT: ")
        ]
        words = lines[0][len("VERDICT: ") :].split() if len(lines) == 1 else []
        if not words:
            raise Stop(f"{name}: verdict.txt has no single VERDICT line")
        setup = "Q4-NULL" if label.startswith("Q4-NULL-") else label
        unit = paired_unit(dataset, label, commit, setup, tasks, pairs, words[0])
        units.append(unit)
        verdicts[unit.uid] = [words[0], last]
        rounds_total += last
    checks.record(
        "decision-records",
        {"campaigns": len(names), "rounds": rounds_total},
        {"campaigns": 18, "rounds": 157},
        problems,
    )
    checks.record("stored-verdicts", verdicts, STORED_VERDICTS, [])
    return units


def decision_problems(
    name: str, record: dict[str, Any], tasks: list[str], pairs: list[tuple[str, str, str, str]]
) -> list[str]:
    schema = record.get("schema_version")
    history = record.get("history")
    problems: list[str] = []
    if schema not in ("arci-outcomes/1", "arci-change-decision/2"):
        return [f"{name}: schema {schema}"]
    if not isinstance(history, list) or len(history) != len(pairs):
        return [f"{name}: history does not have one entry per round"]
    running = {"minus": 0, "zero": 0, "plus": 0, "errored": 0}
    per_task = {
        t: {"minus": 0, "zero": 0, "plus": 0, "errored": 0, "base": 0, "cand": 0} for t in tasks
    }
    for k, (_, _, a, b) in enumerate(pairs, 1):
        for t, x, y in zip(tasks, a, b, strict=True):
            kind = (
                "errored"
                if x == "V" or y == "V"
                else "minus"
                if (x, y) == ("P", "F")
                else "plus"
                if (x, y) == ("F", "P")
                else "zero"
            )
            running[kind] += 1
            per_task[t][kind] += 1
            per_task[t]["base"] += x == "P"
            per_task[t]["cand"] += y == "P"
        entry = history[k - 1]
        if entry.get("round") != k:
            problems.append(f"{name}: history entry {k} is round {entry.get('round')}")
        if schema == "arci-outcomes/1":
            if entry.get("counts") != running:
                problems.append(f"{name}: running counts differ at round {k}")
        elif entry.get("errored_pairs") != running["errored"]:
            problems.append(f"{name}: errored pairs differ at round {k}")
    records = record.get("tasks")
    if not isinstance(records, list) or sorted(r.get("task_id") for r in records) != tasks:
        return [*problems, f"{name}: task records do not list the rule's tasks once each"]
    for r in records:
        mine = per_task[r["task_id"]]
        counts = {key: mine[key] for key in ("minus", "zero", "plus", "errored")}
        if (
            r.get("counts") != counts
            or r.get("pairs") != len(pairs)
            or r.get("baseline_successes") != mine["base"]
            or r.get("candidate_successes") != mine["cand"]
        ):
            problems.append(f"{name}: task record {r['task_id']} differs from the snapshots")
    return problems


def shortcut_windows(units: dict[str, Unit], shortcut: dict[str, Any], checks: Checks) -> None:
    datasets = {"Size-0": "size0", "Live-1": "live1", "Live-2": "live2"}
    problems: list[str] = []
    campaigns = windows1 = windows3 = 0
    for campaign in shortcut["campaigns"]:
        if campaign["condition"] != "identical configuration":
            continue
        campaigns += 1
        dataset = datasets.get(campaign["study"])
        unit = units.get(f"{dataset}/unit/{campaign['label']}")
        if unit is None:
            problems.append(f"no unit for {campaign['study']} {campaign['label']}")
            continue
        ones: list[tuple[Any, ...]] = []
        terms: list[tuple[int, int, int]] = []
        for r, (_, _, a, b) in enumerate(unit.pairs, 1):
            s, v, _, f, c, _ = counted(a, b)
            ones.append((r, r, s, v, frac(Fraction(c - f, s))))
            terms.append((c - f, s, v))
        threes: list[tuple[Any, ...]] = []
        for i in range(len(terms) // 3):
            chunk = terms[3 * i : 3 * i + 3]
            s = sum(x[1] for x in chunk)
            threes.append(
                (
                    3 * i + 1,
                    3 * i + 3,
                    s,
                    sum(x[2] for x in chunk),
                    frac(Fraction(sum(x[0] for x in chunk), s)),
                )
            )
        for width, mine in (("1", ones), ("3", threes)):
            theirs = [
                (w["start"], w["end"], w["retained"], w["excluded"], w["gap"])
                for w in campaign["windows"][width]["windows"]
            ]
            if theirs != mine:
                problems.append(f"{campaign['label']}: windows of width {width} differ")
        windows1 += len(campaign["windows"]["1"]["windows"])
        windows3 += len(campaign["windows"]["3"]["windows"])
    checks.record(
        "shortcut0-windows",
        {"campaigns": campaigns, "windows1": windows1, "windows3": windows3},
        {"campaigns": 28, "windows1": 260, "windows3": 78},
        problems,
    )


def external_files(entry: dict[str, Any], manifest: bytes, folder: Path) -> list[tuple[str, bytes]]:
    """The files of a data folder, each checked by size and SHA-256 against the pinned manifest."""
    rows: list[tuple[str, str, int]] = []
    for line in utf8(manifest, "manifest").splitlines():
        fields = line.split("  ", 3)
        if len(fields) != 4 or not HEX64.fullmatch(fields[0]) or not fields[2].isdigit():
            raise Stop(f"{entry['set']}: manifest line {line!r}")
        rows.append((fields[0], fields[1], int(fields[2])))
    if len(rows) != entry["files"] or len({name for _, name, _ in rows}) != len(rows):
        raise Stop(f"{entry['set']}: the manifest does not list {entry['files']} distinct files")
    if not folder.is_dir():
        raise Stop(f"{entry['set']}: data folder not found")
    present = sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file())
    if present != sorted(name for _, name, _ in rows):
        raise Stop(f"{entry['set']}: the data folder holds other files than the manifest lists")
    out: list[tuple[str, bytes]] = []
    for sha, name, size in rows:
        data = (folder / name).read_bytes()
        if len(data) != size or digest(data) != sha:
            raise Stop(f"{entry['set']}: hash mismatch: {name}")
        out.append((name, data))
    return out


def read_gate0(
    store: Store, inputs: dict[str, Any], folder: Path | None, checks: Checks
) -> tuple[list[Unit], list[tuple[Row, Row]], int]:
    manifest_entry = entries_of(inputs, "gate0-raw")[0]
    golden_entry = entries_of(inputs, "gate0")[0]
    manifest = store.get(manifest_entry["commit"], manifest_entry["path"])
    store.get(manifest_entry["fetch"]["commit"], manifest_entry["fetch"]["path"])
    published = load_jsonl(store.get(golden_entry["commit"], golden_entry["path"]), "gate0 runs")
    every = {r["setup"]: r for r in published if r.get("set") == "all"}
    commit = manifest_entry["commit"]
    problems: list[str] = []
    if folder is None:
        rows = []
        for setup in sorted(every):
            r = every[setup]
            if sum(r["task_passes"]) != r["n"]:
                problems.append(f"{setup}: histogram does not sum to n")
            if sum(k * c for k, c in enumerate(r["task_passes"])) != sum(r["run_totals"]):
                problems.append(f"{setup}: histogram and run totals disagree")
            rows.append(
                offline_rows("gate0", setup, commit, r["n"], r["run_totals"], r["task_passes"])
            )
        tasks = {r["n"] for r in every.values()}
        checks.record(
            "gate0",
            {
                "mode": "offline",
                "setups": len(every),
                "tasks": tasks.pop() if len(tasks) == 1 else None,
            },
            {"mode": "offline", "setups": 12, "tasks": 500},
            problems,
        )
        return [], rows, 0
    files = external_files(manifest_entry, manifest, folder)
    reports: dict[str, dict[int, dict[str, Any]]] = {}
    universe: set[str] = set()
    for name, data in files:
        match = re.fullmatch(r"([^/]+)/run-(\d+)\.json", name)
        if not match:
            raise Stop(f"gate0: manifest name {name}")
        report = load_json(data, f"gate0 {name}")
        if not isinstance(report, dict) or not isinstance(report.get("resolved_ids"), list):
            raise Stop(f"gate0 {name}: no resolved_ids list")
        for key, value in report.items():
            if key.endswith("_ids") and isinstance(value, list):
                if not all(isinstance(t, str) for t in value):
                    raise Stop(f"gate0 {name}: {key} holds a non-string id")
                universe.update(value)
        reports.setdefault(match.group(1), {})[int(match.group(2))] = report
    if len(universe) != 500:
        raise Stop(f"gate0: {len(universe)} task ids, expected 500")
    tasks = sorted(universe)
    units: list[Unit] = []
    for setup in sorted(reports):
        runs_of = reports[setup]
        if sorted(runs_of) != list(range(10)):
            raise Stop(f"gate0 {setup}: runs are not 0 to 9")
        runs = []
        for i in range(10):
            resolved = set(runs_of[i]["resolved_ids"])
            runs.append("".join("P" if t in resolved else "F" for t in tasks))
        names = [f"run-{i}" for i in range(10)]
        unit = disjoint_unit("gate0", setup, commit, setup, tasks, names, runs)
        units.append(unit)
        golden = every.get(setup)
        totals = [run.count("P") for run in runs]
        histogram = [0] * 11
        for t in range(len(tasks)):
            histogram[sum(run[t] == "P" for run in runs)] += 1
        if golden is None or golden["n"] != 500:
            problems.append(f"{setup}: no published set-all row of n 500")
            continue
        if golden["run_totals"] != totals:
            problems.append(f"{setup}: run totals differ from runs.jsonl")
        if golden["task_passes"] != histogram:
            problems.append(f"{setup}: histogram differs from runs.jsonl")
        d_all = sum(
            sum(x != y for x, y in zip(runs[i], runs[j], strict=True))
            for i in range(10)
            for j in range(i + 1, 10)
        )
        if Fraction(d_all, 500 * 45) != Fraction(
            sum(k * (10 - k) * c for k, c in enumerate(golden["task_passes"])), 500 * 45
        ):
            problems.append(f"{setup}: all-pairs share differs from the histogram")
    if sorted(every) != sorted(reports):
        problems.append("setups differ from runs.jsonl")
    checks.record(
        "gate0",
        {"mode": "raw", "setups": len(units), "tasks": len(tasks)},
        {"mode": "raw", "setups": 12, "tasks": 500},
        problems,
    )
    return units, [], len(files)


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float, Decimal)) and not isinstance(value, bool)


def read_gate1(
    store: Store, inputs: dict[str, Any], folder: Path | None, checks: Checks
) -> tuple[list[Unit], list[tuple[Row, Row]], int]:
    manifest_entry = entries_of(inputs, "gate1-raw")[0]
    golden_entry = entries_of(inputs, "gate1")[0]
    manifest = store.get(manifest_entry["commit"], manifest_entry["path"])
    store.get(manifest_entry["fetch"]["commit"], manifest_entry["fetch"]["path"])
    published = load_jsonl(store.get(golden_entry["commit"], golden_entry["path"]), "gate1 runs")
    golden = {r["setup"]: r for r in published}
    commit = manifest_entry["commit"]
    problems: list[str] = []
    if sorted(golden) != sorted(GATE1_TOTALS):
        problems.append("runs.jsonl does not list the four setups")
    if folder is None:
        rows = []
        for setup in sorted(golden):
            r = golden[setup]
            if r["run_totals"] != GATE1_TOTALS.get(setup):
                problems.append(f"{setup}: run totals differ from the published ones")
            rows.append(offline_rows("gate1", setup, commit, r["n"], r["run_totals"], None))
        checks.record(
            "gate1",
            {"mode": "offline", "setups": len(rows)},
            {"mode": "offline", "setups": 4},
            problems,
        )
        return [], rows, 0
    files = external_files(manifest_entry, manifest, folder)
    units: list[Unit] = []
    for name, data in files:
        if not name.endswith(".json") or name[:-5] not in GATE1_GRID:
            raise Stop(f"gate1: manifest name {name}")
        setup = name[:-5]
        try:
            records = json.loads(utf8(data, f"gate1 {name}"), parse_float=Decimal)
        except ValueError as error:
            raise Stop(f"gate1 {name}: not JSON ({error})") from None
        if not isinstance(records, list) or not all(isinstance(r, dict) for r in records):
            raise Stop(f"gate1 {name}: not a list of records")
        cells: dict[tuple[int, int], bool] = {}
        for r in records:
            task, trial = r.get("task_id"), r.get("trial")
            if type(task) is not int or type(trial) is not int:
                raise Stop(f"gate1 {name}: a task_id or trial is not an integer")
            if (task, trial) in cells:
                raise Stop(f"gate1 {name}: ({task}, {trial}) appears twice")
            reward = r.get("reward")
            cells[(task, trial)] = is_number(reward) and reward == 1
        tasks = sorted({t for t, _ in cells})
        trials = sorted({k for _, k in cells})
        if (len(tasks), len(trials)) != GATE1_GRID[setup] or len(cells) != len(tasks) * len(trials):
            raise Stop(f"gate1 {name}: the grid is not {GATE1_GRID[setup]} and complete")
        runs = ["".join("P" if cells[(t, k)] else "F" for t in tasks) for k in trials]
        names = [f"trial-{k}" for k in trials]
        units.append(disjoint_unit("gate1", setup, commit, setup, tasks, names, runs))
        totals = [run.count("P") for run in runs]
        if totals != GATE1_TOTALS[setup] or golden.get(setup, {}).get("run_totals") != totals:
            problems.append(f"{setup}: run totals differ from runs.jsonl")
        if golden.get(setup, {}).get("n") != len(tasks):
            problems.append(f"{setup}: n differs from runs.jsonl")
    checks.record(
        "gate1",
        {"mode": "raw", "setups": len(units)},
        {"mode": "raw", "setups": 4},
        problems,
    )
    return units, [], len(files)


def parsed_or_none(text: str) -> Any:
    try:
        return json.loads(text)
    except (ValueError, RecursionError):
        return None


def gate2_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value <= MILLION


def gate2_run(rows_data: bytes, meta_data: bytes, model: str, ids: list[str]) -> str | None:
    """The complete-run rule of Gate-2's read_run: outcomes in the order of `ids`, or None."""
    meta = parsed_or_none(meta_data.decode("utf-8", errors="replace"))
    rows_text = rows_data.decode("utf-8", errors="replace")
    rows = [parsed_or_none(line) for line in rows_text.splitlines() if line.strip()]
    if (
        not isinstance(meta, dict)
        or not gate2_number(meta.get("cost_usd"))
        or not gate2_number(meta.get("seconds"))
        or any(not isinstance(r, dict) or not isinstance(r.get("task_id"), str) for r in rows)
    ):
        return None
    if meta.get("inspect_status") != "success":
        return None
    if meta.get("returned_models") != [model.split("/", 1)[1]]:
        return None
    seen: dict[str, list[Any]] = {}
    for r in rows:
        seen.setdefault(r["task_id"], []).append(r.get("outcome"))
    known = set(ids)
    if any(task not in known for task in seen):
        return None
    out = []
    for task in ids:
        got = seen.get(task, [])
        out.append("P" if got == ["pass"] else "F" if got == ["fail"] else "V")
    if 50 * out.count("V") > len(ids):
        return None
    return "".join(out)


def read_gate2(store: Store, inputs: dict[str, Any], checks: Checks) -> list[Unit]:
    entries = entries_of(inputs, "gate2")
    commit = one_commit(entries, "gate2")
    root = "plan/exec/v2/study/gate-2"

    def blob(name: str) -> bytes:
        return store.get(commit, f"{root}/{name}")

    config = load_json(blob("configs.json"), "gate2 configs")
    configs = config["configs"]
    if len(configs) != 15 or len({c["id"] for c in configs}) != 15:
        raise Stop("gate2: configs.json does not list 15 configurations")
    suites = {
        "agent": utf8(blob("agent_suite_ids.txt"), "agent suite").splitlines(),
        "tool": utf8(blob("tool_suite_ids.txt"), "tool suite").splitlines(),
    }
    for kind, size in (("agent", 96), ("tool", 500)):
        if len(suites[kind]) != size or len(set(suites[kind])) != size:
            raise Stop(f"gate2: the {kind} suite list does not hold {size} distinct ids")
    state = load_json(blob("data/state.json"), "gate2 state")
    done = state["done"]
    golden_rounds = {r["cell"]: r for r in load_jsonl(blob("out/a/rounds.jsonl"), "rounds")}
    golden_runs = {r["config"]: r for r in load_jsonl(blob("out/a/runs.jsonl"), "runs")}
    golden_drift = {
        r["cell"]: r["s2"]
        for r in load_jsonl(blob("out/a/drift.jsonl"), "drift")
        if r.get("test") == "D2"
    }
    members = {cell: [c for c in configs if c["id"].startswith(cell + "-")] for cell in GATE2_CELLS}
    if sum(len(v) for v in members.values()) != 15:
        raise Stop("gate2: a configuration belongs to no cell")
    units: list[Unit] = []
    problems: list[str] = []
    complete_counts: dict[str, int] = {}
    drift: dict[str, str] = {}
    run_count = 0
    for cell in GATE2_CELLS:
        ids = sorted(suites["agent" if cell.endswith("agent") else "tool"])
        labels: list[str] = []
        runs: dict[str, list[str]] = {c["id"]: [] for c in members[cell]}
        for label in GATE2_LABELS:
            if label not in done:
                continue
            got: dict[str, str] = {}
            for c in members[cell]:
                rows = blob(f"data/{label}/{c['id']}.jsonl")
                meta = blob(f"data/{label}/{c['id']}.meta.json")
                run = gate2_run(rows, meta, c["model"], ids)
                if run is not None:
                    got[c["id"]] = run
            if len(got) == len(members[cell]):
                labels.append(label)
                for key, run in got.items():
                    runs[key].append(run)
        complete_counts[cell] = len(labels)
        if golden_rounds.get(cell, {}).get("complete") != labels:
            problems.append(f"{cell}: complete rounds differ from rounds.jsonl")
        for c in members[cell]:
            run_count += len(runs[c["id"]])
            published = golden_runs.get(c["id"], {})
            if published.get("passes") != [r.count("P") for r in runs[c["id"]]] or published.get(
                "void"
            ) != [r.count("V") for r in runs[c["id"]]]:
                problems.append(f"{c['id']}: passes or void differ from runs.jsonl")
        first, second = runs[f"{cell}-base-1"], runs[f"{cell}-base-2"]
        pairs = [
            (f"{label}/base-1", f"{label}/base-2", a, b)
            for label, a, b in zip(labels, first, second, strict=True)
        ]
        units.append(paired_unit("gate2-within", cell, commit, f"{cell}-base", ids, pairs))
        steps = [Fraction(counted(a, b)[4] - counted(a, b)[3]) for _, _, a, b in pairs]
        drift[cell] = frac(sample_variance(steps))
        if golden_drift.get(cell) != drift[cell]:
            problems.append(f"{cell}: D2 variance differs from drift.jsonl")
        for c in members[cell]:
            series = runs[c["id"]]
            spans = sum(
                int(labels[i + 1][6:]) != int(labels[i][6:]) + 1
                for i in range(0, len(labels) - 1, 2)
            )
            units.append(
                disjoint_unit("gate2-between", c["id"], commit, c["id"], ids, labels, series, spans)
            )
    checks.record(
        "gate2-rounds",
        complete_counts,
        {"an-agent": 32, "an-tool": 32, "oa-agent": 32, "oa-tool": 32},
        [p for p in problems if "complete rounds" in p],
    )
    checks.record(
        "gate2-passes",
        {"configs": len(configs), "runs": run_count},
        {"configs": 15, "runs": 480},
        [p for p in problems if "passes or void" in p],
    )
    checks.record("gate2-drift", drift, GATE2_DRIFT, [p for p in problems if "D2" in p])
    return units


# --- main --------------------------------------------------------------------------------------


def pairs_file(units: list[Unit]) -> bytes:
    lines: list[str] = []
    for unit in sorted(units, key=lambda u: u.uid):
        lines.append(dump({"id": unit.uid, "tasks": unit.tasks}))
        for number, (first, second, a, b) in enumerate(unit.pairs, 1):
            row = {"id": unit.uid, "pair": number, "first": first, "second": second, "a": a, "b": b}
            lines.append(dump(row))
    return "".join(line + "\n" for line in lines).encode("utf-8")


def count(options: argparse.Namespace) -> tuple[dict[str, bytes], list[str]]:
    inputs = json.loads(Path(options.inputs).read_text(encoding="utf-8"))
    if inputs.get("schema") != "same-1-inputs/1":
        raise Stop("inputs.json schema is not same-1-inputs/1")
    store = Store(Path(options.repo), inputs)
    checks = Checks()
    commit0 = entries_of(inputs, "same0-golden")[0]
    same0 = load_json(store.get(commit0["commit"], commit0["path"]), "same-0 counts")
    short = entries_of(inputs, "shortcut0-golden")[0]
    shortcut = load_json(store.get(short["commit"], short["path"]), "shortcut-0 output")

    size0, size0_hash = read_size0(store, inputs, checks)
    size0_same0(size0, same0, checks)
    board0, board0_hash = read_board0(store, inputs, same0, checks)
    checks.record("zip-hashes", {"board0": board0_hash, "size0": size0_hash}, ZIP_HASHES, [])
    reply0 = read_reply0(store, inputs, checks)
    campaigns = read_campaigns(store, inputs, checks)
    local = size0 + board0 + reply0 + campaigns
    by_id = {u.uid: u for u in local}
    shortcut_windows(by_id, shortcut, checks)
    gate0_folder = Path(options.gate0_data) if options.gate0_data else None
    gate1_folder = Path(options.gate1_data) if options.gate1_data else None
    gate0, gate0_offline, gate0_files = read_gate0(store, inputs, gate0_folder, checks)
    gate1, gate1_offline, gate1_files = read_gate1(store, inputs, gate1_folder, checks)
    gate2 = read_gate2(store, inputs, checks)

    unread = set(store.wanted) - store.used
    checks.record(
        "inputs",
        {
            "external_files": {"gate0-raw": gate0_files, "gate1-raw": gate1_files},
            "kinds": dict(sorted(store.kinds.items())),
        },
        {
            "external_files": {
                "gate0-raw": 120 if gate0_folder else 0,
                "gate1-raw": 4 if gate1_folder else 0,
            },
            "kinds": {"external-manifest": 2, "git-blob": 1499, "zip-in-git": 2},
        },
        [f"{len(unread)} inputs.json entries were not read"] if unread else [],
    )

    rows: list[tuple[Row, Row]] = [
        raw_rows("unit", u.label, [u]) for u in local + gate0 + gate1 + gate2
    ]
    rows += gate0_offline + gate1_offline
    pooled: dict[tuple[str, str], list[Unit]] = {}
    for unit in size0:
        if unit.setup in POOLED_SIZE0:
            pooled.setdefault(("size0", unit.setup), []).append(unit)
    for unit in board0:
        pooled.setdefault(("board0", unit.setup), []).append(unit)
    for unit in campaigns:
        if unit.setup == "Q4-NULL":
            pooled.setdefault(("live2", "Q4-NULL"), []).append(unit)
    expected_sizes = {("live2", "Q4-NULL"): 12}
    for (dataset, label), members in sorted(pooled.items()):
        if len(members) != expected_sizes.get((dataset, label), 2):
            raise Stop(f"{dataset}/pooled/{label}: {len(members)} units")
        rows.append(raw_rows("pooled", label, members))
    rows.sort(key=lambda pair: pair[0]["id"])
    ids = [r["id"] for r, _ in rows]
    if len(set(ids)) != len(ids):
        raise Stop("two rows have one id")

    data = pairs_file(local + gate2)
    packed = gzip.compress(data, compresslevel=9, mtime=0)
    problems = [] if gzip.decompress(packed) == data else ["the pairs file does not round-trip"]
    lines = data.count(b"\n")
    pairs_value = {"lines": lines, "sha256": digest(data)}
    checks.record("pairs-file", pairs_value, pairs_value, problems)

    outputs = {
        "setups.jsonl": "".join(dump(r) + "\n" for r, _ in rows).encode("utf-8"),
        "gaps.jsonl": "".join(dump(g) + "\n" for _, g in rows).encode("utf-8"),
        "checks.jsonl": "".join(
            dump({"check": name, "value": checks.values[name]}) + "\n"
            for name in sorted(checks.values)
        ).encode("utf-8"),
        "pairs": packed,
    }
    if len(checks.values) != 18:
        checks.failures.append(f"{len(checks.values)} checks ran, expected 18")
    return outputs, checks.failures


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Same-1 second count")
    parser.add_argument("--repo", required=True)
    parser.add_argument("--inputs", required=True)
    parser.add_argument("--gate0-data")
    parser.add_argument("--gate1-data")
    parser.add_argument("--out", required=True)
    parser.add_argument("--pairs", required=True)
    options = parser.parse_args(argv)
    try:
        outputs, failures = count(options)
    except Stop as error:
        print(f"stopped: {error}", file=sys.stderr)
        return 2
    if failures:
        for failure in failures:
            print(f"check failed: {failure}", file=sys.stderr)
        print("no output written", file=sys.stderr)
        return 1
    out = Path(options.out)
    out.mkdir(parents=True, exist_ok=True)
    for name in ("setups.jsonl", "gaps.jsonl", "checks.jsonl"):
        (out / name).write_bytes(outputs[name])
    pairs = Path(options.pairs)
    pairs.parent.mkdir(parents=True, exist_ok=True)
    pairs.write_bytes(outputs["pairs"])
    print("all 18 checks passed; wrote setups.jsonl, gaps.jsonl, checks.jsonl and the pairs file")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
