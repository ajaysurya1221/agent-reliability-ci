// Regenerate with Node 22+, local Chrome and the same Git history as browser-checks.mjs.
// PNG encoding and rasterization vary by platform. The checked-in files are deployment inputs.
import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import {createHash} from "node:crypto";
import {readFileSync, writeFileSync} from "node:fs";
import {fileURLToPath} from "node:url";
import {fixture} from "../build.mjs";
import {selection} from "../preview-v4/selection.mjs";
import {evidence, render} from "../preview-v4/evidence.mjs";
import {pluginRuns} from "./plugin-runs.mjs";
import {displayFaces, opening} from "./journal.mjs";
import {paperTitle} from "./audit.mjs";
import {reports} from "./deepeval.mjs";

const card = process.argv[3] ?? "terminal-bench";
assert(process.argv[2] === "--write" && process.argv.length <= 4 && ["terminal-bench", "selection", "research", "audit", "journal", "deepeval"].includes(card),
  "Usage: node compare/public-site/card.mjs --write [terminal-bench|selection|research|audit|journal|deepeval]");
const file = path => new URL(path, import.meta.url);
const font = readFileSync(file("../inter.css"), "utf8");
const logo = readFileSync(file("../../docs/assets/mark.svg")).toString("base64");
const {comparison: c} = fixture(); // Checks both public input hashes and the descriptive record.
const tiles = c.tasks.map(t => Math.sign(t.newPass - t.oldPass));
const [lower, same, higher] = [-1, 0, 1].map(direction => tiles.filter(d => d === direction).length);
const score = (100 * c.newPass / c.pairs).toFixed(1);
assert.equal(c.newPass, c.oldPass);
assert.deepEqual([lower, same, higher, score], [13, 65, 11, "81.8"]);

// Each square represents one task across all five attempts, in the fixture's original order.
// Both the symbol and its background encode the direction relative to the baseline.
function tile(direction) {
  const path = direction === 0 ? "M6 12h12" : "M12 20V4M5 11l7-7 7 7";
  return `<i class="d${direction}"><svg viewBox="0 0 24 24"><path d="${path}"/></svg></i>`;
}

const header = title => `<!doctype html><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; font-src data:; style-src 'unsafe-inline'">
<style>
${font}
* {box-sizing:border-box}
body {
  margin:0; padding:42px 56px; width:1200px; height:630px;
  color:#10213c; font:560 24px Inter; letter-spacing:-.035em;
  background:radial-gradient(ellipse at 93% 28%,#e7f0ff,transparent 55%),#fbfcff;
}
header,footer,main,.legend,.legend span {display:flex; align-items:center}
header {height:60px; font-size:26px; font-weight:620}
header strong {margin:0 26px 0 13px; font-size:39px; letter-spacing:-.055em; font-weight:820}
header span {padding-left:25px; border-left:2px solid #cbd7e7; color:#3c506c}
header b {margin-left:auto; color:#135ad5; font-weight:680}
main {height:408px; justify-content:space-between}
h1 {font-size:71px; letter-spacing:-.053em; line-height:1.05; margin:0 0 38px; font-weight:755}
h1 span {display:block; color:#1057d5}
.grid {display:grid; grid-template-columns:repeat(10, 34px); gap:6px}
i {width:34px; height:34px; display:grid; place-items:center; border-radius:8px; color:white}
svg {width:72%; fill:none; stroke:currentColor; stroke-width:2.7; stroke-linecap:round; stroke-linejoin:round}
.d-1 {background:#c34420}
.d-1 svg {transform:rotate(180deg)}
.d0 {background:#d8e2f1; color:#74869f}
.d1 {background:#135ad5}
.legend {gap:28px; font-size:26px; font-weight:685}
.legend span {gap:9px}
.legend i {width:30px; height:30px; border-radius:7px}
footer {padding-top:20px; border-top:2px solid #d2dff0; justify-content:space-between; line-height:1.25}
footer small {display:block; margin-top:5px; font-size:21px; color:#465976}
footer strong {font-weight:695; font-size:26px}
footer aside {text-align:right}
</style>
<header><img width="56" height="56" src="data:image/svg+xml;base64,${logo}"><strong>ARCI</strong>
<span>${title}</span><b>arcievals.com</b></header>`;

const terminal = `${header("ForgeCode on Terminal-Bench 2.0")}
<main>
<section>
<h1>Both scored ${score}%.<span>${lower + higher} of ${c.taskCount} task<br>scores differed.</span></h1>
<div class="legend">
<span>${tile(-1)}${lower} lower</span><span>${tile(0)}${same} unchanged</span><span>${tile(1)}${higher} higher</span>
</div>
</section>
<div class="grid">${tiles.map(tile).join("")}</div>
</main>
<footer>
<div><strong>GPT-5.4 compared with Claude Opus 4.6</strong>
<small>Each square shows one task over ${c.roundCount} attempts per model.</small></div>
<aside><strong>Each passed ${c.newPass} of ${c.pairs} trials</strong><small>Public runs · Descriptive comparison</small></aside>
</footer>`;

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
    const bellman = 100 * mean("hybrid", "correct");
    const raw = 100 * mean("K10", "correct");
    assert.equal(mean("K10", "launches"), 20);
    return {n, bellman, raw, delta:bellman - raw, launches:mean("hybrid", "launches").toFixed(2)};
  }
  const all = summary([dedicated]), subset = summary(near);
  assert(all.delta > 0 && subset.delta < 0);
  function row(label, {bellman, raw, delta}) {
    // Both bars use a shared zero and the same ±2.5 percentage point scale.
    const width = Math.abs(delta) * 20;
    assert(width <= 50);
    return `<div class="row ${delta < 0 ? "negative" : "positive"}">
      <span>${label}</span><b>${bellman.toFixed(2)}%</b><b>${raw.toFixed(2)}%</b>
      <div class="axis"><div style="width:${width}%"></div></div>
      <strong>${delta < 0 ? "−" : "+"}${Math.abs(delta).toFixed(2)}</strong></div>`;
  }
  return `${header("Low-disagreement research")}
<style>
main {display:block; padding-top:29px; font-variant-numeric:tabular-nums}
h1 {font-size:66px; margin:0 0 10px}
p {margin:0 0 30px; font-size:28px; color:#3c506c}
.row {display:grid; grid-template-columns:305px 195px 185px 265px 138px; align-items:center;
  height:81px; text-align:right; white-space:nowrap; font-size:41px; letter-spacing:-.045em}
.row span {text-align:left; font-size:30px; font-weight:640; letter-spacing:-.04em}
.labels {height:46px; color:#465976; font-size:24px; font-weight:625; letter-spacing:-.02em;
  border-bottom:2px solid #d2dff0}
.labels span {font-size:24px}
.labels div:last-child {grid-column:4/6}
.positive {--tone:#135ad5}
.negative {--tone:#b43a1a}
.row strong {color:var(--tone)}
.axis {margin-left:35px; height:100%; position:relative}
.axis:before {content:""; position:absolute; left:50%; top:0; height:100%; width:2px; background:#a1b4cc}
.axis div {position:absolute; top:calc(50% - 14px); left:50%; height:28px; background:var(--tone); border-radius:4px}
.negative .axis div {left:auto; right:50%}
</style>
<main>
<h1>Bellman vs. raw agentstats K10</h1>
<p>Correct decisions in ${all.n.toLocaleString("en-US")} simulated campaigns on the dedicated panel</p>
<div class="row labels"><span>Simulated loss</span><div>Bellman</div><div>Raw K10</div><div>Bellman minus K10 (points)</div></div>
${row("All 24 settings", all)}
${row("0.75× the margin", subset)}
</main>
<footer>
<div><strong>Selection study</strong><small>Confirmation and qualification pending</small></div>
<aside><strong>Mean launches per campaign</strong>
<small>Bellman ${all.launches} overall · ${subset.launches} at 0.75× · K10 always 20</small></aside>
</footer>`;
}

function researchCard() {
  const [{id, rounds}] = pluginRuns();
  const last = rounds.at(-1);
  const threshold = 40;
  assert.deepEqual([id, last.round, last.verdict], ["v1-v3", 11, "BLOCK"]);
  assert.equal(rounds.find(row => row.block >= threshold), last);
  // Plot the report's printed scores on a linear scale at completed rounds only.
  const x = round => 120 + (round - 1) * 89;
  const y = score => 248 - score * 3.5;
  const line = rounds.map(row => x(row.round) + "," + y(row.block)).join(" ");
  return `${header("Research")}
<style>
body {background:#fbfaf5}
h1 {font-size:66px; margin:26px 0 28px}
svg {width:100%; display:block; background:#0c203b; border-radius:24px; stroke:none;
  fill:#c2d4eb; font-size:23px; font-variant-numeric:tabular-nums; letter-spacing:-.02em}
.accent {fill:#ffce72; font-weight:730}
footer {padding-top:23px; border:none; font-size:26px; color:#364b65}
</style>
<h1>Why ARCI blocked a plugin change</h1>
<svg viewBox="0 0 1088 316">
<defs><linearGradient id="wash" x2="0" y2="1">
  <stop stop-color="#47dcd5" stop-opacity=".38"/><stop offset="1" stop-color="#47dcd5" stop-opacity=".03"/>
</linearGradient></defs>
${[0,20,40,60].map(score => `<text x="75" y="${y(score) + 8}" text-anchor="end">${score}</text>
<path d="M105 ${y(score)}H${score === 60 ? 854 : 1032}" ${score === threshold ? 'stroke="#ffce72" stroke-dasharray="10 10"' :
  'stroke="#284360" stroke-width="1.5"'}/>`).join("")}
<polygon points="${x(1)},${y(0)} ${line} ${x(last.round)},${y(0)}" fill="url(#wash)"/>
<polyline points="${line}" stroke="#63e5df" stroke-width="6" fill="none"/>
${rounds.map(row => `<circle cx="${x(row.round)}" cy="${y(row.block)}" r="${row === last ? 12 : 7}"
  fill="${row === last ? "#ffce72" : "#63e5df"}" stroke="#0c203b" stroke-width="3"/>
<text x="${x(row.round)}" y="290" text-anchor="middle" class="${row === last ? "accent" : ""}">${row.round}</text>`).join("")}
<text x="85" y="290" text-anchor="end">Round</text>
<text x="119" y="78" fill="#ffffff" font-size="28" font-weight="680">BLOCK score</text>
<text x="119" y="${y(threshold) + 34}" class="accent">Threshold ${threshold}</text>
<text x="${x(last.round) - 26}" y="${y(last.block) + 11}" text-anchor="end" class="accent" font-size="36">${last.block.toFixed(2)}</text>
</svg>
<footer><strong>One recorded Claude Code comparison</strong>
<aside>${last.pairs / last.round} tasks · ${last.round} rounds · ${last.pairs} pairs</aside></footer>`;
}

function auditCard() {
  return `${header("Research / Working paper")}
<style>
body {background:#fcfcfa}
main {gap:28px}
h1 {font-size:65px;margin-bottom:28px}
h1 span {color:#00685e}
.ledger {width:385px;flex:none;background:#10253f;color:white;padding:23px 24px;border-radius:22px}
.ledger strong {font-size:28px}
.ledger small {font-size:21px;color:#d6e5f5}
.grid {grid-template-columns:repeat(10,1fr);gap:5px;margin:17px 0}
.grid i {width:29px;height:20px;border-radius:4px}
.d-1 {background:#ffbf83}.d1 {background:#79dcca}.d0 {background:#4a6687}
.grid svg {stroke:#162641}.d0 svg {stroke:white}
</style>
<main><section><h1>What Five Attempts<br>Can Tell Us About<span>Terminal-Bench 2.0</span></h1>
32,040 attempts across 89 tasks</section>
<div class="ledger"><strong>Two runs tied at ${score}%</strong>
<div class="grid">${tiles.map(tile).join("")}</div><small>${lower+higher} of ${c.taskCount} task scores differed</small></div></main>
<footer><strong>Repeatability and missing grades</strong><aside>72 submissions · 2,556 comparisons</aside></footer>`;
}
function journalCard() {
  const bytes = path => readFileSync(file(path));
  const art = bytes("press.html").toString("utf8")
    .replace(/ srcset="[^"]+" sizes="[^"]+"/g, "")
    .replace(/src="\/(art\/[a-z]+\.webp)"/g, (_, path) =>
      'src="data:image/webp;base64,' + bytes(path).toString("base64") + '"');
  const headline = opening(art).match(/<h1 [^>]+>.*?<\/h1>/)[0];
  return header("AI agent regression testing") + `<style>${displayFaces(bytes)}${bytes("press.css")}
    :root {--forest:#082e21;--paper:#fff6e6;--sans:Inter,sans-serif}
    body {margin:0;padding:30px 52px;width:1200px;height:630px;background:var(--paper);color:var(--forest)}
    header {border-bottom:1px solid;padding:0 0 22px;height:78px}
    header b, header span {color:var(--forest)}
    #journal-opening {width:100%;display:block;left:0;transform:none;container-type:inline-size}
    .journal-lead {width:100%;height:408px;display:grid;grid-template-columns:44% 56%;padding:0;align-items:center}
    #journal-title {margin:0;line-height:1}
    .press svg {stroke:none;stroke-width:1;stroke-linecap:butt;stroke-linejoin:miter}
    footer {height:72px;padding-top:18px;border-top:1px solid var(--forest);color:var(--forest);
      font:500 27px/1.25 Inter,sans-serif;justify-content:space-between;background:none;border-radius:0}
    footer b {color:#b3370f;font-size:26px}
  </style>
  <main id="journal-opening" class="journal-home" data-scene="ready">
    <div class="journal-lead">${headline}${art}</div>
  </main>
  <footer>How do you tell a bad change from a bad run?<b>Replay a real test →</b></footer>`;
}

function deepevalCard() {
  // One mark per test in the two pinned, intentionally opposite fixture reports.
  function sheet(arm, failures) {
    const cases = reports[arm].match(/<testcase /g);
    assert.equal(cases.length, 20);
    assert.equal((reports[arm].match(/<failure /g) ?? []).length, failures);
    const stroke = failures ? "M5 4L19 19M19 4L5 20" : "M3 13L9 19Q14 10 22 4";
    return `<article class="${arm}">${arm}.xml
      <div class="marks">${cases.map(() => `<svg viewBox="0 0 24 24"><path d="${stroke}"/></svg>`).join("")}</div>
      <span><strong>${cases.length - failures}/${cases.length}</strong> passed</span></article>`;
  }
  return header("Guide / JUnit XML") + `<style>${displayFaces(path => readFileSync(file(path)))}
    body {margin:0;padding:30px 52px;background:#fff6e6;color:#082e21}
    header {border-bottom:1px solid;padding:0 0 22px;height:78px}
    header b,header span {color:inherit}
    h1 {font:700 82px/.98 Newsreader;letter-spacing:-.043em;margin:0 0 20px}
    em {font:italic 460 51px/1 Newsreader;letter-spacing:-.035em}
    section {padding-top:22px}
    aside {display:flex;gap:40px;padding-right:14px}
    article {width:225px;padding:24px 21px 21px;text-align:center;transform:rotate(-5deg);
      border:2px solid #392b1e;background:#fffcf2;font-size:24px;box-shadow:4px 5px #f4deb9,6px 7px #392b1e}
    .candidate {transform:translateY(9px) rotate(4deg)}
    .marks {display:grid;grid-template-columns:repeat(5,1fr);gap:10px;border-block:2px dotted #b6a992;
      margin:14px 0 16px;padding:16px 0;color:#006755}
    .candidate .marks,.candidate strong {color:#b3370f}
    .marks svg {width:100%;stroke-width:3.7}
    article span {display:block;font-size:21px;white-space:nowrap}
    article strong {font-size:36px;letter-spacing:-.055em}
    footer {height:72px;padding-top:18px;border-top:1px solid;font:500 27px/1.25 Inter}
    footer b {color:#b3370f;font-size:26px}
  </style>
  <main>
    <section><h1>Compare two<br>DeepEval runs</h1><em>Which tests changed?</em></section>
    <aside>${sheet("baseline", 0)}${sheet("candidate", 20)}</aside>
  </main>
  <footer>Synthetic example · The candidate fails by design<b>Try it locally →</b></footer>`;
}

const html = card === "deepeval" ? deepevalCard() : card === "journal" ? journalCard() : card === "audit" ? auditCard() : card === "research" ? researchCard() : card === "selection" ? selectionCard() : terminal;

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
  await page.setViewport({width:1200, height:630, dpr:1});
  await page.send("Network.setBlockedURLs", {urls:["http://*", "https://*"]});
  await page.goto("data:text/html;base64," + Buffer.from(html).toString("base64"));
  await page.evaluate(async () => {
    await Promise.all([document.fonts.ready, ...Array.from(document.images, image => image.decode())]);
    if (![...document.fonts].some(f => f.family === "Inter" && f.status === "loaded")) throw Error("Missing Inter");
    for (const element of document.querySelectorAll("body *")) {
      const box = element.getBoundingClientRect();
      if (box.right > innerWidth || box.bottom > innerHeight) throw Error("Overflow in " + element.tagName);
    }
    if (document.querySelector("h1").offsetHeight > 225) throw Error("Unexpected headline wrap");
  });
  await page.frames(2);
  if (card === "journal") assert(await page.evaluate(() =>
    document.querySelector(".press").getBoundingClientRect().left >
    document.querySelector("#journal-title").getBoundingClientRect().right), "Art overlaps headline");
  if (card === "audit") assert.equal(await page.evaluate(() =>
    document.querySelector("h1").innerText.replace(/\s+/g," ")),paperTitle);
  if (card === "deepeval") assert(await page.evaluate(() =>
    [...document.querySelectorAll("article span")].every(score => score.scrollWidth <= score.clientWidth)),
    "Score does not fit on report");
  assert.deepEqual(page.consoleErrors(), []);
  assert(page.network.every(r => r.url.startsWith("data:")));
  const png = await page.screenshot();
  assert.deepEqual([png.readUInt32BE(16), png.readUInt32BE(20)], [1200, 630]);
  writeFileSync(file((card === "journal" ? "art/" : "") + card + ".png"), png);
  console.log("Generated", card + ".png · 1200×630 ·", png.length, "bytes");
} finally {
  await browser.close();
}
