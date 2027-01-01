// The 51 comparisons of our study whose real loss was measured, for the dots and for the game on the home page.
// Every number comes from the published result files. The build stops if they stop fitting each other.
import assert from "node:assert/strict";
import {read} from "../shell.mjs";

// ARCI's own rule, as the first screen uses it.
const rule = new Function(read("home/rule.js") + "return Rule")();
const folder = "../../bench/decafclaw_history/", LIMIT = 5;
const lines = file => read(folder + file).trim().split("\n").slice(1).map(line => line.split(","));
const months = "January February March April May June July August September October November December".split(" ");
const day = date => { const [year, month, number] = date.split("-"); return `${+number} ${months[month - 1]} ${year}`; };

const merged = Object.fromEntries(lines("changes.csv").map(([commit, date]) => [commit.slice(0, 8), day(date)]));
const samples = {};
for (const [sample, version, , letters] of lines("results/samples.csv")) ((samples[sample] ??= {})[version] ??= []).push(letters);
// How many tasks passed in each recorded exam.
const passed = (rows, exams) => [...Array(exams).keys()].map(round => rows.filter(letters => letters[round] === "P").length);
// The exams that ARCI itself saw before it answered. They are not among the 30 that show what is true.
const seen = {};
for (const [run, version, , letters] of lines("results/runs.csv")) ((seen[run] ??= {})[version] ??= []).push(letters);

const MODEL = {"":"Claude Haiku 5.5", luna:"GPT-6 Luna", terra:"GPT-6.1 Terra", sonnet:"Claude Sonnet 5.6"};
// What each change told the agent, in our words. The changes are public: https://github.com/lmorchard/decafclaw/commit/<commit>
const TOLD = {
  b29df38f:"More and clearer rules on how to behave", "0af4d4a2":"An example of how to admit a mistake without flattery", "02c624cc":"Do not say “done” too early, and stop after two failed tries",
  cb0e7dce:"Look at the chat before you search for an answer", "4ec7f96c":"Keep it simple when the question is simple", "7d80f074":"Keep your files in tidy folders",
  a0170aa4:"Change files with the edit tool", d119b5a1:"Keep a checklist for every longer task", a4d0d42f:"Advice on a tool now stands with the tool",
  e4b1b788:"Shorter advice on its notes, with less repetition", "38a7a7e8":"Update your standing instructions if you are asked to", "8bbf34cc":"Never promise to check back later if you cannot",
  "9072e8e8":"Give a short reason with every command", c7779fed:"If a summary leaves out a detail, read the full page", "24dfbccf":"Link to files so that a click opens them",
  "466b5360":"Two files of instructions became one", "77c11b19":"Never cross out words to stress them", a90e4a97:"Clearer words for who and what you are",
  "57728d8c":"Shorter instructions, and a checklist is now optional", ed6f3c79:"Read the guide before you set up a new helper", "999a09cd":"A loaded skill is ready to use, so do not search for it"
};
assert.deepEqual(Object.keys(TOLD).sort(), Object.keys(merged).sort());

// What was compared, and the samples of its two sides. report.py of the study pairs them in the same way.
function parts(name) {
  const [, commit, change] = /^(\w+?)(?:-(luna|haiku-to-luna|terra-to-luna|to-haiku))?$/.exec(name);
  if (change === "to-haiku") return {what:["sonnet", ""], sides:[["999a09cd-sonnet", "new"], ["999a09cd", "new"]]};
  if (change === "haiku-to-luna") return {what:["", "luna"], sides:[[commit, "new"], [commit + "-luna", "new"]]};
  if (change === "terra-to-luna") return {what:["terra", "luna"], sides:[[commit + "-terra", "new"], [commit + "-luna", "new"]]};
  return {date:merged[commit], told:TOLD[commit], what:[change ?? ""], sides:[[name, "old"], [name, "new"]]};
}

export const study = (() => {
  const tables = read(folder + "results/TABLES.md");
  const part = tables.slice(tables.indexOf("## Verdicts that a sample can check"), tables.indexOf("## Runs without a sample"));
  const rows = part.split("\n").filter(line => /^\| `/.test(line)).map(line => line.split("|").slice(1, -1).map(cell => cell.trim()))
    .filter(row => ["PASS", "BLOCK", "INCONCLUSIVE"].includes(row[2]));
  assert.equal(rows.length, 51);
  return rows.map(([name, tasks, verdict, rounds, , , measured, judged]) => {
    const own = name.replace(/`/g, ""), run = own.replace(/\.\d$/, ""), {date, told, what, sides} = parts(run);
    const [loss, low, high] = measured.match(/[+-][\d.]+/g).map(Number), [before, after] = sides.map(([sample, version]) => passed(samples[sample][version], 30));
    const mean = before.reduce((sum, n, i) => sum + n - after[i], 0) / 30 / tasks * 100;
    assert(Math.abs(mean - loss) < .0501, `${run}: the exams lose ${mean}, the table says ${loss}`);
    const [old, next] = ["old", "new"].map(version => passed(seen[own][version], +rounds));
    assert(seen[own].old.length === +tasks && seen[own].old[0].length === +rounds, `${own}: ARCI saw other exams`);
    // The rule gives the recorded answer, and it gives it after the recorded exam, not before.
    const exams = seen[own], all = exams.old.flatMap((letters, i) => [...letters].map((old, round) => ({round, lost:+(old === "P" && exams.new[i][round] !== "P"), won:+(old !== "P" && exams.new[i][round] === "P")})));
    for (let k = 1; k <= +rounds; k++) {
      const so = all.filter(({round}) => round < k), line = rule.weigh(so.length, ...["lost", "won"].map(side => so.reduce((total, one) => total + one[side], 0)), LIMIT);
      assert.equal(k < +rounds || Math.abs(line) < 1 ? "INCONCLUSIVE" : line > 0 ? "PASS" : "BLOCK", k < +rounds ? Math.abs(line) < 1 ? "INCONCLUSIVE" : "an answer after " + k : verdict, own);
    }
    // Which answer is right, if the whole 95% interval of the loss is on one side of the limit.
    const right = high < LIMIT ? "ship" : low > LIMIT ? "stop" : "";
    const answer = {PASS:"ship", BLOCK:"stop", INCONCLUSIVE:"open"}[verdict];
    assert.equal(judged, answer === "open" ? "no verdict to check" : "right");
    assert(answer === "open" || answer === right);
    return {run, date, told, sides:sides.map(side => side.join(" ")), models:what.map(key => MODEL[key]), tasks:+tasks, answer, rounds:+rounds, loss, low, high, right, old, next};
  }).sort((a, b) => a.loss - b.loss);
})();

// Every recorded version took 30 exams. For the strip and for "one exam": its number of tasks, and how many passed in each exam.
export const versions = Object.entries(samples).flatMap(([sample, sides]) => Object.entries(sides).map(([side, rows]) =>
  ({name:sample + " " + side, tasks:rows.length, passed:passed(rows, 30)})));

// What the page says about these numbers. Nobody can change a file without changing the sentences too.
{
  const count = (rows, test) => rows.filter(test).length, sum = list => list.reduce((a, b) => a + b, 0), clear = study.filter(s => s.right);
  const first = (s, exams) => sum(s.old.slice(0, exams).map((n, i) => n - s.next[i])) / Math.min(exams, s.rounds) / s.tasks * 100;
  const says = loss => loss > LIMIT ? "stop" : "ship";
  assert.deepEqual(["ship", "stop", "open"].map(answer => count(study, s => s.answer === answer)), [33, 6, 12]);
  assert.deepEqual([clear.length, count(clear, s => s.right === "ship"), count(clear, s => s.answer === s.right), count(clear, s => s.answer === "open")], [47, 36, 39, 8]);
  assert(study.every(s => s.right || s.answer === "open"), "ARCI could not tell in the four that even 30 exams leave open");
  assert(study.every(s => s.answer !== "open" || s.rounds === 20), "Each open one used all 20 exams");
  // The average of at most three exams, held against the limit. Both misses are cases that ARCI left open.
  const misses = clear.filter(s => says(first(s, 3)) !== s.right);
  assert.deepEqual(misses.map(s => s.run).sort(), ["38a7a7e8-haiku-to-luna", "8bbf34cc-haiku-to-luna"]);
  assert(misses.every(s => s.right === "stop" && s.answer === "open"));
  // The average of all exams that ARCI saw is on the right side in every case. In the open ones, more exams than ARCI's own were needed to know it.
  assert(clear.every(s => says(first(s, s.rounds)) === s.right));
  // The 51: 21 changes, 13 of them again with a second model, and 17 switches of the model. All stops are one switch, at six versions.
  const switched = study.filter(s => s.models.length > 1), same = study.filter(s => s.models.length < 2), luna = same.filter(s => s.models[0] === "GPT-6 Luna");
  assert.deepEqual([same.length - luna.length, luna.length, switched.length, new Set(same.map(s => s.told)).size], [21, 13, 17, 21]);
  const stops = study.filter(s => s.answer === "stop");
  assert(stops.every(s => s.models.join() === "Claude Haiku 5.5,GPT-6 Luna") && new Set(stops.map(s => s.sides[0])).size === 6);
  assert.deepEqual([count(study, s => s.answer === "open" && s.low > LIMIT), count(study, s => s.answer === "open" && s.loss > LIMIT)], [5, 6]);
  // Three exams, drawn again and again from the 30 of each version, for the last of the five cases.
  const threes = list => list.flatMap((a, i) => list.slice(0, i).flatMap((b, j) => list.slice(0, j).map(c => a + b + c)));
  const fifth = study.find(s => s.run === "38a7a7e8-haiku-to-luna"), [before, after] = fifth.sides.map(side => threes(versions.find(v => v.name === side).passed));
  const ships = sum(before.map(x => count(after, y => says((x - y) / 3 / fifth.tasks * 100) === "ship"))) / before.length / after.length;
  assert.equal(Math.round(ships * 100), 19, "Three exams say ship in " + ships);
  const needed = study.filter(s => s.answer !== "open").map(s => s.rounds);
  assert.deepEqual([needed.length, count(needed, n => n <= 6), Math.max(...needed)], [39, 22, 20]);
  // One exam of each version, drawn from the 30: how often it is wrong on average.
  const of = Object.fromEntries(versions.map(v => [v.name, v.passed]));
  const wrong = sum(clear.map(s => { const [a, b] = s.sides.map(side => of[side]); return sum(a.map(x => count(b, y => says((x - y) / s.tasks * 100) !== s.right))) / 900; }));
  assert(Math.abs(wrong - 5.2) < .05, "One exam is wrong in " + wrong);
  const pairs = versions.flatMap(v => [...Array(15).keys()].map(i => v.passed[2 * i + 1] - v.passed[2 * i]));
  assert.deepEqual([versions.length, pairs.length, count(pairs, d => d < 0), count(pairs, d => d > 0), count(pairs, d => !d)], [72, 1080, 378, 387, 315]);
}

// The same for the script of the page. Each number of passed tasks is one letter, because no version has more than 83 tasks.
const letters = numbers => numbers.map(n => String.fromCharCode(n + 40)).join("").replace(/\\/g, "~");
assert(versions.every(({tasks}) => tasks < 84));
const names = Object.values(MODEL), sides = versions.map(v => v.name);
export const packed = [
  ["MODELS", names],
  ["STUDY", study.map(s => [s.models.map(name => names.indexOf(name)), s.told ?? "", s.date ?? "", s.tasks, s.answer, s.right, s.loss, s.low, s.high, ...s.sides.map(side => sides.indexOf(side)), letters(s.old), letters(s.next)])],
  ["EXAMS", versions.map(v => [v.tasks, letters(v.passed)])],
].map(([name, value]) => `const ${name} = ${JSON.stringify(value).replace(/<\//g, "<\\/")};`).join("\n");
