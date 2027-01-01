// The made-up test in the first picture: both versions get the same 20 tasks, again and again, until ARCI's default rule
// has an answer or ten tests are over. The first 16 tasks are safe, the other 4 pass half of the time. `broken` of the
// safe ones never pass with the new version. Nothing here comes from a real agent, and the page says so.
const Exam = (() => {
  const TASKS = 20,
    SURE = 16,
    MOST = 10,
    LIMIT = 10;
  const chance = (s) => () => {
    s = (s + 0x6d2b79f5) | 0;
    let t = Math.imul(s ^ (s >>> 15), 1 | s);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  // Each test is {before, after, order, line}. line[i] is the evidence after i + 1 of its tasks: +1 is enough for ship, -1 for stop.
  function play(broken, seed) {
    const r = chance(seed),
      tests = [];
    let lost = 0,
      won = 0,
      answer = "unclear";
    while (tests.length < MOST && answer === "unclear") {
      const before = [],
        after = [],
        order = [...Array(TASKS).keys()];
      for (let i = 0; i < TASKS; i++) {
        before.push(i < SURE || r() < 0.5);
        after.push(i < SURE ? i >= broken : r() < 0.5);
      }
      for (let i = TASKS - 1; i; i--) {
        const j = Math.floor(r() * (i + 1));
        [order[i], order[j]] = [order[j], order[i]];
      }
      const line = order.map((t, i) => {
        if (before[t] && !after[t]) lost++;
        if (!before[t] && after[t]) won++;
        return Rule.weigh(tests.length * TASKS + i + 1, lost, won, LIMIT);
      });
      tests.push({before, after, order, line});
      const e = line[TASKS - 1];
      if (Math.abs(e) >= 1) answer = e > 0 ? "ship" : "stop";
    }
    return {tests, answer};
  }
  return {TASKS, MOST, LIMIT, play};
})();
