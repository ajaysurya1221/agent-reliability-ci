// Offline export of the reviewed screen. Never read a private panel or accept a later run here.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {join} from "node:path";

export const digest = bytes => createHash("sha256").update(bytes).digest("hex");
const pins = {
  "SELECTION.md": "45fc95081cf2ff18324c93333010bfc488117d3288d82e25d9ec8c56b47815da",
  "evidence/result.json": "7031f9e51d77b027de592ec4a5290ab2dae1c2dcb23a2bc1d4abd324355bb087",
  "evidence/registration.json": "0eb2227c0fd855441998e0391baa52e99a11fef9da1c8ae124328748c14f817b",
  "k10-dev.json": "6601a2f8c0c75dc84df14d9959e1088c8c3934a1b06e3c7bc383e5608a7ad220"
};
const groups = {
  mixed: "Dedicated", single: "Single design", outside: "Embedded", homogeneous: "Homogeneous",
  transfer: "Transfer", transition: "Alternating", transport: "Transport", stress: "Stress", historical: "Historical"
};
export const policies = {
  hybrid: "Bellman", pr95: "PR #95", apex: "Ledger Apex", released: "Released v2 + ledger", K10: "Raw K10"
};
const arms = Object.keys(policies);
const mapArms = fn => Object.fromEntries(arms.map(id => [id, fn(id)]));
const sum = (items, fn) => items.reduce((acc, row) => acc + fn(row), 0);
const maximum = (items, fn) => Math.max(...items.map(fn));
const fields = (row, correct) => {
  const [launches, pass, block, errors] = row;
  return {launches, correct: row[correct], wrong: pass + block - row[correct], errors};
};

export function selection(root) {
  const inputs = Object.fromEntries(Object.entries(pins).map(([name, sha]) => {
    const value = readFileSync(join(root, "bench/v4", name), "utf8").replaceAll("\r\n", "\n").trimEnd();
    assert.equal(digest(value), sha, "Unrecognized reviewed input " + name);
    return [name, name.endsWith(".md") ? value : JSON.parse(value)];
  }));
  const result = inputs["evidence/result.json"];
  const {protocol, registration} = inputs["evidence/registration.json"];
  const k10 = inputs["k10-dev.json"];
  for (const record of [result, protocol, k10]) {
    assert.equal(record.qualified, false);
    assert.equal(record.live_authorized, false);
  }
  assert.equal(protocol.candidate, "bellman-5");
  assert.equal(result.selected, protocol.candidate);
  assert.equal(result.stage, "selection");
  assert.equal(result.registration, registration);
  assert.deepEqual(result.failures, []);
  const all = Object.values(result.studies).flatMap(study => study.panels);
  const totals = {
    admitted: sum(all, p => p.campaigns),
    launches: sum(all, p => p.accounts.hybrid.launches),
    maxLaunches: maximum(all, p => p.accounts.hybrid.maximum),
    prefixExcess: maximum(all, p => p.accounts.hybrid.prefix),
    windowExcess: maximum(all, p => p.accounts.hybrid.window)
  };
  assert.equal(totals.admitted, protocol.campaigns);
  const panels = Object.entries(groups).map(([study, name]) => {
    const rows = result.studies[study].panels;
    const admitted = sum(rows, p => p.campaigns);
    const scored = sum(rows, p => p.scores.all.hybrid.count);
    const decisions = mapArms(id => {
      const score = field => sum(rows, p => p.scores.all[id][field]);
      assert.equal(score("count"), scored);
      const launches = sum(rows, p => sum(p.positions, position => position.counts[id][0]));
      assert.equal(launches, id === "K10" ? 20 * admitted : sum(rows, p => p.accounts[id].launches));
      return {launches, correct: score("correct"), wrong: score("wrong"), errors: score("errors")};
    });
    return {name, admitted, scored, decisions};
  });
  const lookup = new Map(inputs["SELECTION.md"].split("\n")
    .filter(row => /^\| [DB]\//.test(row)).map(row => {
      const [, key, ...values] = row.split("|").map(v => v.trim());
      return [key, values];
    }));
  const laws = result.studies.mixed.panels[0].positions.map(({key, exposures, counts}) => {
    const [, population, tasks, margin, quarters] = key.split("/");
    const loss = Number(quarters) / 4;
    const label = [population, tasks, margin, loss.toFixed(2) + "×"].join("/");
    const row = lookup.get(label);
    const correct = loss < 1 ? 1 : 2;
    const decisions = mapArms(id => {
      const decision = fields(counts[id], correct);
      const [pct, mean, ceiling] = row[arms.indexOf(id)].split(" / ").map(Number);
      assert(Math.abs(pct - 100 * decision.correct / exposures) < 0.000501);
      if (id !== "K10") {
        assert(Math.abs(mean - decision.launches / exposures) < 0.000501);
        decision.ceilingPct = ceiling;
      }
      return decision;
    });
    const cell = k10.cells[key.slice("loss_curve/".length)];
    const pair = ({raw, matched}) => ({raw, fitted: matched});
    assert.equal(cell.correct, loss < 1 ? "PASS" : "BLOCK");
    const development = {
      hits: pair(cell.alternative[cell.correct]),
      falsePass: pair(cell.validation.PASS),
      falseBlock: pair(cell.validation.BLOCK)
    };
    return {population, tasks: Number(tasks), margin: Number(margin), loss, scored: exposures, decisions, development};
  });
  assert.equal(laws.length, 24);
  for (const id of arms) {
    for (const [field, value] of Object.entries(panels[0].decisions[id])) {
      assert.equal(sum(laws, row => row.decisions[id][field]), value, "Dedicated totals differ for " + field);
    }
  }
  return {
    schema: "arci-public-selection/1", stage: "selection", candidate: result.selected,
    qualified: false, live_authorized: false, release: false,
    source: {revision: "8b7b58088d2a16dabb82b1b33fd2fbc443fbd6c4", round: protocol.round, registration, pins},
    totals, policies, panels, laws, development: {drawsPerSplit: k10.draws_per_split, launches: k10.launches}
  };
}
