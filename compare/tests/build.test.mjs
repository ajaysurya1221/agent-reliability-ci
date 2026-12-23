import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {runInNewContext} from "node:vm";
import test from "node:test";
import {studyFiles} from "../public-site/coverage-study.mjs";
import {csv, observed} from "../coverage.mjs";
import {build, fixture, canonical} from "../build.mjs";

const read = name => readFileSync(new URL("../" + name, import.meta.url), "utf8").replaceAll("\r\n", "\n");

test("prebuilt offline page matches its sources, script and content policy", () => {
  const html = build();
  assert.ok(read("index.html") === html, "Rebuild with node compare/build.mjs");
  const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)];
  assert.equal(scripts.length, 1);
  const hash = createHash("sha256").update(scripts[0][1]).digest("base64");
  assert.ok(html.includes("script-src 'sha256-" + hash + "'") && html.includes("connect-src 'none'"));
  assert.ok(html.includes('rel="canonical" href="' + canonical + '"'));
  assert.ok(html.includes('content="' + canonical + 'social-card.png"'));
  const ids = [...html.split("<script>")[0].matchAll(/\bid="([^"]+)"/g)].map(m => m[1]);
  assert.equal(ids.length, new Set(ids).size);
  const forbidden = /\b(?:eval|fetch|XMLHttpRequest|sendBeacon|WebSocket|localStorage|sessionStorage|indexedDB|innerHTML|outerHTML|insertAdjacentHTML|document\.write)\b/;
  for (const file of ["app.js","data.js","planner.js","share.js","switch.js","switch-brief.js",
    "switch-math.js","switch-plans.js","investigation.js","recheck.js","onboarding.js"]) assert.doesNotMatch(read(file), forbidden);
  assert.ok(!/([A-Z]:\\Users\\|\.env\b|localhost|127\.0\.0\.1)/i.test(html));
});

test("decision and all five rounds remain separate", () => {
  const {comparison, decision} = fixture();
  assert.equal(decision.history.length, 2);
  assert.equal(decision.history[1].pass_wealth, "1.62201e+02");
  assert.equal(decision.history[1].block_wealth, "5.91786e-03");
  assert.deepEqual([...comparison.tasks.filter(t => t.id === "account-restore").map(t => [t.oldPass,t.newPass])].flat(), [3,0]);
  assert.equal(comparison.tasks.filter(t => t.losses !== t.wins).length, 20);
});

test("exports only use aggregate fields and never republish the public example for private data", () => {
  const source = read("share.js").split('  $("linkBox").append')[0] + "return {summary};})();\nArciShare";
  const {summary} = runInNewContext(source);
  const {compare, inspect} = runInNewContext(read("data.js") + "\nArciData");
  const id = "SENSITIVE-ID";
  const c = compare(JSON.stringify({task_id:id,outcome:"error"}), JSON.stringify({task_id:id,outcome:"pass"}));
  const counts = {worse:0, better:0, same:0, errors:1, changed:0};
  const r = inspect(read("fixture/decision.json"));
  for (const state of [{comparison:c, counts}, {record:{...r,seal:id,tasks:[{id}]}}]) {
    const value = JSON.stringify(summary({...state, local:true}));
    assert.doesNotMatch(value, /SENSITIVE-ID|https?:|ForgeCode|Terminal-Bench|Claude|GPT|\/445/);
  }
  assert.match(summary({comparison:c,counts,local:true}).score,/withheld/);
});

test("Space identifies the source dataset and social image is 1200 by 630", () => {
  const file = readFileSync(new URL("../social-card.png",import.meta.url));
  assert.equal(file.toString("hex",0,8),"89504e470d0a1a0a");
  assert.deepEqual([file.readUInt32BE(16),file.readUInt32BE(20)],[1200,630]);
  assert.match(read("space.md"),/sdk: static\napp_file: index.html/);
  for (const run of ["24583721908", "26818006424"]) {
    assert.ok(read("space.md").includes("/" + run + "/output.report.json"));
  }
  assert.match(read("space.md"), /SWE-bench Verified/);
});

test("the study can be cited and reproduced from two fixed sources offline", () => {
  const url = "https://arcievals.com/case-studies/evaluation-coverage/";
  const files = studyFiles(url, {name:"Author"});
  assert.deepEqual(files, studyFiles(url, {name:"Author"}));
  const m = JSON.parse(files["manifest.json"]);
  assert.deepEqual(m.reports.map(r => r.run),["24583721908","26818006424"]);
  for (const r of m.reports) {
    assert.match(r.record,/\/blob\/[a-f0-9]{40}\//);
    assert.match(r.sha256,/^[0-9a-f]{64}$/);
    assert.ok(r.url.endsWith("/"+r.run+"/output.report.json"));
  }
  assert.deepEqual([m.shared_submissions,m.shared_completions],[452,450]);
  assert.deepEqual(Object.values(m.outcomes),observed().map(ids => ids.length));
  assert.equal(files["coverage.csv"],csv);
  assert.equal(files["recount.py"],read("fixture/recount.py"));
  assert.ok(files["citation.bib"].includes(url));
  assert.ok(files["citation.bib"].replace(/[{}]/g,"").includes(m.title));
  for (const [name, digest] of Object.entries(m.files)) {
    assert.equal(createHash("sha256").update(files[name]).digest("hex"), digest);
  }
});

test("coverage keeps absent submissions separate from failed patches", () => {
  const groups = observed();
  assert.deepEqual(groups.map(ids => ids.length),[353,63,18,18,37,11]);
  assert.equal(new Set(groups.flat()).size,500);
  assert(groups[3].includes("django__django-11265"));
  assert(groups[2].includes("django__django-10097"));
  assert(groups[4].includes("django__django-7530"));
  assert.throws(() => observed(csv.replace(",unsubmitted,",",error,")));
  assert.throws(() => observed(csv.replace(",unsubmitted,",",unresolved,")));
  assert.throws(() => observed(csv + csv.split("\n")[1] + "\n"));
  const page = build();
  assert.ok(page.includes("mailto:ajaysuryasenthilrajan@gmail.com"));
  assert.doesNotMatch(page, /ForgeCode|81\.8%|24 of 89/);
  assert.match(page, /Synthetic example/);
  assert.match(page, /48 issues with no April submission/);
});
