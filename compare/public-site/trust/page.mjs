// How far to trust ARCI: what has to be true, what can still go wrong, and how it was tested.
// The build stops here if a number in the words and a published result disagree.
import assert from "node:assert/strict";
import {page, read} from "../shell.mjs";
import {hundred, once, wrong} from "../home/proof.mjs";
import {versions} from "../home/study.mjs";

const plain = file => read("../../" + file).replace(/\s+/g, " ");
const sum = list => list.reduce((total, value) => total + value, 0);

// The study of real changes: comparisons, ship, stop and can't tell yet, by run. What was checked has a count of right answers.
const study = plain("bench/decafclaw_history/README.md");
const runs = [...study.matchAll(/\| \d \| [^|]+((?:\| *\d* *){7})\|/g)].map(run => run[1].split("|").slice(1).map(cell => cell.trim() && +cell));
const checked = runs.filter(run => run[4] !== ""), [open, ...others] = runs.filter(run => run[4] === "");
assert.deepEqual([runs.length, ...[0, 1, 2, 3, 4, 5].map(cell => sum(checked.map(run => run[cell])))], [6, 51, 33, 6, 12, 39, 0]);
assert.deepEqual([open.slice(0, 4), others.length], [[7, 7, 0, 0], 0]);
assert(study.includes("It looks at the first tool only") && study.includes("The 6 BLOCKs come from run 9, which we added later"), "The study says something else");

// The live test of Random Launch Order.
const live = plain("bench/random_order/live/README.md");
for (const words of ["2,880 in four runs of the real command, and 12,000 in 10 recorded campaigns", "That gives 20,000 campaigns", "With the margin exactly at the loss, both verdicts are wrong"])
  assert(live.includes(words), "The live test no longer says: " + words);

// The conditions have six points in the guide and on the page.
const guide = read("../../docs/recipes/check-change.md").split("## When the error bound applies")[1].split("\n## ")[0], html = read("trust/page.html");
assert.deepEqual([guide.match(/^- /gm).length, html.match(/<li>/g).length], [6, 6], "The conditions");
// What goes wrong without each of them, and where an option helps.
for (const [file, words] of [["STATISTICS.md", "No peeking, no outcome-dependent extension"], ["STATISTICS.md", "does not license retrying an unchanged candidate until it passes"],
  ["recipes/check-change.md", "File contents and matching outcomes cannot tell you whether the model ran again"], ["recipes/check-change.md", "allow such an effect, under conditions of their own"],
  ["recipes/check-change.md", "a real loss can hide behind it, and the limit for a wrong PASS does not hold any more"], ["recipes/check-change.md", "so it helps neither of them"],
  ["recipes/check-change.md", "It may change with the time of day, in a bad minute of a service or because a version runs second"], ["STATISTICS_RANDOM_CASES.md", "has a chance of at most `n` times 2.5%"]])
  assert(plain("docs/" + file).includes(words), file + " no longer says: " + words);

// The 17 comparisons behind the 24 in 100, for the button: the tasks, and how many of them passed in each of the 30 exams of the
// old and of the new version. All pairs of exams together give the number on the page.
const replays = read("../../bench/decafclaw_history/results/TABLES.md").split("## Replays of each change as it was, and undone")[1].split("\n## ")[0];
const even = [...replays.matchAll(/^\| `([\w-]+)` \| ([+-][\d.]+) /gm)].filter(([, name, loss]) => !name.includes("-to-") && +loss <= 0).map(([, name]) =>
  ["old", "new"].map(side => versions.find(v => v.name === name + " " + side))).map(([before, after]) => [before.tasks, before.passed, after.passed]);
const share = test => Math.round(sum(even.map(([, before, after]) => sum(before.map(a => after.filter(b => test(b - a)).length)))) / (9 * even.length));
assert.deepEqual([even.length, share(d => d < 0), share(d => d > 0), share(d => !d)], [17, once, 48, 28]);
assert(even.every(([tasks, before, after]) => before.length === 30 && after.length === 30 && tasks < 84 && sum(after) >= sum(before)), "A new version is worse in all exams together");

const bars = `<div class="kept">` + [["ship", wrong.ship], ["stop", wrong.stop]].map(([answer, share]) =>
  `<p><span>Wrong “${answer}”</span> <b>${share} in 100</b><i style="width:${(share / 2.5 * 100).toFixed(1)}%"></i></p>`).join("") + `<p class="most">What we allow: 2.5 in 100, or 1 in 40</p></div>`;

export const route = "/trust/";
const fill = {once, onceDots:hundred(once), noneDots:hundred(0), mine:"<i></i>".repeat(20), bars};
export const trustPage = () => page({route, title:"How far can you trust ARCI? | ARCI",
  description:"ARCI says ship for a version that is worse than your limit at most 1 time in 40. What has to hold for that, what can still go wrong, and how we tested it.",
  main:html.replace(/\{\{(\w+)\}\}/g, (_, key) => fill[key]), css:read("trust/style.css"),
  script:"const EXAMS = " + JSON.stringify(even) + ";\n\n" + read("trust/page.js")});
