// Build arcievals.com from verified sources. Only the explicit outputs below are deployed.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {writeFileSync, mkdirSync, readFileSync} from "node:fs";
import {dirname, join} from "node:path";
import {fileURLToPath} from "node:url";
import {runInNewContext} from "node:vm";
import {footer, github, hash, header, maintainer, origin, read, theme} from "./shell.mjs";
import {cardAlt, homePage} from "./home/home.mjs";
import {change, toolPage} from "./tool.mjs";
import {csv, researchPage} from "./research.mjs";
import * as missing from "./missing.mjs";
import * as launchOrder from "./launch-order/page.mjs";
import * as security from "./security.mjs";
import {code, withCopy} from "./copy.mjs";
import {deepEvalGuide, guide, reports} from "./deepeval.mjs";
import {pairedGuide, planningExample} from "./paired-guide.mjs";
import {version} from "../build.mjs";
import {promptfooFixture} from "../onboarding.mjs";
import {auditData} from "./audit-data.mjs";
import {route as audit, auditPage, paperTitle, subtitle} from "./audit.mjs";
import * as studyPage from "./coverage-study.mjs";
import {prepare} from "../calculator.mjs";
import {digest, selection} from "../preview-v4/selection.mjs";
import {checkPage} from "../preview-v4/preview.mjs";
import {evidence, render} from "../preview-v4/evidence.mjs";
import {imageAlt, lowDisagreementPage, route as research} from "./low-disagreement.mjs";

assert.equal(process.argv.length, 3, "Usage: node compare/public-site/build.mjs <empty external directory>");
const root = fileURLToPath(new URL("../../", import.meta.url));
const lab = "/research/";
const study = "/case-studies/evaluation-coverage/";
const archive = "/case-studies/terminal-bench/";
const ciGuide = "/guides/ai-agent-regression-testing/";
const guidesList = "/#guides"; // the footer has the list
const bytes = path => readFileSync(new URL(path, import.meta.url));
const pins = {
  ...JSON.parse(read("../preview-v4/baseline-v1.json")),
  ...JSON.parse(read("template-pins.json"))
};
const files = new Map(), pages = new Map();
const dates = JSON.parse(read("dates.json"));
function day(path, which) {
  const date = dates[path]?.[which];
  assert(date, `dates.json needs the ${which} day of ${path}`);
  return `<time datetime="${date}">${new Date(date + "T00:00Z").toLocaleDateString("en-GB",
    {day:"numeric", month:"long", year:"numeric", timeZone:"UTC"}).replaceAll(" ", "&nbsp;")}</time>`;
}
function pinned(path, data) {
  assert.equal(digest(data), pins[path], "Public source changed: " + path);
  return data;
}
function picture(path, file, size = [1200, 630]) {
  const png = bytes(file);
  assert.deepEqual([png.readUInt32BE(16), png.readUInt32BE(20)], size, file);
  files.set(path, png);
}
const styled = (html, ...sheets) => html.replace(/<style>[\s\S]*?<\/style>/, () => "<style>\n" + theme + sheets.map(read).join("") + "</style>");

pages.set("/", homePage());

// The three analysis routes use the same executable and local data handling.
// Restore the other two pages from one copy, then check all three template digests.
const base = pinned("index.html", read("templates/compare.html"));
const routes = JSON.parse(base.match(/const publicRoutes = (.*);/)[1]);
function original(key) {
  if (key === "overview") return base;
  const route = routes[key];
  const [head, body] = base.split('</head>');
  const meta = head.replace(/^<meta name="google-site-verification".*/m, "")
    .replace(/^<script type="application\/ld\+json">.*\n/m, "")
    .replaceAll(routes.overview.title, route.title)
    .replaceAll(routes.overview.description, route.description)
    .replaceAll('"' + origin + '/"', '"' + origin + route.path + '"')
    .replace('rel="icon" href="favicon.png"', 'rel="icon" href="../favicon.png"');
  const htmlStart = meta + "</head>" + body;
  let html = htmlStart.replace('data-start="site"', 'data-start="site-' + key + '"')
    .replace('data-view="overview" aria-current="page"', 'data-view="overview"')
    .replace('data-view="' + key + '"', 'data-view="' + key + '" aria-current="page"')
    .replace('<section id="overview" aria-label="Task comparison">', '<section id="overview" aria-label="Task comparison" hidden>')
    .replace(/<noscript>Enable JavaScript for interactive tools\..*?<\/noscript>/,
      "<noscript>Enable JavaScript for interactive tools. " + (key === "switch" ?
        "Subtract the extra cost of handling failures from the monthly savings on model requests." :
        "For N tasks and R rounds, budget N × (2R + 1) task attempts including discovery.") + "</noscript>");
  html = key === "switch" ? html.replace('aria-label="ARCI Switch" hidden>', 'aria-label="ARCI Switch">') :
    html.replace('<section id="plan" hidden>', '<section id="plan">');
  return pinned(key + "/index.html", html);
}
const tools = {overview:"/compare/", switch:"/switch/", plan:"/plan/"};
for (const [key, path] of Object.entries(tools)) pages.set(path, toolPage(original(key), key, routes));

// Guides and the case study: keep the reviewed article, replace what is around it.
// In these templates "/" was the address of the Compare tool.
function article(html, path) {
  return withCopy(change(styled(html, "prose.css", "article.css"), "style-src 'unsafe-inline';", "style-src 'unsafe-inline'; font-src data:;")
    .replace(/<link rel="icon"[^>]*>/, '<link rel="icon" href="/favicon.png">')
    .replace(/href="\/(?="|#(?!setup"))/g, 'href="/compare/').replaceAll('class="cta"', 'class="btn"')
    .replace(/(<a class="btn"[^>]*>[^<]*?) →<\/a>/g, "$1</a>") // a button says enough without a typed arrow
    .replace(/<pre><code>([\s\S]*?)<\/code><\/pre>/g, (_, text) => code(text))
    // a wide table scrolls in its box, with the keyboard too
    .replace(/<div class="scroll">(?=\s*<table[^>]*>\s*<caption>([^<]*)<)/g, '<div class="scroll" role="region" aria-label="$1" tabindex="0">')
    // An option never breaks after its dashes, where it would read as another command.
    .replace(/(?<!<pre[^>]*>)<code>[^<]*<\/code>/g, code => code.replace(/--[a-z][\w-]*(=[^\s<]+)?/g, '<span class="nw">$&</span>'))
    .replace(/<p class="label">.*?<\/p>\n?/, "")
    .replace(/<h1>[\s\S]*?<p class="lede">[\s\S]*?<\/p>(\s*<p>Already ran your tests\?[\s\S]*?<\/p>)?/, top => '<div class="band">' + top.replace("<p>Already", '<p class="aside">Already') + "</div>")
    .replace(/(<h1>.*?)(37 more issues)(.*?)(SWE-bench)/, '$1<span class="nw">$2</span>$3<span class="nw">$4</span>')
    .replace(/<section class="reading"[\s\S]*?<\/section>/, "")
    .replace(/<header>[\s\S]*?<\/header>/, () => header(path))
    .replace(/<\/article>/, () => (path.startsWith("/guides/") ? `<p class="kind">By ARCI, updated ${day(path, "changed")}</p>` : "") + "</article>")
    .replace(/<footer>[\s\S]*?<\/footer>/, () => footer(path)));
}
// Use the original attempt order, including failures. No ordering by grade.
function attempts(tasks, caption, rounds) {
  const cell = (outcomes, total) => {
    assert.equal(outcomes.length, rounds);
    assert(outcomes.every(x => x === "pass" || x === "fail"));
    assert.equal(outcomes.filter(x => x === "pass").length, total);
    const marks = outcomes.map(x => `<i class="${x}">${x === "pass" ? "✓" : "×"}</i>`).join("");
    return `<td><span class="strip" role="img" aria-label="${outcomes.join(", ")}">${marks}</span>
      <b>${total}/${rounds}</b></td>`;
  };
  return `<table class="attempts">
    <caption><div>${caption} <span><i class="pass">✓</i> Pass <i class="fail">×</i> Fail</span></div></caption>
    <thead><tr><th scope="col">Task</th><th scope="col">Old version</th><th scope="col">New version</th></tr></thead>
    <tbody>${tasks.map(t => `<tr><th scope="row">${t.id}</th>${cell(t.old,t.oldPass)}${cell(t.new,t.newPass)}</tr>`).join("")}</tbody>
  </table>`;
}
// The one place in the guides that says what the program's own words mean.
const answers = `<p>With the default rule, ARCI gives one of four answers. Your CI job reads the exit code.</p>
<div class="scroll"><table class="answers">
<caption>What each answer means</caption>
<thead><tr><th scope="col">Answer</th><th scope="col">Printed as</th><th scope="col">Exit code</th></tr></thead>
<tbody>${[["Ship", "There is enough evidence that the average loss is below your margin.", "PASS"], ["Stop", "There is enough evidence that it is above.", "BLOCK"],
  ["Can’t tell yet", "The check ended without enough evidence for either decision.", "INCONCLUSIVE"], ["Error", "Inspect the run and its inputs before you read any score.", "ERROR"]]
  .map(([name, text, word], exit) => `<tr><th scope="row"><b>${name}</b> ${text}</th><td><code class="nw">${word}</code></td><td>${exit}</td></tr>`).join("\n")}</tbody></table></div>`;
const lede = (html, text) => html.replace(/<p class="lede">[\s\S]*?<\/p>/, () => '<p class="lede">' + text + "</p>");
const extra = {
  "ai-agent-regression-testing": `<h2 id="branch">Compare a whole branch with main</h2>
<p>Did you change code, or a prompt in its own file? Then you need no second version of anything. ARCI copies your files and the version where your branch left <code>main</code>, and runs the same command in both. This needs ARCI 3.14.0 or newer.</p>
<pre><code>- uses: actions/checkout<span>@</span>v7
  with:
    fetch-depth: 0
# Set up Python and install your test dependencies here.
- name: Did this branch make the agent worse?
  if: github.event_name == 'pull_request'
  run: |
    python -m pip install agent-reliability-ci==${version}
    arci check-change --against main --max-rounds 20 \\
      --command 'python -m pytest tests/agent --junitxml={out}'</code></pre>
<p><code>fetch-depth: 0</code> fetches the history, which ARCI needs to find the old version. In a pull request, GitHub checks out your branch already merged into <code>main</code>, and the old version is that <code>main</code> without your branch. This is a plain step, because the ARCI Action has no input for <code>--against</code> yet. “Ship” turns it green, and every other answer fails it. On your own computer, run the same <code>arci</code> command on your branch. <a href="${github}/blob/main/docs/recipes/check-change.md#check-your-branch-against-main">What it checks, and when to use two checkouts</a></p>
<p>If a pull request changes only documents or tests, there is nothing to compare, and the step ends with an error too. So start this workflow only for pull requests that change your agent, for example with a <code>paths</code> filter. If the branch changes tests along with the agent, ARCI stops. Then add <code>--tests tests/agent</code> to the command, and both versions use the new tests.</p>
<p>This step runs the code of the branch. Never give it a key when the code comes from somebody you do not trust.</p>
<h2>Did both versions run the same tasks?</h2>
<p>Check submission coverage before comparing scores. In the <a href="${study}">OpenHands study on SWE-bench Verified</a>, each run resolved 371 of the issues submitted in both. The 37 extra came from issues with no earlier submission. For a fresh paired check, keep the registered task list intact.</p>
<h2>Why not run the tests once and compare the scores?</h2>
<p>Because luck alone moves the score. In 17 comparisons of our <a href="/research/#real-changes">study of real changes</a>, the new version was as good as the old one or better over 30 runs of each. A single run of each version still showed a lower score in 24% of the tries.</p>
<h2>Can I look after each round?</h2>
<p>With ARCI’s anytime-valid check you can inspect each completed paired round and stop at the first answer. Fix the tasks, margin and error limits before collecting results and keep the same test running. Do not start again after “can’t tell yet” until you get the answer you want. Every new test adds its own chance of a wrong answer. If you may need more rounds, plan them from the start and <a href="${github}/blob/main/docs/recipes/check-change.md#pause-and-continue-a-campaign">pause on the way</a>. That keeps the error limits, but it does not work with <code>--against</code>.</p>
<p>When two versions usually agree, only a few tasks may distinguish them. See <a href="${research}">how that affects decisions near the margin</a> in a separate simulation study.</p>`,
  "llm-switching-costs": `<h2>Is the cheaper model worse?</h2>
<p>Sometimes. We asked one open source agent the same questions with different models and counted how often it picked the right tool. From Claude Sonnet 5.6 to Haiku 5.5 it lost 4.9 points (95% range 4.2 to 5.5). From GPT-6.1 Terra to GPT-6 Luna it gained 2.3 to 7.3 points, in three versions of the agent. From Haiku to Luna it lost 2.9 to 12.7 points, in 13 versions. This holds only for that agent and that test, so <a href="/#setup">test your own</a>. <a href="/research/#real-changes">See the study</a></p>
<h2>What if the pass rate stays flat?</h2>
<p>Price the failures by workflow. If the old model misses one low-cost request and the replacement misses a refund worth $100 instead, an unchanged success count can still hide a loss. In the <a href="/compare/#memo">synthetic support example</a>, account recovery fails every time despite equal totals.</p>`,
  "compare-llm-evals": `${planningExample}
<h2>Can I reproduce this with public data?</h2>
<p>In two OpenHands runs, 37 more issues were resolved overall. On shared submissions the net change was zero. <a href="${study}">Inspect the two groups</a> or download <a href="${study}coverage.csv" download>all 500 rows (CSV)</a>.</p>
<h2>Is the difference statistically significant?</h2>
<p>That asks whether the difference is larger than luck alone usually makes. <code>arci compare</code> takes the average change over your tests and a 95% confidence interval around it. If the whole interval is above zero, the answer is “better”. If it is all below zero, “worse”. If it reaches zero, “can’t tell yet”, which the program prints as <code>cannot tell</code>. With fewer than six tests that is always the answer. The 95% holds for tests that do not affect each other, in files that hide no failed run, and for a comparison you planned before you saw the results.</p>
<p>A missing grade counts both ways, as a pass and as a fail. That matters: <a href="${missing.route}">missing grades could undo 1&nbsp;in&nbsp;9 clear wins</a> between public Terminal-Bench submissions, or 1&nbsp;in&nbsp;15 without the three with the most gaps.</p>`
};
for (const [name, section] of Object.entries(extra)) {
  const route = "/guides/" + name + "/";
  let html = pinned(route.slice(1) + "index.html", read("templates/" + name + ".html")).replaceAll(" — ARCI", " | ARCI");
  if (name === "llm-switching-costs") html = html.replaceAll("₹", "$"); // the examples are in dollars, as on the tool page
  if (route === ciGuide) {
    html = change(html, 'Use the <a href="/plan/">test planner</a> to check what fits your budget.', 'The <a href="/#setup">home page</a> shows what your number of rounds can decide with this rule. The <a href="/plan/">test planner</a> is for the optional interval rule, which has two limits: it says stop above a loss of 2 points and ship below 5. Between them either answer is possible.');
    html = change(html, '<a class="cta" href="/plan/">Plan a regression test →</a>', '<p>Does an AI judge grade your tests? <a href="' + github + '/blob/main/docs/recipes/verdict.md#if-the-judge-can-break">Skip a test when its judge breaks</a>. Otherwise ARCI reads the crash as a wrong answer, and it can say ship for a worse version.</p>\n<a class="cta" href="/#setup">Set up a test</a>');
    html = change(html, "Keep both prompt files in the checkout.</li>", 'Keep both prompt files in the checkout. With only one, <a href="#branch">compare your branch with main</a> instead.</li>');
  }
  if (route === ciGuide) {
    html = change(html, "A rule chosen after either run gives a descriptive verdict with no error guarantee.", "If you choose the limit after either version has run, the verdict only describes those results, without an error guarantee.");
    html = change(html, "<p>Expect <strong>BLOCK</strong> and exit code 1.", "<p><strong>The answer is “stop”.</strong> The program prints <code>BLOCK</code>, its own word for it, and ends with exit code 1.");
    html = html.replace(/<p>With the default rule, <strong>PASS \(0\)<\/strong>[\s\S]*?<\/p>/, () => answers);
    assert(html.includes(answers));
    html = change(html, "PASS turns the step green. BLOCK, INCONCLUSIVE and ERROR fail the step even when the check is optional.", "“Ship” turns the step green. Every other answer fails it, even when the check is optional.");
    // The same commands, broken where they fit into the box. ARCI and YAML read the new line as a space.
    for (const [arm, side] of [["baseline", "old"], ["candidate", "new"]]) {
      const run = `env AGENT_PROMPT=prompts/${side}.txt`, test = "python -m pytest tests/agent --junitxml={out}";
      html = change(html, `  --${arm} '${run} ${test}' \\\n`, `  --${arm} '${run}\n    ${test}' \\\n`);
      html = change(html, `    ${arm}: ${run} ${test}\n`, `    ${arm}: >-\n      ${run}\n      ${test}\n`);
    }
  }
  if (route === ciGuide) html = lede(html, "ARCI is a free, open source tool for this. Decide how far the average pass rate may fall. ARCI runs the old and the new prompt on the same tasks, round after round. It stops when the evidence is clear, or at the limit you set before you start.");
  if (name === "compare-llm-evals") {
    html = change(html, "jobs</a> to JSONL before opening them.", "jobs</a> to JSONL before opening them. Read the converter’s warnings first: an answer that Promptfoo’s judge never graded becomes a fail.");
    pages.set(guide, article(deepEvalGuide(html, origin, read("deepeval.html")), guide));
    for (const [arm, xml] of Object.entries(reports)) files.set(guide + arm + ".xml", xml);
    picture(guide + "deepeval.png", "deepeval.png");

    // Derive the worked example from the two exact downloads, after the
    // DeepEval article has inherited the unmodified comparison guide shell.
    const {old, next} = promptfooFixture();
    files.set(route + "old.jsonl", old);
    files.set(route + "new.jsonl", next);
    const parser = runInNewContext(read("../data.js") + "\nArciData");
    const tasks = parser.compare(old, next).tasks.map(task => {
      assert.match(task.id, /^[a-z-]+ #[0-9a-f]{16}$/);
      return {...task, id:task.id.split(" ")[0]};
    });
    assert.equal(new Set(tasks.map(t => t.id)).size, 4);
    html = lede(html, "Put the two runs side by side, task by task and attempt by attempt. See what used to pass and now fails, what now passes, and which grades are missing. Two equal averages can hide all three.");
    html = change(html, "select <strong>Compare my results</strong>. Choose <strong>Two JSONL runs</strong>.", "choose <strong>Open your results</strong>.");
    html = change(html, "<strong>Two JSONL files.</strong>", "<strong>JSONL, CSV, SWE-bench, skill-creator and claude plugin eval.</strong>");
    html = change(html, "using the fields in the example below. Files stay in this tab, up to 8 MiB each.", "for the answer. For pass or fail with the same runs on both sides, you also see every task. The example below shows the fields of a JSONL file. Files stay in this tab.");
    html = change(html, "to JSONL before opening them. Read the converter", "to JSONL before opening them, or open the file that <code>arci compare OLD NEW --json answer.json</code> writes to see the answer alone. When you convert, read the converter");
    html = change(html, "Saved scores show what changed. If you chose", "The answer says “better”, “worse” or “can’t tell yet” about the average of these tasks. It cannot approve a release. If you chose");
    html = change(html, "ARCI reads the files in this tab without uploading them.", "ARCI reads the files in this tab without uploading them. The answer is <strong>Can’t tell yet</strong>: four tasks are too few to settle anything.");
    html = change(html, "under <strong>Baseline</strong> and <code>new.jsonl</code> under <strong>Candidate</strong>", "under <strong>Old version</strong> and <code>new.jsonl</code> under <strong>New version</strong>");
    // One exercise, one pair of names: the buttons, the import dialog and the text agree.
    html = change(html, "Compare withholds the overall rates when pairs are incomplete. Check missing grades before planning a recheck.", "The answer counts each missing grade both ways, as the best and as the worst it could have been.");
    html = change(html, "the candidate lost the first round", "the new version lost the first round");
    html = change(html, '">baseline</a> and <a', '">old</a> and <a');
    html = change(html, '">candidate</a> files', '">new</a> files');
    html = change(html, '<th scope="col">Baseline</th><th scope="col">Candidate</th><th scope="col">Change</th>', '<th scope="col">Old version</th><th scope="col">New version</th><th scope="col">Change</th>');
    html = change(html, "Change measures the candidate pass rate minus the baseline rate", "Change is the pass rate of the new version minus the rate of the old one");
    html = pairedGuide(html, attempts(tasks, "Three rounds per task, in order", 3));
  }
  pages.set(route, article(change(html, '<a class="cta"', section + '\n<a class="cta"'), route));
}
// Keep the pinned historical layout. Only the study receives the new article.
let paper = pinned(archive.slice(1) + "index.html", read("templates/terminal-bench.html"));
paper = paper.replaceAll(paper.match(/<title>(.*?)<\/title>/)[1], studyPage.title)
  .replaceAll(paper.match(/<meta name="description" content="([^"]+)"/)[1], studyPage.description)
  .replaceAll(archive, study)
  .replace(/(<meta property="og:image" content=")[^"]+(">)/, (_, a, b) => a + origin + study + "coverage.png" + b + `\n<meta property="og:image:alt" content="${studyPage.imageAlt}">`)
  .replace(/<h1>[\s\S]*?<\/article>/, () => studyPage.article(maintainer));
pages.set(study, article(paper, study));
picture(study + "coverage.png", "coverage.png");
for (const [file, data] of Object.entries(studyPage.studyFiles(origin + study, maintainer))) files.set(study + file, data);

// Keep the historical data URL stable for existing downloads.
const parser = runInNewContext(read("../data.js") + "\nArciData");
const archived = parser.compare(...["forge-opus-4.6","forge-gpt-5.4"].map(name =>
  read("../../examples/terminal_bench/" + name + ".jsonl")));
const scores = ["task_id,opus_4_6_passes,gpt_5_4_passes,attempts_per_model"];
for (const task of archived.tasks) {
  assert.match(task.id, /^[a-z0-9][a-z0-9_.-]*$/i);
  scores.push([task.id,task.oldPass,task.newPass,archived.roundCount].join(","));
}
assert.equal(scores.length, 90);
assert(scores.includes("install-windows-3.11,3,0,5") && scores.includes("chess-best-move,0,5,5"));
files.set(archive + "task-scores.csv", scores.join("\n") + "\n");

// The calculator keeps its reviewed script and layout. Only its font, colours and frame change.
const calculator = "/plan/calculator/";
let calc = pinned("plan/calculator/index.html", read("templates/calculator.html"));
calc = change(calc, "Estimate how often a test will detect a drop at each round limit.",
  "Each round runs every task on both versions. Estimate how often the test detects a drop at different round limits.");
calc = change(calc, '<section class="wrap intro"', '<section class="wrap intro band"');
const calcDescription = "How many eval runs does your AI agent need? Estimate the sample size that catches a drop in pass rate, and how often CI goes red when nothing changed.";
for (const [before, after] of [
  ["Estimate how many AI agent eval runs you need to catch a drop in pass rate, how often CI goes red when nothing changed, and how many task runs it takes. Plans ARCI’s opt-in interval rule.",
    calcDescription],
  ["Plan ARCI’s interval rule: how many rounds are projected to catch a drop in your AI agent’s pass rate, how often CI goes red if nothing changed, and the command that reproduces it.", calcDescription],
  ["Plan ARCI’s interval rule: how many rounds are projected to catch a drop in your AI agent’s pass rate, and how often CI goes red if nothing changed.", calcDescription]
]) calc = calc.replaceAll(before, after);
calc = change(calc, "<title>AI agent eval calculator: how many runs do I need? · ARCI</title>", "<title>AI agent eval calculator: how many runs do I need? | ARCI</title>");
calc = calc.replaceAll("How many runs do I need to catch a drop? · ARCI eval calculator", "How many runs do I need to catch a drop? | ARCI");
// The result follows the page title directly, so it is a second-level heading, in the markup and in the script.
assert.equal(calc.split('<h3 id="result" tabindex="-1">Your plan · interval rule</h3>').length, 3);
{
  const programs = html => [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(match => match[1]);
  const before = programs(calc);
  calc = calc.replaceAll('<h3 id="result" tabindex="-1">Your plan · interval rule</h3>', '<h2 id="result" tabindex="-1">Your plan · interval rule</h2>');
  // The bar at the bottom of a phone leads back up to the result, so it waits until the reader has passed the result.
  calc = change(calc, "\n    });\n    watch.observe(", "\n    },{rootMargin:'0px 0px 99999px'});\n    watch.observe(");
  for (const [i, code] of programs(calc).entries()) if (code !== before[i]) calc = change(calc, "sha256-" + hash(before[i]), "sha256-" + hash(code));
}
calc = change(calc, ".d-status h3{", ".d-status h2{");
// Corrections to the reviewed text. The guide says the same: docs/recipes/check-change.md#what-the-evidence-allows
for (const [before, after] of [
  ["makes both BLOCK and PASS look likelier than they are.", "can make an answer look likelier than it is."],
  ["Takeaway: choose the interval rule when a wrong verdict costs you more than an INCONCLUSIVE.", "Takeaway: in these draws the interval rule made fewer wrong calls and stayed undecided more often. Weigh both costs when you choose a rule."],
  ["With the released settings, read the same way, it blocked", "The same rule with the fixed stakes of ARCI 3.7.0 blocked"],
  ["The released stakes, read the same way, blocked", "The same rule with the fixed stakes of ARCI 3.7.0 blocked"],
  ["It missed that bar, and the registered answer of the study is no.", "It missed that bar. The study asked whether stakes scaled to the number of tasks decide more often while wrong statements stay at or under 2.5%. Its plan allowed a yes only if four criteria were met, and this bar was one of them. So the study’s answer is no. The stakes had been picked in a simulation. The plan said to stop if no candidate kept wrong statements at or under 1.0%. None did. The study went on: the limit was moved to 2.5% before the count, knowing that all three candidates met it."],
  ["For that setup alone the shares were 8 and 5 of 200", "For that setup alone, at four runs per side, the shares were 8 and 5 of 200"],
  ["The stake used on 500 tasks was never run on fresh records.", "The stake used on 500 tasks first met fresh records later, in Gate-2."],
  ["simulator from v3.8.0, unchanged through 3.10.0", "simulator from v3.8.0, unchanged through 3.16.0"],
  ["is from v3.8.0</a>, unchanged through 3.10.0.", "is from v3.8.0</a>, unchanged through 3.16.0."],
  // How to use the current release. The recorded results stay at the version that made them.
  ...["check-change.md#run-the-gate-in-github-actions", "check-change.md#a-pytest-example", "promptfoo.md", "inspect.md"]
    .map(file => ["/blob/v3.10.0/docs/recipes/" + file, "/blob/main/docs/recipes/" + file]),
  ["against a bound of 2.5%. The other three", "against a bound of 2.5%. At two runs per side they were 6.0% and 7.0%. The other three"]
]) calc = change(calc, before, after);
calc = calc.replace(/\/\* Inter Variable[\s\S]*?@font-face\{[^}]*\}\n/, "")
  .replace("</style>", () => theme + read("calculator.css") + "</style>")
  .replace(/<meta name="color-scheme"[^>]*>\n<meta name="theme-color"[^>]*>\n<meta name="theme-color"[^>]*>/, '<meta name="theme-color" content="#ffffff">')
  .replace(/<link rel="icon"[^>]*>/, '<link rel="icon" href="/favicon.png">')
  .replace(/<header class="site-head">[\s\S]*?<\/header>/, () => header(calculator))
  .replace(/<footer class="site-foot">[\s\S]*?<\/footer>/, () => footer(calculator));
pages.set(calculator, calc);
picture(calculator + "social-card.png", "calculator.png");

const publication = auditData(root);
pages.set(lab, researchPage());
picture(lab + "research.png", "research.png");
files.set(lab + "plugin-rounds.csv", csv);
const animation = bytes("plugin-run.gif");
assert.equal(animation.toString("ascii",0,6), "GIF89a");
assert.deepEqual([animation.readUInt16LE(6),animation.readUInt16LE(8)], [960,540]);
assert(animation.at(-1) === 0x3b && animation.length < 1500000);
files.set(lab + "plugin-run.gif", animation);

const gaps = missing.missingGrades();
pages.set(missing.route, withCopy(missing.missingPage(gaps, day(missing.route, "first"))));
files.set(missing.route + "pairs.csv", gaps.csv);
files.set(missing.route + "citation.bib", missing.bib);
picture(missing.route + "missing-grades.png", "missing-grades.png");

pages.set(launchOrder.route, launchOrder.launchOrderPage(day(launchOrder.route, "first")));
files.set(launchOrder.route + "draws.json", launchOrder.json);
picture(launchOrder.route + "random-launch-order.png", "random-launch-order.png");

pages.set(audit, auditPage(publication.data, day(audit, "first")));
files.set(audit + "paper.pdf", publication.paper);
files.set(audit + "methods.md", publication.methods);
files.set(audit + "upstream.json", publication.upstream);
files.set(audit + "results.json", publication.json);
files.set(audit + "pairs.csv", publication.csv);
picture(audit + "audit.png", "audit.png");

const data = selection(root);
assert.deepEqual(data, evidence(), "Reviewed aggregate differs from research inputs");
files.set(research + "selection-v1.json", JSON.stringify(data) + "\n");
picture(research + "selection.png", "selection.png");
pages.set(research, lowDisagreementPage(render(data), day(research, "first")));

pages.set(security.route, security.securityPage());
files.set("/.well-known/security.txt", security.securityText);

picture("/social-card.png", "../social-card.png");
picture("/favicon.png", "home/favicon.png", [96, 96]);
picture("/apple-touch-icon.png", "home/apple-touch-icon.png", [180, 180]);
// Browsers keep a tab icon for weeks. Its address names the picture, so a changed icon is asked for again.
const print = createHash("sha256").update(files.get("/favicon.png")).digest("hex").slice(0, 8);
files.set("/art/RedHatFont-LICENSE.txt", read("art/RedHatFont-LICENSE.txt"));
files.set("/404.html", article(pinned("404", read("templates/404.html")), "/404")
  .replace(/<\/div>\s*<a class="btn" href="\/compare\/">Open ARCI<\/a>/, '<a class="btn" href="/">Go to the home page</a></div>')
  .replace("Page not found — ARCI", "Page not found | ARCI").replace("Start a comparison or choose a guide below.", "Go to the home page, or choose a guide or a tool below."));
for (const name of ["LICENSE", "NOTICE"]) files.set("/" + name, pinned(name, read("../../" + name)));
files.set("/_redirects", [[archive, study], [archive.slice(0,-1), study], ["/art/journal.png", "/social-card.png"], ["/favicon.ico", "/favicon.png?" + print], ["/art/LibreFranklin-LICENSE.txt", "/art/RedHatFont-LICENSE.txt"],
  ["/security.txt", "/.well-known/security.txt"], ["/guides", guidesList], ["/guides/", guidesList], ["/case-studies", lab], ["/case-studies/", lab], ["/evidence", lab], ["/evidence/", lab]]
  .map(([from, to]) => from + " " + to + " 301\n").join(""));
// Each page carries its own stricter policy. The header says what a page cannot say about itself.
files.set("/_headers", "/*\n  Strict-Transport-Security: max-age=31536000\n  Content-Security-Policy: frame-ancestors 'none'; base-uri 'none'\n" +
  "  X-Content-Type-Options: nosniff\n  Referrer-Policy: no-referrer\n" +
  "  X-Frame-Options: DENY\n  Permissions-Policy: camera=(), microphone=(), geolocation=()\n");
files.set("/robots.txt", pinned("robots.txt", "User-agent: *\nAllow: /\n\nSitemap: " + origin + "/sitemap.xml\n"));
files.set("/sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
  [...pages.keys()].map(path => "  <url><loc>" + origin + path + "</loc><lastmod>" + dates[path].changed + "</lastmod></url>").join("\n") + "\n</urlset>\n");
// The upload carries a key file for IndexNow, which tells Bing and others that pages changed. The key stays out of the repository.
const indexNow = process.env.INDEXNOW_KEY;
if (indexNow) {
  assert.match(indexNow, /^[A-Za-z0-9-]{8,128}$/);
  files.set("/" + indexNow + ".txt", indexNow);
}

// Keep the current install examples synchronized without rewriting historical replay pins.
const install = "pip install agent-reliability-ci==" + version;
// Cloudflare can mistake the Action pin for an email address and inject a
// decoder blocked by the page's CSP. Keep the copied YAML identical.
const action = "uses: ajaysurya1221/agent-reliability-ci";
pages.set(ciGuide, change(pages.get(ciGuide), action + "@v" + version, action + "<span>@</span>v" + version));
for (const route of [lab, audit, guide, ciGuide]) assert(pages.get(route).includes(install), "Stale install pin on " + route);
assert(calc.includes('id="installCmd">pip install <span class="nw">agent-reliability-ci</span>==' + version + '</code>'));
assert(pages.get(lab).includes("https://pypi.org/project/agent-reliability-ci/" + version + "/"));
assert(pages.get(audit).includes(github + "/tree/main/compare/fixture/support"));

// AI agents did much of the work on the guides and studies, so the project signs them and names its maintainer.
const project = {"@type":"Organization", name:"ARCI", url:origin + "/", founder:maintainer};

// The sitemap and the pages name the day the words of a page last changed.
function without(html, mark, element = "section") {
  const start = html.indexOf(`<${element} ${mark}`);
  assert(start > 0, `No ${element} ${mark}`);
  let depth = 0;
  for (const {0:tag, index} of html.slice(start).matchAll(new RegExp(`<${element}\\b|</${element}>`, "g"))) {
    depth += tag.startsWith("</") ? -1 : 1;
    if (!depth) return html.slice(0, start) + html.slice(start + index + tag.length);
  }
}
// Compare, Switch and Plan are one file. Only what a reader sees at the address counts.
function shown(path, html) {
  let main = html.match(/<main\b[\s\S]*?<\/main>/)[0];
  if (Object.values(tools).includes(path)) {
    for (const [id, route] of Object.entries(tools)) if (route !== path) main = without(main, `id="${id}"`);
    if (path !== tools.overview) main = without(main, 'class="after"');
    main = without(without(main, 'id="replay" hidden'), 'id="landing" hidden', "div");
  }
  return [html.match(/<title>(.*?)<\/title>/)[1], html.match(/<meta name="description" content="([^"]*)"/)[1], main].join(" ")
    .replace(/<(script|style|time)\b[\s\S]*?<\/\1>|<[^>]+>/g, " ").replace(/\d+\.\d+\.\d+/g, "").replace(/\s+/g, " "); // a release changes version numbers, not words
}
const realDay = text => /^\d{4}-\d\d-\d\d$/.test(text) && new Date(text).toJSON()?.slice(0, 10) === text;
const stale = [...pages].flatMap(([path, html]) => {
  const {first, changed, text} = dates[path] ?? {}, now = digest(shown(path, html)).slice(0, 12);
  if (text !== now) return [` ${JSON.stringify(path)}: ${JSON.stringify({first, changed:new Date().toLocaleDateString("sv-SE"), text:now})},`];
  assert(realDay(changed) && (first ? realDay(first) && first <= changed : !path.startsWith("/guides/")), "A wrong day in dates.json: " + path);
  return [];
});
assert(!stale.length, "The words of these pages changed. Replace their lines in dates.json:\n" + stale.join("\n"));
assert.equal(Object.keys(dates).length, pages.size);

const titles = new Set(), descriptions = new Set();
for (const [path, source] of pages) {
  const url = origin + path;
  const title = source.match(/<title>([^<]+)<\/title>/)[1];
  const description = source.match(/<meta name="description" content="([^"]+)"/)[1];
  const canonical = [...source.matchAll(/<link rel="canonical" href="([^"]+)">/g)];
  assert.deepEqual(canonical.map(m => m[1]), [url]);
  // A different brand separator alone does not distinguish two search results.
  const titleWords = title.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();
  assert(titleWords && !titles.has(titleWords) && !descriptions.has(description), "Duplicate search preview on " + path);
  titles.add(titleWords);
  descriptions.add(description);

  let meta = path === "/" ? "" : '<meta name="robots" content="max-image-preview:large">\n';
  if (path === research) meta += `<meta property="og:title" content="${title}">
<meta property="og:description" content="${description}">
<meta property="og:url" content="${url}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="ARCI">
<meta property="og:image" content="${url}selection.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="${imageAlt}">
<meta name="twitter:card" content="summary_large_image">
`;
  const social = source.match(/<meta property="og:image" content="([^"]+)"/)?.[1] ?? url + "selection.png";
  if (social === origin + "/social-card.png" && path !== "/") meta += `<meta property="og:image:alt" content="${cardAlt}">\n`;
  // The home page and the tools already name the site. In-tab navigation between
  // tools would leave page data stale. The other pages describe themselves.
  if (path !== "/" && !Object.values(tools).includes(path)) {
    const page = {
      "@context":"https://schema.org", "@type":[calculator, security.route].includes(path) ? "WebPage" : path === lab ? "CollectionPage" : "Article", url,
      name:title, description, isPartOf:{"@type":"WebSite", name:"ARCI", url:origin + "/", maintainer}
    };
    if (![calculator, security.route].includes(path)) {
      page.headline = source.match(/<h1[^>]*>(.*?)<\/h1>/)[1].replace(/<[^>]*>/g, "");
      page.image = social;
      assert(page.headline);
    }
    const {first, changed} = dates[path];
    page.dateModified = changed;
    if (first) page.datePublished = first;
    if (path === study) page.author = maintainer;
    if ([missing.route, launchOrder.route].includes(path) || path.startsWith("/guides/")) page.author = project;
    if (path === study) page.isBasedOn = studyPage.basedOn;
    if (path === launchOrder.route) page.isBasedOn = launchOrder.result;
    if (path === missing.route) page.mainEntity = {"@type":"Dataset", name:"Pairs of Terminal-Bench 2.0 submissions with and without their missing grades",
      description:"For each of 2,016 pairs of public Terminal-Bench 2.0 submissions: passed, failed and missing runs, and the clear winner when missing grades are left out, counted both ways or counted as fails.",
      url, creator:project, license:"https://www.apache.org/licenses/LICENSE-2.0", isBasedOn:missing.dataset,
      distribution:{"@type":"DataDownload", encodingFormat:"text/csv", contentUrl:url + "pairs.csv"}};
    if (path === audit) {
      const {name} = maintainer;
      page.isPartOf.maintainer = {"@type":"Person", name};
      Object.assign(page, {
        "@type":"ScholarlyArticle", name:paperTitle, alternativeHeadline:subtitle,
        maintainer:{"@type":"Person", name}, creativeWorkStatus:"Working paper",
        encoding:{"@type":"MediaObject",encodingFormat:"application/pdf",contentUrl:url+"paper.pdf"},
        isBasedOn:"https://huggingface.co/datasets/harborframework/terminal-bench-2-leaderboard/tree/"+publication.data.source.revision
      });
    }
    meta += '<script type="application/ld+json">' + JSON.stringify(page).replaceAll("<","\\u003c") + "</script>\n";
  }
  const html = change(source, "</head>", meta + "</head>");
  checkPage(html);
  assert(!/noindex|nofollow|Private research preview|CLAIMS-REVIEW/i.test(html.split("</head>")[0]));
  assert(html.includes('property="og:url" content="' + url + '"'));
  assert(html.includes('name="twitter:card" content="summary_large_image"'));
  const image = new URL(html.match(/<meta property="og:image" content="([^"]+)"/)[1]);
  assert(image.origin === origin && files.has(image.pathname));
  for (const [,json] of html.matchAll(/<script type="application\/ld\+json">(.*?)<\/script>/g)) JSON.parse(json);
  // Google and Bing check these two tags on the home page again and again.
  for (const tag of ["google-site-verification", "msvalidate.01"]) assert.equal(html.includes(`name="${tag}"`), path === "/", tag);
  files.set(path + "index.html", html);
}
assert.equal(pages.size, 16);
const icon = '<link rel="icon" href="/favicon.png', touch = '<link rel="apple-touch-icon" href="/apple-touch-icon.png">';
for (const [file, contents] of files) {
  if (!file.endsWith(".html")) continue;
  if (file === audit + "index.html") assert(contents.includes('<link rel="icon" href="data:image/png;base64,' + files.get("/favicon.png").toString("base64")));
  else files.set(file, change(contents, icon + '">', icon + "?" + print + '">' + touch));
}
for (const [file, contents] of files) {
  if (!file.endsWith(".html")) continue;
  assert.doesNotMatch(contents, /docs\.google\.com\/forms|forms\.gle|first ten qualifying|free (?:written |model migration )?review|request a review/i, file);
  // Google reads "../main" in a script as a link and then reports a missing page.
  assert(!/["'`]\.\.?\/[a-z]/i.test(contents), "A text in " + file + " looks like a link to another page");
  assert(!/font-family:Inter\b|Newsreader|Libre Franklin|#1B1DA8|#BFE3FF|#E8360A|\/art\/[a-z-]+\.webp/i.test(contents), "The old look is still in " + file);
  const markup = contents.replace(/<script\b[\s\S]*?<\/script>/g, "");
  assert.doesNotMatch(markup, /<input\b[^>]*\btype=["']?(?:email|password)|\bsign[ -]?up\b/i, file);
  for (const [,href] of markup.matchAll(/<(?:a|link)\s[^>]*?\bhref="([^"]+)"/g)) {
    const target = new URL(href, origin + file.replace(/index\.html$/, ""));
    if (target.origin === origin) assert(files.has(target.pathname) || pages.has(target.pathname),
      "Missing local destination " + file + " → " + target.pathname);
  }
}
// Cloudflare names the type of most files by their ending. It sends none for these, and a crawler then has to guess.
for (const path of files.keys()) {
  if (/\.(?:html|png|gif|csv|json|xml|txt|md|pdf)$/.test(path) || /^\/_(?:headers|redirects)$/.test(path)) continue;
  assert.match(path, /\.(?:bib|jsonl|py)$|^\/(?:LICENSE|NOTICE)$/, "Say how to serve " + path);
  files.set("/_headers", files.get("/_headers") + path + "\n  Content-Type: text/plain; charset=utf-8\n");
}
const out = prepare(process.argv[2]);
for (const [path, contents] of files) {
  assert.match(path, /^\/(?:\.well-known\/)?[a-zA-Z0-9_/-]+(?:\.[a-z]+)?$/);
  const file = join(out, path);
  mkdirSync(dirname(file), {recursive:true});
  writeFileSync(file, contents, {flag:"wx"});
}
console.log("Verified and staged", pages.size, "indexable routes and", files.size, "files including hosting rules.");
