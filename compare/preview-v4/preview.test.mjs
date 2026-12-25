import assert from "node:assert/strict";
import {test} from "node:test";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {fileURLToPath} from "node:url";
import {checkPage, overlay, build} from "./preview.mjs";
import {evidence, render, claimReview} from "./evidence.mjs";
import {reconcile} from "./reconcile.mjs";

test("selection evidence retains admissions, full denominators and all costs", () => {
  const data = evidence();
  assert.equal(data.source.round, 6738372);
  assert.equal(data.source.pins["evidence/result.json"],
    "7031f9e51d77b027de592ec4a5290ab2dae1c2dcb23a2bc1d4abd324355bb087");
  assert.deepEqual(data.totals, {
    admitted:1002496, launches:18712496, maxLaunches:41, prefixExcess:0, windowExcess:60
  });
  assert.equal(data.panels.length,9);
  assert.equal(data.panels.reduce((n, row) => n + row.admitted, 0), data.totals.admitted);
  assert.equal(data.panels.reduce((n, row) => n + row.decisions.hybrid.launches, 0), data.totals.launches);
  const embedded = data.panels.find(panel => panel.name === "Embedded");
  assert.equal(embedded.admitted,60416);
  assert.equal(embedded.scored,6144);
  assert.equal(embedded.decisions.hybrid.launches,973066);
  for (const row of data.panels) {
    for (const {correct, wrong, errors} of Object.values(row.decisions)) {
      assert(correct + wrong + errors <= row.scored);
    }
    assert.equal(row.decisions.K10.launches, 20 * row.admitted);
  }
  for (const [id, totals] of Object.entries(data.panels[0].decisions)) {
    for (const [key, n] of Object.entries(totals)) {
      assert.equal(data.laws.reduce((sum, row) => sum + row.decisions[id][key], 0), n);
    }
  }
});

test("all dedicated settings and all losses stay visible beside the separate sensitivity analysis", () => {
  const {laws,development} = evidence();
  assert.equal(development.drawsPerSplit, 20000);
  assert.equal(laws.length,24);
  assert.equal(new Set(laws.map(p => [p.population,p.tasks,p.margin,p.loss].join("/"))).size, 24);
  assert.equal(laws.filter(p => p.decisions.hybrid.launches > p.scored * 20).length, 11);
  const html = render();
  assert.equal((html.match(/<tr data-population/g) || []).length,24);
  assert.equal((html.match(/<tbody data-panel/g) || []).length,9);
  for (const value of ["−4.10","5.40 points","5.15 in population B","−2.20","11 of 24 false PASS",
    "12 of 24 false BLOCK","11 of 24 settings","26.393", "20K + 60", "Selection only.",
    "Bellman caps each campaign at 41", "1,084 individual mean-cost bounds",
    "single look after 20 launches", "thresholds were fitted separately for each setting"]) {
    assert(html.includes(value), value);
  }
  assert(!html.includes("{{"));
  assert(claimReview().includes(html.match(/<p class="lede">(.+?)<\/p>/)[1]));
  assert(claimReview().includes("27.89% against 30.09%"));
});

test("reject changed or promoted data and accidental extra fields", () => {
  for (const edit of [
    d => { d.qualified = true; }, d => { d.live_authorized = true; }, d => { d.release = true; },
    d => { d.laws.pop(); }, d => { d.panels[0].decisions.hybrid.correct++; },
    d => { d.source.private = "/private"; }, d => { d.development.drawsPerSplit = 10000; }
  ]) {
    const changed = evidence();
    edit(changed);
    assert.throws(() => render(changed), /Review a new evidence version/);
    assert.throws(() => claimReview(changed), /Review a new evidence version/);
  }
});

test("preview preserves privacy and rejects a changed script or external request", () => {
  const html = render();
  checkPage(html);
  assert(html.includes("noindex,nofollow,noarchive"));
  assert(!html.includes("unsafe-inline"));
  const css = html.match(/<style>([\s\S]*?)<\/style>/)[1];
  assert(html.includes("style-src 'sha256-" + createHash("sha256").update(css).digest("base64") + "'"));
  assert.throws(() => checkPage(html.replace("<script>","<script>1;")), /Unpinned/);
  assert.throws(() => checkPage(html.replace("<script>",'<script src="https://invalid/">')), /External script/);
  assert.throws(() => checkPage(html.replace("connect-src 'none'", "connect-src *")));
  assert.throws(() => overlay("index.html", html), /Inspect changed guide section/);
  assert.throws(() => overlay("404", html.replace("<main", '<a href="/new/">New</a><main')), /Uncaptured link/);
  assert.throws(() => build("missing", "."), /new preview path/);
});

test("source reconciliation rejects duplicate routes and missing headers before reading files", () => {
  const missing = {origin:"https://arcievals.com",requests:[]};
  assert.throws(() => reconcile("missing", missing), /Missing response/);
  const incomplete = {route:"/404",status:200,headers:{}};
  missing.requests.push(incomplete);
  assert.throws(() => reconcile("missing", missing), /Header mismatch/);
  missing.requests.push(incomplete);
  assert.throws(() => reconcile("missing", missing), /Duplicate route/);
});

test("aggregate JSON includes no raw fixtures, task IDs, seeds or local paths", () => {
  const data = JSON.stringify(evidence());
  assert.doesNotMatch(data, /seed|api[_-]?key|credential|token|task_id|https?:|users[\\/]|file:|<script/i);
  assert.equal(evidence().release, false);
  const pins = JSON.parse(readFileSync(fileURLToPath(new URL("baseline-v1.json", import.meta.url))));
  assert.equal(Object.keys(pins).filter(file => file.endsWith(".html")).length, 8);
});
