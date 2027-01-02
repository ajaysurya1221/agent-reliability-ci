import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {auditViews} from "./audit-views.mjs";
import {chevron, code, copyScript} from "./copy.mjs";
import {footer, header, read as styles, theme} from "./shell.mjs";

export const route = "/research/agent-evaluation-audit/";
export const paperTitle = "What Five Attempts Can Tell Us About Terminal-Bench 2.0";
export const subtitle = "Repeatability, missing grades and regression detection across 72 submissions";
const site = "https://arcievals.com";
const repo = "https://github.com/ajaysurya1221/agent-reliability-ci";
const examples = "https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/compare/fixture/support";
const read = file => readFileSync(new URL(file,import.meta.url),"utf8").replaceAll("\r\n","\n");
const origin = site+route;
const description = "Compare 72 Terminal-Bench 2.0 submissions across 89 tasks. Explore repeatability, missing grades and what five attempts can reveal about regressions.";
export const imageAlt = "What five attempts reveal on Terminal-Bench 2.0. Explore 72 submissions, task coverage and disagreement.";

export function auditPage(data, day) {
  const icon = readFileSync(new URL("home/favicon.png",import.meta.url)).toString("base64");
  const views = auditViews(data);
  const {receipt,source,tests,pairs,submissions,tasks,aa,structure,verdicts,planning} = data;
  const start = pairs[views.initial];
  const interactive = {submissions,tasks,tests,aa,structure,pairs,verdicts};
  const raw = JSON.stringify(interactive).replaceAll("<","\\u003c").replaceAll(">","\\u003e").replaceAll("&","\\u0026");
  const script = ('"use strict";\nconst data='+raw+';\n'+auditViews.toString()+'\n'+read("audit.js")+copyScript).replaceAll("\r\n","\n");
  const hash = createHash("sha256").update(script).digest("base64");
  const n = x => x.toLocaleString("en-US");
  const rate = x => (x*100).toFixed(1)+"%";
  const graded = structure.mean_graded_rates;
  const missing = structure.errors_by_round;
  const issues = repo+"/issues";
  const selected = source.selected_outcomes;
  const link = "https://huggingface.co/datasets/harborframework/terminal-bench-2-leaderboard/tree/"+source.revision;
  return `<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-${hash}'; img-src 'self' data:; style-src 'unsafe-inline'; font-src data:; base-uri 'none'; form-action 'none'; connect-src 'none'; object-src 'none'">
<title>${paperTitle} | ARCI</title>
<meta name="description" content="${description}">
<link rel="canonical" href="${origin}">
<link rel="icon" href="data:image/png;base64,${icon}"><link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta name="citation_title" content="${paperTitle}">
<meta name="citation_pdf_url" content="${origin}paper.pdf">
<meta property="og:url" content="${origin}">
<meta property="og:title" content="${paperTitle}">
<meta property="og:description" content="${description}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="ARCI">
<meta property="og:image" content="${origin}audit.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="${imageAlt}">
<meta name="twitter:card" content="summary_large_image">
<style>
${theme}${styles("prose.css")}${styles("research.css")}${styles("audit.css")}</style>
</head><body class="audit">
<a class="skip" href="#main">Skip to content</a>
${header(route)}
<main id="main">
<div class="band">
<div><p class="kind"><a href="/research/">Research</a>, working paper published ${day}</p>
<h1>${paperTitle.replace("Terminal-Bench 2.0", '<span class="nw">$&</span>')}</h1>
<p>What changes when an agent tries the same task again? Across 72 submissions, <strong>missing grades nearly tripled</strong> from the first attempt to the fourth. The mean pass rate on graded attempts varied by less than one percentage point.</p>
<div class="actions"><a class="btn" href="#compare">Explore the data</a><a href="paper.pdf">Read the paper (PDF)</a></div></div>
<figure class="distribution"><figcaption>Pass rates across 72 submissions</figcaption>
<p>Each square represents one submission on 89 tasks.</p>
${views.histogram()}
<div class="scoreControl" data-controls hidden>
<label for="scoreBand">Pass rate</label><output for="scoreBand" id="bandReadout">${views.bandLabel(16)}</output>
<input id="scoreBand" type="range" min="0" max="19" step="1" value="16">
</div>
<small>The bars count submissions. Inspect the two highest-scoring submissions with complete grades below.</small></figure></div>
<div class="numbers">
<div><strong>${n(source.raw_trials)}</strong> public attempts audited</div>
<div><strong>${n(pairs.length)}</strong> pairs · ${views.filter("ties").length} exact ties</div>
<div><strong>${(100*structure.median_graded_discordance).toFixed(2)}%</strong> median share of graded pairs that disagree</div>
</div>
<p class="fine sample">We kept the first five attempts per task in each complete submission, ${n(source.selected_trials)} attempts in total. Disagreement measures how often two graded attempts at the same task split between pass and fail. Counting missing grades as nonpasses raises the median across submissions to ${(100*structure.median_discordance).toFixed(2)}%.</p>
<nav class="contents" aria-label="Sections">
<a href="#compare">Compare scores</a><a href="#tasks">Inspect tasks</a>
<a href="#rounds">Check timing</a><a href="#replays">Replay decisions</a>
<a href="#methods">Data and paper</a>
</nav>
<noscript>The opening example and tables work offline. Enable JavaScript to switch submissions and explore the replays.</noscript>
<section id="compare" class="section">
<h2>Would a different run change the ranking?</h2><p class="kind">Submissions</p>
<p><span data-controls hidden>Choose two submissions or browse pairs by score gap. </span>We label the higher score A. Ties share a rank in this snapshot and appear in ID order. The runs can differ in model, tools, dates and task versions.</p>
<div class="sheet">
<div data-controls hidden>
<div class="browse"><label>Browse <select id="gapFilter">
<option value="all">All pairs</option><option value="adjacent">Neighboring entries</option><option value="ties">Exact ties</option><option value="under">Under 2 points, including ties</option><option value="large">10 points or more</option><option value="errors">Pairs with missing grades</option>
</select></label><div class="pair-nav"><button id="prevPair" aria-label="Previous pair">${chevron("back")}</button><span role="status" id="pairStatus"></span><button id="nextPair" aria-label="Next pair">${chevron("on")}</button></div>
<button class="link" id="resetPair">Reset to opening pair</button></div>
<div class="two choicesRow"><label>First submission<select id="first">${views.options(start[0])}</select></label>
<label>Second submission<select id="second">${views.options(start[1])}</select></label></div></div>
<div id="comparison" role="status">${views.compare(start)}</div>
<details><summary>What do the three ranges mean?</summary>
<p><strong>Fixed tasks.</strong> An approximate 95% interval for repeating the same 89 tasks with independent attempts, using the variation within each task.</p>
<p><strong>Sampled tasks.</strong> An approximate 95% interval treating the 89 task-level differences as independent draws from a larger task population.</p>
<p><strong>Missing grades.</strong> The possible gap if missing grades on either side could have gone either way. This range excludes sampling variation.</p>
<p>The first two intervals use normal approximations and count missing grades as nonpasses. Looking at many pairs or choosing the higher-scoring side after seeing the results can distort coverage. These intervals carry no protection for that selection.</p></details>
</div>
<p class="pairLinks"><a href="#tasks">See the 89 tasks</a> <a href="#replays">Replay this pair</a></p>
<h3>How close were neighboring scores?</h3>
<p>For the ${data.adjacent.n} neighboring entries in score order, the median gap was <strong>${data.medianGap.toFixed(2)} percentage points</strong>. The approximate fixed-task interval excluded zero for ${data.adjacent.fixed_z} of those pairs. When we accounted for variation across tasks, that count fell to ${data.adjacent.task_z}.</p>
<p id="planning" class="note"><strong>How many repeats would tell two neighbors apart?</strong> We estimated it for one look at the end, a two-sided 5% test and an 80% chance of detecting the gap. The estimate uses a normal approximation, each observed gap and the variance seen in five attempts. For the ${planning.positive_adjacent} neighboring pairs with a gap, the median is ${Math.round(planning.median_positive)} attempts per task on each side. If the 15 tied pairs count as needing infinitely many attempts, it is ${Math.round(planning.median_with_ties)}. With the sample variance instead, the medians are ${Math.round(planning.median_positive_sample_variance)} and ${Math.round(planning.median_with_ties_sample_variance)}. These are planning estimates from noisy observations.</p>
<p class="fine">Across <strong>180 pairs less than two points apart</strong>, including 17 exact ties, both approximate 95% intervals for the gap included zero. Pairs share submissions. We selected them by observed scores, and the intervals do not adjust for selection or multiple comparisons. Including zero does not establish a tie.</p>
<p class="fine">Task coverage can also move a score. In a separate <a href="/case-studies/evaluation-coverage/">OpenHands comparison</a>, 37 additional resolutions came from issues without an earlier submission. Here we inspect repeated grades on the same task list.</p>
</section>

<section id="tasks" class="section">
<h2>Which tasks explain the difference?</h2><p class="kind">Repeatability</p>
<p>Each tile is one task of the <a href="#compare">selected pair</a>: passes out of five, A on top and B below. An asterisk marks missing grades. <span data-controls hidden>You see the tasks with different scores first. Select a tile or use the arrow keys for details.</span></p>
<div class="browse legend"><div><span>Passes</span>${[0,1,2,3,4,5].map(x => `<b class="n${x}">${x}</b>`).join("")}</div>
<label data-controls hidden>Tasks <select id="taskFilter"><option value="all">All 89 tasks</option><option value="changed">Different scores</option><option value="mixed">Both pass and fail within a run</option><option value="errors">Missing grades</option></select></label></div>
<div id="taskView">${views.tasksView(start,"all",null,false)}</div>
<p class="fine">A task that passed five times can still fail on the next attempt. Another five attempts would help distinguish a persistent difference from ordinary run-to-run variation.</p>
</section>

<section id="rounds" class="section">
<h2>What changed across attempts?</h2><p class="kind">Timing and infrastructure</p>
<p>Missing grades rose from ${missing[0]} on the first attempt to ${missing[3]} on the fourth, then fell to ${missing[4]} on the fifth. The mean pass rate on graded attempts stayed between <strong>${rate(Math.min(...graded))} and ${rate(Math.max(...graded))}</strong>. Those averages can hide differences across submissions.</p>
<div class="sheet timing two">
<div><h3>Missing grades by attempt</h3>
<div id="roundChart">${views.rounds()}</div>
<p class="fine">Attempt 1 groups the first start for each task across 72 submissions. Start times can be hours apart. The last column averages the graded pass rate of each submission.</p></div>
<div><h3>Timing checks</h3>
<div id="signals" role="status">${views.diagnostics("global_holm")}</div>
<label data-controls hidden>Adjust for multiple tests<select id="adjustment">
<option value="global_holm">Holm across all tests</option><option value="holm">Holm within each diagnostic</option><option value="nominal">Unadjusted</option></select></label></div>
</div>
<p>After Holm adjustment across 282 tests, pass counts varied more than expected under shuffled attempt order for <strong>${tests.round.global_holm} of ${tests.round.n}</strong> submissions. For graded rates, ${tests.graded.global_holm} of ${tests.graded.n} met the same threshold. These patterns cannot establish a cause or assign fault. <a href="${issues}">Suggest a correction on GitHub</a>.</p>
<p>Among ${n(source.selected_trials)} selected attempts, ${n(selected.error)} had no grade. An agent timeout can still receive a grade. These attempts include ${n(source.selected_timeouts.pass)} passes with a timeout. Check the verifier’s rules before treating every timeout as a failure.</p>
<details><summary>How the diagnostics work</summary>
<p>We shuffled outcomes within each task 9,999 times. The first two checks compare variation across rounds, first counting errors as nonpasses, then keeping missing positions fixed and using graded attempts only.</p>
<p>The last two checks ask whether neighboring trials in start-time order have unusually similar outcomes or timeouts after accounting for task difficulty. The table counts signals among submissions where the check was defined. Signals can overlap. The unadjusted view counts p-values below 0.05. The Holm views count adjusted p-values at or below 0.05.</p></details>
</section>

<section id="replays" class="section">
<h2>What could a <span class="nw">five-round</span> budget decide?</h2><p class="kind">Retrospective replay</p>
<p><span data-controls hidden>Choose how far the pass rate could fall before you would stop the change. </span>The replay takes A, the higher score, as the old version and B as the new one. An A/A check compares a submission with itself by splitting its first four attempts per task into two groups of two.</p>
<p class="note"><strong>Exploratory only.</strong> We chose the direction from the scores and used archived attempts. Margins and budgets here are retrospective. These decisions have no prospective error guarantee and cannot validate a release.</p>
<div class="sheet">
<div class="two choicesRow" data-controls hidden>
<label>Allowed drop<select id="margin"><option value="0">10 percentage points</option><option value="1">5 percentage points</option><option value="2">2 percentage points</option></select></label>
<label>Missing outcomes<select id="tolerance"><option value="0">Default error cutoff</option><option value="1">Disable cutoff for sensitivity</option></select></label>
<label>Pair budget: up to <span id="budgetNumber">5</span> rounds<input id="budget" type="range" min="1" max="5" value="5" step="1"></label>
<label>A/A split<select id="split"><option value="sequential">Attempts 1, 2 vs 3, 4</option><option value="interleaved">Attempts 1, 3 vs 2, 4</option></select></label>
<label>Replay direction<select id="direction"><option value="forward">From A, the higher score, to B</option><option value="reverse">From B, the lower score, to A</option></select></label>
</div>
<div id="replay" aria-live="polite">${views.replay(start,0,5,"sequential")}</div>
<details><summary>Read the replay correctly</summary>
<p>“Ship” means there was enough evidence that the drop is smaller than the margin. “Stop” means there was enough evidence that it is larger. “Can’t tell yet” means there was not enough evidence for either. The paper and the downloads use the words that the program prints: <code>PASS</code>, <code>BLOCK</code> and <code>INCONCLUSIVE</code>.</p>
<p>“Error” means too many paired grades were missing. At the default cutoff, six missing pairs in the five-round plan or three in the A/A plan end the check.</p>
<p>The slider truncates the original replay at a completed round. It keeps the original error cutoff and leaves the A/A split at two rounds. The trial counts exclude discovery. Actual costs depend on your agent.</p>
<p>Without the cutoff, missing pairs still count against both answers. ARCI’s planner refuses an allowance that large, so this view is only for exploring.</p>
</details></div>
</section>

<section id="methods" class="section">
<h2>Data and paper</h2><p class="kind">Reproduction</p>
<p>${paperTitle}: ${subtitle[0].toLowerCase() + subtitle.slice(1)}.</p>
<p class="note"><strong>Working paper, maintained by Ajay Surya Senthilrajan.</strong> AI agents performed the analysis, wrote the code, drafted the paper and reviewed the work. The AI reviewer also wrote the earlier report this study corrects. Independent human review is pending. <a href="${issues}">Corrections are welcome</a>.</p>
<p>This retrospective study cannot isolate model effects or estimate a failure rate for the industry.</p>
<div class="actions"><a class="btn" href="paper.pdf" download>Download PDF</a><a href="methods.md" download>Paper source (Markdown)</a><a href="results.json" download>Public results (JSON)</a><a href="pairs.csv" download>All pairs (CSV)</a></div>
<p class="fine">This page and its downloads name submissions for score comparisons. They show timing checks and self-comparisons in aggregate. The GitHub research archive retains submission-level results for reproduction.</p>
<p>For an offline demonstration, <a href="index.html" download="arci-audit.html">save this interactive page</a> and open it locally. The task summaries and replays work without a connection. Save any downloads in the same folder to open them offline. The page reads no private files and sends no results.</p>
<details><summary>Try the local audit with two public files</summary>
<p>Save the two <a href="${repo}/tree/main/compare/fixture/support">synthetic support files</a> in an empty folder. Download <a href="${examples}/baseline.jsonl">baseline.jsonl</a> and <a href="${examples}/candidate.jsonl">candidate.jsonl</a> with those names.</p>
<p>From that folder, use a Python 3.11 or newer virtual environment. This example compares two invented support agents.</p>
${code("python -m pip install agent-reliability-ci==3.17.0\narci audit --baseline baseline.jsonl --candidate candidate.jsonl --margin 1/20 --html audit.html")}
<p>Open <code>audit.html</code> locally. This separate exercise has 20 changed task scores. The audit makes no model calls and issues no release verdict. <a href="${repo}/blob/v3.17.0/docs/recipes/audit.md">Audit instructions</a></p></details>
<p>The extracted <a href="${link}">Terminal-Bench 2.0 snapshot</a> contains ${source.raw_submissions} submissions at this revision. ${source.raw_submissions-source.completed_submissions} had too few attempts per task. We kept the first five attempts by start time per task, normalized the task IDs and preserved missing grades. ${source.multiple_jobs} included submissions span multiple jobs. Task checksums vary across submissions, so a shared name does not guarantee identical content.</p>
<p>We reproduced the CSV from the pinned public records. The Harbor reader agreed on all 32,803 grades and timeout indicators. The export turned 197 zero costs into blanks, and the source lacks costs for ${n(receipt.cost_fields.selected.absent)} selected attempts. The data cannot support a total cost comparison. <a href="upstream.json" download>Download the source verification (JSON)</a>.</p>
<p class="fine links"><a href="${repo}/tree/v3.17.0/research/audit">Analysis code and reproduction instructions</a> <a href="/research/">ARCI research</a> <a href="/guides/ai-agent-regression-testing/">Plan a prospective check</a></p>
</section></main>${footer(route)}
<script>${script}</script></body></html>`;
}
