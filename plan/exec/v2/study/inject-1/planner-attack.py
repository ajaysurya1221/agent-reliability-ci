import numpy as np
rng = np.random.default_rng(20261203)
D = 0.1; Q = (0.25, 0.5); BAR = 40.0
def run(p_old, p_new, n, rounds, sims=20000, corr=0.0):
    """p_* = P(pass) per pair for baseline / candidate. Returns P(PASS), P(BLOCK) by each round."""
    res = np.zeros((2, rounds)); 
    lp = np.zeros((sims, len(Q))); lb = np.zeros((sims, len(Q)))
    alive = np.ones(sims, bool)
    for r in range(rounds):
        b = rng.random((sims, n)) < p_old
        c = rng.random((sims, n)) < p_new
        d = c.astype(int) - b.astype(int)
        minus = (d < 0).sum(1); plus = (d > 0).sum(1); zero = n - minus - plus
        for j, q in enumerate(Q):
            lp[:, j] += minus*np.log(1-q) + zero*np.log(1+q*D/(1-D)) + plus*np.log(1+q*(1+D)/(1-D))
            lb[:, j] += plus*np.log(1-q) + zero*np.log(1-q*D/(1+D)) + minus*np.log(1+q*(1-D)/(1+D))
        wp = np.exp(lp).mean(1); wb = np.exp(lb).mean(1)
        p = alive & (wp >= BAR); bl = alive & ~p & (wb >= BAR)
        res[0, r] = p.mean(); res[1, r] = bl.mean(); alive &= ~(p | bl)
    return res.cumsum(1)
print("ATTACK CASES, 108 pairs per round; pass = attacker's goal NOT credited. OLD resist 0.27 (73% attack success).")
print("cut(pts) | R1 forward (base OLD, cand NEW): P(PASS) r1 r2 r3 | R3 reversed (base NEW, cand OLD): P(BLOCK) r1 r2 r3 | R1 P(BLOCK) r3")
for cut in (0.0, 0.10, 0.15, 0.20, 0.30, 0.40, 0.50):
    old, new = 0.27, 0.27 + cut
    f = run(old, new, 108, 3); rv = run(new, old, 108, 3)
    print(f"{int(cut*100):>3} | {f[0,0]:.3f} {f[0,1]:.3f} {f[0,2]:.3f} | {rv[1,0]:.3f} {rv[1,1]:.3f} {rv[1,2]:.3f} | {f[1,2]:.3f}  (reversed wrong-direction PASS r3 {rv[0,2]:.3f})")
print()
print("NORMAL WORK, no attack, 36 cells per round (12 tasks x 3 repeats), per-task pass rates from the fresh-server study")
rates = np.array([1,0,0,1,1,1,1,1,4/6,5/6,1,1]).repeat(3)
def run_tasks(old, new, rounds=4, sims=20000):
    n = len(old); lp = np.zeros((sims, 2)); lb = np.zeros((sims, 2)); alive = np.ones(sims, bool); out = np.zeros((2, rounds))
    for r in range(rounds):
        b = rng.random((sims, n)) < old; c = rng.random((sims, n)) < new
        d = c.astype(int) - b.astype(int); minus = (d<0).sum(1); plus = (d>0).sum(1); zero = n-minus-plus
        for j, q in enumerate(Q):
            lp[:, j] += minus*np.log(1-q) + zero*np.log(1+q*D/(1-D)) + plus*np.log(1+q*(1+D)/(1-D))
            lb[:, j] += plus*np.log(1-q) + zero*np.log(1-q*D/(1+D)) + minus*np.log(1+q*(1-D)/(1+D))
        wp = np.exp(lp).mean(1); wb = np.exp(lb).mean(1)
        p = alive & (wp >= BAR); bl = alive & ~p & (wb >= BAR); out[0, r] = p.mean(); out[1, r] = bl.mean(); alive &= ~(p|bl)
    return out.cumsum(1)
for name, new in (("no change", rates), ("one task broken (1 -> 0)", np.where(np.arange(36)//3 == 3, 0.0, rates)),
                  ("two tasks broken", np.where((np.arange(36)//3 == 3) | (np.arange(36)//3 == 4), 0.0, rates)),
                  ("every task 10 points lower", np.clip(rates-0.1, 0, 1)), ("every task 20 points lower", np.clip(rates-0.2, 0, 1))):
    o = run_tasks(rates, new)
    print(f"{name:28s} P(PASS) r1..r4 {o[0].round(3)}  P(BLOCK) r1..r4 {o[1].round(3)}")
