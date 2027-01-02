// What the page says and draws about one test. The build uses it for the first test, so the page reads the same without a script.
// A test: {name, what, same, draws, line, said, loss, state, right, checked}. draws has one letter for each draw: b both right, n just the
// new version wrong, o just the old one wrong, w both wrong, e no answer. line has the height after each draw, from ../curves.json.
const Watch = (() => {
  const DIGITS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_",
    TOP = 2000,
    SAYS = {PASS: "ship", BLOCK: "stop"},
    EDGE = 0.36; // the place of both dotted lines, as a part of the height, above and below the middle
  const height = (test, n) => (n ? (DIGITS.indexOf(test.line[2 * n - 2]) * 64 + DIGITS.indexOf(test.line[2 * n - 1]) - TOP) / TOP : 0);
  const times = (n) => (n === 0 ? "never" : n === 1 ? "once" : n + " times");
  const draws = (n) => (n === 1 ? "1 draw" : n.toLocaleString("en-US") + " draws");
  const count = (test, letter) => [...test.draws].filter((one) => one === letter).length;

  // The answer, what was right, and what happened, for a whole test.
  function story(test) {
    const n = test.draws.length,
      says = SAYS[test.said],
      size = Math.abs(test.loss).toFixed(1),
      found = test.loss >= 0.05 ? `lost ${size} in 100 tasks` : test.loss <= -0.05 ? `got ${size} in 100 tasks more right` : "was as good as the old one";
    return {
      said: says ? `ARCI said ${says}, after ${draws(n)}.` : test.said === "ERROR" ? `It broke off with an error, after ${draws(n)}.` : `ARCI could not tell, after ${draws(n)}.`,
      truth: test.same
        ? "Both versions are the same, so ship is right."
        : `In whole exams, the new version ${found}` +
          (test.state === "close" ? ". That is too close to our limit of 10, so nobody knows what is right." : `${test.loss < 0.05 ? ", " : ". We accept up to 10, "}so ${SAYS[test.right]} is right.`),
      more: [test.state === "wrong" && "ARCI was wrong.", !test.checked && "Its record does not give this answer again."].filter(Boolean).join(" "),
      just: [times(count(test, "n")), times(count(test, "o"))], // how often just the new one was wrong, and just the old one
    };
  }
  const WHAT = {b: "both right", n: "just the new version wrong", o: "just the old version wrong", w: "both wrong", e: "no answer, so it does not count"},
    END = {
      PASS: " Now the evidence is strong enough: ship.",
      BLOCK: " Now the evidence is strong enough: stop.",
      INCONCLUSIVE: " That was the last draw, and ARCI can’t tell yet.",
      ERROR: " Here the test broke off with an error.",
    };
  function now(test, n) {
    return n ? `Draw ${n.toLocaleString("en-US")}: ${WHAT[test.draws[n - 1]]}.${n === test.draws.length ? END[test.said] : ""}` : "Before the first draw";
  }

  // The line of the first n draws in a field of w times h, with dots of the radius r. A short tick marks each draw in which just
  // one version was wrong: down for the new one, as the line falls there, and up for the old one.
  function picture(test, n, w, h, r) {
    const all = test.draws.length,
      pad = 2 * r + 2,
      x = (i) => +(pad + ((w - 2 * pad) * i) / all).toFixed(1),
      y = (i) => +(h / 2 - height(test, i) * EDGE * h).toFixed(1);
    let path = `M${x(0)} ${y(0)}`,
      marks = "";
    for (let i = 1; i <= n; i++) {
      path += `L${x(i)} ${y(i)}`;
      const one = test.draws[i - 1];
      if (one === "n" || one === "o") marks += `<path class="${one === "n" ? "new" : "old"}" d="M${x(i)} ${y(i)}v${((one === "n" ? 1.4 : -1.4) * r).toFixed(1)}"/>`;
    }
    const end = n === all ? (SAYS[test.said] ?? "open") : "open";
    return `<path d="${path}"/><circle class="from" cx="${x(0)}" cy="${y(0)}" r="${(r * 0.5).toFixed(1)}"/>${marks}<g class="end ${end}"><circle cx="${x(n)}" cy="${y(n)}" r="${r * 1.9}"/><circle cx="${x(n)}" cy="${y(n)}" r="${r}"/></g>`;
  }
  // Which draw is at the part `at` of the width.
  const near = (test, at, w, r) => Math.max(0, Math.min(test.draws.length, Math.round(((at * w - 2 * r - 2) / (w - 4 * r - 4)) * test.draws.length)));
  return {story, now, picture, near, wide: [1000, 300, 10], slim: [346, 230, 7]};
})();
