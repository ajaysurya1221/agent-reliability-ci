// Reuse the staged calculator's existing headless driver. All pages load from
// disk and all HTTP(S) requests are blocked. No server or model API is needed.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
import {build} from "./build.mjs";

assert(process.argv[2], "Usage: node compare/browser-checks.mjs <staged directory>");
const file = path => pathToFileURL(resolve(process.argv[2], path));
const driver = file("pages/dev/cdp.mjs");
const digest = url => createHash("sha256").update(readFileSync(url)).digest("hex");
assert.equal(digest(driver), "9a18ae3d3f1d55be910f938e1686b59ccbe8bdd1705876911dee122ade573120");
const {launchChrome} = await import(driver.href);
const index = file("space/index.html");
assert.equal(digest(index), digest(file("pages/compare/index.html")));
assert.ok(readFileSync(index, "utf8") === build(), "Stage the current public page before testing");
const browser = await launchChrome();
try {
  const page = await browser.newPage();
  const requests = [];
  page.on("Network.requestWillBeSent", ({request}) => {
    if (/^https?:/.test(request.url)) requests.push(request.url);
  });
  await page.send("Network.setBlockedURLs", {urls:["http://*", "https://*"]});
  await page.goto(index.href);
  await page.evaluate(async () => { await document.fonts.ready; });
  for (const width of [320,390,768,1440]) {
    await page.setViewport({width, height:844});
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth &&
      document.querySelector("#legend").getBoundingClientRect().bottom < innerHeight));
  }
  assert.deepEqual(await page.evaluate(() => ["worse","better","same"].map(k =>
    document.querySelectorAll(".tile." + k).length)), [13,11,65]);
  await page.evaluate(() => document.querySelector(".tile").focus());
  await page.key("ArrowRight");
  await page.key("Enter");
  assert.equal(await page.evaluate(() => document.querySelector("#trialDetail tbody").rows.length),5);
  await page.key("Escape");
  await page.evaluate(() => document.querySelector("#explore").click());
  assert.equal(await page.evaluate(() => document.querySelectorAll("button.taskRow").length),24);
  await page.evaluate(() => document.querySelector("nav [data-view=replay]").click());
  assert.match(await page.evaluate(() => document.querySelector("#readout").textContent), /178 pairs.+11 losses.+10 gains.+157 ties/);
  await page.click("#earlier");
  assert.match(await page.evaluate(() => document.querySelector("#readout").textContent), /INCONCLUSIVE/);
  console.log("PASS layouts, keyboard, 89 tasks, 24 changes and both recorded looks");

  const params = await page.evaluate(() => {
    document.querySelector("nav [data-view=plan]").click();
    for (const [key,value] of Object.entries({tasks:200,differ:5,loss:10,target:90})) {
      const field = document.querySelector("#plan-" + key);
      field.value = value;
      field.dispatchEvent(new Event("input"));
    }
    return new URL(document.querySelector("#plan-calculator").href).search;
  });
  assert.equal(params, "?tasks=200&differ=5&loss=10&target=90");
  // The Space runs in an iframe. GitHub refuses to render inside that frame.
  assert.deepEqual(await page.evaluate(() => [...document.links]
    .filter(a => /^https?:$/.test(a.protocol) &&
      (a.target !== "_blank" || !a.relList.contains("noopener") || !a.relList.contains("noreferrer")))
    .map(a => a.href)), [], "External links must leave the embedded comparison open");
  assert.equal(await page.evaluate(() => document.querySelector('a[href="#main"]').target), "");
  console.log("PASS external links open separately and in-page navigation stays local");
  await page.goto(file("pages/index.html").href + params);
  assert.deepEqual(await page.evaluate(() => [
    document.querySelector("#bootFail").hidden,document.querySelector("#tasks").value,
    ...["differ","loss","target"].map(key => document.querySelector("input[name=" + key + "]:checked").value),
  ]),[true,"200","5","10","90"]);
  console.log("PASS calculator handoff into the original offline page");
  await page.goto(index.href);
  const result = await page.evaluate(async () => {
    const el = id => document.getElementById(id);
    const task = '<img src="https://example.invalid/canary">';
    const row = (id, outcome) => JSON.stringify({task_id:id, outcome}) + "\n";
    const select = (id, data) => {
      const files = new DataTransfer();
      files.items.add(new File([data],"private-canary.jsonl"));
      el(id).files = files.files;
      el(id).dispatchEvent(new Event("change"));
    };
    document.querySelector("#overview [data-action=import]").click();
    select("oldFile",row(task,"pass").repeat(2));
    select("newFile",row(task,"fail"));
    await el("openFile").onclick();
    const duplicate = el("importError").textContent;
    select("oldFile",row(task,"pass")+row("missing","pass")+row("error","error"));
    select("newFile",row(task,"fail")+row("error","fail"));
    await el("openFile").onclick();
    const incomplete = el("coverage").textContent;
    document.querySelector("nav [data-view=plan]").click();
    const tasks = el("plan-tasks").value;
    el("plan-example").click();
    return {
      duplicate, incomplete, tasks, link: el("plan-calculator").getAttribute("href"),
      injected: !!document.querySelector("img"), summary: el("printout").innerText,
      noPublicTools: el("publicTools").hidden, url: location.href,
      noVerdict: document.querySelector("nav [data-view=replay]").hidden
    };
  });
  assert.match(result.duplicate,/repeats a task/);
  assert.match(result.incomplete,/1 of 3 pairs/);
  assert.equal(result.tasks,"3");
  assert(result.noPublicTools && result.noVerdict && !result.injected && result.link === null);
  assert.equal(result.url,index.href);
  assert.doesNotMatch(result.summary,/canary|https?:/);
  assert.match(result.summary,/withheld/);
  const pdf = await page.send("Page.printToPDF");
  assert.equal(Buffer.from(pdf.data,"base64").toString("latin1").match(/\/Type\s*\/Page\b/g)?.length,1);
  assert.deepEqual(requests,[]);
  assert.deepEqual(page.consoleErrors(),[]);
  console.log("PASS private imports, redacted print page, no private URL state, no outbound requests");
} finally {
  await browser.close();
}
