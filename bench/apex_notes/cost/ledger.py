"""Capped-bank ledger (S10') on streams resampled from the repo agent's panel. Exploratory."""

import json
from collections.abc import Sequence
from importlib import import_module
from pathlib import Path

Sample = tuple[str, int, int, int | None, int]

# The numerical dependency belongs to the isolated research environment.
np = import_module("numpy")
with Path(__file__).with_name("panel_5000.json").open(encoding="utf-8") as f:
    d = json.load(f)
rng = np.random.default_rng(20261217)


def pool(keys: Sequence[str]) -> list[Sample]:
    out: list[Sample] = []
    for k in keys:
        x = d[k]["apex"]
        t = d[k]["target"]
        for v, h in x["verdict_hist"].items():
            for L, c in enumerate(h):
                if c:
                    out.append((k, int(v), L, t, c))
    return out


def run(keys: Sequence[str], C: int, K: int = 200000, start: int = 0) -> dict[str, float]:
    p = pool(keys)
    w = np.array([r[4] for r in p], float)
    w /= w.sum()
    idx = rng.choice(len(p), size=K, p=w)
    credit = start
    cost = 0
    ok = 0
    base_ok = 0
    base_cost = 0
    alt = 0
    cut = 0
    for i in idx:
        _, v, L, t, _ = p[i]
        cap = 19 + credit
        cap -= (cap + 1) % 2  # launches are odd
        cap = min(cap, 41)
        n = min(L, cap)
        hit = cap >= L
        if not hit:
            cut += 1
        if t is not None:
            alt += 1
            ok += hit and v == t
            base_ok += v == t
        cost += n
        base_cost += L
        credit = min(C, credit + 20 - n)
    return dict(
        mean=round(cost / K, 3),
        base_mean=round(base_cost / K, 3),
        correct=round(100 * ok / max(alt, 1), 2),
        base_correct=round(100 * base_ok / max(alt, 1), 2),
        truncated=round(100 * cut / K, 2),
    )


keys = list(d)
near = [
    k
    for k in keys
    if k.startswith("loss_curve/")
    and k.split("/")[1] in "AB"
    and k.split("/")[-1] in ("2", "3", "5")
]
conc = [k for k in keys if k.startswith("concentrated/")]
worst = ["concentrated/A/200/2/6/lose6"]
for name, ks in (
    ("24 near-margin laws", near),
    ("all 65 laws", keys),
    ("concentrated cells", conc),
    ("worst single law", worst),
):
    for C in (0, 22, 60, 200):
        print(name, f"C={C}", run(ks, C))
