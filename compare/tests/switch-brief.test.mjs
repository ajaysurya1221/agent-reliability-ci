import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import test from "node:test";
import {runInNewContext} from "node:vm";

const scripts = ["planner", "switch-plans", "switch-math", "switch-brief"].map(name =>
  readFileSync(new URL("../" + name + ".js", import.meta.url), "utf8"));
const {SwitchBrief: brief, SwitchMath: math, SwitchPlans: plans} = runInNewContext(
  [...scripts, "({SwitchBrief, SwitchMath, SwitchPlans})"].join("\n")
);

const comparison = {
  errors: 0, roundCount: 3, taskCount: 3, pairs: 9,
  tasks: [
    {id: "private-A", oldPass: 3, newPass: 2},
    {id: "private-B", oldPass: 1, newPass: 3},
    {id: "private-C", oldPass: 2, newPass: 2},
  ],
};

test("each task contributes all rounds to its assigned group, then production volume sets the weights", () => {
  const totals = brief.groups(comparison, [1, 0, 1], 2);
  assert.deepEqual(Array.from(totals, row => ({...row})), [
    {oldPass: 1, newPass: 3, trials: 3}, {oldPass: 5, newPass: 4, trials: 6},
  ]);
  const estimate = volumes => math.compute({
    current: 2, candidate: 1,
    groups: totals.map((counts, i) => ({...counts, volume: volumes[i], failure: 12, critical: false})),
  });
  const adverse = estimate([3, 60]);
  assert.equal(adverse.oldRate, 5100 / 63);
  assert.equal(adverse.newRate, 4300 / 63);
  assert.equal(adverse.net, -33);
  assert.equal(estimate([60, 3]).net, 537);
  const exported = brief.markdown(brief.report(adverse, "USD", "Private runs · 3 tasks × 3 rounds"));
  assert.doesNotMatch(exported, /private-[A-C]|https?:/i);
  assert.match(exported, /−\$33/);
});

test("incomplete data, missing assignments and invalid indices cannot enter the projection", () => {
  assert.equal(brief.groups(null, [], 1), null);
  assert.equal(brief.groups({...comparison, errors: 1}, [0, 0, 0], 1), null);
  for (const assignment of [null, [0, 1], [0, 1, 0, 1], [1, 2, 0], [0, -1, 1], [0, .5, 1],
    [0, "1", 1], [0, "constructor", 1], Array(3)]) {
    assert.equal(brief.groups(comparison, assignment, 2), null);
  }
  for (const count of [0, 1.5, 21, "2"]) {
    assert.equal(brief.groups(comparison, [0, 0, 0], count), null);
  }
  const empty = brief.groups(comparison, [0, 0, 0], 2);
  assert.equal(empty[1].trials, 0);
  const groups = empty.map(counts => ({...counts, volume: 100, failure: 1, critical: false}));
  assert.ok(math.compute({current: 1, candidate: 0, groups}).error);
});

test("the three editable examples cover hidden cost, mandatory failures and resilient savings", () => {
  for (const [source, unit, gross, net, critical, action] of [
    ["support", "INR", 100000, -96000, false, "Hold the switch"],
    ["invoices", "USD", 2500, 2300, true, "Hold the switch"],
    ["coding", "USD", 10850, 10050, false, "Test the switch"],
  ]) {
    const scenario = brief.scenario(source);
    const result = math.compute({...scenario, groups: scenario.rows});
    assert.equal(scenario.unit, unit);
    assert.equal(result.gross, gross);
    assert.equal(result.net, net);
    assert.equal(result.critical, critical);
    assert.equal(brief.decision(result)[0], action);
    scenario.rows[0].name = "private edit";
    assert.notEqual(brief.scenario(source).rows[0].name, "private edit");
  }
  const blank = brief.scenario("blank");
  assert.ok(math.compute({...blank, groups: blank.rows}).error);
});

test("zero net holds, and a positive base case with zero downside needs verification", () => {
  const groups = [brief.row("private", 100, 50, 99, 97)];
  const even = math.compute({current: 2, candidate: 1, groups});
  assert.equal(even.net, 0);
  assert.equal(brief.decision(even)[0], "Hold the switch");
  for (const current of [2.2, 2.5]) {
    const marginal = math.compute({current, candidate: 1, groups});
    assert.ok(marginal.net > 0 && marginal.lowNet <= 0);
    assert.equal(brief.decision(marginal)[0], "Test the assumptions");
  }
});

const settings = {tasks: "96", differ: "10", loss: "3", block: "1", pass: "2", target: "80", caps: "5,10,11"};
function report(fields) {
  const scenario = brief.scenario("support");
  scenario.rows[0].name = "private-A\n![leak](https://example.org/image)";
  const result = math.compute({...scenario, groups: scenario.rows});
  const planning = fields && {
    index: 0, plan: plans.plan(fields), price: Number(fields.price),
    budget: Number(fields.budget), target: Number(fields.target),
  };
  const sections = brief.report(result, scenario.unit, "Manual scenario", planning);
  const markdown = brief.markdown(sections);
  for (const text of [JSON.stringify(sections), markdown]) {
    assert.doesNotMatch(text, /private-|Billing|https?:|undefined|NaN|Infinity/i);
    assert.match(text, /Group 1/);
    assert.match(text, /Group 2/);
    assert.match(text, /−₹96,000/);
  }
  return markdown;
}

test("the overall tipping point includes all groups, not just the price drop on one task", () => {
  const scenario = brief.scenario("support");
  const result = math.compute({...scenario, groups: scenario.rows});
  const pivot = brief.tippingPoint(result, "INR");
  assert.equal(pivot.index, 1);
  assert.match(pivot.detail, /₹260 per failure/);
  assert.match(report(), /Group 2 .*₹260/);
  for (const row of scenario.rows) row.newRate = row.oldRate;
  assert.equal(brief.tippingPoint(math.compute({...scenario, groups: scenario.rows}), "INR"), null);
});

test("private exports retain quantities and anonymize labels with or without a priced plan", () => {
  assert.doesNotMatch(report(), /arci plan change/);
  const priced = report({...settings, price: ".1", budget: "215"});
  assert.match(priced, /₹215/);
  assert.match(priced, /₹220\.8/);
  assert.match(priced, /10 rounds/);
  assert.match(priced, /2,208/);
  assert.match(priced, /^    arci plan change --rule interval --tasks 96 /m);
  const unpriced = report({...settings, loss: "0", target: "90"});
  assert.match(unpriced, /90%/);
  assert.match(unpriced, /2,208/);
  assert.doesNotMatch(unpriced, /--target-probability|₹215/);
});

test("failed or incomplete planning never exports an actionable command or echoes invalid input", () => {
  for (const edits of [{differ: ""}, {budget: "1"}, {caps: "5,11; private-B"}]) {
    assert.doesNotMatch(report({...settings, ...edits}), /arci plan change/);
  }
});
