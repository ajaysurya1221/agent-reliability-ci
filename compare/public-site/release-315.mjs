// Two pictures for the research page: the rule for small losses, and a round in which a service was down.
// The numbers of the first come from the published tables. The second is a made-up example. It is counted here, and
// ARCI's default rule gives its two answers.
import assert from "node:assert/strict";
import {read} from "./shell.mjs";

const tables = read("../../bench/case_history/miro/TABLES.md");
const distances = [2, 3, 4, 10].map(points => {
  const found = tables.match(new RegExp(`^\\| rounds \\| ${points} points from the loss \\| \\d+ \\| ([\\d.]+)% \\(([\\d.]+)\\) \\| ([\\d.]+)% \\(([\\d.]+)\\)`, "m"));
  assert(found, `No row for ${points} points in the tables`);
  const [, standard, before, history, after] = found.map(Number);
  return {points, standard, before, history, after};
});
// The text beside the chart gives these numbers and the ones from the guide, too.
assert.deepEqual(distances.map(row => [row.standard, row.history].map(Math.round)), [[36, 85], [75, 99], [93, 100], [100, 100]]);
const guide = read("../../docs/recipes/check-change.md").replace(/\s+/g, " ");
for (const words of ["For the three real changes among them, it was 97% against 92% at 3 points, and 85% against 51% at 2.",
  "in each round the service was down with a chance of 15%, and then both versions failed all tasks. With a margin of 5 points PASS is still wrong, but it came in 29% of the campaigns",
  "so each of them takes at least 13 launches"]) assert(guide.includes(words), `The guide no longer says: ${words}`);

export const chart = () => `<figure class="reach">
<figcaption>How often the right answer came</figcaption>
<p class="reach-key"><span>Default rule</span><span>Case-history rule</span></p>
<div class="reach-head" aria-hidden="true"><span>Loss and limit are</span><span class="reach-scale"><i>0%</i><i>50%</i><i>100%</i></span><span>Average launches</span></div>
<ul>
${distances.map(({points, standard, before, history, after}) => {
  const [a, b, x, y] = [standard, history, before, after].map(Math.round), same = a === b;
  return `<li${same ? ' class="same"' : ""}><b><span class="narrow">Loss and limit are </span>${points} points apart</b><span class="reach-track" style="--a:${standard};--b:${history}" role="img" aria-label="Right answer: ${a}% with the default rule, ${b}% with the case-history rule"><i></i><s></s><u></u><em>${same ? "both " : ""}${a}%</em>${same ? "" : `<strong>${b}%</strong>`}</span><span class="reach-cost" role="img" aria-label="Average launches: ${x} with the default rule, ${y} with the case-history rule"><span class="narrow">Average launches: </span><span class="n">${x}</span><span class="n">${y}</span></span></li>`;
}).join("\n")}
</ul>
<p>Replays of recorded launches, with at most 40 rounds. We asked a small AI model to pick the right tool for 106 tasks. It saw the tool descriptions from eight versions of another project’s server, and only its first pick counts. A launch is one run of all tasks on one version.</p>
</figure>`;

// 100 tasks and a limit of 5 points. The new version always fails 10 tasks. With the outage, the old one fails them all in round 3.
const TASKS = 100, calm = [0, 0, 0], old = [0, 0, 100], fresh = [10, 10, 10];
const rule = Function(read("home/rule.js") + "\nreturn Rule")();
const answer = list => rule.decide(list.map((fails, n) => Array.from({length: TASKS}, (_, i) => (i < TASKS - fresh[n]) - (i < TASKS - fails))), 5);
assert.deepEqual([answer(old), answer(calm)], [{answer: "ship", round: 3}, {answer: "stop", round: 3}], "ARCI no longer gives the two answers of the example");
const warning = ["in at least 1 of the 3 rounds used, the baseline passed at most half as many tasks as in its best round.",
  "A task that the baseline fails cannot count as a loss, so the PASS can be wrong."];
const words = read("../../src/arci/low_launches.py").replace(/"\s+f?"/g, "");
for (const part of ["passed at most half as many tasks as in its best round", "fails cannot count as a loss, so the PASS can be wrong."]) assert(words.includes(part), `The warning no longer says: ${part}`);

function launch(id, fails, round) {
  const cell = (name, inside) => `<pattern id="${id}${name}" width="10" height="10" patternUnits="userSpaceOnUse">${inside}</pattern>`;
  const from = TASKS - fails, full = Math.floor(from / 10), rest = from % 10;
  const area = (name, y, x, width, height) => width && height ? `<rect x="${x}" y="${y}" width="${width}" height="${height}" fill="url(#${id}${name})"/>` : "";
  return `<div><svg viewBox="0 0 100 100" role="img" aria-label="Round ${round}: ${from} of ${TASKS} tasks passed"><defs>${cell("p", '<circle class="ok" cx="5" cy="5" r="3.1"/>')}${cell("f", '<circle class="no" cx="5" cy="5" r="2.7"/>')}</defs>` +
    area("p", 0, 0, 100, full * 10) + (rest ? area("p", full * 10, 0, rest * 10, 10) + area("f", full * 10, rest * 10, 100 - rest * 10, 10) : "") +
    area("f", (full + (rest ? 1 : 0)) * 10, 0, 100, 100 - (full + (rest ? 1 : 0)) * 10) +
    `</svg><span aria-hidden="true"${from ? "" : ' class="down"'}>${from} of ${TASKS}</span></div>`;
}

// The switch works without JavaScript: the page holds both answers, and research.css shows the one that is picked.
const total = list => `${list.reduce((sum, fails) => sum + TASKS - fails, 0)} of ${list.length * TASKS} passed`;
const both = (down, up) => `<span class="swap"><span class="when-up">${up}</span><span class="when-down">${down}</span></span>`;
export const outage = () => `<figure class="outage">
<div class="toggle" role="radiogroup" aria-label="The same test with and without an outage">
<label><input type="radio" name="outage" checked>Outage in round 3</label><label><input id="no-outage" type="radio" name="outage">No outage</label></div>
<div class="outage-box"><div class="outage-plot">
<p class="launches round-names" aria-hidden="true"><span>Round 1</span><span>Round 2</span><span>Round 3</span></p>
<p class="side"><b>Old version</b>${both(total(old), total(calm))}</p>
<div class="launches">${launch("old1", old[0], 1)}${launch("old2", old[1], 2)}<div class="swap"><div class="when-up">${launch("old3", calm[2], 3)}</div><div class="when-down">${launch("old4", old[2], 3)}</div></div></div>
<p class="side"><b>New version</b><span>${total(fresh)}</span></p>
<div class="launches">${fresh.map((fails, n) => launch("new" + (n + 1), fails, n + 1)).join("")}</div>
</div>
<div class="outage-says swap" aria-live="polite">
<div class="when-up"><p class="after">ARCI’s answer after round 3</p><strong class="block">Stop</strong><p>This is right. The new version is 10 points worse, and the limit is 5.</p></div>
<div class="when-down"><p class="after">ARCI’s answer after round 3</p><strong class="pass">Ship</strong><p>This is wrong. The new version still fails 10 tasks in every round, but now the old one looks even worse.</p>
<p class="also">The program also prints a warning. <code>PASS</code> is its word for ship.</p>
<p class="warned">Warning: ${warning[0]}<br>Baseline: <b>round 3 (0 of 100)</b>. Its best round had 100.<br>${warning[1]}</p></div>
</div></div>
<figcaption>A made-up example with a limit of 5 points. Each dot is one task: full if it passed, a red ring if it failed.</figcaption>
</figure>`;
