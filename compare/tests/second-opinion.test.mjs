// The browser copy of `arci compare` against the command's own answers.
import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import {mkdtempSync, readFileSync, rmSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {test} from "node:test";
import {fileURLToPath} from "node:url";
import {runInNewContext} from "node:vm";
import {build} from "../build.mjs";
import {promptfooFixture} from "../onboarding.mjs";
import {read as sheet} from "../public-site/shell.mjs";
import {nextLinks} from "../public-site/tool.mjs";

const root = new URL("../../", import.meta.url);
const read = path => readFileSync(new URL(path, root), "utf8").replaceAll("\r\n", "\n");
const ArciCompare = runInNewContext(read("compare/second-opinion.js") + "\nArciCompare");
const vectors = JSON.parse(read("tests/unit/compare/vectors.json"));

function same(actual, expected, where) {
  if (typeof expected === "number" && typeof actual === "number") {
    assert(Math.abs(actual - expected) <= 1e-9, `${where}: ${actual} is not ${expected}`);
  } else if (Array.isArray(expected)) {
    assert(Array.isArray(actual), where);
    assert.equal(actual.length, expected.length, where + ": length");
    expected.forEach((item, i) => same(actual[i], item, `${where}[${i}]`));
  } else if (expected !== null && typeof expected === "object") {
    assert.deepEqual(Object.keys(actual).sort(), Object.keys(expected).sort(), where);
    for (const key of Object.keys(expected)) same(actual[key], expected[key], `${where}.${key}`);
  } else assert.equal(actual, expected, where);
}
const loaded = file => file.path ? {name: file.path, text: read(file.path)} : file;

test("a file that the command wrote opens, and a changed one is refused", () => {
  const {document} = vectors.find(item => item.name === "luck with a gap");
  const load = change => ArciCompare.load(JSON.stringify({schema: "arci-compare/1", arci_version: "3.13.0", ...document, ...change}));
  same(JSON.parse(JSON.stringify(load({}))).sentences, document.sentences, "loaded");
  for (const change of [{schema: "arci-compare/2"}, {grade: "other"}, {main: null}, {lines: [{}]}, {sentences: {}},
    {missing: [{test: 1, side: "old", why: "absent", runs: 1}]}, {main: {...document.main, range: [0, 101]}}]) {
    assert.throws(() => load(change), /not a complete arci-compare\/1 file/, JSON.stringify(change).slice(0, 60));
  }
  for (const text of ["", "{", "[]", "{}", '{"schema":"arci-outcomes/1"}', '{"schema":7}']) assert.equal(ArciCompare.load(text), null);
});

for (const item of vectors) {
  test("same answer as the command: " + item.name, () => {
    const files = item.files.map(loaded);
    let document;
    try {
      document = JSON.parse(JSON.stringify(ArciCompare.compare(files, item.options)));
    } catch (error) {
      assert(error instanceof ArciCompare.Refusal, error.stack);
      assert(Object.hasOwn(item, "refusal"), "refused: " + error.message);
      if (!item.refusal.includes("no reader recognises")) assert.equal(error.message, item.refusal);
      return;
    }
    assert(Object.hasOwn(item, "document"), "not refused: " + item.refusal);
    same(document, item.document, item.name);
  });
}

test("the guide states the answer of its own two files", () => {
  const {old, next} = promptfooFixture();
  const {sentences} = ArciCompare.compare([{name: "old.jsonl", text: old}, {name: "new.jsonl", text: next}]);
  assert(sentences.answer.startsWith("Answer: cannot tell. 4 tests are too few."), sentences.answer);
});

test("an answer that the calculation calls zero opens again", () => {
  const side = score => ({name: "x.csv", text: "task_id,score\n" + [..."abcdef"].map(id => id + "," + score).join("\n")});
  const document = {...ArciCompare.compare([side(0), side(0.849311195)]), arci_version: "3.13.0"};
  assert(document.main.answer === "cannot tell" && document.main.range[0] > 0);
  assert(ArciCompare.load(JSON.stringify(document)));
});

test("a test whose check changed is left out on both sides, even when one side crashed", () => {
  const side = (grade, check) => ({name: "x.csv", text: "task_id,outcome,task_checksum\na,pass,same\nb," + grade + "," + check});
  const rows = ArciCompare.rows(ArciCompare.prepare([side("pass", "v1"), side("error", "v2")]));
  assert.deepEqual(Array.from(rows, text => text.split("\n").map(row => JSON.parse(row).task_id)), [["a"], ["a"]]);
});

test("a run of gains cannot overflow and the order does not matter", () => {
  const gains = [...Array(1100).fill(1), ...Array(1100).fill(-1)];
  const mixed = gains.map((_, i) => i % 2 ? -1 : 1);
  assert.equal(ArciCompare.lower(gains), ArciCompare.lower(mixed));
  assert(ArciCompare.lower(gains) > -0.06 && ArciCompare.lower(gains) < -0.05);
});

test("the site and the offline page carry these files as they are", () => {
  const folder = mkdtempSync(join(tmpdir(), "arci-site-")), site = join(folder, "site");
  try {
    execFileSync(process.execPath, [fileURLToPath(new URL("compare/public-site/build.mjs", root)), site], {windowsHide: true});
    const app = read("compare/app.js"), part = (start, end) => app.slice(app.indexOf(start), app.indexOf(end));
    const offline = build();
    for (const page of ["compare", "switch", "plan"].map(name => readFileSync(join(site, name, "index.html"), "utf8").replaceAll("\r\n", "\n")).concat(offline)) {
      for (const name of [".js", "-view.js", ".html", "-files.html", "-kinds.html"]) {
        // The site turns the next steps into links. The offline page has no other pages to link to.
        const source = read("compare/second-opinion" + name);
        assert(page.includes((name === "-view.js" && page !== offline ? nextLinks(source) : source).trimEnd()), name);
      }
      // The site turns the text sizes of a style sheet into rem. Nothing else may differ.
      assert([read("compare/second-opinion.css"), sheet("../second-opinion.css")].some(css => page.includes(css.trimEnd())), "The style sheet");
      assert(page.includes(part("  let single = false, ticket = 0;", "  ArciOnboarding.init();")));
      assert(page.includes(part("  function demo(focus = true)", "  const go = key =>")));
      assert(!/no statistical verdict|do not establish a regression|do not show whether a drop is real/.test(page));
    }
  } finally {
    rmSync(folder, {recursive: true, force: true});
  }
});

test("the module reaches no network, storage or page", () => {
  const source = read("compare/second-opinion.js").replace(/^\s*\/\/.*$/gm, "");
  assert(!/\b(fetch|XMLHttpRequest|WebSocket|localStorage|sessionStorage|document|window|eval|Function)\b\s*[.(]/.test(source));
});
