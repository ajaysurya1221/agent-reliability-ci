// Exercise the exact public HTML on loopback. Never import code from the staged site.
import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import {createHash} from "node:crypto";
import {once} from "node:events";
import {readFileSync} from "node:fs";
import {createServer} from "node:http";
import {join} from "node:path";
import {pathToFileURL} from "node:url";
import {checkPublication} from "./audit-checks.mjs";

assert.equal(process.argv.length, 3, "Usage: node compare/public-site/browser-checks.mjs <staged-site>");
const root = process.argv[2];
const inventory = JSON.parse(readFileSync(new URL("../preview-v4/baseline-v1.json", import.meta.url)));
const lab = "/research/";
const audit = lab + "agent-evaluation-audit/";
const evidence = "/evidence/low-disagreement/";
const routes = Object.keys(inventory).filter(name => name.endsWith("index.html"))
  .map(name => "/" + name.replace(/index\.html$/, "")).concat(evidence, lab, audit);
const html = new Map(routes.map(route => [route, readFileSync(join(root, route, "index.html"))]));
const icon = readFileSync(join(root, "favicon.png"));
const results = checkPublication(join(root,audit));
const article = html.get(audit).toString("utf8").split("<script>")[0];
assert(article.includes("180 pairs less than two points apart") && article.includes("Pairs share submissions."));
assert.equal([...article.matchAll(/data-task="/g)].length,89,"Missing initial no-JavaScript task scores");
assert(article.includes("25 / 72") && article.includes("1,277 / 2,556"),"Missing no-JavaScript replay counts");
assert.equal(readFileSync(join(root,audit,"pairs.csv"),"utf8").trimEnd().split("\n").length,2557);
assert(article.includes("27,197 selected attempts") && article.includes('href="upstream.json"'));
assert.equal(JSON.parse(readFileSync(join(root,audit,"upstream.json"))).grade_and_timeout_matches,32803);
assert(readFileSync(join(root,audit,"paper.pdf")).subarray(0,5).equals(Buffer.from("%PDF-")));
assert(readFileSync(join(root,"sitemap.xml"),"utf8").includes("https://arcievals.com"+audit));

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
      document.querySelector("#comparison").textContent.includes("24 of 89") &&
      !document.querySelector("#submission") &&
      document.querySelector("#signals").textContent.includes("6 / 72");
  }));
  assert.deepEqual(await replay(),[counts(results.pairs.replays["10pt"].default_tolerance),
    counts(results.aa.sequential["10pt"].default_tolerance)]);
  assert.equal(await count(),89);
  await set("taskFilter","changed");
  assert.equal(await count(),24);
  await page.evaluate(() => document.querySelector("[data-task]").focus());
  await page.key("ArrowRight");
  assert(await page.evaluate(() => document.activeElement===document.querySelectorAll("[data-task]")[1] &&
    document.activeElement.getAttribute("aria-pressed")==="true" &&
    document.activeElement.getAttribute("aria-label")===document.querySelector("#taskReadout").textContent));
  await set("taskFilter","errors");
  assert.equal(await count(),0);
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
  assert.match(await page.evaluate(() => document.getElementById("replay").textContent),/INCONCLUSIVE\s+through round 1/);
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
    const names = ["forge-opus-4.6.jsonl","forge-gpt-5.4.jsonl"];
    return example.open && command.offsetHeight > 0 && version &&
      command.textContent.includes("arci audit --baseline " + names[0] + " --candidate " + names[1]) &&
      names.every(name => [...example.querySelectorAll("a")].some(link =>
        link.href === "https://raw.githubusercontent.com/ajaysurya1221/agent-reliability-ci/v" +
          version + "/examples/terminal_bench/" + name));
  }), "Expected the released CLI command and matching input files");
  await page.click("#methods details summary");
}

// Same pinned driver and disposable Chrome profile as compare/browser-checks.mjs.
const driver = execFileSync("git", ["show", "e6128e197d66edfaae823a00af3dce7919d8cc77:dev/cdp.mjs"], {
  cwd: new URL("../../", import.meta.url), windowsHide: true,
  env: {...process.env, GIT_NO_LAZY_FETCH:"1", GIT_NO_REPLACE_OBJECTS:"1"}
});
assert.equal(createHash("sha256").update(driver).digest("hex"),
  "9a18ae3d3f1d55be910f938e1686b59ccbe8bdd1705876911dee122ade573120");
const {launchChrome} = await import("data:text/javascript;base64," + driver.toString("base64"));

function metadata(page) {
  return page.evaluate(() => ({
    title: document.title,
    canonical: document.querySelector('link[rel="canonical"]').href,
    description: document.querySelector('meta[name="description"]').content,
    openGraph: ["url","title","description"].map(name =>
      document.querySelector('meta[property="og:' + name + '"]').content)
  }));
}

async function compare(page, visited) {
  assert(await page.evaluate(() => document.querySelector(".feature")?.offsetHeight > 0 &&
    document.querySelector(".studyLead a")?.getAttribute("href") === "/research/"));
  assert(await page.evaluate(() => {
    const primary = document.querySelector("#overview .comparison .actions button");
    const source = document.querySelectorAll('header a[href="https://github.com/ajaysurya1221/agent-reliability-ci"]');
    return source.length === 1 && primary?.id === "explore" && primary.classList.contains("primary") &&
      primary.textContent.includes("24 changed tasks") && !document.querySelector("dialog[open]");
  }), "The public example should open directly without a prompt");
  await page.click("#explore");
  assert.equal(await page.evaluate(() => document.activeElement.id), "investigation");
  assert.equal(await page.evaluate(() => document.querySelectorAll("#invRows tr").length), 3);
  await page.click("#invList");
  assert.equal(await page.evaluate(() => document.querySelectorAll("#invRows tr").length), 18);
  // The public case study must not look like a finding about someone's import.
  assert(await page.evaluate(async () => {
    document.querySelector("#overview [data-action=import]").click();
    for (const [id, outcome] of [["oldFile","pass"], ["newFile","fail"]]) {
      const data = new DataTransfer();
      data.items.add(new File([JSON.stringify({task_id:"example", outcome})], "sample.jsonl"));
      const field = document.getElementById(id);
      field.files = data.files;
      field.dispatchEvent(new Event("change"));
    }
    await document.getElementById("openFile").onclick();
    return !document.getElementById("local").hidden && document.querySelector(".feature").offsetHeight === 0 &&
      document.querySelector(".studyLead").offsetHeight === 0;
  }), "Public example should be hidden in a local comparison");
  // Walk the in-app links with a private session open. Public metadata must
  // match direct visits, and loading a new document would lose the session.
  for (const [view, route] of [["switch","/switch/"], ["plan","/plan/"], ["overview","/"]]) {
    await page.click("nav a[data-view=" + view + "]");
    assert.deepEqual(await page.evaluate(() => [
      location.pathname + location.search + location.hash,
      document.querySelector("nav [aria-current=page]")?.dataset.view,
      document.getElementById("local").hidden,
      document.querySelector('a[href*="/evidence/low-disagreement/"]')?.getAttribute("href")
    ]), [route, view, false, evidence]);
    visited.set(route, await metadata(page));
  }
}

async function recorded(page, origin) {
  const state = () => page.evaluate(() => ["step","verdict","block","pass","pairs"].map(id =>
    document.getElementById(id).textContent));
  assert.deepEqual(await state(), ["11","BLOCK","57.37","0.00351","66"]);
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
  assert.deepEqual(await state(), ["10","CONTINUE","35.98","0.00559","60"]);
  await page.evaluate(() => document.getElementById("next").focus());
  await page.key("Enter");
  assert(await page.evaluate(() => document.activeElement.id === "round" &&
    document.activeElement.getAttribute("aria-valuetext").includes("BLOCK score 57.37, PASS score 0.00351")));
  await page.click('[data-run="1"]');
  assert.deepEqual(await state(), ["20","INCONCLUSIVE","0.0426","33.55","120"]);
  assert.equal(await page.evaluate(() => location.search), "?run=v1-v2&round=20");
  await page.evaluate(() => {
    const slider = document.getElementById("round");
    slider.value = "1";
    slider.dispatchEvent(new Event("input"));
  });
  assert.deepEqual(await state(), ["1","CONTINUE","0.81","1.28","6"]);
  await page.goto(origin + lab + "?run=v1-v3&round=9");
  assert.deepEqual(await state(), ["9","CONTINUE","22.72","0.00891","54"]);
  await page.goto(origin + lab + "?run=missing&round=22");
  assert.deepEqual(await state(), ["11","BLOCK","57.37","0.00351","66"]);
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
}

const server = createServer(({url}, response) => {
  url = url.split("?", 1)[0];
  if (url === "/favicon.png") return response.writeHead(200, {"Content-Type":"image/png"}).end(icon);
  if (!html.has(url)) return response.writeHead(404).end();
  response.writeHead(200, {"Content-Type":"text/html; charset=utf-8"}).end(html.get(url));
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
  for (const width of [1280, 390, 320]) {
    const direct = new Map(), visited = new Map();
    await page.setViewport({width, height:844, mobile:width < 600});
    for (const route of routes) {
      await page.goto(origin + route);
      assert.equal(await page.evaluate(() => location.href), origin + route);
      assert(await page.evaluate(() => document.querySelector("h1") &&
        !!document.querySelector('meta[http-equiv="Content-Security-Policy"]')), route);
      await check(route, width);
      assert(await page.evaluate(isAudit => {
        if (isAudit) return document.querySelector("footer").textContent.includes("Maintained by Ajay Surya Senthilrajan");
        const link = document.querySelector('footer a[href="https://github.com/ajaysurya1221"]');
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
      assert(await page.evaluate(() => document.querySelectorAll('header nav a[href="/research/"]').length === 1));
      if (route === "/" || route === "/case-studies/terminal-bench/") {
        const matrix = await page.evaluate(() => {
          const rows = Array.from(document.querySelectorAll(".attempts tbody tr"));
          if (rows.some(row => row.cells.length !== 3)) return false;
          const scores = Array.from(document.querySelectorAll(".attempts td"));
          return scores.every(cell => cell.querySelectorAll("i").length === 5 &&
            cell.querySelector("b").textContent === cell.querySelectorAll("i.pass").length + "/5" &&
            cell.scrollWidth <= cell.clientWidth + 1) ? rows.length : false;
        });
        assert.equal(matrix, route === "/" ? 2 : 7, "Task display at " + width);
      }
      if (route === lab) {
        assert(await page.evaluate(() => !!document.querySelector('main a[href="/research/agent-evaluation-audit/"]')));
        await recorded(page, origin);
        await check(route, width);
      }
      if (route === audit) {
        await checkAudit(page);
        await check(route,width);
      }
      direct.set(route, await metadata(page));
      if (route === "/" || route === evidence) {
        if (route === "/") await compare(page, visited);
        else await explore(page);
        await check(route, width);
      }
    }
    for (const [route, state] of visited) assert.deepEqual(state, direct.get(route), "Metadata changed for " + route);
    for (const fragment of ["written", "review", "memo"]) {
      await page.goto(origin + "/#" + fragment);
      await check(fragment, width);
      assert(await page.evaluate(() => document.getElementById("paper").offsetHeight > 0 &&
        document.getElementById("sample").offsetWidth > 0 && !document.querySelector("dialog[open]")),
        "Expected the public worked example for #" + fragment);
    }
    console.log("Verified " + routes.length + " public routes, Compare and evidence controls at " + width + "px");
  }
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
} finally {
  server.close();
  await browser?.close();
}
