"""Sealed low-disagreement K10 diagnostics. See LOW_K10.md. No product imports."""

from __future__ import annotations

import argparse
import json
from collections.abc import Iterator, Sequence
from functools import cache
from hashlib import sha256
from importlib import import_module
from itertools import product
from pathlib import Path
from typing import Any

from bench import apex_review_resim as bridge
from bench import night_k10
from bench.sparse_arrays import Design
from bench.v21_compare import gate

Row = dict[str, Any]
Grid = dict[str, int]
DOMAIN = "low-disagreement/1/calibration"
PATH = Path(__file__).with_name("low_calibration.json")
PIN = "9cccfd0e775b7fdca8c95f3357f39cb96e3104e1264fd8520c1af05114de402d"
DRAWS = 200_000
BATCH = 2000
NAMES = (
    "uniform_law",
    "contract_law",
    "both_law",
    "uniform_shared",
    "contract_shared",
    "both_shared",
)
ORDER = ("BLOCK", "INCONCLUSIVE", "PASS")


def _digest(x: object) -> str:
    return sha256(json.dumps(x, separators=(",", ":"), sort_keys=True).encode("ascii")).hexdigest()


def _key(d: Design) -> str:
    return f"{d.cell}/{d.tasks}/{d.points}"


def _seed(d: Design) -> str:
    return _digest([DOMAIN, _key(d), "boundary"])


def _design(spec: Row) -> Design | None:
    if spec.get("family") != "loss_curve" or spec.get("population") not in ("D", "B"):
        return None
    n, m = spec["n"], spec["m"]
    if type(n) is not int or n not in (100, 200) or type(m) is not int or m not in (2, 3):
        raise ValueError("unsupported diffuse design")
    return Design(spec["population"], n, m)


def _draw(d: Design, draws: int) -> Iterator[tuple[Any, Any]]:
    """Independent arms. Integer probabilities give exactly m/100 mean loss."""
    np = import_module("numpy")
    rng = np.random.Generator(np.random.PCG64(int(_seed(d), 16)))
    n, m = d.tasks, d.points
    a = np.zeros(n, dtype=np.uint16)
    b = a.copy()
    if d.cell == "D":
        den = 10000
        a[: 4 * n // 5] = 9969
        b[: 4 * n // 5] = 9969 - 125 * m
    else:
        den = 164
        a[: 4 * n // 5] = 164
        b[: 4 * n // 5] = 164 - 2 * m
        a[-n // 25 :] = 82
        b[-n // 25 :] = 82 - m
    if 100 * (int(a.sum()) - int(b.sum())) != n * m * den:
        raise ArithmeticError("wrong boundary")
    for offset in range(0, draws, BATCH):
        shape = (min(draws - offset, BATCH), 10, n)
        old = rng.integers(den, size=shape, dtype=np.uint16) < a
        new = rng.integers(den, size=shape, dtype=np.uint16) < b
        yield old, new


@cache
def _constant_shocks(n: int) -> Any:
    """Use the package's own floating-point pretest for all possible constant arms."""
    bridge.package()
    comparisons = import_module("agentstats.comparisons")
    np = import_module("numpy")
    return np.array(
        [
            comparisons.overdispersion(
                [k / n] * 10, {str(i): (10, 10 if i < k else 0) for i in range(n)}
            )["p_value"]
            < 0.05
            for k in range(n + 1)
        ]
    )


def _parts(d: Design, old: Any, new: Any) -> bridge.Parts:
    np = import_module("numpy")
    if (
        type(old) is not np.ndarray
        or type(new) is not np.ndarray
        or old.ndim != 3
        or old.shape[1] not in (10, 20)
        or old.shape != new.shape
        or len(old) == 0
    ):
        raise ValueError("expected complete binary arms")
    p = bridge.parts(d, old, new)
    # Constant baseline draws are common on D. Their exact pretest result only
    # depends on the count of always-passing cases, irrespective of task order.
    if p.constant.any():
        shock = p.shock.copy()
        for arm in (old, new):
            rows = arm[p.constant, :10]
            same = (rows == rows[:, :1]).all(axis=(1, 2))
            shock[p.constant] |= same & _constant_shocks(d.tasks)[rows[:, 0].sum(axis=1)]
        p = p._replace(shock=shock)
    return p


def _levels(group: dict[str, Grid]) -> dict[str, bridge.Levels]:
    z = bridge.constants()[0]
    levels = {"K10": (z, z)}
    for scope in ("law", "shared"):
        row = group[scope]
        chosen = row["pass_contract"] / 1000
        levels[f"uniform_{scope}"] = row["pass_025"] / 1000, z
        levels[f"contract_{scope}"] = chosen, z
        levels[f"both_{scope}"] = chosen, row["block_contract"] / 1000
    return levels


def _evaluate(
    d: Design,
    old: Any,
    new: Any,
    p: bridge.Parts,
    levels: dict[str, bridge.Levels],
    *,
    audit_all: bool = False,
) -> Row:
    np = import_module("numpy")
    # Both arms can be constant and still trigger the Welch pretest. The
    # shifted distance is never zero. Infinite scores then have the right sign.
    with np.errstate(divide="ignore"):
        up, down = bridge.scores(d, p)
    # Scores already include half a unit in the sixth decimal. Delegate
    # ambiguous endpoints and the rare-data branch to the actual package.
    cache_by_pair: dict[bridge.Levels, Any] = {}
    check = night_k10.score(d, old[:1], new[:1], gate()).verdict[0]
    for name, pair in levels.items():
        if pair in cache_by_pair:
            continue
        a, b = pair
        codes = np.where(up >= a, 1, np.where(down > b, -1, 0)).astype(np.int8)
        ask = p.special | (np.abs(up - a) <= 1e-8) | (np.abs(down - b) <= 1e-8)
        for i in np.flatnonzero(ask):
            codes[i] = bridge.at_levels(old[i, :10], new[i, :10], d.margin, pair).verdict
        if name == "K10":
            if codes[0] != check:
                raise ArithmeticError("raw gate mismatch")
        elif audit_all:
            call = bridge.at_levels(old[-1, :10], new[-1, :10], d.margin, pair)
            if codes[-1] != call.verdict:
                raise ArithmeticError("calibrated gate mismatch")
        cache_by_pair[pair] = codes
    return {k: cache_by_pair[v] for k, v in levels.items()}


@cache
def _locked() -> Row:
    doc = json.loads(PATH.read_bytes())
    if _digest(doc) != PIN:
        raise ValueError("unexpected K10 calibration")
    return doc["cells"]


def score_all(spec: Row, old: Any, new: Any) -> Row:
    """All seven legs on diffuse D/B, using just the first ten runs per arm."""
    d = _design(spec)
    if d is None:
        return {}
    levels = _levels(_locked()[_key(d)]["critical_milli"])
    return _evaluate(d, old, new, _parts(d, old, new), levels)


def raw_only(d: Design, old: Any, new: Any) -> Any:
    """Unmodified raw comparator for the concentrated boundary stress."""
    z = bridge.constants()[0]
    return _evaluate(d, old, new, _parts(d, old, new), {"K10": (z, z)})["K10"]


def score(spec: Row, old: Any, new: Any, raw: Any) -> Row:
    """Diagnostic legs only. Reject any difference from the caller's K10."""
    results = score_all(spec, old, new)
    if not results:
        return {}
    np = import_module("numpy")
    if type(raw) is not np.ndarray or not np.array_equal(raw, results.pop("K10")):
        raise ArithmeticError("K10 comparator mismatch")
    return results


def fit_critical(values: Any, denom: int, *, block: bool) -> int:
    """Least grid value satisfying the empirical tail, respecting strict BLOCK."""
    np = import_module("numpy")
    ordered = np.sort(values)
    count = len(ordered)
    if np.isnan(ordered).any():
        raise ValueError("non-numeric boundary score")
    lo, hi = 1, 6001
    while lo < hi:
        mid = (lo + hi) // 2
        hits = count - int(np.searchsorted(ordered, mid / 1000, side="right" if block else "left"))
        if hits * denom <= count:
            hi = mid
        else:
            lo = mid + 1
    if lo == 6001:
        raise ValueError("critical value outside grid")
    return lo


def _limits(d: Design) -> Grid:
    return dict(
        pass_025=40,
        pass_contract=40 if d.tasks == 100 else 72,
        block_contract=40 if d.tasks == 100 else 50,
    )


def _estimate(d: Design) -> Grid:
    np = import_module("numpy")
    scores = []
    for old, new in _draw(d, DRAWS):
        p = _parts(d, old, new)
        if p.special.any():
            raise ValueError("cannot order special calibration paths")
        scores.append(bridge.scores(d, p))
    up, down = (np.concatenate(arr) for arr in zip(*scores, strict=True))
    return {
        key: fit_critical(
            down if key.startswith("block") else up, denominator, block=key.startswith("block")
        )
        for key, denominator in _limits(d).items()
    }


def _confirm(d: Design, law: Grid, shared: Grid) -> Row:
    """Recount fitting rows at the chosen and immediately preceding grid points."""
    np = import_module("numpy")
    critical = dict(law=law, shared=shared)
    levels = _levels(critical)
    for key, milli in law.items():
        prev = (milli - 1) / 1000
        levels["previous_" + key] = prev, prev
    counts = {k: np.zeros(3, dtype=np.int64) for k in levels}
    digest = sha256()
    for index, (old, new) in enumerate(_draw(d, DRAWS)):
        for arm in old, new:
            digest.update(np.packbits(arm).tobytes())
        p = _parts(d, old, new)
        rows = _evaluate(d, old, new, p, levels, audit_all=index % 10 == 0)
        for name, result in rows.items():
            counts[name] += np.bincount(result + 1, minlength=3)
    for key, label in (
        ("pass_025", "uniform"),
        ("pass_contract", "contract"),
        ("block_contract", "both"),
    ):
        direction = 0 if key.startswith("block") else 2
        allowed = DRAWS // _limits(d)[key]
        if any(counts[label + "_" + scope][direction] > allowed for scope in critical):
            raise ArithmeticError("excess empirical error")
        if counts["previous_" + key][direction] <= allowed:
            raise ArithmeticError("not the minimal critical value")
    return dict(
        seed=_seed(d),
        boundary_sha256=digest.hexdigest(),
        critical_milli=critical,
        counts={k: v.tolist() for k, v in counts.items()},
    )


def calibrate() -> Row:
    cells: Row = {}
    for n, m in product((100, 200), (2, 3)):
        designs = [Design(pop, n, m) for pop in ("D", "B")]
        law = {d: _estimate(d) for d in designs}
        shared = {k: max(g[k] for g in law.values()) for k in _limits(designs[0])}
        for d in designs:
            cells[_key(d)] = _confirm(d, law[d], shared)
    return dict(
        domain=DOMAIN,
        agentstats="0.14.0",
        draws_per_cell=DRAWS,
        batch=BATCH,
        order=list(ORDER),
        cells=cells,
    )


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--calibrate", action="store_true", help="create once, never overwrite")
    args = parser.parse_args(argv)
    if args.calibrate and PATH.exists():
        raise FileExistsError("calibration already exists")
    doc = calibrate()
    if args.calibrate:
        with PATH.open("x", encoding="ascii", newline="\n") as output:
            print(json.dumps(doc, indent=2, sort_keys=True), file=output)
    elif _digest(doc) != PIN or _locked() != doc["cells"]:
        raise ValueError("calibration replay mismatch")
    print(_digest(doc))


if __name__ == "__main__":
    main()
