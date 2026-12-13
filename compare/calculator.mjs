// Stage the calculator from gh-pages without checking out the branch.
import {execFileSync} from "node:child_process";
import {
  existsSync, mkdirSync, mkdtempSync, readdirSync, realpathSync, rmdirSync,
  unlinkSync, writeFileSync,
} from "node:fs";
import {dirname, isAbsolute, join, relative, resolve, sep} from "node:path";
import {fileURLToPath} from "node:url";

const root = realpathSync(fileURLToPath(new URL("../", import.meta.url)));
const pages = "e6128e197d66edfaae823a00af3dce7919d8cc77";
const baseline = "61c7edc5194ad0616f09a9d5b4f6533ad2e1b059";
const offline = {
  cwd: root, windowsHide: true,
  env: {...process.env, GIT_NO_LAZY_FETCH: "1", GIT_NO_REPLACE_OBJECTS: "1"},
};
const git = (...args) => execFileSync("git", args, offline);
const blob = (revision, file) => git("show", revision + ":" + file);

function inRepo(dir) {
  const rel = relative(root, dir);
  return !isAbsolute(rel) && rel !== ".." && !rel.startsWith(".." + sep);
}

export function prepare(dir) {
  // Check even a missing destination beneath a symlink before creating it.
  const dest = resolve(dir);
  let ancestor = dest;
  while (!existsSync(ancestor)) {
    const parent = dirname(ancestor);
    if (parent === ancestor) throw new Error("No accessible parent for " + dest);
    ancestor = parent;
  }
  if (inRepo(dest) || inRepo(realpathSync(ancestor))) {
    throw new Error("Calculator staging directory must be outside the repository");
  }
  mkdirSync(dest, {recursive: true});
  if (readdirSync(dest).length) throw new Error("Calculator staging directory must be empty");
  return realpathSync(dest);
}

function verify(dir) {
  const scratch = mkdtempSync(join(dir, ".arci-verify-"));
  const base = join(scratch, "base.html");
  try {
    writeFileSync(base, blob(baseline, "index.html"), {flag: "wx"});
    execFileSync(process.execPath, [
      join(dir, "dev", "verify.mjs"), "--base", base, "--repo", root,
    ], {...offline, cwd: dir, stdio: "inherit"});
  } finally {
    if (existsSync(base)) unlinkSync(base);
    rmdirSync(scratch);
  }
}

export function stageCalculator(outDir) {
  const dir = prepare(outDir);
  // The grid used the v3.8.0 simulator. The v3.10.0 change in change_interval.py
  // adds a replay warning and leaves IntervalRule and crossed unchanged.
  const simulator = "src/arci/plan_change_interval.py";
  if (!blob("v3.8.0", simulator).equals(blob("v3.10.0", simulator))) {
    throw new Error("Interval planner changed. Recheck the calculator grid before staging.");
  }

  const files = git("ls-tree", "-r", "-z", "--name-only", pages).toString().split("\0");
  for (const file of files.filter(Boolean)) {
    const target = join(dir, file);
    mkdirSync(dirname(target), {recursive: true});
    const data = blob(pages, file);
    const staged = file === "index.html" ? data.toString().replaceAll("3.9.0", "3.10.0") : data;
    writeFileSync(target, staged, {flag: "wx"});
  }
  verify(dir);
}
