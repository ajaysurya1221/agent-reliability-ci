import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import test from "node:test";
import {runInNewContext} from "node:vm";

// No document, storage, URL builder or network in this context.
const read = path => readFileSync(new URL(path, import.meta.url), "utf8");
const {plan, suggest, guidance, policy} = runInNewContext([read("../planner.js"), read("../switch-plans.js"), "SwitchPlans"].join("\n"));
const example = {tasks: "96", differ: "10", loss: "3", block: "1", pass: "2", target: "80", caps: "5,10,11"};

test("target search is distinguished from the loss being simulated", () => {
  assert.match(guidance(plan({...example, loss: "0"})), /how often it says ship with your 80%/);
  assert.match(guidance(plan({...example, loss: "1"})), /stop would be a wrong answer/);
  assert.match(guidance(plan({...example, loss: "1.5"})), /ship and stop are both allowed/);
  assert.match(guidance(plan({...example, loss: "2"})), /ship would be a wrong answer/);
  assert.match(guidance(plan(example)), /looks for the drops that reach your target for stop/);
});

test("CI requires an explicit listed cap, suppresses unaffordable choices and only includes validated settings", () => {
  const priced = plan({...example, budget: "215", price: "0.1"});
  const caps = [5,10,11];
  for (const choice of [0, 7, 11, undefined, "5", "5\n    run: injected"]) {
    assert.equal(policy(priced, caps, choice), "");
  }
  assert.equal(policy(plan({...example, block: "bad"}), caps, 10), "");
  const step = policy(priced, caps, 10);
  assert.match(step, /agent-reliability-ci@[0-9a-f]{40} # v3\.17\.0\n/);
  for (const term of ["max-rounds: '10'", "block-above: '1\/100'", "pass-below: '1\/50'",
    "allow-inconclusive: 'false'", "redact-task-ids: 'true'", "upload-evidence: 'false'"]) {
    assert.ok(step.includes(term));
  }
  assert.equal(step.match(/\{out\}/g).length, 2);
  assert.doesNotMatch(step, /215|injected|task_id:/);
});

test("the 2-point example reproduces the planner command without predicting a verdict", () => {
  assert.deepEqual({...suggest(2)}, {block: "1", pass: "2"});
  const result = plan(example);
  assert.equal(result.command, "arci plan change --rule interval --tasks 96 --max-rounds 5,10,11 " +
    "--differ 1/10 --loss 3/100 --block-above 1/100 --pass-below 1/50 --target-probability 4/5");
  assert.equal(result.runs, 2208);
  assert.equal(result.largest, 11);
  assert.equal(result.cost, null);
  assert.equal(result.affordable, null);
  assert.equal(result.verdict, undefined);
});

test("suggested limits fit the interval grid and never round break-even upward", () => {
  for (const n of [null, NaN, Infinity, -1, 0, .1, .499999, 100, 101]) {
    assert.ok(suggest(n).error, String(n));
  }
  for (const n of [-1, 0]) assert.match(suggest(n).error, /^No limit for ship fits/);
  assert.deepEqual({...suggest(.5)}, {block: "0", pass: "0.5"});
  for (let step = 1; step < 200; step++) {
    const points = step / 2 + .499999;
    const limits = suggest(points);
    assert.equal(Number(limits.pass), step / 2);
    assert.ok(Number(limits.block) < Number(limits.pass));
    assert.ok(plan({...example, ...limits}).command);
  }
});

test("a rounded display cannot authorize a PASS limit above the exact affordability ceiling", () => {
  // The exact break-even lies just below the nominal 2-point grid mark.
  assert.deepEqual({...suggest(2, 1.5)}, {block:"0.5", pass:"1.5"});
  assert.match(suggest(.5, 0).error, /default rule with one limit/);
  const refused = plan(example, 1.5);
  assert.match(refused.error, /more loss/);
  assert.deepEqual(Array.from(refused.faults, fault => [fault.field, fault.note]), [["pass", "This group can afford at most 1.5."]]);
  assert.equal(refused.command, undefined);
  assert.equal(policy(refused, [5,10,11], 11), "");
  assert.ok(plan({...example, pass:"1.5"}, 1.5).command);
  for (const floor of [0, -1, NaN]) {
    assert.ok(plan({...example, block:"0", pass:"0.5"}, floor).error);
  }
});

test("even an exact calculator match stays local and ignores private identifiers", () => {
  const result = plan({...example, block: "2", pass: "5", caps: "3,5,10,20,30", category: "private queue"});
  assert.equal(result.url, null);
  assert.ok(result.command);
  assert.doesNotMatch(JSON.stringify(result), /private queue|https?:/);
  const unchanged = plan({...example, differ: "0", loss: "0", target: "90"});
  assert.match(unchanged.command, /--differ 0 --loss 0 /);
  assert.doesNotMatch(unchanged.command, /--target-probability/);
});

test("affordability counts discovery separately for each group and does not imply feasibility", () => {
  const priced = {...example, caps: "5,11,10", budget: "220.80", price: ".1"};
  const result = plan(priced);
  assert.equal(result.runs, 2208);
  assert.equal(result.cost, 220.8);
  assert.equal(result.affordable, 11);
  assert.equal(plan({...priced, budget: "220.799999"}).affordable, 10);
  assert.equal(plan({...priced, budget: "0"}).affordable, 0);
  const small = plan({...priced, tasks: "4", price: "", budget: ""});
  assert.equal(small.runs, 92);
  assert.equal(small.cost, null);
  assert.equal(small.affordable, null);
  const tooPrecise = plan({...priced, price: "0.0000001"});
  assert.match(tooPrecise.error, /six decimal places/);
  assert.doesNotMatch(tooPrecise.error, /[₹$]/);
});

test("a wrong budget is named even while other settings are missing", () => {
  const faults = Array.from(plan({...example, differ: "", budget: "-3", price: "-1"}).faults, ({field}) => field);
  assert.deepEqual(faults, ["differ", "budget", "price"]);
});

test("missing noise, invalid settings or incomplete pricing do not yield a command", () => {
  for (const edits of [{differ: ""}, {differ: undefined}, {differ: "98"}, {tasks: "0"}, {tasks: "10000"},
    {caps: "5,5"}, {caps: "1,2 && whoami"}, {pass: "1.1"}, {pass: "1"}, {target: "100.01"},
    {budget: "2"}, {price: ".1"}, {price: "0", budget: "4"}, {budget: "-1", price: ".2"}]) {
    const result = plan({...example, ...edits});
    assert.ok(result.error, JSON.stringify(edits));
    assert.equal(result.command, undefined);
  }
});
