// Node 22+, no packages. The only statistical record is released CLI output.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync, writeFileSync} from "node:fs";
import {resolve} from "node:path";
import {fileURLToPath} from "node:url";
import {runInNewContext, Script} from "node:vm";
import {coverage} from "./coverage.mjs";
import {siteRoot} from "./hosting.mjs";
import {promptfooFixture} from "./onboarding.mjs";

const read = path => readFileSync(new URL(path, import.meta.url), "utf8").replaceAll("\r\n", "\n");
const hash = (s, encoding = "hex") => createHash("sha256").update(s).digest(encoding);
const source = "fixture/support/";
export const canonical = siteRoot;
const repo = "https://github.com/ajaysurya1221/agent-reliability-ci";
export function fixture() {
  const parser = runInNewContext(read("data.js") + "\nArciData");
  const record = read(source+"decision.json");
  assert.equal(hash(record), "1566653ca08cbbc798f4074e21be1bd3d86dc20df0d2fd5a69324e1ab942adc6");
  const decision = JSON.parse(record);
  const view = parser.inspect(record);
  assert.equal(view.seal, "23b25f1a6bc9a78caaaa96f2b63e743809e504fce18bf179974f040a2293cfa6");
  assert.equal(hash(read(source + "rule.yaml")), "fa57fef64dd48558d95c80b59217df180caa297f47444c2f9b5d0ea02623ca1f");
  const inputs = ["baseline.jsonl", "candidate.jsonl"].map((name, i) => {
    const rows = read(source + name);
    assert.equal(decision.inputs[i].path, name);
    assert.equal(hash(rows), decision.inputs[i].sha256);
    return rows;
  });
  const c = parser.compare(...inputs);
  assert.deepEqual([c.taskCount,c.roundCount,c.pairs,c.oldPass,c.newPass,c.losses,c.wins,c.ties,c.errors],
    [89,5,445,388,388,18,18,409,0]);
  assert.deepEqual([-1,1,0].map(d => c.tasks.filter(t => Math.sign(t.newPass-t.oldPass) === d).length), [11,9,69]);
  assert.deepEqual([view.verdict,view.descriptive,view.roundCount,view.pairs,view.losses,view.wins,view.ties],
    ["PASS",true,2,178,11,10,157]);
  // Compare each saved look to its own prefix, never to the five-round totals.
  for (const step of view.history) {
    const prefix = parser.compare(...inputs.map(text => text.trimEnd().split("\n")
      .filter(row => JSON.parse(row).round <= step.round).join("\n")));
    for (const key of ["pairs","losses","wins","ties","errors"]) assert.equal(prefix[key], step[key]);
  }
  return {comparison: c, decision};
}

// A text arrow at the edge of a button or link sits low and small beside the words, and can wrap onto
// a line of its own. The pages draw it instead (signs.css).
const arrows = {"→":"right", "↓":"down", "↑":"up", "↗":"out", "←":"left"};
export const signs = html => html.replace(/<(button|a)\b([^>]*)>((?:(?!<\/\1>)[\s\S])*)<\/\1>/g, (whole, tag, attributes, inside) => {
  const found = inside.match(/^()\s*(←)\s*([\s\S]*)$/) || inside.match(/^([\s\S]*?)\s*(?:<span>)?([→↓↑↗])(?:<\/span>)?\s*()$/);
  return found ? `<${tag}${attributes} data-arrow="${arrows[found[2]]}">${found[1]}${found[3]}</${tag}>` : whole;
});

// Render stored estimates. The browser never simulates or searches caps.
export function exampleRows() {
  const record = read("fixture/plan-89.json");
  assert.equal(hash(record), "a82e0aed97fef1dd8a4ec58ba80e24a8cd7f0396b3a9984172d0d292647c2dd4");
  const {schema, rule, scenarios, target, differ} = JSON.parse(record);
  assert.deepEqual([schema, rule.n_tasks, rule.block_above, rule.pass_below, rule.caps, differ,
    target.probability, scenarios[0].loss, scenarios[1].loss, rule.simulations, rule.seed],
    ["arci.plan.change.v3", 89, "1/50", "1/20", [3,5,10,20,30], "1/10", "4/5", "0", "3/100", 20000, 25]);
  const rate = raw => {
    const [n,d = 1] = raw.split("/").map(Number);
    if (n < d && n / d > .999) return "&gt;99.9%";
    return (100 * n / d).toFixed(1) + "%";
  };
  return scenarios[1].rows.map((row,i) => {
    assert.equal(row.cap, scenarios[0].rows[i].cap);
    return '<tr><th scope="row">' + row.cap + '</th><td>' + row.max_task_runs.toLocaleString('en-US') + '</td><td>' +
      rate(scenarios[0].rows[i].PASS) + '</td><td>' + rate(row.BLOCK) + '</td><td>' +
      rate(row.INCONCLUSIVE) + '</td></tr>';
  }).join("\n");
}

// The commands on the page belong to the version in this checkout.
export const version = read("../pyproject.toml").match(/^version = "(\d+\.\d+\.\d+)"$/m)[1];
const enquiry = "https://docs.google.com/forms/d/e/1FAIpQLScvMa1pUpetPHQLHjpcLDeRJHcqGMyqvU_cTZfsxWBq-FqlZA/viewform";

export function sample() {
  const review = read("../docs/compare/sample.md").replace("](review.md)", "](" + repo + "/blob/main/docs/compare/review.md)");
  return JSON.stringify({...fixture(), review, promptfoo: promptfooFixture()}).replaceAll("<", "\\u003c");
}

export function build(start = "compare") {
  assert(["compare", "switch", "site", "site-switch", "site-plan"].includes(start));
  const site = start.startsWith("site");
  const route = start === "site-plan" ? "plan" : start === "site-switch" || start === "switch" ? "switch" : "";
  const url = canonical + (route ? route + "/" : "");
  const meta = route === "switch"
    ? ["ARCI Switch · Will switching models save money?", "Estimate the cost of failures, check a proposed model change and see which assumption could reverse your decision."]
    : ["ARCI Plan · How many agent evaluations do I need?", "Plan a fresh comparison for your suite, one workflow or selected tasks. Check the budget and generate a local planning command."];
  const mark = "data:image/svg+xml;base64," + Buffer.from(read("../docs/assets/mark.svg")).toString("base64");
  const demo = sample();
  const modules = ["fields.js", "data.js", "planner.js", "share.js", "switch-math.js", "switch-plans.js",
    "switch-brief.js", "switch.js", "investigation.js", "recheck.js", "onboarding.js",
    "second-opinion.js", "second-opinion-view.js",
    ...(site ? ["site.js"] : []), "app.js"];
  const script = ["'use strict';", "const Demo = " + demo + ";", ...modules.map(read)].join("\n");
  assert(!/<\/script/i.test(script));
  new Script(script);
  const values = {
    COVERAGE: coverage(),
    SCRIPT: script, STYLE: ["inter.css", "style.css", "coverage.css", "planner.css", "switch.css",
      ...(site ? ["site.css"] : []), "investigation.css", "recheck.css", "onboarding.css", "second-opinion.css", "signs.css"].map(read).join("\n"),
    ONBOARDING: read("onboarding.html").replace("{{VERSION}}", version),
    FILES: read("second-opinion-files.html").trimEnd(),
    KINDS: read("second-opinion-kinds.html").trimEnd(),
    OPINION: read("second-opinion.html").trimEnd(),
    CONTRAST: read("contrast.html"),
    SWITCH: read("switch.html").replace("{{SCENARIOS}}", site ?
      '<div class="scenarios"><button class="txt" data-story="experiment">Explore the $98,000 example</button>' +
      '<button class="txt" data-story="quick">Quick estimate</button><button class="txt" data-story="memo">Sample report</button></div>' : ""),
    LANDING: site ? read("site.html").replace("{{CONTACT}}", enquiry) : "",
    INTAKE: site ? '<p>Google Forms stores your reply address and selections for the maintainer until manually deleted. Your results stay here.</p>' +
      '<a class="btn primary" target="_blank" rel="noopener noreferrer" referrerpolicy="no-referrer" href="' + enquiry + '">Request a free review ↗</a>' :
      '<p><a href="https://arcievals.com/compare/#memo" target="_blank" rel="noopener noreferrer">Read the sample report ↗</a></p>',
    MARK: mark,
    REVIEW: site ? '<button class="txt freeLink" data-story="written">Free review</button>' :
      '<button class="txt freeLink" data-action="review">Free review</button>',
    META: (route ? read("site-meta.html") : read("compare-meta.html"))
      .replaceAll("{{URL}}", url).replaceAll("{{IMAGE}}", canonical + "social-card.png")
      .replaceAll("{{TITLE}}", meta[0]).replaceAll("{{DESCRIPTION}}", meta[1]),
    PLANNER: read("planner.html").replace("{{FORECAST}}", exampleRows()) + read("recheck.html").replace("{{VERSION}}", version),
    URL: canonical, REPO: repo, VERSION: version, HASH: hash(script, "base64"), START: start
  };
  const fill = (_, token) => {
    assert(Object.hasOwn(values, token), "Unknown template key " + token);
    return values[token];
  };
  // The arrows belong to the page's own markup. The script and the style come in afterwards.
  const late = /\{\{(SCRIPT|STYLE)\}\}/g;
  return signs(read("page.html").replace(/\{\{(?!SCRIPT|STYLE)([A-Z]+)\}\}/g, fill)).replace(late, fill);
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const page = build();
  if (process.argv.includes("--check")) assert.equal(read("index.html"), page, "Rebuild with node compare/build.mjs");
  else writeFileSync(new URL("index.html", import.meta.url), page);
  console.log("ARCI Compare · 500 issues · synthetic 89 tasks · 445 pairs · 178 evaluated · sha256 " + hash(page));
}
