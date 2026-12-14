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

async function switchExamples(page) {
  const standalone = file("offline/ARCI-Switch.html");
  assert.ok(readFileSync(standalone, "utf8") === build("switch"));
  await page.goto(standalone.href);
  assert.equal(await page.evaluate(() => document.querySelector("nav [aria-current]").dataset.view),"switch");
  await page.goto("about:blank");
  // Navigate from a different document so the initial fragment is read on boot.
  await page.goto(index.href + "#switch");
  await page.evaluate(async () => { await document.fonts.ready; });
  assert.deepEqual(await page.evaluate(() => [
    document.querySelector("#switch").hidden, document.querySelector("#sw-source").value
  ]), [false,"support"]);
  const title = () => page.evaluate(() => document.querySelector("#sw-title").innerText);
  assert.match(await title(), /Hold/i);
  assert.match(await page.evaluate(() => document.querySelector("#sw-net").innerText), /96,000/);
  assert.match(await page.evaluate(() => document.querySelector("#sw-pivot").innerText), /₹260 per failure/);
  for (const width of [320,390,768,1440]) {
    await page.setViewport({width,height:844});
    assert(await page.evaluate(() => {
      const total = document.querySelector("#sw-net").getBoundingClientRect();
      return document.documentElement.scrollWidth <= innerWidth && total.height > 0 &&
        total.top >= 0 && total.bottom <= innerHeight;
    }), "Switch first screen at " + width + "px");
  }
  const command = await page.evaluate(() => {
    document.querySelector("#sw-planning").open = true;
    const group = document.querySelector("#sw-group");
    group.value = "0";
    group.dispatchEvent(new Event("change", {bubbles:true}));
    for (const [key,value] of Object.entries({tasks:96, block:1, pass:2, loss:3, target:80, caps:"5,10,11", differ:10})) {
      const field = document.querySelector("#sw-" + key);
      field.value = value;
      field.dispatchEvent(new Event("input", {bubbles:true}));
    }
    return document.querySelector("#sw-plan .command code")?.textContent;
  });
  assert.equal(command, "arci plan change --rule interval --tasks 96 --max-rounds 5,10,11 " +
    "--differ 1/10 --loss 3/100 --block-above 1/100 --pass-below 1/50 --target-probability 4/5");
  const ci = await page.evaluate(() => {
    const cap = document.querySelector("#sw-cap");
    const empty = document.querySelector("#sw-step").textContent;
    cap.value = "11";
    cap.dispatchEvent(new Event("change"));
    document.querySelector("#sw-planning").open = false;
    document.querySelector("#sw-export").click();
    const report = document.querySelector("#briefPreview").textContent;
    document.querySelector("#brief").close();
    return {empty,report};
  });
  assert.equal(ci.empty, "");
  assert.match(ci.report, /max-rounds: '11'/);
  assert.match(ci.report, /block-above: '1\/100'/);
  const pdf = await page.send("Page.printToPDF");
  assert.ok(Buffer.from(pdf.data,"base64").length > 1000);
  assert.deepEqual(await page.evaluate(() => {
    const group = document.querySelector("#sw-group");
    group.value = "1"; // Billing breaks even at 0.2 points, below the interval grid.
    group.dispatchEvent(new Event("change", {bubbles:true}));
    return [document.querySelector("#sw-differ").value, !!document.querySelector("#sw-plan .command")];
  }),["",false]);
  const source = value => page.evaluate(value => {
    const field = document.querySelector("#sw-source");
    field.value = value;
    field.dispatchEvent(new Event("change", {bubbles:true}));
  },value);
  await source("invoices");
  assert.match(await title(), /Hold/i);
  assert.match(await page.evaluate(() => document.querySelector("#sw-advice").innerText), /must.succeed/i);
  assert(await page.evaluate(() => !!document.querySelector("#sw-rows [data-field=critical]:checked")));
  await source("coding");
  assert.match(await title(), /Test/i);
  assert.equal(await page.evaluate(() => document.querySelector("#sw-differ").value),"");
  await source("runs");
  assert.match(await title(), /Hold/i);
  assert.match(await page.evaluate(() => document.querySelector("#sw-net").innerText), /6,000 saved/);
  assert.match(await page.evaluate(() => document.querySelector("#sw-pivot").innerText), /₹80 per failure/);
  assert.match(await page.evaluate(() => document.querySelector("#sw-range").innerText), /16,500.+28,500.+197,000.+191,000/);
  await page.evaluate(() => document.querySelector("#sw-assign").open = true);
  assert.equal(await page.evaluate(() => document.querySelectorAll("#sw-mapping select").length),12);
  await page.click("#sw-next");
  assert.match(await page.evaluate(() => document.querySelector("#sw-page").innerText), /13.+24 of 89/);

  await page.goto("about:blank");
  await page.goto(index.href + "#review");
  assert(await page.evaluate(() => document.querySelector("#review").open && document.querySelector("#enquiry").open));
  const draft = await page.evaluate(() => {
    const currency = document.querySelector("#requestMoney");
    currency.value = "USD";
    currency.dispatchEvent(new Event("change", {bubbles:true}));
    return document.querySelector("#draft").textContent;
  });
  assert.match(draft,/USD|US\$200/);
  assert.doesNotMatch(draft,/96,000|arci plan change/);
  const denied = await page.evaluate(async () => {
    Object.defineProperty(navigator, "clipboard", {value:undefined, configurable:true});
    await document.querySelector("#draft button").onclick();
    return document.querySelector("#draft [role=status]").innerText;
  });
  assert.match(denied, /Not copied/);
  await page.goto("about:blank");
  console.log("PASS Switch layout, economics examples, fresh plan and private enquiry links");
}

async function switchImports(page) {
  // The preceding import had missing and errored pairs. Never price that subset.
  await page.click("nav [data-view=switch]");
  assert(await page.evaluate(() => document.querySelector("#sw-result").hidden &&
    document.querySelector("#sw-error").innerText.trim().length > 0 && !document.querySelector("#sw-error").hidden));

  await page.click("#switch [data-action=import]");
  await page.evaluate(async () => {
    const row = (id,outcome) => JSON.stringify({task_id:id + "-canary",outcome}) + "\n";
    for (const [id,data] of [["oldFile",row("a","pass")+row("b","fail")], ["newFile",row("a","fail")+row("b","pass")]]) {
      const files = new DataTransfer();
      files.items.add(new File([data],"file-canary.jsonl"));
      const field = document.getElementById(id);
      field.files = files.files;
      field.dispatchEvent(new Event("change"));
    }
    await document.querySelector("#openFile").onclick();
  });
  assert.deepEqual(await page.evaluate(() => [
    document.querySelector("#switch").hidden, document.querySelector("#sw-source").value,
    document.querySelector("#sw-differ").value
  ]),[false,"runs",""]);

  // The raw scores tie. Group A loses one task, B gains one of lower value.
  await page.evaluate(() => {
    const edit = (field,value) => {
      field.value = value;
      field.dispatchEvent(new Event(field.tagName === "SELECT" ? "change" : "input", {bubbles:true}));
    };
    document.querySelector("#sw-add").click();
    document.querySelector("#sw-assign").open = true;
    edit(document.querySelectorAll("#sw-mapping select")[1],"1");
    edit(document.querySelector("#sw-current"),"2");
    edit(document.querySelector("#sw-candidate"),"1");
    for (const i of [0,1]) {
      const field = name => document.querySelectorAll("#sw-rows [data-field=" + name + "]")[i];
      edit(field("name"),"group-canary-" + i);
      edit(field("volume"),"1000");
      edit(field("failure"),i ? "10" : "100");
    }
  });
  assert.match(await page.evaluate(() => document.querySelector("#sw-net").innerText), /88,000/);
  await page.click("#sw-export");
  assert(await page.evaluate(() => document.querySelector("#brief").open));
  const brief = await page.evaluate(async () => {
    // Inspect the actual download without writing anything to the user's disk.
    const create = URL.createObjectURL, click = HTMLAnchorElement.prototype.click;
    let content, filename;
    try {
      URL.createObjectURL = blob => { content = blob.text(); return create.call(URL,blob); };
      HTMLAnchorElement.prototype.click = function () { filename = this.download; };
      document.querySelector("#saveBrief").click();
      return {preview:document.querySelector("#briefPreview").textContent, markdown:await content, filename};
    } finally {
      URL.createObjectURL = create;
      HTMLAnchorElement.prototype.click = click;
    }
  });
  assert.match(brief.filename, /\.md$/);
  assert.match(brief.preview, /88,?000/);
  assert.match(brief.markdown, /88,?000/);
  assert.doesNotMatch(JSON.stringify(brief),/canary/i);
  assert.equal(await page.evaluate(() => location.href),index.href);
  await page.click("#brief [data-action=review]");
  assert(await page.evaluate(() => document.querySelector("#review").open &&
    !/canary|88,?000/.test(document.querySelector("#review").textContent)));
  await page.key("Escape");
  await page.click("#local [data-action=demo]");
  assert(await page.evaluate(() => document.querySelector("#local").hidden &&
    !/canary|88,?000/.test(["switch","briefPreview","switchPrint"].map(id =>
      document.getElementById(id).textContent).join(" ")) &&
    ![...document.querySelectorAll("#switch input")].some(input => input.value.includes("canary"))));
  console.log("PASS Switch incomplete coverage, local grouping, redacted Markdown and cleanup");
}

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
  await switchExamples(page);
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
  await switchImports(page);
  assert.deepEqual(requests,[]);
  assert.deepEqual(page.consoleErrors(),[]);
  console.log("PASS private imports, redacted print page, no private URL state, no outbound requests");
} finally {
  await browser.close();
}
