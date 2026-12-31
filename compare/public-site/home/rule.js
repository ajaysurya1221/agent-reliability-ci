// ARCI's default rule (docs/STATISTICS_SUITE.md) in whole numbers. rounds: [[d, ...], ...] with d = new pass - old pass.
// limit: allowed drop in points of 100. Looks only at the end of a round. Needs 40 times the starting stake.
const Rule = (() => {
  const add = (state, d, m) => {
    for (const a of [1, 2]) {
      // the two stakes, 1/4 and 2/4
      state.ship[a - 1] *= BigInt(4 * (100 - m) + a * (100 * d + m));
      state.stop[a - 1] *= BigInt(4 * (100 + m) - a * (100 * d + m));
    }
    state.shipDen *= BigInt(4 * (100 - m));
    state.stopDen *= BigInt(4 * (100 + m));
    state.n++;
  };
  const start = () => ({ship: [1n, 1n], stop: [1n, 1n], shipDen: 1n, stopDen: 1n, n: 0});
  const reached = (parts, den) => parts[0] + parts[1] >= 80n * den; // mean of the two >= 2 / alpha = 40
  function decide(rounds, m) {
    const s = start();
    for (let r = 0; r < rounds.length; r++) {
      for (const d of rounds[r]) add(s, d, m);
      const ship = reached(s.ship, s.shipDen),
        stop = reached(s.stop, s.stopDen);
      if (ship && stop) throw Error("impossible: both crossed");
      if (ship || stop) return {answer: ship ? "ship" : "stop", round: r + 1};
    }
    return {answer: "unclear", round: rounds.length};
  }
  // For drawing only: +1 is enough for ship, -1 enough for stop, on a log scale.
  function trail(ds, m) {
    const u = m / 100,
      lp = [0, 0],
      lb = [0, 0],
      out = [0],
      share = (l) => Math.log((Math.exp(l[0]) + Math.exp(l[1])) / 2) / Math.log(40);
    for (const d of ds) {
      [0.25, 0.5].forEach((q, i) => {
        lp[i] += Math.log(1 + (q / (1 - u)) * (d + u));
        lb[i] += Math.log(1 - (q / (1 + u)) * (d + u));
      });
      const p = share(lp),
        b = share(lb);
      out.push(p > 0 ? p : b > 0 ? -b : 0);
    }
    return out;
  }
  // Evidence after n checks of which `lost` passed only with the old version. Same scale as trail().
  function after(n, lost, m) {
    const u = m / 100,
      sum = (f) => {
        const a = f(0.25),
          b = f(0.5),
          top = Math.max(a, b);
        return (top + Math.log((Math.exp(a - top) + Math.exp(b - top)) / 2)) / Math.log(40);
      };
    const p = sum((q) => lost * Math.log(1 + (q / (1 - u)) * (u - 1)) + (n - lost) * Math.log(1 + (q / (1 - u)) * u)),
      b = sum((q) => lost * Math.log(1 - (q / (1 + u)) * (u - 1)) + (n - lost) * Math.log(1 - (q / (1 + u)) * u));
    return p > 0 ? p : b > 0 ? -b : 0;
  }
  // If the new version loses exactly `drop` in 100 every round, where does a test of n tasks and up to `cap` rounds end?
  function forecast(n, m, cap, drop) {
    const path = [0];
    for (let k = 1; k <= cap; k++) {
      const e = after(n * k, Math.round((n * k * drop) / 100), m);
      path.push(e);
      if (Math.abs(e) >= 1) return {answer: e > 0 ? "ship" : "stop", round: k, path};
    }
    return {answer: "unclear", round: cap, path};
  }
  // Evidence from counts: `lost` passed only with the old version, `won` only with the new one.
  function weigh(n, lost, won, m) {
    const u = m / 100,
      sum = (f) => {
        const a = f(0.25),
          b = f(0.5),
          top = Math.max(a, b);
        return (top + Math.log((Math.exp(a - top) + Math.exp(b - top)) / 2)) / Math.log(40);
      },
      ln = Math.log;
    const p = sum(
        (q) => lost * ln(1 + (q / (1 - u)) * (u - 1)) + won * ln(1 + (q / (1 - u)) * (u + 1)) + (n - lost - won) * ln(1 + (q / (1 - u)) * u),
      ),
      b = sum((q) => lost * ln(1 - (q / (1 + u)) * (u - 1)) + won * ln(1 - (q / (1 + u)) * (u + 1)) + (n - lost - won) * ln(1 - (q / (1 + u)) * u));
    return p > 0 ? p : b > 0 ? -b : 0;
  }
  // Play `games` tests with chance results: the old version passes a task with chance p, the new one with chance q. Seeded, so the page always shows the same ones.
  function simulate(n, m, cap, p, q, games = 600) {
    let s = 20261224;
    const rnd = () => {
        s ^= s << 13;
        s ^= s >>> 17;
        s ^= s << 5;
        return (s >>> 0) / 4294967296;
      },
      down = p * (1 - q),
      up = (1 - p) * q;
    const some = (k, c) => {
      if (c <= 0) return 0;
      if (c >= 1) return k;
      let x = 0,
        i = Math.floor(Math.log(1 - rnd()) / Math.log(1 - c));
      while (i < k) {
        x++;
        i += 1 + Math.floor(Math.log(1 - rnd()) / Math.log(1 - c));
      }
      return x;
    };
    const out = {ship: 0, stop: 0, unclear: 0, rounds: 0, paths: []};
    for (let g = 0; g < games; g++) {
      let lost = 0,
        won = 0,
        e = 0,
        k = 0,
        a = "unclear";
      const path = [0];
      while (k < cap) {
        k++;
        const l = some(n, down);
        lost += l;
        won += some(n - l, up / (1 - down || 1));
        e = weigh(n * k, lost, won, m);
        path.push(e);
        if (Math.abs(e) >= 1) {
          a = e > 0 ? "ship" : "stop";
          break;
        }
      }
      out[a]++;
      out.rounds += k;
      if (out[a] <= 12) out.paths.push({answer: a, round: k, path}); // the first dozen of each answer
    }
    out.rounds /= games;
    return out;
  }
  // The fewest rounds after which two identical versions get a ship, within ARCI's 100,000 pairs.
  const smallest = (n, m) => {
    for (let k = 1; k * n <= 100000; k++) if (weigh(n * k, 0, 0, m) >= 1) return k;
    return 0;
  };
  return {decide, trail, forecast, weigh, simulate, smallest};
})();
