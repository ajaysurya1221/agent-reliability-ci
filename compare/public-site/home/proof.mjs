// The proof on the home page: 51 comparisons whose real loss was measured, and the live test of Random Launch Order.
// Every dot and every number comes from a published result file. The build stops if a file says something else.
import assert from "node:assert/strict";
import {read} from "../shell.mjs";
import {study} from "./study.mjs";

const bench = "../../bench/";
const limit = 5, from = -8.5, to = 14; // points lost by the new version

// [verdict, real loss] of each comparison that has a verdict and a measured loss.
export const answers = (() => {
  const tables = read(bench + "decafclaw_history/results/TABLES.md");
  const part = tables.slice(tables.indexOf("## Verdicts that a sample can check"), tables.indexOf("## Runs without a sample"));
  const rows = part.split("\n").filter(line => /^\| `/.test(line)).map(line => line.split("|").slice(1, -1).map(cell => cell.trim()))
    .filter(row => ["PASS", "BLOCK", "INCONCLUSIVE"].includes(row[2])).map(row => [row[2], parseFloat(row[6]), row[7]]);
  const count = (verdict, note) => rows.filter(row => row[0] === verdict && row[2] === note).length;
  assert.deepEqual([rows.length, count("PASS", "right"), count("BLOCK", "right"), count("INCONCLUSIVE", "no verdict to check")], [51, 33, 6, 12]);
  // What the page says about the picture.
  assert(rows.every(([verdict, loss]) => loss > from && loss < to && (verdict !== "PASS" || loss < 2.5) && (verdict !== "BLOCK" || loss > limit)));
  const open = rows.filter(row => row[0] === "INCONCLUSIVE").map(row => row[1]);
  assert.deepEqual([open.filter(loss => loss > limit).length, Math.round(Math.max(...open))], [6, 11]);
  const sorted = rows.map(([verdict, loss]) => [verdict, loss]).sort((a, b) => a[1] - b[1]);
  // The same order as in study.mjs, so the number of a dot is the number of its comparison there.
  assert.deepEqual(sorted.map(row => row[1]), study.map(s => s.loss));
  return study.map(s => [{ship:"PASS", stop:"BLOCK", open:"INCONCLUSIVE"}[s.answer], s.loss]);
})();

// Each dot stands at its real loss. If its place is taken, it moves up or down until it has room. On the home page, each
// dot can be touched, so it carries its number.
function swarm(width, radius, gap, name, numbers) {
  const placed = [], air = (2 * radius + gap) ** 2;
  for (const [verdict, loss] of answers) {
    const x = (loss - from) / (to - from) * width, free = y => placed.every(dot => (dot.x - x) ** 2 + (dot.y - y) ** 2 >= air);
    let y = 0;
    for (let step = 0; !free(y); step++) y = (step % 2 ? 1 : -1) * Math.ceil((step + 1) / 2);
    placed.push({verdict, x, y});
  }
  const edge = radius + 2, top = Math.min(...placed.map(dot => dot.y)) - edge, high = Math.max(...placed.map(dot => dot.y)) + edge - top;
  const kinds = {PASS:"ship", BLOCK:"stop", INCONCLUSIVE:"open"};
  if (numbers) return `<svg class="${name}" viewBox="0 0 ${width} ${high}" aria-hidden="true">${placed.map((dot, i) => `<circle class="${kinds[dot.verdict]}" data-i="${i}" cx="${dot.x.toFixed(1)}" cy="${dot.y - top}" r="${radius}"/>`).join("")}</svg>`;
  return `<svg class="${name}" viewBox="0 0 ${width} ${high}" aria-hidden="true">` + Object.entries(kinds).map(([verdict, kind]) =>
    `<g class="${kind}">${placed.filter(dot => dot.verdict === verdict).map(dot => `<circle cx="${dot.x.toFixed(1)}" cy="${dot.y - top}" r="${radius}"/>`).join("")}</g>`).join("") + "</svg>";
}
const at = loss => `style="left:${((loss - from) / (to - from) * 100).toFixed(2)}%"`;

export const picture = `<div class="field" role="img" aria-label="51 dots, one for each comparison, placed by how much the new version really lost. All 33 ship answers are left of the limit of 5 points. All 6 stop answers are right of it. The 12 open dots, where ARCI could not tell, are on both sides.">
    <div class="sides"><p class="ship"><b>33 times “ship”</b><span>33 times right</span></p><p class="stop"><b>6 times “stop”</b><span>6 times right</span></p></div>
    <div class="cloud"><i ${at(limit)}></i>${swarm(1312, 13.5, 5, "wide")}${swarm(350, 6, 2.5, "slim")}</div>
    <div class="scale"><span ${at(-5)}>5 points better</span><span ${at(0)}>No change</span><span ${at(limit)}><b>5 points worse: our limit</b></span><span ${at(10)}>10 points worse</span></div>
  </div>`;

// The same field for the home page (field.js). It opens on the worst miss.
const miss = study.findIndex(s => s.run === "b29df38f-haiku-to-luna");
assert.equal(Math.max(...study.filter(s => s.answer === "open").map(s => s.loss)), study[miss].loss);
export const field = {
  dots:`<div class="cloud"><i ${at(limit)}></i>${swarm(1312, 13.5, 5, "wide", true)}${swarm(350, 6, 2.5, "slim", true)}</div>`,
  scale:`<div class="scale" aria-hidden="true"><span ${at(-5)}>5 in 100 better</span><span ${at(0)}>No change</span><span ${at(limit)}><b>5 in 100 worse: our limit</b></span><span ${at(10)}>10 in 100 worse</span></div>`,
  start:miss + 1,
  miss:`A cheaper AI model, ${study[miss].tasks} tasks. It made ${study[miss].loss.toFixed(1)} more mistakes in 100 tasks. ARCI could not tell after ${study[miss].rounds} exams. So it did not catch this one.`,
};

// The 17 of 34 comparisons in which the new version was as good as the old one, or better. Both ways to test were
// replayed on the same recordings: one run of each version, and ARCI.
export const once = (() => {
  const tables = read(bench + "decafclaw_history/results/TABLES.md");
  const part = tables.slice(tables.indexOf("## Replays of each change as it was, and undone"));
  const rows = part.slice(0, part.indexOf("\n## ", 5)).split("\n").filter(line => /^\| `/.test(line)).map(line => line.split("|").slice(1, -1).map(cell => cell.trim()))
    .filter(([name]) => !/undone|-to-/.test(name)).map(([name, ...cells]) => cells.map(parseFloat));
  const good = rows.filter(([loss]) => loss <= 0), mean = cell => good.reduce((sum, row) => sum + row[cell], 0) / good.length;
  assert.deepEqual([rows.length, good.length, Math.round(mean(6)), Math.round(mean(7)), mean(2), Math.floor(mean(1)), Math.round(mean(5))], [34, 17, 24, 4, 0, 99, 12]);
  assert(read(bench + "decafclaw_history/README.md").replace(/\s+/g, " ").includes("In 17 of the 34 comparisons the new version was as good as the old one, or better. The share still goes down in 24% of the tries there."));
  return Math.round(mean(6));
})();

// Out of 100 newly drawn orders in the live test, with the limit exactly at the real loss: how often each answer was wrong.
export const wrong = (() => {
  const told = read(bench + "random_order/live/README.md").replace(/\s+/g, " ");
  const found = name => { const row = told.split("| " + name + " |")[1]; assert(row, name); return parseFloat(row.split("|")[2]); };
  const ship = found("wrong PASS, margin at the loss"), stop = found("wrong BLOCK, margin at the loss");
  assert.deepEqual([ship, stop], [.86, .74]);
  assert(told.includes("we tested the rule with 14,880 fresh answers of a real model") && told.includes("all marks were a yes"));
  assert(found("control: the standard rule is wrong") > 10 * (ship + stop), "The page says that the default rule was wrong far more often");
  return {ship, stop};
})();
export function hundred(red) {
  const rows = [0, 1, 2, 3, 4].map(row => 8 + 17 * row);
  const line = (y, dots) => dots > 0 ? `M8 ${y}h${17 * (dots - 1) + .1}` : "";
  return `<svg class="hundred" viewBox="0 0 339 84" aria-hidden="true"><path d="${rows.map(y => line(y, 20)).join("")}"/><path class="red" d="${rows.map((y, row) => line(y, Math.min(20, red - 20 * row))).join("")}"/></svg>`;
}
