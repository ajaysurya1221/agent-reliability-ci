// Run after the pinned POSIX environment is installed. Production ships only
// the local browser UI. The released CLI defines all statistical behaviour.
import assert from "node:assert/strict";
import {execFileSync, spawnSync} from "node:child_process";
import {mkdtempSync, readFileSync, rmSync, rmdirSync, unlinkSync, writeFileSync} from "node:fs";
import {tmpdir} from "node:os";
import {join, resolve} from "node:path";
import {runInNewContext} from "node:vm";
import {promptfooFixture} from "./onboarding.mjs";
import {recordedLines} from "./public-site/home/home.mjs";
import {plannerCommand, planningRows} from "./public-site/paired-guide.mjs";
import {skillPlan} from "./public-site/guides/more.mjs";

const cli = args => execFileSync(".venv/bin/arci", args, {encoding:"utf8", timeout:120000});
const plan = args => JSON.parse(cli(["plan", "change", ...args, "--format", "json"]));
const {workload} = runInNewContext(["planner.js", "recheck.js"].map(name =>
  readFileSync(new URL(name, import.meta.url), "utf8")).join("\n") + "\nArciRecheck");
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

// The planner returns exact fractions, sometimes too large to convert to
// Number directly. Round once to the precision shown in the comparison guide.
function displayed(value, percent = false) {
  const [numerator, denominator = 1n] = value.split("/").map(BigInt);
  const scaled = numerator * (percent ? 10000n : 100n);
  const hundredths = (2n * scaled + denominator) / (2n * denominator);
  return String(Number(hundredths) / 100) + (percent ? "%" : "");
}
const [program, command, mode, ...args] = plannerCommand.split(/[\s\\]+/);
assert.deepEqual([program, command, mode], ["arci", "plan", "change"]);
const guideRows = [[], ["--agreement", ".98"], ["--agreement", "1"]].map(flags => {
  const {rule, scenarios} = plan([...args, ...flags]);
  assert.equal(rule.n_tasks, 20);
  assert.equal(rule.margin, "1/20");
  assert.equal(rule.alpha, "1/20");
  const {laws, rows} = scenarios[0];
  const [row] = rows;
  assert.equal(row.status, "exact projection");
  assert.equal(row.max_launches, 19);
  // Both non-perfect examples have a small positive BLOCK probability (<0.001%).
  const [block, total = 1n] = row.BLOCK.split("/").map(BigInt);
  assert.equal(block === 0n, flags[1] === "1");
  assert(block * 100000n < total);
  return [displayed(laws[0][1], true), displayed(row.PASS, true),
    displayed(row.INCONCLUSIVE, true), displayed(row.expected_launches)];
});
assert.deepEqual(planningRows, guideRows);
console.log("PASS guide agreement, verdict projections and launch costs match the CLI");
for (const [tasks, rounds, chance, rate = ".95"] of skillPlan) {
  const [row] = plan(["--tasks", String(tasks), "--max-rounds", String(rounds), "--margin", "1/10", "--baseline-rate", rate, "--candidate-rate", rate]).scenarios[0].rows;
  assert.equal(row.max_launches, 2 * rounds + 1);
  assert.equal(Math.round(Number(displayed(row.PASS, true).slice(0, -1))) + "%", chance);
}
console.log("PASS the chances in the guide on Claude Code skills match the CLI");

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

// The home page plays five recorded lines of this example. The command still prints them, and still ends with BLOCK.
const place = mkdtempSync(join(tmpdir(), "arci-example-"));
const example = spawnSync(resolve(".venv/bin/arci"), ["check-change", "--example"], {cwd:place, encoding:"utf8", timeout:120000});
rmSync(place, {recursive:true});
assert.equal(example.status, 1, example.stderr);
const said = example.stdout.split("\n");
assert.deepEqual(recordedLines.filter(line => !said.includes(line)), [], "The recorded example on the home page is out of date");
console.log("PASS the example on the home page is what arci check-change --example prints");
