// Builds the home page. Its first picture is a made-up test (exam.js) that ARCI's own rule decides (rule.js).
// still.json holds the finished first view, so the page reads the same without JavaScript.
import assert from "node:assert/strict";
import {early, footer, github, hash, header, maintainer, read as shared, theme} from "../shell.mjs";
import {record as liveResult} from "../live-test/record.mjs";
import {live, withLive} from "../live-test/home.mjs";
import {five, list} from "./cases.mjs";
import {field} from "./proof.mjs";
import {marks} from "./strip.mjs";
import {packed} from "./study.mjs";

const read = file => shared("home/" + file);

export const title = "AI agent regression testing | ARCI";
export const description = "Changed a prompt or a model? ARCI runs the old and the new version of your AI agent on the same tasks and says ship, stop or can’t tell yet. Free, open source.";
// What a messenger shows when somebody sends the link.
const shareTitle = "Did that change make your AI agent worse? | ARCI";
const shareText = "ARCI is a free program. It gives the old and the new version of your AI agent the same tasks again and again, then says ship, stop or can’t tell yet.";
export const cardAlt = "Did that change make your AI agent worse? One real test: the old version passed all 96 task runs, the new one 70 of 96. ARCI’s answer: stop.";
export const identity = JSON.stringify({"@context":"https://schema.org", "@type":"WebSite", name:"ARCI",
  alternateName:["ARCI Evals", "Agent Reliability CI", "agent-reliability-ci"], url:"https://arcievals.com/", maintainer,
  publisher:{"@type":"Organization", name:"ARCI", alternateName:["ARCI Evals", "Agent Reliability CI"], url:"https://arcievals.com/", logo:"https://arcievals.com/apple-touch-icon.png",
    sameAs:[github, "https://pypi.org/project/agent-reliability-ci/"]},
  about:{"@type":"SoftwareSourceCode", name:"agent-reliability-ci", description:"AI agent regression testing for CI", codeRepository:github,
    programmingLanguage:"Python", license:"https://www.apache.org/licenses/LICENSE-2.0", sameAs:[github, "https://pypi.org/project/agent-reliability-ci/"]}});

// Runs before anything is drawn. The page is complete without it.
const start = `
(function (root) {
  // The Compare tool used to live on this page. Its old links go on to its new address.
  // /compare/ used to redirect here, and a browser may remember that for good. The bare "?" is
  // a new address to its cache. A visit that was redirected here was meant for the tool.
  function moved() {
    var h = location.hash.slice(1), visit = performance.getEntriesByType('navigation')[0];
    var to = /^(memo|review|written|replay|quick|experiment|landing|cov-detail)$/.test(h) ? '/compare/?#' + h :
      /^(overview|compare)$/.test(h) || (!h && visit && visit.redirectCount) ? '/compare/?' : /^switch(-example)?$/.test(h) ? '/switch/' : h === 'plan' ? '/plan/' :
      // These parts of the page have pages of their own since January 2027.
      /^(own(=.*)?|answers|try)$/.test(h) ? '/setup/#' + h : /^(broke|real-test)$/.test(h) ? '/research/real-test/#broke' :
      h === 'tested' ? '/trust/#tested' : h === 'saved' ? '/compare/?' : '';
    if (to) { root.hidden = true; location.replace(to); }
    return to;
  }
  addEventListener('hashchange', moved);
  if (!moved()) root.className = 'js';
})(document.documentElement);
` + early.trimStart();

// The first example: after the first exam the new version looks worse, 17 against 20, although nothing was changed. Six
// exams later the answer is ship. The page says that we picked it.
const first = 1520;
// This page weighs exams and needs no more of the rule.
const whole = read("rule.js"), weighing = whole.slice(whole.indexOf("  // For each stake and answer"), whole.indexOf("  // Enough tests for a steady number"));
assert(weighing.includes("const steps = ") && weighing.includes("function weigh("));
const rule = `const Rule = (() => {\n${weighing}  return {weigh};\n})();\n`;
// The script without the lines that hold just a note, and without indents.
export const script = "\n" + [rule, read("scene.js"), read("exam.js")].join("\n").concat("\nconst FIRST = " + first + ";\n\n" + read("page.js") +
  ["{", "", packed, five, ...["decide.js", "field.js", "strip.js", "sheet.js", "finale.js"].map(read), "}\n"].join("\n") + live(liveResult).script)
  .replace(/^\s*\/\/.*\n/gm, "").replace(/\n\s+/g, "\n");

// Both versions' 20 tasks in that first exam, as dots.
const exam = new Function(rule + read("exam.js") + "return Exam")().play(0, first);
const counts = exam.tests.map(t => [t.before, t.after].map(side => side.filter(Boolean).length).join("/")).join(" ");
assert.deepEqual([counts, exam.answer], ["20/17 18/18 18/20 18/18 19/20 17/19", "ship"]);
const rows = `<div class="rows">${[["old", "Old", "before"], ["new", "New", "after"]].map(([id, name, side]) => {
  const marks = exam.tests[0][side];
  return `<span>${name}<span class="long"> version</span></span><span class="dots" id="${id}" aria-hidden="true">${marks.map(ok => ok ? "<i></i>" : '<i class="no"></i>').join("")}</span><b><span id="${id}-n">${marks.filter(Boolean).length}</span> of 20 right</b>`;
}).join("")}</div>`;

// What `arci check-change --example` printed on 1 January 2027 (example.txt), shortened to five lines, and what they mean.
const recorded = "3.17.0", printed = read("example.txt").split("\n");
const told = [
  ["arci check-change plan: 20 tasks, 20 rounds, at most 41 launches including discovery.", "The plan: 20 tasks, and at most 20 exams for each version."],
  ["VERDICT: BLOCK (exit 1)", "The answer: stop."],
  ["This covers the 20 tasks you gave. Behaviour that no task tests is not covered.", "What no task asks, ARCI cannot see."],
  ["Mean loss exceeds the registered margin 1/10.", "The new version loses more than 10 in 100 tasks. That is the limit in this example."],
  ["Old version passed 18 of 20 task runs. New version passed 4 of 20.", "Luck hardly ever makes a gap this large, so one exam was enough."],
];
export const recordedLines = told.map(([line]) => line);
assert.deepEqual(recordedLines.filter(line => !printed.includes(line)), []);
const lines = told.map(([line, means]) => `<li><code>${line}</code><span>${means}</span></li>`).join("\n");

// The styles without their notes and indents. The licence of the fonts stays.
const light = css => css.replace(/\/\*(?! Red Hat Display)[\s\S]*?\*\//g, "").replace(/\n\s+/g, "\n");

// Write the finished first view into the empty places of the template.
export function finish(html, still = JSON.parse(read("still.json"))) {
  for (const [id, {inside, box}] of Object.entries(still)) {
    const place = new RegExp(`(<(\\w+)\\b[^>]*\\bid="${id}"[^>]*)></\\2>`);
    assert.equal(html.match(new RegExp(place, "g"))?.length, 1, "One empty place for #" + id);
    html = html.replace(place, (_, open, tag) => open + (box ?? "") + ">" + inside + "</" + tag + ">");
  }
  return html;
}

export function homePage(still) {
  const fill = {
    rows, marks, list, lines, recorded, dots:field.dots, scale:field.scale, startDot:String(field.start), miss:field.miss,
    fanLabel:"Picture: after the first exam, the line points to neither ship nor stop.",
    title, description, shareTitle, shareText, cardAlt, identity, start, js:script, header:header("/"), footer:footer("/"), css:light(theme + read("field.css") + read("style.css") + read("parts.css") + live(liveResult).css),
    policy:"default-src 'none'; script-src " + [start, script].map(s => "'sha256-" + hash(s) + "'").join(" ") +
      "; style-src 'unsafe-inline'; img-src 'self' data:; font-src data:; base-uri 'none'; form-action 'none'; connect-src 'none'; object-src 'none'"
  };
  const html = finish(withLive(read("page.html")).replace(/\n +(?=<)/g, "\n"), still) // without indents
    .replace(/\{\{(\w+)\}\}/g, (_, key) => { assert(Object.hasOwn(fill, key), "No such slot: " + key); return fill[key]; });
  const words = html.replace(/<(style|script)>[\s\S]*?<\/\1>/g, "").replace(/<[^>]+>/g, " ");
  assert.doesNotMatch(words, /margin of|non-inferior|anytime|wealth|paired round|trusted by|guaranteed/i, "A word the page must not use");
  assert(Buffer.byteLength(html) < (liveResult ? 245_000 : 220_000), "The home page is too heavy"); // packed for the way, it is less than half
  return html;
}
