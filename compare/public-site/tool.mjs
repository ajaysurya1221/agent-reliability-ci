// Compare, Switch and Plan are one application with three addresses. It comes from a pinned
// template. The changes below are exact: each one must match once, or the build stops.
import assert from "node:assert/strict";
import {sample, version} from "../build.mjs";
import {footer, github, hash, header, read, theme} from "./shell.mjs";
import {identity} from "./home/home.mjs";

export function change(html, key, replacement) {
  assert.equal(html.split(key).length, 2, "Expected a single insertion point: " + key.slice(0, 72));
  return html.replace(key, () => replacement);
}
const swap = (text, pairs) => pairs.reduce((out, [from, to]) => change(out, from, to), text);

const study = "/case-studies/evaluation-coverage/";
const paths = {overview:"/compare/", switch:"/switch/", plan:"/plan/"};
const title = "Compare two AI agent test runs in your browser | ARCI";
// One ending for every page title.
const endings = [["LLM Switching Cost Calculator — ARCI Switch", "LLM Switching Cost Calculator | ARCI"],
  ["Plan an AI Agent Regression Test — ARCI Plan", "Plan an AI Agent Regression Test | ARCI"]];
const description = "Open the results of your old and new version. See if the average really moved, which tasks changed and which grades are missing. Files stay on your computer.";

// The page opens on the tool. The worked example comes second.
const opening = `<div class="band">
   <h1>Is the new version really better?</h1>
   <div class="deck">
    <p>Open the results you already have. ARCI tries each missing grade as the best and as the worst result, then answers “better”, “worse” or “cannot tell”. If your results are pass or fail and both sides have the same runs, it also shows every task that changed.</p>
    <div class="go"><button class="btn primary" data-action="import">Open your results</button>
    <a class="txt" href="/guides/compare-llm-evals/#excerpt" data-leaves>What the files look like</a></div>
    <small>JSONL, CSV, SWE-bench, skill-creator or claude plugin eval. The files stay on your computer. No account.</small>
   </div>
  </div>
  `;
const after = `<section class="after" aria-label="After the comparison">
   <div><h2>Missing grades can undo a win</h2>
    <p>We compared 2,016 pairs of public Terminal-Bench submissions. Just 2.3% of the runs we counted had no grade. Leave those out, and 1,330 pairs have a clear winner. In 146 of them, 1&nbsp;in&nbsp;9, the missing grades could undo the win. Without the three submissions with the most gaps, it is 1&nbsp;in&nbsp;15.</p>
    <p><a href="/research/missing-grades/" data-leaves>See how we counted</a></p></div>
   <div><h2>Then test the change itself</h2>
    <p>Saved results can show that the average moved. They cannot approve a release. For that, ARCI runs both versions again on the same tasks, checks whether the pass rate fell by more than you accept, and answers PASS, BLOCK or INCONCLUSIVE.</p>
    <p><a href="/guides/ai-agent-regression-testing/" data-leaves>Test a change in GitHub Actions</a> · <a href="/#try" data-leaves>Try the command in one minute</a></p></div>
   <div id="cov-detail"><h2>Check that both runs have the same tasks</h2>
    <p>A score can rise because tasks were missing before. An AI coding agent went from 371 to 408 of 500 solved. On the tasks both runs handed in, each solved 371. The other 37 came from tasks the earlier run never handed in.</p>
    <p><a href="${study}" data-leaves>Read the case study</a></p></div>
  </section>`;

// The result screens use plain names for the two sides.
const words = [
  ['readRows(oldText, "Baseline")', 'readRows(oldText, "Old version")'],
  ['readRows(newText, "Candidate")', 'readRows(newText, "New version")'],
  ['local ? ["Baseline", "Candidate"]', 'local ? ["Old version", "New version"]'],
  ["`Baseline missing ${c.oldMissing}, errored ${c.oldErrors}. Candidate missing", "`Old version missing ${c.oldMissing}, errored ${c.oldErrors}. New version missing"],
  ["A loss pairs a baseline success with a candidate failure.", "A loss is a pair where the old version passed and the new one failed."],
  ['local ? "Baseline " :', 'local ? "Old version " :'],
  ['"   →   Candidate "', '"   →   New version "'],
  ['const title = c.errors ? "Coverage is incomplete." :', 'const title = c.errors ? "Some grades are missing." :'],
  ["' Neither system clears this requirement.'", "' Neither model passed every attempt.'"],
  ['"No fully observed tasks."', '"No task has every grade."'],
  ['" Rates are withheld. Changes count fully observed tasks."', '" Only tasks with every grade count as higher, lower or unchanged."'],
  ['"No candidate passes"', '"New version never passed"'],
  ['throw new Error(where + " contains invalid JSON.");',
    'throw new Error(where + " contains invalid JSON." + (decision ? "" : " If the file came from pytest, promptfoo or another tool, open the help above."));'],
  ['plural(zero, "previously successful task") + (zero === 1 ? " now has" : " now have") + " zero passes."',
    'plural(zero, "task") + " passed at least once before and " + (zero === 1 ? "never passes" : "never pass") + " now."'],
  [' Required tasks come from the current Switch worksheet.', ' “Required” marks a task set to “Must succeed” on the Switch page.'],
  ['" changed task scores could become ties after a single grade correction on each affected task. " : "") +\n      "These observations do not establish regressions.");',
    '(sensitive === 1 ? " changes comes" : " changes come") + " down to one pass. One lucky run or one wrong grade could explain each. " : "") +\n      "This list says where to look first. The answer is about the average.");'],
  ["`${trials / comparison.roundCount} tasks · ", '`${trials === comparison.roundCount ? "1 task" : trials / comparison.roundCount + " tasks"} · '],
  ['" had a candidate failure."', '" failed with the new version."'],
  ["' more / month' : ' saved / month'", "' more a month' : ' a month in projected savings'"],
  // The hint about the command waits until there is one.
  ["const offGrid = !privateMode && tasks &&", "const offGrid = !privateMode && !result.error && tasks &&"],
  ["choose old.jsonl as Baseline and new.jsonl as Candidate", "choose old.jsonl as Old version and new.jsonl as New version"]
];
const excerpt = (file, start, end) => {
  const text = read(file), at = text.indexOf(start);
  assert(at > 0 && text.indexOf(end, at) > at, "Expected this part in " + file + ": " + start.trim());
  return text.slice(at, text.indexOf(end, at));
};
// The answer for saved results: the same hooks that ../app.js and ../share.js carry.
const opinion = [
  ["// User-supplied strings go through text nodes.", read("../second-opinion.js") + read("../second-opinion-view.js") + "// User-supplied strings go through text nodes."],
  [' This comparison has no statistical verdict.', ""],
  ["  let comparison, record, local,", "  let comparison, record, opinion, local,"],
  ['if (!comparison && (key === "overview" || key === "switch")) key = "replay";',
    'if (!comparison && (key === "overview" || key === "switch")) key = opinion ? "overview" : "replay";'],
  ['    $("shareLabel").closest("button").hidden = story || key === "plan";\n',
    '    $("shareLabel").closest("button").hidden = story || key === "plan";\n    $("overview").classList.toggle("answerOnly", !comparison);\n'],
  ["  function activate(c, r, privateMode, focus = true) {\n", "  function activate(c, r, privateMode, focus = true, answer = null) {\n    opinion = answer;\n"],
  ["    ArciPlan.setTasks((c || r).taskCount, local, !!c?.errors);\n",
    "    ArciOpinion.show(answer, local, c);\n    ArciPlan.setTasks(c || r ? (c || r).taskCount : answer.plan.tests, local, !!c?.errors);\n    ArciQuick.tasks(local ? (c || r)?.taskCount ?? answer.plan.tests : 20);\n"],
  ["counts: c ? counts : null});", "counts: c ? counts : null, answer});"],
  ['view(stayInSwitch ? "switch" : c ? "overview" : "replay", focus, focus);', 'view(stayInSwitch ? "switch" : c || answer ? "overview" : "replay", focus, focus);'],
  ["  function summary({comparison: c, record: r, local, counts}) {\n",
    "  function summary({comparison: c, record: r, local, counts, answer}) {\n    if (local && answer) return ArciOpinion.summary(answer);\n"],
  ['"Observed differences alone do not establish a regression."', '"A single task can change by luck."'],
  ["  ArciOnboarding.init();\n", "  ArciOnboarding.init();\n" + excerpt("../app.js", "  // The same tasks again", "  function demo(")],
  ["  function shortcut() {\n    const fragment = location.hash.slice(1);\n    if (fragment === \"main\") return;\n",
    excerpt("../app.js", "  // The skip link only", "    for (const dialog of document.querySelectorAll(\"dialog[open]\")) dialog.close();\n    if (fragment")],
  ["    if (key === \"replay\" && !record) key = \"overview\";\n", "    const asked = key;\n    if (key === \"replay\" && !record) key = \"overview\";\n"],
  ["        history.pushState(null, \"\", target);\n      }\n", "        history.pushState(null, \"\", target);\n      } else if (!push && hosted && key !== asked) {\n        history.replaceState(null, \"\", target);\n      }\n"],
  ["\"Open two complete runs to estimate costs\"", "\"Needs pass or fail results with the same runs on both sides\""]
];
// These parts of the page's program come from the files next to this folder as they are.
const own = ["app", "switch-brief", "switch", "switch-plans", "planner", "recheck", "site"].map(name => read("../" + name + ".js")).join("");
const borrowed = [
  ['  const coverage = c =>', '  let comparison, record,'],
  ['  let single = false, ticket = 0;\n', '  ArciOnboarding.init();\n'],
  ['  function demo(focus = true) {\n', '  const go = key =>'],
  ['const SwitchBrief = (() => {\n', 'const ArciSwitch = (() => {\n'],
  ['  function resetPlan() {\n', '  function update() {\n'],
  ['  // Economic starting points only.', '  function plan(input, gridLimit) {\n'],
  // The worked examples and the first currency of each form are in dollars.
  ["  const gridCaps = '3,5,10,20,30';\n", '  const unit = 1_000_000;\n\n  function integer('],
  ['    if (!failure) return { error:', '    const saving = old - next;\n'],
  ['    return { runs: runsAt(largest), cost:', "  const get = id => document.getElementById('plan-' + id);\n"],
  ['    const { runs, cost, largest, affordable } = check;\n', '  // A view change never recomputes either plan'],
  ['  function amount(micro, unit) {\n', '  function costMessage(prices, unit) {\n'],
  ["      for (const key of ['cost', 'budget', 'overhead']) get(key).value", "      get('rule').value = 'standard';\n"],
  ['const SwitchSite = (() => {\n', '  function estimate() {\n']
];
function borrow(source, [start, end]) {
  const part = text => {
    assert.deepEqual([start, end].map(key => text.split(key).length), [2, 2], "Expected one part: " + start.trim());
    return text.slice(text.indexOf(start), text.indexOf(end));
  };
  return change(source, part(source), part(own));
}
// The picture people download from the share dialog follows the site's colours.
const picture = [
  ['"px Inter, sans-serif"', `"px 'Red Hat Display', sans-serif"`],
  ['const blue = "#135ad5", ink = "#101b33", quiet = "#475569", orange = "#b23e0b";', 'const blue = "#007a66", ink = "#0a2230", quiet = "#4d6270", orange = "#d8323c";'],
  // Red and green mark lower and higher scores there, never a sentence that says neither.
  ["task scores changed.`, 62, 295, 57, 730, blue, 675)", "task scores changed.`, 62, 295, 57, 730, ink, 675)"],
  ["line(s.counts, 85, 380, 39, 700, blue, 1030);", "line(s.counts, 85, 380, 39, 700, ink, 1030);"],
  ["line(url, 1136, 590, 21, 600, blue, 330);", "line(url, 1136, 590, 21, 600, ink, 330);"],
  ['g.fillStyle = "#f6f9ff";', 'g.fillStyle = "#ffffff";'],
  ['line("ARCI", 135, 88, 38, 790, ink);', 'line("ARCI", 62, 88, 44, 800, ink);'],
  ['rect(64, 321, 1072, 91, "#e3edff");', 'rect(64, 321, 1072, 91, "#f1f6f7", 22);'],
  ['orange : change > 0 ? blue : "#dde5f0", 6)', 'orange : change > 0 ? blue : "#e9f0f2", 8)'],
  ['change ? "#ffffff" : "#64748b"', 'change ? "#ffffff" : quiet'],
  ['rect(64, 507, 1072, 2, "#d8e1ef", 1);', 'rect(64, 507, 1072, 2, "#d8e1e5", 1);']
];

function program(template, routes) {
  const source = borrowed.reduce(borrow, template);
  const logo = source.match(/ {4}\/\/ Use the geometry from docs\/assets\/mark\.svg[\s\S]*?g\.stroke\(\);\n/)[0];
  const later = '  $("later").onclick = () => showRound($("round").selectedIndex + 1);\n';
  return swap(source, [
    // The tool moved from the front page to its own address.
    ['"overview":{"path":"/"', '"overview":{"path":"/compare/"'],
    [routes.overview.title, title], ...endings, [routes.overview.description, description],
    ['const paths = {overview:"/", switch:"/switch/", plan:"/plan/", replay:"/#replay"};',
      'const paths = {overview:"/compare/", switch:"/switch/", plan:"/plan/", replay:"/compare/#replay"};'],
    ['const path = story ? "/#" + key : paths[key];', 'const path = story ? "/compare/#" + key : paths[key];'],
    ["  const url = siteRoot;\n", '  const url = siteRoot + "compare/";\n'],
    ['  $("home").onclick = event => navigate(event, "overview");\n', ""],
    // A button that switches itself off hands the keyboard focus to its partner, as in ../app.js.
    [later, later + own.match(/  \/\/ A button that switches itself off[\s\S]*?\}\);\n/)[0]],
    // Keep the visible text of each task as its accessible name, with extra detail separate.
    ['row.setAttribute("aria-label", t.id + ", " + note(t) + ". Inspect trials");',
      'row.setAttribute("aria-description", note(t) + ". Inspect trials");'],
    // The saved DeepEval example supplies a single round.
    ["${r.taskCount} tasks · ${r.suppliedRounds} rounds supplied", '${plural(r.taskCount, "task")} · ${plural(r.suppliedRounds, "round")} supplied'],
    // Leaving the tools clears tab-local results on pagehide. The Switch model tracks both imports
    // (including decision-only replays) and manual values, even when another view hides them.
    ["  function update() {", `  function update() {
    const resultFields = ["oldRate", "newRate", "trials", "oldPass", "newPass"];
    const protect = local || (manual && rows.some(row =>
      resultFields.some(key => String(row[key] ?? "").trim() !== "")));
    for (const link of document.querySelectorAll("[data-leaves]")) {
      if (protect) {
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.title = "Opens in a new tab to keep your results here";
      } else for (const name of ["target", "rel", "title"]) link.removeAttribute(name);
    }`],
    // Each option of a command stays in one piece when the line wraps.
    ["  function command(text) {", `  function pieces(text) {
    return text.split(/( (?=--)|\\n)/).map(part => {
      if (part === " " || part === "\\n") return part;
      const piece = document.createElement("span");
      piece.textContent = part;
      return piece;
    });
  }
  function command(text) {`],
    ["    code.textContent = text;", "    code.replaceChildren(...pieces(text));"],
    ["  return {command, download, prepare};", "  return {command, download, pieces, prepare};"],
    ["    get('command').textContent = result.command || '';", "    get('command').replaceChildren(...ArciShare.pieces(result.command || ''));"],
    // The forecast at the top of the Plan page.
    ["const ArciPlan = (() => {\n", change(read("quick-plan.js"), "{{RULE}}", read("home/rule.js").trimEnd()) + "const ArciPlan = (() => {\n"],
    [logo, ""], ...picture, ...words, ...opinion,
    ["{{SAMPLE}}", sample()]
  ]);
}

const same = (file, part) => [part, () => read(file).match(part)[0]];
const markup = [
  // The commands on the page belong to the version in this checkout.
  ["Use agent-reliability-ci 3.11.0 locally.", `Use agent-reliability-ci ${version} locally.`],
  ["The public model comparison cannot tell us that rate.", "The support example cannot tell us that rate."],
  ["Use the ARCI 3.11.0\n", `Use the ARCI ${version}\n`],
  ["These scripted workflows also worked with 0.128.0, which still triggers a version notice in ARCI 3.10.0.",
    "These scripted workflows also worked with 0.128.0. ARCI prints a notice for versions it was not tested with."],
  // These parts have one wording, kept in the source of the offline page.
  same("../planner.html", /<p class="pl-note">Plan for the whole suite[\s\S]*?<\/p>/),
  same("../planner.html", /<p class="pl-note">Projections assume independent pairs[\s\S]*?<\/p>/),
  same("../planner.html", /<p class="pl-note" id="plan-how">[\s\S]*?<\/p>/),
  same("../planner.html", /<p class="pl-note">With BLOCK above 1 point[\s\S]*?<\/p>/),
  same("../page.html", /<p class="caveat" id="invHint">.*?<\/p>/),
  ['<h2 id="recordTitle"></h2>', '<h2 id="recordTitle" tabindex="-1"></h2>'],
  same("../switch.html", /<p>Group requests by the extra cost of a failure\..*?<\/p>/),
  ["Each tile represents one task. Select a row to inspect each trial.", "Each tile is one task. The answer above calls it a test. Select a row to see each run."],
  ["Observed changes alone don’t establish a regression.", "A single task can change by luck."],
  ['  <div class="nextSteps">\n', "  " + read("../second-opinion.html") + '  <div class="nextSteps">\n'],
  // The button comes right after the files and the choices. Help follows it.
  [/<div id="files">[\s\S]*?<\/code>\n([\s\S]*?<\/details>\n)\n <\/div>\n([\s\S]*?<button id="openFile"[^\n]*\n)/, (_, guide, rest) =>
    read("../second-opinion-files.html") +
    '  <p>No files at hand? Download <a href="/guides/compare-llm-evals/old.jsonl" download>old.jsonl</a> and <a href="/guides/compare-llm-evals/new.jsonl" download>new.jsonl</a>, then select them here.</p>\n' + " </div>\n" + rest + ' <div id="help">\n  ' + read("../second-opinion-kinds.html") + guide + " </div>\n"],
  ["Read files in this tab, up to 8 MiB each.", "Read files in this tab."],
  ['<button id="two">Two JSONL runs</button>', '<button id="two">Results</button>'],
  ["Two prompts. Different results. The provider never read either prompt.", "What luck alone can change"],
  ['<div class="comparison">', opening + '<div class="comparison">'],
  [/<h1 id="headline">.*?<\/h1>/, '<h2 id="headline">A worked example: <span>equal totals, 20 changed tasks</span></h2>'],
  [/<p id="intro">.*?<\/p>/, '<p id="intro">An invented support agent ran 89 tasks, five times each. Both versions passed 388 of 445 runs. The total hides what broke. Choose a task to see all its runs.</p>'],
  ["<small>Baseline</small>", "<small>Old version</small>"], ["<small>Candidate</small>", "<small>New version</small>"],
  [/<button class="btn" data-action="import">(?:(?!<\/button>).)*Compare your eval results<\/button>/, '<button class="btn demo-only" data-action="share">Share this example</button>'],
  ['  <p class="privacy">Files are read locally in this tab.</p>\n', ""],
  ["then open them in <strong>Compare your eval results</strong>", "then choose <strong>Open your results</strong>"],
  ["Baseline · old.jsonl ↓", "Old version · old.jsonl ↓"], ["Candidate · new.jsonl ↓", "New version · new.jsonl ↓"],
  [/<p id="alignment">.*?<\/p>/, '<p id="alignment">The runs of this invented example are paired by round number. Numbering them differently could change the pair counts, not the task scores.</p>'],
  ["Change is candidate minus baseline in percentage points (pp).", "Change is the new version minus the old one, in percentage points (pp)."],
  ['<button class="btn" data-action="import">Open another file</button></div>', '<button class="btn" data-action="import">Open another file</button><button class="btn demo-only" data-action="share">Share this example</button></div>'],
  // The examples are in dollars. Whoever uses another currency picks it in the form.
  same("../planner.html", /<details class="pl-card" id="plan-economics">[\s\S]*?<\/details>/),
  same("../recheck.html", /<select id="rk-unit"[\s\S]*?<\/select>/),
  same("../switch.html", /<select id="sw-unit"[\s\S]*?<\/select>/),
  same("../site.html", /<select id="q-unit"[\s\S]*?<\/select>/),
  [/<section class="s-intro"[\s\S]*<article id="paper">[\s\S]*?<\/article>/, text => text.replaceAll("₹", "$")],
  // Each view gets the same page heading: a claim on the left, what to do on the right.
  ['<div class="sw-head">\n  <div><h1>Estimate model <span>switching costs</span></h1>\n  <p>', '<div class="sw-head band">\n  <h1>Estimate model switching costs</h1>\n  <div class="deck"><p>'],
  ["Compare LLM request prices and the cost of failures by workflow. Your inputs stay in this browser.</p></div>",
    "A cheaper model saves money only if request savings outweigh extra failure costs. Compare costs by workflow. Your inputs stay in this browser.</p>"],
  ["Use my saved runs</button>\n</div>", "Use my saved runs</button></div>\n</div>"],
  [/<h1>Plan an AI agent <span>regression test<\/span><\/h1>\s*<p class="pl-intro">.*?<\/p>/, () => `<div class="band"><h1>Plan an AI agent regression test</h1><div class="deck"><p class="pl-intro">See what a test can find and what it costs, before you pay for a single run. Change the numbers to yours.</p></div></div>\n  ${read("quick-plan.html").trim()}`],
  [/<a href="https:\/\/arcievals\.com\/#setup"[^>]*>the form on the home page<\/a>/, "the forecast at the top of this page"],
  // Both alternative panels need their own level-two heading below the Plan title.
  ["<h3>What drop should the test catch?</h3>", "<h2>What drop should the test catch?</h2>"],
  ["<h3>Test one group from Switch</h3>", "<h2>Test one group from Switch</h2>"],
  // The private session strip also holds the export button.
  ['Clear &amp; return to demo</button></div>', 'Clear &amp; return to demo</button><button class="txt" data-action="share"><span id="shareLabel">Share</span></button></div>'],
  ['href="https://arcievals.com/#memo"', 'href="https://arcievals.com/compare/#memo"'], [">arcievals.com/#memo<", ">arcievals.com/compare/#memo<"],
  ['01 &nbsp; / &nbsp; Your numbers', 'Your numbers'], ['02 &nbsp; / &nbsp; Sample report', 'Sample report'],
  // Without JavaScript only the headings and the way to the guides stay.
  ["#overview>:not(.comparison),.comparison>:not(.hero)", ".band button,#overview>:not(.band,.after)"],
  ["#switch>:not(.sw-head),.sw-head button,#plan>:not(h1,.pl-intro)", "#switch>:not(.sw-head),#plan>:not(.band)"],
  ["  .comparison{display:block}\n", ""]
];
const offline = {
  overview:'This tool reads your files with JavaScript, on your own computer. Turn JavaScript on to use it, or <a href="/guides/compare-llm-evals/">read how to compare two runs</a>.',
  switch:"Turn JavaScript on to use this tool. By hand: subtract the extra cost of handling failures from the monthly savings on model requests.",
  plan:"Turn JavaScript on to use this tool. By hand: for N tasks and R rounds, budget N × (2R + 1) task attempts including discovery."
};

export function toolPage(template, key, routes) {
  const path = paths[key];
  const source = template.match(/<script>([\s\S]*?)<\/script>/)[1];
  const script = program(source, routes);
  let html = change(template, "sha256-" + hash(source), "sha256-" + hash(script));
  html = change(html, source, script);
  for (const [from, to] of markup) {
    const found = typeof from === "string" ? html.split(from).length - 1 : [...html.matchAll(new RegExp(from, "g"))].length;
    assert.equal(found, 1, "Expected one match: " + from);
    html = html.replace(from, typeof to === "string" ? () => to : to);
  }
  const [head, body] = html.split("</head>");
  return [[routes.overview.title, title], ...endings, [routes.overview.description, description]]
    .reduce((text, [from, to]) => text.replaceAll(from, to), head)
    .replace(/^<meta name="google-site-verification".*\n/m, "").replace(/^<script type="application\/ld\+json">.*\n/m, "")
    .replaceAll('"https://arcievals.com/"', '"https://arcievals.com' + path + '"')
    .replace(/<link rel="icon"[^>]*>/, '<link rel="icon" href="/favicon.png">\n<script type="application/ld+json">' + identity + "</script>")
    .replace(/<style>[\s\S]*?<\/style>/, () => "<style>\n" + theme + read("tool.css") + read("quick-plan.css") + read("../second-opinion.css") + "</style>") + "</head>" + body
    .replace(/<header>[\s\S]*?<\/header>/, () => header(path))
    .replace(/<section class="reading"[\s\S]*?<\/section>\n(?=<\/main>)/, () => after + "\n")
    .replace(/<footer class="wrap">[\s\S]*?<\/footer>/, () => footer(path))
    .replace(/<noscript>Enable JavaScript[\s\S]*?<\/noscript>/, () => "<noscript><p>" + offline[key] + "</p></noscript>")
    .replace('<main class="wrap"', "<main");
}
