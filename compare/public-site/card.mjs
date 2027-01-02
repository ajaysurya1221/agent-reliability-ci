// Draws the link previews and the site icon with local Chrome, in the look of the site.
// PNG encoding and rasterization vary by platform. The checked-in files are deployment inputs.
import assert from "node:assert/strict";
import {writeFileSync} from "node:fs";
import {fileURLToPath} from "node:url";
import {selection} from "../preview-v4/selection.mjs";
import {evidence, render} from "../preview-v4/evidence.mjs";
import {pluginRuns} from "./plugin-runs.mjs";
import {paperTitle} from "./audit.mjs";
import {launchChrome} from "./driver.mjs";
import {reports} from "./deepeval.mjs";
import {observed} from "../coverage.mjs";
import {realTestPage} from "./real-test/page.mjs";
import {planner} from "./calculator-page.mjs";
import {change} from "./tool.mjs";
import {dots, key} from "./missing.mjs";
import * as launchOrder from "./launch-order/page.mjs";
import * as caseDraw from "./case-draw/page.mjs";
import {heap} from "./live-test/field.mjs";
import {wrongWords} from "./live-test/page.mjs";
import {wrongCount} from "./live-test/home.mjs";
import {record} from "./live-test/record.mjs";
import {logo, read, theme} from "./shell.mjs";

const file = path => new URL(path, import.meta.url);
const cards = {
  home:["../social-card.png", homeCard], icon:["home/favicon.png", icon], touch:["home/apple-touch-icon.png", touchIcon], selection:["selection.png", selectionCard],
  research:["research.png", researchCard], audit:["audit.png", auditCard], deepeval:["deepeval.png", deepevalCard],
  calculator:["calculator.png", calculatorCard], coverage:["coverage.png", coverageCard], missing:["missing-grades.png", missingCard],
  order:["random-launch-order.png", orderCard], cases:["random-case-draw.png", caseCard], live:["live-test.png", liveCard]
};
const name = process.argv[3];
assert(process.argv[2] === "--write" && process.argv.length === 4 && Object.hasOwn(cards, name),
  "Usage: node compare/public-site/card.mjs --write " + Object.keys(cards).join("|"));

// White, with the faint rings of an open test. Colour marks an answer.
const frame = (subject, body, css = "") => `<!doctype html><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; font-src data:; style-src 'unsafe-inline'">
<style>${theme}
body {position:relative; isolation:isolate; overflow:hidden; width:1200px; height:630px; padding:44px 64px 46px; font-size:26px; line-height:1.35; display:flex; flex-direction:column; justify-content:space-between; font-variant-numeric:tabular-nums}
body::before {content:""; position:absolute; z-index:-1; inset:0; background:radial-gradient(circle at 250px 380px, #1a5a7a00 330px, #1a5a7a18 440px, #fff0 441px, #1a5a7a00 530px, #1a5a7a16 620px, #fff0 621px, #1a5a7a00 690px, #1a5a7a14 762px, #fff0 763px, #1a5a7a00 820px, #1a5a7a12 880px, #fff0 881px), conic-gradient(from 0deg at 250px 380px, #29c7ab00 30deg, #29c7ab40 56deg, #29c7ab00 73deg, #ff7a6600 107deg, #ff7a663a 122deg, #ff9c8000 150deg); mask-image:linear-gradient(90deg, #0000 26%, #000 80%)}
header, footer, .row {display:flex; align-items:center; justify-content:space-between}
header b {font-size:42px; font-weight:800; letter-spacing:-.05em; line-height:1} header .logo {width:52px; height:43px; margin-right:12px; vertical-align:-7px}
header span {margin:0 auto 0 28px; padding-top:8px; font-weight:600; color:var(--soft)} header i {font-style:normal; font-weight:600; padding-top:8px}
h1 {font-size:76px; line-height:1.02}
footer {font-weight:600}
${css}</style><header><b>${logo}</b><span>${subject}</span><i>arcievals.com</i></header>${body}`;

// The question of the home page with the picture of a real test: the page of that test at the size of a link preview.
function homeCard() {
  const page = change(realTestPage(), "<h1>A smaller model broke 26 of 96 task runs</h1>", "<h1>Did that change make your AI agent worse?</h1>");
  return change(change(page, "</head>", `<style>
.hero {height:630px} .top {padding:40px 64px; justify-content:flex-start; gap:28px} .top nav, .dock, .key, .say > p, #w3, #nu, #nd {display:none} .top::after {content:"arcievals.com"; padding-top:8px; font-size:26px; font-weight:600; color:var(--soft)}
.brand {font-size:42px} .logo {width:52px; height:43px; margin-right:12px; vertical-align:-7px}
.hero {min-height:0} .say {position:absolute; margin:0; left:64px; top:112px; bottom:150px; width:600px} h1 {font-size:75px}
.said {position:absolute; z-index:3; left:64px; bottom:48px; font-size:30px; line-height:1.35; font-weight:500} .said b {font-weight:650; color:var(--stop)}
#trail {stroke-width:6} .miss {r:5.5px} #head {r:15px} #halo {r:32px} #origin {r:9px} .word {font-size:58px}
main > section, .foot {display:none !important}</style></head>`), '<div class="dock" id="dock">',
    '<p class="said">One real test: the old version passed all 96 task runs,<br>the new one 70 of 96. ARCI’s answer: <b>stop.</b></p><div class="dock" id="dock">');
}

// The mark of the site: evidence that reached an answer.
function icon() {
  return `<!doctype html><style>body {margin:0; background:transparent} svg {display:block; width:96px; height:96px}</style><svg viewBox="0 0 64 64" fill="none" stroke-linecap="round"><rect width="64" height="64" rx="15" fill="#071c28"/><path stroke="#fff" stroke-width="6.5" d="M14 41c15 0 23-4 32-20"/><circle cx="14" cy="41" r="5.6" fill="#fff"/><circle cx="46" cy="20" r="9.4" fill="#5fe0c4"/></svg>`;
}

function selectionCard() {
  const data = evidence();
  assert.deepEqual(data, selection(fileURLToPath(file("../../"))));
  render(data); // Enforce the same reviewed JSON digest and publication flags as the evidence page.
  const [dedicated] = data.panels;
  assert.equal(dedicated.name, "Dedicated");
  const right = policy => 100 * dedicated.decisions[policy].correct / dedicated.scored;
  const row = (name, share) => `<p><span>${name}</span><b>${Math.round(share)}%</b></p><div><i style="width:${share}%"></i></div>`;
  assert(right("hybrid") > right("K10"));
  return frame("Simulation study", `<h1>When AI agents rarely disagree</h1>
<main>${row("An experimental rule was right in", right("hybrid"))}${row("A simpler check was right in", right("K10"))}</main>
<footer><span>${dedicated.scored.toLocaleString("en-US")} simulated tests. The rest ended without a correct answer.</span></footer>`, `
h1 {font-size:76px} main p {display:flex; justify-content:space-between; align-items:baseline; font-size:32px; font-weight:550} main b {font-size:64px; font-weight:500; letter-spacing:-.05em; line-height:1}
main div {height:34px; margin:12px 0 30px; border-radius:17px; overflow:hidden; background:var(--wash); box-shadow:inset 0 0 0 1px var(--line)} main div:last-child {margin-bottom:0} main i {display:block; height:100%; background:var(--ink)} main div:last-child i {background:var(--rim)}
footer {color:var(--soft)}`);
}

function researchCard() {
  const [{id, rounds}] = pluginRuns();
  const last = rounds.at(-1), threshold = 40;
  assert.deepEqual([id, last.round, last.verdict], ["v1-v3", 11, "BLOCK"]);
  assert.equal(rounds.find(row => row.block >= threshold), last);
  // Plot the report's printed scores on a linear scale at completed rounds only.
  const x = round => 90 + (round - 1) * 82, y = score => 262 - score * 4;
  const line = rounds.map(row => x(row.round) + "," + y(row.block)).join(" ");
  return frame("Research", `<h1>Why ARCI stopped a plugin change</h1>
<main><svg viewBox="0 0 1088 310">${[0,20,40,60].map(score => `<text x="66" y="${y(score) + 8}" text-anchor="end">${score}</text>
<path d="M90 ${y(score)}H1000" ${score === threshold ? 'stroke-width="4" stroke-dasharray="1 9" stroke-linecap="round"' : ""}/>`).join("")}
<polygon points="${x(1)},${y(0)} ${line} ${x(last.round)},${y(0)}"/><polyline points="${line}"/>
${rounds.map(row => `<circle cx="${x(row.round)}" cy="${y(row.block)}" r="${row === last ? 14 : 8}"/><text x="${x(row.round)}" y="300" text-anchor="middle">${row.round}</text>`).join("")}
<text x="100" y="${y(threshold) - 14}" class="big">ARCI answers at ${threshold}</text><text x="${x(last.round) - 26}" y="${y(last.block) + 12}" text-anchor="end" class="big">${last.block.toFixed(2)}</text>
</svg></main>
<footer><strong>One recorded Claude Code comparison</strong><span>${last.pairs / last.round} tasks · ${last.round} rounds · ${last.pairs} pairs</span></footer>`, `
h1 {font-size:62px} main svg {display:block; width:1072px} main svg text {fill:var(--soft); font:600 23px var(--sans)} main svg .big {fill:var(--ink); font-weight:600; font-size:36px; letter-spacing:-.03em; paint-order:stroke; stroke:#fff; stroke-width:12px}
main svg path {stroke:var(--line); stroke-width:1.5} main svg path[stroke-dasharray] {stroke:var(--ink); stroke-width:3} polygon {fill:var(--red); opacity:.16} polyline {fill:none; stroke:var(--red); stroke-width:7; stroke-linejoin:round; stroke-linecap:round} main circle {fill:var(--red); stroke:#fff; stroke-width:3}`);
}

function auditCard() {
  return frame("Working paper", `<main class="row"><h1>${paperTitle.replace("Terminal-Bench 2.0", '<span style="white-space:nowrap">Terminal-Bench 2.0</span>')}</h1>
<div><strong>72 submissions</strong><div class="grid">${"<i></i>".repeat(72)}</div>five attempts per task</div></main>
<footer><span>32,040 attempts across 89 tasks</span><span>2,556 comparisons</span></footer>`, `
h1 {width:650px; font-size:70px} main > div {width:350px; font-size:24px} strong {font-size:36px; font-weight:550; letter-spacing:-.035em}
.grid {display:grid; grid-template-columns:repeat(9, 1fr); gap:6px; margin:12px 0 10px} .grid i {aspect-ratio:1; border-radius:27%; background:var(--ink)}`);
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
main > div {flex:none; width:520px} h1 {font-size:78px} main > div p {margin-top:22px; font-size:32px; color:var(--soft)} article {width:240px; font-weight:600; font-size:23px; white-space:nowrap} article strong {font-weight:500; font-size:66px; letter-spacing:-.05em; line-height:1}
.grid {display:grid; grid-template-columns:repeat(5, 1fr); gap:6px; margin:12px 0} .grid i {aspect-ratio:1; border-radius:50%; background:var(--pale-ship); color:var(--ship); display:grid; place-items:center; font:700 22px/1 var(--sans)} .grid i::before {content:"✓"}
.bad i {background:var(--red); color:#fff; font-size:28px} .bad i::before {content:"×"}`);
}

function calculatorCard() {
  // The example the page opens with, counted as on the page.
  const {pick} = planner(read("templates/calculator.html")).run("recommend(defaults)");
  assert.deepEqual([pick.cap, (pick.score / 200).toFixed(1), pick.same.pass], [30, "94.3", 20000]);
  return frame("Test size calculator", `<main class="row"><h1>How many eval runs do I need?</h1>
<div><p>Example: 96 tasks, a 5-point drop, 10% same-version disagreement</p><p class="n"><strong>30</strong> rounds at most</p><div class="bar"><i></i></div><p>They stop the drop in about 94 of 100 simulated tests</p></div></main>
<footer><span>If nothing changed: ship in all 20,000 simulated tests</span></footer>`, `
h1 {width:590px; font-size:82px} main > div {width:440px; border-radius:28px; background:#fffffff2; box-shadow:0 0 0 1px #0a223014, 0 26px 60px -34px #0a223066; padding:32px 34px; font-size:24px} .n {margin-top:14px} strong {font-weight:500; font-size:118px; letter-spacing:-.06em; line-height:.95}
.bar {height:26px; border-radius:9px; overflow:hidden; background:var(--wash); box-shadow:inset 0 0 0 1px var(--line); margin:18px 0} .bar i {display:block; height:100%; width:94.3%; background:var(--red)}`);
}

function coverageCard() {
  // Counted from the 500 rows the page offers for download.
  const [both, , gained, lost, added, missed] = observed().map(ids => ids.length);
  assert.deepEqual([both + lost, both + gained, added, added + missed], [371, 371, 37, 48]);
  const row = (month, extra) => `<b>${month}</b><div><i style="width:${371 / 5}%"></i>${extra ? `<i class="new" style="width:${extra / 5}%"></i>` : ""}</div><strong>${371 + extra}</strong>`;
  return frame("Case study", `<h1>OpenHands resolved 37 more issues. Where did they come from?</h1>
<main>${row("April", 0)}${row("June", added)}</main>
<footer><span class="key">452 issues submitted in both runs: 371 resolved in each</span><span class="key new">48 submitted only in June: 37 resolved</span></footer>`, `
h1 {font-size:70px; max-width:1040px} footer {font-size:22px}
main {display:grid; grid-template-columns:auto 1fr auto; align-items:center; gap:20px 28px; font-size:32px} main b {font-weight:600} main strong {font-size:58px; font-weight:500; letter-spacing:-.05em; line-height:1}
main div {display:flex; height:56px; border-radius:16px; overflow:hidden; background:var(--wash); box-shadow:inset 0 0 0 1px var(--line)} main i {background:var(--ink)} .new {--fill:repeating-linear-gradient(135deg, var(--ink) 0 4px, #c3d0d6 4px 10px)} main .new {background:var(--fill)}
.key::before {content:""; display:inline-block; width:26px; height:26px; margin-right:12px; border-radius:7px; vertical-align:-5px; background:var(--fill, var(--ink))}`);
}

// One dot per clear win, from the saved count.
function missingCard() {
  const saved = JSON.parse(read("../../research/compare-check/terminal-bench.json"));
  const without = Math.round(saved["without the over a tenth, settled"] / saved["without the over a tenth, could be undone"]);
  assert.equal(saved["over a tenth missing"], 3);
  assert.deepEqual([saved["ignored, settled"], saved["ignored, settled, could be undone"], saved.pairs], [1330, 146, 2016]);
  return frame("1,330 pairs with a clear winner", `<h1>Missing grades could undo <b>1 in 9</b> clear Terminal-Bench wins</h1>
<main>${dots(saved, 70)}</main><footer>${key(saved)}<span>Without the three with the most gaps: 1 in ${without}</span></footer>`, `
h1 {font-size:62px; max-width:1040px} h1 b {font-weight:inherit; white-space:nowrap} .wins {display:block; width:1050px} footer {font-size:25px}
.wins-key {display:flex; gap:34px} .wins-key span::before {content:""; display:inline-block; width:18px; height:18px; margin-right:11px; border-radius:50%; vertical-align:-1px; box-sizing:border-box; border:5px solid var(--red)} .wins-key span + span::before {border-color:var(--rim); background:var(--rim)}`);
}

// The same 40 rounds twice: with the old version always first, and in the first draw on the page.
function orderCard() {
  const {passed_in_first_launch:first, passed_in_second_launch:second, old_version_always_first:always, draws:[draw]} = JSON.parse(launchOrder.json);
  assert.deepEqual([always.default_rule, draw.random_order], [["BLOCK", 4], ["PASS", 35]]);
  const comb = (order, name, rule, answer, right) => `<section><p>${name}</p><aside>Old</aside><aside>New</aside><div>${[...order].map((one, i) => {
    const bars = [`<i style="height:${first[i] * 5}px"></i>`, `<i class="bad" style="height:${second[i] * 5}px"></i>`];
    return `<b>${(one === "O" ? bars : bars.reverse()).join("")}</b>`;
  }).join("")}</div><p>${rule}: <strong class="${answer}">${answer}</strong>, ${right}</p></section>`;
  return frame("40 recorded rounds, bad minutes made by us", `<h1>${launchOrder.headline}</h1>
<main class="row">${comb("O".repeat(40), "Old version always first", "ARCI’s default rule", "stop", "wrong")}${comb(draw.first, "Chance decides", "Random Launch Order", "ship", "right")}</main>
<footer><span class="key">Good minute</span><span class="key bad">Bad minute</span><span>In truth, both versions are the same.</span></footer>`, `
h1 {font-size:64px; max-width:980px} section {width:512px; display:grid; grid-template:auto 85px 85px auto / 58px 1fr} section p {grid-column:1 / -1; font-weight:600} section div + p {font-size:29px} aside {align-self:center; font-size:23px; font-weight:600; color:var(--soft)} strong {font-weight:650} .stop {color:var(--stop)} .ship {color:var(--ship)}
section div {grid-area:2 / 2 / 4 / 3; align-self:center; display:flex; justify-content:space-between; height:148px} section b {display:grid; grid-template-rows:72px 72px; row-gap:4px; width:8px} section i {border-radius:9px; background:var(--ink); align-self:end} section i + i {align-self:start} section .bad {background:var(--rim)}
footer {justify-content:flex-start; gap:36px; font-size:25px} footer :last-child {margin-left:auto} .key::before {content:""; display:inline-block; width:9px; height:26px; margin-right:12px; border-radius:9px; vertical-align:-4px; background:var(--ink)} .key.bad::before {height:18px; background:var(--rim); vertical-align:-1px}`);
}

// The first picture of the page twice: with the default rule, and with Random Case Draw.
function caseCard() {
  const {tasks, draws} = JSON.parse(caseDraw.json), {drawn, random_cases:[verdict, pairs], default_rule:[control, rounds]} = draws[8];
  assert.deepEqual([tasks, verdict, control], [106, "PASS", "PASS"]);
  const field = (name, runs, each) => `<section><p>${name}</p><div>${[each.slice(0, 53), each.slice(53)].map(half =>
    `<div>${half.map(n => `<b>${"<i></i>".repeat(n)}</b>`).join("")}</div>`).join("")}</div><p><strong>${runs}</strong> runs, then <strong class="ship">ship</strong></p></section>`;
  return frame("106 recorded tasks", `<h1>${caseDraw.headline}</h1>
<main class="row">${field("ARCI’s default rule", tasks * (1 + 2 * rounds), [...drawn].map(() => rounds))}${field("Random Case Draw", tasks + 2 * pairs, [...drawn].map(n => parseInt(n, 36)))}</main>
<footer><span>A column is a task. A dot is a run of the old and one of the new version.</span></footer>`, `
h1 {font-size:76px; max-width:1040px} section {width:512px} section p {font-weight:600} section p + div {margin:14px 0 16px} section div div {display:flex; height:62px; align-items:flex-end; border-bottom:1.5px solid var(--ink)} section div div + div {align-items:flex-start; border:0}
section b {flex:1; display:grid; gap:1px; justify-items:center; padding:1px 0} section i {width:8.4px; height:8.4px; border-radius:50%; background:var(--ink)} strong {font-size:34px; font-weight:600; letter-spacing:-.03em} .ship {color:var(--ship)} footer {font-size:25px}`);
}

// Every planned test of the live test as a dot, on the side of the limit where it belongs.
function liveCard() {
  const {first, every, planned} = record, more = every.wrong - first.wrong, {at, svg} = heap(planned, 1072, 9, 3);
  return frame("A live test on three open-source AI projects", `<h1>${first.clear} tests. ${wrongWords(first.wrong)}</h1>
<main style="--at:${at.toFixed(2)}%"><p><b class="ship">“Ship” is right here</b><b class="stop">“Stop” is right here</b></p><div>${svg}</div></main>
<footer><span>${more ? `In the extra tests, ARCI gave ${wrongCount(more)}.` : "The plan and five promises were public before the first test."}</span></footer>`, `
h1 {font-size:76px} main p {position:relative; height:44px; font-size:30px; font-weight:600; letter-spacing:-.02em} main p b {font-weight:600; position:absolute; left:0} main p .stop {left:calc(var(--at) + 16px); color:var(--stop)} .ship {color:var(--ship)}
main div {position:relative; padding:22px 0 12px; border-radius:26px; background:linear-gradient(90deg, #c8efe4, #eefaf6 calc(var(--at) - 1px), #fff3f0 var(--at), #ffd3cc)} main div::after {content:""; position:absolute; left:var(--at); top:-44px; bottom:0; border-left:3px dotted var(--ink)}
main svg {display:block; width:100%} path {fill:none; stroke-linecap:round} .ship .all {stroke:var(--ship)} .stop .all {stroke:var(--red)} circle {fill:#fff; stroke:#4d6270; stroke-width:2.5} footer {font-size:38px; letter-spacing:-.025em; line-height:1.1}`);
}

const [target, draw] = cards[name];
const small = {icon:[96, 96], touch:[180, 180]}[name];
const [width, height] = small ?? [1200, 630];

// A phone cuts the corners itself, so this one fills the whole square.
function touchIcon() {
  return icon().replaceAll("96px", "180px").replace(' rx="15"', "");
}

const browser = await launchChrome({args:["--host-resolver-rules=MAP * ~NOTFOUND"]});
try {
  const page = await browser.newPage();
  await page.setViewport({width, height, dpr:1});
  await page.send("Network.setBlockedURLs", {urls:["http://*", "https://*"]});
  await page.emulate({reducedMotion:"reduce"}); // the finished picture, not the start of the animation
  await page.goto("data:text/html;base64," + Buffer.from(draw()).toString("base64"));
  await page.evaluate(async icon => {
    await document.fonts.ready;
    if (!icon && ![...document.fonts].some(f => f.family.includes("Red Hat Display") && f.status === "loaded")) throw Error("Missing font");
    await new Promise(done => setTimeout(done, icon ? 0 : 400));
    for (const element of document.querySelectorAll("body *")) {
      const box = element.getBoundingClientRect();
      if (!box.width || element.closest(".stage, .skip")) continue; // the light runs past the edge on purpose
      if (box.right > innerWidth || box.bottom > innerHeight) throw Error("Overflow in " + element.tagName + " " + Math.round(box.right) + "×" + Math.round(box.bottom) + " " + element.textContent.trim().slice(0, 40));
    }
  }, Boolean(small));
  await page.frames(2);
  assert.deepEqual(page.consoleErrors(), []);
  assert(page.network.every(r => r.url.startsWith("data:")));
  // The corners outside the icon stay see-through, also on a dark browser tab.
  if (name === "icon") await page.send("Emulation.setDefaultBackgroundColorOverride", {color:{r:0, g:0, b:0, a:0}});
  const png = await page.screenshot();
  assert.deepEqual([png.readUInt32BE(16), png.readUInt32BE(20)], [width, height]);
  writeFileSync(file(target), png);
  console.log("Generated", target, "·", width + "×" + height, "·", png.length, "bytes");
} finally {
  await browser.close();
}
