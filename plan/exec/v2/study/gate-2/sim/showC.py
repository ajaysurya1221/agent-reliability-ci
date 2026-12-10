import json, sys, collections

recs = [json.loads(l) for l in open(sys.argv[1])]
R = len(recs)
print(
    "studies",
    R,
    "sigma",
    recs[0]["sigma"],
    "refs",
    recs[0]["refs"],
    "fc",
    recs[0]["fc"],
    "last sec",
    recs[-1]["sec"],
)
names = list(recs[0]["cmp"])


def lev(v, x):
    return v["p"] is not None and v["p"] <= x


tot = collections.Counter()
print("comparison: P(p<=.01) P(p<=.05) P(p<=.10) | share with e=0 | median e | e 90th pct")
allc = 0
a01 = a05 = a10 = 0
nd01 = nd05 = nd10 = nd = 0
for nm in names:
    vs = [r["cmp"][nm] for r in recs]
    es = sorted(v["e"] for v in vs)
    c01 = sum(lev(v, 0.01) for v in vs)
    c05 = sum(lev(v, 0.05) for v in vs)
    c10 = sum(lev(v, 0.10) for v in vs)
    z = sum(v["e"] == 0 for v in vs)
    a01 += c01
    a05 += c05
    a10 += c10
    allc += R
    nd += R - z
    nd01 += c01
    nd05 += c05
    nd10 += c10
    print(
        f"  {nm:22s} {c01 / R:.3f} {c05 / R:.3f} {c10 / R:.3f} | {z / R:.2f} | {es[R // 2]:.3f} | {es[int(R * 0.9)]:.3f}"
    )
print(
    f"all comparisons: {a01 / allc:.4f} {a05 / allc:.4f} {a10 / allc:.4f}; among those with e>0 ({nd}): {nd01 / nd:.4f} {nd05 / nd:.4f} {nd10 / nd:.4f}"
)
k = [sum(lev(v, 0.01) for v in r["cmp"].values()) for r in recs]
print("number of comparisons with p<=.01 per study:", sorted(collections.Counter(k).items()))
print(
    "P(U1 not met: two or more) =",
    sum(x >= 2 for x in k) / R,
    " P(one or more) =",
    sum(x >= 1 for x in k) / R,
    " mean count =",
    sum(k) / R,
)
# which pairs co-occur
co = collections.Counter()
for r in recs:
    hit = [nm for nm, v in r["cmp"].items() if lev(v, 0.01)]
    if len(hit) >= 2:
        co[tuple(hit)] += 1
print("co-occurring sets:", co.most_common(8))
# tiny-error flags: p<=.01 with e<=0.02
tiny = sum(1 for r in recs for v in r["cmp"].values() if lev(v, 0.01) and v["e"] <= 0.02)
print("flags (p<=.01) with error at most 2 percentage points:", tiny, "of", a01)
big = sum(1 for r in recs for v in r["cmp"].values() if not lev(v, 0.01) and v["e"] >= 0.2)
print("comparisons NOT flagged though error >= 20 percentage points:", big, "of", allc)
print("P(three or more with p<=.01) =", sum(x >= 3 for x in k) / R)
k2 = [sum(v["p"] is not None and v["p"] <= 0.005 for v in r["cmp"].values()) for r in recs]
print(
    "with p = 1/200 only: P(two or more) =",
    sum(x >= 2 for x in k2) / R,
    " P(one or more) =",
    sum(x >= 1 for x in k2) / R,
)
for size, keys in (("96", ("an-agent", "oa-agent")), ("500", ("an-tool", "oa-tool"))):
    kk = [sum(lev(v, 0.01) for nm, v in r["cmp"].items() if nm.split("|")[0] in keys) for r in recs]
    print(
        f"  cells of {size} tasks: mean flags per study {sum(kk) / R:.2f}, P(>=1) {sum(x >= 1 for x in kk) / R:.2f}, P(>=2) {sum(x >= 2 for x in kk) / R:.2f}"
    )
