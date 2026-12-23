// Recreate the public tools from verified HTML. Only the explicit outputs below are deployed.
import {createHash} from "node:crypto";
import assert from "node:assert/strict";
import {readFileSync, writeFileSync, mkdirSync} from "node:fs";
import {dirname, join} from "node:path";
import {fileURLToPath} from "node:url";
import {runInNewContext} from "node:vm";
import {csv, researchPage} from "./research.mjs";
import {deepEvalGuide, guide, reports} from "./deepeval.mjs";
import {pairedGuide, planningExample} from "./paired-guide.mjs";
import {promptfooFixture} from "../onboarding.mjs";
import {opening, compareBand, proof, displayFaces} from "./journal.mjs";
import {themeFixes} from "./theme-fixes.mjs";
import {auditData} from "./audit-data.mjs";
import {route as audit, auditPage, paperTitle, subtitle} from "./audit.mjs";
import {fixture, sample} from "../build.mjs";
import {coverage, csv as coverageCsv, contact, inputs} from "../coverage.mjs";
import {prepare} from "../calculator.mjs";
import {digest, selection} from "../preview-v4/selection.mjs";
import {checkPage} from "../preview-v4/preview.mjs";
import {evidence, render} from "../preview-v4/evidence.mjs";

assert.equal(process.argv.length, 3, "Usage: node compare/public-site/build.mjs <empty external directory>");
const root = fileURLToPath(new URL("../../", import.meta.url));
const origin = "https://arcievals.com";
const lab = "/research/";
const research = "/evidence/low-disagreement/";
const study = "/case-studies/evaluation-coverage/";
const archive = "/case-studies/terminal-bench/";
const github = "https://github.com/ajaysurya1221/agent-reliability-ci";
const maintainer = {"@type":"Person", name:"Ajay Surya Senthilrajan", url:"https://github.com/ajaysurya1221"};
const paperMaintainer = {"@type":"Person", name:maintainer.name};
const credit = `Maintained by <a href="${maintainer.url}" target="_blank" rel="noopener noreferrer"><u>${maintainer.name}</u></a>`;
const bytes = path => readFileSync(new URL(path, import.meta.url));
const read = path => bytes(path).toString("utf8").replaceAll("\r\n", "\n");
const pins = {
  ...JSON.parse(read("../preview-v4/baseline-v1.json")),
  ...JSON.parse(read("template-pins.json"))
};
const files = new Map();
const hash = value => createHash("sha256").update(value).digest("base64");
const theme = read("journal.css");
function stylePage(html) {
  // The evidence page pins styles individually. Preserve its original policy.
  if (html.includes("style-src 'sha256-")) {
    html = change(html, "style-src 'sha256-", "style-src 'sha256-" + hash(theme) + "' 'sha256-");
  }
  return change(html, "</head>", "<style>" + theme + "</style>\n</head>");
}
for (const name of ["typewriter", "robot", "monitor", "typewriter-small", "robot-small", "monitor-small", "field-notes"]) {
  const image = bytes("art/" + name + ".webp");
  assert.equal(image.toString("ascii",8,12), "WEBP");
  files.set((name === "field-notes" ? lab : "/art/") + name + ".webp", image);
}
files.set("/art/Newsreader-LICENSE.txt", bytes("art/Newsreader-LICENSE.txt"));
const pages = new Map();

function pinned(path, data) {
  assert.equal(digest(data), pins[path], "Public source changed: " + path);
  return data;
}

function change(html, key, replacement) {
  assert.equal(html.split(key).length, 2, "Expected a single insertion point: " + key.slice(0, 72));
  return html.replace(key, () => replacement);
}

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

// Keep the historical data URL stable for existing downloads.
const parser = runInNewContext(read("../data.js") + "\nArciData");
const archived = parser.compare(...["forge-opus-4.6","forge-gpt-5.4"].map(name =>
  read("../../examples/terminal_bench/" + name + ".jsonl")));
const {comparison} = fixture();
files.set(study + "coverage.csv", coverageCsv);
const scores = ["task_id,opus_4_6_passes,gpt_5_4_passes,attempts_per_model"];
for (const task of archived.tasks) {
  assert.match(task.id, /^[a-z0-9][a-z0-9_.-]*$/i);
  scores.push([task.id,task.oldPass,task.newPass,archived.roundCount].join(","));
}
assert.equal(scores.length, 90);
assert(scores.includes("install-windows-3.11,3,0,5") && scores.includes("chess-best-move,0,5,5"));
files.set(archive + "task-scores.csv", scores.join("\n") + "\n");
const style = "<style>\n" + read("story.css") + read("../coverage.css") + "</style>\n";
// Use the original attempt order, including failures. No ordering by grade.
function attempts(tasks, caption, rounds = 5, baseline = "Support A", candidate = "Support B") {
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
    <thead><tr><th scope="col">Task</th><th scope="col">${baseline}</th><th scope="col">${candidate}</th></tr></thead>
    <tbody>${tasks.map(t => `<tr><th scope="row">${t.id}</th>${cell(t.old,t.oldPass)}${cell(t.new,t.newPass)}</tr>`).join("")}</tbody>
  </table>`;
}
const examples = ["account-restore","gift-balance"].map(id => comparison.tasks.find(t => t.id === id));
const story = change(read("story.html"), "{{ATTEMPTS}}", attempts(examples, "Five synthetic attempts per version"));
const link = `<li><a href="${research}" target="_blank" rel="noopener noreferrer">Compare ARCI and agentstats K10 in simulations</a></li>
<li><a href="${audit}" target="_blank" rel="noopener noreferrer">Explore 72 Terminal-Bench submissions and 2,556 score comparisons</a></li>`;
function coverageLink(html) {
  return html.replaceAll(archive, study).replaceAll("Terminal-Bench case study","task coverage example");
}
function related(html) {
  return change(coverageLink(html), "</ul></section>", link + "</ul></section>");
}
const websiteTag = base.match(/<script type="application\/ld\+json">(.*?)<\/script>/);
const website = JSON.stringify({...JSON.parse(websiteTag[1]), maintainer});
const identity = '<script type="application/ld+json">' + website + '</script>';
const publication = auditData(root);
const faces = displayFaces(bytes);
const program = read("press.js");
const homeTitle = "AI Agent Regression Testing in CI | ARCI";
const summary = "OpenHands resolved 37 more issues. What changed? Inspect task coverage, compare saved LLM evaluations privately and check agent regressions in CI.";
// Change the search preview in both the head and the in-tab navigation table.
// Keep the visible text of each task as its accessible name, with extra detail
// available separately. Never calculate a hash for unverified template code.
function updateTools(html) {
  const executable = html.match(/<script>([\s\S]*?)<\/script>/)[1];
  const row = 'row.setAttribute("aria-label", t.id + ", " + note(t) + ". Inspect trials");';
  const updatedRoutes = change(change(executable, routes.overview.title, homeTitle), routes.overview.description, summary);
  const accessible = change(updatedRoutes, row,
    'row.setAttribute("aria-description", note(t) + ". Inspect trials");');
  // Leaving the tools clears tab-local results on pagehide. The Switch model
  // tracks both imports (including decision-only replays) and manual values,
  // even when another tool or the other input mode hides them.
  const update = "  function update() {";
  // The saved DeepEval example supplies a single round.
  const labels = change(change(accessible, "{{SAMPLE}}", sample()), '${r.taskCount} tasks · ${r.suppliedRounds} rounds supplied',
    '${plural(r.taskCount, "task")} · ${plural(r.suppliedRounds, "round")} supplied');
  const updated = change(labels, update, update + `
    const resultFields = ["oldRate", "newRate", "trials", "oldPass", "newPass"];
    const protect = local || (manual && rows.some(row =>
      resultFields.some(key => String(row[key] ?? "").trim() !== "")));
    const researchLink = document.querySelector('header nav a[href="/research/"]');
    if (protect) {
      researchLink.target = "_blank";
      researchLink.rel = "noopener noreferrer";
      researchLink.title = "Opens in a new tab to keep your results here";
    } else {
      researchLink.removeAttribute("target");
      researchLink.removeAttribute("rel");
      researchLink.removeAttribute("title");
    }`);
  html = change(html, "sha256-" + hash(executable), "sha256-" + hash(updated));
  html = change(html, executable, updated);
  html = html.replaceAll(routes.overview.title, homeTitle).replaceAll(routes.overview.description, summary);
  return change(html, 'property="og:image" content="https://arcievals.com/social-card.png"',
    'property="og:image" content="https://arcievals.com/art/journal.png"');
}
const journal = coverage() + opening(read("press.html")) + compareBand(comparison);
const tools = Object.values(routes).map(r => r.path);
for (const [key, route] of Object.entries(routes)) {
  let html = updateTools(original(key)).replace(/<link rel="icon" href="(?:\.\.\/)?favicon.png">/,
    '<link rel="icon" href="/favicon.png">');
  html = change(html, "</head>", style + "</head>");
  html = change(html, "Compare LLM request prices and the cost of failures by workflow.",
    "A cheaper model saves money only if request savings outweigh extra failure costs. Compare costs by workflow.");
  html = change(html, base.match(/<h1 id="headline">.*?<\/h1>/)[0],
    '<h2 id="headline">Synthetic support. <span>20 task scores changed.</span></h2>');
  html = change(html, '#overview>:not(.comparison)', '#overview>:not(.comparison):not(.journal-home):not(.cov)');
  // Direct entries into the other tools do not need the story art until Compare opens.
  const spread = key === "overview" ? journal : journal.replaceAll("<img ", '<img loading="lazy" ').replace(' fetchpriority="high"', "");
  html = change(html, '  <div class="comparison">', spread + '\n  <div class="comparison">');
  html = change(html, "script-src 'sha256-", "script-src 'sha256-" + hash(program) + "' 'sha256-");
  html = change(html, "</body>", "<script>" + program + "</script>\n</body>");
  html = change(html, base.match(/<p id="intro">.*?<\/p>/)[0],
    '<p id="intro">These fictional grades illustrate repeated trials. Choose a task to see all five attempts.</p>');
  html = change(html, '<section class="reading"', story + '\n<section class="reading"');
  const local = "<span>Local analysis \u00b7 No uploads</span>";
  html = change(html, local, local + `<span>${credit}</span>`);
  html = key === "overview" ? change(html, websiteTag[0], identity) :
    change(html, "</head>", identity + "\n</head>");
  html = change(html, '<section id="investigation"', proof(JSON.parse(publication.json)) + '\n  <section id="investigation"');
  const compareLink = '<li><a href="/guides/compare-llm-evals/"';
  html = change(html, compareLink,
    `<li><a href="${guide}" target="_blank" rel="noopener noreferrer">Compare two DeepEval runs with pytest</a></li>\n` + compareLink);
  pages.set(route.path, related(html));
}

const articles = {
  "ai-agent-regression-testing": `<h2>Can I look after each round?</h2>
<p>With ARCI’s anytime-valid check you can inspect each completed paired round and stop at the first verdict. Fix the tasks, margin and error limits before collecting results and keep the same test running. Repeatedly restarting after an inconclusive result spends the error budget again.</p>
<p>When two versions usually agree, only a few tasks may distinguish them. See <a href="${research}">how that affects decisions near the margin</a> in a separate simulation study.</p>`,
  "llm-switching-costs": `<h2>What if the pass rate stays flat?</h2>
<p>Price the failures by workflow. If the old model misses one low-cost request and the replacement misses a refund worth $100 instead, an unchanged success count can still hide a loss. In the <a href="/#memo">synthetic support example</a>, account recovery fails every time despite equal totals.</p>`,
  "compare-llm-evals": `${planningExample}
<h2>Can I reproduce this with public data?</h2>
<p>In two OpenHands runs, 37 more issues were resolved overall. On shared submissions the net change was zero. <a href="${study}">Inspect the two groups</a> or download <a href="${study}coverage.csv" download>all 500 rows (CSV)</a>.</p>`,
  "terminal-bench": `<h2 id="data">Reproduce the comparison</h2>
<p>Open the ${inputs}. Join the union of submitted and incomplete issue IDs. Classify each issue by membership in submitted_ids and resolved_ids. Count an empty patch as submitted and unresolved. Never treat an absent submission as a failed attempt.</p>
<p><a href="coverage.csv" download>Download all 500 rows (CSV)</a>. This descriptive table includes unsubmitted rows. It is not a graded input for a release decision.</p>`
};
for (const [name, section] of Object.entries(articles)) {
  const route = name === "terminal-bench" ? study : "/guides/" + name + "/";
  let html = pinned((route === study ? archive : route).slice(1) + "index.html", read("templates/" + name + ".html"));
  if (name === "compare-llm-evals") {
    pages.set(guide, related(deepEvalGuide(html, origin, read("deepeval.html"))));
    for (const [arm, xml] of Object.entries(reports)) files.set(guide + arm + ".xml", xml);
    const preview = bytes("deepeval.png");
    assert.deepEqual([preview.readUInt32BE(16), preview.readUInt32BE(20)], [1200, 630]);
    files.set(guide + "deepeval.png", preview);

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
    const table = attempts(tasks, "Three rounds per task, in order", 3, "Baseline", "Candidate");
    html = pairedGuide(change(html, "</head>", style + "</head>"), table);
  }
  if (route === study) {
    // Retain the pinned historical shell, with a fresh descriptive article.
    const title = "How task coverage changes an agent score | ARCI";
    const description = "Compare OpenHands on SWE-bench Verified. Across 452 shared submissions, 18 issues improved and 18 declined. The other 48 explain the net change.";
    html = html.replaceAll(html.match(/<title>(.*?)<\/title>/)[1], title)
      .replaceAll(html.match(/<meta name="description" content="([^"]+)"/)[1], description)
      .replace(/<h1>[\s\S]*?<\/article>/, `<h1>Why did the score go up?</h1>
<p class="lede">In two OpenHands runs on SWE-bench Verified, the number of issues resolved rose from 371 to 408 out of 500. The first question is which issues had a submission in each run.</p>
<h2>452 issues had both submissions</h2>
<p>353 were resolved both times and 63 remained unresolved. Another 18 were newly resolved and 18 went the other way. Each run resolved 371 in this group. Matching totals conceal different outcomes.</p>
<h2>48 had no April submission</h2>
<p>The June run resolved 37 of these and left 11 unresolved. Missing server image errors appear in the April records. We cannot reconstruct a missing attempt or isolate an effect of the SDK. Both runs used Claude Opus 4.7 on different dates.</p>
<h2>How to check your own results</h2><p>Join on stable task IDs. Report missing grades separately. Inspect both directions of change before choosing a tolerance and running fresh tests. This example supplies no release verdict.</p>
<a class="cta" href="/">Explore the task groups →</a></article>`);
  }
  pages.set(route, related(change(html, '<a class="cta"', section + '\n<a class="cta"')));
}
let calc = pinned("plan/calculator/index.html", read("templates/calculator.html"));
calc = change(calc, "Estimate how often a test will detect a drop at each round limit.",
  "Each round runs every task on both versions. Estimate how often the test detects a drop at different round limits.");
calc = change(calc, '</div>\n<ul class="foot-links"', `<p>${credit}</p>\n</div>\n<ul class="foot-links"`);
pages.set("/plan/calculator/", change(calc, '<ul class="foot-links" aria-label="Project links">',
  '<ul class="foot-links" aria-label="Project links">\n<li><a href="/guides/ai-agent-regression-testing/">CI guide</a></li>\n' + link));

const data = selection(root);
assert.deepEqual(data, evidence(), "Reviewed aggregate differs from research inputs");
files.set(research + "selection-v1.json", JSON.stringify(data) + "\n");
let explorer = render(data).replaceAll("../../index.html", "/").replaceAll("../../switch/index.html", "/switch/")
  .replaceAll("../../plan/index.html", "/plan/");
explorer = change(explorer, "Private research preview", "Simulation study");
explorer = change(explorer, "Low-disagreement benchmarks · ARCI research preview", "ARCI vs agentstats K10 on low-disagreement AI agent evals");
explorer = change(explorer, '<meta name="robots" content="noindex,nofollow,noarchive">',
  `<link rel="canonical" href="${origin}${research}">`);
explorer = change(explorer, "When agents rarely disagree", "When AI agents rarely disagree");
pages.set(research, explorer);
pages.set(lab, researchPage());
pages.set(audit, auditPage(publication.data));
files.set(audit + "paper.pdf", publication.paper);
files.set(audit + "methods.md", publication.methods);
files.set(audit + "upstream.json", publication.upstream);
files.set(audit + "results.json", publication.json);
files.set(audit + "pairs.csv", publication.csv);
const auditCard = bytes("audit.png");
assert.deepEqual([auditCard.readUInt32BE(16),auditCard.readUInt32BE(20)],[1200,630]);
files.set(audit + "audit.png", auditCard);
files.set(lab + "plugin-rounds.csv", csv);
const reportCard = bytes("research.png");
assert.deepEqual([reportCard.readUInt32BE(16), reportCard.readUInt32BE(20)], [1200, 630]);
files.set(lab + "research.png", reportCard);
const animation = bytes("plugin-run.gif");
assert.equal(animation.toString("ascii",0,6), "GIF89a");
assert.deepEqual([animation.readUInt16LE(6),animation.readUInt16LE(8)], [960,540]);
assert(animation.at(-1) === 0x3b && animation.length < 1500000);
files.set(lab + "plugin-run.gif", animation);

const card = bytes("../social-card.png");
assert.deepEqual([card.readUInt32BE(16), card.readUInt32BE(20)], [1200, 630]);
files.set("/social-card.png", card);
const journalCard = bytes("art/journal.png");
assert.deepEqual([journalCard.readUInt32BE(16),journalCard.readUInt32BE(20)],[1200,630]);
files.set("/art/journal.png", journalCard);
const diagnostic = bytes("selection.png");
assert.deepEqual([diagnostic.readUInt32BE(16), diagnostic.readUInt32BE(20)], [1200, 630]);
files.set(research + "selection.png", diagnostic);
files.set("/plan/calculator/social-card.png", pinned("plan/calculator/social-card.png", bytes("templates/social-card.png")));
files.set("/favicon.png", pinned("favicon.png", bytes("templates/favicon.png")));
const missing = pinned("404", read("templates/404.html"));
files.set("/404.html", stylePage(coverageLink(missing).replace("</nav>", '<a href="/research/">Research</a></nav>')
  .replace("</footer>", " · " + credit + " · " + contact + "</footer>")));
for (const name of ["LICENSE", "NOTICE"]) files.set("/" + name, pinned(name, read("../../" + name)));
files.set("/_redirects", "/compare / 301\n/compare/ / 301\n" + archive + " " + study + " 301\n" + archive.slice(0,-1) + " " + study + " 301\n");
files.set("/_headers", "/*\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: no-referrer\n" +
  "  X-Frame-Options: DENY\n  Permissions-Policy: camera=(), microphone=(), geolocation=()\n");
files.set("/robots.txt", pinned("robots.txt", "User-agent: *\nAllow: /\n\nSitemap: " + origin + "/sitemap.xml\n"));
const urls = [...pages.keys()].map(path => "  <url><loc>" + origin + path + "</loc></url>");
files.set("/sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
  urls.join("\n") + "\n</urlset>\n");

// Keep the current install examples synchronized without rewriting historical replay pins.
const version = read("../../pyproject.toml").match(/^version = "(\d+\.\d+\.\d+)"$/m)[1];
const install = "pip install agent-reliability-ci==" + version;
const ciGuide = "/guides/ai-agent-regression-testing/";
// Cloudflare can mistake the Action pin for an email address and inject a
// decoder blocked by the page's CSP. Keep the copied YAML identical.
const action = "uses: ajaysurya1221/agent-reliability-ci";
pages.set(ciGuide, change(pages.get(ciGuide), action + "@v" + version, action + "<span>@</span>v" + version));
for (const route of ["/", "/switch/", "/plan/", lab, audit, guide, ciGuide]) {
  assert(pages.get(route).includes(install), "Stale install pin on " + route);
}
assert(calc.includes('id="installCmd">pip install <span class="nw">agent-reliability-ci</span>==' + version + '</code>'));
assert(pages.get(lab).includes("https://pypi.org/project/agent-reliability-ci/" + version + "/"));
assert(pages.get(audit).includes(github + "/tree/main/compare/fixture/support"));

const titles = new Set(), descriptions = new Set();
for (const [path, originalPage] of pages) {
  const url = origin + path;
  const title = originalPage.match(/<title>([^<]+)<\/title>/)[1];
  const description = originalPage.match(/<meta name="description" content="([^"]+)"/)[1];
  const article = path === study || path.startsWith("/guides/") || path === research || path === lab || path === audit;
  const name = originalPage.match(/<h1[^>]*>(.*?)<\/h1>/)?.[1].replace(/<[^>]*>/g, "");
  const canonical = [...originalPage.matchAll(/<link rel="canonical" href="([^"]+)">/g)];
  assert.deepEqual(canonical.map(m => m[1]), [url]);
  // A different brand separator alone does not distinguish two search results.
  const titleWords = title.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();
  assert(titleWords && !titles.has(titleWords) && !descriptions.has(description), "Duplicate search preview on " + path);
  titles.add(titleWords);
  descriptions.add(description);
  const page = {
    "@context":"https://schema.org", "@type":article ? "Article" : "WebPage", url,
    name:title, description, isPartOf:{"@type":"WebSite", name:"ARCI", url:origin + "/", maintainer}
  };
  if (article) {
    assert(name);
    page.headline = name;
    page.image = path === research ? url + "selection.png" :
      originalPage.match(/<meta property="og:image" content="([^"]+)"/)[1];
  }
  if (path === audit) {
    page.isPartOf.maintainer = paperMaintainer;
    Object.assign(page, {
      "@type":"ScholarlyArticle", name:paperTitle, alternativeHeadline:subtitle,
      maintainer:paperMaintainer,
      image:url+"audit.png", creativeWorkStatus:"Working paper",
      encoding:{"@type":"MediaObject",encodingFormat:"application/pdf",contentUrl:url+"paper.pdf"},
      isBasedOn:"https://huggingface.co/datasets/harborframework/terminal-bench-2-leaderboard/tree/"+publication.data.source.revision
    });
  }
  let extra = '<meta name="robots" content="max-image-preview:large">\n';
  if (path === research) extra += `<meta property="og:title" content="${title}">
<meta property="og:description" content="${description}">
<meta property="og:url" content="${url}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="ARCI">
<meta property="og:image" content="${url}selection.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
`;
  if (!originalPage.includes('property="og:image:alt"')) {
    extra += tools.includes(path) ?
      '<meta property="og:image:alt" content="OpenHands resolved 37 more issues. The 452 issues with two submissions had 18 gains and 18 losses.">\n' :
      path === research ?
      '<meta property="og:image:alt" content="Bellman led raw K10 by 0.99 points across the synthetic panel and trailed by 2.20 points at 0.75× the margin.">\n' :
      '<meta property="og:image:alt" content="ARCI compares 500 issues, including 48 without an earlier submission.">\n';
  }
  // In-tab navigation between tools keeps private imports. Static WebPage
  // markup there would go stale. Keep their existing WebSite identity instead.
  if (article || path === "/plan/calculator/") extra += '<script type="application/ld+json">' + JSON.stringify(page).replaceAll("<","\\u003c") + "</script>\n";
  let html = change(originalPage, "</head>", extra + "</head>");
  if (path !== lab) {
    const current = path === audit || path === research ? ' aria-current="location"' : "";
    html = change(html, "</nav>", `<a href="${lab}"${current}>Research</a></nav>`);
  }
  const byline = path === audit ? "Maintained by "+paperMaintainer.name : credit;
  if (article) html = change(html, "</footer>", ` \u00b7 ${byline}</footer>`);
  assert(html.includes(byline));
  if (!tools.includes(path)) html = change(html, "</footer>", " · " + contact + "</footer>");
  else html = change(html, "</footer>", ' · <a href="https://www.linkedin.com/in/ajay-surya-senthilrajan/" target="_blank" rel="noopener noreferrer">LinkedIn</a></footer>');
  html = stylePage(themeFixes(html, path));
  if (tools.includes(path)) {
    html = change(html, "</head>", "<style>" + faces + read("press.css") + "</style>\n</head>");
  }
  checkPage(html);
  assert(!/noindex|nofollow|Private research preview|CLAIMS-REVIEW/i.test(html.split("</head>")[0]));
  assert(html.includes('property="og:url" content="' + url + '"'));
  assert(html.includes('name="twitter:card" content="summary_large_image"'));
  const image = new URL(html.match(/<meta property="og:image" content="([^"]+)"/)[1]);
  assert(image.origin === origin && files.has(image.pathname));
  for (const [,json] of html.matchAll(/<script type="application\/ld\+json">(.*?)<\/script>/g)) JSON.parse(json);
  if (path === "/") assert(html.includes('name="google-site-verification"'));
  files.set(path + "index.html", html);
}
assert.equal(pages.size, 12);
for (const [file, contents] of files) {
  if (!file.endsWith(".html")) continue;
  assert.doesNotMatch(contents, /docs\.google\.com\/forms|forms\.gle|first ten qualifying|free (?:written |model migration )?review|request a review/i, file);
  const markup = contents.replace(/<script\b[\s\S]*?<\/script>/g, "");
  assert.doesNotMatch(markup, /<input\b[^>]*\btype=["']?(?:email|password)|\bsign[ -]?up\b/i, file);
  for (const [,href] of markup.matchAll(/<(?:a|link)\s[^>]*?\bhref="([^"]+)"/g)) {
    const target = new URL(href, origin + file.replace(/index\.html$/, ""));
    if (target.origin === origin) assert(files.has(target.pathname) || pages.has(target.pathname),
      "Missing local destination " + file + " → " + target.pathname);
  }
}
const out = prepare(process.argv[2]);
for (const [path, data] of files) {
  assert.match(path, /^\/[a-zA-Z0-9_/-]+(?:\.[a-z]+)?$/);
  const file = join(out, path);
  mkdirSync(dirname(file), {recursive:true});
  writeFileSync(file, data, {flag:"wx"});
}
console.log("Verified and staged", pages.size, "indexable routes and", files.size, "files including hosting rules.");
