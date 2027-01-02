// The page about Random Case Draw. The picture comes from draws.json, which draws.py writes with ARCI's own code.
// The other numbers come from the replays in bench/random_cases. The build stops if a file no longer says what the page says.
import assert from "node:assert/strict";
import {footer, github, hash, header, origin, read, theme} from "../shell.mjs";

export const route = "/research/random-case-draw/";
export const headline = "Why run every task every time?";
export const title = "Random Case Draw: fewer runs to test an AI agent | ARCI";
export const description = "Random Case Draw compares two versions of an AI agent one task at a time and stops when it knows enough. See 100 draws with recorded answers, and its limits.";
export const imageAlt = "The same 106 recorded tasks twice, as columns of dots. ARCI’s default rule ran every task in 2 rounds and needed 530 runs. Random Case Draw drew single tasks and needed 338. Both say ship, which is right.";
const main = github + "/blob/main/", bench = main + "bench/random_cases/";
export const result = bench + "TABLES.md";
const recipe = main + "docs/recipes/check-change.md", contract = main + "docs/STATISTICS_RANDOM_CASES.md";

export const json = read("case-draw/draws.json");
const saved = JSON.parse(json), {tasks, draws} = saved;
const START = 8; // the page opens with draw 9, in which each rule is close to its average
const packed = draws.map(({drawn, random_cases:[, pairs], random_order:[, order], default_rule:[, plain]}) => {
  assert(/^[0-9a-z]+$/.test(drawn) && drawn.length === tasks);
  return [drawn, plain, order].join(" ");
});
const {readDraw, count, seen} = Function(read("case-draw/words.js") + "\nreturn {readDraw, count, seen}")();
const script = `"use strict";\nconst START = ${START}, DRAWS = "${packed.join("|")}".split("|");\n` + read("case-draw/words.js") + read("case-draw/page.js");

// What the text says about the picture.
const all = packed.map(readDraw), one = all[START], rules = ["cases", "plain", "order"];
const mean = Object.fromEntries(rules.map(rule => [rule, Math.round(all.reduce((sum, {runs}) => sum + runs[rule], 0) / all.length)]));
const cheaper = all.filter(({runs}) => runs.cases < runs.plain).length;
draws.forEach(({random_cases:[verdict, pairs], random_order, default_rule}, i) =>
  assert.deepEqual([verdict, random_order[0], default_rule[0], pairs], ["PASS", "PASS", "PASS", all[i].pairs]));
assert.deepEqual([draws.length, tasks, saved.limit, saved.passed_of_4240, cheaper], [100, 106, "1/10", [2653, 2654], 75]);
assert.deepEqual([one.runs, mean], [{cases:338, plain:530, order:1590}, {cases:339, plain:483, order:1548}]);
assert(all.every(({runs}) => runs.cases < runs.order) && !all.some(({runs}) => runs.cases === runs.plain));

// The replays of two real projects: runs of the whole suite if the limit is 10 and 3 points away from the loss, and right answers at 3 points.
const tables = read("../../bench/random_cases/TABLES.md"), cells = row => row.split("|").slice(1, -1).map(cell => cell.trim());
const replayed = (project, points) => {
  const [header,, ...rows] = tables.split(`\n### ${project}\n`)[1].split("\n").filter(row => row.startsWith("|")).map(cells);
  const row = rows.find(([name]) => name === points + " points away from the loss");
  return Object.fromEntries(header.map((name, i) => [name, /^([\d.]+)% \(([\d.]+)\)$/.exec(row[i])?.slice(1).map(Number)]));
};
const projects = [["miro-mcp-server", "106 tasks"], ["decafclaw", "12 to 83 tasks"]].map(([project, size]) => {
  const clear = replayed(project, 10), close = replayed(project, 3);
  const lines = [["Random Case Draw", "Random cases"], ["Default rule", "Standard"], ["Case-history rule", "Case history"], ["Random Launch Order", "Random order"]];
  for (const [, rule] of lines) assert(clear[rule][0] === 100 && clear[rule][1] >= clear["Random cases"][1], "Far from the limit, " + project);
  assert(close["Case history"][0] > close["Random cases"][0], "Near the limit, " + project);
  return [`${project}, ${size}`, lines.map(([name, rule]) => [name, clear[rule][1].toFixed(1), Math.round(close[rule][1]), Math.round(close[rule][0])])];
});

// The made-up lists of 50 tasks in which most tasks always end the same way: runs for each run of the cheapest other rule.
const [first50,, ...lists] = tables.split("\n| Suite with 50 cases |")[1].split("\n\n")[0].split("\n"), parts = lists.filter(row => row.includes("always pass")).map(row => +cells(row).at(-1));
assert(first50.trim().endsWith("Random cases / cheapest older rule |") && parts.length === 6 && parts.every(part => part >= .495 && part < .755), "The made-up lists");

// Two other pages give the averages too.
for (const [page, name] of [["research.mjs", "the default rule"], ["setup/page.html", "ARCI’s default rule"]])
  assert(read(page).includes(`In ${draws.length} draws from recorded answers of one project, it needed ${mean.cases} runs on average, and ${name} ${mean.plain}.`), page);

const guide = read("../../docs/recipes/check-change.md").replace(/\s+/g, " ");
for (const words of ["the limit for wrong verdicts [has a proof](../STATISTICS_RANDOM_CASES.md)", "outside specialist has checked it yet. [One live test](../../bench/random_cases/live/README.md)",
  "ARCI may never draw a task that broke, and a PASS can hide it.", "**A service can fail that only one version uses,**", "it does not find all of them", "**Your command starts quickly.** ARCI starts it twice for each pair.",
  "**You need `--against`, a pause, a launch ledger or the GitHub Action.** This rule does not work with them yet.", "a wrong PASS and a wrong BLOCK each stay at 2.5% at most, if the conditions below hold",
  "First ARCI checks both commands, runs all tasks once with the old version and prints the plan", "The default is `1/10`, so 10 points", "With the default margin of 1/10 that is 1,000,", "`K` pairs are `2 K` runs of one task, and the first run of the whole suite comes on top.",
  "ARCI puts the name of the task in an environment variable. With pytest [this works without a change]",
  "**Your tasks need each other.**"]) assert(guide.includes(words), "The guide no longer says: " + words);
assert(guide.includes("ARCI_CHANGE_CASE"));

// The same command as in the example of the guide.
const run = (name, file) => `--${name} 'env AGENT_PROMPT=prompts/${file}.txt python -m pytest tests/agent --junitxml={out}' \\`;
for (const line of [run("baseline", "old"), run("candidate", "new"), "--rule random-cases"]) assert(guide.includes(line), "The guide has another example");
const command = `pip install 'agent-reliability-ci>=3.17.0'
arci check-change \\
  ${run("baseline", "old")}
  ${run("candidate", "new")}
  --rule random-cases`;

const half = part => `<div>${part.map(n => `<i style="--n:${n}"></i>`).join("")}</div>`;
// One line for each rule in the same place, so that the box keeps its height when the choice changes.
const three = line => rules.map(rule => `<span class="if-${rule}">${line(rule)}</span>`).join("");
const names = {cases:"Random Case Draw", plain:"ARCI’s default rule", order:"Random Launch Order"};
const choice = (id, name, checked = "") => `<label><input type="radio" name="rule" id="${id}" autocomplete="off"${checked}>${name}</label>`;

export const caseDrawPage = day => `<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'sha256-${hash("\n" + script)}'; img-src 'self' data:; style-src 'unsafe-inline'; font-src data:; base-uri 'none'; form-action 'none'; connect-src 'none'; object-src 'none'">
<title>${title}</title>
<meta name="description" content="${description}">
<link rel="canonical" href="${origin + route}">
<link rel="icon" href="/favicon.png">
<meta property="og:url" content="${origin + route}">
<meta property="og:title" content="${headline}">
<meta property="og:description" content="${description}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="ARCI">
<meta property="og:image" content="${origin + route}random-case-draw.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="${imageAlt}">
<meta name="twitter:card" content="summary_large_image">
<style>
${theme}${read("prose.css")}${read("research.css")}${read("launch-order/style.css")}${read("case-draw/style.css")}</style>
</head><body class="research">
<a class="skip" href="#main">Skip to content</a>
${header(route)}
<main id="main">
<div class="band wide">
<div><p class="kind"><a href="/research/">Research</a>, published ${day}</p>
<h1>${headline}</h1></div>
<p>To test a new version of your AI agent, you give the same tasks to the old and the new one, again and again. With <strong>Random Case Draw</strong>, the free testing tool ARCI draws one task at a time instead, and it stops when it knows enough. <strong>With ${tasks} recorded tasks, it needed ${mean.cases} runs on average, and ARCI’s default rule ${mean.plain}.</strong> If the new version is worse than the limit you set, ARCI says ship (use it) at most 1 time in 40, or 2.5%. A wrong stop (keep the old one) is as rare.</p>
</div>
<figure class="order draws" id="draws">
<div class="who"><p id="who">Which runs did ARCI need?</p>
<div class="toggle" role="radiogroup" aria-labelledby="who">${choice("plain", "Default rule")}${choice("in-order", "Random Launch Order")}${choice("cases", "Random Case Draw", " checked")}</div></div>
<div class="instrument">
<div class="plot">
<p class="draw-key"><span>One column is one task, ${tasks / 2} above the line and ${tasks / 2} below it</span><span class="dot">One dot is two runs: old and new version</span></p>
<div class="field" id="field" role="img" aria-label="${seen(one)}" style="--plain:${one.rounds.plain};--order:${one.rounds.order}">${half(one.each.slice(0, tasks / 2))}${half(one.each.slice(tasks / 2))}</div>
</div>
<div class="says" aria-live="polite"><div>
<p class="three">${three(rule => names[rule] + " needed")}</p>
<p class="three runs">${three(rule => `<b id="runs-${rule}">${count(one.runs[rule])}</b> <small>runs</small>`)}</p>
<p>to say</p>
<strong data-said="s">Ship</strong>
<p class="truth">That is right. In these recordings, both versions passed almost equally often.</p>
<p class="three beside">${three(rule => `Average of all ${draws.length} draws: ${count(mean[rule])} runs`)}</p>
<div class="again"><button type="button" id="again" hidden>Draw again</button><p>Draw <span id="number">${START + 1}</span> of ${draws.length}</p></div>
</div></div>
</div>
<figcaption><p>These are ${tasks} tasks of a real project, recorded 40 times with each version and one AI model. We drew from these recordings ${draws.length} times and asked three rules of ARCI for their answer. The limit is a loss of 10 points. All three were right every time. Random Case Draw needed fewer runs than the default rule in ${cheaper} of the ${draws.length} draws, and more in the other ${draws.length - cheaper}.</p>
<p>First, each rule runs the old version once with all tasks. The dots do not show these ${tasks} runs, but all numbers include them. The page opens with draw ${START + 1}, because all three rules are close to their average there. The button shows the draws in the order in which a computer made them, and we left none out.</p></figcaption>
</figure>

<section class="detail" id="how">
<div><h2>How does it work?</h2></div>
<div><ol class="steps">
<li><h3>Draw one task</h3><p>ARCI draws one of your tasks, like a ticket from a hat. It runs this one task with the old and with the new version. A coin decides which version goes first. So a bad minute of your AI service is as likely to hit the one as the other.</p></li>
<li><h3>Weigh the result</h3><p>Tasks that sometimes pass and sometimes fail are drawn more often, because they tell ARCI more. In return, each of their results counts less. So over many draws, every task counts the same.</p></li>
<li><h3>Stop when it is clear</h3><p>After each pair of runs, ARCI checks whether it knows enough. It may check as often as it likes: the 2.5% holds for all checks together. You set only a maximum. If it is not clear by then, the answer is can’t tell yet.</p></li>
</ol>
<p class="links"><a href="/research/#draw-one">Try the draw with 10 tasks</a></p>
</div></section>

<section class="detail" id="saves">
<div><h2>How many runs does it save?</h2></div>
<div><p>That depends on your tasks. We replayed recorded answers of two real projects. We know the real loss there, so we can move the limit and see if a rule is right. <strong>Far from the limit, all four rules were always right, and Random Case Draw needed the fewest runs.</strong></p>
<div class="scroll"><table><caption>Runs of the whole list of tasks, on average</caption>
<thead><tr><th scope="col">Rule</th><th scope="col">Far from the limit: runs</th><th scope="col">Near the limit: runs</th><th scope="col">Near the limit: right</th></tr></thead>
${projects.map(([name, lines]) => `<tbody><tr><th colspan="4" scope="rowgroup">${name}</th></tr>${lines.map(([rule, clear, close, right]) =>
  `<tr><th scope="row">${rule}</th><td>${clear}</td><td>${close}</td><td>${right}%</td></tr>`).join("")}</tbody>`).join("\n")}</table></div>
<p class="fine">Far: the real loss is 10 points away from the limit. Near: 3 points away. One run of a list with ${tasks} tasks is ${tasks} runs of one task. The table is an average over many pairs of versions, and the picture above shows one pair, so the numbers differ. No rule may use more than 81 runs of the list. If a rule can’t tell by then, that does not count as right.</p>
<p><strong>Near the limit, it is not the best rule.</strong> The case-history rule was right more often there. But we do not recommend that rule yet, because <a href="/research/#small-losses">its promise needs a steady service</a>.</p>
<p><strong>It does not always save runs.</strong> If each of your tasks can pass or fail at any time, it needs about as many as the cheapest other rule. In made-up lists of 50 tasks in which most tasks always end the same way, it needed half to three quarters of them.</p>
<p><a href="${result}">All tables of the replays</a></p>
</div></section>

<section class="detail" id="when">
<div><h2>Use it on your own agent</h2></div>
<div><p>Use it if each run costs you time or money, most of your tasks always end the same way, and each task can run alone.</p>
<div class="copybox"><pre class="wrap"><code id="command">${command.replaceAll(">", "&gt;").split("\n").map(line => `<span>${line.replace(/--junitxml.*/, "<b>$&</b>")}</span>`).join("\n")}</code></pre><button type="button" id="copy" aria-live="polite" hidden>Copy</button></div>
<p>With pytest, your tests need no change. Any other command reads the name of the drawn task from <code>ARCI_CHANGE_CASE</code> and runs only this one. The limit is a loss of 10 points, unless you set another one with <code>--margin</code>. ARCI prints <code>PASS</code> for ship, <code>BLOCK</code> for stop and <code>INCONCLUSIVE</code> for can’t tell yet. ARCI draws at most 1,000 times, unless you set another maximum with <code>--max-pairs</code>. That makes up to 2,000 runs of one task, plus the first run of your whole list. You need version 3.17.0 or newer. <a href="${recipe}#random-cases-rule">Full guide</a></p>
<h3>What it cannot do</h3>
<ul>
<li><strong>Tell you that every single task is fine.</strong> The answer is about the average of all tasks. One broken task may never be drawn.</li>
<li><strong>See a loss that an outage hides.</strong> If a service is down, both versions fail, and no loss shows. ARCI looks for outages and stops, but it does not find all of them. A long bad time can stop the test, too. Then you get an error and no answer. So <a href="${main}docs/recipes/verdict.md#if-the-judge-can-break">let your tests report an outage as an error</a>, not as a fail.</li>
<li><strong>Balance a service that only one version uses.</strong> If you switch to another model and its service is down, the answer can be wrong.</li>
<li><strong>Handle tasks that need each other.</strong> Each task runs alone, so none can wait for the result of another.</li>
<li><strong>Save time if your command starts slowly.</strong> ARCI starts it twice for each drawn task.</li>
<li><strong>Compare with your main branch by <code>--against main</code>, run in our GitHub Action, or go on after a break.</strong> Not yet.</li>
</ul>
</div></section>

<section class="detail" id="how-sure">
<div><h2>How sure are we?</h2></div>
<div><p><strong>It is our newest rule.</strong> The 2.5% has a mathematical proof, and the program Lean has checked it step by step. The proof is about the rule, not about our Python program. We compared the two on 12,000 single pairs and 15,048 whole tests, all made up, and they never differed. No outside specialist has checked the proof yet. And the 2.5% holds <a href="${contract}#in-plain-words">under conditions</a> that ARCI cannot check for you.</p>
<p><strong>There is one live test.</strong> In it, four AI models from two companies gave fresh answers to the tasks of three open-source projects. It kept all five of our promises, and ARCI gave no wrong answer in the 84 planned tests. In 294 extra tests so far, it gave one wrong answer, and 22 times it could not tell. <a href="/research/live-test/">See what came out</a>. The numbers on this page come from recorded or made-up answers. The recorded ones come from runs of the whole list, so they do not show what changes if a task runs alone. For <a href="/research/random-launch-order/">Random Launch Order</a>, there was a live test, too.</p>
<p>You can check all of it:</p>
<ul class="check">
<li><a href="${contract}">The rule and its proof</a>, with all conditions</li>
<li><a href="${bench}lean/README.md">The proof for the computer (Lean 4)</a>, and what it does not cover</li>
<li><a href="${bench}README.md">The replays</a>, with all tables and the program</li>
<li><a href="draws.json" download>The ${draws.length} draws of the picture (JSON)</a> and <a href="${main}compare/public-site/case-draw/draws.py">the program that made them</a></li>
</ul>
<p>Found a mistake? <a href="${github}/issues">Tell us on GitHub</a>.</p>
</div></section>
</main>
${footer(route)}
<script>
${script}</script></body></html>
`;
