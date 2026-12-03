import numpy as np
rng = np.random.default_rng(7)
D = 0.1; Q = (0.25, 0.5); BAR = 40.0
base = np.array([1,0,0,1,1,1,1,1,4/6,5/6,1,1])
def run(old, new, rounds=3, sims=20000):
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
for reps in (3, 6, 9):
    rates = base.repeat(reps); idx = np.arange(12*reps)//reps
    print(f"--- {reps} repeats per task = {12*reps} cells per round")
    for name, new in (("no change", rates), ("one steady task broken", np.where(idx == 3, 0.0, rates)),
                      ("two steady tasks broken", np.where((idx == 3) | (idx == 4), 0.0, rates)),
                      ("three steady tasks broken", np.where((idx == 3) | (idx == 4) | (idx == 5), 0.0, rates))):
        o = run(rates, new)
        print(f"  {name:26s} P(PASS) r1 r2 r3 {o[0].round(3)}  P(BLOCK) r1 r2 r3 {o[1].round(3)}")
