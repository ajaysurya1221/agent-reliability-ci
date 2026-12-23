// Draws the link previews and the site icon with local Chrome, in the look of the site.
// PNG encoding and rasterization vary by platform. The checked-in files are deployment inputs.
import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import {createHash} from "node:crypto";
import {readFileSync, writeFileSync} from "node:fs";
import {fileURLToPath} from "node:url";
import {selection} from "../preview-v4/selection.mjs";
import {evidence, render} from "../preview-v4/evidence.mjs";
import {pluginRuns} from "./plugin-runs.mjs";
import {paperTitle} from "./audit.mjs";
import {reports} from "./deepeval.mjs";
import {homePage} from "./home/home.mjs";
import {read, theme} from "./shell.mjs";

const file = path => new URL(path, import.meta.url);
const cards = {
  home:["../social-card.png", homeCard], icon:["home/favicon.png", icon], selection:["selection.png", selectionCard],
  research:["research.png", researchCard], audit:["audit.png", auditCard], deepeval:["deepeval.png", deepevalCard],
  calculator:["calculator.png", calculatorCard]
};
const name = process.argv[3];
assert(process.argv[2] === "--write" && process.argv.length === 4 && Object.hasOwn(cards, name),
  "Usage: node compare/public-site/card.mjs --write " + Object.keys(cards).join("|"));

const frame = (subject, body, css = "") => `<!doctype html><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; font-src data:; style-src 'unsafe-inline'">
<style>${theme}
body {width:1200px; height:630px; padding:40px 56px 44px; background:var(--paper); font-size:27px; line-height:1.3; display:flex; flex-direction:column; justify-content:space-between; font-variant-numeric:tabular-nums}
header, footer, .row {display:flex; align-items:center; justify-content:space-between}
header b {font-weight:900; font-size:52px; letter-spacing:-.045em; line-height:1}
header span {margin:0 auto 0 26px; padding-top:9px; font-weight:600} header i {font-style:normal; font-weight:700; padding-top:9px}
h1 {font-size:76px; line-height:.95; letter-spacing:-.042em}
.stop {background:var(--hot); color:#fff; font-weight:900; letter-spacing:-.045em; line-height:1; padding:.14em .24em}
${css}</style><header><b>ARCI</b><span>${subject}</span><i>arcievals.com</i></header>${body}`;

// The picture on the first screen of the site: two versions, the same checks, one answer.
function homeCard() {
  const page = homePage();
  const boards = [...page.matchAll(/<div class="k k\d (?:old|new)" data-v="\d">([\s\S]*?)<\/div>/g)].map(m => m[1]);
  assert.equal(boards.length, 6);
  assert.equal(boards.join("").split('class="x"').length - 1, 26);
  const row = (name, total, list) => `<section><p><strong>${total}</strong><span>of 96<br>passed</span></p><h2>${name}</h2><div>${list.map(b => `<figure>${b}</figure>`).join("")}</div></section>`;
  return frame("", `<h1>Know if your AI agent got worse before you ship it.</h1>
<main><div>${row("Old version", 96, boards.slice(0, 3))}${row("New version", 70, boards.slice(3))}</div><b class="sign">STOP</b></main>`, `
body {padding:34px 56px 40px}
h1 {font-size:80px; max-width:1050px}
main {display:flex; justify-content:space-between; align-items:end}
section {display:grid; grid-template-columns:196px auto; column-gap:12px} section + section {margin-top:20px}
section p {display:flex; align-items:end; gap:7px; font-weight:700; font-size:21px; line-height:1.02}
section h2 {grid-column:1; font-size:24px; letter-spacing:-.02em; margin-top:4px} section div {grid-column:2; grid-row:1 / 3; display:flex; gap:20px}
strong {font-weight:900; font-size:80px; line-height:.8; letter-spacing:-.05em}
figure {display:flex; gap:3px; margin:0} .t i {display:block; width:21px; height:21px; margin-bottom:3px; background:var(--ink)}
.t i.x {background:var(--hot); clip-path:polygon(22% 0,50% 28%,78% 0,100% 22%,72% 50%,100% 78%,78% 100%,50% 72%,22% 100%,0 78%,28% 50%,0 22%)}
.sign {width:240px; height:240px; margin-bottom:-6px; display:grid; place-items:center; background:var(--hot); color:#fff; font-weight:900; font-size:76px; letter-spacing:-.045em;
  clip-path:polygon(29.3% 0,70.7% 0,100% 29.3%,100% 70.7%,70.7% 100%,29.3% 100%,0 70.7%,0 29.3%)}`);
}

// Three checks that passed and one that did not.
function icon() {
  return `<!doctype html><style>body {margin:0} svg {display:block; width:96px; height:96px}</style><svg viewBox="0 0 64 64"><path fill="#BFE3FF" d="M0 0h64v64H0z"/><path fill="#1B1DA8" d="M8 8h22v22H8zM34 8h22v22H34zM8 34h22v22H8z"/><path fill="#E8360A" d="M39 34l6 6 6-6 5 5-6 6 6 6-5 5-6-6-6 6-5-5 6-6-6-6z"/></svg>`;
}

function selectionCard() {
  const data = evidence();
  assert.deepEqual(data, selection(fileURLToPath(file("../../"))));
  render(data); // Enforce the same reviewed JSON digest and publication flags as the evidence page.
  const {laws, panels:[dedicated]} = data;
  assert.equal(dedicated.name, "Dedicated");
  const near = laws.filter(row => row.loss === 0.75);
  assert.equal(near.length, 8);
  function summary(rows) {
    const n = rows.reduce((sum, row) => sum + row.scored, 0);
    const mean = (policy, key) => rows.reduce((sum, row) => sum + row.decisions[policy][key], 0) / n;
    const bellman = 100 * mean("hybrid", "correct"), raw = 100 * mean("K10", "correct");
    assert.equal(mean("K10", "launches"), 20);
    return {n, bellman, raw, delta:bellman - raw, launches:mean("hybrid", "launches").toFixed(2)};
  }
  const all = summary([dedicated]), subset = summary(near);
  assert(all.delta > 0 && subset.delta < 0);
  function row(label, {bellman, raw, delta}) {
    // Both bars use a shared zero and the same ±2.5 percentage point scale.
    const width = Math.abs(delta) * 20;
    assert(width <= 50);
    return `<div class="line ${delta < 0 ? "negative" : ""}"><span>${label}</span><b>${bellman.toFixed(2)}%</b><b>${raw.toFixed(2)}%</b>
      <div class="axis"><div style="width:${width}%"></div></div><b>${delta < 0 ? "−" : "+"}${Math.abs(delta).toFixed(2)}</b></div>`;
  }
  return frame("Simulation study", `<h1>Bellman vs. raw agentstats K10</h1>
<p>Correct decisions in ${all.n.toLocaleString("en-US")} simulated campaigns on the dedicated panel</p>
<main><div class="line labels"><span>Simulated loss</span><span>Bellman</span><span>Raw K10</span><span>Bellman minus K10 (points)</span></div>
${row("All 24 settings", all)}${row("0.75× the margin", subset)}</main>
<footer><div><strong>Selection study</strong><br>Confirmation and qualification pending</div>
<div><strong>Mean launches per campaign</strong><br>Bellman ${all.launches} overall · ${subset.launches} at 0.75× · K10 always 20</div></footer>`, `
h1 {font-size:70px}
.line {display:grid; grid-template-columns:300px 190px 190px 250px 158px; align-items:center; height:78px; text-align:right; border-top:2px solid; background:#fff} .line b {font-weight:900; font-size:42px; letter-spacing:-.045em}
.line > :last-child {padding-right:16px} .line > :first-child {text-align:left; font-weight:700; padding-left:16px}
.labels {height:52px; background:none; border:0; font-size:23px; font-weight:600} .labels span:last-child {grid-column:4 / 6}
.axis {position:relative; height:100%; margin-left:35px} .axis::before {content:""; position:absolute; left:50%; height:100%; border-left:2px solid}
.axis div {position:absolute; top:calc(50% - 15px); left:50%; height:30px; background:var(--ink)} .negative .axis div {left:auto; right:50%; background:#fff; border:4px solid}
footer {font-size:22px} footer div + div {text-align:right}`);
}

function researchCard() {
  const [{id, rounds}] = pluginRuns();
  const last = rounds.at(-1), threshold = 40;
  assert.deepEqual([id, last.round, last.verdict], ["v1-v3", 11, "BLOCK"]);
  assert.equal(rounds.find(row => row.block >= threshold), last);
  // Plot the report's printed scores on a linear scale at completed rounds only.
  const x = round => 90 + (round - 1) * 82, y = score => 262 - score * 4;
  const line = rounds.map(row => x(row.round) + "," + y(row.block)).join(" ");
  return frame("Research", `<h1>Why ARCI blocked a plugin change</h1>
<svg viewBox="0 0 1088 310">${[0,20,40,60].map(score => `<text x="66" y="${y(score) + 8}" text-anchor="end">${score}</text>
<path d="M90 ${y(score)}H1000" ${score === threshold ? 'stroke-width="4" stroke-dasharray="1 9" stroke-linecap="round"' : ""}/>`).join("")}
<polygon points="${x(1)},${y(0)} ${line} ${x(last.round)},${y(0)}"/><polyline points="${line}"/>
${rounds.map(row => `<circle cx="${x(row.round)}" cy="${y(row.block)}" r="${row === last ? 14 : 8}"/><text x="${x(row.round)}" y="300" text-anchor="middle">${row.round}</text>`).join("")}
<text x="100" y="${y(threshold) - 14}" class="big">Stop at ${threshold}</text><text x="${x(last.round) - 26}" y="${y(last.block) + 12}" text-anchor="end" class="big">${last.block.toFixed(2)}</text>
</svg>
<footer><strong>One recorded Claude Code comparison</strong><span>${last.pairs / last.round} tasks · ${last.round} rounds · ${last.pairs} pairs</span></footer>`, `
h1 {font-size:66px} svg {width:1088px} svg text {fill:var(--ink); font:600 24px var(--sans)} svg .big {font-weight:900; font-size:38px; letter-spacing:-.03em; paint-order:stroke; stroke:var(--paper); stroke-width:12px}
svg path {stroke:var(--ink); stroke-width:1.5} polygon {fill:var(--warm)} polyline {fill:none; stroke:var(--hot); stroke-width:8} circle {fill:var(--hot); stroke:var(--paper); stroke-width:3}`);
}

function auditCard() {
  return frame("Working paper", `<main class="row"><h1>${paperTitle.replace("Terminal-Bench 2.0", '<span style="white-space:nowrap">Terminal-Bench 2.0</span>')}</h1>
<div><strong>72 submissions</strong><div class="grid">${"<i></i>".repeat(72)}</div>five attempts per task</div></main>
<footer><span>32,040 attempts across 89 tasks</span><span>2,556 comparisons</span></footer>`, `
h1 {width:660px; font-size:70px} main > div {width:350px; font-size:24px} strong {font-size:38px; font-weight:900; letter-spacing:-.035em}
.grid {display:grid; grid-template-columns:repeat(9, 1fr); gap:6px; margin:12px 0 10px} .grid i {aspect-ratio:1; background:var(--ink)} footer {font-weight:600}`);
}

function deepevalCard() {
  // One mark per test in the two pinned, intentionally opposite fixture reports.
  function sheet(arm, failures) {
    const cases = reports[arm].match(/<testcase /g);
    assert.equal(cases.length, 20);
    assert.equal((reports[arm].match(/<failure /g) ?? []).length, failures);
    return `<article><p>${arm}.xml</p><div class="grid ${failures ? "bad" : ""}">${"<i></i>".repeat(20)}</div><strong>${cases.length - failures}</strong> of ${cases.length} passed</article>`;
  }
  return frame("Guide", `<main class="row"><div><h1>Compare two DeepEval runs</h1><p>Which tests changed?</p></div>${sheet("baseline", 0)}${sheet("candidate", 20)}</main>
<footer><span>A made-up example. The second file fails by design.</span></footer>`, `
main > div {flex:none; width:520px} h1 {font-size:80px} main > div p {margin-top:20px; font-size:34px} article {width:246px; font-weight:600; font-size:24px; white-space:nowrap} article strong {font-weight:900; font-size:66px; letter-spacing:-.05em; line-height:1}
.grid {display:grid; grid-template-columns:repeat(5, 1fr); gap:6px; margin:12px 0} .grid i {aspect-ratio:1; background:var(--ink)}
.bad i {background:var(--hot); clip-path:polygon(22% 0,50% 28%,78% 0,100% 22%,72% 50%,100% 78%,78% 100%,50% 72%,22% 100%,0 78%,28% 50%,0 22%)}`);
}

function calculatorCard() {
  // The example the page opens with. Its text is checked against the pinned page.
  const page = read("templates/calculator.html");
  for (const text of ["with 96 tasks, 10% same-version disagreement and up to 30 rounds, a real 5-point drop is projected to be caught about 94 times in 100",
    "if nothing changed, CI goes red in 0 of 20,000 simulated campaigns"]) assert(page.includes(text), text);
  return frame("Test size calculator", `<main class="row"><h1>How many runs do I need to catch a drop?</h1>
<div><p>Example: 96 tasks, a 5-point drop, 10% same-version disagreement</p><p class="n"><strong>30</strong> rounds at most</p><div class="bar"><i></i></div><p>Projected to catch the drop about 94 times in 100</p></div></main>
<footer><span>If nothing changed: CI red in 0 of 20,000 simulated campaigns</span></footer>`, `
h1 {width:600px; font-size:86px} main > div {width:430px; background:#fff; padding:28px; font-size:25px} .n {margin-top:14px} strong {font-weight:900; font-size:120px; letter-spacing:-.055em; line-height:.9}
.bar {height:30px; border:3px solid; margin:16px 0} .bar i {display:block; height:100%; width:94.3%; background:var(--hot)}`);
}

const [target, draw] = cards[name];
const [width, height] = name === "icon" ? [96, 96] : [1200, 630];

// Reuse the pinned local headless driver. No checkout, download or HTTP server.
const driver = execFileSync("git", ["show", "e6128e197d66edfaae823a00af3dce7919d8cc77:dev/cdp.mjs"], {
  cwd: file("../../"), windowsHide:true,
  env:{...process.env, GIT_NO_LAZY_FETCH:"1", GIT_NO_REPLACE_OBJECTS:"1"}
});
assert.equal(createHash("sha256").update(driver).digest("hex"),
  "9a18ae3d3f1d55be910f938e1686b59ccbe8bdd1705876911dee122ade573120");
const {launchChrome} = await import("data:text/javascript;base64," + driver.toString("base64"));
const browser = await launchChrome({args:["--host-resolver-rules=MAP * ~NOTFOUND"]});
try {
  const page = await browser.newPage();
  await page.setViewport({width, height, dpr:1});
  await page.send("Network.setBlockedURLs", {urls:["http://*", "https://*"]});
  await page.goto("data:text/html;base64," + Buffer.from(draw()).toString("base64"));
  await page.evaluate(async icon => {
    await document.fonts.ready;
    if (!icon && ![...document.fonts].some(f => f.family.includes("Libre Franklin") && f.status === "loaded")) throw Error("Missing font");
    for (const element of document.querySelectorAll("body *")) {
      const box = element.getBoundingClientRect();
      if (box.right > innerWidth || box.bottom > innerHeight) throw Error("Overflow in " + element.tagName + " " + element.textContent.slice(0, 40));
    }
  }, name === "icon");
  await page.frames(2);
  assert.deepEqual(page.consoleErrors(), []);
  assert(page.network.every(r => r.url.startsWith("data:")));
  const png = await page.screenshot();
  assert.deepEqual([png.readUInt32BE(16), png.readUInt32BE(20)], [width, height]);
  writeFileSync(file(target), png);
  console.log("Generated", target, "·", width + "×" + height, "·", png.length, "bytes");
} finally {
  await browser.close();
}
