import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import {
  existsSync, mkdtempSync, readdirSync, readFileSync, realpathSync, rmSync,
  symlinkSync, unlinkSync,
} from "node:fs";
import {tmpdir} from "node:os";
import {dirname, join, sep} from "node:path";
import test from "node:test";
import {fileURLToPath} from "node:url";
import {stageCalculator} from "../calculator.mjs";

const root = realpathSync(fileURLToPath(new URL("../../", import.meta.url)));
const pages = "e6128e197d66edfaae823a00af3dce7919d8cc77";
const git = (...args) => execFileSync("git", args, {
  cwd: root, windowsHide: true,
  env: {...process.env, GIT_NO_LAZY_FETCH: "1", GIT_NO_REPLACE_OBJECTS: "1"},
});

function scratch(t) {
  const parent = realpathSync(tmpdir());
  const dir = mkdtempSync(join(parent, "arci-calculator-"));
  t.after(() => {
    assert.equal(dirname(realpathSync(dir)), parent);
    rmSync(dir, {recursive: true});
  });
  return dir;
}

test("stages the whole pinned Pages tree and only changes release references", t => {
  const dir = join(scratch(t), "staged pages");
  stageCalculator(dir);
  const paths = git("ls-tree", "-r", "--name-only", "-z", pages).toString().split("\0").filter(Boolean);
  const staged = readdirSync(dir, {recursive: true}).map(path => path.split(sep).join("/"));
  assert.deepEqual(staged.sort(), [...paths, "dev"].sort());
  for (const file of paths) {
    const original = git("show", pages + ":" + file);
    const data = readFileSync(join(dir, file));
    if (file === "index.html") {
      const html = data.toString();
      assert.ok(html.includes("pip install agent-reliability-ci==3.10.0"));
      assert.ok(html.includes("simulator from v3.8.0, unchanged through 3.10.0"));
      assert.ok(!html.includes("3.9.0"));
      assert.equal(html.replaceAll("3.10.0", "3.9.0"), original.toString());
    } else {
      assert.ok(data.equals(original), file);
    }
  }
  assert.throws(() => stageCalculator(dir), /must be empty/);
});

test("rejects destinations inside the checkout, including a linked ancestor", t => {
  const linked = join(scratch(t), "checkout");
  symlinkSync(root, linked, process.platform === "win32" ? "junction" : "dir");
  try {
    for (const path of [root, linked]) {
      const dest = join(path, "compare", "calculator-test-no-output");
      assert.throws(() => stageCalculator(dest), /outside the repository/);
      assert.ok(!existsSync(dest));
    }
  } finally {
    unlinkSync(linked);
  }
});
