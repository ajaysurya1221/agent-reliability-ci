import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import test from "node:test";
import {runInNewContext} from "node:vm";

const read = path => readFileSync(new URL(path, import.meta.url), "utf8");
const {workload, pricePlans, costMessage, standard, summary} = runInNewContext(
  ["../planner.js", "../investigation.js", "../recheck.js"].map(read).join("\n") + "\nArciRecheck"
);
const all = workload(89);
const sub = workload(3);

test("standard preview rounds up whole rounds and charges exactly one baseline discovery", () => {
  for (const [n, cap, launches, runs] of [
    [89, 5, 11, 979], [3, 134, 269, 807], [1, 400, 801, 801], [200, 2, 5, 1000],
    [400, 1, 3, 1200], [800, 1, 3, 2400], [100_000, 1, 3, 300_000]
  ]) assert.deepEqual({...workload(n)}, {tasks: n, cap, launches, runs});
  for (const n of [0, -2, 2.5, NaN, "3", 100001]) assert.equal(workload(n), null);
  assert.equal((100 * (all.runs - sub.runs) / all.runs).toFixed(2), "17.57");
  // Fewer selected cases can cost more task runs even without overhead.
  assert.ok(workload(399).runs > workload(400).runs);
});

test("at three units per execution the two plans break even at exactly two units per launch", () => {
  const price = overhead => pricePlans(all, sub, {cost: "3", overhead, budget: "2959"});
  assert.deepEqual({...price("2")}, {all: 2959000000n, sub: 2959000000n, budget: 2959000000n});
  assert.match(costMessage(price("2"), "INR"), /₹2,959 \(within budget\).*₹2,959 \(within budget\)/);
  const cheaper = price("1.999999"), dearer = price("2.000001");
  assert.equal(cheaper.all - cheaper.sub, 258n);
  assert.equal(dearer.sub - dearer.all, 258n);
  assert.match(costMessage(cheaper, "USD"), /US\$0\.000258 less/);
  assert.match(costMessage(dearer, "USD"), /US\$0\.000258 more/);
  assert.match(costMessage(dearer, "USD"), /over budget/);
  assert.equal(price("0").sub, 2421000000n);
});

test("unknown cost is distinct from free and affordability is checked in millionths", () => {
  const quote = (cost, overhead, budget = "") => pricePlans(all, sub, {cost, overhead, budget});
  assert.equal(quote("", "0"), null);
  assert.equal(quote("0", "0").budget, null);
  assert.deepEqual({...quote("0", "0", "0")}, {all: 0n, sub: 0n, budget: 0n});
  assert.match(costMessage(quote(".000001", "0", ".000807"), "USD"), /over budget.*within budget/);
  assert.equal(quote("9000000000.123456", "0").sub, 9000000000123456n * 807n);
  for (const args of [["", "2"], ["0", ""], ["", "0", "1"], ["-1", "0"], ["1e2", "1"],
    ["1", "-2"], ["0", "0", "-5"], [".0000001", "0"], ["9007199254.740992", "0"]]) {
    assert.ok(quote(...args).error);
  }
});

test("standard projection uses validated numeric scenarios and only feasible agreement values", () => {
  const input = {tasks: "3", caps: "027, 134", baseline: "90", candidate: "80", agreement: "", margin: "10"};
  assert.equal(standard(input).command,
    "arci plan change --tasks 3 --baseline-rate 9/10 --candidate-rate 4/5 --margin 1/10 --max-rounds 27,134");
  for (const [agreement, spelling] of [["70", "7/10"], ["90", "9/10"]]) {
    assert.ok(standard({...input, agreement}).command.includes("--agreement " + spelling));
  }
  for (const edit of [{agreement: "69.9999"}, {agreement: "90.0001"}, {candidate: "-1"}, {baseline: "100.1"},
    {margin: "0"}, {margin: "0.0085"}, {margin: "100"}, {margin: "5\n--pilot secret"}, {candidate: ""}, {caps: "1,2,1"},
    {caps: "0"}, {caps: "33334"}, {caps: "2; whoami"}, {tasks: "3 name"}, {tasks: "0"}]) {
    const result = standard({...input, ...edit});
    assert.ok(result.error);
    assert.equal(result.command, undefined);
  }
  assert.ok(standard({...input, baseline: "0", candidate: "0", agreement: "100"}).command);
  assert.match(standard({...input, margin:"0.0086"}).command, /--margin 43\/500000 /);
  assert.ok(standard({...input, baseline: "0", candidate: "100", agreement: "0"}).command);
});

test("summary is rebuilt from live scope and comparison counts alone", () => {
  const data = runInNewContext(read("../data.js") + "\nArciData");
  const c = data.compare(...["opus-4.6", "gpt-5.4"].map(name =>
    read("../../examples/terminal_bench/forge-" + name + ".jsonl")));
  const text = summary(c, 3);
  assert.match(text, /89 tasks compared. 24 task scores changed./);
  assert.match(text, /13 declined, 11 improved/);
  assert.match(text, /3 previously successful tasks/);
  assert.match(text, /10 observed differences/);
  assert.match(text, /Selected tasks: 3\n- Maximum command launches: 269\n- Maximum task executions: 807/);
  assert.match(summary(c, 1), /Selected tasks: 1\n- Maximum command launches: 801/);
  assert.doesNotMatch(text, /windows|dna-|raman|https|₹|US\$/);
  const row = outcome => JSON.stringify({task_id: "secret-task-file", outcome, note: "private-credential"});
  const privateCase = data.compare(row("pass"), row("fail"));
  const handoff = summary(privateCase, 1);
  assert.match(handoff, /1 observed difference is/);
  assert.doesNotMatch(handoff, /secret|private|credential/);
  assert.equal(summary(privateCase, 2), "");
  assert.equal(summary(data.compare(row("pass"), row("error")), 1), "");
  assert.equal(summary(c, 0), "");
  assert.equal(summary(null, 1), "");
});
