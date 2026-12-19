// All plotted values and downloadable rows come from the two checked reports.
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {pluginRuns} from "./plugin-runs.mjs";
import {paperTitle} from "./audit.mjs";

const read = path => readFileSync(new URL(path, import.meta.url), "utf8").replaceAll("\r\n", "\n");
const runs = pluginRuns();
const names = ["Instruction removed", "Word limit added"];
const repo = "https://github.com/ajaysurya1221/agent-reliability-ci";
const tag = repo + "/blob/v3.10.0";
const report = i => tag + "/docs/results/plugin-eval-2026-11-30/" + runs[i].id + "-report.txt";
const page = "https://arcievals.com/research/";
export const csv = [
  "comparison,round,cumulative_pairs,candidate_losses,ties,candidate_wins,pass_score,block_score,reported_verdict",
  ...runs.flatMap(({id, rounds}) => rounds.map(r =>
    [id,r.round,r.pairs,r.minus,r.zero,r.plus,r.pass,r.block,r.verdict].join(",")))
].join("\n") + "\n";

// The small home plot uses only recorded rounds. The full view also shows the unused budget.
function trend(rounds, key, horizon, width, height) {
  return rounds.map(r => [((r.round-1)/(horizon-1)*width).toFixed(2),
    ((1-r[key]/60)*height).toFixed(2)].join(",")).join(" ");
}

export function feature() {
  const {rounds} = runs[0];
  const points = trend(rounds, "block", rounds.length, 284, 96);
  return `<aside class="studyLead" aria-label="Recorded plugin comparison">
  <div><small>RESEARCH &nbsp; / &nbsp; CLAUDE CODE PLUGIN</small>
  <h2>Why did ARCI stop at round 11?</h2>
  <p>One instruction was removed. Two tasks went from 11 passes each to zero. Follow the evidence that blocked the change.</p>
  <a href="/research/" target="_blank" rel="noopener noreferrer">Replay both recorded runs <span aria-hidden="true">→</span></a></div>
  <svg viewBox="0 0 346 132" role="img" aria-label="BLOCK score rose from 1.49 to 57.37 over 11 rounds, crossing 40 in the last round.">
    <g transform="translate(5 10)">
      <path d="M0 96H284M0 64H284M0 0H284" stroke="#304561" fill="none"/>
      <path d="M0 32H284" stroke="#c1d3ec" stroke-dasharray="5 4"/>
      <defs><linearGradient id="rise" x2="0" y2="1"><stop stop-color="#ffa466" stop-opacity=".32"/><stop offset="1" stop-color="#ffa466" stop-opacity=".03"/></linearGradient></defs>
      <polygon points="0,96 ${points} 284,96" fill="url(#rise)"/>
      <polyline points="${points}" stroke="#ffa466" fill="none" stroke-width="3" stroke-linejoin="round"/>
      ${points.split(" ").map(pt => {
        const [x,y] = pt.split(",");
        return `<circle cx="${x}" cy="${y}" r="3.5" fill="#ffa466" stroke="#10213c"/>`;
      }).join("")}
      <g fill="#cddef3" font-size="13"><text y="116">Round 1</text><text x="284" y="116" text-anchor="end">11</text>
      <text x="294" y="37">40</text><text x="294" y="10" font-weight="700" fill="#ffb07a">57.37</text>
      <text x="0" y="20">BLOCK score</text></g></g></svg></aside>`;
}

function rows({id, rounds}, index) {
  return `<details><summary>${names[index]} · ${rounds.length} rounds</summary>
    <div class="raw" role="region" aria-label="${names[index]} data" tabindex="0">
    <table><caption>${id} · Cumulative pairs and printed evidence scores</caption>
    <thead><tr><th>Round</th><th>Pairs</th><th>Losses</th><th>Ties</th><th>Wins</th><th>PASS</th><th>BLOCK</th></tr></thead>
    <tbody>${rounds.map(r => `<tr><th scope="row">${r.round}</th>${[r.pairs,r.minus,r.zero,r.plus,r.pass,r.block].map(n => `<td>${n}</td>`).join("")}</tr>`).join("")}</tbody>
    </table></div><a href="${report(index)}">Original report on GitHub ↗</a></details>`;
}

export function researchPage() {
  const title = "AI agent regression testing research and recorded runs | ARCI";
  const description = "Follow two real Claude Code plugin comparisons, inspect the stopping rule round by round and check ARCI’s studies, code and limitations.";
  const script = '"use strict";\nconst runs = ' + JSON.stringify(runs) + ';\n' + read("replay.js");
  const hash = createHash("sha256").update(script).digest("base64");
  const first = runs[0].rounds;
  return `<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-${hash}'; img-src 'self' data:; style-src 'unsafe-inline'; font-src data:; base-uri 'none'; form-action 'none'; connect-src 'none'; object-src 'none'">
<title>${title}</title>
<meta name="description" content="${description}">
<link rel="canonical" href="${page}">
<link rel="icon" href="/favicon.png">
<meta property="og:url" content="${page}">
<meta property="og:title" content="${title}">
<meta property="og:description" content="${description}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="ARCI">
<meta property="og:image" content="${page}research.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="The BLOCK score crossed 40 in round 11 of a recorded six-task Claude Code plugin comparison.">
<meta name="twitter:card" content="summary_large_image">
<style>${read("../inter.css")}\n${read("research.css")}</style>
</head><body>
<a class="skip" href="#main">Skip to content</a>
<header><div class="wrap bar">
<a class="brand" href="/"><img src="/favicon.png" width="32" height="32" alt="">ARCI</a>
<nav aria-label="Analysis"><a href="/">Compare</a><a href="/switch/">Switch</a><a href="/plan/">Plan</a><a href="/research/" aria-current="page">Research</a></nav>
<a href="${repo}">GitHub ↗</a></div></header>
<main id="main" class="wrap">
<div class="intro">
<div class="eyebrow">ARCI Research &nbsp; / &nbsp; Recorded runs</div>
<h1>How ARCI decides when to stop</h1>
<p>A maintainer tested two edits to the same Claude Code plugin. With one instruction removed, two tasks failed every round. With a word limit added, the outcome stayed uncertain.</p>
<p><a href="/research/agent-evaluation-audit/"><strong>Working paper · ${paperTitle}</strong><br>Compare all 72 complete submissions and explore how missing grades vary across attempts →</a></p>
</div>
<section aria-label="Recorded evidence">
<noscript><p>The chart shows the first run. Both sets of scores are in the tables below.</p></noscript>
<div class="choices" hidden>
<button data-run="0" aria-pressed="true">Instruction removed</button><button data-run="1" aria-pressed="false">Word limit added</button>
</div>
<div class="instrument">
<div class="plot">
<div class="series"><span class="block">BLOCK <b id="block">57.37</b></span><span class="pass">PASS <b id="pass">0.00351</b></span></div>
<div class="graph" role="img" id="graph" aria-label="At round 11 the BLOCK score crossed the threshold of 40.">
<span class="tick top">60</span><span class="tick at">40</span><span class="tick mid">20</span><span class="tick bottom">0</span>
<span class="threshold">Decision threshold</span>
<span id="unused">Unused rounds</span>
<svg viewBox="0 0 760 240" preserveAspectRatio="none" aria-hidden="true">
  <defs>
    <linearGradient id="warm" x2="0" y2="1"><stop stop-color="#ffac72" stop-opacity=".32"/><stop offset="1" stop-color="#ffac72" stop-opacity=".02"/></linearGradient>
    <linearGradient id="cool" x2="0" y2="1"><stop stop-color="#70caff" stop-opacity=".32"/><stop offset="1" stop-color="#70caff" stop-opacity=".02"/></linearGradient>
  </defs>
  <polygon id="blockArea" points="0,240 ${trend(first,"block",20,760,240)} 400,240" fill="url(#warm)"/>
  <polygon id="passArea" points="0,240 ${trend(first,"pass",20,760,240)} 400,240" fill="url(#cool)"/>
  <path d="M0 0H760M0 160H760M0 240H760" stroke="#384e6a" fill="none"/>
  <path d="M0 80H760" stroke="#c5d5ed" stroke-dasharray="5 4"/>
  <polyline id="blockLine" points="${trend(first,"block",20,760,240)}" stroke="#ffac72" />
  <polyline id="passLine" points="${trend(first,"pass",20,760,240)}" stroke="#70caff" stroke-dasharray="5 4"/>
</svg>
<span id="marks" aria-hidden="true"></span><i id="cursor"></i><i id="blockDot"></i><i id="passDot"></i>
${[1,5,10,15,20].map(n => `<span class="round" style="left:${100*(n-1)/19}%">${n}</span>`).join("")}
</div>
<div class="scrub" hidden>
<button id="play">Play</button>
<button id="prev" aria-label="Previous round">←</button>
<label for="round">Round <b id="step">11</b></label>
<input id="round" min="1" max="11" value="11" type="range">
<button id="next" aria-label="Next round">→</button>
</div>
</div>
<div class="result" aria-live="polite" aria-atomic="true">
<span id="counter" class="eyebrow">Round 11 of 20</span>
<strong id="verdict">BLOCK</strong>
<p id="why">The score rose from 35.98 to 57.37, crossing 40. Nine rounds went unused.</p>
<dl><div><dt>Task pairs</dt><dd id="pairs">66</dd></div>
<div><dt>Candidate losses</dt><dd id="minus">23</dd></div>
<div><dt>Ties</dt><dd id="zero">41</dd></div>
<div><dt>Candidate wins</dt><dd id="plus">2</dd></div></dl>
</div>
</div>
<div class="context"><span>6 tasks · 10-point loss limit · 20 rounds maximum</span><div class="downloads"><a href="plugin-run.gif" download>BLOCK replay (GIF) ↓</a><a href="plugin-rounds.csv" download>All 31 rounds (CSV) ↓</a></div></div>
</section>

<section class="detail">
<div><div class="eyebrow">01 &nbsp; / &nbsp; Field notes</div><h2>What changed?</h2></div>
<div>
<h3>One instruction removed</h3>
<p>The plugin explains CI verdicts. The edit removed the instruction for explaining INCONCLUSIVE. On each of the two affected tasks the original passed 11 times and the edit passed zero. Across the six tasks, passes fell from 64 of 66 to 43 of 66.</p>
<h3>A word limit added</h3>
<p>The other edit asked for a reply under 15 words. The original passed 117 of 120 attempts and the edit passed 115. The PASS score ended at 33.55, short of 40. Neither score crossed, so the check ended INCONCLUSIVE.</p>
<p class="note">Each comparison ran once on 30 November 2026, with Haiku as both model and judge. ARCI 3.0.0 RC read the results. The chart uses the printed scores. CONTINUE means the report was still inconclusive and another round followed. These two examples cannot establish typical performance.</p>
${runs.map(rows).join("")}
<p><a href="${tag}/docs/recipes/claude-plugin-eval.md#real-runs">Run setup</a> · <a href="${repo}/tree/v3.10.0/tests/unit/integrations/real/claude_plugin_eval/plugins">Plugin versions</a></p>
</div></section>

<section class="detail">
<div><div class="eyebrow">02 &nbsp; / &nbsp; Released method</div><h2>Why 40?</h2></div>
<div><p>The default paired test starts with two evidence scores of 1. One tests for a drop beyond the allowed limit. The other tests whether the drop stays below it. ARCI checks both after each completed round and stops when one reaches 40.</p>
<p>At the default settings, the risk of a wrong PASS is at most <strong>1 in 40</strong> across a run. The same bound applies separately to a wrong BLOCK. Checking after every round is allowed. Restarting the test repeatedly spends more error budget.</p>
<p>Fix the rule, tasks, pairing and grading first. Keep every round in order and use fresh, independent trials with stable task probabilities. The software cannot verify those assumptions.</p>
<p><a href="${tag}/docs/STATISTICS_SUITE.md">Statistical proof</a> · <a href="${tag}/docs/recipes/check-change.md#when-the-error-bound-applies">Full conditions</a> · <a href="/plan/calculator/">Plan a test</a></p>
</div></section>

<section class="detail">
<div><div class="eyebrow">03 &nbsp; / &nbsp; Registered study</div><h2>What did two suites detect?</h2></div>
<div>
<p>Gate-2 collected fresh results on 96 agent tasks and 500 tool-calling tasks. For this comparison the researchers resampled results from two baseline models. How often did the opt-in interval rule detect a planted five-point drop in five rounds?</p>
<div class="bars" aria-label="BLOCK decisions out of 400 draws for each suite size">
${[[96,82],[500,392]].map(([n,count]) => `<div><b>${n} tasks</b><span><i style="width:${count/4}%"></i></span><strong>${count} / 400</strong></div>`).join("")}</div>
<p>The smaller suite caught the drop in only about one draw in five. The suites differ in content as well as size, so the gap cannot be attributed to size alone.</p>
<p><a href="${repo}/blob/9b4f9a0/plan/exec/v2/study/PREREGISTRATION-gate-2.md">Registration 1</a> · <a href="${repo}/blob/9b4f9a0/plan/exec/v2/study/PREREGISTRATION-gate-2-part-2.md">Registration 2</a> · <a href="${repo}/blob/9b4f9a0/plan/exec/v2/study/RESULT-gate-2.md">Gate-2 results</a> · <a href="${tag}/docs/STUDIES.md">Study archive</a></p>
</div></section>

<section class="detail">
<div><div class="eyebrow">04 &nbsp; / &nbsp; Research only</div><h2>When agents rarely disagree</h2></div>
<div><p>Across 345,600 simulated campaigns in 24 settings, the experimental Bellman rule made the correct decision 43.32% of the time versus 42.33% for raw agentstats K10. These rates count inconclusive runs in the denominator. Mean launches were 19.37 and 20.</p>
<p>At <strong>0.75× the margin</strong>, Bellman trailed 27.89% to 30.09% and averaged 20.70 launches to K10’s 20. In a separate development study, fitted K10 missed its error targets. Powered confirmation and independent qualification on real agents are still pending.</p>
<p>Bellman averaged over 20 launches in 11 settings. A separate experimental ledger caps any <em>K</em> consecutive admitted campaigns at <strong>20K + 60</strong> outer command launches on one trusted, persistent POSIX runner with serialized campaigns. It counts failed attempts. It cannot cap model calls or dollars inside a command.</p>
<p>ARCI 3.11.0 includes the experimental ledger as an option for <code>check-change</code>. The <a href="${repo}/blob/v3.11.0/docs/recipes/low-disagreement-shadow.md">Bellman shadow</a> is for synthetic rehearsal. Live use remains on hold. The default decision rule is unchanged.</p>
<p><a href="${repo}/blob/v3.11.0/docs/recipes/launch-ledger.md#what-gets-charged">Launch accounting</a> · <a href="/evidence/low-disagreement/">Inspect all 24 settings and the error checks →</a></p></div>
</section>

<section class="detail">
<div><div class="eyebrow">05 &nbsp; / &nbsp; Reproduction</div><h2>Run a check locally</h2></div>
<div><p>On Linux or macOS with Python 3.11 or newer, run the packaged example in a fresh environment. It deliberately breaks the candidate. Expect BLOCK and exit code 1. No model calls are needed.</p>
<pre>pip install agent-reliability-ci==3.11.0
arci check-change --example</pre>
<p><a href="https://pypi.org/project/agent-reliability-ci/3.11.0/">Python package</a> · <a href="${repo}/tree/v3.11.0">Release source</a> · <a href="${repo}/blob/v3.11.0/LICENSE">Apache 2.0</a> · <a href="/guides/ai-agent-regression-testing/">GitHub Actions guide</a></p>
</div></section>
</main><footer><a href="/">ARCI</a> · Agent Reliability CI</footer>
<script>${script}</script></body></html>`;
}
