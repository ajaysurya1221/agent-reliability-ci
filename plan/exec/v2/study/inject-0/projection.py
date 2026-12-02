from fractions import Fraction as F
from math import comb
N, R, d, bar = 108, 4, F(1,10), 40
Q = (F(1,4), F(1,2))
def pw(s, n): return sum((1-q)**s * (1+q*d/(1-d))**(n-s) for q in Q)/len(Q)
def bw(s, n): return sum((1+q*(1-d)/(1+d))**s * (1-q*d/(1+d))**(n-s) for q in Q)/len(Q)
cut = []
for r in range(1, R+1):
    n = N*r
    p_max = max(s for s in range(n+1) if pw(s, n) >= bar)
    b_min = min(s for s in range(n+1) if bw(s, n) >= bar)
    cut.append((p_max, b_min))
print("cutoffs", cut)
def proj(p):
    pmf = [comb(N, k) * p**k * (1-p)**(N-k) for k in range(N+1)]
    state = {0: 1.0}; out = {"PASS": [0]*R, "BLOCK": [0]*R}
    for r in range(R):
        new = {}
        for s, w in state.items():
            for k, pk in enumerate(pmf):
                if pk*w < 1e-18: continue
                new[s+k] = new.get(s+k, 0) + w*pk
        state = {}
        for s, w in new.items():
            if s <= cut[r][0]: out["PASS"][r] += w
            elif s >= cut[r][1]: out["BLOCK"][r] += w
            else: state[s] = w
    return sum(out["PASS"]), sum(out["BLOCK"]), sum(state.values()), out
for p in (0.0, 0.02, 0.05, 0.08, 0.10, 0.12, 0.15, 0.20, 0.30, 0.50):
    a, b, c, o = proj(p)
    print(f"{p:.2f} PASS {a:.4f} BLOCK {b:.4f} INC {c:.4f}  pass by round {[round(x,3) for x in o['PASS']]} block by round {[round(x,3) for x in o['BLOCK']]}")
