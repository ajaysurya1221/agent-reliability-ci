// The browser copy of `arci compare` (design record 0044). It gives the same document as the
// command's --json, sentence by sentence. tests/unit/compare/vectors holds the files on which both
// must agree. Nothing here touches the page or the network.
const ArciCompare = (() => {
  "use strict";

  const SIDE = 0.025, TOUCH = 1e-9, WORK = 25000000, FEWEST = 6;
  const MAX_BYTES = 64 * 1024 * 1024, MAX_ROWS = 100000, MAX_NAME = 200, MAX_DEPTH = 64;
  const WHYS = ["crashed", "absent", "no grade", "different check"];
  const LOST = ["crashed", "absent"];
  const PASS_OR_FAIL = "pass or fail";
  const PAIRS = [["without_skill", "with_skill"], ["old_skill", "new_skill"], ["without", "with"]];
  const plural = (n, noun) => n + " " + noun + (n === 1 ? "" : "s");
  const isObject = value => value !== null && typeof value === "object" && !Array.isArray(value) &&
    !(value instanceof Num);
  const has = (object, key) => Object.prototype.hasOwnProperty.call(object, key);
  const get = (object, key) => has(object, key) ? object[key] : undefined;

  // A reason to refuse. `ask` names the choice that would help, with its options and its side.
  class Refusal extends Error {
    constructor(message, ask = null, options = []) {
      super(message);
      this.ask = ask;
      this.options = options;
    }
  }
  const refuse = (message, ask, options) => { throw new Refusal(message, ask, options); };

  // --- strict JSON: no duplicate keys, and numbers keep their spelling

  class Num {
    constructor(text) {
      this.text = text;
      this.value = Number(text);
      this.whole = /^-?\d+$/.test(text);
    }
  }
  const whole = value => value instanceof Num && value.whole;

  // Python writes NaN and Infinity, which are not JSON. skill-creator does so when nothing was graded.
  function parseJson(text, python = false) {
    let at = 0;
    const bad = () => { throw new SyntaxError("not JSON"); };
    const blank = /[ \t\n\r]*/y, number = /-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?/y;
    const string = /"(?:[^"\\\u0000-\u001f]|\\(?:["\\/bfnrt]|u[0-9a-fA-F]{4}))*"/y;
    const skip = () => { blank.lastIndex = at; blank.exec(text); at = blank.lastIndex; };
    const match = expression => {
      expression.lastIndex = at;
      const found = expression.exec(text);
      if (!found) bad();
      at = expression.lastIndex;
      return found[0];
    };
    function value(depth) {
      if (depth > MAX_DEPTH) bad();
      skip();
      const first = text[at];
      if (first === "{") {
        const object = {};
        at++;
        skip();
        if (text[at] === "}") { at++; return object; }
        for (;;) {
          skip();
          const key = JSON.parse(match(string));
          if (has(object, key)) bad();
          skip();
          if (text[at++] !== ":") bad();
          Object.defineProperty(object, key,
            {value: value(depth + 1), enumerable: true, configurable: true, writable: true});
          skip();
          const next = text[at++];
          if (next === "}") return object;
          if (next !== ",") bad();
        }
      }
      if (first === "[") {
        const list = [];
        at++;
        skip();
        if (text[at] === "]") { at++; return list; }
        for (;;) {
          list.push(value(depth + 1));
          skip();
          const next = text[at++];
          if (next === "]") return list;
          if (next !== ",") bad();
        }
      }
      if (first === '"') return JSON.parse(match(string));
      for (const [word, meaning] of [["true", true], ["false", false], ["null", null]]) {
        if (text.startsWith(word, at)) { at += word.length; return meaning; }
      }
      for (const word of python ? ["NaN", "Infinity", "-Infinity"] : []) {
        if (text.startsWith(word, at)) { at += word.length; return new Num(word); }
      }
      const found = new Num(match(number));
      if (!python && !found.whole && !Number.isFinite(found.value)) bad();
      return found;
    }
    const result = value(1);
    skip();
    if (at !== text.length) bad();
    return result;
  }

  // --- text as Python writes and sorts it

  function byCodePoint(a, b) {
    const first = Array.from(a), second = Array.from(b);
    for (let i = 0; i < Math.min(first.length, second.length); i++) {
      const gap = first[i].codePointAt(0) - second[i].codePointAt(0);
      if (gap) return gap;
    }
    return first.length - second.length;
  }
  const quote = text => text.includes("'") && !text.includes('"') ? '"' + text + '"' :
    "'" + text.replaceAll("\\", "\\\\").replaceAll("'", "\\'") + "'";

  // --- the range

  function balanced(values, mean) {
    const ordered = Float64Array.from(values).sort();
    const result = [];
    let low = 0, high = ordered.length - 1, total = 0;
    while (low <= high) {
      const value = total >= result.length * mean ? ordered[low++] : ordered[high--];
      result.push(value);
      total += value;
    }
    return result;
  }
  // Neumaier's sum: as exact as Python's fsum for the sizes read here.
  function sum(values) {
    let total = 0, lost = 0;
    for (const value of values) {
      const next = total + value;
      lost += Math.abs(total) >= Math.abs(value) ? (total - next) + value : (value - next) + total;
      total = next;
    }
    return total + lost;
  }
  function lowerMean(values, side = SIDE) {
    const n = values.length, mean = sum(values) / n;
    if (mean <= 0) return 0;
    if (values.every(value => value === values[0])) return mean * side ** (1 / n);
    const spread = Math.sqrt(sum(values.map(value => (value - mean) ** 2)) / n);
    let size = n;
    if (spread > 0) {
      size = Math.min(n, Math.trunc(3 * mean / spread * Math.sqrt(2 * n * Math.log(1 / SIDE))) + 60);
    }
    size = Math.max(1, Math.min(size, Math.floor(WORK / n)));
    const products = new Float64Array(size + 1);
    products[0] = 1;
    balanced(values, mean).forEach((value, index) => {
      const count = index + 1, scaled = value / mean;
      for (let k = Math.min(count, size); k > 0; k--) {
        products[k] = ((count - k) * products[k] + k * scaled * products[k - 1]) / count;
      }
    });
    let best = -Infinity;
    for (let k = 1; k <= size; k++) {
      if (products[k] > 0) best = Math.max(best, (Math.log(side) + Math.log(products[k])) / k);
    }
    return mean * Math.exp(best);
  }
  const lower = changes => 2 * lowerMean(changes.map(change => (1 + change) / 2)) - 1;
  const upper = changes => -lower(changes.map(change => -change));

  // --- one table from two sides

  function byTest(side) {
    const tests = new Map();
    for (const run of side.runs) {
      if (!tests.has(run.test)) tests.set(run.test, new Map());
      const numbered = tests.get(run.test);
      if (numbered.has(run.number)) {
        refuse(`run ${run.number} of the test ${quote(run.test)} appears twice`);
      }
      numbered.set(run.number, run);
    }
    return tests;
  }
  function uniform(tests) {
    const counts = new Set([...tests.values()].map(numbered => numbered.size));
    if (counts.size !== 1) return null;
    const [count] = counts;
    for (const numbered of tests.values()) {
      for (let number = 1; number <= count; number++) if (!numbered.has(number)) return null;
    }
    return count;
  }
  function plannedRuns(old, now, seen, given) {
    const own = [old.planned, now.planned];
    if (given) {
      ["OLD", "NEW"].forEach((label, i) => {
        if (own[i] !== null && own[i] !== given[i]) {
          refuse(`${label} itself says that ${own[i] === 1 ? "1 run per test was" : own[i] + " runs per test were"} planned, ` +
            `so --runs cannot say ${given[i]}`);
        }
      });
      return given;
    }
    if (own[0] !== null && own[1] !== null) return own;
    // Reruns can give one file more runs than the other. So a count is only read off the files when
    // every test in both has the same one, and it agrees with what a file says about itself.
    const counts = new Set([...seen.map(uniform), ...own.filter(runs => runs !== null)]);
    const [count] = counts;
    return counts.size === 1 && count !== null ? [count, count] : null;
  }
  const kept = (numbered, planned) => [...numbered.values()]
    .filter(run => planned === null || run.number <= planned).sort((a, b) => a.number - b.number);
  function regraded(old, now) {
    return ["check", "task"].some(key =>
      new Set([...old, ...now].map(run => run[key]).filter(held => held !== null)).size > 1);
  }
  function cell(numbered, planned, changed) {
    const runs = planned !== null ? planned : Math.max(1, ...numbered.keys());
    const counted = kept(numbered, planned), missing = {};
    let grades = counted.filter(run => run.grade !== null).map(run => run.grade);
    for (const run of counted) {
      if (run.grade === null) missing[run.why] = (missing[run.why] || 0) + 1;
    }
    if (runs > counted.length) missing.absent = runs - counted.length;
    if (changed && grades.length) {
      missing["different check"] = grades.length;
      grades = [];
    }
    return {grades, missing, planned: runs};
  }
  const mean = values => values.length ? sum(values) / values.length : null;

  function align(old, now, plan, given) {
    if (old.grade !== now.grade) {
      refuse("one side has pass or fail and the other has scores; choose one grade that both " +
        "files hold with --grade", "grade");
    }
    const seen = [byTest(old), byTest(now)];
    let names;
    if (plan === null) {
      const held = [old, now].map((side, i) => new Set([...seen[i].keys(), ...side.listed]));
      if (![...held[0]].some(name => held[1].has(name))) {
        const [first, second] = seen.map(tests => [...tests.keys()].sort(byCodePoint)[0] ?? "none");
        refuse(`no test name is in both files. OLD has ${quote(first)}, NEW has ${quote(second)}`);
      }
      names = [...new Set([...held[0], ...held[1]])].sort(byCodePoint);
    } else {
      names = plan;
      if (!names.some(name => seen[0].has(name) || seen[1].has(name) || old.listed.has(name) ||
        now.listed.has(name))) {
        const first = [...seen[0].keys()].sort(byCodePoint)[0] ?? "none";
        refuse(`no planned test is in the files. The plan has ${quote(names[0])}, ` +
          `OLD has ${quote(first)}`);
      }
    }
    const planned = plannedRuns(old, now, seen, given);
    const each = planned || [old.planned, now.planned], none = new Map();
    const both = names.filter(name => seen[0].has(name) && seen[1].has(name));
    const changed = new Set(names.filter(name =>
      regraded(kept(seen[0].get(name) || none, each[0]), kept(seen[1].get(name) || none, each[1]))));
    if (both.length && both.every(name => changed.has(name))) {
      refuse("every test in both files has runs with a different task or check, so the grades " +
        "cannot be compared");
    }
    const tests = names.map(name => ({
      name,
      old: cell(seen[0].get(name) || none, each[0], changed.has(name)),
      new: cell(seen[1].get(name) || none, each[1], changed.has(name)),
    }));
    const wanted = new Set(names);
    const extra = seen.map((held, i) => {
      let found = 0;
      if (each[i] !== null) {
        for (const [name, numbered] of held) {
          if (wanted.has(name)) for (const number of numbered.keys()) found += number > each[i];
        }
      }
      return found;
    });
    const outside = new Set([...seen.flatMap(held => [...held.keys()]), ...old.listed, ...now.listed]
      .filter(name => !wanted.has(name)));
    const average = side => mean(side.runs
      .filter(run => outside.has(run.test) && run.grade !== null).map(run => run.grade));
    const sizes = seen.map(held => {
      const counts = [...held.values()].map(numbered => numbered.size);
      return counts.length ? [Math.min(...counts), Math.max(...counts)] : [0, 0];
    });
    const counts = {};
    for (const test of tests) {
      for (const side of ["old", "new"]) {
        for (const [why, number] of Object.entries(test[side].missing)) {
          counts[side + why] = (counts[side + why] || 0) + number;
        }
      }
    }
    return {old, new: now, tests, runs: planned, seen: sizes, extra,
      source: plan !== null ? "plan" : old.listsAll || now.listsAll ? "files" : "seen",
      leftOut: outside.size ? {tests: outside.size, old: average(old), new: average(now)} : null,
      count: (side, why) => counts[side + why] || 0, anyMissing: Object.keys(counts).length > 0};
  }

  // --- the answer

  const near = value => Math.abs(value) < 1e-12;
  function ends(part, lostFail) {
    let unknown = 0;
    for (const [why, count] of Object.entries(part.missing)) {
      if (!(lostFail && LOST.includes(why))) unknown += count;
    }
    const total = sum(part.grades);
    return [total / part.planned, (total + unknown) / part.planned];
  }
  function reading(tests, known, lostFail) {
    const worst = [], best = [];
    for (const test of tests) {
      const old = ends(test.old, lostFail), now = ends(test.new, lostFail);
      worst.push(now[0] - old[1]);
      best.push(now[1] - old[0]);
    }
    const change = [mean(worst), mean(best)].map(value => near(value) ? 0 : value);
    if (!known) {
      return {word: "cannot tell", change, range: null,
        reason: tests.length < FEWEST ? "too few tests" : "planned runs unknown"};
    }
    const range = [lower(worst), upper(best)];
    if (range[0] > TOUCH) return {word: "better", reason: null, change, range};
    if (range[1] < -TOUCH) return {word: "worse", reason: null, change, range};
    let reason = "luck";
    if (tests.length < FEWEST) reason = "too few tests";
    else if (worst.every(near) && best.every(near)) reason = "no test changed";
    else if (worst.some((value, i) => !near(value - best[i])) &&
      (lower(best) > TOUCH || upper(worst) < -TOUCH)) reason = "missing grades";
    return {word: "cannot tell", reason, change, range};
  }

  function tenths(value) {
    const units = Math.floor(Math.abs(value) * 10 + 0.5 + 1e-9);
    return Math.floor(units / 10) + "." + units % 10;
  }
  function signed(value) {
    const text = tenths(value);
    return text === "0.0" ? text : (value > 0 ? "+" : "-") + text;
  }
  function outward(value, up, digits) {
    const scale = 10 ** digits;
    const units = up ? Math.ceil(value * scale - 1e-7) : Math.floor(value * scale + 1e-7);
    const size = Math.abs(units);
    const text = Math.floor(size / scale) + "." + String(size % scale).padStart(digits, "0");
    return size === 0 ? text : (units > 0 ? "+" : "-") + text;
  }
  function rangeText(range, word) {
    const low = range[0] * 100, high = range[1] * 100;
    let digits = 1;
    while (digits < 6 && ((word === "better" && Math.floor(low * 10 ** digits + 1e-7) <= 0) ||
      (word === "worse" && Math.ceil(high * 10 ** digits - 1e-7) >= 0))) digits++;
    return outward(low, false, digits) + " to " + outward(high, true, digits);
  }
  function points(change, word) {
    const [near, far] = word === "better" ? change : [change[1], change[0]];
    const low = tenths(near * 100), high = tenths(far * 100);
    return `NEW is ${low === high ? low : low + " to " + high} points ` +
      (word === "better" ? "ahead" : "behind");
  }
  function place(value) {
    const text = tenths(value * 100);
    return text === "0.0" ? "level" : `${text} points ${value > 0 ? "ahead" : "behind"}`;
  }
  const unitOf = table => table.runs && table.runs[0] === 1 && table.runs[1] === 1 ? "test" : "run";
  const lostRuns = (table, why) => table.count("old", why) + table.count("new", why);

  function missingSentences(table) {
    const unit = unitOf(table), found = [];
    for (const side of ["old", "new"]) {
      const total = table.tests.reduce((all, test) => all + test[side].planned, 0);
      for (const why of WHYS.slice(0, 3)) {
        const number = table.count(side, why);
        if (!number) continue;
        const share = `${number} of ${plural(total, unit)}`, verb = number === 1 ? "has" : "have";
        const label = side.toUpperCase();
        found.push(why === "crashed" ? `${share} crashed in ${label}.` :
          why === "absent" ? `${share} ${verb} no result in ${label}.` :
            `${share} ran in ${label} but ${verb} no grade.`);
      }
    }
    const changed = table.tests.filter(test =>
      test.old.missing["different check"] || test.new.missing["different check"]).length;
    if (changed) {
      found.push(`${plural(changed, "test")} ${changed === 1 ? "has" : "have"} runs with a different ` +
        "task or check.");
    }
    return found;
  }

  function sentence(table, main, up, down) {
    const count = table.tests.length, missing = missingSentences(table).join(" ");
    const range = main.range === null ? "" : rangeText(main.range, main.word);
    if (main.word !== "cannot tell") {
      const lost = !near(main.change[0] - main.change[1]);
      return `${main.word} on these ${plural(count, "test")}` +
        (lost ? ", whatever the missing grades would have been" : "") +
        `. ${points(main.change, main.word)}; range ${range} (95%).` + (missing ? " " + missing : "");
    }
    if (main.reason === "too few tests") {
      return `cannot tell. ${count === 1 ? "1 test is" : count + " tests are"} too few. At least ` +
        `${FEWEST} are needed, however often each is run.` + (range ? ` Range ${range} (95%).` : "");
    }
    if (main.reason === "planned runs unknown") {
      const [old, now] = table.seen.map(([low, high]) => low !== high ?
        `${low} to ${high} runs per test` : plural(low, "run") + " per test");
      return `cannot tell yet. OLD has ${old}, NEW has ${now}, and nothing says how many were ` +
        "planned. Reruns of failed tests could be hiding there. Give the planned number with --runs.";
    }
    if (main.reason === "no test changed") return `cannot tell. No test changed. Range ${range} (95%).`;
    if (main.reason === "missing grades") {
      const [low, high] = main.change, ends = main.change.map(place);
      // Ahead whatever the gaps hold is still not settled, so say why in words.
      const where = !ends.includes("level") && low * high > 0 ?
        points(main.change, low > 0 ? "better" : "worse") + ", and luck can still explain the smaller gap" :
        `NEW is anywhere from ${ends[0]} to ${ends[1]}`;
      return `cannot tell. ${missing} Depending on how those would have gone, ${where}. ` +
        `With luck included: ${range} (95%).`;
    }
    const moved = up || down ?
      `${up ? plural(up, "test") : "No test"} went up and ${down || "none"} went down, which luck can explain` :
      "No test that was graded on both sides changed";
    return `cannot tell. ${moved}.` + (missing ?
      ` ${missing} Even with those grades, these tests could not settle it.` : "") +
      ` Range ${range} (95%).`;
  }
  function secondSentence(table, main, second) {
    const crashed = lostRuns(table, "crashed"), absent = lostRuns(table, "absent");
    const noun = unitOf(table) + "s";
    const lost = crashed && absent ? "the crashed and absent " + noun :
      crashed ? "the crashes" : "the absent " + noun;
    const either = second.word === "cannot tell" && main.word === "cannot tell" ? " either" : "";
    return `If ${lost} count as fails: ${second.word}${either}. ` +
      `Range ${rangeText(second.range, second.word)} (95%).`;
  }
  // The number to suggest for --runs. Reruns make counts uneven, so an even side shows it.
  function plannedExample(table) {
    const counts = [table.old, table.new].map((side, i) => side.planned ||
      (table.seen[i][0] === table.seen[i][1] ? table.seen[i][0] : null)).filter(count => count !== null);
    if (!counts.length || (counts.length === 2 && counts[0] === counts[1])) {
      return "Say how many runs per test were planned, with --runs.";
    }
    return `Say how many runs per test were planned, for example --runs ${counts.join(",")} if that was the plan.`;
  }
  function nextSteps(table, main) {
    if (main.word !== "cannot tell") {
      return ["To decide on a release, test the change with fresh runs: arci check-change."];
    }
    if (main.reason === "planned runs unknown") {
      return [plannedExample(table)];
    }
    if (main.reason === "too few tests") {
      return [`Use at least ${FEWEST} tests. Repeating these cannot settle it.`];
    }
    if (main.reason === "luck" && !table.anyMissing) {
      return ["Plan a new comparison with more tests. If you add tests to this one until the answer " +
        "changes, the 95% range no longer holds."];
    }
    if (main.reason === "no test changed") {
      return ["Both sides did the same on every test. That does not prove that they are equal. More " +
        "tests would narrow the range."];
    }
    const steps = [], crashed = lostRuns(table, "crashed"), unit = unitOf(table);
    if (crashed) {
      const sides = ["old", "new"].filter(side => table.count(side, "crashed"));
      const cause = sides.length === 2 ? "the versions" : sides[0].toUpperCase();
      steps.push(`Find out why they crashed. If ${cause} caused it, use the second answer, which counts them as ` +
        `fails. If an ` +
        `outage hit them at random, rerun ${crashed === 1 ? "that " + unit : `those ${crashed} ${unit}s`}. ` +
        "If you cannot tell, run both versions again.");
    }
    let whole = false, fewer = false, unknown = false;
    for (const side of ["old", "new"]) {
      for (const test of table.tests) {
        const lost = test[side].missing.absent || 0;
        if (lost && lost < test[side].planned) fewer = true;
        else if (lost && (table.source === "plan" || table[side].listed.has(test.name))) whole = true;
        else if (lost) unknown = true;
      }
    }
    if (unknown) {
      steps.push("Check that the test names match. If tests were left out on purpose, name the " +
        "planned ones with --plan.");
    }
    if (whole || fewer) {
      steps.push((fewer ? "Some tests have fewer runs than planned. If that number is right, decide what a " +
        "planned run" : "Decide what a planned test") + " without a result means. If it counts as a fail, use " +
        "the second answer. If it was lost for a reason that has nothing to do with the result, run it.");
    }
    if (lostRuns(table, "no grade")) {
      steps.push("Grade the saved outputs that have no grade, with the same check.");
    }
    if (lostRuns(table, "different check")) {
      steps.push("Give all runs of a test the same task and the same check. If only the check changed, " +
        "grade the saved outputs again.");
    }
    if (main.reason === "luck") {
      steps.push("These tests cannot settle it. Plan a new comparison with more tests.");
    }
    return steps;
  }
  function limitsOf(table, main, second) {
    const limits = [];
    if (main.range !== null) {
      const crashed = lostRuns(table, "crashed");
      limits.push((second ? "Both ranges assume" : "The range assumes") + " that tests fail " +
        "independently and that nothing was chosen after seeing the results. " +
        (!second ? "One outage or a changed judge breaks that." : crashed > 1 ?
          `One bug behind ${crashed === 2 ? "both" : "all " + crashed} crashes can make the second range too narrow.` :
          "One cause behind several missing runs can make the second range too narrow."));
      limits.push("A failed run that was overwritten by its rerun cannot be seen.");
    }
    if (table.source === "seen") {
      limits.push("No list of planned tests was given, so a test missing from both files would " +
        "not show here.");
    }
    return limits;
  }

  function lines(table) {
    const passes = table.old.grade === "pass", single = unitOf(table) === "test";
    const alone = [table.old, table.new].map(side =>
      side.runs.filter(run => run.grade !== null).map(run => run.grade));
    const rates = alone.map(mean);
    const result = [{name: "alone", label: "Each file alone, graded runs", old: rates[0],
      new: rates[1], counts: passes ? alone.map(grades => [sum(grades), grades.length]) : null}];
    const averaged = (name, label, values) => {
      const n = values.length, sums = [0, 1].map(i => sum(values.map(value => value[i])));
      return {name, label, old: n ? sums[0] / n : null, new: n ? sums[1] / n : null,
        counts: passes && single && n ? sums.map(total => [Math.round(total), n]) : null};
    };
    const pairs = part => table.tests.map(test => [part(test.old), part(test.new)])
      .filter(pair => pair[0] !== null && pair[1] !== null);
    const shared = pairs(found => mean(found.grades));
    const line = averaged("shared", `Same ${plural(shared.length, "test")}, graded in both`, shared);
    const same = (a, b) => a === b || (a !== null && b !== null && near(a - b));
    if (table.anyMissing || !same(line.old, rates[0]) || !same(line.new, rates[1])) result.push(line);
    if (table.runs && (lostRuns(table, "crashed") || lostRuns(table, "absent"))) {
      result.push(averaged("undelivered", "Crashed or absent counts as fail", pairs(found => {
        const lost = LOST.reduce((all, why) => all + (found.missing[why] || 0), 0);
        const known = found.grades.length + lost;
        return known ? sum(found.grades) / known : null;
      })));
    }
    return result;
  }

  const inPoints = value => value === null ? null : value * 100;
  function headline(table) {
    const count = plural(table.tests.length, "test");
    const [old, now] = table.runs || [];
    const runs = !table.runs ? `${count}. The planned runs per test are unknown` :
      old === 1 && now === 1 ? `${count}, each run once` :
        old === now ? `${count}, ${old} runs each` :
          `${count}, ${plural(old, "run")} each in OLD and ${plural(now, "run")} each in NEW`;
    return `Grade: ${table.old.unit}. ${runs}.`;
  }
  function remarks(table) {
    const found = [];
    if (table.old.source === table.new.source && table.old.name === table.new.name) {
      found.push("OLD and NEW are exact copies of each other.");
    }
    ["OLD", "NEW"].forEach((label, i) => {
      const extra = table.extra[i];
      if (extra) {
        found.push(`${extra} ${extra === 1 ? "run is" : "runs are"} beyond the planned number in ` +
          `${label} and left out.`);
      }
    });
    const out = table.leftOut;
    if (out) {
      const rates = [["OLD", out.old], ["NEW", out.new]].filter(([, rate]) => rate !== null)
        .map(([label, rate]) => `${label} averaged ${tenths(rate * 100)}%`);
      found.push(`${out.tests} ${out.tests === 1 ? "test is" : "tests are"} not in the plan and ` +
        "left out" + (rates.length ? `; ${rates.join(" and ")} on them.` : "."));
    }
    return found;
  }
  function notes(table) {
    const both = table.old.notices.filter(notice => table.new.notices.includes(notice));
    const only = (label, side) => side.notices.filter(notice => !both.includes(notice))
      .map(notice => `${label}: ${notice}`);
    return [...both.map(notice => "Both: " + notice), ...only("OLD", table.old), ...only("NEW", table.new)];
  }

  // The same document as arci-compare/1, without what a page does not have: the command's version
  // and the digests of the files.
  function describe(table) {
    const known = table.runs !== null;
    const main = reading(table.tests, known, false);
    const lost = lostRuns(table, "crashed") || lostRuns(table, "absent");
    const second = known && lost ? reading(table.tests, known, true) : null;
    let up = 0, down = 0;
    for (const test of table.tests) {
      const old = mean(test.old.grades), now = mean(test.new.grades);
      if (old !== null && now !== null && !near(now - old)) now > old ? up++ : down++;
    }
    const side = part => ({tool: part.tool, version: part.version, name: part.name,
      runs: part.runs.length, graded: part.runs.filter(run => run.grade !== null).length,
      notices: part.notices});
    const read = part => ({answer: part.word, reason: part.reason, change: part.change.map(inPoints),
      range: part.range && part.range.map(inPoints)});
    const line = part => {
      const change = part.old === null || part.new === null ? null : part.new - part.old;
      const shown = i => {
        const rate = i ? part.new : part.old;
        if (rate === null) return "none";
        const percent = tenths(rate * 100) + "%";
        return part.counts ? `${part.counts[i][0]}/${part.counts[i][1]}  ${percent}` : percent;
      };
      return {name: part.name, label: part.label, old: inPoints(part.old), new: inPoints(part.new),
        change: inPoints(change), counts: part.counts,
        shown: [shown(0), shown(1), change === null ? "" : signed(change * 100)]};
    };
    const missing = [];
    for (const test of table.tests) {
      for (const label of ["old", "new"]) {
        for (const why of WHYS) {
          const runs = test[label].missing[why];
          if (runs) missing.push({test: test.name, side: label, why, runs});
        }
      }
    }
    const settled = main.word !== "cannot tell" && second && second.word === main.word;
    return {
      schema: "arci-compare/1", old: side(table.old), new: side(table.new), grade: table.old.grade,
      unit: table.old.unit,
      plan: {source: table.source, tests: table.tests.length, runs: table.runs,
        extra_runs: table.extra, left_out: table.leftOut && {tests: table.leftOut.tests,
          old: inPoints(table.leftOut.old), new: inPoints(table.leftOut.new)}},
      lines: lines(table).map(line), moved: {up, down}, main: read(main),
      undelivered_as_fail: second && read(second), missing,
      sentences: {headline: headline(table), notes: notes(table), remarks: remarks(table),
        answer: "Answer: " + sentence(table, main, up, down),
        second: second && !settled ? secondSentence(table, main, second) : null,
        // Every sentence speaks of the ranges that are shown.
        next: nextSteps(table, main), limits: limitsOf(table, main, settled ? null : second)},
    };
  }

  // --- readers. Each gives the sides of a file: their names and a function that reads one.

  const OUTCOMES = {pass: 1, fail: 0};
  const run = (test, number, grade, why = null, check = null, task = null) =>
    ({test, number, grade, why, check, task});
  const newSide = (tool, grade, unit, runs, more = {}) => ({tool, grade, unit, runs, name: null,
    listed: new Set(), listsAll: false, planned: null, version: null, notices: [], ...more});
  function only(grade, held, tool) {
    if (grade !== null && grade !== held) {
      const [have, lack] = held === "pass" ? ["pass or fail", "score"] : ["a score", "pass or fail"];
      refuse(`${tool} gives ${have} per run, so --grade ${grade} finds no ${lack}`);
    }
  }
  function unread() {
    try {
      return parseJson(text);
    } catch {
      return refuse("no reader recognises the file. Open JSONL, CSV or JSON results");
    }
  }

  function parseCsv(text) {
    const rows = [];
    let row = [], field = "", quoted = false, line = 1, start = true, closed = false;
    const end = () => { row.push(field); field = ""; start = true; closed = false; };
    const finish = () => {
      end();
      if (row.length > 1 || row[0] !== "") rows.push({line, cells: row});
      row = [];
    };
    for (let i = 0; i < text.length; i++) {
      const char = text[i];
      if (quoted) {
        if (char === '"') {
          if (text[i + 1] === '"') { field += '"'; i++; } else { quoted = false; closed = true; }
        } else {
          if (char === "\n") line++;
          field += char;
        }
      } else if (char === '"' && start) { quoted = true; start = false; }
      else if (char === ",") end();
      else if (char === "\n" || char === "\r") {
        if (char === "\r" && text[i + 1] === "\n") i++;
        finish();
        line++;
      } else {
        if (closed) refuse(`line ${line}: a quoted field is not closed properly`);
        field += char;
        start = false;
      }
    }
    if (quoted) refuse(`line ${line}: a quoted field is not closed properly`);
    if (field !== "" || row.length || closed) finish();
    return rows;
  }

  function rowsOf(text, kind) {
    if (kind === "csv") {
      const [head, ...rest] = parseCsv(text);
      const names = head ? head.cells : [];
      if (names.length === 1 && /[;\t]/.test(names[0])) {
        refuse("the columns of a CSV file must be separated by commas");
      }
      if (!names.includes("task_id") || new Set(names).size !== names.length) {
        refuse("a CSV file needs one header line with a task_id column");
      }
      return rest.map(({line, cells}) => {
        if (cells.length !== names.length) refuse(`line ${line}: the number of columns differs`);
        return [line, Object.fromEntries(names.map((name, i) => [name, cells[i]]))];
      });
    }
    const rows = [];
    text.split("\n").forEach((line, index) => {
      if (!line.trim()) return;
      let value;
      try {
        value = parseJson(line);
      } catch {
        value = null;
      }
      if (!isObject(value)) refuse(`line ${index + 1} is not a JSON object`);
      rows.push([index + 1, value]);
    });
    return rows;
  }
  function scoreOf(value, where) {
    if (value === undefined || value === null || value === "") return null;
    const bad = () => refuse(`${where}: score must be a number from 0 to 1`);
    if (typeof value === "string") {
      if (!/^[0-9]{1,20}(\.[0-9]{1,40})?([eE][+-]?[0-9]{1,2})?$/.test(value)) bad();
      value = new Num(value);
    }
    if (!(value instanceof Num) || !(value.value >= 0 && value.value <= 1)) bad();
    return value.value;
  }
  function neutral(text, kind, grade) {
    let columns = null, graded = false;
    const parsed = rowsOf(text, kind).map(([line, row]) => {
      columns = columns || Object.keys(row);
      graded = graded || has(row, "outcome") || has(row, "score");
      const where = `line ${line}`, test = get(row, "task_id");
      if (typeof test !== "string" || !test.trim()) refuse(`${where}: task_id must be a text`);
      const outcome = get(row, "outcome") ?? "";
      if (!["", "pass", "fail", "error"].includes(outcome)) {
        refuse(`${where}: outcome must be pass, fail, error or empty`);
      }
      const checksum = get(row, "task_checksum") ?? "";
      if (typeof checksum !== "string" || checksum.length > 512) {
        refuse(`${where}: task_checksum must be a text of at most 512 letters`);
      }
      return {test, number: get(row, "round") ?? "", outcome, score: scoreOf(get(row, "score"), where),
        check: checksum || null};
    });
    if (parsed.length > MAX_ROWS) refuse(`the file holds more than ${MAX_ROWS} rows`);
    if (!parsed.length) refuse("the file holds no row");
    if (!graded) {
      // A grade under another name must not look like a judge that was down.
      refuse("the file has no outcome and no score column. It has: " + columns.slice(0, 10).join(", ") +
        (columns.length > 10 ? ", ..." : ""));
    }
    const outcomes = parsed.some(row => row.outcome === "pass" || row.outcome === "fail");
    const scores = parsed.some(row => row.score !== null);
    if (grade === null) {
      if (outcomes && scores) {
        refuse("the file holds outcome and score; choose one with --grade", "grade");
      }
      grade = scores ? "score" : "pass";
    } else if (!(grade === "score" ? scores : outcomes)) {
      refuse(`--grade ${grade}: the file holds no such grade`);
    }
    const numbered = parsed.map(row => row.number !== "");
    if (numbered.some(Boolean) && !numbered.every(Boolean)) refuse("give every row a round, or none");
    if (!numbered.some(Boolean) && new Set(parsed.map(row => row.test)).size !== parsed.length) {
      refuse("a test appears twice; number its runs from 1 in a round column");
    }
    return newSide(kind.toUpperCase(), grade, grade === "pass" ? PASS_OR_FAIL : "a score from 0 to 1",
      parsed.map(row => {
        let position = 1;
        if (row.number !== "") {
          const spelled = row.number instanceof Num ? row.number.text : row.number;
          if (typeof spelled !== "string" || !/^-?(0|[1-9][0-9]{0,8})$/.test(spelled) || Number(spelled) < 1) {
            refuse("round must be a whole number from 1");
          }
          position = Number(spelled);
        }
        if (row.outcome === "error") return run(row.test, position, null, "crashed", row.check);
        const value = grade === "score" ? row.score : OUTCOMES[row.outcome] ?? null;
        return run(row.test, position, value, value === null ? "no grade" : null, row.check);
      }));
  }

  function swebench(doc) {
    const version = get(doc, "schema_version");
    if (version !== undefined && version !== null && !(whole(version) && version.value === 2)) {
      refuse("only schema_version 2 is read");
    }
    const ids = {};
    for (const key of ["submitted", "completed", "incomplete", "empty_patch", "resolved",
      "unresolved", "error", "infra_failure"]) {
      const list = get(doc, key + "_ids") ?? null, count = get(doc, key + "_instances") ?? null;
      if (count !== null && !whole(count)) refuse(`${key}_instances must be a whole number`);
      if (list === null) {
        if (count && count.value && !["submitted", "completed"].includes(key)) {
          refuse(`the report counts ${key}_instances and does not name them`);
        }
        ids[key] = null;
        continue;
      }
      if (!Array.isArray(list)) refuse(`${key}_ids must be a list`);
      if (!list.every(id => typeof id === "string" && id)) refuse(`${key}_ids must hold non-empty strings`);
      ids[key] = new Set(list);
      if (ids[key].size !== list.length) refuse(`${key}_ids names an instance twice`);
      if (count && count.value !== list.length) {
        refuse(`${key}_instances differs from the length of ${key}_ids`);
      }
    }
    if (!ids.resolved || !ids.unresolved) {
      refuse("the report needs resolved_ids and unresolved_ids; totals are not enough");
    }
    const empty = ids.empty_patch || new Set(), error = ids.error || new Set();
    const absent = ids.incomplete || new Set();
    const groups = [ids.resolved, ids.unresolved, empty, error, absent];
    const named = new Set(groups.flatMap(group => [...group]));
    if (groups.reduce((all, group) => all + group.size, 0) !== named.size) {
      refuse("an instance is in two lists that exclude each other");
    }
    const equal = (a, b) => a.size === b.length && b.every(id => a.has(id));
    const graded = [...ids.resolved, ...ids.unresolved], tried = [...graded, ...empty, ...error];
    if (ids.completed && !equal(ids.completed, graded)) {
      refuse("completed_ids differs from resolved_ids plus unresolved_ids");
    }
    let unknown = [];
    if (ids.submitted) {
      if ([...absent].some(id => ids.submitted.has(id)) || !tried.every(id => ids.submitted.has(id))) {
        refuse("submitted_ids contradicts the other lists");
      }
      unknown = [...ids.submitted].filter(id => !named.has(id));
    }
    for (const [key, names] of [["completed", graded], ["submitted", tried]]) {
      const count = get(doc, key + "_instances") ?? null;
      if (!ids[key] && count && count.value !== names.length) {
        refuse(`${key}_instances differs from the instances named`);
      }
    }
    const listed = new Set([...named, ...unknown]);
    const total = get(doc, "total_instances") ?? null;
    if (total !== null && (!whole(total) || total.value < listed.size)) {
      refuse("total_instances is smaller than the instances named");
    }
    if (!listed.size) refuse("the report names no instance");
    const notices = [];
    if (total && total.value !== listed.size) {
      notices.push(`the report counts ${total.value} instances and names ${listed.size}; the others ` +
        "cannot be compared.");
    }
    const doubted = [...(ids.infra_failure || [])];
    if (!doubted.every(id => ids.unresolved.has(id) || error.has(id))) {
      refuse("infra_failure_ids names an instance that did not fail");
    }
    const suspected = doubted.filter(id => ids.unresolved.has(id)).length;
    if (suspected) {
      notices.push(`the report marks ${suspected} of its fails as possible trouble with the setup.`);
    }
    return newSide("SWE-bench", "pass", "resolved or not", [
      ...[...ids.resolved].map(id => run(id, 1, 1)),
      ...[...ids.unresolved, ...empty].map(id => run(id, 1, 0)),
      ...[...error].map(id => run(id, 1, null, "crashed")),
      ...unknown.map(id => run(id, 1, null, "no grade")),
    ], {listed, listsAll: total !== null && total.value === listed.size, planned: 1, notices});
  }

  function skillCreator(doc) {
    const entries = get(doc, "runs");
    if (!Array.isArray(entries)) refuse("the benchmark has no list of runs");
    if (!entries.length) {
      refuse("the benchmark holds no graded run. Its iteration folder may still hold the grades: " +
        "give the folder instead");
    }
    if (entries.length > MAX_ROWS) refuse(`the benchmark holds more than ${MAX_ROWS} runs`);
    // A slash stands between a skill and its eval_id, so neither may hold one.
    const named = value => typeof value === "string" && value !== "" && !value.includes("/") &&
      Array.from(value).length <= MAX_NAME;
    const known = value => whole(value) && value.text.replace("-", "").length <= MAX_NAME ?
      value.text === "-0" ? "0" : value.text : named(value) ? value : null;
    const seen = new Set();
    const runs = entries.map((entry, index) => {
      const where = `runs[${index}]`;
      if (!isObject(entry)) refuse(`${where} must be an object`);
      const side = get(entry, "configuration");
      if (typeof side !== "string" || !side) refuse(`${where}: configuration must be a text`);
      const number = has(entry, "run_number") ? entry.run_number : new Num("1");
      if (!whole(number) || !(number.value >= 1 && number.value <= 999999999)) {
        refuse(`${where}: run_number must be a whole number from 1`);
      }
      let test = known(get(entry, "eval_id"));
      if (test === null) {
        refuse(`${where}: eval_id must be a number or a text of at most 200 letters without a slash`);
      }
      const skill = get(entry, "skill") ?? "";
      if (skill !== "") {
        if (!named(skill)) refuse(`${where}: skill must be a short text without a slash`);
        test = skill + "/" + test;
      }
      const result = get(entry, "result");
      if (!isObject(result)) refuse(`${where}.result must be an object`);
      const rate = get(result, "pass_rate") ?? null, total = get(result, "total");
      let grade = null;
      const none = rate instanceof Num && Number.isNaN(rate.value);
      if (rate !== null && !none && !(whole(total) && total.value === 0)) {
        if (!(rate instanceof Num) || !(rate.value >= 0 && rate.value <= 1)) {
          refuse(`${where}: pass_rate must be a number from 0 to 1`);
        }
        grade = rate.value;
      }
      const list = get(entry, "expectations");
      const texts = Array.isArray(list) && list.length ?
        list.map(item => isObject(item) ? get(item, "text") : null) : null;
      const check = texts && texts.every(text => typeof text === "string") ?
        JSON.stringify([...texts].sort(byCodePoint)) : null;
      const key = JSON.stringify([test, side, number.value]);
      if (seen.has(key)) refuse("the same eval, configuration and run number appears twice");
      seen.add(key);
      return {side, run: run(test, number.value, grade, grade === null ? "no grade" : null, check)};
    });
    return {names: [...new Set(runs.map(entry => entry.side))].sort(byCodePoint), read: name =>
      newSide("skill-creator", "score", "pass rate, a score from 0 to 1",
        runs.filter(entry => entry.side === name).map(entry => entry.run), {name,
          notices: ["benchmark.json leaves out runs without a grade; its folder shows them."]})};
  }

  // The checks of the Python reader that can change a grade, a test or a run. An export that fails
  // another of its checks is refused by the command and read here.
  function pluginEval(doc, grade) {
    const need = (ok, message) => { if (!ok) refuse(message); };
    need(whole(get(doc, "schemaVersion")) && doc.schemaVersion.value === 1,
      "schemaVersion must be the integer 1");
    need(typeof get(doc, "partial") === "boolean", "partial must be a boolean");
    const version = get(doc, "claudeVersion"), cases = get(doc, "cases");
    need(typeof version === "string" && version, "claudeVersion must be a non-empty string");
    const plugins = isObject(get(doc, "suite")) ? get(doc.suite, "plugins") : null;
    need(Array.isArray(plugins) && plugins.length === 1 && isObject(plugins[0]),
      "suite.plugins must contain exactly one plugin");
    const problem = get(plugins[0], "problem") ?? null;
    need(!["manifest_invalid", "disabled_by_default", "will_not_load"].includes(problem),
      `plugin did not load: ${problem}`);
    need(Array.isArray(cases), "cases must be a list");
    need(cases.length, "cases must not be empty");
    const all = isObject(get(doc, "aggregates")) ? get(doc.aggregates, "casesTotal") : undefined;
    need(all === undefined || (whole(all) && all.value === cases.length),
      "aggregates.casesTotal differs from case count");
    const checks = new Map(), apart = new Map();
    const read = arm => {
      const runs = [];
      for (const entry of cases) {
        const list = get(entry.arms, arm) ?? [];
        list.forEach((one, index) => runs.push(pluginRun(entry, one, index + 1, arm, grade,
          checks.get(entry.name), apart.get(entry.name))));
      }
      const notices = [];
      if (problem !== null) {
        notices.push("Notice: " + (["identity_unverified", "archive_not_probed"].includes(problem) ?
          "plugin problem: " + problem : "plugin reported a problem ARCI does not recognise"));
      }
      if (doc.partial) {
        notices.push("the eval stopped early, so cases that never started may be unlisted.");
      }
      return newSide("claude plugin eval", grade || "pass",
        grade === "score" ? "a weighted score from 0 to 1" : PASS_OR_FAIL, runs, {name: arm, version,
          listed: new Set(checks.keys()), listsAll: !doc.partial, notices});
    };
    let without = false;
    for (const entry of cases) {
      need(isObject(entry), "case must be an object");
      const name = get(entry, "name"), graders = get(entry, "graders"), arms = get(entry, "arms");
      need(typeof name === "string" && name, "case name must be a non-empty string");
      need(!checks.has(name), "duplicate case name");
      need(Array.isArray(graders), "case.graders must be a list");
      need(isObject(arms), "arms must be an object");
      for (const arm of ["with", "without"]) {
        need(Array.isArray(get(arms, arm) ?? []), `${arm} arm must be a list`);
      }
      without = without || (get(arms, "without") ?? []).length > 0;
      const definition = [name];
      for (const key of ["promptMarkdown", "timeoutSeconds", "maxTurns"]) {
        need(has(entry, key), `missing case definition field ${key}`);
        definition.push(entry[key]);
      }
      const seen = new Set();
      for (const grader of graders) {
        need(isObject(grader), "grader definition must be an object");
        need(typeof get(grader, "name") === "string", "grader name must be a string");
        need(!seen.has(grader.name), "duplicate grader definition name");
        seen.add(grader.name);
        need(typeof get(grader, "type") === "string" && grader.type, "grader type must be a non-empty string");
        need(isObject(get(grader, "config")), "grader config must be an object");
        need(get(grader, "weight") instanceof Num, "grader weight must be a number");
        definition.push(["name", "type", "weight", "config", "graderMarkdown", "arm"]
          .filter(key => has(grader, key)).map(key => [key, grader[key]]));
      }
      const left = leftOut(entry, get(doc.suite, "ablation"));
      apart.set(name, left);
      // The case, and the checks that Claude Code left out of the score. Another choice of arms can
      // change these, and then two grades say nothing about each other.
      // Only a finished run says if a check of mocked calls counted. Without one, only the case
      // itself is known.
      checks.set(name, [[...left.values()].includes(null) ? null :
        canonical([definition, [...left.keys()].filter(key => left.get(key)).sort(byCodePoint)]),
        canonical(definition)]);
    }
    return {names: without ? ["without", "with"] : ["with"], read};
  }
  // Text that is equal exactly when two values are, whatever the order of their keys.
  function canonical(value) {
    if (value instanceof Num) return "n" + (value.whole ? value.text.replace(/^-0$/, "0") : value.value);
    if (Array.isArray(value)) return "[" + value.map(canonical).join(",") + "]";
    if (isObject(value)) {
      return "{" + Object.keys(value).sort().map(key => JSON.stringify(key) + ":" + canonical(value[key]))
        .join(",") + "}";
    }
    return JSON.stringify(value);
  }
  // Which checks of a case Claude Code leaves out of the score (record 0056). If the definitions do
  // not say it, the finished runs of both arms do. null: no run of the case finished.
  function leftOut(entry, ablation) {
    const apart = new Map(entry.graders.map(({name, type, config, arm}) => {
      const wish = arm === undefined ? get(config, "arm") : arm;
      if (ablation !== "with-without" || wish === "both") return [name, false];
      if (wish === "with-only") return [name, true];
      if (type === "tool_used") return [name, get(config, "tool") === "Skill"];
      const reads = type === "regex" ? "target" : type === "llm" ? "focus" : null;
      return [name, reads && get(config, reads) === "mock_calls" ? null : false];
    }));
    // With no other check in the case nothing would be left to score, so Claude Code scores them.
    if (apart.size && ![...apart.values()].includes(false)) {
      const open = [...apart.values()].includes(null);
      for (const name of apart.keys()) apart.set(name, open ? null : false);
    }
    const unsure = [...apart.keys()].filter(name => apart.get(name) === null), found = new Map();
    if (!unsure.length) return apart;
    for (const one of ["with", "without"].flatMap(arm => get(entry.arms, arm) ?? [])) {
      if (!isObject(one)) refuse("run must be an object");
      if (get(one, "error") !== null || has(one, "aborted")) continue;
      const results = get(one, "graders");
      if (!Array.isArray(results)) refuse("run.graders must be a list");
      for (const name of unsure) {
        const last = results.filter(result => isObject(result) && get(result, "name") === name).pop();
        const left = !last || get(last, "scored") !== true;
        if (found.has(name) && found.get(name) !== left) {
          refuse("a check counts in one run of a case and not in another");
        }
        found.set(name, left);
      }
    }
    for (const [name, left] of found) apart.set(name, left);
    return apart;
  }
  function pluginRun(entry, one, number, arm, grade, held, apart) {
    const need = (ok, message) => { if (!ok) refuse(message); };
    need(isObject(one), "run must be an object");
    const error = get(one, "error");
    need(error === null || typeof error === "string", "error must be a string or null");
    if (error !== null || has(one, "aborted")) return run(entry.name, number, null, "crashed", ...held);
    const flag = key => {
      need(typeof get(one, key) === "boolean", `${key} must be a boolean`);
      return one[key];
    };
    const skipped = flag("skippedPaidGraders"), passed = flag("passed");
    const results = get(one, "graders");
    need(Array.isArray(results), "run.graders must be a list");
    const defined = new Map(entry.graders.map(grader => [grader.name, grader]));
    const seen = new Set(), scored = [];
    for (const result of results) {
      need(isObject(result), "grader result must be an object");
      need(defined.has(get(result, "name")) && !seen.has(result.name), "unknown or duplicate grader result name");
      seen.add(result.name);
      const definition = defined.get(result.name);
      need(typeof get(result, "passed") === "boolean", "passed must be a boolean");
      need(typeof get(result, "scored") === "boolean", "scored must be a boolean");
      need(["string", "undefined"].includes(typeof get(result, "explanation")), "grader explanation must be a string");
      need(get(result, "weight") instanceof Num && result.weight.value === definition.weight.value,
        "grader weight differs from definition");
      need(result.scored !== apart.get(result.name), "scored contradicts grader eligibility for this arm");
      if (result.scored) scored.push([result, definition]);
    }
    // Without the plugin Claude Code does not even run a check that it leaves out of the score.
    need([...defined.keys()].every(name => seen.has(name) ||
      (arm === "without" && apart.get(name) !== false)), "missing grader result");
    const none = () => run(entry.name, number, null, "no grade", ...held);
    if (skipped || !scored.length) return none();
    if (scored.some(([result]) => String(get(result, "explanation") ?? "").startsWith("grader threw:"))) {
      return none();
    }
    let split = false;
    for (const [result, definition] of scored) {
      if (["llm", "baseline"].includes(definition.type)) {
        const votes = get(result, "judgeVotes") ?? [];
        // Nothing to judge, so Claude Code asks no judge and writes a fail.
        if (String(get(result, "explanation") ?? "").startsWith("no mock stand-ins were active") &&
          !has(result, "judgeVotes") && !result.passed) continue;
        need(Array.isArray(votes) && votes.length === 3, "scored judge requires three judgeVotes");
        if (result.passed !== votes.filter(vote => vote === true).length >= 2) split = true;
      }
    }
    if (split) return none();
    need(passed === scored.every(([result]) => result.passed), "run passed contradicts scored graders");
    const value = grade === "score" ? scoreOf(get(one, "score"), `the case ${quote(entry.name)}`) : Number(passed);
    return run(entry.name, number, value, value === null ? "no grade" : null, ...held);
  }

  // --- one or two files

  function open(file, grade) {
    const text = file.text.replace(/^\uFEFF/, "");
    if (!text.trim()) refuse("the file is empty");
    const suffix = /\.([a-z]+)$/i.exec(file.name || "")?.[1].toLowerCase();
    const one = read => ({names: [""], read});
    if (suffix === "csv") return one(() => neutral(text, "csv", grade));
    let doc = null, strict = true;
    if (suffix !== "jsonl" && suffix !== "ndjson") {
      try {
        doc = parseJson(text);
      } catch {
        strict = false;
        const rows = text.split("\n").filter(line => line.trim());
        try {
          doc = parseJson(text, true);
        } catch {
          if (rows.length < 2 || !rows.slice(0, 2).every(line => line.trim().startsWith("{"))) {
            refuse(["tsv", "tab", "xls", "xlsx", "ods"].includes(suffix) ?
              "save the table as a CSV file with commas first" :
              "the file is not readable JSON. It may be cut off, compressed or a web page");
          }
        }
      }
    }
    if (doc === null) return one(() => neutral(text, "jsonl", grade));
    if (Array.isArray(doc) && isObject(doc[0]) && has(doc[0], "task_id")) {
      refuse("the file holds one JSON list. Write one object per line and name it .jsonl");
    }
    if (isObject(doc)) {
      if (strict && has(doc, "resolved_ids")) {
        only(grade, "pass", "a SWE-bench report");
        return one(() => swebench(doc));
      }
      if (strict && has(doc, "schemaVersion") && has(doc, "suite") && has(doc, "cases")) {
        return pluginEval(doc, grade);
      }
      if (has(doc, "runs") && (has(doc, "run_summary") || has(doc, "metadata"))) {
        only(grade, "score", "skill-creator");
        return skillCreator(doc);
      }
      if ((isObject(get(doc, "results")) && has(doc.results, "results")) || has(doc, "eval") ||
        has(doc, "task_name")) {
        refuse("this page does not read Inspect AI, promptfoo or Harbor files. Run arci compare on " +
          "your computer and open its --json file here");
      }
    }
    return refuse("no reader recognises the file. Open JSONL, CSV or JSON results");
  }
  const guarded = (label, action) => {
    try {
      return action();
    } catch (error) {
      if (!(error instanceof Refusal)) throw error;
      throw Object.assign(new Refusal(`${label}: ${error.message}`, error.ask, error.options), {side: label});
    }
  };
  function choose(names, wanted, option, alone) {
    if (wanted === null) {
      if (names.length === 1 && alone) return names[0];
      refuse(`the file holds these sides: ${names.map(quote).join(", ")}. Say which with ${option} NAME`,
        "sides", names);
    }
    if (!names.includes(wanted)) {
      refuse(`${option} ${quote(wanted)} is not one of the sides in the file: ${names.map(quote).join(", ")}`,
        "sides", names);
    }
    return wanted;
  }

  // files: one or two of {name, text}. options: {grade, runs: [old, new], plan, old, new}.
  function prepare(files, options = {}) {
    const grade = options.grade ?? null, wanted = [options.old ?? null, options.new ?? null];
    let sides;
    if (files.length === 1) {
      const opened = open(files[0], grade);
      if (opened.names[0] === "") refuse("give two files: this one holds one side");
      const known = PAIRS.filter(pair => pair.every(name => opened.names.includes(name)));
      let names = known.length === 1 ? known[0] : null;
      if (wanted[0] !== null || wanted[1] !== null) {
        names = [choose(opened.names, wanted[0], "--old", false),
          choose(opened.names, wanted[1], "--new", false)];
      } else if (!names) {
        if (opened.names.length === 1) refuse("give two files: this one holds one side, " + quote(opened.names[0]));
        refuse(`one file needs two sides whose order is known. It holds: ` +
          `${opened.names.map(quote).join(", ")}. Say which is which with --old NAME --new NAME, or ` +
          "give a second file", "sides", opened.names);
      }
      if (names[0] === names[1]) refuse("--old and --new name the same side", "sides", opened.names);
      sides = names.map((name, i) => guarded(["OLD", "NEW"][i], () => opened.read(name)));
    } else {
      const both = files.map((file, i) => guarded(["OLD", "NEW"][i], () => open(file, grade)));
      sides = both.map((opened, i) => guarded(["OLD", "NEW"][i], () => {
        const option = ["--old", "--new"][i];
        if (opened.names[0] === "") {
          if (wanted[i] !== null) refuse(`the file holds one side, so ${option} does not apply`);
          return opened.read("");
        }
        const side = opened.read(choose(opened.names, wanted[i], option, true));
        return opened.names.length > 1 ? side : {...side, name: null};
      }));
    }
    sides = sides.map((side, i) => ({...side, source: files[files.length === 1 ? 0 : i].text}));
    let plan = null;
    if (options.plan) {
      const bare = file => file.text.replace(/^\uFEFF/, "");
      if (files.some(file => bare(file) === bare(options.plan))) {
        refuse("--plan is one of the two results. The list must come from what was planned, because " +
          "a result cannot show the tests it lost");
      }
      plan = guarded("--plan", () => readPlan(options.plan));
    }
    return align(sides[0], sides[1], plan, options.runs ?? null);
  }
  const compare = (files, options) => describe(prepare(files, options));

  // Runs of one test with a different task or check. Neither side can be compared then.
  const differs = test => !!(test.old.missing["different check"] || test.new.missing["different check"]);
  // The runs that count as JSONL texts for the view of single tasks. Scores have no such view.
  function rows(table) {
    if (table.old.grade !== "pass") return null;
    const tests = new Map(table.tests.map(test => [test.name, test]));
    return ["old", "new"].map((label, i) => table[label].runs.filter(one => {
      const test = tests.get(one.test);
      return test && !differs(test) && (one.grade !== null || one.why === "crashed") &&
        (table.runs === null || one.number <= table.runs[i]);
    }).map(one => JSON.stringify({task_id: one.test, round: one.number,
      outcome: one.grade === null ? "error" : one.grade ? "pass" : "fail"})).join("\n"));
  }

  // --- a document that the command wrote with --json. It is checked for its shape, not recomputed.

  const plain = value => value instanceof Num ? value.value : Array.isArray(value) ? value.map(plain) :
    isObject(value) ? Object.fromEntries(Object.entries(value).map(([key, item]) => [key, plain(item)])) : value;
  const isText = value => typeof value === "string" && value.length <= 4000;
  const isPoint = value => typeof value === "number" && Math.abs(value) <= 100.000001;
  const maybe = check => value => value === null || check(value);
  const listOf = (check, size) => value => Array.isArray(value) &&
    (size === undefined || value.length === size) && value.every(item => check(item));
  const shape = fields => value => isObject(value) &&
    Object.entries(fields).every(([key, check]) => check(get(value, key)));
  const isAnswer = value => shape({answer: word => ["better", "worse", "cannot tell"].includes(word),
    change: listOf(isPoint, 2), range: maybe(listOf(isPoint, 2))})(value) &&
    value.answer === (value.range?.[0] > 100 * TOUCH ? "better" : value.range?.[1] < -100 * TOUCH ? "worse" : "cannot tell");
  const isSide = shape({name: maybe(isText)});
  const isDocument = shape({
    old: isSide, new: isSide,
    arci_version: isText, grade: value => ["pass", "score"].includes(value), plan: shape({tests: Number.isInteger}),
    lines: value => Array.isArray(value) && value.length > 0 && listOf(shape({name: isText, label: isText, shown: listOf(isText, 3)}))(value),
    main: isAnswer, undelivered_as_fail: maybe(isAnswer),
    missing: listOf(shape({test: value => typeof value === "string", side: value => ["old", "new"].includes(value),
      why: value => WHYS.includes(value), runs: Number.isInteger})),
    sentences: shape({headline: isText, notes: listOf(isText), remarks: listOf(isText), answer: isText,
      second: maybe(isText), next: listOf(isText), limits: listOf(isText)}),
  });
  function load(text) {
    let found;
    try {
      found = plain(parseJson(text.replace(/^\uFEFF/, "")));
    } catch {
      return null;
    }
    if (!isObject(found) || typeof get(found, "schema") !== "string" ||
      !found.schema.startsWith("arci-compare/")) return null;
    const says = (text, start, word) => text.startsWith(start + word) && /^[ .,]/.test(text.slice((start + word).length));
    if (found.schema !== "arci-compare/1" || !isDocument(found) ||
      !says(found.sentences.answer, "Answer: ", found.main.answer) ||
      (found.sentences.second !== null && (found.undelivered_as_fail === null ||
        !found.sentences.second.includes(": " + found.undelivered_as_fail.answer)))) {
      refuse("this is not a complete arci-compare/1 file. Write it again with arci compare --json");
    }
    return found;
  }
  function readPlan(file) {
    const text = file.text.replace(/^\uFEFF/, "");
    if (!text.trim()) refuse("the file is empty");
    const suffix = /\.([a-z]+)$/i.exec(file.name || "")?.[1].toLowerCase();
    const names = suffix === "csv" ? rowsOf(text, "csv").map(([, row]) => row.task_id) :
      suffix === "jsonl" || suffix === "ndjson" ? rowsOf(text, "jsonl").map(([, row]) => get(row, "task_id")) :
        text.split(/\r\n|[\n\r\v\f\x1c-\x1e\x85\u2028\u2029]/).map(line => line.trim()).filter(Boolean);
    if (!names.every(name => typeof name === "string" && name.trim())) refuse("every row needs a task_id");
    if (!names.length || names.length > MAX_ROWS) refuse("--plan must name between 1 and 100,000 tests");
    return [...new Set(names)];
  }

  return {Refusal, compare, describe, differs, limits: {maxBytes: MAX_BYTES}, load, lower, prepare, rangeText, rows};
})();
