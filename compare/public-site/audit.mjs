import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {auditViews} from "./audit-views.mjs";

export const route = "/research/agent-evaluation-audit/";
export const paperTitle = "Can We Trust AI Agent Evaluations?";
export const subtitle = "A trial-level audit of repeatability, drift and regression detection";
const site = "https://arcievals.com";
const repo = "https://github.com/ajaysurya1221/agent-reliability-ci";
const read = file => readFileSync(new URL(file,import.meta.url),"utf8").replaceAll("\r\n","\n");
const icon = readFileSync(new URL("templates/favicon.png",import.meta.url)).toString("base64");
export const headline = "How much can you trust an AI agent leaderboard?";
const origin = site+route;
const title = "AI agent leaderboard audit · 32,803 Terminal-Bench trials | ARCI";
const description = "Explore repeated tasks, tied scores, missing grades and round effects across 72 Terminal-Bench 2.0 submissions. Download the working paper and replay data.";
export const imageAlt = "An audit of 32,803 public Terminal-Bench trials. The two ForgeCode submissions tied at 364 passes but differed on 24 tasks.";

export function auditPage(data) {
  const views = auditViews(data);
  const {receipt,source,tests,pairs,submissions} = data;
  const start = pairs[views.initial];
  const first = submissions.find(s => s.id===start[0]);
  const raw = JSON.stringify(data).replaceAll("<","\\u003c").replaceAll(">","\\u003e").replaceAll("&","\\u0026");
  const script = ('"use strict";\nconst data='+raw+';\n'+auditViews.toString()+'\n'+read("audit.js")).replaceAll("\r\n","\n");
  const hash = createHash("sha256").update(script).digest("base64");
  const n = x => x.toLocaleString("en-US");
  const check = tests.round;
  const flips = submissions.map(s => s.discordance).sort((a,b)=>a-b);
  const median = (50*(flips[35]+flips[36])).toFixed(1);
  const selected = source.selected_outcomes;
  const link = "https://huggingface.co/datasets/harborframework/terminal-bench-2-leaderboard/tree/"+source.revision;
  return `<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-${hash}'; img-src 'self' data:; style-src 'unsafe-inline'; font-src data:; base-uri 'none'; form-action 'none'; connect-src 'none'; object-src 'none'">
<title>${title}</title>
<meta name="description" content="${description}">
<link rel="canonical" href="${origin}">
<link rel="icon" href="data:image/png;base64,${icon}">
<meta name="citation_title" content="${paperTitle} ${subtitle}">
<meta name="citation_author" content="ARCI Research">
<meta name="citation_pdf_url" content="${origin}paper.pdf">
<meta property="og:url" content="${origin}">
<meta property="og:title" content="${headline}">
<meta property="og:description" content="${description}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="ARCI">
<meta property="og:image" content="${origin}audit.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="${imageAlt}">
<meta name="twitter:card" content="summary_large_image">
<style>${read("../inter.css")}\n${read("research.css")}\n${read("audit.css")}</style>
</head><body>
<a class="skip" href="#main">Skip to content</a>
<header><div class="wrap bar"><a class="brand" href="/"><img src="data:image/png;base64,${icon}" width="32" height="32" alt="">ARCI</a>
<nav aria-label="Analysis"><a href="/">Compare</a><a href="/switch/">Switch</a><a href="/plan/">Plan</a></nav>
<a href="${repo}">GitHub ↗</a></div></header>
<main id="main" class="wrap">
<div class="lead">
<div><div class="eyebrow">ARCI Research &nbsp; / &nbsp; Working paper</div>
<h1>${headline}</h1>
<p>Small gaps are hard to interpret. Across <strong>180 pairs less than two points apart</strong>, including 17 exact ties, both approximate 95% intervals for the gap included zero every time. Explore all 72 submissions from Terminal-Bench 2.0.</p>
<p class="fine">Pairs share submissions. We selected them by observed scores, and the intervals do not adjust for that selection or for multiple comparisons. Including zero does not establish a tie.</p>
<div class="actions"><a class="primary" href="#compare">Explore the data ↓</a><a href="paper.pdf">Read the paper (PDF)</a></div></div>
<figure class="distribution"><figcaption>Pass rates across 72 submissions</figcaption>
<p>Each square represents one submission.</p>
${views.histogram()}
<small>The <b>80% to under 85%</b> group includes two ForgeCode runs tied at 364 of 445 passes.</small></figure></div>
<div class="numbers">
<div><strong>${n(source.raw_trials)}</strong> public attempts audited</div>
<div><strong>${n(pairs.length)}</strong> pairs · ${views.filter("ties").length} exact ties</div>
<div><strong>${median}%</strong> median disagreement on repeat attempts</div>
</div>
<p class="fine">We kept the first five attempts per task in each complete submission, ${n(source.selected_trials)} attempts in total. Disagreement measures how often two attempts at the same task split between pass and nonpass, including missing grades as nonpasses. We report the median across submissions.</p>
<div class="jump" aria-label="Sections"><a href="#compare">01 Compare</a><a href="#tasks">02 Tasks</a><a href="#rounds">03 Timing</a><a href="#replays">04 Replay</a><a href="#methods">05 Data &amp; paper</a></div>
<noscript>The opening example and tables work offline. Enable JavaScript to switch submissions and explore the replays.</noscript>
<section id="compare" class="section">
<div class="eyebrow">01 &nbsp; / &nbsp; Submissions</div><h2>Would a different run change the ranking?</h2>
<p>For the ${data.adjacent.n} neighboring entries in score order, the median gap was <strong>${data.medianGap.toFixed(2)} percentage points</strong>. The approximate fixed-task interval excluded zero for ${data.adjacent.fixed_z} of those pairs. When we accounted for variation across tasks, that count fell to ${data.adjacent.task_z}.</p>
<p>Choose any two submissions or browse pairs by score gap. A has the higher observed total. Ties use ID order and share a rank. These are ranks in this snapshot. The runs can differ in model, tools, dates and task versions.</p>
<div class="sheet">
<div data-controls hidden>
<div class="browse"><label>Browse <select id="gapFilter">
<option value="all">All pairs</option><option value="adjacent">Neighboring entries</option><option value="ties">Exact ties</option><option value="under">Under 2 points, including ties</option><option value="large">10 points or more</option><option value="errors">Pairs with missing grades</option>
</select></label><div><button id="prevPair" aria-label="Previous pair">←</button><span role="status" id="pairStatus"></span><button id="nextPair" aria-label="Next pair">→</button></div>
<button class="link" id="resetPair">Reset to ForgeCode</button></div>
<div class="two choicesRow"><label>First submission<select id="first">${views.options(start[0])}</select></label>
<label>Second submission<select id="second">${views.options(start[1])}</select></label></div></div>
<div id="comparison" role="status">${views.compare(start)}</div>
<details><summary>What do the three ranges mean?</summary>
<p><strong>Fixed tasks.</strong> An approximate 95% interval for repeating the same 89 tasks with independent attempts, using the variation within each task.</p>
<p><strong>Sampled tasks.</strong> An approximate 95% interval treating the 89 task-level differences as independent draws from a larger task population.</p>
<p><strong>Missing grades.</strong> The possible gap if missing grades on either side could have gone either way. This range excludes sampling variation.</p>
<p>The first two intervals use normal approximations and count missing grades as nonpasses. Looking at many pairs or choosing the higher-scoring side after seeing the results can distort coverage. These intervals carry no protection for that selection.</p></details>
</div>
<p class="fine">In the <a href="/case-studies/terminal-bench/">ForgeCode example</a>, GPT-5.4 scored lower than Opus 4.6 on 13 tasks and higher on 11. Randomly redistributing each task’s ten grades into two groups of five would give at least 24 changed tasks about ${(100*data.forge.differ.p).toFixed(1)}% of the time. The size of the differences tells a different story. See the paper for both tests.</p>
</section>

<section id="tasks" class="section">
<div class="eyebrow">02 &nbsp; / &nbsp; Repeatability</div><h2>Which tasks explain the difference?</h2>
<p>Each tile shows passes out of five for the <a href="#compare">selected pair</a>. Read A on top and B below. An asterisk marks missing grades. Select a tile or use the arrow keys for details.</p>
<div class="browse legend"><div><span>Passes</span>${[0,1,2,3,4,5].map(x => `<b class="n${x}">${x}</b>`).join("")}</div>
<label data-controls hidden>Tasks <select id="taskFilter"><option value="all">All 89 tasks</option><option value="changed">Different scores</option><option value="mixed">Both pass and fail within a run</option><option value="errors">Missing grades</option></select></label></div>
<div id="taskView">${views.tasksView(start,"all",null)}</div>
<p class="fine">A task that passed five times can still fail on the next attempt. Another five attempts would help distinguish a persistent difference from ordinary run-to-run variation.</p>
</section>

<section id="rounds" class="section">
<div class="eyebrow">03 &nbsp; / &nbsp; Timing and infrastructure</div><h2>Do results change together?</h2>
<p>Among ${n(source.selected_trials)} selected attempts, ${n(selected.error)} had no grade. A timeout can still have a grade. These attempts include ${n(source.selected_timeouts.pass)} passes with an agent timeout. Treating every timeout as a failure changes the question.</p>
<div class="sheet">
<div class="two choicesRow" data-controls hidden>
<label>Explore one submission<select id="submission">${views.options(first.id)}</select></label>
<label>Adjust for multiple tests<select id="adjustment">
<option value="global_holm">Holm across all tests</option><option value="holm">Holm within each diagnostic</option><option value="p">Unadjusted</option></select></label></div>
<div id="roundChart" role="status">${views.rounds(first)}</div>
<p class="fine">Round 1 groups the first attempt at each task. Tasks may start at different times. Each row contains 89 results.</p>
<div id="flags" role="status">${views.diagnostics(first,"global_holm")}</div>
</div>
<p>After adjusting across all tests, <strong>${check.global_holm} of ${check.n}</strong> submissions showed more variation in pass counts across rounds than expected under shuffled attempt order. Timing, infrastructure and agent behavior are possible explanations. These checks cannot identify the cause.</p>
<details><summary>How the diagnostics work</summary>
<p>We shuffled outcomes within each task 9,999 times. The first two checks compare variation across rounds, first counting errors as nonpasses, then keeping missing positions fixed and using graded attempts only.</p>
<p>The last two checks ask whether neighboring trials in start-time order have unusually similar outcomes or timeouts after accounting for task difficulty. N/A means the diagnostic was undefined. The table counts each diagnostic separately, so flags can overlap. A low p-value indicates a surprising pattern under the shuffle model.</p></details>
</section>

<section id="replays" class="section">
<div class="eyebrow">04 &nbsp; / &nbsp; Retrospective replay</div><h2>What could a five-round budget decide?</h2>
<p>Choose the average drop in pass probability you could tolerate. The A → B replay treats the higher score as baseline. For an A/A check, split a submission’s first four attempts per task into two groups of two and compare it with itself.</p>
<div class="sheet">
<div class="two choicesRow" data-controls hidden>
<label>Allowed drop<select id="margin"><option value="0">10 percentage points</option><option value="1">5 percentage points</option><option value="2">2 percentage points</option></select></label>
<label>Missing outcomes<select id="tolerance"><option value="0">Default error cutoff</option><option value="1">Disable cutoff for sensitivity</option></select></label>
<label>Pair budget · up to <span id="budgetNumber">5</span> rounds<input id="budget" type="range" min="1" max="5" value="5" step="1"></label>
<label>A/A split<select id="split"><option value="sequential">Attempts 1, 2 vs 3, 4</option><option value="interleaved">Attempts 1, 3 vs 2, 4</option></select></label>
<label>Replay direction<select id="direction"><option value="forward">A → B · higher score first</option><option value="reverse">B → A · lower score first</option></select></label>
</div>
<div id="replay" aria-live="polite">${views.replay(start,0,5,"sequential")}</div>
<details><summary>Read the replay correctly</summary>
<p>PASS supports a drop smaller than the margin. BLOCK signals a larger drop. INCONCLUSIVE means neither score crossed. ERROR means too many paired grades were missing. At the default cutoff, six missing pairs in the five-round plan or three in the A/A plan end the check.</p>
<p>The slider truncates the original replay at a completed round. It keeps the original error cutoff and leaves the A/A split at two rounds. The trial counts exclude discovery. Actual costs depend on your agent.</p>
</details></div>
<p class="note"><strong>Exploratory only.</strong> We chose the direction from the scores and used archived attempts. Margins and budgets here are retrospective. These decisions have no prospective error guarantee and cannot validate a release.</p>
</section>

<section id="methods" class="section">
<div class="eyebrow">05 &nbsp; / &nbsp; Reproduction</div><h2>${paperTitle}</h2>
<p>${subtitle}. ARCI Research working paper, pending review.</p>
<div class="actions"><a class="primary" href="paper.pdf" download>Download PDF ↓</a><a href="methods.md" download>Paper source (Markdown)</a><a href="results.json" download>Audit results (JSON)</a><a href="pairs.csv" download>All pairs (CSV)</a></div>
<p>For an offline demonstration, <a href="index.html" download="arci-audit.html">save this interactive page</a> and open it locally. It includes the public task summaries and replays. It reads no private files and sends no results.</p>
<details><summary>Try the local audit with two public files</summary>
<p>From the repository root with the research checkout installed, run this command using the two bundled ForgeCode files. This example follows the case study’s order, Opus then GPT. The audit command is a source preview, unavailable in PyPI 3.10.0.</p>
<pre>arci audit --baseline examples/terminal_bench/forge-opus-4.6.jsonl --candidate examples/terminal_bench/forge-gpt-5.4.jsonl --html audit.html</pre>
<p>Open <code>audit.html</code> locally. <a href="${repo}/blob/main/docs/recipes/audit.md">Audit instructions</a></p></details>
<p>The extracted <a href="${link}">Terminal-Bench 2.0 snapshot</a> contains ${source.raw_submissions} submissions at this revision. ${source.raw_submissions-source.completed_submissions} lacked full coverage. We kept the first five attempts by start time per task, normalized the task IDs and preserved missing grades. ${source.multiple_jobs} included submissions span multiple jobs. Task checksums vary across submissions, so a shared name does not guarantee identical content.</p>
<p>We reproduced the CSV from the pinned public records. The Harbor reader agreed on all 32,803 grades and timeout indicators. The export turned 197 zero costs into blanks, and the source lacks costs for ${n(receipt.cost_fields.selected.absent)} selected attempts. The data cannot support a total cost comparison. <a href="upstream.json" download>Download the source verification (JSON)</a>.</p>
<p class="fine"><a href="${repo}/tree/main/research/audit">Analysis code and reproduction instructions</a> · <a href="/research/">ARCI research</a> · <a href="/guides/ai-agent-regression-testing/">Plan a prospective check</a></p>
</section></main><footer><a href="/">ARCI</a> · ARCI Research</footer>
<script>${script}</script></body></html>`;
}
