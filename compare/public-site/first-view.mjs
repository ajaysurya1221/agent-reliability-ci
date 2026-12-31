// The Switch and Plan pages open on a finished example. first-view.json holds that answer as the page's own
// script draws it, so the reader sees it at once and nothing moves when the script starts.
//   node compare/public-site/first-view.mjs --write
// Run it after a change to the example, to its markup or to the script that draws it.
import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import {mkdtempSync, readFileSync, rmSync, writeFileSync} from "node:fs";
import {createServer} from "node:http";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {fileURLToPath} from "node:url";
import {launchChrome} from "./driver.mjs";
import {hash} from "./shell.mjs";
import {element} from "./tool.mjs";

const parts = {"/switch/":["#sw-origin", "#sw-result"], "/plan/":[".quick-out"]};
export const views = JSON.parse(readFileSync(new URL("first-view.json", import.meta.url), "utf8"));

// What the script drew on the open page, by selector.
export const drawnView = (page, route) => page.evaluate(selectors => Object.fromEntries(selectors.map(selector => {
  const box = document.querySelector(selector);
  return [selector, {names:box.className, inside:box.innerHTML}];
})), parts[route] ?? []);

if (process.argv[1]?.endsWith("first-view.mjs")) {
  assert(process.argv[2] === "--write" && process.argv.length === 3, "Usage: node compare/public-site/first-view.mjs --write");
  // The pages as they are without a finished example. What the script draws there is all that counts.
  const folder = mkdtempSync(join(tmpdir(), "arci-first-view-"));
  execFileSync(process.execPath, [fileURLToPath(new URL("build.mjs", import.meta.url)), folder, "--bare"]);
  const html = route => readFileSync(join(folder, route, "index.html"), "utf8");
  const server = createServer((request, response) => response.writeHead(200, {"content-type":"text/html; charset=utf-8"})
    .end(parts[request.url] ? html(request.url) : ""));
  await new Promise(done => server.listen(0, "127.0.0.1", done));
  const browser = await launchChrome({headless:true}), found = {};
  try {
    for (const route of Object.keys(parts)) {
      const page = await browser.newPage();
      await page.goto("http://127.0.0.1:" + server.address().port + route);
      assert.deepEqual(page.consoleErrors(), []);
      // "from" lets the build see when the markup under the answer has changed.
      found[route] = Object.fromEntries(Object.entries(await drawnView(page, route)).map(([selector, view]) =>
        [selector, {from:hash(element(html(route), selector)[0]), ...view}]));
    }
    writeFileSync(new URL("first-view.json", import.meta.url), JSON.stringify(found, null, 1) + "\n");
    console.log("Wrote first-view.json");
  } finally {
    await browser.close();
    server.close();
    rmSync(folder, {recursive:true});
  }
}
