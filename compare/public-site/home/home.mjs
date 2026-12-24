// Builds the home page. Every square on it is a recorded result from this repository,
// and the build stops if the words on the page and the recording disagree.
import assert from "node:assert/strict";
import {footer, hash, maintainer, read as shared, theme} from "../shell.mjs";

const read = file => shared("home/" + file);
const lines = file => shared("../../examples/" + file).trimEnd().split("\n");
const sum = a => a.reduce((s, x) => s + x, 0);

const KINDS = {refund:"Refund an order", refund_note:"Refund and add a note", stock_note:"Check stock and add a note"};
const COND = ["clean", "tool_timeout", "tool_error_once", "empty_result"];       // picture rows, top to bottom
const tasks = lines("langchain_quickstart/tasks.jsonl").map(JSON.parse);
const names = tasks.flatMap(t => [...COND].sort().map(c => t.id + "/" + c));       // the recorded order
const OFF = COND.map(c => names.indexOf("desk-01/" + c));

// One list of 96 results per round, 1 = passed.
function load(run, side, rounds) {
  const [head, ...rows] = lines(`outcomes/order-desk/run-${run}/${side}.csv`);
  assert.equal(head, "task_id,outcome,round");
  const seen = Array.from({length:rounds}, () => new Map());
  for (const row of rows) {
    const [id, outcome, round] = row.split(",");
    assert(["pass", "fail"].includes(outcome) && !seen[round - 1].has(id), row);
    seen[round - 1].set(id, outcome === "pass" ? 1 : 0);
  }
  return seen.map(r => { assert.equal(r.size, 96); return names.map(id => { assert(r.has(id), id); return r.get(id); }); });
}
const old1 = load(1, "baseline", 1), [run1] = load(1, "candidate", 1), old2 = load(2, "baseline", 5), run2 = load(2, "candidate", 5);

// The numbers written in the copy, checked against the recording.
const byKind = rounds => [0, 1, 2].map(k => [sum(rounds.map(r => sum(r.filter((_, i) => (i >> 2) % 3 === k)))), 32 * rounds.length]);
assert.deepEqual(OFF, [0, 3, 2, 1]);
assert.equal(tasks.length, 24);
tasks.forEach((t, i) => assert.equal(KINDS[t.action], Object.values(KINDS)[i % 3]));
assert.equal(sum(old1[0]), 96); assert.equal(sum(run1), 70);
assert.equal(sum(old2.map(sum)), 480); assert.equal(sum(run2.map(sum)), 428);
assert.deepEqual(run2.map(sum), [85, 86, 86, 83, 88]);
assert.deepEqual(byKind([run1]), [[30, 32], [32, 32], [8, 32]]);
assert.deepEqual(byKind(run2), [[159, 160], [160, 160], [109, 160]]);
assert.equal(sum(tasks.flatMap((t, i) => t.action === "stock_note" ? run2.map(r => r[i * 4 + 1]) : [])), 7);   // of 40
assert.equal(96 - sum(run1), 26); assert.equal(32 - 8, 24);
assert.equal((26 / 96 * 100).toFixed(1), "27.1"); assert.equal((52 / 480 * 100).toFixed(1), "10.8");

const block = (kind, res) => Array.from({length:8}, (_, col) => {
  const t = col * 3 + kind;
  return `<span class="t" data-t="${t}">${OFF.map(o => res[t * 4 + o] ? "<i></i>" : '<i class="x"></i>').join("")}</span>`;
}).join("");
const rows = (res, cls, who) => [0, 1, 2].map(k => `<div class="k k${k + 1} ${cls}" data-v="${who}">${block(k, res)}</div>`).join("\n      ");

// One round as a small drawing: three kinds of job stacked, 8 tasks across, 4 conditions down.
const square = (x, y) => `M${x} ${y}h9v9h-9z`;
const cross = (x, y) => `M${x} ${y + 2}l2-2 2.5 2.5 2.5-2.5 2 2-2.5 2.5 2.5 2.5-2 2-2.5-2.5-2.5 2.5-2-2 2.5-2.5z`;
function round(res, n) {
  let a = "", b = "";
  for (let k = 0; k < 3; k++) for (let c = 0; c < 8; c++) for (let r = 0; r < 4; r++) {
    const x = c * 10, y = k * 46 + r * 10;
    if (res[(c * 3 + k) * 4 + OFF[r]]) a += square(x, y); else b += cross(x, y);
  }
  return `<svg viewBox="0 0 79 131" role="img" aria-label="Round ${n}: the smaller model passed ${sum(res)} of 96"><path class="f-ink" d="${a}"/><path class="f-hot" d="${b}"/></svg>`;
}
// 26 broken checks, 21 of them with the same wrong first call.
const twentysix = `<svg viewBox="0 0 129 19" role="img" aria-label="26 crosses, 21 of them filled">${Array.from({length:26}, (_, i) =>
  `<path class="${i < 21 ? "fill" : "line"}" d="${cross((i % 13) * 10, i < 13 ? 0 : 10)}"/>`).join("")}</svg>`;
// 41 runs: one to list the tasks, then 20 rounds of two.
const runs = `<svg viewBox="0 0 1300 126" role="img" aria-label="41 squares: 1 run to list the tasks, then 20 rounds of 2 runs. The first three are filled, the other 38 are outlined.">
  <path class="f-ink" d="M0 35h52v52H0zM84 0h52v52H84zM84 64h52v52H84z"/>
  <text x="26" y="66">list</text><text x="110" y="31">old</text><text x="110" y="95">new</text>
  <path class="hollow" d="${Array.from({length:19}, (_, i) => { const x = (146 + i * 60.9).toFixed(1); return `M${x} 2h48v48h-48zM${x} 66h48v48h-48z`; }).join("")}"/></svg>`;

// Two versions, the same six tasks, four rounds. An illustration, so it shows no result.
const pairs = `<svg viewBox="0 0 300 150" aria-hidden="true"><path class="f-ink" d="${[0, 82].map(y => Array.from({length:4}, (_, r) =>
  Array.from({length:6}, (_, i) => `M${r * 78 + (i % 3) * 22} ${y + (i > 2 ? 22 : 0)}h20v20h-20z`).join("")).join("")).join("")}"/></svg>`;

export const title = "AI agent regression testing | ARCI";
export const description = "Know if your AI agent got worse before you ship it. ARCI runs the old and new versions on the same tasks and answers: ship, stop, or not enough evidence yet. Free and open source.";
export const cardAlt = "Know if your AI agent got worse before you ship it. One real test: the old version passed 96 of 96 checks, the new version 70 of 96. ARCI’s answer: STOP.";
export const identity = JSON.stringify({"@context":"https://schema.org", "@type":"WebSite", name:"ARCI",
  alternateName:"Agent Reliability CI", url:"https://arcievals.com/", maintainer});

// Runs before anything is drawn. The page is complete without it.
const start = `
(function (root, calm) {
  // The Compare tool used to live on this page. Its old links go on to its new address.
  // /compare/ used to redirect here, and a browser may remember that for good. The bare "?" is
  // a new address to its cache. A visit that was redirected here was meant for the tool.
  function moved() {
    var h = location.hash.slice(1), visit = performance.getEntriesByType('navigation')[0];
    var to = /^(memo|review|written|replay|quick|experiment|landing|cov-detail)$/.test(h) ? '/compare/?#' + h :
      /^(overview|compare)$/.test(h) || (!h && visit && visit.redirectCount) ? '/compare/?' : /^switch(-example)?$/.test(h) ? '/switch/' : h === 'plan' ? '/plan/' : '';
    if (to) { root.hidden = true; location.replace(to); }
    return to;
  }
  addEventListener('hashchange', moved);
  if (moved()) return;
  // The first test plays once, unless motion is off or a link points further down.
  root.className = 'js' + (calm || (location.hash && location.hash !== '#run') ? '' : ' arm');
})(document.documentElement, matchMedia('(prefers-reduced-motion: reduce)').matches);
`;

export function homePage() {
  const js = "\n" + read("page.js").replace("'%NEW1%'", `'${run1.join("")}'`)
    .replace("['%NEW2%']", `['${run2.map(r => r.join("")).join("', '")}']`);
  assert(!js.includes("%NEW"));
  // What a visitor reads after tapping a column is the request the agent got.
  const ask = Function("return " + js.match(/function ask\(t\) \{[\s\S]*?\n  \}/)[0])();
  tasks.forEach((t, i) => assert.equal(ask(i), t.input));
  const fill = {
    title, description, cardAlt, identity, start, js, footer:footer("/"), css:theme + read("style.css"),
    policy:"default-src 'none'; script-src " + [start, js].map(s => "'sha256-" + hash(s) + "'").join(" ") +
      "; style-src 'unsafe-inline'; img-src 'self' data:; font-src data:; base-uri 'none'; form-action 'none'; connect-src 'none'; object-src 'none'",
    old:rows(old1[0], "old", 0), new:rows(run1, "new", 1), zoom:block(2, run1),
    first:round(run1, 1), rounds:run2.map((r, i) => `<li>${round(r, i + 1)}<p>Round ${i + 1}<b>${sum(r)} of 96</b></p></li>`).join("\n        "),
    twentysix, runs, pairs
  };
  const html = read("page.html").replace(/\{\{(\w+)\}\}/g, (_, key) => { assert(Object.hasOwn(fill, key), "No such slot: " + key); return fill[key]; });
  assert(html.includes(`“${tasks[2].input}”`));
  assert.doesNotMatch(html.replace(/<style>[\s\S]*?<\/style>/, ""),
    /baseline|candidate|margin of|non-inferior|anytime|wealth|paired round|trusted by|guaranteed/i, "A word the page must not use");
  assert(Buffer.byteLength(html) < 220_000, "The home page is too heavy");
  return html;
}
