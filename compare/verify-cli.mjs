// Run after the pinned POSIX environment is installed. Production ships only
// the local browser UI. The released CLI defines all statistical behaviour.
import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import {mkdtempSync, readFileSync, rmdirSync, unlinkSync, writeFileSync} from "node:fs";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {runInNewContext} from "node:vm";
import {promptfooFixture} from "./onboarding.mjs";

const cli = args => execFileSync(".venv/bin/arci", args, {encoding:"utf8", timeout:120000});
const plan = args => JSON.parse(cli(["plan", "change", ...args, "--format", "json"]));
const {workload} = runInNewContext(readFileSync(new URL("recheck.js", import.meta.url), "utf8") + "\nArciRecheck");
for (const n of [1, 3, 89, 200, 400, 800, 100000]) {
  const out = plan(["--tasks", String(n), "--baseline-rate", "1", "--candidate-rate", "1"]);
  const row = out.scenarios[0].rows[0];
  assert.deepEqual(out.refused_caps, []);
  assert.equal(out.rule.n_tasks, n);
  assert.deepEqual({...workload(n)}, {
    tasks:n, cap:row.cap, launches:row.max_launches, runs:n * row.max_launches
  });
}
assert.equal(workload(100001), null);
console.log("PASS standard cap and discovery-inclusive workload match the CLI through 100,000 tasks");

const refused = [420,421,422,423,424,425];
const interval = plan(["--rule", "interval", "--tasks", "1", "--max-rounds", [404,...refused].join(","),
  "--differ", "1/10", "--loss", "1/20", "--pass-below", "3/100", "--block-above", "1/50", "--simulations", "10"]);
assert.deepEqual(interval.refused_caps.map(c => c.cap), refused);
assert.deepEqual(interval.scenarios[0].rows.map(r => r.cap), [404]);
console.log("PASS interval feasibility accepts 404 pairs and refuses 420–425 at a three-point PASS limit");

const demo = promptfooFixture();
const dir = mkdtempSync(join(tmpdir(), "arci-prompts-"));
const source = join(dir, "prompts.json");
writeFileSync(source, demo.source);
for (const [i, expected] of [demo.old, demo.next].entries()) {
  const output = join(dir, i + ".jsonl");
  cli(["convert", "--from", "promptfoo", source, "--prompt", String(i), "--out", output]);
  assert.equal(readFileSync(output, "utf8"), expected);
  unlinkSync(output);
}
unlinkSync(source);
rmdirSync(dir);
console.log("PASS both downloadable JSONL examples match arci convert byte for byte");
