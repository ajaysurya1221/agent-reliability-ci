// Compare, Switch and Plan are one application with three addresses. The frame comes from a pinned
// template. The tools inside it come from the files next to this folder, which the offline page uses too.
// The changes below are exact: each one must match once, or the build stops.
import assert from "node:assert/strict";
import {runInNewContext} from "node:vm";
import {exampleRows, sample, signs, version} from "../build.mjs";
import {early, footer, github, hash, header, read, theme} from "./shell.mjs";
import {identity} from "./home/home.mjs";

export function change(html, key, replacement) {
  assert.equal(html.split(key).length, 2, "Expected a single insertion point: " + key.slice(0, 72));
  return html.replace(key, () => replacement);
}
const swap = (text, pairs) => pairs.reduce((out, [from, to]) => change(out, from, to), text);

const study = "/case-studies/evaluation-coverage/";
const paths = {overview:"/compare/", switch:"/switch/", plan:"/plan/"};
const title = "Compare two AI agent test runs in your browser | ARCI";
const titles = {"/compare/":"ARCI Compare", "/switch/":"ARCI Switch", "/plan/":"ARCI Plan"};
// One ending for every page title.
const endings = [["LLM Switching Cost Calculator — ARCI Switch", "LLM cost calculator that counts failed tasks | ARCI"],
  ["Plan an AI Agent Regression Test — ARCI Plan", "Plan an AI agent regression test | ARCI"]];
const description = "Open the results of your old and new version. See if the average really moved, which tasks changed and which grades are missing. Files stay on your computer.";
// The search previews of the other two tools, in plain words.
const descriptions = {
  switch:"Compare the monthly cost of two AI models with failed tasks counted. See how many extra failures would use up the savings. Free, in your browser.",
  plan:"See which drop your number of tasks and rounds can find, and how many runs it costs at most, before you pay for one. Then copy the command. Free."
};
const previews = routes => [[routes.overview.title, title], ...endings, [routes.overview.description, description],
  ...Object.entries(descriptions).map(([key, text]) => [routes[key].description, text])];

// Two made-up files for a visitor who has none at hand: 60 tests, of which 15 break and 2 get better. The build stops
// if the answer is anything but "worse".
export const exampleFiles = (() => {
  const names = read("../../src/arci/compare/example/old.jsonl").trim().split("\n").map(row => JSON.parse(row).task_id).sort();
  assert.equal(names.length, 60);
  const place = names.map((_, i) => i * 37 % 60);
  const file = passes => names.map((task_id, i) => JSON.stringify({task_id, outcome:passes(place[i]) ? "pass" : "fail"}) + "\n").join("");
  const files = {"old.jsonl":file(at => at >= 8), "new.jsonl":file(at => at < 2 || at >= 23)};
  const {sentences} = runInNewContext(read("../second-opinion.js") + "\nArciCompare").compare(Object.entries(files).map(([name, text]) => ({name, text})));
  assert.equal(sentences.answer, "Answer: worse on these 60 tests. NEW is 21.7 points behind; range -39.4 to -4.6 (95%).");
  return files;
})();

// The page opens on the tool. The worked example comes second.
const opening = `<div class="band">
   <h1>Is the new version really better?</h1>
   <div class="deck">
    <p>Open the results you already have. ARCI tries each missing grade as the best and as the worst result, then answers “better”, “worse” or “can’t tell yet”. If your results are pass or fail and both sides have the same runs, it also shows every task that changed.</p>
    <div class="go"><button class="btn primary" data-action="import">Open your results</button>
    <a class="txt" href="/guides/compare-llm-evals/#excerpt" data-leaves>What the files look like</a></div>
    <small>Result files from your test tool, for example JSONL or CSV. They stay on your computer. No account.</small>
   </div>
  </div>
  `;
const after = `<section class="after" aria-label="After the comparison">
   <div><h2>Missing grades can undo a win</h2>
    <p>We compared 2,016 pairs of public Terminal-Bench submissions. Just 2.3% of the runs we counted had no grade. Leave those out, and 1,330 pairs have a clear winner. In 146 of them, 1&nbsp;in&nbsp;9, the missing grades could undo the win. Without the three submissions with the most gaps, it is 1&nbsp;in&nbsp;15.</p>
    <p><a href="/research/missing-grades/" data-leaves>See how we counted</a></p></div>
   <div><h2>Then test the change itself</h2>
    <p>Saved results can show that the average moved. They cannot approve a release. For that, ARCI runs both versions again on the same tasks, checks whether the pass rate fell by more than you accept, and says ship, stop or can’t tell yet.</p>
    <p><a href="/guides/ai-agent-regression-testing/" data-leaves>Test a change in GitHub Actions</a> or <a href="/setup/#try" data-leaves>try the command in one minute</a></p></div>
   <div id="cov-detail"><h2>Check that both runs have the same tasks</h2>
    <p>A score can rise because tasks were missing before. An AI coding agent went from 371 to 408 of 500 solved. On the tasks both runs handed in, each solved 371. The other 37 came from tasks the earlier run never handed in.</p>
    <p><a href="${study}" data-leaves>Read the case study</a></p></div>
  </section>`;

// The question behind each of the other two tools, with its short answer. It is there without JavaScript too.
const answers = {
  switch:`<section class="asked" aria-label="About switching models">
   <h2>When does a cheaper model save money?</h2>
   <p>When the savings on requests are larger than the extra cost of failures. In our made-up example, a support team saves $80,000 a month on requests. One of two systems still costs $14,000 a month more than before, because it misses more billing questions.</p>
   <p><a href="/guides/llm-switching-costs/" data-leaves>See the example step by step</a> or <a href="/guides/test-a-new-llm/" data-leaves>test the new model in your agent first</a></p>
  </section>`,
  plan:`<section class="asked" aria-label="About the number of runs">
   <h2>How many runs does a test of an AI agent need?</h2>
   <p>For 20 tasks and at most 20 rounds, plan up to 820 task runs: 20 × (2 × 20 + 1). Each round runs every task once with both versions, and one run before that lists the tasks. ARCI stops earlier if the evidence is enough.</p>
   <p><a href="/plan/calculator/" data-leaves>How many eval runs do I need?</a></p>
  </section>`
};

const excerpt = (file, start, end) => {
  const text = read(file), at = text.indexOf(start);
  assert(at > 0 && text.indexOf(end, at) > at, "Expected this part in " + file + ": " + start.trim());
  return text.slice(at, text.indexOf(end, at));
};
// What to do next, as links. The plan opens in this tab, where the results stay. Setup opens in a new one.
const steps = '    fill("opNext", sentences.next.map(opened ? field : plain));\n';
export const nextLinks = text => change(text, steps, steps + `    for (const item of $("opNext").children) {
      item.replaceChildren(...item.textContent.split(/(Plan a new comparison|test the change with fresh runs|arci check-change)/).map((part, i) => {
        if (!(i % 2)) return part;
        if (part.startsWith("arci")) return make("code", part);
        const link = make("a", part), plan = part.startsWith("Plan");
        link.href = plan ? "/plan/" : "/setup/";
        if (plan) { // the tools share this page, so a plain click changes the view and keeps what the reader typed
          link.dataset.view = "plan";
          link.onclick = event => document.querySelector("#menu [data-view=plan]").onclick(event);
        }
        else Object.assign(link, {target:"_blank", rel:"noopener noreferrer", title:"Opens in a new tab to keep your results here"});
        return link;
      }));
    }\n`);
// The answer for saved results: the same hooks that ../app.js and ../share.js carry.
const opinion = [
  ["// User-supplied strings go through text nodes.", read("../second-opinion.js") + nextLinks(read("../second-opinion-view.js")) + "// User-supplied strings go through text nodes."],
  ['local ? ["Baseline", "Candidate"]', 'local ? ["Old version", "New version"]'],
  ['if (!comparison && (key === "overview" || key === "switch")) key = "replay";',
    'if (!comparison && (key === "overview" || key === "switch")) key = opinion ? "overview" : "replay";'],
  ['    $("shareLabel").closest("button").hidden = story || key === "plan";\n',
    '    $("shareLabel").closest("button").hidden = story || key === "plan";\n    $("overview").classList.toggle("answerOnly", !comparison);\n'],
  ["  function activate(c, r, privateMode, focus = true) {\n", "  function activate(c, r, privateMode, focus = true, answer = null) {\n    opinion = answer;\n"],
  ["    ArciPlan.setTasks((c || r).taskCount, local, !!c?.errors);\n",
    "    ArciOpinion.show(answer, local, c);\n    ArciPlan.setTasks(c || r ? (c || r).taskCount : answer.plan.tests, local, !!c?.errors);\n    ArciQuick.tasks(local ? (c || r)?.taskCount ?? answer.plan.tests : 20);\n"],
  ["counts: c ? counts : null});", "counts: c ? counts : null, answer});"],
  ['view(stayInSwitch ? "switch" : c ? "overview" : "replay", focus, focus);', 'view(stayInSwitch ? "switch" : c || answer ? "overview" : "replay", focus, focus);'],
  ["  ArciOnboarding.init();\n", "  ArciOnboarding.init();\n" + excerpt("../app.js", "  // The same tasks again", "  function demo(")],
  ["  function shortcut() {\n    const fragment = location.hash.slice(1);\n    if (fragment === \"main\") return;\n",
    excerpt("../app.js", "  // Links inside the page only", "    for (const dialog of document.querySelectorAll(\"dialog[open]\")) dialog.close();\n    if (fragment")],
  ["    if (key === \"replay\" && !record) key = \"overview\";\n", "    const asked = key;\n    if (key === \"replay\" && !record) key = \"overview\";\n"],
  ["        history.pushState(null, \"\", target);\n      }\n", "        history.pushState(null, \"\", target);\n      } else if (!push && hosted && key !== asked) {\n        history.replaceState(null, \"\", target);\n      }\n"],
  ["\"Open two complete runs to estimate costs\"", "\"Needs pass or fail results with the same runs on both sides, for at most 10,000 tasks\""]
];
// Each of these modules is the file next to this folder, as it is.
const modules = {ArciData:"data", ArciPlan:"planner", ArciShare:"share", SwitchMath:"switch-math", SwitchPlans:"switch-plans", SwitchBrief:"switch-brief",
  ArciSwitch:"switch", ArciInvestigation:"investigation", ArciRecheck:"recheck", ArciOnboarding:"onboarding", SwitchSite:"site"};
function module(source, name) {
  const start = source.indexOf(`const ${name} = (() => {\n`), end = source.indexOf("\n})();\n", start);
  assert(start >= 0 && end > start, "Expected the module " + name);
  return source.slice(start, end + 7);
}
// Of the application around them, these parts.
const app = read("../app.js");
const borrowed = [
  ['  // At most 100,000 pairs, so one', '  const start = document.body.dataset.start;'],
  ['  let single = false, ticket = 0;\n', '  ArciOnboarding.init();\n'],
  ['  function demo(focus = true) {\n', '  const go = key =>']
];
function borrow(source, [start, end]) {
  const part = text => {
    assert.deepEqual([start, end].map(key => text.split(key).length), [2, 2], "Expected one part: " + start.trim());
    return text.slice(text.indexOf(start), text.indexOf(end));
  };
  return change(source, part(source), part(app));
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
  const parts = Object.entries(modules).reduce((text, [name, file]) => change(text, module(text, name), module(read(`../${file}.js`), name)), template);
  const source = borrowed.reduce(borrow, parts);
  const logo = source.match(/ {4}\/\/ Use the geometry from docs\/assets\/mark\.svg[\s\S]*?g\.stroke\(\);\n/)[0];
  return swap(source, [
    // The tool moved from the front page to its own address.
    ['"overview":{"path":"/"', '"overview":{"path":"/compare/"'],
    ...previews(routes),
    ['const paths = {overview:"/", switch:"/switch/", plan:"/plan/", replay:"/#replay"};',
      'const paths = {overview:"/compare/", switch:"/switch/", plan:"/plan/", replay:"/compare/#replay"};'],
    ['document.querySelectorAll("nav [data-view]")', 'document.querySelectorAll("nav [data-view], .foot li [data-view]")'],
    ['const path = story ? "/#" + key : paths[key];', 'const path = story ? "/compare/#" + key : paths[key];'],
    ['  const url = "https://arci-switch.pages.dev/";\n', '  const url = siteRoot + "compare/";\n'],
    ["  const calculator = 'https://arci-switch.pages.dev/plan/calculator/';\n", "  const calculator = siteRoot + 'plan/calculator/';\n"],
    // The site has no form to ask for a review.
    [excerpt("../switch.js", "    id('enquiry').open = true;", "    load();\n  }\n\n  function enableBrief"), ""],
    [excerpt("../switch.js", "  function draft() {", "  el('source').onchange ="), ""],
    ["  id('enquiry').onchange = draft;\n", ""],
    ['  $("home").onclick = event => navigate(event, "overview");\n', ""],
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
    // Each option of a command stays in one piece when the line wraps. A long path breaks after a slash.
    ["  function command(text) {", `  function pieces(text) {
    return text.split(/( (?=--)|\\n)/).map(part => {
      if (part === " " || part === "\\n") return part;
      const piece = document.createElement("span");
      piece.append(...part.split(/(?<=\\w\\/)(?=\\w)/).flatMap((name, i) => i ? [document.createElement("wbr"), name] : [name]));
      return piece;
    });
  }
  function command(text) {`],
    ["    code.textContent = text;", "    code.replaceChildren(...pieces(text));"],
    ["  return {command, download, prepare};", "  return {command, download, pieces, prepare};"],
    ["    get('command').textContent = result.command || '';", "    get('command').replaceChildren(...ArciShare.pieces(result.command || ''));"],
    // The notes at wrong fields, which every form uses, and the forecast at the top of the Plan page.
    ["const ArciPlan = (() => {\n", read("../fields.js") + change(read("quick-plan.js"), "{{RULE}}", read("home/rule.js").trimEnd()) + "const ArciPlan = (() => {\n"],
    [logo, ""], ...picture, ...opinion,
    ["{{SAMPLE}}", sample()],
    ['experiment:"Fictional support example"', 'experiment:"FAQ and billing example"'], ['memo:"Sample assessment"', 'memo:"Sample report"'],
    ['    ArciPlan.scope("workflow");\n    go("plan");', '    go("plan");\n    ArciPlan.reveal("workflow");']
  ]);
}

// One part of the page as the source next to this folder has it.
const source = (file, part = /[\s\S]*/) => read(file).match(part)[0].replaceAll("{{VERSION}}", version);
const same = (file, part) => [part, () => source(file, part)];
const markup = [
  // The commands on the page belong to the version in this checkout.
  ["Download image · 1200 × 630", "Download image · 1200&nbsp;×&nbsp;630"],
  ["Use agent-reliability-ci 3.11.0 locally.", `Use agent-reliability-ci ${version} locally.`],
  ["These scripted workflows also worked with 0.128.0, which still triggers a version notice in ARCI 3.10.0.",
    "These scripted workflows also worked with 0.128.0. ARCI prints a notice for versions it was not tested with."],
  // The tools have one wording and one set of fields, kept in the sources of the offline page.
  same("../page.html", /<div class="mapPanel">[\s\S]*?id="explore">.*<\/button>/),
  same("../page.html", /<section id="investigation"[\s\S]*?<\/section>/),
  [/<details id="contrast">[\s\S]*?<\/details>/, () => source("../contrast.html").trimEnd()],
  same("../page.html", /<section id="details"[\s\S]*?<\/section>/),
  same("../page.html", /<section id="replay" hidden>[\s\S]*?<\/section>/),
  same("../page.html", /<label>ARCI[^\n]*id="recordFile">[\s\S]*?<\/p>/),
  same("../page.html", /<div id="publicTools">.*\n/),
  same("../switch.html", /<div class="sw-line sw-source">[\s\S]*?<button class="btn compact" id="sw-export">[\s\S]*?(?=\{\{SCENARIOS|<div class="scenarios">)/),
  [/<div id="sw-editor">[\s\S]*?(?=<\/section>\n <section id="plan")/, () => source("../switch.html", /<div id="sw-editor">[\s\S]*?(?=<div class="sw-foot">)/)],
  [/<div class="pl-scopes"[\s\S]*?(?=\n <\/section>\n<div id="landing")/, () =>
    source("../planner.html", /<div class="pl-scopes"[\s\S]*/).replace("{{FORECAST}}", exampleRows()) + source("../recheck.html")],
  same("../site.html", /<div class="s-fields">[\s\S]*?<\/div>/),
  same("../site.html", /<h2>Hold the switch\. Verify[\s\S]*?production reliability\.<\/p>/),
  ["Observed changes alone don’t establish a regression.", "A single task can change by luck."],
  ['  <div class="nextSteps">\n', "  " + read("../second-opinion.html") + '  <div class="nextSteps">\n'],
  // The button comes right after the files and the choices. Help follows it.
  [/<div id="files">[\s\S]*?<\/code>\n([\s\S]*?<\/details>\n)\n <\/div>\n([\s\S]*?<button id="openFile"[^\n]*\n)/, (_, guide, rest) =>
    read("../second-opinion-files.html") +
    '  <p>No files at hand? Download <a href="/compare/old.jsonl" download>old.jsonl</a> and <a href="/compare/new.jsonl" download>new.jsonl</a>, then select them here. They hold 60 made-up tasks, and the new version is worse.</p>\n' + " </div>\n" + rest + ' <div id="help">\n  ' + read("../second-opinion-kinds.html") + guide + " </div>\n"],
  ["Read files in this tab, up to 8 MiB each.", "Read files in this tab."],
  ['<button id="two">Two JSONL runs</button>', '<button id="two">Results</button>'],
  ["Two prompts. Different results. The provider never read either prompt.", "What luck alone can change"],
  ['<div class="comparison">', opening + '<div class="comparison">'],
  [/<h1 id="headline">.*?<\/h1>/, '<h2 id="headline">A worked example: <span>equal totals, 20&nbsp;changed tasks</span></h2>'],
  [/<p id="intro">.*?<\/p>/, '<p id="intro">An invented support agent ran 89 tasks, five times each. Both versions passed 388 of 445 runs. The total hides what broke. Choose a task to see all its runs.</p>'],
  ["<small>Baseline</small>", "<small>Old version</small>"], ["<small>Candidate</small>", "<small>New version</small>"],
  [/<button class="btn" data-action="import">(?:(?!<\/button>).)*Compare your eval results<\/button>/, '<button class="btn demo-only" data-action="share">Share this example</button>'],
  ['  <p class="privacy">Files are read locally in this tab.</p>\n', ""],
  ["then open them in <strong>Compare my runs</strong>", "then choose <strong>Open your results</strong>"],
  ['<button class="btn" data-action="import">Open another file</button></div>', '<button class="btn" data-action="import">Open another file</button><button class="btn demo-only" data-action="share">Share this example</button></div>'],
  // The examples are in dollars. Whoever uses another currency picks it in the form.
  same("../site.html", /<select id="q-unit"[\s\S]*?<\/select>/),
  [/<section class="s-intro"[\s\S]*<article id="paper">[\s\S]*?<\/article>/, text => text.replaceAll("₹", "$")],
  // Each view gets the same page heading: a claim on the left, what to do on the right.
  ['<div class="sw-head">\n  <div><h1>Estimate model <span>switching costs</span></h1>\n  <p>', '<div class="sw-head band">\n  <h1>Estimate model switching costs</h1>\n  <div class="deck"><p>'],
  ["Compare LLM request prices and the cost of failures by workflow. Your inputs stay in this browser.</p></div>",
    "A cheaper model saves money only if request savings outweigh extra failure costs. Compare costs by type of work. Your inputs stay in this browser.</p>"],
  ["Use my saved runs</button>\n</div>", "Use my saved runs</button></div>\n</div>"],
  [/<h1>Plan an AI agent <span>regression test<\/span><\/h1>\s*<p class="pl-intro">.*?<\/p>/, () => `<div class="band"><h1>Plan an AI agent regression test</h1><div class="deck"><p class="pl-intro">See what a test can find and what it costs, before you pay for a single run. Change the numbers to yours.</p></div></div>\n  ${read("quick-plan.html").trim()}`],
  [/<a href="https:\/\/arcievals\.com\/plan\/"[^>]*>the forecast on the Plan page<\/a>/, "the forecast at the top of this page"],
  // Both alternative panels need their own level-two heading below the Plan title.
  ["<h3>What drop should the test catch?</h3>", "<h2>What drop should the test catch?</h2>"],
  ["<h3>Test one group from Switch</h3>", "<h2>Test one group from Switch</h2>"],
  // The private session strip also holds the export button.
  ['Clear &amp; return to demo</button></div>', 'Clear &amp; return to demo</button><button class="txt" data-action="share"><span id="shareLabel">Share</span></button></div>'],
  ['href="https://arcievals.com/#memo"', 'href="https://arcievals.com/compare/#memo"'], [">arcievals.com/#memo<", ">arcievals.com/compare/#memo<"],
  // The page opens on this example.
  ['<option value="runs">Current comparison</option>', '<option value="runs" selected>Example: account recovery</option>'],
  // One name for each example and one for the report.
  [">Support inbox example</button>", ">FAQ and billing example</button>"], ['<p class="s-kicker">Fictional support example</p>', '<p class="s-kicker">Made-up example</p>'],
  ["<b>Monthly cost</b><span>Fictional support example</span>", "<b>Monthly cost</b><span>FAQ and billing example</span>"],
  ["Decision memo</b><span>Synthetic support workflow</span>", "Sample report</b><span>Account recovery example</span>"], ["Switch decision brief</h2>", "Switching cost report</h2>"],
  ['01 &nbsp; / &nbsp; Your numbers', 'Your numbers'], ['02 &nbsp; / &nbsp; Sample report', 'Sample report'],
  // Without JavaScript only the headings and the way to the guides stay.
  ["#overview>:not(.comparison),.comparison>:not(.hero)", ".band button,#overview>:not(.band,.after)"],
  ["#switch>:not(.sw-head),.sw-head button,#plan>:not(h1,.pl-intro)", "#switch>:not(.sw-head,.asked),#plan>:not(.band,.asked)"],
  ["  .comparison{display:block}\n", ""]
];
const offline = {
  overview:'This tool reads your files with JavaScript, on your own computer. Turn JavaScript on to use it, or <a href="/guides/compare-llm-evals/">read how to compare two runs</a>.',
  switch:"Turn JavaScript on to use this tool. By hand: subtract the extra cost of handling failures from the monthly savings on model requests.",
  plan:"Turn JavaScript on to use this tool. By hand: for N tasks and R rounds, budget N × (2R + 1) task attempts including discovery."
};

// What a search engine reads: this tool with its own address, as a part of the site.
const {name, url, maintainer} = JSON.parse(identity);
function entry(head, path) {
  const meta = part => head.match(new RegExp(part + '"([^"]*)"'))[1].replaceAll("&amp;", "&");
  return JSON.stringify({"@context":"https://schema.org", "@type":"WebApplication", name:titles[path], url:url.replace(/\/$/, path),
    description:meta('<meta name="description" content='), applicationCategory:"DeveloperApplication", operatingSystem:"Any",
    browserRequirements:"Needs JavaScript", isAccessibleForFree:true, offers:{"@type":"Offer", price:"0", priceCurrency:"USD"},
    isPartOf:{"@type":"WebSite", name, url, maintainer}}).replaceAll("<", "\\u003c");
}

export function toolPage(template, key, routes, bare = false) {
  const path = paths[key];
  const old = template.match(/<script>([\s\S]*?)<\/script>/)[1];
  const script = change(program(old, routes), "'use strict';\nconst Demo = ", "'use strict';\n" + unpack + "const Demo = ") + "arciReady();\n";
  // The program waits outside while the page around it changes.
  let html = change(change(template, "sha256-" + hash(old), "sha256-" + hash(early) + "' 'sha256-" + hash(script)), old, "{{PROGRAM}}");
  for (const [from, to] of markup) {
    const found = typeof from === "string" ? html.split(from).length - 1 : [...html.matchAll(new RegExp(from, "g"))].length;
    assert.equal(found, 1, "Expected one match: " + from);
    html = html.replace(from, typeof to === "string" ? () => to : to);
  }
  const [head, body] = html.split("</head>");
  const named = previews(routes)
    .reduce((text, [from, to]) => text.replaceAll(from, to), head);
  const page = named
    .replace(/^<meta name="google-site-verification".*\n/m, "").replace(/^<script type="application\/ld\+json">.*\n/m, "")
    .replaceAll('"https://arcievals.com/"', '"https://arcievals.com' + path + '"')
    .replace(/<link rel="icon"[^>]*>/, '<link rel="icon" href="/favicon.png">\n<script type="application/ld+json">' + entry(named, path) + "</script>")
    .replace(/<style>[\s\S]*?<\/style>/, () => "<style>\n" + theme + read("tool.css") + read("quick-plan.css") + read("../second-opinion.css") + read("../signs.css") + "</style>") + "</head>" + body
    .replace(/<header>[\s\S]*?<\/header>/, () => header(path))
    .replace(/<section class="reading"[\s\S]*?<\/section>\n(?=<\/main>)/, () => after + "\n")
    .replace(/<footer class="wrap">[\s\S]*?<\/footer>/, () => footer(path))
    .replace(/<noscript>Enable JavaScript[\s\S]*?<\/noscript>/, () => "<noscript><p>" + offline[key] + "</p></noscript>")
    .replace('<main class="wrap"', "<main")
    // An option and its value stay on one line, where a break after the dashes would read as another command.
    .replace(/<code>(--[a-z-]+ [\d/]+|--rule \w+)<\/code>/g, '<code class="nw">$1</code>');
  const drawn = change(signs(page), '<meta name="viewport"', "<script>" + early + '</script>\n<meta name="viewport"');
  assert.doesNotMatch(drawn, /[→↓↑↗←]\s*(<\/span>)?\s*<\/(a|button)>/, "A text arrow is left in a link or button");
  const asked = Object.entries(answers).reduce((text, [id, words]) => {
    const [whole] = element(text, "#" + id);
    return change(text, whole, whole.replace(/\s*<\/section>$/, () => "\n  " + words + "\n </section>"));
  }, drawn);
  return change(ownFirst(bare ? asked : opened(asked, path), key), "{{PROGRAM}}", script);
}

// All three addresses hold all three tools. At its own address each tool comes first, and the parts that are not shown
// wait in a <template>. So whoever reads the page without JavaScript, as most AI crawlers do, meets one tool and one main
// heading. The first line of the script puts the parts back before anything else runs.
const unpack = 'for (const part of document.querySelectorAll("template[data-tab]")) part.replaceWith(part.content);\n';
function ownFirst(html, key) {
  for (const selector of ["#overview", "#replay", "#switch", "#plan", "#landing", ".after"]) {
    const [whole] = element(html, selector), own = selector === "#" + key || (key === "overview" && selector === ".after");
    if (!own) html = change(html, whole, "<template data-tab>" + whole + "</template>");
    else if (key !== "overview") html = change(change(html, whole, ""), '<template data-tab><section id="overview"', whole + '\n<template data-tab><section id="overview"');
  }
  return html;
}

// The finished examples, put into their places. first-view.mjs writes that file. Each page holds the forecast of the
// Plan page too, because it can show that page without loading it.
function opened(html, path) {
  const views = JSON.parse(read("first-view.json"));
  for (const [selector, {from, names, inside}] of Object.entries({...views["/plan/"], ...views[path]})) {
    const [whole, open, tag] = element(html, selector);
    assert.equal(hash(whole), from, "The markup of " + selector + " changed. Run first-view.mjs --write");
    html = change(html, whole, open.replace(/ class="[^"]*"|(?=>$)/, names ? ` class="${names}"` : "") + inside + `</${tag}>`);
  }
  return html;
}
// One element with all it holds: its whole text, its opening tag and the name of that tag.
export function element(html, selector) {
  const name = selector.slice(1), mark = selector[0] === "#" ? `id="${name}"` : `class="${name}"`;
  const [open, tag] = html.match(new RegExp(`<(div|span|section)\\b[^>]*${mark}[^>]*>`)) ?? assert.fail("Expected a place for " + mark);
  const start = html.indexOf(open);
  let depth = 0;
  for (const part of html.slice(start).matchAll(new RegExp(`<(/?)${tag}\\b[^>]*>`, "g")))
    if (!(depth += part[1] ? -1 : 1)) return [html.slice(start, start + part.index + part[0].length), open, tag];
  assert.fail("Expected the end of " + mark);
}
