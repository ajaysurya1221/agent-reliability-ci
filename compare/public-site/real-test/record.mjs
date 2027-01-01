// The recorded test behind the home page, read from the files in this repository.
// The build stops here if the words on the page and the recording disagree.
import assert from "node:assert/strict";
import {readdirSync} from "node:fs";
import {read} from "../shell.mjs";

const lines = file => read("../../" + file).trimEnd().split("\n");
const sum = a => a.reduce((s, x) => s + x, 0);
export const conditions = ["clean", "empty_result", "tool_error_once", "tool_timeout"];
const tasks = lines("examples/langchain_quickstart/tasks.jsonl").map(line => JSON.parse(line));
export const ids = tasks.flatMap(task => conditions.map(c => task.id + "/" + c)).sort();
assert.equal(ids.length, 96);
assert.deepEqual(ids, tasks.flatMap(task => conditions.map(c => task.id + "/" + c)), "Tasks and conditions are in reading order");

// Per round: new version minus old version for each of the 96 checks. "-" lost, "0" tied, "+" won.
function differences(run, rounds) {
  const passed = {};
  for (const side of ["baseline", "candidate"]) {
    const [head, ...rows] = lines(`examples/outcomes/order-desk/run-${run}/${side}.csv`);
    assert.equal(head, "task_id,outcome,round");
    assert.equal(rows.length, 96 * rounds);
    for (const row of rows) {
      const [id, outcome, round] = row.split(",");
      assert(["pass", "fail"].includes(outcome) && ids.includes(id), row);
      passed[[side, round, id]] = outcome === "pass" ? 1 : 0;
    }
  }
  return Array.from({length:rounds}, (_, r) => ids.map(id => {
    const change = passed[["candidate", r + 1, id]] - passed[["baseline", r + 1, id]];
    assert(!Number.isNaN(change), id);
    return "-0+"[change + 1];
  }).join(""));
}

// The tool calls of the 26 checks that broke, from the full journal of the first test.
function failures() {
  const folder = "docs/results/order-desk-study/run-1/", [name] = readdirSync(new URL("../../../" + folder, import.meta.url));
  const trials = lines(folder + name + "/trials.jsonl").map(line => JSON.parse(line));
  const find = (arm, id) => trials.find(t => t.arm === arm && t.task_id + "/" + t.condition_id === id);
  // The models name the arguments in any order. The page shows them in the order of the tool's own definition.
  const named = Object.fromEntries([...read("../../examples/langchain_quickstart/tools.py").matchAll(/^    def (\w+)\((\w.*?)\) ->/gm)]
    .map(([, tool, list]) => [tool, list.split(", ").map(argument => argument.split(":")[0])]));
  // [tool, arguments, worked, what came back, was this our planted fault]
  function steps(trial) {
    const calls = [];
    for (const {kind, payload} of trial.events) {
      if (kind === "tool_start") {
        assert.deepEqual(Object.keys(payload.arguments).sort(), [...named[payload.tool]].sort(), trial.trial_id);
        calls.push([payload.tool, named[payload.tool].map(name => payload.arguments[name])]);
      }
      if (kind === "tool_finish") {
        const value = payload.value;
        calls.at(-1).push(payload.ok ? 1 : 0, value && typeof value === "object" ? [value.sku, value.total_cents] : value ?? null, conditions.includes(payload.injected_by) ? 1 : 0);
      }
    }
    assert(calls.every(call => call.length === 5), trial.trial_id);
    return calls;
  }
  const seconds = trial => Math.round(trial.usage.wall_seconds * 10) / 10;
  return ids.flatMap((id, i) => {
    const before = find("baseline", id), after = find("candidate", id);
    assert.equal(before.outcome, "PASS", id);
    return after.outcome === "PASS" ? [] : [[i, steps(before), steps(after), seconds(before), seconds(after), after.termination === "completed" ? 1 : 0]];
  });
}

export const data = {ask:tasks.map(t => t.input), first:differences(1, 1), again:differences(2, 5), fails:failures()};

// Every number written in the copy.
const lost = rounds => sum(rounds.map(r => [...r].filter(c => c === "-").length));
assert.equal(tasks.length, 24);
assert(!/\+/.test(data.first.join("") + data.again.join("")), "The old version passed every check in both tests");
assert.equal(lost(data.first), 26); assert.equal(96 - 26, 70); assert.equal(Math.round(26 / 96 * 100), 27);
assert.equal(lost(data.again), 52); assert.equal(480 - 52, 428); assert.equal((52 / 480 * 100).toFixed(1), "10.8");
assert.deepEqual(data.fails.map(f => f[0]), [...data.first[0]].flatMap((c, i) => c === "-" ? [i] : []));
assert.deepEqual(data.fails.flatMap(f => [f[1], f[2]].flat()).filter(call => call[0] === "issue_refund").map(call => call[1])[0], ["ORD-101", 12841]);
assert.deepEqual(["check_stock", "issue_refund", "add_note"].map(tool => data.fails.filter(f => f[2].at(-1)[0] === tool).length), [23, 2, 1]);
