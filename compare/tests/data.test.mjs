import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import test from "node:test";
import {runInNewContext} from "node:vm";

const read = path => readFileSync(new URL(path, import.meta.url), "utf8");
const {compare, inspect, limits} = runInNewContext(read("../data.js") + "\nArciData");
const oldFile = read("../../examples/terminal_bench/forge-opus-4.6.jsonl");
const newFile = read("../../examples/terminal_bench/forge-gpt-5.4.jsonl");
const recorded = read("../fixture/decision.json");
const row = (task_id, outcome = "pass", round) => JSON.stringify({task_id, outcome, round});
const lines = (...rows) => rows.join("\n");
const id = "private-id";
const plain = row(id);

function editDecision(update) {
  const data = JSON.parse(recorded);
  update(data);
  return JSON.stringify(data);
}

test("all Terminal-Bench pairs differ from the prefix evaluated by the CLI", () => {
  const c = compare(oldFile, newFile);
  assert.equal(c.kind, "comparison");
  assert.equal("verdict" in c, false);
  assert.deepEqual([c.taskCount, c.roundCount, c.pairs], [89, 5, 445]);
  assert.deepEqual([c.oldPass, c.newPass, c.losses, c.wins, c.ties, c.errors], [364, 364, 27, 27, 391, 0]);
  assert.deepEqual([c.oldRate, c.newRate, c.loss], [364 / 445, 364 / 445, 0]);
  const groups = [-1, 1, 0].map(sign => c.tasks.filter(t => Math.sign(t.newPass - t.oldPass) === sign).length);
  assert.deepEqual(groups, [13, 11, 65]);

  const d = inspect(recorded);
  assert.deepEqual([d.kind, d.schema, d.verdict, d.exitCode, d.descriptive],
    ["decision", "arci-outcomes/1", "PASS", 0, true]);
  assert.deepEqual([d.margin, d.alpha, d.maxRounds, d.suppliedRounds, d.roundCount], ["1/10", "1/20", 5, 5, 2]);
  assert.deepEqual([d.taskCount, d.pairs, d.losses, d.wins, d.ties, d.errors], [89, 178, 11, 10, 157, 0]);
  assert.deepEqual(Array.from(d.history, h => [h.round, h.pairs, h.losses, h.wins, h.ties, h.verdict]),
    [[1, 89, 6, 5, 78, "INCONCLUSIVE"], [2, 178, 11, 10, 157, "PASS"]]);
  assert.equal(d.history[1].passWealth, "1.62201e+02");
  assert.equal(d.history[1].blockWealth, "5.91786e-03");
  assert.match(d.limitations.join(" "), /no error guarantee/);
  assert.match(d.limitations.join(" "), /does not verify/);
  assert.equal(d.seal, JSON.parse(recorded).record_sha256);
  for (const task of d.tasks) {
    const all = c.tasks.find(t => t.id === task.id);
    assert.equal(task.oldPass, all.old.slice(0, 2).filter(x => x === "pass").length);
    assert.equal(task.newPass, all.new.slice(0, 2).filter(x => x === "pass").length);
  }
});

test("order, BOM and blank lines do not change the pairing", () => {
  const c = compare("\uFEFF" + lines(row("x", "fail", 2), "", row("x", "pass", 1)),
    row("x", "fail", 1) + "\r\n" + row("x", "fail", 2));
  assert.deepEqual([...c.rounds], [1, 2]);
  assert.deepEqual([...c.tasks[0].old], ["pass", "fail"]);
  assert.deepEqual([...c.tasks[0].new], ["fail", "fail"]);
  assert.deepEqual([c.loss, c.losses, c.wins, c.ties], [0.5, 1, 0, 1]);
  assert.equal(compare(row("x", "fail"), row("x", "pass", 1)).loss, -1);
});

test("opaque ids never become object properties and metadata stays out of the result", () => {
  const ids = ["__proto__", "constructor", "toString", " abc", "abc", "🧪", '<b>"x"</b>'];
  const text = ids.map(task_id => JSON.stringify({task_id, outcome: "pass",
    reader: "harbor/1", extra: {note: 'private \"}: {', values: [false, 1.5], round: 2.5}})).join("\n");
  const c = compare(text, text);
  assert.deepEqual(Array.from(c.tasks, t => t.id), ids.sort());
  assert.doesNotMatch(JSON.stringify(c), /private/);
});

test("missing and errored outcomes do not imply losses, ties or usable rates", () => {
  const c = compare(lines(row("a"), row("b", "error"), row("c", "error"), row("d", "fail")),
    lines(row("e"), row("b", "error"), row("c"), row("d", "fail")));
  assert.deepEqual([c.taskCount, c.pairs, c.errors, c.losses, c.wins, c.ties], [5, 5, 4, 0, 0, 1]);
  assert.deepEqual([c.oldMissing, c.newMissing, c.oldErrors, c.newErrors], [1, 1, 2, 1]);
  assert.deepEqual([c.oldRate, c.newRate, c.loss], [null, null, null]);
  assert.deepEqual([...c.tasks[0].new], [null]);
  assert.deepEqual([...c.tasks[2].old], ["error"]);
  const disjoint = compare(row("a"), row("b"));
  assert.deepEqual([disjoint.pairs, disjoint.errors, disjoint.loss], [2, 2, null]);
});

test("reject duplicate identities, mixed labels, skipped and conflicting rounds", () => {
  const first = row(id, "pass", 1);
  assert.throws(() => compare(lines(plain, plain), plain), /repeats a task/);
  assert.throws(() => compare(lines(first, first), plain), /repeats a task/);
  assert.throws(() => compare(plain, lines(first, plain)), /mixes/);
  assert.throws(() => compare(lines(first, row(id, "pass", 3)), plain), /consecutive/);
  assert.throws(() => compare(plain, lines(first, row(id, "pass", 2))), /different rounds/);
  for (const token of ["1.0", "1e0", "0", "-1", "true", "null", '"1"', "10001", "9007199254740993"]) {
    assert.throws(() => compare(first.replace('"round":1', '"round":' + token), plain), /round/);
  }
});

test("malformed input and escaped duplicate keys produce safe, contextual messages", () => {
  for (const bad of [
    "", " ", "[{}]", "null", "{}", plain.slice(0, -1), row(""), row(" "), row(42),
    "\uFEFF\uFEFF" + plain, plain + "\n\uFEFF",
    row("x\u202ey"), row("x\ud800"), row("x".repeat(513)), row(id, "PASS"), row(id, null),
    '{"task_id":"private-id","outcome":"fail","out\\u0063ome":"pass"}',
    '{"task_id":"private-id","outcome":"fail","x":{"a":1,"a":2}}',
    '{"x":' + "[".repeat(20) + "]".repeat(20) + "}",
  ]) {
    assert.throws(() => compare(plain, bad), error => {
      assert.match(error.message, /New version/);
      assert.doesNotMatch(error.message, /private-id/);
      return true;
    });
  }
});

test("size limits apply before materialising a sparse task by round grid", () => {
  assert.throws(() => inspect("a".repeat(limits.maxBytes + 1)), /8 MiB/);
  assert.throws(() => compare("€".repeat(Math.ceil(limits.maxBytes / 3)), plain), /8 MiB/);
  assert.throws(() => compare(row("x".repeat(65536)), plain), /65,536/);
  const sparse = Array.from({length: 317}, (_, i) => row(String(i), "pass", i + 1)).join("\n");
  assert.throws(() => compare(sparse, sparse), /100,000/);
});

test("the viewer declines unsupported records and contradictory history", () => {
  assert.throws(() => inspect(plain), /arci-outcomes/);
  assert.throws(() => inspect(editDecision(d => { d.last_round_evaluated = 0; })), /No rounds/);
  for (const mutate of [
    d => { d.exit_code = 1; }, d => { d.rule.fixed_before_runs = "false"; },
    d => { d.rule.margin = "10/100"; }, d => { d.rule.alpha = "1/0"; },
    d => { d.record_sha256 = "x"; }, d => { d.rule.tasks.pop(); },
    d => { d.inputs[1].rounds.pop(); }, d => { d.round_digests.reverse(); },
    d => { d.tasks[0].baseline_successes++; }, d => { d.tasks[1] = null; },
    d => { d.history[0].verdict = "PASS"; }, d => { d.history[1].pass_crossed = false; },
    d => { d.history[1].pairs++; }, d => { d.history[1].counts.minus++; },
    d => { d.history[1].pass_wealth = "<img>"; }, d => { d.stopped_at_round = 3; },
  ]) assert.throws(() => inspect(editDecision(mutate)), /ARCI decision/);
});

test("the viewer rejects unknown or malformed decision fields without echoing metadata", () => {
  for (const select of [
    d => d, d => d.rule, d => d.inputs[0], d => d.round_digests[0],
    d => d.tasks[0], d => d.tasks[0].counts, d => d.history[0], d => d.history[0].counts,
  ]) {
    assert.throws(() => inspect(editDecision(d => { select(d)[id] = true; })), /ARCI decision/);
  }
  for (const mutate of [
    d => { delete d.rule.suite_id; }, d => { d.rule.suite_id = "not a suite"; },
    d => { d.rule.score = ""; }, d => { d.rule.score = [id]; },
    d => { d.previous_sha256 = id; }, d => { d.notices = id; },
    d => { d.statements = [{note: id}]; }, d => { delete d.reasons; },
    d => { d.inputs[0].path = [id]; }, d => { d.inputs[1].format = "yaml"; },
    d => { d.inputs.reverse(); },
    d => { d.inputs[0].format = "inspect"; d.inputs.unshift(d.inputs[0]); },
    d => { d.rule.tasks.reverse(); d.tasks.reverse(); },
    d => { d.history[0].pass_wealth = "1.00000e-00"; },
    d => { d.history[0].block_wealth = "1.00000e+001"; },
  ]) {
    assert.throws(() => inspect(editDecision(mutate)), error => {
      assert.match(error.message, /ARCI decision/);
      assert.doesNotMatch(error.message, /private-id/);
      return true;
    });
  }
});

test("optional Inspect thresholds use signed reduced fractions and task order uses Unicode code points", () => {
  for (const bad of [false, "-0/1", "1.5", "0/2", "01/2", "-2/4", "+1/2", "1/0", "1".repeat(401) + "/3"]) {
    assert.throws(() => inspect(editDecision(d => { d.rule.pass_at_least = bad; })), /ARCI decision/);
  }
  for (const threshold of ["0/1", "-3/2", "9".repeat(400) + "/2"]) {
    const result = inspect(editDecision(d => {
      d.rule.pass_at_least = threshold;
      d.rule.score = id;
      d.inputs[0].format = d.inputs[1].format = "inspect";
      d.previous_sha256 = "a".repeat(64);
      for (const [offset, name] of [[2, "\ue000"], [1, "🧪"]]) {
        d.rule.tasks[d.rule.tasks.length - offset] = d.tasks.at(-offset).task_id = name;
      }
    }));
    assert.doesNotMatch(JSON.stringify(result), /private-id/);
  }
  assert.doesNotThrow(() => inspect(editDecision(d => { delete d.rule.score; delete d.rule.pass_at_least; })));
});

test("reasons agree with the declaration, each recorded crossing and the last round", () => {
  for (const mutate of [
    d => { d.reasons = ["no test crossed"]; },
    d => { d.history[0].reasons = []; },
    d => { d.history[1].reasons = d.reasons = ["BLOCK threshold crossed"]; },
    d => { d.rule.fixed_before_runs = true; },
    d => { d.history[1].reasons = d.reasons = ["PASS threshold crossed", "extra"]; },
    d => {
      d.verdict = d.history[1].verdict = "ERROR";
      d.reasons = d.history[1].reasons = ["both tests crossed"];
      d.exit_code = 3;
      d.stopped_at_round = 0;
    },
  ]) assert.throws(() => inspect(editDecision(mutate)), /ARCI decision/);
});

test("exceeding the error cap takes priority over recorded crossings", () => {
  const withError = d => {
    d.rule.max_errored_pairs = 0;
    d.tasks[0].candidate_successes--;
    for (const row of [d.tasks[0], d.history[1]]) {
      row.counts.zero--;
      row.counts.errored++;
    }
  };
  assert.throws(() => inspect(editDecision(withError)), /ARCI decision/);
  const result = inspect(editDecision(d => {
    withError(d);
    d.verdict = d.history[1].verdict = "ERROR";
    d.reasons = d.history[1].reasons = ["errored pairs exceed max_errored_pairs"];
    d.exit_code = 3;
    d.stopped_at_round = 0;
  }));
  assert.deepEqual([result.verdict, result.errors], ["ERROR", 1]);
});

test("a declared advance rule remains unverified and local file paths stay private", () => {
  const result = inspect(editDecision(d => {
    d.rule.fixed_before_runs = true;
    d.reasons = d.history[1].reasons = ["non-inferiority established"];
    d.inputs[0].path = "private-id";
    d.record_sha256 = "0".repeat(64);
  }));
  assert.equal(result.descriptive, false);
  assert.match(result.limitations.join(" "), /cannot verify/);
  assert.doesNotMatch(JSON.stringify(result), /private-id/);
});

test("the viewer reads other recorded statuses without computing them from the scores", () => {
  // Shape-only variants deliberately retain the original seal. The viewer
  // must never present these records as having passed integrity checks.
  for (const [verdict, code, reason] of [
    ["BLOCK", 1, "BLOCK threshold crossed"], ["INCONCLUSIVE", 2, "no test crossed"], ["ERROR", 3, "both tests crossed"],
  ]) {
    const result = inspect(editDecision(d => {
      const last = d.history[1];
      d.verdict = last.verdict = verdict;
      d.reasons = last.reasons = [reason];
      d.exit_code = code;
      last.pass_crossed = verdict === "ERROR";
      last.block_crossed = verdict !== "INCONCLUSIVE";
      if (verdict === "ERROR") d.stopped_at_round = 0;
      if (verdict === "INCONCLUSIVE") {
        d.rounds_supplied = 2;
        d.round_digests.length = 2;
        for (const input of d.inputs) input.rounds.length = 2;
      }
    }));
    assert.deepEqual([result.verdict, result.exitCode], [verdict, code]);
    assert.match(result.limitations.join(" "), /does not verify/);
  }
});
