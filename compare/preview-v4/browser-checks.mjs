// Reuse the same hash-pinned, project-owned Chrome driver as compare/browser-checks.mjs.
import assert from "node:assert/strict";
import {mkdirSync, readFileSync, writeFileSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
import {digest, selection} from "./selection.mjs";
import {evidence as reviewed, render} from "./evidence.mjs";
import {prepare} from "../calculator.mjs";

const onlyEvidence = process.argv[2] === "--evidence-only";
const args = process.argv.slice(onlyEvidence ? 3 : 2);
assert(onlyEvidence ? args.length === 3 : [2,3].includes(args.length),
  "Usage: node browser-checks.mjs [--evidence-only] <preview> <pinned cdp.mjs> <research checkout or optional screenshot directory>");
const [preview, driver] = args;
const images = onlyEvidence ? undefined : args[2];
const file = path => pathToFileURL(resolve(preview, "site", path)).href;
assert.equal(digest(readFileSync(driver)), "9a18ae3d3f1d55be910f938e1686b59ccbe8bdd1705876911dee122ade573120");
const evidence = "evidence/low-disagreement/index.html";
if (onlyEvidence) {
  // CI has the pinned source bytes for selection, but no production snapshot.
  const data = selection(args[2]);
  assert.deepEqual(data, reviewed(), "Preview differs from pinned PR #97 selection");
  const site = resolve(prepare(preview), "site");
  const folder = resolve(site, "evidence/low-disagreement");
  mkdirSync(folder, {recursive:true});
  writeFileSync(resolve(site, evidence), render(data), {flag:"wx"});
  writeFileSync(resolve(folder, "selection-v1.json"), JSON.stringify(data, null, 2) + "\n", {flag:"wx"});
  // Local placeholder for the captured favicon. Never put this in a public stage.
  writeFileSync(resolve(site, "favicon.png"), readFileSync(new URL("../social-card.png", import.meta.url)), {flag:"wx"});
} else if (images) prepare(images);
const {launchChrome} = await import(pathToFileURL(resolve(driver)).href);
const browser = await launchChrome();
const inventory = JSON.parse(readFileSync(new URL("baseline-v1.json", import.meta.url)));
try {
  const page = await browser.newPage();
  const external = [];
  page.on("Network.requestWillBeSent", ({request}) => {
    if (/^https?:/.test(request.url)) external.push(request.url);
  });
  await page.send("Network.setBlockedURLs", {urls:["http://*", "https://*"]});
  const visible = table => page.evaluate(id => document.querySelectorAll(id + " tbody tr:not([hidden])").length, table);
  const shot = async name => {
    if (images) await page.screenshot({path: resolve(images, name + ".png")});
  };
  for (const width of [1280,390,320,850]) {
    await page.setViewport({width,height:844,mobile:width < 600});
    const paths = !onlyEvidence && [1280,390].includes(width) ? [...Object.keys(inventory).filter(p => p.endsWith(".html")), "404.html", evidence] : [evidence];
    for (const path of paths) {
      page.clearLogs();
      await page.goto(file(path));
      await page.frames(2);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, path + " overflows at " + width);
      assert.equal(await page.evaluate(() => [...document.images].every(img => !img.complete || img.naturalWidth > 0)), true, "Broken image " + path);
      assert.deepEqual(page.consoleErrors(), []);
      assert.deepEqual(external, []);
      if (path === "case-studies/terminal-bench/index.html") await shot("reference-" + width);
      if (["index.html","switch/index.html","plan/index.html"].includes(path)) {
        const active = path === "index.html" ? "overview" : path.split("/")[0];
        assert.equal(await page.evaluate(() => document.querySelector("nav [aria-current=page]")?.dataset.view), active);
        assert(await page.evaluate(() => document.getElementById("release-guide").offsetHeight > 0));
        await page.click("#release-guide summary");
        assert(await page.evaluate(() => document.getElementById("release-guide").open));
        await shot(active + "-" + width);
        assert.equal(await page.evaluate(() => document.querySelector('a[href*="evidence/low-disagreement"]')?.href), file(evidence));
      }
    }
    assert.equal(await page.evaluate(() => document.querySelector("h1").textContent), "When agents rarely disagree");
    assert.equal(await visible("#laws"), 24);
    assert.equal(await visible("#panel-table"), 9);
    assert.equal(await visible("#diagnostic"), 24);
    await shot("evidence-" + width);
    await page.click("#comparison summary");
    await page.evaluate(() => {
      const workload = document.getElementById("workload");
      workload.value = "Embedded";
      workload.dispatchEvent(new Event("change"));
    });
    assert.deepEqual(await page.evaluate(() =>
      [...document.querySelectorAll("#breakdown tbody:not([hidden]) tr:nth-child(2) td")]
        .map(td => td.textContent)), ["40.674%","0.016%","59.310%","0.000%","16.106"]);
    await page.click("#comparison summary");
    await page.click(".cta");
    await page.frames();
    assert.equal(await page.evaluate(() => location.hash), "#explore");
    const choose = (id, value) => page.evaluate((id, value) => {
      const input = document.getElementById(id);
      input.value = value;
      input.dispatchEvent(new Event("change", {bubbles:true}));
    }, id, value);
    for (const [id,val] of Object.entries({population:"D", tasks:"200", margin:"2", loss:"0.75"})) await choose(id,val);
    assert.equal(await visible("#laws"), 1);
    assert.equal(await visible("#diagnostic"), 1);
    const row = table => page.evaluate(table => Array.from(document.querySelector(table + " tbody tr:not([hidden])").cells, td => td.textContent), table);
    assert.deepEqual(await row("#laws"), ["D / 200 / 2 / 0.75×","31.083","36.486","28.736","20.972","12.618"]);
    assert.deepEqual((await row("#diagnostic")).slice(1,5), ["36.075", "23.055", "3.420", "1.565"]);
    await shot("filtered-" + width);
    await page.evaluate(() => document.getElementById("calibration").scrollIntoView());
    await page.frames();
    await shot("calibration-" + width);
    for (const metric of ["errors","wrong","inconclusive","launches","ceiling"]) {
      await choose("metric", metric);
      assert.equal(await page.evaluate(() => document.getElementById("metric").value), metric);
      const entries = await row("#laws");
      assert(entries.every(text => text !== "undefined" && text !== ""));
      if (metric === "launches") assert.deepEqual(entries.slice(1,3), ["22.340","20.000"]);
      if (metric === "ceiling") assert.deepEqual(entries.slice(1,3), ["79.3","—"]);
    }
    await page.evaluate(() => document.getElementById("reset").focus());
    await page.key("Enter");
    assert.equal(await visible("#laws"),24);
    assert.equal(await visible("#diagnostic"),24);
    assert.equal(await page.evaluate(() => document.getElementById("metric").value), "correct");
    assert.deepEqual(page.consoleErrors(), []);
    assert.deepEqual(external, []);
    console.log("Verified " + paths.length + " pages at " + width + "px with no HTTP requests");
  }
  await page.setJavaScriptEnabled(false);
  await page.goto(file(evidence));
  assert.equal(await visible("#laws"),24);
  assert.equal(await visible("#diagnostic"),24);
  assert.deepEqual(page.consoleErrors(), []);
  assert.deepEqual(external, []);
  console.log("Static tables verified without JavaScript");
} finally {
  await browser.close();
}
