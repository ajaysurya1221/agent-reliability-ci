// Exercise the exact public HTML on loopback. Never import code from the staged site.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {once} from "node:events";
import {readdirSync, readFileSync} from "node:fs";
import {createServer} from "node:http";
import {extname, join, relative, sep} from "node:path";
import {pathToFileURL} from "node:url";
import {checkPublication} from "./audit-checks.mjs";
import {checkCalculator, checkPlainCalculator, route as calculator} from "./calculator-checks.mjs";
import {launchChrome} from "./driver.mjs";
import {drawnView, views} from "./first-view.mjs";
import {checkHome, checkOldAddresses, checkPaper, checkStatic} from "./home-checks.mjs";
import {checkRealTest} from "./real-test-checks.mjs";
import {checkLiveHome, checkLiveTest} from "./live-test-checks.mjs";
import {route as liveTest} from "./live-test/page.mjs";
import {route as realTest} from "./real-test/page.mjs";
import {checkSetup} from "./setup-checks.mjs";
import {route as setup} from "./setup/page.mjs";
import {route as trust} from "./trust/page.mjs";
import {checkTrust} from "./trust-checks.mjs";
import {checkLayout} from "./layout-checks.mjs";
import {checkOrder, route as launchOrder} from "./launch-order/checks.mjs";
import {checkDraws, route as caseDraw} from "./case-draw/checks.mjs";
import {promptfooFixture} from "../onboarding.mjs";
import {plannerCommand, planningRows} from "./paired-guide.mjs";
import {checkAnswer, openFiles, vector} from "../tests/answer-checks.mjs";

assert.equal(process.argv.length, 3, "Usage: node compare/public-site/browser-checks.mjs <staged-site>");
const root = process.argv[2];
const inventory = JSON.parse(readFileSync(new URL("../preview-v4/baseline-v1.json", import.meta.url)));
const tool = "/compare/";
const lab = "/research/";
const audit = lab + "agent-evaluation-audit/";
const evidence = "/evidence/low-disagreement/";
const deepEval = "/guides/compare-deepeval-results/";
const study = "/case-studies/evaluation-coverage/";
const paired = "/guides/compare-llm-evals/";
const missing = lab + "missing-grades/";
const security = "/security/";
const flaky = "/guides/flaky-llm-evals/", newModel = "/guides/test-a-new-llm/", skillGuide = "/guides/test-claude-code-skill/";
const routes = Object.keys(inventory).filter(name => name.endsWith("index.html"))
  .map(name => name.replace("case-studies/terminal-bench/", "case-studies/evaluation-coverage/"))
  .map(name => "/" + name.replace(/index\.html$/, "")).concat(tool, evidence, lab, audit, deepEval, missing, launchOrder, caseDraw, liveTest, security, setup, realTest, trust, flaky, newModel, skillGuide);
const html = new Map(routes.map(route => [route, readFileSync(join(root, route, "index.html"))]));
html.set(audit + "index.html", html.get(audit)); // the audit's offline download link
html.set("/404.html", readFileSync(join(root, "404.html")));
// Only serve reviewed route HTML and packaged assets. Never turn a request path
// into a filesystem read, or follow symlinks out of the staged directory.
const mediaTypes = new Map([
  [".png","image/png"], [".svg","image/svg+xml"], [".webp","image/webp"],
  [".avif","image/avif"], [".gif","image/gif"], [".jpg","image/jpeg"], [".jpeg","image/jpeg"],
  [".woff2","font/woff2"], [".woff","font/woff"], [".ttf","font/ttf"], [".otf","font/otf"]
]);
const license = "/art/RedHatFont-LICENSE.txt";
const assets = new Map();
for (const file of readdirSync(root, {recursive:true, withFileTypes:true})) {
  const type = mediaTypes.get(extname(file.name).toLowerCase());
  if (!type || !file.isFile()) continue;
  const path = join(file.parentPath, file.name);
  const url = "/" + relative(root,path).split(sep).map(encodeURIComponent).join("/");
  assets.set(url, {type, bytes:readFileSync(path)});
}
for (const [type, paths] of [
  ["text/plain; charset=utf-8", ["/LICENSE","/NOTICE",license,"/robots.txt","/.well-known/security.txt",study+"recount.py",study+"citation.bib",missing+"citation.bib"]],
  ["application/xml", ["/sitemap.xml",deepEval+"baseline.xml",deepEval+"candidate.xml"]],
  ["application/x-ndjson", [paired+"old.jsonl",paired+"new.jsonl",tool+"old.jsonl",tool+"new.jsonl"]],
  ["text/csv", ["/case-studies/evaluation-coverage/coverage.csv","/case-studies/terminal-bench/task-scores.csv",lab+"plugin-rounds.csv",audit+"pairs.csv",missing+"pairs.csv"]],
  ["application/json", [study+"manifest.json",evidence+"selection-v1.json",audit+"results.json",audit+"upstream.json",launchOrder+"draws.json",caseDraw+"draws.json"]],
  ["application/pdf", [audit+"paper.pdf"]],
  ["text/markdown", [audit+"methods.md"]]
]) {
  for (const url of paths) assets.set(url,{type,bytes:readFileSync(join(root,url))});
}
assert.equal(routes.length, 24);
assert(html.get("/").length < 245_000, "The home page is too heavy");
assert.match(assets.get(license).bytes.toString(),/SIL OPEN FONT LICENSE/i);
// Do this outside the browser: outbound connections (even fetch('/robots.txt'))
// are intentionally blocked by the document's CSP.
const site = "https://arcievals.com";
const sources = JSON.parse(assets.get(study+"manifest.json").bytes);
assert.equal(sources.url, site+study);
assert.deepEqual(Object.keys(sources.files).sort(), ["citation.bib","coverage.csv","recount.py"]);
for (const [name,sha] of Object.entries(sources.files)) {
  assert.equal(createHash("sha256").update(assets.get(study+name).bytes).digest("hex"),sha);
}
assert.equal(assets.get(study+"recount.py").bytes.toString(),
  readFileSync(new URL("../fixture/recount.py",import.meta.url),"utf8").replaceAll("\r\n","\n"));
// These pages have one script, for their Copy buttons. The policy of the page names exactly this one.
const copyScript = readFileSync(new URL("copy.js", import.meta.url), "utf8").replaceAll("\r\n", "\n");
for (const path of [study, paired, deepEval, missing, "/guides/ai-agent-regression-testing/", "/security/"]) {
  const page = html.get(path).toString("utf8");
  const scripts = [...page.matchAll(/<script(?! type="application\/ld\+json">)[^>]*>([\s\S]*?)<\/script>/g)].map(([, text]) => text);
  assert.deepEqual(scripts, [copyScript], path);
  assert.deepEqual(page.match(/script-src [^;]*;/g), ["script-src 'sha256-" + createHash("sha256").update(copyScript).digest("base64") + "';"], path);
}
assert.doesNotMatch(html.get("/guides/llm-switching-costs/").toString(), /<script(?! type="application\/ld\+json")/);
// The security page says that a visit sends nothing to other sites. Without these two, the host asks browsers for reports.
const everywhere = readFileSync(join(root, "_headers"), "utf8").split(/\n(?=\/)/)[0];
assert(everywhere.startsWith("/*\n"));
for (const line of ['NEL: {"report_to":"cf-nel","max_age":0}', 'Report-To: {"group":"cf-nel","max_age":0,"endpoints":[]}'])
  assert(everywhere.split("\n  ").includes(line), "Missing header: " + line);
assert.deepEqual(readFileSync(join(root,"robots.txt"),"utf8").trim().split(/\r?\n/).filter(Boolean),
  ["User-agent: *", "Allow: /", "Sitemap: " + site + "/sitemap.xml"]);
const listed = [...readFileSync(join(root, "sitemap.xml"), "utf8").matchAll(/<loc>([^<]+)<\/loc>/g)];
assert.deepEqual(listed.map(match => match[1]).sort(), routes.map(route => site+route).sort());
// The sitemap, the structured data and the page itself give the same day.
const dates = JSON.parse(readFileSync(new URL("dates.json", import.meta.url), "utf8"));
const latest = new Date(Date.now() + 14 * 36e5).toISOString().slice(0, 10); // it is already tomorrow somewhere
const dated = [...readFileSync(join(root, "sitemap.xml"), "utf8").matchAll(/<url><loc>([^<]+)<\/loc><lastmod>(\d{4}-\d\d-\d\d)<\/lastmod><\/url>/g)];
assert.deepEqual(dated.map(([, url]) => url.slice(site.length)).sort(), Object.keys(dates).sort());
for (const [, url, day] of dated) {
  const path = url.slice(site.length), text = html.get(path).toString("utf8"), {first, changed} = dates[path];
  assert(text.match(/<meta name="description" content="([^"]*)"/)[1].length <= 160, "A search engine cuts the description of " + path);
  assert(day === changed && day <= latest && day >= "2026-12-18", path + " " + day);
  const page = [...text.matchAll(/<script type="application\/ld\+json">(.*?)<\/script>/g)].map(([, json]) => JSON.parse(json)).find(one => one.dateModified);
  assert.equal(!page, ["/", tool, "/switch/", "/plan/"].includes(path), path);
  if (page) assert.deepEqual([page.dateModified, page.datePublished], [changed, first], path);
  const seen = [...text.matchAll(/<time datetime="([^"]+)">([^<]+)<\/time>/g)].map(([, day, words]) => {
    assert.equal(words.replaceAll("&nbsp;", " "), new Date(day).toLocaleDateString("en-GB", {day:"numeric", month:"long", year:"numeric", timeZone:"UTC"}), path);
    return day;
  });
  assert.equal(seen.length, text.split("<time").length - 1, path);
  if (path.startsWith("/guides/")) assert.deepEqual(seen, [changed], path);
  if ([evidence, audit, missing, launchOrder, caseDraw, study].includes(path)) assert.deepEqual(seen, [first], path);
}
// Keep the two downloads byte-for-byte reproducible. The excerpt in the
// guide deliberately shortens names and selects just two of the four tasks.
const sample = promptfooFixture();
for (const [name, text] of [["old.jsonl",sample.old],["new.jsonl",sample.next]]) {
  assert.equal(assets.get(paired + name).bytes.toString(), text);
}
// The public example must be usable without running scripts, a judge or DeepEval.
const example = html.get(deepEval).toString("utf8").replace(/<\/?span[^>]*>/g, ""); // the marks that keep a line of a command together
for (const arm of ["baseline","candidate"]) {
  const fixture = new URL("../../tests/unit/integrations/real/deepeval/e2e-r1-" + arm + ".xml",import.meta.url);
  assert.equal(assets.get(deepEval + arm + ".xml").bytes.toString(),readFileSync(fixture,"utf8").replaceAll("\r\n","\n"));
  assert(example.includes('href="' + arm + '.xml" download'));
}
for (const path of ["/",paired,"/guides/ai-agent-regression-testing/"]) {
  assert(html.get(path).includes('href="' + deepEval + '"'), "Missing guide link on " + path);
}
assert(example.includes("arci verdict-rule --tasks baseline.xml --out rule.yaml"));
assert(example.includes("arci verdict rule.yaml --baseline baseline.xml \\\n  --candidate candidate.xml --json decision.json"));
assert(example.includes("Descriptive verdict: the rule file declares it was written after outcomes existed. " +
  "The error bound is not claimed.\nVERDICT: BLOCK (exit 1)"));
assert(example.includes("Use the CLI for raw XML.") && example.includes("Decision JSON"));
assert(html.get("/").includes("<title>AI agent regression testing | ARCI</title>"));
const results = checkPublication(join(root,audit));
const article = html.get(audit).toString("utf8").split("<script>")[0];
assert(article.includes("180 pairs less than two points apart") && article.includes("Pairs share submissions."));
assert.equal([...article.matchAll(/data-task="/g)].length,89,"Missing initial no-JavaScript task scores");
assert(article.includes("25 / 72") && article.includes("1,277 / 2,556"),"Missing no-JavaScript replay counts");
assert.equal(readFileSync(join(root,audit,"pairs.csv"),"utf8").trimEnd().split("\n").length,2557);
assert(article.includes("27,197 selected attempts") && article.includes('href="upstream.json"'));
assert.equal(JSON.parse(readFileSync(join(root,audit,"upstream.json"))).grade_and_timeout_matches,32803);
assert(readFileSync(join(root,audit,"paper.pdf")).subarray(0,5).equals(Buffer.from("%PDF-")));

// On a phone the links of the header wait behind "Menu".
async function openMenu(page) {
  if (await page.evaluate(() => document.querySelector(".more").checkVisibility())) await page.click(".more");
}
// Goes to another view of the tool. On a phone the links wait behind "Menu", and the list closes after a tap on one.
async function choose(page, view) {
  const shown = () => page.evaluate(view => document.querySelector(`nav [data-view="${view}"]`).checkVisibility(), view), before = await shown();
  if (!before) await page.click(".more");
  await page.click(`nav [data-view="${view}"]`);
  assert.equal(await shown(), before, "The menu stayed open");
}

async function checkPairedGuide(page) {
  const before = page.network.length;
  assert(await page.evaluate(() => document.querySelector("article").innerText.includes("ignored both prompts")),
    "Keep the scripted control visible even when the task table is closed");
  assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll(".downloads a[download]")]
    .filter(a => a.offsetHeight).map(a => a.getAttribute("href"))), ["old.jsonl","new.jsonl"]);
  for (const id of ["paired-attempts", "excerpt", "small-sample"]) {
    // The tool links to the excerpt, so its lines show at once.
    const shown = id === "excerpt";
    assert(await page.evaluate((id, shown) => {
      const d = document.getElementById(id);
      d.querySelector("summary").focus();
      return d.open === shown && document.activeElement === d.querySelector("summary");
    }, id, shown));
    if (!shown) await page.key("Enter");
    assert(await page.evaluate(id => {
      const d = document.getElementById(id);
      return d.open && d.lastElementChild.offsetHeight > 0 &&
        document.documentElement.scrollWidth <= innerWidth;
    },id), "Expand " + id);
    if (id === "paired-attempts") {
      assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll("#paired-attempts tbody tr")]
        .map(row => [row.cells[0].textContent, ...[...row.querySelectorAll("td")].map(cell =>
          [cell.querySelector("b").textContent,cell.querySelector("[role=img]").getAttribute("aria-label")])])),
      [["test",["2/3","pass, fail, pass"],["2/3","pass, fail, pass"]],
       ["word-alpha",["2/3","fail, pass, pass"],["2/3","pass, fail, pass"]],
       ["word-beta",["3/3","pass, pass, pass"],["2/3","fail, pass, pass"]],
       ["word-delta",["1/3","pass, fail, fail"],["2/3","pass, pass, fail"]]]);
      assert(await page.evaluate(() => [...document.querySelectorAll("#paired-attempts td")].every(cell =>
        cell.querySelectorAll("i").length === 3 && cell.scrollWidth <= cell.clientWidth + 1)));
    }
    if (id === "excerpt") {
      assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll("#excerpt pre")]
        .map(pre => [pre.closest(".code").previousElementSibling.textContent,pre.innerText.trim().split("\n").length])),
      [["Old version · excerpt-old.jsonl",6],["New version · excerpt-new.jsonl",6]]);
    }
    await page.key("Space");
    assert(await page.evaluate(id => !document.getElementById(id).open,id));
  }
  assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll("#agreement tbody tr")]
    .map(row => [...row.cells].map(cell => cell.textContent))), planningRows);
  assert(await page.evaluate(() => {
    const frame = document.querySelector("#agreement").parentElement;
    return frame.scrollWidth <= frame.clientWidth + 1;
  }), "All planning columns should fit on a narrow screen");
  assert.equal(await page.evaluate(() => document.querySelector("#plan-example").textContent),plannerCommand);
  assert.equal(page.network.length, before, "Opening the examples must stay local");
}

async function checkAudit(page) {
  const set = (id,value) => page.evaluate((id,value) => {
    const field = document.getElementById(id);
    field.value = value;
    field.dispatchEvent(new Event(id==="budget" ? "input" : "change",{bubbles:true}));
  },id,value);
  const count = () => page.evaluate(() => document.querySelectorAll("[data-task]").length);
  const replay = () => page.evaluate(() => [...document.querySelectorAll("#replay .counts")].map(group =>
    [...group.querySelectorAll("div span:first-of-type")].map(x => Number(x.textContent.split(" / ")[0].replaceAll(",","")))));
  const counts = d => [d.PASS,d.BLOCK,d.INCONCLUSIVE,d.ERROR];
  assert(await page.evaluate(() => {
    const info = JSON.parse(document.querySelector('script[type="application/ld+json"]').textContent);
    return info["@type"]==="ScholarlyArticle" && info.encoding.contentUrl===document.querySelector('meta[name="citation_pdf_url"]').content &&
      document.querySelectorAll(".distribution rect").length===72 &&
      document.querySelectorAll("#first option").length===72 &&
      document.querySelector("#comparison").textContent.includes("15 of 89") &&
      document.querySelector("#first").value === "s53" && document.querySelector("#second").value === "s24" &&
      !document.querySelector("#submission") &&
      document.querySelector("#signals").textContent.includes("6 / 72");
  }));
  assert.deepEqual(await replay(),[counts(results.pairs.replays["10pt"].default_tolerance),
    counts(results.aa.sequential["10pt"].default_tolerance)]);
  const band = (index,label) => page.evaluate((index,label) => {
    const slider = document.getElementById("scoreBand");
    const selected = document.querySelectorAll(".distribution [data-band].current");
    return +slider.value === index && slider.getAttribute("aria-valuetext") === label &&
      document.getElementById("bandReadout").textContent === label &&
      selected.length === 1 && +selected[0].dataset.band === index;
  },index,label);
  const peak = "80% to under 85% · 13 submissions";
  assert(await band(16,peak));
  await page.evaluate(() => document.getElementById("scoreBand").focus());
  await page.key("Home");
  assert(await band(0,"0% to under 5% · 0 submissions"));
  await page.key("End");
  assert(await band(19,"95% to 100% · 0 submissions"));
  await page.click('.distribution [data-band="16"] rect');
  assert(await band(16,peak), "Clicking the histogram should update the slider and readout");
  assert.equal(await count(),15, "The tasks that changed come first");
  await set("taskFilter","all");
  assert.equal(await count(),89);
  await set("taskFilter","changed");
  assert.equal(await count(),15);
  await page.evaluate(() => document.querySelector("[data-task]").focus());
  await page.key("ArrowRight");
  assert(await page.evaluate(() => document.activeElement===document.querySelectorAll("[data-task]")[1] &&
    document.activeElement.getAttribute("aria-pressed")==="true" &&
    document.activeElement.getAttribute("aria-label").replace(/^\S+ \S+ · /, "")===document.querySelector("#taskReadout").textContent));
  // The reader sees the details without scrolling. The focus and the selection have different signs.
  assert.deepEqual(await page.evaluate(() => {
    const [other, tile] = document.querySelectorAll("[data-task]"), look = e => getComputedStyle(e);
    const line = document.getElementById("taskReadout").getBoundingClientRect(), ring = look(tile).outlineStyle;
    const shapes = [look(tile).borderRadius !== look(other).borderRadius, look(tile.firstElementChild).borderRadius !== look(other.firstElementChild).borderRadius];
    tile.blur();
    const after = look(tile).outlineStyle, kept = look(tile).borderRadius !== look(other).borderRadius;
    tile.focus();
    return [line.top >= tile.getBoundingClientRect().bottom, line.bottom <= innerHeight + 1, ring, after, ...shapes, kept];
  }), [true, true, "solid", "none", true, true, true]);
  await set("taskFilter","errors");
  assert.equal(await count(),0);
  // Also exercise the historical paper pair without making it the opening view.
  await set("first","s17");
  await set("second","s19");
  await set("taskFilter","changed");
  assert.equal(await count(),24);
  await set("gapFilter","under");
  assert.equal(await page.evaluate(() => document.querySelector("#pairStatus").textContent),"1 of 180");
  await set("first","s35");
  await set("second","s08");
  assert(await page.evaluate(() => document.querySelector("#comparison").textContent.includes("0.0006")));
  await set("gapFilter","adjacent");
  assert.equal(await page.evaluate(() => document.querySelector("#pairStatus").textContent),"1 of 71");
  await set("gapFilter","ties");
  await page.click("#nextPair");
  assert.equal(await page.evaluate(() => document.querySelector("#pairStatus").textContent),"2 of 17");
  await set("second","s01");
  assert(await page.evaluate(() => document.querySelector("#gapFilter").value==="all" &&
    [...document.querySelectorAll("#first,#second")].some(el => el.value==="s01")));
  await page.click("#resetPair");
  const timing = () => page.evaluate(() => [...document.querySelectorAll("#signals td")].map(c => c.textContent));
  for (const [adjustment,expected] of [
    ["nominal",["12 / 72","10 / 72","8 / 71","4 / 67"]],
    ["holm",["6 / 72","3 / 72","5 / 71","0 / 67"]],
    ["global_holm",["6 / 72","3 / 72","4 / 71","0 / 67"]]
  ]) {
    await set("adjustment",adjustment);
    assert.deepEqual(await timing(),expected);
  }
  assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll(".rounds tbody tr")].map(r =>
    [r.cells[1].textContent.trim(),r.cells[2].textContent])),results.structure.errors_by_round.map((n,j) =>
      [String(n),(100*results.structure.mean_graded_rates[j]).toFixed(1)+"%"]));
  await set("budget","1");
  assert.match(await page.evaluate(() => document.getElementById("replay").textContent),/Can’t tell yet\s+through round 1/);
  await set("budget","5");
  await set("direction","reverse");
  await set("split","interleaved");
  await set("margin","2");
  await set("tolerance","1");
  assert.deepEqual(await replay(),[counts(results.pairs.reverse_replays["2pt"].adversarial),
    counts(results.aa.interleaved["2pt"].adversarial)]);
  assert.equal(await page.evaluate(() => document.querySelectorAll("#replay .warning").length),2);
  await page.click("#methods details summary");
  assert(await page.evaluate(() => {
    const example = document.querySelector("#methods details");
    const command = example.querySelector("pre");
    const version = command.textContent.match(/agent-reliability-ci==([0-9.]+)/)?.[1];
    const names = ["baseline.jsonl","candidate.jsonl"];
    return example.open && command.offsetHeight > 0 && version &&
      command.textContent.includes("arci audit --baseline " + names[0] + " --candidate " + names[1]) &&
      names.every(name => [...example.querySelectorAll("a")].some(link =>
        link.href === "https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/main/compare/fixture/support/" + name));
  }), "Expected the released CLI command and matching input files");
  await page.click("#methods details summary");
}

function metadata(page) {
  return page.evaluate(() => ({
    title: document.title,
    canonical: document.querySelector('link[rel="canonical"]').href,
    description: document.querySelector('meta[name="description"]').content,
    openGraph: ["url","title","description"].map(name =>
      document.querySelector('meta[property="og:' + name + '"]').content)
  }));
}

// Links that leave the tool open in a new tab while private results are in memory.
const researchLink = 'header nav a[href="/research/"]';
async function checkLeaving(page, protect = false) {
  assert(await page.evaluate(protect => {
    const links = [...document.querySelectorAll("[data-leaves]")];
    return links.length > 15 && links.some(a => a.matches(".brand")) && links.every(a =>
      protect ? a.target === "_blank" && a.relList.contains("noopener") && a.relList.contains("noreferrer") && a.title.includes("new tab") :
        !a.target && !a.title);
  }, protect), protect ? "Protect results in the current tab" : "Links should use the current tab");
}

// The program's own words stand only where the page shows what the program prints, in code font.
async function plainWords(page, name) {
  assert.deepEqual(await page.evaluate(() => {
    const found = [], walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    while (walk.nextNode()) {
      const {data, parentElement} = walk.currentNode;
      if (/\b(PASS|BLOCK|INCONCLUSIVE|ERROR|OLD|NEW)\b|[Cc]annot tell(?! us)/.test(data) && !parentElement.closest("script, style, code, pre")) found.push(data.trim());
    }
    return found;
  }), [], "Program words in the text of " + name);
}

// A button that leads to another form takes the numbers or the choice along and opens the right place.
// On a slow line, buttons and fields are on the screen before the script. What someone does then is not lost.
async function checkEarly(page, origin) {
  const start = async (route, ready) => {
    await page.goto("about:blank");
    let more;
    held = new Promise(done => { more = done; });
    await page.evaluate(url => { location.href = url; }, origin + route);
    await page.waitFor(ready);
    return () => { held = null; more(); };
  };
  for (const [route, id, opened] of [["/", "go", () => document.getElementById("ans").textContent === "Ship it."],
    [realTest, "p1", () => document.getElementById("p1").getAttribute("aria-pressed") === "true" && run === 1],
    [tool, "importFiles", () => document.getElementById("importer").open]]) {
    const finish = await start(route, () => typeof arciReady === "function" && document.readyState === "loading" && !!document.querySelector("footer"));
    await page.evaluate((id, tool) => (tool ? document.querySelector('[data-action="import"]') : document.getElementById(id)).click(), id, route === tool);
    finish();
    await page.waitFor(opened);
  }
  const finish = await start("/plan/", () => document.readyState === "loading" && !!document.querySelector("footer"));
  await page.evaluate(() => { document.getElementById("quick-tasks").value = "50"; });
  finish();
  await page.waitFor(() => document.readyState === "complete" && document.getElementById("quick-go").getAttribute("href").startsWith("/setup/#own=50,"));
  assert.equal(await page.evaluate(() => document.getElementById("quick-tasks").value), "50");
}

async function checkHandOvers(page, origin) {
  await page.goto(origin + "/plan/");
  await page.evaluate(async () => {
    for (const [id, value] of Object.entries({tasks:2000, rate:90, limit:8, loss:18, rounds:30})) {
      const field = document.getElementById("quick-" + id);
      field.value = value;
      field.dispatchEvent(new Event("input", {bubbles:true}));
    }
    await new Promise(done => setTimeout(done, 1500));
  });
  assert.equal(await page.evaluate(() => document.getElementById("quick-games").textContent), "3,300"); // a test with many rounds is played less often
  await page.click("#quick-go");
  await page.waitFor(() => location.pathname === "/setup/" && document.getElementById("cost")?.textContent.includes("122,000 task runs"));
  assert.deepEqual(await page.evaluate(() => [location.hash, ...["tasks", "rate", "drop", "rounds"].map(id => document.getElementById(id).value)]), ["#own", "2000", "90", "8", "30"]);
  assert.match(await page.evaluate(() => document.getElementById("cmd").textContent), /--margin 2\/25 --max-rounds 30/);
  // A reload of the page keeps them.
  await page.goto("about:blank");
  await page.evaluate(() => history.back());
  await page.waitFor(() => document.getElementById("cost")?.textContent.includes("122,000 task runs"));
  await page.evaluate(() => { window.before = true; location.reload(); });
  await page.waitFor(() => !window.before && document.getElementById("cost")?.textContent.includes("122,000 task runs"));
  assert.deepEqual(await page.evaluate(() => ["tasks", "rate", "drop", "rounds"].map(id => document.getElementById(id).value)), ["2000", "90", "8", "30"]);
  // Back on the Plan page, the numbers are still there.
  await page.evaluate(() => history.back());
  await page.waitFor(() => location.pathname === "/plan/" && document.getElementById("quick-tasks")?.value === "2000");
  assert.deepEqual(await page.evaluate(() => [...["rate", "limit", "loss", "rounds"].map(id => document.getElementById("quick-" + id).value), document.getElementById("quick-go").getAttribute("href")]), ["90", "8", "18", "30", "/setup/#own=2000,90,8,30"]);
  await page.evaluate(() => document.getElementById("quick-go").click());
  await page.waitFor(() => location.pathname === "/setup/" && document.getElementById("cost")?.textContent.includes("122,000 task runs"));
  const inPlace = id => page.waitFor(id => { // the page may still be on its way there
    const {top} = document.getElementById(id).getBoundingClientRect();
    return top >= 0 && top < innerHeight / 3;
  }, {args:[id]});
  await inPlace("own");
  // The numbers typed last come back from any other page, not the ones from the last use of the button.
  await page.evaluate(() => history.back());
  await page.waitFor(() => location.pathname === "/plan/" && document.getElementById("quick-tasks")?.value === "2000");
  await page.evaluate(() => {
    for (const [id, value] of [["tasks", 50], ["rate", 80]]) {
      const field = document.getElementById("quick-" + id);
      field.value = value;
      field.dispatchEvent(new Event("input", {bubbles:true}));
    }
    document.querySelector('.foot a[href="/research/"]').click();
  });
  await page.waitFor(() => location.pathname === "/research/" && document.readyState === "complete");
  await page.evaluate(() => history.back());
  await page.waitFor(() => location.pathname === "/plan/" && document.getElementById("quick-tasks")?.value === "50");
  assert.deepEqual(await page.evaluate(() => ["rate", "limit", "loss", "rounds"].map(id => document.getElementById("quick-" + id).value)), ["80", "8", "18", "30"]);
  // "Back to top" shows the menu again.
  for (const path of ["/plan/", "/research/"]) {
    await page.goto(origin + path);
    await page.evaluate(() => { scrollTo({top:document.body.scrollHeight, behavior:"instant"}); document.querySelector(".foot .up").click(); });
    await page.waitFor(() => scrollY === 0);
  }
  await page.goto(origin + "/setup/");
  await page.evaluate(() => document.querySelector('a[href="/#not-a-developer"]').click()); // the link can stand on two lines
  await page.waitFor(() => location.pathname === "/" && document.readyState === "complete");
  await page.waitFor(() => { // the last part of the page cannot always reach the top of the window
    const {top, bottom} = document.getElementById("not-a-developer").getBoundingClientRect();
    return top >= 0 && (bottom <= innerHeight + 2 || top < innerHeight / 3); // on a phone it is taller than the window
  });
  for (const [path, button, title, words] of [["/compare/", "#invPlan", "#rk-title", /^Recheck 3 of 89 tasks$/], ["/switch/", "#planWorkflow", "#plan-workflow h2", /^Test one group from Switch$/]]) {
    await page.goto(origin + path);
    await page.click(button);
    await page.waitFor(() => location.pathname === "/plan/");
    await page.waitFor(title => { // the page glides there
      const {top} = document.querySelector(title).getBoundingClientRect();
      return top >= 0 && top < innerHeight / 2;
    }, {args:[title]});
    const shown = await page.evaluate(title => ({words:document.querySelector(title).textContent, focus:document.activeElement === document.querySelector(title)}), title);
    assert.match(shown.words, words);
    assert(shown.focus, path + " " + JSON.stringify(shown));
  }
}

// Switch and Plan show their finished example before any script runs. A file in the wrong half of the dialog is sent to the
// other one, and an empty search says whether another list has the task.
async function checkOpening(page, origin) {
  for (const [route, parts] of Object.entries(views)) {
    await page.goto(origin + route);
    for (const {inside} of Object.values(parts)) assert(html.get(route).includes(inside), route + " opens without its finished example");
    const wanted = Object.fromEntries(Object.entries(parts).map(([selector, {names, inside}]) => [selector, {names, inside}]));
    assert.deepEqual(await drawnView(page, route), wanted, "Run first-view.mjs --write: " + route + " opens with an old answer");
    if (route !== "/plan/") continue;
    // The forecast is not played again for the example. Another number and back must give the same answer.
    for (const [tasks, same] of [["21", false], ["20", true]]) {
      await page.evaluate(tasks => {
        const field = document.getElementById("quick-tasks");
        field.value = tasks;
        field.dispatchEvent(new Event("input", {bubbles:true}));
      }, tasks);
      await page.waitFor(tasks => document.getElementById("quick-go").getAttribute("href").startsWith("/setup/#own=" + tasks + ","), {args:[tasks]});
      const now = await drawnView(page, route);
      assert.equal(now[".quick-out"].inside === wanted[".quick-out"].inside, same, "Run first-view.mjs --write: the forecast has changed");
    }
  }
  await page.goto(origin + tool);
  const put = (id, name, text) => page.evaluate((id, name, text) => {
    const files = new DataTransfer(), input = document.getElementById(id);
    files.items.add(new File([text], name));
    input.files = files.files;
    input.dispatchEvent(new Event("change"));
    document.getElementById("openFile").click();
  }, id, name, text);
  const said = words => page.waitFor(words => document.getElementById("importError").textContent === words, {args:[words]});
  await page.evaluate(() => document.querySelector('[data-action="import"]').click());
  await put("oldFile", "decision.json", readFileSync(new URL("../fixture/support/decision.json", import.meta.url), "utf8"));
  await said("This is a decision. Choose Decision JSON above and open it there.");
  await put("newFile", "decision.json", "{}");
  await put("oldFile", "old.jsonl", assets.get(tool + "old.jsonl").bytes.toString("utf8"));
  await put("newFile", "decision.json", readFileSync(new URL("../fixture/support/decision.json", import.meta.url), "utf8"));
  await said("The new version is a decision. Choose Decision JSON above and open it there.");
  await page.click("#one");
  await put("recordFile", "old.jsonl", assets.get(tool + "old.jsonl").bytes.toString("utf8"));
  await said("This does not look like a decision. For test results, choose Results above.");
  await put("recordFile", "answer.json", await page.evaluate(() => JSON.stringify(ArciCompare.compare(["old.csv", "new.csv"].map(name => ({name, text:"task_id,outcome\na,pass"}))))));
  await said("This is a comparison. Choose Results above and open it there.");
  await page.key("Escape");
  await page.evaluate(() => { const field = document.getElementById("find"); field.value = "delivery-01"; field.dispatchEvent(new Event("input", {bubbles:true})); });
  await page.evaluate(() => [...document.querySelectorAll("#rows button")].find(button => button.textContent === "Search all 89 tasks").click());
  assert.deepEqual(await page.evaluate(() => [document.querySelectorAll("#rows .taskRow:not(.head)").length, document.activeElement.id]), [1, "find"]);
}

// A wrong value is marked at its own field: the state, a visible note that describes it, and a drawn sign.
// An empty field only waits, and nothing is marked before anyone typed.
async function checkFields(page, origin) {
  const enter = values => page.evaluate(async values => {
    for (const [selector, value] of Object.entries(values)) {
      const field = document.querySelector(selector);
      field.value = value;
      field.dispatchEvent(new Event(field.tagName === "SELECT" ? "change" : "input", {bubbles:true}));
    }
    await new Promise(done => setTimeout(done, 800)); // the quick forecast lets people finish typing
  }, values);
  const marked = () => page.evaluate(() => [...document.querySelectorAll("#main [aria-invalid=true]")].filter(field => field.checkVisibility()).map(field => {
    const note = document.getElementById((field.getAttribute("aria-describedby") || "").split(" ")[0]);
    const box = field.getBoundingClientRect(), under = note.getBoundingClientRect(), sign = getComputedStyle(note, "::before");
    return [field.id || field.dataset.field, note.checkVisibility() && under.top >= box.bottom && under.top - box.bottom < 16 && under.left < box.right &&
      /^url/.test(sign.maskImage) && parseFloat(sign.width) > 10 && !field.closest("label").textContent.includes(field.value + note.textContent), note.textContent];
  }));
  const text = id => page.evaluate(id => document.getElementById(id).innerText, id);

  await page.goto(origin + "/plan/");
  assert.deepEqual(await marked(), []);
  await enter({"#quick-tasks":"0", "#quick-loss":"5"});
  assert.deepEqual(await marked(), [["quick-tasks", true, "Use 1 to 5,000."], ["quick-loss", true, "Use more than 10, the drop you accept."]]);
  assert.equal(await text("quick-says"), "No forecast yet");
  await enter({"#quick-tasks":"", "#quick-loss":"20"});
  assert.deepEqual([await marked(), await text("quick-rows")], [[], "Still needed: the number of tasks."]);
  await enter({"#quick-tasks":"20", "#quick-rounds":"1"});
  assert.deepEqual([await marked(), await text("quick-says")], [[["quick-rounds", true, "Use at least 4, or more tasks."]], "This test is too small"]);
  // No number of rounds helps here, so the field to change is the number of tasks.
  await enter({"#quick-tasks":"1", "#quick-limit":"1", "#quick-loss":"5", "#quick-rounds":"3"});
  assert.deepEqual([await marked(), await text("quick-says")], [[["quick-tasks", true, "Use more, or accept a larger drop."]], "This test is too small"]);
  await enter({"#quick-tasks":"-4"});
  assert.deepEqual(await marked(), [["quick-tasks", true, "Use 1 to 5,000."]]);
  // Beside the fields the panel keeps its height while it waits. Below them, on a phone, it shrinks with its words.
  const tall = () => page.evaluate(() => document.getElementById("quick-rows").offsetHeight);
  await enter({"#quick-tasks":"20", "#quick-limit":"10", "#quick-loss":"20", "#quick-rounds":"20"});
  const {width, height} = await page.evaluate(() => ({width:innerWidth, height:innerHeight}));
  for (const [size, kept] of [[1280, true], [390, false]]) {
    await page.setViewport({width:size, height, mobile:size < 600});
    const full = await tall();
    await enter({"#quick-tasks":"0"});
    const waiting = await tall();
    assert(kept ? Math.abs(waiting - full) < 1 : waiting < full / 2, "The panel is " + waiting + " px high instead of " + full + " at " + size);
    await enter({"#quick-tasks":"20"});
    assert(Math.abs(await tall() - full) < 1);
  }
  await page.setViewport({width, height, mobile:width < 600});
  assert.deepEqual([await marked(), /^A drop of 20 points is stopped in \d+ of 100 tests$/.test(await text("quick-says"))], [[], true]);
  // The older planner: an example with its answer at once. Typing never moves the field.
  const place = () => page.evaluate(() => document.getElementById("plan-differ").getBoundingClientRect().top);
  assert(await page.evaluate(() => document.getElementById("plan-forecast").checkVisibility() && document.getElementById("plan-command").textContent.startsWith("arci plan change")));
  await page.evaluate(() => {
    const field = document.getElementById("plan-differ");
    field.scrollIntoView({block:"center", behavior:"instant"}); // a page that glides there would still be moving
    field.focus({preventScroll:true});
  });
  const before = await place();
  await enter({"#plan-differ":"200"});
  assert.deepEqual((await marked()).map(([id, shown]) => [id, shown]), [["plan-differ", true]]);
  assert(Math.abs(await place() - before) < 1 && !(await page.evaluate(() => document.getElementById("plan-command").checkVisibility())));
  await enter({"#plan-differ":""});
  assert.deepEqual([await marked(), await text("plan-status")], [[], "Still needed: the same-version disagreement. Then the command for this plan appears here."]);

  await page.goto(origin + "/switch/");
  assert.match(await text("sw-answer"), /^Hold the switch\s+Account recovery fails with the new model\.[\s\S]+On cost alone, it would save \$6,000 a month\.$/);
  await enter({"#sw-source":"blank"});
  assert.deepEqual([await marked(), await text("sw-title"), /^Still needed: the current price, /.test(await text("sw-advice"))], [[], "No answer yet", true]);
  // The button leads to the first empty field. A wrong value comes first, so then there is no button.
  await page.click("#sw-fill");
  assert.deepEqual(await page.evaluate(() => [document.activeElement.id, document.activeElement.value]), ["sw-current", ""]);
  await enter({"#sw-current":"-1", "#sw-rows [data-field=oldRate]":"101"});
  assert.deepEqual((await marked()).map(([id, shown]) => [id, shown]), [["sw-current", true], ["oldRate", true]]);
  assert(!(await page.evaluate(() => document.getElementById("sw-fill").checkVisibility())));
  assert.deepEqual(await page.evaluate(() => {
    const name = document.querySelector("#sw-rows [data-field=name]");
    return [name.getAttribute("aria-label"), name.closest("label").firstElementChild.innerText];
  }), ["Name of group 1", "Name of group 1"]);
}

async function checkManualResults(page, origin) {
  await page.goto(origin + "/switch/");
  const source = value => page.evaluate(value => {
    const field = document.getElementById("sw-source");
    field.value = value;
    field.dispatchEvent(new Event("change", {bubbles:true}));
  }, value);
  const enter = (name, value) => page.evaluate((name, value) => {
    const field = document.querySelector("#sw-rows [data-field=" + name + "]");
    field.value = value;
    field.dispatchEvent(new Event("input", {bubbles:true}));
  }, name, value);
  await source("support");
  await checkLeaving(page);
  await source("blank");
  await enter("volume","900");
  await checkLeaving(page);
  await enter("oldRate","0");
  await checkLeaving(page,true);
  await source("counts"); // The hidden rate is preserved in the worksheet.
  await checkLeaving(page,true);
  await page.click("#sw-reset");
  await checkLeaving(page);
  await enter("trials","10");
  await enter("newPass","7");
  await choose(page, "plan");
  await checkLeaving(page,true);
  // The example stays on Compare while typed rates wait on Switch. No link there may drop them.
  await choose(page, "overview");
  await checkLeaving(page,true);
  assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll("#main a[href]")]
    .filter(a => a.checkVisibility() && a.target !== "_blank" && !a.dataset.view && a.getAttribute("href")[0] !== "#").map(a => a.textContent)), []);
  await page.evaluate(() => [...document.querySelectorAll("#opNext a")].find(a => a.textContent === "Plan a new comparison").click());
  assert(await page.evaluate(() => document.getElementById("plan").checkVisibility()), "The link opens the planner on the same page");
  await checkLeaving(page,true);
  await choose(page, "switch");
  await enter("trials","");
  await enter("newPass","");
  await checkLeaving(page);
}

async function compare(page, visited, innerWidth) {
  assert(await page.evaluate(() => {
    const [open] = document.querySelectorAll("main button:not(#local button)");
    const primary = document.querySelector("#overview .comparison .actions button");
    return document.querySelector("h1").textContent === "Is the new version really better?" &&
      open.textContent === "Open your results" && open.getBoundingClientRect().bottom < innerHeight &&
      primary?.id === "explore" && primary.textContent.includes("See what to check next") && !document.querySelector("dialog[open]") &&
      !document.querySelector("main img");
  }), "The page should open on the tool, then the worked example");
  assert.deepEqual(await page.evaluate(() => [".worse", ".better", ".same"].map(kind => document.querySelectorAll("#map .tile" + kind).length)), [11, 9, 69]);
  await page.evaluate(() => document.querySelector("#map .tile").focus());
  await page.key("ArrowRight");
  assert(await page.evaluate(() => document.activeElement === document.querySelectorAll("#map .tile")[1]));
  await page.key("Enter");
  assert(await page.evaluate(() => document.querySelector("#inspectTask").open && document.querySelectorAll("#trialDetail tbody tr").length === 5));
  // The heading of the rounds stays readable while they scroll under it.
  assert(await page.evaluate(() => [...document.querySelectorAll("#trialDetail thead th")].every(cell => {
    const style = getComputedStyle(cell);
    return style.position === "sticky" && style.backgroundColor === "rgb(255, 255, 255)";
  })));
  await page.key("Escape");
  // What changed comes first. On a phone its tiles are large, and the unchanged tasks wait behind a button.
  const tiles = () => page.evaluate(() => {
    const all = [...document.querySelectorAll("#map .tile")], seen = all.filter(tile => tile.offsetParent), rest = document.getElementById("mapRest");
    return [all.map(tile => tile.classList[1][0]).join("").replace(/(.)\1*/g, "$1"), seen.length, Math.min(...seen.map(tile => tile.offsetWidth)) >= 44,
      rest.checkVisibility() && rest.textContent + ", " + rest.getAttribute("aria-expanded")];
  });
  if (innerWidth < 700) {
    assert.deepEqual(await tiles(), ["wbs", 20, true, "Show the 69 unchanged tasks, false"]);
    await page.evaluate(() => document.querySelector("#map .tile").focus());
    await page.key("End");
    assert(await page.evaluate(() => document.activeElement === document.querySelectorAll("#map .tile")[19]), "End should stop at the last tile in sight");
    await page.click("#mapRest");
    assert.deepEqual(await tiles(), ["wbs", 89, true, "Hide the 69 unchanged tasks, true"]);
    await page.click("#mapRest");
  } else assert.deepEqual((await tiles()).filter((_, i) => i !== 2), ["wbs", 89, false]);
  await page.click("#explore");
  assert.equal(await page.evaluate(() => document.activeElement.id), "investigation");
  assert.equal(await page.evaluate(() => document.querySelectorAll("#invRows tr").length), 3);
  await page.click("#invList");
  assert.equal(await page.evaluate(() => document.querySelectorAll("#invRows tr").length), 15);
  // The public case study must not look like a finding about someone's import.
  const before = page.network.length;
  assert(await page.evaluate(async () => {
    document.querySelector(".band [data-action=import]").click();
    for (const [id, outcome] of [["oldFile","pass"], ["newFile","fail"]]) {
      const data = new DataTransfer();
      data.items.add(new File([JSON.stringify({task_id:"qa-private-01", outcome})], "sample.jsonl"));
      const field = document.getElementById(id);
      field.files = data.files;
      field.dispatchEvent(new Event("change"));
    }
    await document.getElementById("openFile").onclick();
    return !document.getElementById("local").hidden && [...document.querySelectorAll(".after, .demo-only")].every(el => !el.offsetHeight);
  }), "Public example should be hidden in a local comparison");
  const files = () => page.evaluate(async () => {
    const kept = URL.createObjectURL, made = [];
    URL.createObjectURL = blob => { made.push(blob); return kept.call(URL, blob); };
    try {
      document.getElementById("markdown").click();
      await document.getElementById("image").onclick();
      for (let i = 0; i < 40 && made.length < 2; i++) await new Promise(done => setTimeout(done, 50));
      return [made.map(blob => blob.type), await made[0].text()];
    } finally { URL.createObjectURL = kept; }
  });
  const [types, summary] = await files();
  assert.deepEqual(types, ["text/markdown", "image/png"]);
  assert(summary.includes("Old 1/1") && summary.includes("1 task is too few") && !summary.includes("qa-private-01"), "The export should hold totals only");
  // Walk the in-app links with a private session open. Public metadata must
  // match direct visits, and loading a new document would lose the session.
  for (const [view, route] of [["switch","/switch/"], ["plan","/plan/"], ["overview",tool]]) {
    await choose(page, view);
    assert.deepEqual(await page.evaluate(() => [
      location.pathname + location.search + location.hash,
      document.querySelector("nav [aria-current=page]")?.dataset.view,
      [...document.querySelectorAll(".foot [aria-current=page]")].map(a => a.dataset.view).join(),
      document.getElementById("local").hidden,
      document.querySelector("h1:not([hidden])") !== null
    ]), [route, view, view, false, true]);
    await checkLeaving(page,true);
    visited.set(route, await metadata(page));
  }
  assert(await page.evaluate(() => document.querySelectorAll("#map .tile").length === 1 &&
    document.querySelector("#map .tile").getAttribute("aria-label").startsWith("qa-private-01") &&
    !localStorage.length && !sessionStorage.length), "Private results lost or persisted");
  assert.deepEqual(page.network.slice(before).filter(r => r.method !== "GET" || r.url.includes("qa-private-01")), []);
  await page.click('#local [data-action="demo"]');
  await checkLeaving(page);
  assert(await page.evaluate(() => document.getElementById("local").hidden &&
    document.querySelector(".demo-only").offsetHeight > 0 &&
    document.querySelectorAll("#map .tile").length === 89), "Clearing an import should restore the example");
  await checkAnswer(page);
  // Switch needs single tasks. Going back to it with scores open shows Compare under its own address.
  await choose(page, "switch");
  assert.equal(await page.evaluate(openFiles, vector("scores").files), "");
  await page.evaluate(() => history.back());
  await page.waitFor(() => location.pathname === "/compare/" && !document.getElementById("opinion").hidden);
  await page.click('#local [data-action="demo"]');
}

// Exercise both native browser behaviors. Open the new tab last so the
// backgrounded source document does not throttle the rest of the suite.
async function checkResearchNavigation(page, origin) {
  await page.goto(origin + tool);
  await openMenu(page);
  await Promise.all([page.waitForEvent("Page.loadEventFired", null, 5000),page.click(researchLink)]);
  assert.equal(await page.evaluate(() => location.href), origin + lab);

  await page.goto(origin + tool);
  const decision = JSON.parse(html.get(tool).toString().match(/const Demo = (.*);/)[1]).decision;
  await page.evaluate(async decision => {
    document.querySelector(".band [data-action=import]").click();
    document.getElementById("one").click();
    const data = new DataTransfer();
    data.items.add(new File([JSON.stringify(decision)], "decision.json"));
    const field = document.getElementById("recordFile");
    field.files = data.files;
    field.dispatchEvent(new Event("change"));
    await document.getElementById("openFile").onclick();
  }, decision);
  await checkLeaving(page,true);
  await openMenu(page);
  const [opened] = await Promise.all([
    page.waitForEvent("Page.windowOpen", null, 5000), page.click(researchLink)
  ]);
  assert.equal(opened.url, origin + lab);
  assert(await page.evaluate(() => !document.getElementById("local").hidden &&
    !document.getElementById("replay").hidden && !document.querySelector("dialog[open]")),
    "Opening Research must leave the imported decision available");
  console.log("Verified same-tab Research navigation and protected local sessions.");
}

// Nothing that a visitor typed or chose may disappear by itself, and each view keeps its address and its print.
async function checkKeptWork(page, origin) {
  const load = (id, name, text) => page.evaluate((id, name, text) => {
    const field = document.getElementById(id), data = new DataTransfer();
    data.items.add(new File([text], name));
    field.files = data.files;
    field.dispatchEvent(new Event("change"));
  }, id, name, text);
  const type = values => page.evaluate(values => {
    for (const [id, value] of Object.entries(values)) {
      const field = document.getElementById(id);
      field.value = value;
      field.dispatchEvent(new Event(field.tagName === "SELECT" ? "change" : "input"));
    }
  }, values);
  const press = id => page.evaluate(id => document.getElementById(id).onclick(), id);
  const values = (...ids) => page.evaluate(ids => ids.map(id => document.getElementById(id).value), ids);
  const words = id => page.evaluate(id => document.getElementById(id).textContent, id);
  const importer = () => page.evaluate(() => document.querySelector(".band [data-action=import]").click());
  const csv = rows => "task_id,outcome\n" + rows.join("\n");
  await page.goto(origin + tool);
  await importer();
  await load("oldFile", "old.csv", csv(["a,pass", "b,pass"]));
  await load("newFile", "new.csv", csv(["a,fail", "b,fail"]));
  await press("two");
  assert.equal(await page.evaluate(() => document.getElementById("oldFile").files.length), 1, "The chosen mode keeps its files");
  await press("openFile");
  await page.evaluate(() => document.querySelector("#invRows input[type=checkbox]").click());
  // Plan prints itself, without the names from the files.
  const printed = async () => {
    await page.send("Emulation.setEmulatedMedia", {media:"print"});
    const seen = await page.evaluate(() => ["plan", "rk-selection", "sw-group", "printout", "switchPrint"].filter(id => document.getElementById(id).checkVisibility()));
    await page.send("Emulation.setEmulatedMedia", {media:""});
    return seen;
  };
  await page.evaluate(() => { document.getElementById("plan-selected-button").click(); document.getElementById("rk-selection").open = true; });
  await page.evaluate(() => [...document.querySelectorAll("header nav a")].find(link => link.textContent === "Plan").click());
  assert(await page.evaluate(() => document.getElementById("rk-list").checkVisibility() && document.getElementById("rk-list").textContent.includes("a")));
  assert.deepEqual(await printed(), ["plan"]);
  // Paper cannot be scrolled, so an open preview is printed whole.
  await page.evaluate(() => document.getElementById("rk-preview").click());
  await page.send("Emulation.setEmulatedMedia", {media:"print"});
  assert(await page.evaluate(() => { const box = document.getElementById("rk-report"); return box.checkVisibility() && box.textContent && box.scrollHeight <= box.clientHeight + 1; }));
  await page.send("Emulation.setEmulatedMedia", {media:""});
  await page.evaluate(() => [...document.querySelectorAll("header nav a")].find(link => link.textContent === "Compare results").click());
  await type({"sw-current":"42", "plan-differ":"8"});
  const work = async () => [await page.evaluate(() => document.querySelectorAll("#invRows input:checked").length), ...await values("sw-current", "plan-differ")];
  const before = await work();
  await press("opAgain");
  assert.deepEqual([before.slice(1), await work()], [["42", "8"], before], "The same answer again keeps the work");
  // Another comparison starts afresh. The prices of an example must never reach the reader's own runs.
  await type({"sw-source":"invoices"});
  const example = await values("sw-current");
  for (const runs of ["2", "1"]) {
    await type({opRuns:runs});
    await press("opAgain");
  }
  assert.deepEqual([example[0] !== "", await values("sw-source", "sw-current", "plan-differ")], [true, ["runs", "", ""]]);
  // A file that changed after it was chosen cannot be read. Its encoding is not the reason.
  await page.evaluate(() => { File.prototype.arrayBuffer = () => Promise.reject(new DOMException("changed", "NotReadableError")); });
  await load("opTests", "plan.txt", "a");
  await press("opAgain");
  assert.match(await words("opError"), /^Cannot read “plan\.txt”\. If it changed after you chose it, choose it again\.$/);
  await page.evaluate(() => { delete File.prototype.arrayBuffer; });
  // A plan that leaves out a test: the export counts only what was planned.
  await load("opTests", "plan.txt", "a");
  await press("opAgain");
  assert.match(await words("printout"), /Old 100\.0% {3}→ {3}New 0\.0%[\s\S]*1 task, each run once/);
  // More planned tests than the view of single tasks can hold.
  await load("opTests", "plan.txt", ["a", ...Array.from({length:10000}, (_, i) => "extra-" + i)].join("\n"));
  await press("opAgain");
  assert.match(await words("opNotes"), /The view of single tasks and Switch hold at most 10,000 tasks/);
  // Scores have no view of single tasks. The same answer again keeps the plan too.
  await importer();
  const scores = score => "task_id,score\n" + [..."abcdef"].map(id => id + "," + score).join("\n");
  await load("oldFile", "old.csv", scores(.2));
  await load("newFile", "new.csv", scores(.8));
  await press("openFile");
  await type({"plan-differ":"8"});
  await press("opAgain");
  assert.deepEqual(await values("plan-differ"), ["8"]);
  assert.equal(await page.evaluate(() => document.getElementById("find").checkVisibility()), false, "Scores have no tasks to search");
  // An answer from elsewhere never leaves the previous files in the export.
  const answer = await page.evaluate(() => {
    const side = grade => ({name:"x.csv", text:"task_id,outcome\n" + [..."abcdef"].map(id => id + "," + grade).join("\n")});
    const found = ArciCompare.compare([side("pass"), side("pass")]);
    return JSON.stringify({...found, arci_version:"3.13.0", plan:{...found.plan, extra_runs:0}});
  });
  await importer();
  await load("oldFile", "answer.json", answer);
  await press("openFile");
  assert.match(await words("printout"), /Imported answer, not checked/);
  // One file with two sides of unknown order: the first choice stays while the second is missing.
  await page.goto(origin + tool);
  await importer();
  const [both] = JSON.parse(readFileSync(new URL("../../tests/unit/compare/vectors.json", import.meta.url), "utf8")).find(item => item.name === "skill-creator, unknown sides").files;
  await load("oldFile", both.name, both.text);
  await press("openFile");
  await type({askOld:"mpx"});
  await press("openFile");
  assert.deepEqual([await values("askOld", "askNew"), await page.evaluate(() => document.activeElement.id)], [["mpx", ""], "askNew"]);
  // The skip link moves the focus. The address, Back and a reload still belong to Plan.
  const seen = () => page.evaluate(() => [location.pathname + location.hash, document.getElementById("plan").hidden]);
  await page.goto(origin + "/plan/");
  await page.evaluate(() => document.querySelector(".skip").click());
  assert.deepEqual([await seen(), await page.evaluate(() => document.activeElement.id)], [["/plan/", false], "main"]);
  await page.goto("about:blank");
  await page.goto(origin + "/plan/#main");
  assert.deepEqual(await seen(), ["/plan/#main", false]);
  // The page never points at a command that is not there.
  await page.goto(origin + "/plan/");
  assert.deepEqual(await page.evaluate(() => [/use the local command below/i.test(document.getElementById("plan").innerText), !!document.querySelector("#plan pre")?.offsetParent]), [false, false]);
  // A decision date does not change the test, so the checked cap stays. Another number of tasks removes it.
  await page.goto(origin + "/switch/");
  await type({"sw-source":"support"});
  await type({"sw-tasks":"96", "sw-differ":"10", "sw-loss":"3", "sw-block":"1", "sw-pass":"2", "sw-caps":"5,10,11"});
  await type({"sw-cap":"11"});
  await type({"sw-deadline":"2027-01-19"});
  assert.match(await words("sw-threshold"), /^Group 1 alone/, "The printed plan names its group by number");
  assert.deepEqual([await values("sw-cap"), (await words("sw-step")).includes("max-rounds: '11'")], [["11"], true]);
  for (const change of [{"sw-tasks":"97"}, {"sw-target":"90"}]) {
    await type({"sw-tasks":"96", "sw-target":"80", "sw-loss":"0"});
    await type({"sw-cap":"11"});
    await type(change);
    assert.deepEqual([await values("sw-cap"), await words("sw-step")], [[""], ""], JSON.stringify(change));
  }
  console.log("Verified that choices, addresses and prints stay with their view.");
}

// Every box that scrolls can be reached with the keyboard and has a name. Every Copy button takes the whole text of its box.
async function checkBoxes(page, route) {
  const {lost, boxes} = await page.evaluate(async () => {
    const closed = [...document.querySelectorAll("main details:not([open])")];
    for (const d of closed) d.open = true;
    const scrolls = e => /auto|scroll/.test(getComputedStyle(e).overflow) && (e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1);
    const lost = [...document.querySelectorAll("main *")].filter(e => scrolls(e) && !(e.tabIndex === 0 && (e.tagName === "PRE" || e.getAttribute("aria-label"))))
      .map(e => e.outerHTML.slice(0, 90));
    const boxes = [], taken = [];
    for (const refuse of [false, true]) {
      Object.defineProperty(navigator, "clipboard", {configurable:true,
        value:{writeText:text => refuse ? Promise.reject(new Error("refused")) : Promise.resolve(void taken.push(text))}});
      for (const button of document.querySelectorAll(".code button")) {
        const text = button.parentNode.querySelector("pre").textContent, size = button.getBoundingClientRect();
        button.click();
        await new Promise(done => setTimeout(done));
        boxes.push(size.height >= 44 && text.length > 0 && !/^\s|\s$/.test(text) &&
          (refuse ? String(getSelection()).trim() === text && button.textContent === "Press Ctrl or ⌘ and C" : taken.at(-1) === text && button.textContent === "Copied"));
      }
    }
    delete navigator.clipboard;
    getSelection().removeAllRanges();
    for (const d of closed) d.open = false;
    return {lost, boxes};
  });
  assert.deepEqual(lost, [], route);
  const number = {[lab]:1, [audit]:1, [missing]:3, [study]:2, [paired]:3, [deepEval]:2, "/guides/ai-agent-regression-testing/":4, [flaky]:1, [newModel]:1, [skillGuide]:2}[route] ?? 0;
  assert.deepEqual(boxes, Array(2 * number).fill(true), route);
}

// The two small games: they start with a saved example, and the picture and its words always agree.
async function rulesGames(page) {
  const coins = () => page.evaluate(() => ({
    oldFirst: [...document.querySelectorAll("#coins b")].map(round => {
      const [first, second] = [...round.children].map(bar => bar.getBoundingClientRect());
      return first.top < second.top;
    }),
    gap: document.getElementById("coin-gap").textContent, all: document.getElementById("coin-all").textContent
  }));
  const said = oldFirst => {
    const mean = oldFirst.reduce((sum, yes) => sum + (yes ? -4 : 4), 0) / oldFirst.length;
    return mean ? Math.abs(mean) + (Math.abs(mean) === 1 ? " task " : " tasks ") + (mean < 0 ? "worse" : "better") : "just as good";
  };
  const start = await coins();
  assert.deepEqual([start.oldFirst.length, start.gap, start.all], [8, "1 task worse", "The new version went second 5 of 8 times. That is luck."]);
  assert.equal(said(start.oldFirst), start.gap);
  await page.evaluate(() => { // the checks run with one fixed row of chances, and the bars jump
    document.documentElement.insertAdjacentHTML("beforeend", "<style id=still>.toy * {transition: none !important}</style>");
    let state = 7;
    Math.random = () => (state = state * 48271 % 2147483647) / 2147483647;
  });
  const seen = [];
  for (let tries = 101; tries <= 501; tries += 100) {
    await page.click("#toss");
    const now = await coins();
    assert.equal(now.gap, said(now.oldFirst));
    // The last try can look unfair. The average of all tries is close to no difference.
    const [, last, mean] = now.all.match(new RegExp(`^In the last try, the new version looks (.*)\\. Average of all ${tries} tries: (.*)$`));
    assert.equal(last, now.gap);
    assert(mean === "just as good" || parseFloat(mean) <= .5, now.all);
    seen.push(now.oldFirst.join());
  }
  assert(new Set(seen).size > 1);
  const bars = () => page.evaluate(() => ["often", "counts"].map(id =>
    [...document.querySelectorAll("#" + id + " i")].map(bar => Number(bar.style.getPropertyValue("--share")))));
  for (let i = 0; i < 2; i++) await page.click("#draw");
  assert.equal(await page.evaluate(() => document.getElementById("draw-all").textContent), "3,000 draws so far");
  const [often, counts] = await bars();
  for (const row of [often, counts]) assert(Math.abs(row.reduce((sum, one) => sum + one, 0) - 100) < .1);
  // Drawn four times as often, and still no task counts much more than its tenth.
  assert(Math.min(...often.slice(6)) > 2 * Math.max(...often.slice(0, 6)), often.join());
  assert(Math.max(...counts) < 13 && Math.min(...counts) > 7, counts.join());
  await page.evaluate(() => document.getElementById("still").remove());
}

async function recorded(page, origin) {
  const state = () => page.evaluate(() => ["step","verdict","block","pass","pairs"].map(id =>
    document.getElementById(id).textContent));
  assert.deepEqual(await state(), ["11","Stop","57.37","0.00351","66"]);
  // A finger can pick one round: on a phone the slider takes the whole line.
  assert(await page.evaluate(() => {
    const slider = document.getElementById("round");
    return innerWidth >= 700 || slider.offsetWidth === slider.parentNode.clientWidth && slider.offsetHeight >= 44;
  }));
  assert(await page.evaluate(() => {
    const gif = document.querySelector('a[download][href="plugin-run.gif"]');
    return !!gif && !performance.getEntriesByName(gif.href).length;
  }), "The GIF should be available without loading automatically");
  // Advance the real controls on a manual clock, independent of CI scheduling.
  const playback = await page.evaluate(() => {
    const start = window.setInterval, stop = window.clearInterval;
    const play = document.getElementById("play");
    const first = document.getElementById("step");
    const snapshots = [];
    let tick = null;
    function record() {
      snapshots.push([play.textContent, first.textContent, !!tick,
        document.querySelector(".result").getAttribute("aria-live")]);
    }
    try {
      window.setInterval = fn => { tick = fn; return 1; };
      window.clearInterval = id => { if (id === 1) tick = null; };
      play.click();
      record();
      tick();
      play.click();
      record();
      play.click();
      document.getElementById("next").click();
      record();
      play.click();
      for (let i = 3; i < 11; i++) tick();
      record();
      play.click();
      document.querySelector('[data-run="1"]').click();
      record();
      document.querySelector('[data-run="0"]').click();
      return snapshots;
    } finally {
      window.setInterval = start;
      window.clearInterval = stop;
    }
  });
  assert.deepEqual(playback, [
    ["Pause","1",true,"off"], ["Play","2",false,"polite"], ["Play","3",false,"polite"],
    ["Play","11",false,"polite"], ["Play","20",false,"polite"]
  ]);
  await page.click("#prev");
  assert.deepEqual(await state(), ["10","Keep testing","35.98","0.00559","60"]);
  await page.evaluate(() => document.getElementById("next").focus());
  await page.key("Enter");
  assert(await page.evaluate(() => document.activeElement.id === "round" &&
    document.activeElement.getAttribute("aria-valuetext").includes("Stop score 57.37, ship score 0.00351")));
  await page.click('[data-run="1"]');
  assert.deepEqual(await state(), ["20","Can’t tell yet","0.0426","33.55","120"]);
  assert.equal(await page.evaluate(() => location.search), "?run=v1-v2&round=20");
  await page.evaluate(() => {
    const slider = document.getElementById("round");
    slider.value = "1";
    slider.dispatchEvent(new Event("input"));
  });
  assert.deepEqual(await state(), ["1","Keep testing","0.81","1.28","6"]);
  await page.goto(origin + lab + "?run=v1-v3&round=9");
  assert.deepEqual(await state(), ["9","Keep testing","22.72","0.00891","54"]);
  await page.goto(origin + lab + "?run=v1-v3&round=10");
  assert.deepEqual(await state(), ["10","Keep testing","35.98","0.00559","60"]);
  await page.goto(origin + lab + "?run=v1-v2&round=20");
  assert.deepEqual(await state(), ["20","Can’t tell yet","0.0426","33.55","120"]);
  // The label stands clear of both lines, in both tests.
  for (const run of ["v1-v3", "v1-v2"]) {
    await page.goto(origin + lab + "?run=" + run + "&round=20");
    assert.deepEqual(await page.evaluate(() => {
      const {left, right, top, bottom} = document.querySelector(".threshold").getBoundingClientRect(), hit = [];
      for (const id of ["blockLine", "passLine"]) {
        const line = document.getElementById(id), map = line.getScreenCTM(), length = line.getTotalLength();
        for (let i = 0; i <= 400; i++) {
          const {x, y} = line.getPointAtLength(length * i / 400).matrixTransform(map);
          if (x > left - 3 && x < right + 3 && y > top - 1 && y < bottom + 1) { hit.push(id); break; }
        }
      }
      return hit;
    }), [], run);
  }
  await page.goto(origin + lab + "?run=missing&round=22");
  assert.deepEqual(await state(), ["11","Stop","57.37","0.00351","66"]);
}

async function explore(page) {
  const counts = () => page.evaluate(() => ["#laws", "#diagnostic"].map(id =>
    document.querySelectorAll(id + " tbody tr:not([hidden])").length));
  assert.deepEqual(await counts(), [24, 24]);
  await page.evaluate(() => {
    for (const [id, value] of Object.entries({population:"D", tasks:"200", margin:"2", loss:"0.75", metric:"launches"})) {
      const field = document.getElementById(id);
      field.value = value;
      field.dispatchEvent(new Event("change", {bubbles:true}));
    }
  });
  assert.deepEqual(await counts(), [1, 1]);
  assert.equal(await page.evaluate(() => document.querySelector("#laws tbody tr:not([hidden]) td").textContent), "22.340");
  await page.click("#reset");
  assert.deepEqual(await counts(), [24, 24]);
  // Far down in a long table, the names of the columns are still there.
  for (const id of ["laws", "diagnostic"]) assert(await page.evaluate(id => {
    const table = document.getElementById(id), row = table.tBodies[0].rows[16];
    row.scrollIntoView({block:"center", behavior:"instant"});
    const {top} = row.getBoundingClientRect(), box = table.closest(".scroll"), edge = Math.max(0, box.scrollHeight > box.clientHeight + 1 ? box.getBoundingClientRect().top : 0);
    return [...table.tHead.querySelectorAll("th")].every(th => {
      const head = th.getBoundingClientRect();
      return head.top >= edge - 1 && head.bottom <= Math.min(top, edge + 130);
    });
  }, id), id);
}

let held = null; // a promise: the script at the end of a page waits for it, as on a slow line
let oldRedirect = false; // until December 2026 /compare/ answered with a permanent redirect to /
const server = createServer(({url}, response) => {
  if (oldRedirect && url === tool) return response.writeHead(301, {Location:"/"}).end();
  url = url.split("?", 1)[0];
  const media = assets.get(url);
  if (media) return response.writeHead(200, {"Content-Type":media.type, "X-Content-Type-Options":"nosniff"}).end(media.bytes);
  if (!html.has(url)) return response.writeHead(404).end();
  response.writeHead(200, {"Content-Type":"text/html; charset=utf-8"});
  const at = held && html.get(url).lastIndexOf("<script>");
  if (!at) return response.end(html.get(url));
  response.write(html.get(url).subarray(0, at));
  held.then(() => response.end(html.get(url).subarray(at)));
});
server.listen(0, "127.0.0.1");
await once(server, "listening");
let browser;
try {
  const origin = "http://127.0.0.1:" + server.address().port;
  browser = await launchChrome({args:["--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
    "--proxy-server=http://127.0.0.1:9"]});
  const page = await browser.newPage();
  const failures = [];
  page.on("Fetch.requestPaused", ({requestId, request}) => {
    const local = request.url.startsWith(origin + "/");
    if (!local) failures.push("Unexpected outbound request");
    const action = local ? page.send("Fetch.continueRequest", {requestId}) :
      page.send("Fetch.failRequest", {requestId, errorReason:"BlockedByClient"});
    action.catch(error => failures.push(error.message));
  });
  await page.send("Fetch.enable", {patterns:[{urlPattern:"http://*"}, {urlPattern:"https://*"}]});
  await page.emulate({reducedMotion:"reduce"});
  async function check(route, width) {
    await page.frames(2);
    assert.deepEqual(failures, []);
    assert.deepEqual(page.consoleErrors(), []);
    assert.equal(await page.evaluate(() => Math.max(document.documentElement.scrollWidth, innerWidth)),
      width, route + " overflows or has an incorrect viewport at " + width);
  }
  for (const width of [1280, 1440, 1024, 768, 390, 320]) {
    const direct = new Map(), visited = new Map();
    await page.setViewport({width, height:844, mobile:width < 600});
    for (const route of routes) {
      await page.goto(origin + route);
      assert.equal(await page.evaluate(() => location.href), origin + route);
      assert(await page.evaluate(expected => {
        const policy = document.querySelector('meta[http-equiv="Content-Security-Policy"]')?.content || "";
        const directives = policy.split(";").map(rule => rule.trim());
        const blocked = directives.find(rule => rule.startsWith("connect-src ")) || "connect-src 'none'";
        return document.querySelector("h1") && directives.includes("default-src 'none'") &&
          blocked === "connect-src 'none'" && directives.includes("form-action 'none'") &&
          document.querySelector('link[rel="canonical"]')?.href === expected;
      }, site+route), "Missing title, canonical or local-only policy on " + route);
      await check(route, width);
      if (width === 1280) {
        assert.deepEqual(await page.evaluate(async () => {
          await document.fonts.ready;
          return [
            // The code face loads only where a page shows code. The stand-in for the first moment is a font of the device.
            ...[...document.fonts].filter(font => font.status !== "loaded" && !(font.family.includes("Mono") && font.status === "unloaded") &&
              !font.family.includes("Arial as Red Hat")).map(font => font.family),
            ...[...document.images].filter(img => img.loading !== "lazy" && img.currentSrc && !img.naturalWidth)
              .map(img => img.currentSrc.slice(0,120))
          ];
        }), [], "Failed to decode a font or image on " + route);
        const local = await page.evaluate(site => [...document.querySelectorAll("a[href],link[href],img[src]")]
          .map(node => new URL(node.href || node.src, document.baseURI))
          .filter(url => url.origin === location.origin || url.origin === site)
          .map(url => [url.pathname,url.hash]), site);
        for (const [path,hash] of local) {
          assert(html.has(path) || assets.has(path), "Missing " + path + " linked on " + route);
          // #own=20,95,10,20 brings numbers along, #test-... opens a test from the page's own list, and browsers know #top without an element.
          const aim = decodeURIComponent(hash.slice(1)).split("=")[0];
          if (hash && hash !== "#top" && html.has(path)) assert(html.get(path).includes(hash.startsWith("#test-") ? `"id":"${hash.slice(6)}"` : `id="${aim}"`),
            "Missing " + path + hash + " linked on " + route);
        }
      }
      assert(await page.evaluate(isAudit => {
        if (isAudit) return document.querySelector("footer").textContent.includes("Maintained by Ajay Surya Senthilrajan");
        const link = document.querySelector('footer a[href="https://github.com/ajaysurya1221"]');
        if (!document.querySelector('footer a[href="/research/"]')) return false;
        return link?.textContent === "Ajay Surya Senthilrajan" && link.getClientRects().length > 0 &&
          link.target === "_blank" && link.relList.contains("noreferrer") &&
          [...document.querySelectorAll('script[type="application/ld+json"]')].some(script => {
            const data = JSON.parse(script.textContent);
            const person = (data.isPartOf ?? data).maintainer;
            return person?.url === link.href && person.name === link.textContent;
          });
      },route === audit), "Missing visible maintainer credit or matching website data on " + route);
      assert(await page.evaluate(() => !document.querySelector(
        'input[type="email"], input[type="password"], a[href*="docs.google.com/forms"], #enquiry, [data-action="review"]'
      )), "Unexpected registration or review request on " + route);
      // One header, one menu and one typeface everywhere.
      const github = "https://github.com/ajaysurya1221/agent-reliability-ci";
      assert.deepEqual(await page.evaluate(() => [[...document.querySelectorAll("header nav ul")].map(menu => [...menu.querySelectorAll("a")].map(a => [a.textContent, a.getAttribute("href")])),
        document.querySelector("header .brand").getAttribute("href"), getComputedStyle(document.querySelector("h1")).fontFamily.split(",")[0]]),
      [[[tool,"/switch/","/plan/","/plan/calculator/"].includes(route) ? [["How it works","/#how"], ["Evidence",lab], ["Compare results",tool], ["Switch","/switch/"], ["Plan","/plan/"]] :
        [["How it works",route === "/" ? "#how" : "/#how"], ["Evidence",lab], ["Compare results",tool], ["GitHub",github]]], "/", '"Red Hat Display"']);
      if ([tool,"/switch/","/plan/"].includes(route)) {
        await checkLeaving(page);
        // Each tool describes itself to a search engine, as a part of the site.
        assert.deepEqual(await page.evaluate(() => {
          const data = JSON.parse(document.querySelector('script[type="application/ld+json"]').textContent);
          return [data["@type"], data.name, data.url, data.description === document.querySelector("meta[name=description]").content, data.isPartOf["@type"], data.isPartOf.name, data.isPartOf.url];
        }), ["WebApplication", {[tool]:"ARCI Compare", "/switch/":"ARCI Switch", "/plan/":"ARCI Plan"}[route], site + route, true, "WebSite", "ARCI", site + "/"]);
        await plainWords(page, route);
      }
      if (route === "/") {
        await checkHome(page, origin, width);
        await check(route, width);
      }
      if (route === setup) await checkSetup(page, origin, width);
      if (route === realTest) await checkRealTest(page, origin, width);
      if (route === trust) await checkTrust(page, origin, width);
      if (route === liveTest) {
        await checkLiveTest(page, origin, width);
        await checkLiveHome(page, origin);
      }
      if (route === study) {
        assert(await page.evaluate(source => {
          const article = document.querySelector("article");
          const record = JSON.parse(document.querySelector('script[type="application/ld+json"]').textContent);
          const text = article.textContent;
          return record["@type"] === "Article" && record.url === source.url &&
            record.headline === source.title && record.headline === article.querySelector("h1").textContent &&
            record.author.name === source.author && record.author.url === article.querySelector('[rel="author"]').href &&
            record.datePublished === article.querySelector("time").dateTime && record.datePublished === source.first_published &&
            source.reports.every(r => [r.record,r.url].every(url => record.isBasedOn.includes(url) &&
              [...article.querySelectorAll("a")].some(a => a.href === url))) &&
            record.isBasedOn.includes(source.optional_april_archive.url) &&
            ["353","452","450","48 had no April submission","cannot isolate a cause",source.command].every(s => text.includes(s)) &&
            article.querySelectorAll(".study-table tbody tr").length === 5 &&
            ["coverage.csv","recount.py","manifest.json","citation.bib"].every(file =>
              article.querySelector('a[download][href="' + file + '"]')?.offsetHeight);
        },sources), "Verify the public study, provenance and reproduction links at " + width);
        // The picture of all 500 issues works with the keyboard and without a script.
        const readout = () => page.evaluate(() => [...document.querySelectorAll(".cov-readout p")].filter(p => p.offsetHeight).map(p => p.innerText.split("\n")[0]));
        assert.equal(await page.evaluate(() => document.querySelectorAll(".cov-matrix i").length), 500);
        assert.deepEqual(await readout(), ["18 gained, 18 lost"]);
        await page.click('.cov-chart input[value="added"]');
        assert.deepEqual(await readout(), ["37 resolved, 11 unresolved"]);
        await page.key("ArrowLeft");
        assert.deepEqual(await readout(), ["18 gained, 18 lost"]);
        await page.click(".study-errors summary");
        assert(await page.evaluate(() => document.querySelector(".study-errors").innerText.includes("144 records")));
        await check(route, width);
      }
      if (route === paired) {
        await checkPairedGuide(page);
        await check(route, width);
      }
      if (route === deepEval) {
        assert(await page.evaluate(url => {
          const record = JSON.parse(document.querySelector('script[type="application/ld+json"]').textContent);
          const article = document.querySelector("article");
          return record["@type"] === "Article" && record.url === url &&
            record.headline === article.querySelector("h1").textContent &&
            record.image === url + "deepeval.png" &&
            record.image === document.querySelector('meta[property="og:image"]').content &&
            [...article.querySelectorAll("a[download]")].filter(link => link.offsetHeight).length === 2 &&
            article.querySelector(".scroll").scrollWidth <= article.querySelector(".scroll").clientWidth + 1;
        }, site+route), "Check the guide preview and both XML downloads at " + width);
      }
      if (route === lab) {
        assert(await page.evaluate(() => !!document.querySelector('main a[href="/research/agent-evaluation-audit/"]')));
        // A class with the name of the menu button once hid this line on wide screens.
        assert(await page.evaluate(() => document.querySelector(".findings .more").checkVisibility()), "The line of links to the other parts of the page is missing at " + width);
        await rulesGames(page);
        await check(route, width);
        await recorded(page, origin);
        await check(route, width);
      }
      if (route === audit) {
        await checkAudit(page);
        await check(route,width);
      }
      if (route === launchOrder) {
        await checkOrder(page, width);
        await check(route, width);
      }
      if (route === caseDraw) {
        await checkDraws(page, width);
        await check(route, width);
      }
      if ([lab, audit, missing, study, evidence].includes(route) || route.startsWith("/guides/")) await checkBoxes(page, route);
      if (route === missing) assert(await page.evaluate(() => [...document.querySelectorAll(".scroll")].every(box => box.scrollWidth <= box.clientWidth)), "The tables fit at " + width);
      if (route === calculator) {
        await checkCalculator(page, origin, width);
        await check(route, width);
      }
      direct.set(route, await metadata(page));
      if (route === tool || route === evidence) {
        if (route === tool) await compare(page,visited,width);
        else await explore(page);
        await check(route, width);
      }
    }
    for (const [route, state] of visited) assert.deepEqual(state, direct.get(route), "Metadata changed for " + route);
    await checkManualResults(page,origin);
    await checkFields(page,origin);
    await checkEarly(page,origin);
    await checkHandOvers(page,origin);
    await checkOpening(page,origin);
    await page.goto(origin + tool + "#replay");
    await checkLeaving(page);
    await check("replay",width);
    assert(await page.evaluate(() => document.getElementById("replay").offsetHeight > 0 &&
      document.getElementById("recordTitle").innerText === "Ship at round 2" &&
      document.querySelector("#recordNote code").innerText === "PASS"), "Missing saved decision at #replay");
    for (const [fragment, panel] of [["written","#paper"], ["review","#paper"], ["memo","#paper"], ["quick","#q-result"], ["experiment","#mix"]]) {
      await page.goto(origin + tool + "#" + fragment);
      await check(fragment, width);
      assert(await page.evaluate(panel => document.querySelector(panel).offsetHeight > 0 &&
        document.getElementById("sample").offsetWidth > 0 && !document.querySelector("dialog[open]"), panel),
        "Expected the public worked example for #" + fragment);
    }
    // The quick estimate answers while people type. A second element with its name once took its place.
    await page.goto(origin + tool + "#quick");
    assert.deepEqual(await page.evaluate(() => {
      const ids = [...document.querySelectorAll("[id]")].map(node => node.id), field = document.getElementById("q-volume");
      field.value = "5000";
      field.dispatchEvent(new Event("input", {bubbles:true}));
      return [ids.filter((id, i) => ids.indexOf(id) !== i), document.querySelector("#q-result strong, #q-result b, #q-result :first-child").innerText];
    }), [[], "101 extra failures"]);
    console.log("Verified " + routes.length + " public routes, Compare and evidence controls at " + width + "px");
  }
  await checkOldAddresses(page,origin,on => { oldRedirect = on; });
  await checkStatic(page,origin,audit,lab,launchOrder,caseDraw,tool);
  await checkPlainCalculator(page,origin);
  // A downloaded review bundle resolves paper and data links locally, with no server.
  const offline = pathToFileURL(join(root,audit,"index.html")).href;
  await page.goto(offline);
  assert.equal(await page.evaluate(() => location.href),offline);
  await checkAudit(page);
  await check("offline audit",320);
  const links = await page.evaluate(() => [...document.querySelectorAll("#methods a[download]")].map(a => a.href));
  const files = ["paper.pdf","methods.md","results.json","pairs.csv","index.html","upstream.json"];
  assert.deepEqual(links.sort(),files.map(file => new URL(file,offline).href).sort());
  console.log("Verified offline audit controls and sibling downloads.");
  await checkResearchNavigation(page, origin);
  await checkKeptWork(page, origin);
  await checkPaper(page,origin,routes);
  await checkLayout(browser,origin,routes);
} finally {
  server.close();
  await browser?.close();
}
