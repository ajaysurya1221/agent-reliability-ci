import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {digest} from "./selection.mjs";

const read = name => readFileSync(new URL(name, import.meta.url), "utf8").replaceAll("\r\n", "\n");
const cspHash = text => createHash("sha256").update(text).digest("base64");
export const evidence = () => JSON.parse(read("selection-v1.json"));
const score = (row, id) => 100 * row.decisions[id].correct / row.scored;
const gap = row => score(row, "hybrid") - score(row, "K10");
const pp = value => (value >= 0 ? "+" : "−") + Math.abs(value).toFixed(2);
const tone = value => value < 0 ? "loss" : "gain";
const pct = n => n.toFixed(2) + "%";
const number = n => n.toLocaleString("en-US");
const mean = row => row.decisions.hybrid.launches / (row.admitted ?? row.scored);
const label = row => [row.population, row.tasks, row.margin, row.loss.toFixed(2) + "×"].join(" / ");

function panel(row) {
  return `<tr><th scope="row">${row.name}</th><td>${number(row.scored)} / ${number(row.admitted)}</td>
<td>${pct(score(row, "hybrid"))}</td><td>${pct(score(row, "K10"))}</td>
<td class="${tone(gap(row))}">${pp(gap(row))}</td><td>${mean(row).toFixed(2)}</td></tr>`;
}

function breakdown({name, scored, admitted, decisions}, policies) {
  const rows = ["hybrid","K10","pr95","apex","released"].map(id => {
    const {correct, wrong, errors, launches} = decisions[id];
    const rates = [correct, wrong, scored - correct - wrong - errors, errors]
      .map(count => "<td>" + (100 * count / scored).toFixed(3) + "%</td>").join("");
    return '<tr><th scope="row">' + policies[id] + "</th>" + rates + "<td>" +
      (launches / admitted).toFixed(3) + "</td></tr>";
  });
  return '<tbody data-panel="' + name + '"><tr class="group"><th scope="rowgroup" colspan="6">' +
    name + "</th></tr>" + rows.join("") + "</tbody>";
}

function decisionRow(row) {
  const {population, tasks, margin, loss, scored} = row;
  const cells = ["hybrid","K10","pr95","apex","released"].map(id => {
    const {correct, wrong, errors, launches, ceilingPct} = row.decisions[id];
    const rate = n => (100 * n / scored).toFixed(3);
    const share = ceilingPct === undefined ? "—" : ceilingPct.toFixed(1);
    return `<td data-correct="${rate(correct)}" data-wrong="${rate(wrong)}" data-errors="${rate(errors)}"
data-inconclusive="${rate(scored - correct - wrong - errors)}" data-launches="${(launches / scored).toFixed(3)}"
data-ceiling="${share}">${rate(correct)}</td>`;
  });
  return `<tr data-population="${population}" data-tasks="${tasks}" data-margin="${margin}" data-loss="${loss}">
<th scope="row">${label(row)}</th>${cells.join("")}</tr>`;
}

function diagnostic(row, n) {
  const metrics = ["hits","falsePass","falseBlock"].flatMap(k => ["raw","fitted"].map(id =>
    `<td>${(100 * row.development[k][id] / n).toFixed(3)}</td>`));
  return `<tr><th scope="row">${label(row)}</th>${metrics.join("")}</tr>`;
}

function bar(loss, difference) {
  // Equal scales. Tick at 0, bounds ±4 pp. Raw counts remain in the JSON.
  const width = Math.abs(difference) * 12.5;
  assert(width <= 50);
  return `<div class="row ${tone(difference)}"><span>${loss.toFixed(2)}×</span>
<svg aria-hidden="true" viewBox="0 0 100 40" preserveAspectRatio="none">
<path d="M50 0v40" stroke="#a0b0c2" stroke-width="1" vector-effect="non-scaling-stroke"/>
<rect x="${difference > 0 ? 50 : 50-width}" y="11" width="${width}" height="18" rx="0.65" ry="2"/>
</svg><strong>${pp(difference)}</strong></div>`;
}

function verify(data) {
  // Reject edits, omitted losses, added fields, private identifiers or promotion flags.
  assert.equal(digest(JSON.stringify(data)), "760dc98026f3b271e9c8dc7f4b5ab3394ca993bde8916db96f175de5a04a4d81",
    "Review a new evidence version before changing the website");
}

export function claimReview(data = evidence()) {
  verify(data);
  const {panels, laws, totals} = data;
  const rows = panels.map(row => [
    row.name, number(row.scored) + " / " + number(row.admitted),
    ...["hybrid","K10","released","pr95","apex"].map(id => pct(score(row, id))),
    pp(gap(row)), mean(row).toFixed(3)
  ].join(" | "));
  const near = laws.filter(row => row.loss === .75);
  const pooled = fn => near.reduce((s, row) => s + fn(row), 0) / near.length;
  const lead = pp(gap(panels[0]));
  return [
    "# Owner review · Private preview",
    "",
    "**Selection only.** No publication, production qualification or live authorization follows from this record.",
    "",
    "## Proposed website copy",
    "",
    "“We simulated changes where the two versions rarely disagree. Bellman, an experimental ARCI rule, made the correct decision in " +
      pct(score(panels[0], "hybrid")) + " of the simulations in the main panel, called “dedicated” below. " +
      "K10, the check of the agentstats package with ten runs per version and one look at the end, did so in " +
      pct(score(panels[0], "K10")) + ". When the true drop was 0.75 times the limit, K10 led by " + Math.abs(pooled(gap)).toFixed(2) + " points.”",
    "",
    "## Current scoreboard",
    "",
    "Correct decisions in the registered synthetic selection. The gap is Bellman minus raw K10 in percentage points. " +
      "Mean launches count all admissions. K10 uses 20.",
    "",
    "| Panel | Scored / admitted | Bellman | Raw K10 | v2 + ledger | PR #95 | Ledger Apex | Gap | Bellman launches |",
    "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ...rows.map(row => "| " + row + " |"),
    "",
    "The dedicated gap was " + lead + " points overall. At 0.75×, Bellman scored " +
      pct(pooled(row => score(row, "hybrid"))) + " against " + pct(pooled(row => score(row, "K10"))) +
      ". See the [private explorer](site/evidence/low-disagreement/index.html) for all settings and the separate raw and fitted K10 development diagnostic.",
    "",
    number(totals.admitted) + " campaigns used " + number(totals.launches) + " Bellman launches. " +
      laws.filter(row => mean(row) > 20).length + " of 24 dedicated settings averaged above 20. " +
      "The 20K + 60 bound applies to K consecutive campaigns on one trusted, serialized, empty-start ledger without resets, cloning or rollback.",
    "",
    "## Publication holds",
    "",
    "- Keep the GitHub description, release notes, install version, public website and README unchanged.",
    "- No statistical leadership, per-margin parity or real-agent claims. Fitted K10 missed validation targets.",
    "- After confirmation, preserve losses and report pooled parity and superiority distinctly. " +
      "Add uncertainty bounds, observed boundary errors and independent operational results to a new signed record.",
    "- Recover the authoritative deployment source, inventory and rollback identifier before staging production. " +
      "Submit the revised scoreboard and exact proposed text to the owner before publication.",
    ""
  ].join("\n");
}

export function render(data = evidence()) {
  verify(data);
  const {totals, panels, laws, source, development} = data;
  const pooled = loss => {
    const group = laws.filter(row => row.loss === loss);
    assert.equal(group.length, 8);
    // All 8 rows have 14,400 scored campaigns.
    return group.reduce((s, row) => s + gap(row), 0) / group.length;
  };
  const deficit = population => Math.abs(gap(laws.find(row =>
    row.population === population && row.tasks === 200 && row.margin === 2 && row.loss === .75))).toFixed(2);
  const n = development.drawsPerSplit;
  const misses = (k, denominator) => laws.filter(row =>
    row.development[k].fitted * (row.tasks === 100 ? 40 : denominator) > n).length;
  const css = read("evidence.css");
  const script = read("explore.js");
  const values = {
    HASH: cspHash(script), SCRIPT: script, CSSHASH: cspHash(css), CSS: css,
    BELL: pct(score(panels[0], "hybrid")), RAW: pct(score(panels[0], "K10")),
    DEFICIT: Math.abs(pooled(.75)).toFixed(2), BARS: [.5,.75,1.25].map(x => bar(x, pooled(x))).join("\n"),
    TOTAL: number(totals.admitted), PANELS: panels.map(panel).join("\n"),
    OPTIONS: panels.map(row => "<option>" + row.name + "</option>").join(""),
    BREAKDOWN: panels.map(row => breakdown(row, data.policies)).join("\n"),
    MEAN: (totals.launches / totals.admitted).toFixed(2), D: deficit("D"), B: deficit("B"),
    ROWS: laws.map(decisionRow).join("\n"), ABOVE: laws.filter(row => mean(row) > 20).length,
    MAX: Math.max(...laws.map(mean)).toFixed(3), MISS_PASS: misses("falsePass", 72), MISS_BLOCK: misses("falseBlock", 50),
    DIAGNOSTIC: laws.map(row => diagnostic(row, n)).join("\n"),
    SOURCE: "https://github.com/ajaysurya1221/agent-reliability-ci/blob/" + source.revision + "/bench/v4"
  };
  const html = read("evidence.html").replace(/\{\{([A-Z_]+)\}\}/g, (_, key) => {
    assert(Object.hasOwn(values, key), "Missing template field " + key);
    return String(values[key]);
  });
  return html;
}
