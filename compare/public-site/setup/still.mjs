// The pages setup/ and real-test/ hold in still.json what their scripts write and draw first. So a page reads the same,
// and is as high, before its script runs or without one. This file fills it in, and writes it again:
//   node compare/public-site/setup/still.mjs --write
// Run that after a change to the page.html or page.js of either page, to home/rule.js or to the recording.
import assert from "node:assert/strict";
import {writeFileSync} from "node:fs";
import {read} from "../shell.mjs";

// The template of a page with the finished first view in its empty places.
export function filled(name, still = JSON.parse(read(name + "/still.json"))) {
  let html = read(name + "/page.html");
  for (const [id, {inside, look = ""}] of Object.entries(still)) {
    const place = new RegExp(`(<(\\w+)\\b[^>]*\\bid="${id}"[^>]*)></\\2>`);
    assert.equal(html.match(new RegExp(place, "g"))?.length, 1, "One empty place for #" + id + " in " + name);
    html = html.replace(place, (_, open, tag) => `${open}${look}>${inside}</${tag}>`);
  }
  return html;
}

// The texts by element, and the pictures. A picture is drawn twice: for a wide window and, upright or narrow, for a phone.
const pages = {
  setup:{texts:["cmd", "must", "here", "feas", "cost"], pictures:["plan", "s1", "s2", "s3"]},
  "real-test":{texts:["about", "lnote", "big", "why", "dots", "count", "reason", "ask", "cond", "ot", "ol", "nt", "nl"], pictures:["fan"],
    place:{wide:"xMaxYMid slice", slim:"xMidYMin meet"}}
};
const sizes = {wide:{width:1440, height:800}, slim:{width:390, height:844, mobile:true}};

// What the page at this address has drawn, in the shape of still.json.
export async function drawn(page, address, name) {
  const {texts, pictures, place} = pages[name], still = {};
  await page.emulate({reducedMotion:"reduce"});
  for (const [size, view] of Object.entries(sizes)) {
    await page.setViewport(view);
    await page.goto(address);
    await page.waitFor(() => document.querySelector("[data-drawn]").dataset.drawn === innerWidth + "x" + innerHeight, {timeoutMs:20000});
    await page.evaluate(() => document.fonts.ready.then(() => new Promise(done => setTimeout(done, 300))));
    if (size === "wide") Object.assign(still, await page.evaluate(texts => Object.fromEntries(texts.map(id => {
      const own = document.getElementById(id), style = own.getAttribute("style"), copy = own.cloneNode(true);
      // Someone can select and copy plain text, but not the text of a field.
      for (const field of copy.querySelectorAll("input")) field.outerHTML = "<b>" + field.value + "</b>";
      return [id, {inside:copy.innerHTML, ...style && {look:` style="${style}"`}}];
    })), texts));
    const drawings = await page.evaluate((pictures, size, place) => pictures.map(id => {
      const own = document.getElementById(id), box = own.getBoundingClientRect();
      return `<svg class="${size}" viewBox="0 0 ${Math.round(box.width)} ${Math.round(box.height)}"${place ? ` preserveAspectRatio="${place}"` : ""}>${own.innerHTML.replace(/ id="\w+"/g, "")}</svg>`;
    }), pictures, size, place?.[size]);
    pictures.forEach((id, i) => { (still[id] ??= {inside:""}).inside += drawings[i]; });
  }
  return still;
}

// The picture is the same. Not every computer draws letters equally wide, so a word at the edge may stand up to 2 px elsewhere.
export function checkDrawn(now, saved) {
  const moved = /translate\((-?[\d.]+)px, (-?[\d.]+)px\)/g, places = still => [...JSON.stringify(still).matchAll(moved)].map(([, x, y]) => [+x, +y]);
  const without = still => JSON.parse(JSON.stringify(still).replace(moved, "translate()")), old = places(saved);
  assert.deepEqual(without(now), without(saved), "Run setup/still.mjs --write: the first view is out of date");
  for (const [i, place] of places(now).entries())
    assert(place.every((at, k) => Math.abs(at - old[i][k]) <= 2), `Run setup/still.mjs --write: a word stands at ${place} and not at ${old[i]}`);
}

// Nothing on a page may move when its script starts. Scripts are off for the first look, and the page is told that one will run.
export async function checkSteady(page, address) {
  const places = () => page.evaluate(() => document.fonts.ready.then(() => [...document.querySelectorAll("main :is(h1, h2, h3, details, canvas, input, [id]:not(svg *, noscript *)), footer")]
    .filter(e => e.checkVisibility()).map(e => [e.id || e.textContent.trim().slice(0, 30) || e.localName, Math.round(e.getBoundingClientRect().top + scrollY)])));
  await page.goto("about:blank"); // without the choices of an earlier visit
  await page.setJavaScriptEnabled(false);
  let before;
  try {
    await page.goto(address);
    await page.evaluate(() => {
      document.documentElement.classList.add("js");
      for (const e of document.querySelectorAll("noscript")) e.remove();
    });
    before = await places();
  } finally {
    await page.setJavaScriptEnabled(true);
  }
  await page.goto(address);
  await page.waitFor(() => document.querySelector("[data-drawn]").dataset.drawn === innerWidth + "x" + innerHeight, {timeoutMs:20000});
  const after = new Map(await places());
  const moved = before.filter(([name, top]) => after.has(name) && Math.abs(after.get(name) - top) > 1).map(([name, top]) => [name, top, after.get(name)]);
  assert(before.length > 20, "Too few parts to compare");
  assert.deepEqual(moved, [], "The script moves parts of " + address);
}

async function write() {
  const {launchChrome} = await import("../driver.mjs"), {setupPage} = await import("./page.mjs"), {realTestPage} = await import("../real-test/page.mjs");
  const browser = await launchChrome({args:["--host-resolver-rules=MAP * ~NOTFOUND"]});
  try {
    for (const [name, make] of Object.entries({setup:setupPage, "real-test":realTestPage})) {
      const page = await browser.newPage();
      const still = await drawn(page, "data:text/html;charset=utf-8;base64," + Buffer.from(make({})).toString("base64"), name);
      assert.deepEqual(page.consoleErrors(), []);
      const text = JSON.stringify(still, null, 1) + "\n";
      writeFileSync(new URL("../" + name + "/still.json", import.meta.url), text);
      console.log("Wrote " + name + "/still.json: " + text.length);
    }
  } finally {
    await browser.close();
  }
}
if (process.argv[1]?.endsWith("setup/still.mjs")) {
  assert.equal(process.argv[2], "--write", "Usage: node compare/public-site/setup/still.mjs --write");
  write();
}
