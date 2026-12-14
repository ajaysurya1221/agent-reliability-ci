import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import test from "node:test";
import {runInNewContext} from "node:vm";
import {promptfooFixture} from "../onboarding.mjs";

const read = path => readFileSync(new URL("../" + path, import.meta.url), "utf8").replaceAll("\r\n", "\n");
const ArciData = runInNewContext(read("data.js") + "\nArciData");
const promptfoo = promptfooFixture();

test("captured Promptfoo negative control has exactly two moving scores with a tied total", () => {
  const {source, old, next} = promptfoo;
  const digest = createHash("sha256").update(source).digest("hex");
  for (const text of [old, next]) {
    const rows = text.trimEnd().split("\n").map(line => JSON.parse(line));
    assert.equal(rows.length, 12);
    for (const row of rows) {
      assert.equal(row.reader, "promptfoo/1");
      assert.equal(row.source_sha256, digest);
    }
  }
  const c = ArciData.compare(old, next);
  assert.deepEqual([c.taskCount, c.roundCount, c.oldPass, c.newPass, c.losses, c.wins, c.ties, c.errors],
    [4, 3, 8, 8, 2, 2, 8, 0]);
  const moved = c.tasks.filter(t => t.oldPass !== t.newPass);
  assert.deepEqual(Array.from(moved, t => [t.id.split(" #")[0], t.oldPass, t.newPass]),
    [["word-beta", 3, 2], ["word-delta", 1, 2]]);
});

function guide() {
  const rows = [], downloads = [];
  const controls = ["source", "old", "next"].map(onFile => ({dataset: {onFile}}));
  const ids = {};
  for (const match of (read("onboarding.html") + read("contrast.html")).matchAll(/id="([^"]+)"/g)) {
    ids[match[1]] = {};
  }
  ids["on-source"].value = "prompts";
  ids.commands.replaceChildren = text => { ids.commands.text = text; };
  ids["on-scores"].insertRow = () => {
    const cells = [];
    rows.push(cells);
    return {
      append: cell => cells.push(cell),
      insertCell() { const cell = {}; cells.push(cell); return cell; },
    };
  };
  const document = {
    getElementById: id => ids[id],
    querySelectorAll: selector => selector === "[data-on-file]" ? controls : [],
    createElement: () => ({}),
  };
  const ArciShare = {
    command: value => value,
    download: (blob, suffix, name) => downloads.push([name + "." + suffix, blob]),
  };
  runInNewContext(read("onboarding.js") + "\nArciOnboarding.init()",
    {document, ArciShare, ArciData, Blob, Demo: {promptfoo}});
  return {ids, rows, controls, downloads};
}

test("guided local conversion commands follow the CLI recipes and keep XML in the decision viewer", () => {
  const {ids} = guide();
  const recipes = read("../docs/recipes/promptfoo.md");
  for (const mode of ["prompts", "providers", "separate", "inspect", "harbor", "junit"]) {
    ids["on-source"].value = mode;
    ids["on-source"].onchange();
    assert.equal(ids["on-example"].hidden, mode !== "prompts");
    const code = ids.commands.text;
    if (mode === "junit") {
      assert.match(code, /^arci verdict-rule --tasks old.xml --out rule.yaml\narci verdict rule.yaml --baseline old.xml --candidate new.xml --json decision.json$/);
      assert.match(ids["on-next"].textContent, /Decision JSON/);
    } else if (mode === "inspect") {
      assert.equal(code.match(/--score match/g).length, 2);
    } else if (mode === "harbor") {
      assert.equal(code.match(/convert --from harbor jobs\//g).length, 2);
    } else {
      assert.ok(recipes.includes(code));
      assert.ok(code.includes(({prompts: "--prompt 1", providers: "--provider new", separate: "old.json --out"})[mode]));
    }
  }
});

test("example table and all three local downloads use only the captured public fixture", async () => {
  const {rows, controls, downloads} = guide();
  assert.deepEqual(rows.map(row => row.map(cell => cell.textContent)), [
    ["test", "2/3", "2/3"], ["word-alpha", "2/3", "2/3"],
    ["word-beta", "3/3", "2/3"], ["word-delta", "1/3", "2/3"],
  ]);
  controls.forEach(button => button.onclick());
  assert.deepEqual(downloads.map(([name]) => name), ["prompts.json", "old.jsonl", "new.jsonl"]);
  assert.deepEqual(await Promise.all(downloads.map(([, blob]) => blob.text())),
    [promptfoo.source, promptfoo.old, promptfoo.next]);
});
