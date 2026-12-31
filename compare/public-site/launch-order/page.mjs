// The page about Random Launch Order. The picture comes from draws.json, which draws.py writes with ARCI's own code.
// The numbers of the live test come from its report. The build stops if a file no longer says what the page says.
import assert from "node:assert/strict";
import {footer, github, hash, header, origin, read, theme} from "../shell.mjs";

export const route = "/research/random-launch-order/";
export const headline = "A bad minute can make a good AI agent look worse";
export const title = "Random Launch Order: when a bad minute hits one version | ARCI";
export const description = "When a model service has a bad minute, many tasks fail at once and one version of your agent gets the blame. See 40 recorded rounds and how chance helps.";
export const imageAlt = "40 recorded rounds as pairs of bars, with bad minutes made by us. If the old version always runs first, the new one gets every bad minute, and ARCI’s default rule says stop, which is wrong. If chance decides, both versions get some, and Random Launch Order says ship, which is right.";
const main = github + "/blob/main/", live = main + "bench/random_order/live/";
export const result = live + "README.md";
const recipe = main + "docs/recipes/check-change.md", statistics = main + "docs/STATISTICS_RANDOM_ORDER.md", lean = main + "bench/random_order/lean/README.md";

export const json = read("launch-order/draws.json");
const saved = JSON.parse(json);
const {passed_in_first_launch:first, passed_in_second_launch:second, tasks, totals, other_campaign:other, draws} = saved;
const letter = {PASS:"s", INCONCLUSIVE:"c", BLOCK:"t"};
const packed = draws.map(({first:order, random_order, default_rule}) => {
  assert(/^[ON]{40}$/.test(order));
  return order.match(/.{4}/g).map(four => parseInt([...four].map(one => one === "O" ? 1 : 0).join(""), 2).toString(16)).join("") +
    [random_order, default_rule].map(([verdict, round]) => letter[verdict] + round).join("");
});
const script = `"use strict";\nconst TASKS = ${tasks}, FIRST = ${JSON.stringify(first)}, SECOND = ${JSON.stringify(second)};\nconst DRAWS = "${packed.join(" ")}".split(" ");\n` +
  read("launch-order/words.js") + read("launch-order/page.js");
const {readDraw, passed, ran, looks, BIG, after, beside} = Function(read("launch-order/words.js") + "\nreturn {readDraw, passed, ran, looks, BIG, after, beside}")();
draws.forEach(({first:order, random_order, default_rule}, i) => assert.deepEqual(readDraw(packed[i]), {oldFirst:[...order].map(one => one === "O"),
  rule:{said:letter[random_order[0]], round:random_order[1]}, standard:{said:letter[default_rule[0]], round:default_rule[1]}}));

// What the text says about the picture.
const one = readDraw(packed[0]), sides = passed(one.oldFirst, first, second, tasks), firsts = one.oldFirst.filter(Boolean).length;
const always = passed(first.map(() => true), first, second, tasks), [verdict, round] = saved.old_version_always_first.default_rule;
assert.deepEqual([always, verdict, round], [{old:93, fresh:56}, "BLOCK", 4]);
assert.deepEqual([firsts, sides, one.rule, one.standard], [26, {old:80, fresh:69}, {said:"s", round:35}, {said:"c", round:40}]);
assert.deepEqual([draws.length, first.length, new Set(first).size, first[0], Math.min(...second), Math.max(...second), saved.limit], [400, 40, 1, 14, 6, 10, "1/10"]);
assert.deepEqual([totals.random_order, totals.default_rule], [{PASS:397, INCONCLUSIVE:3, BLOCK:0}, {PASS:303, INCONCLUSIVE:62, BLOCK:35}]);
assert.deepEqual(other, {name:"T02", totals:{random_order:{PASS:314, INCONCLUSIVE:86, BLOCK:0}, default_rule:{PASS:363, INCONCLUSIVE:28, BLOCK:9}}});

// The live test.
const report = read("../../bench/random_order/live/result/REPORT.md"), told = read("../../bench/random_order/live/README.md").replace(/\s+/g, " ");
const row = name => report.match(new RegExp(`^\\| ${name} \\| ([\\d.]+)% \\([\\d.]+\\) \\| ([\\d.]+)% \\([\\d.]+\\) \\| [\\d.]+% \\([\\d.]+\\) \\| ([\\d.]+)% \\([\\d.]+\\) \\| ([\\d.]+) \\|$`, "m")).slice(1);
const [ship, stop, right, rounds] = row("Random order"), [plainShip, plainStop, plainRight, plainRounds] = row("Standard");
assert.deepEqual([ship, stop, right, rounds, plainShip, plainStop, plainRight, plainRounds], ["0.86", "0.74", "75.92", "23.4", "16.80", "18.84", "91.72", "12.8"]);
for (const words of ["14,880 fresh answers of a real model", "all marks were a yes", "`claude-haiku-5-5`", "| right verdicts, other two readings | at least 70% | 83.51% (80.03% to 86.94%) | 75.92% |",
  "Nearly all other campaigns had no verdict after 40 rounds.", "This explains about half of the gap.", "it met a weak spot of the rule", "The rest of the gap fits chance.", "so this is no fault in that rule",
  "no outside specialist has checked it yet", "In an easy launch, the model must pick a tool. In a hard one, it may answer without a tool, and then fewer cases pass.",
  "both sides are the same version", "one or three made-up ones, which always pass with the old version and always fail with the new one", "The two runs with real changes had large differences."]) assert(told.includes(words), "The page of the live test no longer says: " + words);
// The same table by conditions, and the two readings with the limit 10 points away.
const [wrong, plainWrong] = ["Random order", "Standard"].map(name => report.match(new RegExp(`^\\| ${name} \\|(?: [^|]+ \\|){2} ([\\d.]+)% `, "m"))[1]);
const worst = Math.max(...["same", "second", "turns", "stretches", "by chance"].flatMap(name => report.match(new RegExp(`^\\| ${name} \\| ([\\d.]+)% / ([\\d.]+)% \\|`, "m")).slice(1).map(Number)));
assert.deepEqual([wrong, plainWrong, worst], ["0.08", "2.17", 1.6]);
const [unchanged, ...kinds] = ["same", "second", "turns", "stretches", "by chance"].map(name => +told.match(new RegExp(`\\| ${name} \\| [^|]+ \\| [\\d.]+% \\| ([\\d.]+)% \\|`))[1]);
assert.deepEqual([unchanged, kinds], [100, [86.3, 44.9, 93.6, 54.7]]);
const proof = read("../../bench/random_order/lean/README.md").replace(/\s+/g, " ");
for (const words of ["they never differed: 36,001 made-up bets", "1,200 whole campaigns", "**The Python program.** The proof is about the rule written in Lean."]) assert(proof.includes(words), "The page of the proof no longer says: " + words);
const guide = read("../../docs/recipes/check-change.md").replace(/\s+/g, " ");
for (const words of ["ARCI does not shuffle your tasks", "`--max-rounds K` goes from 6 to 40. The default is 40, so at most 81 launches.", "so each of them takes at least 13 launches", "ARCI also refuses more than 400 tasks", "In GitHub Actions, set `rule: random-order`",
  "**A loss that stays on the same side of the margin,** in good and in bad conditions.", "**Fresh answers in every round.**", "Your command must not behave differently because a version runs first.",
  "**You have only a handful of tasks.**", "The draw does not help if a service fails that only one version uses", "the round shows only half of a real loss", "The default is `1/10`, so 10 points"]) assert(guide.includes(words), "The guide no longer says: " + words);

// The same command as in the first example of the guide, with this rule.
const run = (name, file) => `--${name} 'env AGENT_PROMPT=prompts/${file}.txt python -m pytest tests/agent --junitxml={out}' \\`;
for (const line of [run("baseline", "old"), run("candidate", "new")]) assert(guide.includes(line), "The guide has another example");
const command = `pip install 'agent-reliability-ci>=3.16.0'
arci check-change \\
  ${run("baseline", "old")}
  ${run("candidate", "new")}
  --rule random-order`;

const comb = turned => `<div class="comb" id="comb" role="img" aria-label="40 rounds as pairs of bars. In each round, the run that came first had the good minute and passed 14 of 15 tasks. The run that came second had the bad one and passed 6 to 10 of 15. The text next to the picture says how often the new version ran second.">${
  first.map((n, i) => `<b${turned[i] ? ' class="turned"' : ""} style="--i:${i}"><i style="--n:${n}"></i><i style="--n:${second[i]}"></i></b>`).join("")
}<span class="mark fixed" data-said="${letter[verdict]}" style="--at:${round}"></span><span class="mark drawn" id="mark" data-said="${one.rule.said}" style="--at:${one.rule.round}"></span></div>`;
const count = (name, id, fixed, drawn) => `<p class="side"><b>${name}</b><span><strong><span class="fixed">${fixed}</span><span class="drawn" id="${id}">${drawn}</span>%</strong> of tasks passed</span></p>`;
const bar = (name, value) => `<div><b>${name}</b><span><i style="width:${(value * 5).toFixed(1)}%"></i></span><strong>${value}%</strong></div>`;
const line = (name, {PASS, INCONCLUSIVE, BLOCK}) => `<tr><th scope="row">${name}</th><td>${PASS}</td><td>${INCONCLUSIVE}</td><td>${BLOCK}</td></tr>`;

const truth = `<p class="truth">In truth, both sides are the same version.</p>`;

export const launchOrderPage = day => `<!doctype html>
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
<meta property="og:image" content="${origin + route}random-launch-order.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="${imageAlt}">
<meta name="twitter:card" content="summary_large_image">
<style>
${theme}${read("prose.css")}${read("research.css")}${read("launch-order/style.css")}</style>
</head><body class="research">
<a class="skip" href="#main">Skip to content</a>
${header(route)}
<main id="main">
<div class="band wide">
<div><p class="kind"><a href="/research/">Research</a>, published ${day}</p>
<h1>${headline}</h1></div>
<p>When a model service has a bad minute, many tasks fail at once, and the version of your agent that was just running gets the blame. With <strong>Random Launch Order</strong>, the free testing tool ARCI lets chance decide which version runs first, and its answer takes that draw into account. <strong>If the new version is worse than the limit you set, ARCI says ship (use it) at most 1 time in 40, or 2.5%. A wrong stop (keep the old one) is as rare. A live test measured ${ship}% and ${stop}%.</strong></p>
</div>
<figure class="order" id="order">
<div class="who"><p id="who">Which version runs first and gets the good minute?</p>
<div class="toggle" role="radiogroup" aria-labelledby="who"><label><input type="radio" name="first" id="always" autocomplete="off">Old version always first</label><label><input type="radio" name="first" id="chance" autocomplete="off" checked>Chance decides</label></div></div>
<div class="instrument">
<div class="plot">
${count("Old version", "old", always.old, sides.old)}
${comb(one.oldFirst.map(yes => !yes))}
${count("New version", "fresh", always.fresh, sides.fresh)}
<p class="comb-key"><span>Good minute</span><span>Bad minute</span><span class="fixed answer">Answer: the comparison ends here</span><span class="drawn answer" id="key" data-said="${one.rule.said}">Answer: the comparison ends here</span></p>
</div>
<div class="says" aria-live="polite">
<div class="fixed"><p class="looks">${looks(always)}</p><p>${ran(first.map(() => true))}</p><p class="who-says">ARCI’s default rule says</p><strong data-said="t">${BIG.t}</strong><p>${after({said:"t", round})}</p>
${truth}
<p class="beside">No rule of ARCI always lets the old version go first. This shows why.</p></div>
<div class="drawn"><p class="looks" id="looks">${looks(sides)}</p><p id="ran">${ran(one.oldFirst)}</p><p class="who-says">Random Launch Order knows this and says</p><strong id="big" data-said="${one.rule.said}">${BIG[one.rule.said]}</strong><p id="after">${after(one.rule)}</p>
${truth}
<p class="beside" id="beside">${beside(one.rule, one.standard)}</p>
<div class="again"><button type="button" id="again" hidden>Draw again</button><p>Draw <span id="number">1</span> of ${draws.length}</p></div></div>
</div>
</div>
<figcaption><p>Each pair of bars is one round: one run of the old version and one of the new, on the same 15 tasks. In this recording, the first run of each round always had the good minute, and the second run the bad one. The longer the bar, the more tasks passed. The percentages cover all 40 rounds. The limit is a loss of 10 points.</p>
<p>We made the good and bad minutes ourselves, with one setting. In a good minute, the model had to pick a tool. In a bad one, it could answer without one, and it failed more tasks. No service had trouble. Both sides were the same version, so each run can stand for either one. The rounds come from our live test. We made this picture afterwards to explain the idea. It is not part of the test.</p></figcaption>
</figure>

<section class="detail" id="how">
<div><h2>What does Random Launch Order do?</h2></div>
<div><p>It lets chance decide, in each round, which version runs first. If both versions use the same service, a bad minute is then as likely to hit the old version as the new one. Only the order of the two runs is drawn. Your tasks are not shuffled.</p>
<p><strong>But a draw is not always even.</strong> In the first draw above, the old version goes first in ${firsts} of 40 rounds, and the new one still looks ${sides.old - sides.fresh} points worse. So a simple average is not enough. Random Launch Order knows which version ran first in each round, and its maths uses that. ARCI’s older rules mix the order too, but the same settings always give the same order, and their maths does not use it. The newer <a href="/research/random-case-draw/">Random Case Draw</a> tosses a coin as well.</p>
<div class="scroll"><table><caption>The same ${draws.length} draws for two recordings</caption>
<thead><tr><th scope="col">Rule</th><th scope="col">Ship, right</th><th scope="col">Can’t tell yet</th><th scope="col">Stop, wrong</th></tr></thead>
${[["The recording in the picture", totals], ["The other recording of this kind", other.totals]].map(([name, {random_order, default_rule}]) =>
  `<tbody><tr><th colspan="4" scope="rowgroup">${name}</th></tr>${line("Random Launch Order", random_order)}${line("ARCI’s default rule", default_rule)}</tbody>`).join("\n")}</table></div>
<p>Our live test has two recordings of this kind, and the picture shows the one in which Random Launch Order did better. In the other one, ARCI’s default rule found the right answer more often. But only the default rule ever said stop, and that was wrong each time. Both rules had up to 40 rounds.</p>
<p>A computer drew the ${draws.length} orders once. The button shows them in that sequence, and we left none out.</p>
<h3>Use it on your own agent</h3>
<div class="copybox"><pre class="wrap"><code id="command">${command.replaceAll(">", "&gt;").split("\n").map(one => `<span>${one.replace(/--junitxml.*/, "<b>$&</b>")}</span>`).join("\n")}</code></pre><button type="button" id="copy" aria-live="polite" hidden>Copy</button></div>
<p>In this example, each of your tests is one task and reads the prompt from the file that <code>AGENT_PROMPT</code> names. The limit is a loss of 10 points, unless you set another one with <code>--margin</code>. One comparison takes 6 to 40 rounds, so ARCI runs all your tests at most 81 times. It prints <code>PASS</code> for ship, <code>BLOCK</code> for stop and <code>INCONCLUSIVE</code> for can’t tell. You need version 3.16.0 or newer. <a href="${recipe}#random-order-rule">Full guide, also for GitHub Actions</a></p>
</div></section>

<section class="detail" id="live-test">
<div><h2>Did it hold with a real model?</h2></div>
<div><p>Yes, in one live test. On 30 December 2026, we collected 14,880 fresh answers of one model, Claude Haiku 5.5, on one project. The plan was public before the first call, and the rule met every mark that we had set.</p>
<p>We recorded 10 long comparisons of a version with itself, and added one or three made-up tasks that only the new version fails. So we know the loss exactly. Then we judged each recording with 2,000 newly drawn orders. First we set the limit exactly at the loss. That is the hardest case, because ship and stop are both wrong there.</p>
<div class="bars wrong" role="group" aria-label="How often the answer was wrong">
<p>Wrong ship</p>
${bar("Random Launch Order", ship)}
${bar("ARCI’s default rule", plainShip)}
<p>Wrong stop</p>
${bar("Random Launch Order", stop)}
${bar("ARCI’s default rule", plainStop)}
<p class="limit">The dashed line is the promise of Random Launch Order: at most 2.5% for each wrong answer.</p></div>
<p>These are averages over five kinds of conditions. In every kind, each wrong answer came in at most ${worst}%.</p>
<p>The default rule is here to show that the conditions were hard. Its own promise does not cover minutes that change between two runs, so this is no fault in it.</p>
<p><strong>Random Launch Order found the right answer less often than we had expected.</strong> With the limit 10 points away from the loss, the right answer came in ${(+right).toFixed(1)}% of the comparisons, and our forecast was 83.5%. It depends on the kind of bad minutes: from ${Math.min(...kinds)}% in the hardest kind to ${Math.max(...kinds)}% in the easiest, and ${unchanged}% if nothing changed between the runs. We looked for the reason afterwards: about half of the gap comes from tasks that passed more or less often than in the older runs behind the forecast, and one of these tasks met a weak spot of the rule. The rest fits chance. Nearly all other comparisons ended without an answer after 40 rounds.</p>
<p>The default rule was right in ${(+plainRight).toFixed(1)}% there, and sooner. But it was also wrong more often, in ${plainWrong}% against ${wrong}%. And a rule that is wrong this often at the limit is not one to rely on in such conditions.</p>
</div></section>

<section class="detail" id="when">
<div><h2>When should you use it?</h2></div>
<div><p>Use it if one run can have a better or worse minute than the next. For example, both versions call the same busy model service, or share a rate limit with other people. If your runs are steady, ARCI’s default rule mostly needs fewer of them. Random Launch Order is never the default, so you have to choose it yourself. With only a handful of tasks, it more often ends without an answer.</p>
<h3>What it cannot do</h3>
<ul>
<li><strong>Keep its promise if a bad minute hides the loss.</strong> The new version must lose more than your limit in good and in bad minutes, or in neither of them. If nearly everything fails in a bad minute, that is often not so.</li>
<li><strong>See a loss that a full outage hides.</strong> If everything fails in both runs of a round, a real loss does not show. If everything fails in one of them, only half of it shows. When that happens in many rounds, ARCI can say ship for a version that loses more than your limit. So <a href="${main}docs/recipes/verdict.md#if-the-judge-can-break">let your tests report an outage as an error</a>, not as a fail.</li>
<li><strong>Balance a service that only one version uses.</strong> If you switch to another model and its service is down, the draw does not help.</li>
<li><strong>Handle tasks that influence each other.</strong> For example, the first tasks may use up a limit that the later ones need.</li>
<li><strong>Test more than 400 tasks.</strong></li>
</ul>
</div></section>

<section class="detail" id="how-sure">
<div><h2>How sure are we?</h2></div>
<div><p><strong>A computer has checked the proof.</strong> The 2.5% has a mathematical proof, and the program Lean has checked it step by step. The proof is about the rule, not about our Python program. We compared the two on 36,001 single steps and 1,200 whole tests, all made up, and they never differed. No outside specialist has checked the proof yet.</p>
<p>It holds <a href="${recipe}#random-order-rule">under conditions</a> that ARCI cannot check for you. Some of them are in the list above. Also, every answer must be fresh, not from a cache, and your tests must not behave differently because a version runs first.</p>
<p>The live test fits the proof, but that was one model and one project. We made the good and bad minutes ourselves, so we do not know how often real services have them, or how bad they are. We tried real changes in only two runs, both with large differences.</p>
<p>You can check all of it:</p>
<ul class="check">
<li><a href="${result}">The result of the live test</a>, with all numbers and the result of each task</li>
<li><a href="${live}PLAN.md">The plan</a>, as it was before the first call</li>
<li><a href="${statistics}">The rule and its proof</a>, with all conditions</li>
<li><a href="${lean}">The proof for the computer (Lean 4)</a>, and what it does not cover</li>
<li><a href="draws.json" download>The ${draws.length} draws of the picture (JSON)</a> and <a href="${main}compare/public-site/launch-order/draws.py">the program that made them</a></li>
</ul>
<p>Found a mistake? <a href="${github}/issues">Tell us on GitHub</a>.</p>
</div></section>
</main>
${footer(route)}
<script>
${script}</script></body></html>
`;
