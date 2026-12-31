// Writes still.json: the finished first view of the home page, as its own script draws it.
//   node compare/public-site/home/still.mjs --write
// Run it after a change to page.html, page.js, rule.js or the recording.
import assert from "node:assert/strict";
import {writeFileSync} from "node:fs";
import {launchChrome} from "../driver.mjs";
import {homePage} from "./home.mjs";

const texts = ["about", "lnote", "big", "why", "dots", "reason", "ask", "cond", "ot", "nt", "ol", "nl", "count", "tool", "cmd", "must", "here", "cost", "feas"];
// What the script wrote, by element. The two drawings also need the size they were drawn at.
export const drawn = page => page.evaluate(texts => {
  const at = id => document.getElementById(id), out = Object.fromEntries(texts.map(id => [id, {inside:at(id).innerHTML}]));
  const box = at("fan").getBoundingClientRect(), small = at("pl");
  out.fan = {inside:at("fan").innerHTML, box:` viewBox="0 0 ${Math.round(box.width)} ${Math.round(box.height)}" preserveAspectRatio="xMaxYMid slice"`};
  out.plan = {inside:at("plan").innerHTML, box:` viewBox="0 0 ${small.clientWidth} ${small.clientHeight}"`};
  return out;
}, texts);

if (process.argv[1]?.endsWith("still.mjs")) {
  assert.equal(process.argv[2], "--write", "Usage: node compare/public-site/home/still.mjs --write");
  const browser = await launchChrome({args:["--host-resolver-rules=MAP * ~NOTFOUND"]});
  try {
    const page = await browser.newPage();
    await page.setViewport({width:1440, height:800, dpr:1});
    await page.emulate({reducedMotion:"reduce"});
    const html = homePage({}).replace(/<meta http-equiv="Content-Security-Policy"[^>]*>/, "").replace(/<script>\n\(function \(root\)[\s\S]*?<\/script>/, "<script>document.documentElement.className = 'js'</script>");
    await page.goto("data:text/html;charset=utf-8;base64," + Buffer.from(html).toString("base64"));
    await page.waitFor(() => document.getElementById("stage").dataset.drawn);
    await page.evaluate(() => document.fonts.ready.then(() => new Promise(done => setTimeout(done, 300))));
    assert.deepEqual(page.consoleErrors(), []);
    const still = await drawn(page);
    writeFileSync(new URL("still.json", import.meta.url), JSON.stringify(still, null, 1) + "\n");
    console.log("Wrote still.json:", Object.entries(still).map(([id, {inside}]) => id + " " + inside.length).join(", "));
  } finally {
    await browser.close();
  }
}
