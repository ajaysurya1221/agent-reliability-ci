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
  // The mean of the two is at least 2 / alpha = 40.
  const reached = (parts, den) => parts[0] + parts[1] >= 80n * den;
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
  // If the new version loses exactly `drop` in 100 every round, where does a test of n tasks and up to `cap` rounds end?
  function forecast(n, m, cap, drop) {
    const path = [0];
    for (let k = 1; k <= cap; k++) {
      const e = weigh(n * k, Math.round((n * k * drop) / 100), 0, m);
      path.push(e);
      if (Math.abs(e) >= 1) return {answer: e > 0 ? "ship" : "stop", round: k, path};
    }
    return {answer: "unclear", round: cap, path};
  }
  // For each stake and answer, what one check adds to the evidence: lost, won, the same. Logs are slow, so they are kept.
  const parts = {};
  const steps = (m) =>
    (parts[m] ??= [100 - m, -100 - m].map((side) =>
      [0.25, 0.5].map((q) => [m - 100, m + 100, m].map((d) => Math.log(1 + ((100 * q) / side) * (d / 100)))),
    ));
  // Evidence from counts: `lost` passed only with the old version, `won` only with the new one. Same scale as trail().
  function weigh(n, lost, won, m) {
    const [p, b] = steps(m).map((side) => {
      const [x, y] = side.map(([l, w, t]) => lost * l + won * w + (n - lost - won) * t),
        top = Math.max(x, y);
      return (top + Math.log((Math.exp(x - top) + Math.exp(y - top)) / 2)) / Math.log(40);
    });
    return p > 0 ? p : b > 0 ? -b : 0;
  }
  // Enough tests for a steady number, and fast with many rounds too.
  const games = (cap) => Math.min(5000, Math.max(600, 100 * Math.round(1000 / cap)));
  // Play games(cap) tests with chance results: the old version passes a task with chance p, the new one with chance q.
  // Seeded, so the page always shows the same ones. What was played is kept.
  const played = {};
  const simulate = (...test) => (played[test] ??= play(...test));
  function play(n, m, cap, p, q) {
    let s = 20261224;
    const rnd = () => {
        s ^= s << 13;
        s ^= s >>> 17;
        s ^= s << 5;
        return (s >>> 0) / 4294967296;
      },
      down = p * (1 - q),
      up = (1 - p) * q;
    // How many of k tasks change, each with chance c? tables[k][x] is the chance of x or fewer.
    const table = (k, c) => {
      const out = [],
        odds = Math.log(c / (1 - c));
      if (c <= 0 || c >= 1) return Array(c > 0 ? k + 1 : 1).fill(0);
      for (let x = 0, term = k * Math.log(1 - c), sum = 0; x <= k; x++) {
        out.push((sum += Math.exp(term)));
        term += Math.log((k - x) / (x + 1)) + odds;
      }
      return out;
    };
    const pick = (sums) => {
      const u = rnd();
      let low = 0,
        high = sums.length - 1;
      while (low < high) {
        const mid = (low + high) >> 1;
        if (sums[mid] > u) high = mid;
        else low = mid + 1;
      }
      return low;
    };
    const first = table(n, down),
      second = [];
    const out = {ship: 0, stop: 0, unclear: 0, rounds: 0, paths: []};
    const all = games(cap);
    // weigh() is slow. The mean of the two stakes reaches 40 only if one of them does, so most rounds need no weighing.
    const stakes = steps(m).flat(),
      bar = Math.log(40),
      counts = [];
    for (let g = 0; g < all; g++) {
      let lost = 0,
        won = 0,
        k = 0,
        a = "unclear";
      while (k < cap) {
        const l = pick(first);
        lost += l;
        won += pick((second[l] ??= table(n - l, up / (1 - down || 1))));
        counts[k++] = [lost, won];
        const same = n * k - lost - won;
        if (stakes.every(([x, y, z]) => lost * x + won * y + same * z < bar)) continue;
        const e = weigh(n * k, lost, won, m);
        if (Math.abs(e) >= 1) {
          a = e > 0 ? "ship" : "stop";
          break;
        }
      }
      out[a]++;
      out.rounds += k;
      // the first dozen of each answer
      if (out[a] <= 12) out.paths.push({answer: a, round: k, path: [0, ...counts.slice(0, k).map(([l, w], i) => weigh(n * (i + 1), l, w, m))]});
    }
    out.rounds /= all;
    return out;
  }
  // The fewest rounds after which two identical versions get a ship, within ARCI's 100,000 pairs.
  const smallest = (n, m) => {
    for (let k = 1; k * n <= 100000; k++) if (weigh(n * k, 0, 0, m) >= 1) return k;
    return 0;
  };
  return {decide, trail, forecast, weigh, games, simulate, smallest};
})();
