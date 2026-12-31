// The Switch and Plan pages open on a finished example. first-view.json holds that answer as the page's own
// script draws it, so the reader sees it at once and nothing moves when the script starts.
//   node compare/public-site/first-view.mjs --write <built site>
// Run it on a built site after a change to the example or to the script that draws it. Then build again.
import assert from "node:assert/strict";
import {readFileSync, writeFileSync} from "node:fs";
import {createServer} from "node:http";
import {join} from "node:path";
import {launchChrome} from "./driver.mjs";

const parts = {"/switch/":["#sw-origin", "#sw-result"], "/plan/":[".quick-out"]};
export const views = JSON.parse(readFileSync(new URL("first-view.json", import.meta.url), "utf8"));

// What the script drew on the open page, by selector.
export const drawnView = (page, route) => page.evaluate(selectors => Object.fromEntries(selectors.map(selector => {
  const box = document.querySelector(selector);
  return [selector, {names:box.className, inside:box.innerHTML}];
})), parts[route] ?? []);

if (process.argv[1]?.endsWith("first-view.mjs")) {
  const folder = process.argv[3];
  assert(process.argv[2] === "--write" && folder, "Usage: node compare/public-site/first-view.mjs --write <built site>");
  const server = createServer((request, response) => response.writeHead(200, {"content-type":"text/html; charset=utf-8"})
    .end(parts[request.url] ? readFileSync(join(folder, request.url, "index.html")) : ""));
  await new Promise(done => server.listen(0, "127.0.0.1", done));
  const browser = await launchChrome({headless:true}), found = {};
  try {
    for (const route of Object.keys(parts)) {
      const page = await browser.newPage();
      await page.goto("http://127.0.0.1:" + server.address().port + route);
      assert.deepEqual(page.consoleErrors(), []);
      found[route] = await drawnView(page, route);
    }
    writeFileSync(new URL("first-view.json", import.meta.url), JSON.stringify(found, null, 1) + "\n");
    console.log("Wrote first-view.json");
  } finally {
    await browser.close();
    server.close();
  }
}
