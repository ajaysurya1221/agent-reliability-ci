// Read-only browser adapter. ARCI itself is the only source of verdicts.
const ArciData = (() => {
  "use strict";

  const limits = Object.freeze({
    maxBytes: 8 * 1024 * 1024, maxPairs: 100000, maxTasks: 10000, maxRounds: 10000,
  });
  const schema = "arci-outcomes/1";
  const isRecord = value => value !== null && typeof value === "object" && !Array.isArray(value);
  const count = value => Number.isSafeInteger(value) && value >= 0;
  const hash = value => typeof value === "string" && /^[0-9a-f]{64}$/.test(value);
  const taskId = id => typeof id === "string" && id.length <= 512 && id.trim() !== "" &&
    !/[\u0000-\u001f\u007f-\u009f\u061c\u200e\u200f\u2028-\u202e\u2066-\u206f\ud800-\udfff\ufffd]/u.test(id);

  function check(ok, message = "Inconsistent ARCI decision. Export the original JSON again.") {
    if (!ok) throw new Error(message);
  }

  function bounded(text, name) {
    check(typeof text === "string", name + " needs a text file.");
    const tooBig = name + " exceeds the 8 MiB file limit.";
    check(text.length <= limits.maxBytes, tooBig);
    if (text.length > limits.maxBytes / 3) {
      let bytes = 0;
      for (const char of text) {
        const cp = char.codePointAt(0);
        bytes += cp < 128 ? 1 : cp < 2048 ? 2 : cp < 65536 ? 3 : 4;
      }
      check(bytes <= limits.maxBytes, tooBig);
    }
    return text.replace(/^\uFEFF/, "");
  }

  // JSON.parse silently takes the last duplicate key and rounds decimal numbers.
  // Scan valid JSON tokens too, so escaped keys and labels such as 1.0 cannot
  // change the pairings relative to the CLI reader. Never echo file contents.
  function parse(source, where, decision = false) {
    let data;
    try {
      data = JSON.parse(source);
    } catch {
      throw new Error(where + " contains invalid JSON." + (decision ? "" : " If the file came from pytest, promptfoo or another tool, open the help below."));
    }
    check(isRecord(data), where + " needs a JSON object.");
    const stack = [];
    let key;
    const tokens = /("(?:[^"\\]|\\.)*")(\s*:)?|[{}[\]]|-?[0-9][0-9.eE+-]*/g;
    for (const [token, quoted, colon] of source.matchAll(tokens)) {
      if (colon) {
        key = JSON.parse(quoted);
        const keys = stack[stack.length - 1];
        check(!keys.has(key), where + " contains a duplicate JSON key.");
        keys.add(key);
      } else if (token === "{" || token === "[") {
        check(stack.length < 16, where + " is nested too deeply.");
        stack.push(new Set());
      } else if (token === "}" || token === "]") {
        stack.pop();
      } else if (!quoted && (decision || (stack.length === 1 && key === "round"))) {
        check(/^\d+$/.test(token), where + " needs plain integer counts and rounds.");
      }
    }
    return data;
  }

  function readRows(text, name) {
    const source = bounded(text, name);
    const tasks = new Map();
    const rounds = new Set();
    let labelled, rows = 0, line = 0;
    for (let start = 0; start < source.length;) {
      const end = source.indexOf("\n", start);
      const raw = source.slice(start, end < 0 ? source.length : end);
      start += raw.length + 1;
      line++;
      // Only the leading BOM removed by bounded() is allowed.
      if (!raw.trim() && !raw.includes("\uFEFF")) continue;
      const where = name + " line " + line;
      check(++rows <= limits.maxPairs, name + " exceeds 100,000 rows.");
      check(raw.length <= 65536, where + " exceeds 65,536 characters.");
      const row = parse(raw, where);
      check(taskId(row.task_id), where + " needs a nonempty task_id of at most 512 characters without control characters.");
      check(["pass", "fail", "error"].includes(row.outcome), where + " needs outcome pass, fail or error.");
      const explicit = Object.hasOwn(row, "round");
      check(labelled === undefined || labelled === explicit, where + " mixes rows with and without round labels.");
      labelled = explicit;
      const round = explicit ? row.round : 1;
      check(count(round) && round >= 1 && round <= limits.maxRounds, where + " needs an integer round from 1 to 10,000.");
      rounds.add(round);
      if (!tasks.has(row.task_id)) tasks.set(row.task_id, new Map());
      check(tasks.size <= limits.maxTasks, name + " exceeds 10,000 tasks.");
      const trials = tasks.get(row.task_id);
      check(!trials.has(round), where + " repeats a task in the same round. Give repeated trials distinct round labels.");
      trials.set(round, row.outcome);
    }
    check(rows > 0, name + " has no outcomes. Supply one JSON object per line.");
    for (let r = 1; r <= rounds.size; r++) {
      check(rounds.has(r), name + " needs consecutive rounds starting at 1.");
    }
    return {tasks, roundCount: rounds.size};
  }

  function emptyCounts() {
    return {
      losses: 0, wins: 0, ties: 0, errors: 0, oldPass: 0, newPass: 0,
      oldMissing: 0, newMissing: 0, oldErrors: 0, newErrors: 0,
    };
  }

  function compare(oldText, newText) {
    const baseline = readRows(oldText, "Old version");
    const candidate = readRows(newText, "New version");
    const {roundCount} = baseline;
    check(roundCount === candidate.roundCount, "The two files cover different rounds. Supply the same rounds on both sides.");
    const ids = new Set([...baseline.tasks.keys(), ...candidate.tasks.keys()]);
    const pairs = ids.size * roundCount;
    check(ids.size <= limits.maxTasks && pairs <= limits.maxPairs,
      "The combined task list exceeds 10,000 tasks or 100,000 task-round pairs.");
    const rounds = Array.from({length: roundCount}, (_, i) => i + 1);
    const totals = emptyCounts();
    const tasks = [...ids].sort().map(id => {
      const old = [], next = [], counts = emptyCounts();
      for (const r of rounds) {
        const a = baseline.tasks.get(id)?.get(r) ?? null;
        const b = candidate.tasks.get(id)?.get(r) ?? null;
        old.push(a);
        next.push(b);
        if (a === null) counts.oldMissing++;
        if (b === null) counts.newMissing++;
        if (a === "error") counts.oldErrors++;
        if (b === "error") counts.newErrors++;
        if (a === "pass") counts.oldPass++;
        if (b === "pass") counts.newPass++;
        if (!a || !b || a === "error" || b === "error") counts.errors++;
        else if (a === b) counts.ties++;
        else if (a === "pass") counts.losses++;
        else counts.wins++;
      }
      for (const key of Object.keys(totals)) totals[key] += counts[key];
      return {id, old, new: next, ...counts};
    });
    return {
      kind: "comparison", taskCount: tasks.length, roundCount, rounds, tasks, pairs, ...totals,
      oldRate: totals.errors ? null : totals.oldPass / pairs,
      newRate: totals.errors ? null : totals.newPass / pairs,
      loss: totals.errors ? null : (totals.losses - totals.wins) / pairs,
    };
  }

  // Only sealed decision records have a fixed set of keys. JSONL observations
  // can carry arbitrary metadata.
  const only = (row, fields) => isRecord(row) && Object.keys(row).every(k => fields.includes(k));
  const validText = s => typeof s === "string" && !/[\ud800-\udfff]/u.test(s);
  const messages = rows => Array.isArray(rows) && rows.every(validText);
  const wealth = s => typeof s === "string" && /^[1-9]\.\d{5}e[+-](?:\d{2}|[1-9]\d{2,6})$/.test(s) &&
    !s.endsWith("e-00");

  // Match the Python writer's Unicode code point order for rule task IDs.
  function before(a, b) {
    for (let i = 0; i < Math.min(a.length, b.length); i++) {
      const difference = a.codePointAt(i) - b.codePointAt(i);
      if (difference) return difference < 0;
    }
    return a.length < b.length;
  }

  function reduced(value) {
    // Inspect score thresholds can use up to 400 digits on either side.
    let [a, b] = value.split("/").map(BigInt);
    while (b) [a, b] = [b, a % b];
    return a === 1n || a === -1n;
  }

  function fraction(value) {
    check(typeof value === "string" && /^[1-9]\d{0,6}\/[1-9]\d{0,6}$/.test(value));
    const [n, d] = value.split("/").map(Number);
    check(n < d && reduced(value));
    return n / d;
  }

  function checkCoverage(doc, supplied) {
    check(Array.isArray(doc.round_digests) && doc.round_digests.length === supplied &&
      doc.round_digests.every((r, i) => only(r, ["round", "outcomes_sha256"]) &&
        r.round === i + 1 && hash(r.outcomes_sha256)));
    check(Array.isArray(doc.inputs));
    const arms = new Map([["baseline", new Set()], ["candidate", new Set()]]);
    const inspectArms = new Set();
    for (const input of doc.inputs) {
      check(only(input, ["arm", "format", "path", "rounds", "sha256"]) &&
        arms.has(input.arm) && hash(input.sha256) && validText(input.path) &&
        ["csv", "jsonl", "junit", "inspect"].includes(input.format) &&
        Array.isArray(input.rounds) && input.rounds.length > 0);
      if (input.arm === "baseline") check(!arms.get("candidate").size);
      if (input.format === "inspect") {
        check(!inspectArms.has(input.arm));
        inspectArms.add(input.arm);
      }
      let last = 0;
      for (const r of input.rounds) {
        check(count(r) && r > last && r <= supplied);
        arms.get(input.arm).add(r);
        last = r;
      }
    }
    for (const rounds of arms.values()) check(rounds.size === supplied);
  }

  function readCounts(row, pairs) {
    check(row.pairs === pairs && only(row.counts, ["minus", "plus", "zero", "errored"]));
    const {minus: losses, plus: wins, zero: ties, errored: errors} = row.counts;
    check([losses, wins, ties, errors].every(count) && losses + wins + ties + errors === pairs);
    return {losses, wins, ties, errors};
  }

  // Cross-check the recorded flags and reason independently of the truncated
  // display scores. An excess of errors takes priority over flags.
  function checkLook(look, rule, errors) {
    const {pass_crossed: pass, block_crossed: block, verdict, reasons} = look;
    check(typeof pass === "boolean" && typeof block === "boolean");
    const overLimit = errors > rule.max_errored_pairs;
    if (verdict === "ERROR") {
      check(overLimit || (pass && block));
    } else {
      check(!overLimit && pass === (verdict === "PASS") && block === (verdict === "BLOCK"));
    }
    const expected = {
      PASS: rule.fixed_before_runs ? "non-inferiority established" : "PASS threshold crossed",
      BLOCK: rule.fixed_before_runs ? "regression established" : "BLOCK threshold crossed",
      INCONCLUSIVE: "no test crossed",
      ERROR: overLimit ? "errored pairs exceed max_errored_pairs" : "both tests crossed",
    };
    check(Array.isArray(reasons) && reasons.length === 1 && reasons[0] === expected[verdict]);
  }

  // Check the record structure and reconcile cumulative and per-task counts.
  // No seal validation, inference, replay or claims about how the data was gathered.
  function inspect(text) {
    const doc = parse(bounded(text, "Decision"), "Decision", true);
    check(doc.schema_version === schema,
      "Only arci-outcomes/1 decision JSON from arci verdict --json is supported.");
    check(only(doc, ["schema_version", "normalisation", "record_sha256", "rule_sha256", "rule",
      "inputs", "rounds_registered", "rounds_supplied", "last_round_evaluated", "round_digests",
      "history", "tasks", "stopped_at_round", "verdict", "exit_code", "reasons", "statements",
      "notices", "previous_sha256"]));
    const {rule, verdict, exit_code: exitCode, last_round_evaluated: roundCount,
      rounds_registered: maxRounds, rounds_supplied: suppliedRounds, record_sha256: seal} = doc;
    check(doc.normalisation === 1 && hash(seal) && count(exitCode) && exitCode <= 3 &&
      ["PASS", "BLOCK", "INCONCLUSIVE", "ERROR"][exitCode] === verdict);
    check(roundCount !== 0, "No rounds were evaluated. Check the original ARCI output.");
    check((doc.previous_sha256 === null || hash(doc.previous_sha256)) &&
      messages(doc.statements) && messages(doc.notices) && messages(doc.reasons) && doc.reasons.length === 1);
    check(only(rule, ["schema_version", "suite_id", "tasks", "alpha", "margin", "stakes",
      "max_rounds", "max_errored_pairs", "fixed_before_runs", "score", "pass_at_least"]) &&
      rule.schema_version === schema && hash(doc.rule_sha256) &&
      typeof rule.suite_id === "string" && /^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$/.test(rule.suite_id) &&
      typeof rule.fixed_before_runs === "boolean" && Array.isArray(rule.tasks));
    check(rule.score == null || (validText(rule.score) && rule.score.length > 0));
    const threshold = rule.pass_at_least;
    check(threshold == null || (typeof threshold === "string" &&
      /^(?:0|-?[1-9]\d{0,399})\/[1-9]\d{0,399}$/.test(threshold) && reduced(threshold)));
    const taskCount = rule.tasks.length;
    check(count(maxRounds) && maxRounds === rule.max_rounds && count(roundCount) &&
      count(suppliedRounds) && roundCount <= suppliedRounds && suppliedRounds <= maxRounds &&
      doc.stopped_at_round === (verdict === "ERROR" ? 0 : roundCount) &&
      (verdict !== "INCONCLUSIVE" || roundCount === suppliedRounds));
    check(taskCount > 0 && taskCount <= limits.maxTasks && maxRounds <= limits.maxRounds &&
      taskCount * maxRounds <= limits.maxPairs, "Decision exceeds the supported task or round limits.");
    check(rule.tasks.every((id, i) => taskId(id) && (!i || before(rule.tasks[i - 1], id))) &&
      Array.isArray(doc.tasks) && doc.tasks.length === taskCount &&
      Array.isArray(doc.history) && doc.history.length === roundCount);
    const alpha = fraction(rule.alpha);
    check(alpha >= 0.000001 && alpha <= 0.5);
    fraction(rule.margin);
    check(count(rule.max_errored_pairs) && rule.max_errored_pairs <= taskCount * maxRounds &&
      Array.isArray(rule.stakes) && rule.stakes.length >= 1 && rule.stakes.length <= 8);
    check(rule.stakes.map(fraction).every((stake, i, all) => !i || stake > all[i - 1]));
    checkCoverage(doc, suppliedRounds);

    const totals = {losses: 0, wins: 0, ties: 0, errors: 0};
    const tasks = doc.tasks.map((task, i) => {
      check(only(task, ["task_id", "pairs", "baseline_successes", "candidate_successes", "counts"]));
      const counts = readCounts(task, roundCount);
      const {task_id: id, baseline_successes: oldPass, candidate_successes: newPass} = task;
      check(rule.tasks[i] === id && count(oldPass) && count(newPass));
      // A tie can contribute one pass on both sides. An errored pair can
      // contribute at most one pass, on either side.
      const a = oldPass - counts.losses, b = newPass - counts.wins;
      check(a >= 0 && b >= 0 && a + b - 2 * Math.min(a, b, counts.ties) <= counts.errors);
      for (const key of Object.keys(totals)) totals[key] += counts[key];
      return {id, oldPass, newPass, ...counts};
    });

    let previous = emptyCounts();
    const history = doc.history.map((look, i) => {
      check(only(look, ["round", "pairs", "counts", "pass_wealth", "block_wealth",
        "pass_crossed", "block_crossed", "verdict", "reasons"]));
      const round = i + 1, pairs = round * taskCount;
      const counts = readCounts(look, pairs);
      const {pass_wealth: passWealth, block_wealth: blockWealth} = look;
      check(look.round === round && wealth(passWealth) && wealth(blockWealth) &&
        look.verdict === (round < roundCount ? "INCONCLUSIVE" : verdict));
      checkLook(look, rule, counts.errors);
      if (round === roundCount) check(doc.reasons[0] === look.reasons[0]);
      for (const key of Object.keys(totals)) {
        check(counts[key] >= previous[key] && counts[key] <= totals[key]);
      }
      previous = counts;
      return {round, pairs, ...counts, passWealth, blockWealth, verdict: look.verdict};
    });
    const descriptive = !rule.fixed_before_runs;
    const limitations = [
      "This viewer reads the recorded decision. It does not verify the seal, replay the data or recompute the test.",
      descriptive
        ? "The rule was written after results existed. This answer describes the runs and has no error guarantee."
        : "The file declares a rule fixed before the runs. The viewer cannot verify timing, independence or grading.",
    ];
    if (suppliedRounds > roundCount) limitations.push("Only the rounds up to the recorded stop count in this answer.");
    return {
      kind: "decision", schema, verdict, exitCode, descriptive, roundCount, maxRounds, suppliedRounds,
      taskCount, pairs: taskCount * roundCount, ...totals, tasks, history,
      margin: rule.margin, alpha: rule.alpha, seal, limitations,
    };
  }

  return Object.freeze({compare, inspect, limits});
})();
