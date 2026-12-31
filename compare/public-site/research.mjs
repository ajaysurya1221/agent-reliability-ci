// All plotted values and downloadable rows come from the two checked reports.
import assert from "node:assert/strict";
import {pluginRuns} from "./plugin-runs.mjs";
import {paperTitle,route as audit} from "./audit.mjs";
import {auditViews} from "./audit-views.mjs";
import {chart, outage} from "./release-315.mjs";
import {picture} from "./home/proof.mjs";
import {footer, hash as digest, header, read, theme} from "./shell.mjs";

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

// The study of 21 real changes. The table counts its published verdicts, and the build stops if the text no longer fits.
const history = "../../bench/decafclaw_history/";
const checked = (() => {
  const rows = [["21 prompt changes, Claude Haiku 5.5", 0, 0, 0], ["13 of them again, <span class=\"nw\">GPT-6 Luna</span>", 0, 0, 0],
    ["4 switches of the model", 0, 0, 0], ["13 switches from Haiku to Luna, added later", 0, 0, 0]];
  for (const line of read(history + "results/verdicts.csv").trim().split("\n").slice(1)) {
    const [run, , , verdict] = line.split(","), at = ["PASS", "BLOCK", "INCONCLUSIVE"].indexOf(verdict);
    if (at < 0 || /-sonnet$/.test(run)) continue; // cut off and made again, or never checked
    rows[/haiku-to-luna/.test(run) ? 3 : /-to-/.test(run) ? 2 : /-luna/.test(run) ? 1 : 0][at + 1]++;
  }
  rows.push(["All", ...[1, 2, 3].map(at => rows.reduce((sum, row) => sum + row[at], 0))]);
  assert.deepEqual(rows.map(row => row.slice(1)), [[20, 0, 1], [10, 0, 3], [3, 0, 1], [0, 6, 7], [33, 6, 12]]);
  assert(read(history + "README.md").includes("none of the 39 verdicts that we could check was wrong"));
  return rows;
})();

// The list at the top. The build stops if a file no longer says these numbers.
const live = read("../../bench/random_order/live/result/REPORT.md");
assert.match(live, /^\| Random order \| 0\.86% \([^)]*\) \| 0\.74% /m);
const findings = [
  ["/research/random-launch-order/", "A bad minute no longer has to decide the answer", "Random Launch Order promises at most 2.5% wrong answers of each kind. A live test with 14,880 fresh answers measured 0.86% and 0.74%. A computer has checked the proof.", "Live test and proof"],
  ["/research/missing-grades/", "Missing grades could undo 1 win in 9", "We compared 64 public Terminal-Bench 2.0 submissions with each other. In 146 of 1,330 clear wins, the runs without a grade could undo the lead.", "Count of public results"],
  [audit, "The same agent can get two different grades", "In the median of 72 Terminal-Bench submissions, one attempt passed and the other failed in 14.58% of the pairs.", "Working paper"],
  ["/case-studies/evaluation-coverage/", "A score rose by 37, but not on the tasks both runs did", "Two OpenHands runs on SWE-bench Verified each solved 371 of the issues that both of them handed in.", "Case study"],
  ["#small-losses", "A loss close to your limit is hard to see", "The default rule then often runs out of rounds. A newer rule finds more of these losses. We do not recommend it yet.", "Limit of ARCI"],
  ["#service-down", "A broken service can hide a real loss", "If most tasks fail at once, ARCI can say ship for a worse version. It warns you, but it misses most smaller outages.", "Limit of ARCI"]
];

// The small home plot uses only recorded rounds. The full view also shows the unused budget.
function trend(rounds, key, horizon, width, height) {
  return rounds.map(r => [((r.round-1)/(horizon-1)*width).toFixed(2),
    ((1-r[key]/60)*height).toFixed(2)].join(",")).join(" ");
}

function rows({id, rounds}, index) {
  return `<details><summary>${names[index]} · ${rounds.length} rounds</summary>
    <div class="raw" role="region" aria-label="${names[index]} data" tabindex="0">
    <table><caption>${id} · Cumulative pairs and printed evidence scores</caption>
    <thead><tr><th>Round</th><th>Pairs</th><th>Losses</th><th>Ties</th><th>Wins</th><th>PASS</th><th>BLOCK</th></tr></thead>
    <tbody>${rounds.map(r => `<tr><th scope="row">${r.round}</th>${[r.pairs,r.minus,r.zero,r.plus,r.pass,r.block].map(n => `<td>${n}</td>`).join("")}</tr>`).join("")}</tbody>
    </table></div><a href="${report(index)}">Original report on GitHub ↗</a></details>`;
}

export function researchPage(submissions) {
  const title = "AI agent regression testing research and recorded runs | ARCI";
  const description = "See how ARCI answered on 21 real changes to an AI agent, explore 72 Terminal-Bench submissions and replay two recorded tests round by round.";
  const script = '"use strict";\nconst runs = ' + JSON.stringify(runs) + ';\n' + read("replay.js");
  const hash = digest(script);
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
<style>
${theme}${read("home/field.css")}${read("prose.css")}${read("research.css")}</style>
</head><body class="research">
<a class="skip" href="#main">Skip to content</a>
${header("/research/")}
<main id="main">
<div class="band">
<h1>How often is ARCI right?</h1>
<div class="deck"><p>ARCI tests whether a change made an AI agent worse. Here is every study behind it, with the numbers, the limits and what went wrong.</p></div>
</div>
<section class="opening" aria-labelledby="opening-title">
<h2 id="opening-title">39 decisions on a real agent. Not one was wrong.</h2>
${picture}
<p class="opening-note"><i class="ring" aria-hidden="true"></i>The other 12 times, ARCI said “can’t tell yet”. In six of them, the new version lost more than our limit. <a href="#real-changes">See the study</a></p>
</section>
<section class="findings" aria-labelledby="findings-title">
<h2 id="findings-title">What we found</h2>
<ol>
${findings.map(([href, finding, text, kind]) => `<li><h3><a href="${href}">${finding}</a></h3><p>${text}</p><span>${kind}</span></li>`).join("\n")}
</ol>
<p class="more">Also on this page: <a href="#recording">replay a recorded test</a>, <a href="#method">why ARCI stops at 40</a>, <a href="#trials">what 96 tasks can catch</a>, <a href="#simulations">agents that rarely disagree</a> and <a href="#run-local">run it yourself</a>.</p>
</section>
<section class="detail" id="real-changes">
<div><h2>Is ARCI’s answer right?</h2><p class="kind">Check on real changes</p></div>
<div><p>decafclaw is an open source agent from another project. From April to December 2026, the main text of its prompt changed 21 times. We asked ARCI about each change, with a limit of 5 points. We asked about 13 of them again with a second model, and about 17 switches where only the model changed. To measure the real loss, both versions also did every task 30 more times.</p>
<table><thead><tr><th scope="col">Comparisons</th><th scope="col">Ship</th><th scope="col">Stop</th><th scope="col">Can’t tell yet</th></tr></thead>
<tbody>${checked.map(([name, ...counts]) => `<tr><th scope="row">${name}</th>${counts.map(n => `<td>${n}</td>`).join("")}</tr>`).join("")}</tbody></table>
<p><strong>ARCI said ship or stop 39 times, and none of these decisions was wrong.</strong> That is no proof of ARCI’s error limit. The 33 “ship” answers were easy: the loss was less than 2.5 points each time. All 6 “stop” answers come from a part that we added after the first results.</p>
<p>“Can’t tell yet” does not mean harmless. In 12 of the 13 switches from Haiku to Luna, the loss was 5 points or more. ARCI stopped 6 of them and could not tell for the other 6. Two of those lost much more than the limit: 10.6 points in a test with 12 tasks, and 9.1 points in a test with 39 tasks. To see such a loss, a test needs more tasks or more rounds.</p>
<p>This is one project and four models, and the test looks only at the first tool that the agent picks. The 21 changes build on each other, so they are not 21 separate examples. Seven more comparisons with Claude Sonnet 5.6 ended with ship. Nothing checked them, so the table leaves them out.</p>
<p>In this study, one comparison with a small model and at most 20 rounds costs up to about $2.50. Here a task is only one call, and the provider keeps the long prompt between calls. A test of your own agent can cost much more. <a href="${repo}/blob/main/bench/decafclaw_history/README.md#the-results">The plan, all results and what went wrong</a></p>
<p>Two earlier trials, on <a href="${repo}/blob/main/bench/hermes_trial/README.md#the-real-runs">hermes-agent</a> and <a href="${repo}/blob/main/bench/decafclaw_trial/README.md#the-real-run">decafclaw</a>, also ended with ship. There nobody knew the real loss.</p>
</div></section>

<section class="detail" id="bad-minutes">
<div><h2>What if a bad minute hits just one version?</h2><p class="kind">Live test of Random Launch Order</p></div>
<div><p>Then many of its tasks fail at once, and it looks worse than it is. For this, ARCI has a rule called Random Launch Order. You have to choose it yourself. It promises at most 2.5% for each kind of wrong answer. In one live test with 14,880 fresh answers of a real model, it was 0.86% and 0.74%. That was with the limit exactly at the real loss, where every ship and every stop is wrong. A computer has also checked the proof of the 2.5%, step by step.</p>
<p>The test had one model and one project, and we made the bad minutes ourselves. With the limit 10 points away, the right answer came in 75.9% of the comparisons, less often than we had expected. <a href="/research/random-launch-order/">See how it works, in one picture</a></p>
</div></section>

<section class="detail" id="small-losses">
<div><h2>Can it see a small loss?</h2><p class="kind">Experimental, not recommended yet</p></div>
<div><p>If the real loss is close to your limit, ARCI’s default rule often runs out of rounds. Since version 3.15.0, ARCI has another rule for this case, the case-history rule. It compares each task with its own earlier rounds. So if only the new version fails a task, and does so every time, that no longer looks like chance.</p>
${chart()}
<p>Far from the limit, the default rule is quicker, also if nothing changed. The case-history rule needs at least 13 launches before it can say ship or stop. Most of the versions we compared do not follow each other. For the three real updates among them, the default rule was right in 51% of the replays at 2 points, and the case-history rule in 85%. At 3 points it was 92% and 97%.</p>
<p><strong>We do not recommend the case-history rule yet.</strong> In this test, hardly any launch was good or bad as a whole. Real services have such moments, and then it can be wrong far more often. In a made-up example, a service was down for both versions in 15% of the rounds. The case-history rule said ship, wrongly, in 29% of the tests, the default rule in 5%. If a bad moment can hit just one of the two versions, use <a href="/research/random-launch-order/">Random Launch Order</a> instead. It does not help if the service is down for both.</p>
<p>You get the default rule unless you choose another one. <code>--rule case-history</code> turns the case-history rule on. Also set your limit to the loss that you still accept, for example <code>--margin 1/20</code> for 5 points. <a href="${repo}/blob/v3.16.0/docs/recipes/check-change.md#case-history-rule">How to use it</a></p>
<p>Both rules allow at most a 1 in 40 chance of each wrong answer, <a href="${repo}/blob/v3.16.0/docs/STATISTICS_CASE_HISTORY.md">under conditions</a> that ARCI cannot check for you. For the case-history rule, a computer has checked <a href="${repo}/blob/v3.16.0/bench/case_history/lean/README.md">the proof</a> step by step. <a href="${repo}/blob/v3.16.0/bench/case_history/miro/TABLES.md">Every table of this test</a></p>
</div></section>

<section class="detail" id="service-down">
<div><h2>What if a service is down?</h2><p class="kind">Made-up example</p></div>
<div><p>A judge or an API can break while a test runs. Then most or all tasks can fail at once. If this hits the old version, it can hide a real loss. If it hits the new version, ARCI can say stop for a version that is fine.</p>
${outage()}
<p>Since version 3.15.0, ARCI warns you and names the round. <strong>The warning does not change the answer.</strong> After a wrong “ship”, the check in a pull request stays green. So read the logs. If a service was down, repair it, let your command report such results as errors, and start one new test. If the agent itself broke, the answer counts. Do not start again just to lose the warning. <a href="${repo}/blob/v3.16.0/docs/recipes/check-change.md#launches-in-which-far-fewer-tasks-passed">What to do after a warning</a></p>
<p>The warning misses most smaller outages, and with few tasks even some full ones. So no warning does not mean that nothing was down. And if many of your tasks depend on one thing, it can name a round in which nothing was down. <a href="${repo}/blob/v3.16.0/bench/low_launches/TABLES.md">How often it comes</a></p>
</div></section>

<section class="detail" id="missing">
<div><h2>Can missing grades undo a win?</h2><p class="kind">Count of public results</p></div>
<div><p>Some runs crash and never get a grade. We compared 64 of the Terminal-Bench submissions with each other, 2,016 pairs in all. Just 2.3% of the runs we counted had no grade. Leave those runs out, and 1,330 pairs have a clear winner. In <strong>146 of them, 1&nbsp;in&nbsp;9</strong>, the missing grades could undo the win: the lead would no longer be clear. Three submissions hold almost half of the gaps. Without them it is 1&nbsp;in&nbsp;15.</p>
<p><a href="/research/missing-grades/">Read the whole finding</a>, with an example and all 2,016 pairs.</p>
<div class="bars winners" role="group" aria-label="Pairs with a clear winner, out of 2,016">
<div><b>Left out</b><span><i style="width:${100*1184/2016}%"></i><i class="undone" style="width:${100*146/2016}%"></i></span><strong>1,330</strong></div>
<div><b>Counted both ways</b><span><i style="width:${100*1184/2016}%"></i></span><strong>1,184</strong></div>
<div><b>Not allowed</b><span><i style="width:${100*28/2016}%"></i></span><strong>28</strong></div></div>
<p>The bars show how many pairs get a clear winner when gaps are left out, counted both ways or not allowed at all. Red marks the 146. <code>arci compare</code> counts each missing grade both ways, as the best and as the worst it could have been.</p>
<p>We then tested the command on made-up results in which nothing had changed on average. In one case, each failed test of the new version had a 70% chance to be missing from its file. With 60 tests, a plain script then named a false winner in up to 60.5% of comparisons. <code>arci compare</code> did so in up to 0.4%. It stayed at or under 0.8% in every case where the files show what is missing. Some faults leave no mark, and they fool it too: when reruns replaced failed runs, it named a false winner in up to 100%.</p>
<p>The caution has a price. With every grade of 60 tests and a true gain of 20 points, it named the winner in 37.4% of comparisons and the script in 57.6%.</p>
<p><a href="${repo}/blob/main/docs/results/compare-check.md">Every table, and the limits we set before the test</a> · <a href="/compare/">Compare your own results</a></p>
</div></section>

<section class="detail" id="repeats">
<div><h2>Does the same agent get the same grade twice?</h2><p class="kind">Working paper</p></div>
<div><p>Not always. We studied five attempts per task across 89 tasks and compared the graded attempts at each task two at a time. In the median of 72 Terminal-Bench submissions, one attempt passed and the other failed in <strong>14.58%</strong> of these pairs.</p>
<figure class="spread"><figcaption>Pass rates across 72 submissions</figcaption>
${auditViews(submissions).histogram()}
<p>Each square is one submission on 89 tasks. The chart shows overall scores, not how often repeats disagreed.</p></figure>
<p><a href="${audit}">${paperTitle}</a> · <a href="${audit}paper.pdf">The paper (PDF)</a> · <a href="${repo}/blob/v3.16.0/docs/recipes/audit.md">Audit your own saved evaluations</a></p>
</div></section>

<section class="detail" id="coverage">
<div><h2>Why did a score rise by 37?</h2><p class="kind">Case study</p></div>
<div><p>A newer OpenHands run resolved 37 more issues on SWE-bench Verified than an older one. On the issues that both runs handed in, each resolved 371. <a href="/case-studies/evaluation-coverage/">Reproduce the comparison from the two reports</a>.</p></div>
</section>

<section id="recording" aria-labelledby="recording-title">
<div class="recording-head">
<h2 id="recording-title">When should testing stop?</h2>
<p>In a separate experiment, we tested two edits to a Claude Code plugin. Each round put both versions through the same six tasks. BLOCK is ARCI’s word for stop, PASS for ship.<span id="replayHint" hidden> Pick an edit and press Play to follow the evidence.</span></p>
</div>
<noscript><p>The chart shows the first run. Both sets of scores are in the tables below.</p></noscript>
<div class="choices" role="group" aria-label="Recorded plugin edit" hidden>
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
  <polygon id="blockArea" points="0,240 ${trend(first,"block",20,760,240)} 400,240"/>
  <polygon id="passArea" points="0,240 ${trend(first,"pass",20,760,240)} 400,240"/>
  <path d="M0 0H760M0 160H760M0 240H760"/>
  <path class="limit" d="M0 80H760"/>
  <polyline id="blockLine" points="${trend(first,"block",20,760,240)}"/>
  <polyline id="passLine" points="${trend(first,"pass",20,760,240)}"/>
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
<span id="counter">Round 11 of 20</span>
<strong id="verdict" data-state="BLOCK">BLOCK</strong>
<p id="why">The edit showed evidence of a drop beyond 10 points. The BLOCK score rose from 35.98 to 57.37, crossing 40 with nine rounds left.</p>
<dl><div><dt>Task pairs</dt><dd id="pairs">66</dd></div>
<div><dt>New version worse</dt><dd id="minus">23</dd></div>
<div><dt>Ties</dt><dd id="zero">41</dd></div>
<div><dt>New version better</dt><dd id="plus">2</dd></div></dl>
</div>
</div>
<div class="context"><span>6 tasks · 10-point loss limit · 20 rounds maximum</span><div class="downloads"><a href="#method">Why 40?</a><a href="plugin-run.gif" download>BLOCK replay (GIF) ↓</a><a href="plugin-rounds.csv" download>All 31 rounds (CSV) ↓</a></div></div>
</section>

<section class="detail" id="edits">
<div><h2>The two edits</h2><p class="kind">Field notes</p></div>
<div>
<h3>One instruction removed</h3>
<p>The plugin explains CI verdicts. The edit removed the instruction for explaining INCONCLUSIVE. On each of the two affected tasks the original passed 11 times and the edit passed zero. Across the six tasks, passes fell from 64 of 66 to 43 of 66.</p>
<h3>A word limit added</h3>
<p>The other edit asked for a reply under 15 words. The original passed 117 of 120 attempts and the edit passed 115. The PASS score ended at 33.55, short of 40. Neither score crossed, so the check ended INCONCLUSIVE.</p>
<p class="note">Each comparison ran once on 30 November 2026, with Haiku as both model and judge. ARCI 3.0.0 RC read the results. The chart uses the printed scores. CONTINUE means the report was still inconclusive and another round followed. These two examples cannot establish typical performance.</p>
${runs.map(rows).join("")}
<p><a href="${tag}/docs/recipes/claude-plugin-eval.md#real-runs">Run setup</a> · <a href="${repo}/tree/v3.10.0/tests/unit/integrations/real/claude_plugin_eval/plugins">Plugin versions</a></p>
</div></section>

<section class="detail" id="method">
<div><h2>Why 40?</h2><p class="kind">Released method</p></div>
<div><p>Before testing, we chose how far the average pass rate may fall. Here that limit was 10 percentage points. The chart shows two <strong>evidence scores</strong>. Both start at 1 in the default paired test. BLOCK tests for a drop beyond the limit. PASS tests whether the drop stays below it. ARCI checks both after each completed round and stops when one reaches 40.</p>
<p>At the default settings and under the conditions below, the risk of a wrong PASS is at most <strong>1 in 40</strong> across a run. The same bound applies separately to a wrong BLOCK. Checking after every round is allowed. Restarting the test until it gives an answer is not: each new test adds its own chance of a wrong one.</p>
<p>Fix the rule, tasks, pairing and grading first. Keep every round in order and use fresh trials, independent across tasks and rounds, with stable task probabilities. Which version runs first must not matter. Record broken runs as errors. The software cannot verify those assumptions.</p>
<p><a href="${tag}/docs/STATISTICS_SUITE.md">Statistical proof</a> · <a href="${tag}/docs/recipes/check-change.md#when-the-error-bound-applies">Full conditions</a> · <a href="/plan/calculator/">Plan a test</a></p>
</div></section>

<section class="detail" id="trials">
<div><h2>Can 96 tasks catch a five-point drop?</h2><p class="kind">Registered study</p></div>
<div>
<p>We collected fresh results on 96 agent tasks and 500 tool-calling tasks. For this comparison we resampled the results of two baseline models. With a five-point drop planted, how often did the opt-in interval rule say stop within five rounds? It says stop once the drop is clearly above two points. The draws reuse the same collected rounds, so they are not independent.</p>
<div class="bars" aria-label="Stop decisions out of 400 draws for each suite size">
${[[96,82],[500,392]].map(([n,count]) => `<div><b>${n} tasks</b><span><i style="width:${count/4}%"></i></span><strong>${count} / 400</strong></div>`).join("")}</div>
<p>The smaller suite caught the drop in only about one draw in five. The suites differ in content as well as size, so the gap cannot be attributed to size alone.</p>
<p><a href="${repo}/blob/9b4f9a0/plan/exec/v2/study/PREREGISTRATION-gate-2.md">Registration 1</a> · <a href="${repo}/blob/9b4f9a0/plan/exec/v2/study/PREREGISTRATION-gate-2-part-2.md">Registration 2</a> · <a href="${repo}/blob/9b4f9a0/plan/exec/v2/study/RESULT-gate-2.md">Results</a> · <a href="${repo}/blob/main/docs/STUDIES.md">Study archive</a></p>
</div></section>

<section class="detail" id="simulations">
<div><h2>When agents rarely disagree</h2><p class="kind">Research only</p></div>
<div><p>When two versions almost always get the same grade, only a few tasks can tell them apart. In 345,600 simulated tests we compared an experimental ARCI rule, called Bellman, with the check of the agentstats package with ten runs per version, called K10. Bellman gave the correct answer in 43.32% of them and K10 in 42.33%. A test that ends without an answer does not count as correct. On average, Bellman launched the test command 19.37 times and K10 20 times.</p>
<p>When the true drop was three quarters of the limit, K10 was ahead, with 30.09% to 27.89%, and Bellman needed more launches, 20.70 on average.</p>
<p>These are simulations only, and they do not show that Bellman is better. The confirmation study and an independent check on real agents have not been done. ARCI 3.16.0 has the rule only for <a href="${repo}/blob/v3.16.0/docs/recipes/low-disagreement-shadow.md">rehearsals on made-up data</a>. The default rule is unchanged.</p>
<p><a href="/evidence/low-disagreement/">Inspect all 24 settings and the error checks →</a></p></div>
</section>

<section class="detail" id="run-local">
<div><h2>Run a check locally</h2><p class="kind">Reproduction</p></div>
<div><p>On Linux or macOS with Python 3.11 or newer, run the packaged example in a fresh environment. Its new version is broken on purpose. Expect <code>BLOCK</code>, ARCI’s word for stop, and exit code 1. No model calls are needed.</p>
<pre tabindex="0">pip install agent-reliability-ci==3.16.0
arci check-change --example</pre>
<p><a href="https://pypi.org/project/agent-reliability-ci/3.16.0/">Python package</a> · <a href="${repo}/tree/v3.16.0">Release source</a> · <a href="${repo}/blob/v3.16.0/LICENSE">Apache 2.0</a> · <a href="/guides/ai-agent-regression-testing/">GitHub Actions guide</a></p>
</div></section>
</main>${footer("/research/")}
<script>${script}</script></body></html>`;
}
