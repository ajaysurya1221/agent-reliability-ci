"""U1 when the planning model is exactly true: every round is n iid pairs with fixed rates."""

import sys, random, json, time
from simC import *

CASES = [
    ("oa-tool", 500, 0.0845, 0.036, "500 tasks, like planted-5"),
    ("oa-tool", 500, 0.056, 0.038, "500 tasks, like planted-2"),
    ("oa-agent", 96, 0.106, 0.027, "96 tasks, like a 7-point loss"),
    ("an-agent", 96, 0.054, 0.040, "96 tasks, like a 1-point loss"),
    ("an-agent", 96, 0.043, 0.043, "96 tasks, same"),
]
R = int(sys.argv[1])
budget = float(sys.argv[2])
rng = random.Random(4242)
t0 = time.time()
res = {c[4]: [] for c in CASES}
i = 0
while i < R and time.time() - t0 < budget:
    for cell, n, l, g, label in CASES:
        dr = sampler(rng, n, l, g)
        st = [dr() for _ in range(M)]
        v = check(rng, cell, n, st, 199, 1000, stop=20)
        res[label].append((v["p"], v["e"]))
    i += 1
for label, vs in res.items():
    k = len(vs)
    f = lambda x: sum(p is not None and p <= x for p, e in vs) / k
    es = sorted(e for p, e in vs)
    print(
        f"{label:32s} studies {k}  P(p<=.01) {f(0.01):.3f}  P(p<=.05) {f(0.05):.3f}  P(p<=.10) {f(0.10):.3f}  median e {es[k // 2]:.3f}  90th pct e {es[int(k * 0.9)]:.3f}"
    )
print("seconds", round(time.time() - t0))
