// The finding about missing grades. Python counted the pairs for docs/results/compare-check.md.
// This file counts them again from the same public table, with the range of the Compare page.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {runInNewContext} from "node:vm";
import {gunzipSync} from "node:zlib";
import {footer, github, header, maintainer, origin, read, theme} from "./shell.mjs";
import {code} from "./copy.mjs";

export const route = "/research/missing-grades/";
export const headline = "Missing grades could undo 1 in 9 clear Terminal-Bench wins";
export const title = headline + " | ARCI";
export const description = "Just 2.3% of the runs we counted in 64 Terminal-Bench submissions have no grade. They could make the lead unclear in 146 of 1,330 clear wins. See all pairs.";
export const imageAlt = "1,330 pairs of public Terminal-Bench submissions with a clear winner, one dot each. In 146 of them, drawn as red rings, the missing grades could undo the win.";
export const dataset = "https://huggingface.co/datasets/harborframework/terminal-bench-2-leaderboard/tree/572b2614be2c0cb2527e14f5b1e4026f1072e6c1";
const file = path => new URL("../../" + path, import.meta.url);
const n = value => value.toLocaleString("en-US");
const RUNS = 5, FEW = 10;

// The website of Terminal-Bench 2.0 scores runs with these errors. A missing grade is then a fail.
// It leaves out a run with any other error.
const rule = "https://github.com/harbor-framework/terminal-bench-docs/blob/0e45024155b459d1d50fb84f4733e30257bcb9a8/supabase/schema.sql#L878-L887";
const scored = ["", "AgentTimeoutError", "VerifierTimeoutError", "PermissionError", "RewardFileNotFoundError", "NonZeroAgentExitCodeError"];
const shown = "https://web.archive.org/web/20260716155918/https://www.tbench.ai/leaderboard/terminal-bench/2.0";
const today = "https://github.com/harbor-framework/terminal-bench/blob/bcbb24f5f9ce513c06bd7a1c76e056dd08e4e5b6/leaderboard/SUBMIT.md";
const closed = "https://huggingface.co/datasets/harborframework/terminal-bench-2-leaderboard/blob/572b2614be2c0cb2527e14f5b1e4026f1072e6c1/README.md";
const mixed = "https://github.com/harbor-framework/terminal-bench-1/issues/1460#issuecomment-7595678911";
const recorded = ([, , , outcome]) => ({pass:"P", fail:"F"})[outcome] ?? "E";
const website = ([, , , outcome, error]) => !scored.includes(error) ? "E" : outcome === "pass" ? "P" : "F";

// All public runs: submission, test, runs.
const {trials, tests} = (() => {
  const [head, ...lines] = gunzipSync(readFileSync(file("research/independent-review-2026-12/data/tb2_trials.csv.gz"))).toString("utf8").trimEnd().split(/\r?\n/);
  const columns = head.split(","), trials = new Map(), tests = new Set();
  for (const line of lines) {
    const fields = line.split(",");
    assert(fields.length === columns.length && !line.includes('"'), "A quoted field");
    const row = Object.fromEntries(columns.map((name, i) => [name, fields[i]]));
    const test = row.task.replace(/^terminal-bench\//, "").replace("windows-3-11", "windows-3.11");
    tests.add(test);
    if (!trials.has(row.submission)) trials.set(row.submission, new Map());
    const all = trials.get(row.submission);
    if (!all.has(test)) all.set(test, []);
    // A time without a zone is UTC. Compared as text, to the microsecond.
    all.get(test).push([row.started_at.replace(/(?:Z|\+00:00)$/, "").padEnd(26, "0"), row.trial, row.task_checksum, row.outcome, row.exception, row.agent_started_at]);
  }
  assert(![...trials.values()].some(all => [...all.values()].flat().some(([time]) => !/^\d{4}-\d\d-\d\dT[\d:.]+$/.test(time))));
  return {trials, tests};
})();
// Every submission graded with the usual checks, as five marks per test: P passed, F failed, E no grade.
function submissions(mark = recorded) {
  const names = [...tests].sort(), kept = [];
  for (const [name, all] of trials) {
    if (names.some(test => (all.get(test)?.length ?? 0) < RUNS)) continue;
    const runs = names.map(test => all.get(test).sort(([a, x], [b, y]) => a < b ? -1 : a > b ? 1 : x < y ? -1 : 1).slice(0, RUNS));
    kept.push({name, checks:runs.map(([first]) => first[2]).join(), runs});
  }
  const votes = new Map(kept.map(one => [one.checks, []]));
  for (const one of kept) votes.get(one.checks).push(one);
  const usual = [...votes.values()].sort((a, b) => b.length - a.length)[0];
  assert.deepEqual([trials.size - kept.length, kept.length - usual.length], [3, 8]);
  return usual.sort((a, b) => a.name < b.name ? -1 : 1).map(({name, runs}) => side(name,
    runs.map(five => five.map(mark).join("")),
    runs.flat().filter(run => mark(run) === "E").map(run => run[4])));
}
// The score over all runs of a submission: the average over the tests, without the runs marked E.
function score(name, mark) {
  const rates = [...trials.get(name).values()].map(runs => runs.map(mark).filter(one => one !== "E")).filter(runs => runs.length)
    .map(runs => runs.filter(one => one === "P").length / runs.length);
  return average(rates);
}
export function side(name, marks, errors = []) {
  const [pass, fail, none] = [..."PFE"].map(mark => marks.map(five => five.split(mark).length - 1));
  const [passes, fails, missing] = [pass, fail, none].map(values => values.reduce((a, b) => a + b, 0));
  return {name, pass, fail, none, passes, fails, missing, errors};
}

const command = read("../second-opinion.js"), {lower} = runInNewContext(command + "\nArciCompare");
const TOUCH = 1e-9; // a range this close to zero reaches it
assert(command.includes("TOUCH = 1e-9,"), "The command draws the line somewhere else");
const average = values => values.reduce((a, b) => a + b, 0) / values.length;
// The average change with its 95% range, when each test lies between its worst and its best.
function range(worst, best = worst) {
  const low = lower(worst), high = -lower(best.map(value => -value));
  return {worst:average(worst), best:average(best), low, high, word:low > TOUCH ? "second" : high < -TOUCH ? "first" : "cannot tell"};
}
// The marks E left out, and counted both ways.
function undo(first, second) {
  const tests = [...first.pass.keys()], graded = tests.filter(i => first.none[i] < RUNS && second.none[i] < RUNS);
  const rate = (side, i) => side.pass[i] / (RUNS - side.none[i]);
  return {tests, graded, rate, ignored:range(graded.map(i => rate(second, i) - rate(first, i))),
    both:range(tests.map(i => (second.pass[i] - first.pass[i] - first.none[i]) / RUNS), tests.map(i => (second.pass[i] + second.none[i] - first.pass[i]) / RUNS))};
}
function judge(first, second) {
  const {tests, graded, rate, ignored, both} = undo(first, second);
  return {first, second, ignored, both,
    fails:range(tests.map(i => (second.pass[i] - first.pass[i]) / RUNS)),
    // Every gap counts against one side.
    against:{first:range(tests.map(i => (second.pass[i] + second.none[i] - first.pass[i]) / RUNS)),
      second:range(tests.map(i => (second.pass[i] - first.pass[i] - first.none[i]) / RUNS))},
    rates:[first, second].map(side => average(graded.map(i => rate(side, i)))), graded:graded.length};
}

const overTenth = ({pass, missing}) => missing > RUNS * pass.length / 10;

// What three ways of treating a missing grade say about every pair of these submissions.
export function count(sides) {
  const pairs = sides.flatMap((first, i) => sides.slice(i + 1).map(second => judge(first, second)));
  const clear = pairs.filter(pair => pair.ignored.word !== "cannot tell"), undone = clear.filter(pair => pair.both.word !== pair.ignored.word);
  const tests = sides[0].pass.length, many = overTenth;
  const part = keep => [pairs, clear, undone].map(list => list.filter(({first, second}) => keep(first) && keep(second)).length);
  const counted = {
    submissions:sides.length, runs:sides.length * tests * RUNS, "runs without a grade":sides.reduce((sum, side) => sum + side.missing, 0),
    pairs:pairs.length, "ignored, settled":clear.length, "ignored, settled, could be undone":undone.length,
    "counted both ways, settled":pairs.filter(pair => pair.both.word !== "cannot tell").length,
    "over a tenth missing":sides.filter(many).length,
    "over a tenth missing, runs without a grade":sides.filter(many).reduce((sum, side) => sum + side.missing, 0),
    "undone, same winner if missing is a fail":undone.filter(pair => pair.fails.word === pair.ignored.word).length,
    "undone, other winner":undone.filter(({ignored:{word}, against}) => against[word].word !== "cannot tell").length,
    "ignored, a test left out":pairs.filter(pair => pair.graded < tests).length,
    "ignored, most tests left out":Math.max(...pairs.map(pair => tests - pair.graded))
  };
  for (const [name, keep] of [["without the over a tenth", side => !many(side)], ["at most 10 missing each", side => side.missing <= FEW]]) {
    const [all, wins, lost] = part(keep);
    Object.assign(counted, {[name + ", pairs"]:all, [name + ", settled"]:wins, [name + ", could be undone"]:lost});
  }
  const ahead = undone.filter(({ignored:{word}, against}) => against[word].worst * (word === "second" ? 1 : -1) < -1e-12);
  Object.assign(counted, {"undone, other side could be ahead":ahead.length,
    "without the over a tenth, other side could be ahead":ahead.filter(({first, second}) => !many(first) && !many(second)).length});
  return {pairs, counted};
}
// All pairs of the finished table in Python's words, as one number: both programs must agree on every pair.
export function fingerprint(csv) {
  const [head, ...rows] = csv.trimEnd().split("\n").map(line => line.split(","));
  const columns = ["first", "second", "winner_gaps_left_out", "winner_gaps_counted_both_ways", "winner_gaps_counted_as_fails"].map(name => head.indexOf(name));
  const words = {first:"worse", second:"better", "cannot tell":"cannot tell"};
  const lines = rows.map(row => columns.map((at, i) => i < 2 ? row[at] : words[row[at]]).join() + "\n");
  return parseInt(createHash("sha256").update(lines.join("")).digest("hex").slice(0, 12), 16);
}

export function missingGrades() {
  const sides = submissions(), {pairs, counted} = count(sides), tests = sides[0].pass.length;
  const errors = sides.flatMap(side => side.errors), named = name => errors.filter(error => error === name).length;
  const saved = JSON.parse(read("../../research/compare-check/terminal-bench.json"));
  assert.equal(errors.length, counted["runs without a grade"]);
  const full = new Set(sides.filter(overTenth).map(side => side.name)), left = submissions(website), clear = left.flatMap((first, i) => left.slice(i + 1).map(second => ({...undo(first, second), few:![first, second].some(({name}) => full.has(name))}))).filter(({ignored}) => ignored.word !== "cannot tell");
  const lost = list => list.filter(({ignored, both}) => both.word !== ignored.word).length, few = clear.filter(pair => pair.few);
  Object.assign(counted, {"website's rule, runs left out":left.reduce((sum, side) => sum + side.missing, 0), "website's rule, settled":clear.length,
    "website's rule, could be undone":lost(clear), "website's rule without the over a tenth, settled":few.length, "website's rule without the over a tenth, could be undone":lost(few)});
  for (const [name, value] of Object.entries(counted)) assert.equal(value, saved[name], "Python and JavaScript differ: " + name);
  // Every run that the website leaves out here is one without a grade.
  assert.equal(left.flatMap(side => side.errors).length, errors.filter(error => !scored.includes(error)).length);

  const rows = pairs.map(({first, second, ignored, both, fails}) => [
    ...[first, second].flatMap(side => [side.name, side.passes, side.fails, side.missing]), ignored.word, both.word, fails.word]);
  assert(rows.flat().every(value => /^[\w. -]+$/.test(value) && !/^[-+=@]/.test(value)), "A name a spreadsheet could misread");
  const csv = ["first,first_passed,first_failed,first_no_grade,second,second_passed,second_failed,second_no_grade,winner_gaps_left_out,winner_gaps_counted_both_ways,winner_gaps_counted_as_fails",
    ...rows.map(row => row.join(","))].join("\n") + "\n";
  assert.equal(fingerprint(csv), saved["fingerprint of all pairs"], "Python and JavaScript differ on a pair");
  const example = pairs.find(({first, second}) => first.name === "Terminus2__Kimi-k2.5" && second.name === "grok-cli__grok-4.20-0309-reasoning");
  const table = read("../../research/compare-check/leaderboard-2026-07-16.csv").split("\n").map(line => line.split(","));
  const listed = [["Terminus 2", "Kimi K2.5"], ["Grok CLI", "Grok 4.20 Reasoning"]].map(([agent, model]) => {
    const found = table.filter(row => row[0] === agent && row[1] === model);
    assert.equal(found.length, 1);
    return Number(found[0][2]);
  });
  const board = [example.first, example.second].map(({name}, i) => {
    const runs = [...trials.get(name).values()].flat(), rebuilt = score(name, website);
    assert(Math.abs(rebuilt - listed[i]) < 1e-9, "The rule does not give the score that was shown");
    return {listed:listed[i], fails:score(name, run => website(run) === "P" ? "P" : "F"), runs:runs.length, counted:runs.filter(run => website(run) !== "E").length, gaps:runs.filter(run => recorded(run) === "E").length,
      started:runs.filter(run => recorded(run) === "E" && run[5]).length};
  });
  return {saved, csv, example, board, sides, tests,
    causes:[["Unspecified (RuntimeError)", named("RuntimeError")], ["Agent setup timed out", named("AgentSetupTimeoutError")],
      ["Agent timed out", named("AgentTimeoutError")], ["Grader timed out", named("VerifierTimeoutError")]]};
}

// One dot per pair with a clear winner, the undone ones first. Two repeated tiles keep the drawing small.
export function dots(saved, across) {
  const all = saved["ignored, settled"], red = saved["ignored, settled, could be undone"], down = all / across;
  assert(Number.isInteger(down));
  const rest = red % across, full = (red - rest) / across;
  const id = "wins" + across;
  // Rings and full dots, so that nobody has to tell red from grey.
  const tile = (name, look) => `<pattern id="${id}${name}" width="10" height="10" patternUnits="userSpaceOnUse"><circle cx="5" cy="5" ${look}/></pattern>`;
  return `<svg class="wins" viewBox="0 0 ${across * 10} ${down * 10}" role="img" aria-label="${imageAlt}"><defs>${tile("a", 'r="3" fill="none" stroke="#d8323c" stroke-width="1.8"')}${tile("b", 'r="3.4" fill="#748a96"')}</defs>` +
    `<g><path fill="url(#${id}a)" d="M0 0H${across * 10}V${full * 10}H${rest * 10}v10H0z"/><path fill="url(#${id}b)" d="M${rest * 10} ${full * 10}H${across * 10}V${down * 10}H0V${full * 10 + 10}H${rest * 10}z"/></g></svg>`;
}
export const key = saved => `<p class="wins-key"><span>${saved["ignored, settled, could be undone"]} could be undone</span><span>${n(saved["counted both ways, settled"])} wins stand</span></p>`;

const {comparisons, main, plain} = JSON.parse(read("../../research/compare-check/results.json")).cells
  .find(({situation, tests, change}) => situation === "complete" && tests === 60 && change === "better");
assert.equal(comparisons, 1000);
const price = [main.better, plain.better];
const points = value => (value < 0 ? "−" : "+") + Math.abs(100 * value).toFixed(1);
export const bib = `@misc{arci2026missing,
  author = {{ARCI}},
  title = {Missing grades could undo 1 in 9 clear {Terminal-Bench} wins},
  year = {2026},
  note = {Maintained by ${maintainer.name}},
  url = {${origin + route}}
}
`;

export function missingPage({saved, example, board, causes, sides, tests}, day) {
  const {first, second, ignored, both, rates, graded} = example;
  assert.deepEqual([first.passes, second.passes, first.missing, second.missing, graded], [189, 189, 14, 138, 89]);
  assert.equal(second.missing, Math.max(...sides.map(side => side.missing)));
  assert(both.worst < 0 && saved["undone, other side could be ahead"] === 13);
  assert(ignored.word === "second" && both.word === "cannot tell");
  const total = saved["runs without a grade"], named = causes.reduce((sum, [, count]) => sum + count, 0);
  const same = saved["undone, same winner if missing is a fail"], undone = saved["ignored, settled, could be undone"];
  assert.equal(saved["undone, other winner"], 0);
  const one = (lost, wins) => "1 in " + Math.round(wins / lost);
  assert.equal(one(undone, saved["ignored, settled"]), "1 in 9");
  assert.equal(one(saved["without the over a tenth, could be undone"], saved["without the over a tenth, settled"]), "1 in 15");
  assert.equal((100 * total / saved.runs).toFixed(1), "2.3");
  assert.equal(saved["over a tenth missing"], 3);
  assert(Math.abs(saved["over a tenth missing, runs without a grade"] / total - .47) < .01);
  const left = saved["website's rule, runs left out"], percent = value => (100 * value).toFixed(1) + "%";
  assert.equal(one(saved["website's rule, could be undone"], saved["website's rule, settled"]), "1 in 14");
  assert.equal(one(saved["website's rule without the over a tenth, could be undone"], saved["website's rule without the over a tenth, settled"]), "1 in 33");
  assert.equal(saved["without the over a tenth, other side could be ahead"], 0);
  assert.deepEqual([saved["website, submissions"], saved["website, shown score rebuilt"], saved["website, of these, no standard error"], saved["website, missing as a fail gives another score"],
    saved["website, of these, shown score rebuilt"], saved["website, of these, shown score is missing as a fail"]], [75, 51, 6, 28, 18, 0]);
  assert(board[1].gaps === 163 && board[1].started === 0 && board[1].listed > board[0].listed && board[1].fails < board[0].fails);
  const row = (label, pairs, wins, lost) => `<tr><th scope="row">${label}</th><td>${n(pairs)}</td><td>${n(wins)}</td><td>${lost} (${one(lost, wins).replaceAll(" ", "&nbsp;")})</td></tr>`;
  const name = side => side.name.replaceAll("__", " · ");
  const line = (one, rate) => `<tr><th scope="row">${name(one)}</th><td>${one.passes}</td><td>${one.fails}</td><td>${one.missing}</td><td>${(100 * rate).toFixed(1)}%</td></tr>`;
  return `<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' data:; style-src 'unsafe-inline'; font-src data:; base-uri 'none'; form-action 'none'; connect-src 'none'; object-src 'none'">
<title>${title}</title>
<meta name="description" content="${description}">
<link rel="canonical" href="${origin + route}">
<link rel="icon" href="/favicon.png">
<meta property="og:url" content="${origin + route}">
<meta property="og:title" content="${headline}">
<meta property="og:description" content="${description}">
<meta property="og:type" content="article">
<meta property="og:site_name" content="ARCI">
<meta property="og:image" content="${origin + route}missing-grades.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="${imageAlt}">
<meta name="twitter:card" content="summary_large_image">
<style>
${theme}${read("prose.css")}${read("research.css")}</style>
</head><body class="research">
<a class="skip" href="#main">Skip to content</a>
${header(route)}
<main id="main">
<div class="band">
<div>
<p class="kind"><a href="/research/">Research</a>, published ${day}</p>
<h1>${headline.replace("Terminal-Bench", '<span class="nw">$&</span>')}</h1>
<p>Terminal-Bench is a public test for AI agents. We compared ${saved.submissions} submissions to version 2.0 with each other, ${n(saved.pairs)} pairs in all. Just 2.3% of the runs we counted hit an error and have no grade. Leave those runs out, and ${n(saved["ignored, settled"])} pairs have a clear winner. In <strong>${undone} of them</strong>, the missing grades could undo the win: the lead would no longer be clear. In ${saved["undone, other side could be ahead"]} of those, the other side could even be ahead.</p>
<p>The gaps are uneven. Three submissions hold almost half of them. Without those three, it is 1&nbsp;in&nbsp;15. With <a href="#leaderboard">the leaderboard’s own rule</a> for such runs, it is 1&nbsp;in&nbsp;14. With both, it is 1&nbsp;in&nbsp;33.</p>
<div class="actions"><a class="btn" href="/compare/">Check your own results</a><a href="pairs.csv" download>All ${n(saved.pairs)} pairs (CSV)</a></div>
</div>
<figure>
<figcaption>${n(saved["ignored, settled"])} pairs with a clear winner. In the red rings, the missing grades could undo it.</figcaption>
${dots(saved, 38)}
${key(saved)}
</figure>
</div>
<section class="detail" id="example">
<div><h2>How can a gap make a winner?</h2></div>
<div><p>Take two of the submissions. Each passed ${first.passes} of the ${n(tests * RUNS)} runs that we counted.</p>
<div class="scroll" role="region" aria-label="Two submissions" tabindex="0"><table>
<caption>The pass rate leaves out the runs without a grade</caption>
<thead><tr><th scope="col">Submission</th><th scope="col">Passed</th><th scope="col">Failed</th><th scope="col">No grade</th><th scope="col">Pass rate</th></tr></thead>
<tbody>${line(first, rates[0])}${line(second, rates[1])}</tbody></table></div>
<p>Leave out the runs without a grade, and the second one is the clear winner, ${(100 * ignored.worst).toFixed(1)} points ahead. With luck included, that is ${points(ignored.low)} to ${points(ignored.high)} (the 95% range), all above zero. But nobody knows how its ${second.missing} missing runs would have gone. Depending on the gaps on both sides, it is anywhere from ${Math.abs(100 * both.worst).toFixed(1)} points behind to ${(100 * both.best).toFixed(1)} ahead. With luck included, it is ${points(both.low)} to ${points(both.high)}. That is no clear win.</p>
<p>We chose this pair because it is easy to follow. It is an extreme one: the second submission has the most gaps of all ${saved.submissions}. The pass rate is the average over the ${tests} tests, so it is not simply ${second.passes} of ${second.passes + second.fails}.</p>
</div></section>
<section class="detail" id="uneven">
<div><h2>Is it 1 in 9 everywhere?</h2></div>
<div><p>No. Three submissions each lack more than a tenth of their grades. Together they hold ${saved["over a tenth missing, runs without a grade"]} of the ${total} gaps, and each of them is in 63 pairs. Without them, fewer wins could be undone, and in none of those could the other side be ahead.</p>
<div class="scroll" role="region" aria-label="Clear wins that could be undone" tabindex="0"><table>
<thead><tr><th scope="col">Submissions</th><th scope="col">Pairs</th><th scope="col">Clear wins</th><th scope="col">Could be undone</th></tr></thead>
<tbody>${row("All " + saved.submissions, saved.pairs, saved["ignored, settled"], undone)}${row("Without those three", saved["without the over a tenth, pairs"], saved["without the over a tenth, settled"], saved["without the over a tenth, could be undone"])}${row("At most " + FEW + " of " + tests * RUNS + " grades missing on each side", saved["at most 10 missing each, pairs"], saved["at most 10 missing each, settled"], saved["at most 10 missing each, could be undone"])}</tbody></table></div>
</div></section>
<section class="detail" id="crashed-runs">
<div><h2>Should a crashed run count as a fail?</h2></div>
<div><p>It depends on the cause. If the agent did not finish the task, count a fail. If the grader broke or a service was down, nobody knows the result. If you cannot tell which it was, show the score both ways. Keep a grade that the grader gave, even after a timeout. But look at the zeros: some programs write one when a run crashes. And choose the rule before you see the scores.</p>
<p>Here, counting every gap as a fail keeps the winner in ${same} of the ${undone} pairs. The other ${undone - same} become “can’t tell yet”. However we fill the gaps, the other side never becomes the clear winner.</p>
<h3>The error recorded for each of the ${total} gaps</h3>
<div class="bars causes" role="group" aria-label="Recorded errors of the ${total} runs without a grade">
${[...causes, ["Other errors", total - named]].map(([label, count]) => `<div><b>${label}</b><span><i style="width:${(100 * count / total).toFixed(1)}%"></i></span><strong>${count}</strong></div>`).join("\n")}</div>
<p>The data names the type of error, not who caused it. So we tried all ${total} both ways, the agent timeouts too.</p>
</div></section>
<section class="detail" id="leaderboard">
<div><h2>What does the leaderboard do?</h2></div>
<div><p>It leaves most of these runs out. <a href="${rule}">The rule is in the public code of its website</a>. After an agent timeout, a grader timeout and three other errors, a run without a grade counts as a fail. After any other error, the run does not count at all. Of the ${total} gaps here, that makes ${total - left} fails and leaves out ${left}.</p>
<p>With this rule, we count ${n(saved["website's rule, settled"])} pairs with a clear winner. The runs it leaves out could undo ${saved["website's rule, could be undone"]} of them, 1&nbsp;in&nbsp;14, again each pair on its own. If we also leave out the three submissions with the most gaps, it is ${saved["website's rule without the over a tenth, could be undone"]} of ${n(saved["website's rule without the over a tenth, settled"])}, 1&nbsp;in&nbsp;33. The pairs and what we call a clear win are ours, not the leaderboard’s.</p>
<p>The rule can decide who is ahead. On <a href="${shown}">the leaderboard of 16 July 2026</a>, the two submissions above have ${percent(board[0].listed)} and ${percent(board[1].listed)}. The rule counts ${board[0].counted} of the ${board[0].runs} runs of the first one, and ${board[1].counted} of all ${board[1].runs} runs of the second one. With every gap as a fail, all these runs give ${percent(board[0].fails)} and ${percent(board[1].fails)}, and the first one is slightly ahead. The rule can be fair here: in all ${board[1].gaps} ungraded runs of the second one, no start of the agent is recorded. But the table does not show how many runs were left out.</p>
<details><summary>How we checked the rule</summary>
<p>We used the rule to compute a score for each of the ${saved["website, submissions"]} submissions in the public data, from all its runs. Then we looked for that score on the leaderboard. ${saved["website, shown score rebuilt"]} submissions fit a row exactly: the score and the standard error are the same. (For ${saved["website, of these, no standard error"]} of them, neither side has a standard error.) For ${saved["website, missing as a fail gives another score"]} submissions, the score changes if every gap counts as a fail instead. With the rule, ${saved["website, of these, shown score rebuilt"]} of these fit a row. With every gap as a fail, none does.</p>
<p>The other ${saved["website, submissions"] - saved["website, shown score rebuilt"]} submissions fit no row. Two rows fit the runs of two submissions taken together, as <a href="${mixed}">someone else had found</a>.</p></details>
<p>Version 2.0 is old, and <a href="${closed}">its submissions are closed</a>. For the current version, <a href="${today}">the guide for submissions</a> says that a run with an error counts as zero and is not left out.</p>
</div></section>
<section class="detail" id="method">
<div><h2>When is a win clear?</h2></div>
<div><p>Every submission ran the same ${tests} tests, and we count the first five runs of each. Every test has the same weight. For each pair we take the average difference over the tests and its 95% range, also called a confidence interval. If the whole range lies on one side of zero, we call it a clear win. Others call it statistically significant.</p>
<p>“Could be undone” means that the range reaches zero when we fill the gaps in the worst way for the winner. It does not mean that the win is wrong. We do this for each pair on its own, so the ${undone} cases cannot all happen at once.</p>
<ul>
<li>The 95% is meant for one comparison, planned in advance, of tests that do not affect each other, in files that hide no failed run. We could not check the last two. Here it is a yardstick for ${n(saved.pairs)} pairs that share submissions, and we did not correct for their number.</li>
<li>This is not a ranking of the agents. We ran none of them.</li>
<li>If one side has no grade at all for a test, leaving out the gaps leaves out the test. That is at most ${saved["ignored, most tests left out"]} of the ${tests}. When we fill the gaps, all ${tests} count.</li>
<li>Another 11 public submissions are left out. Three ran each test only once. In eight, the files of at least one test have another checksum, so it may not be the same test.</li>
<li>We knew the 1&nbsp;in&nbsp;9 first. We added the 1&nbsp;in&nbsp;15, the 1&nbsp;in&nbsp;23, the ${saved["undone, other side could be ahead"]} and the count with gaps as fails later, and the 1&nbsp;in&nbsp;14 and 1&nbsp;in&nbsp;33 on 26 December 2026. Until then, this page said only that the leaderboard may have its own rule.</li>
</ul></div></section>
<section class="detail" id="your-results">
<div><h2>Check your own results</h2></div>
<div><p>Put the number of runs without a grade next to every score. If there are any, try them both ways before you name a winner. <code>arci compare</code> does that for two result files:</p>
${code("pip install agent-reliability-ci\narci compare old.jsonl new.jsonl")}
<p>It also takes two job folders from Harbor, the program that runs Terminal-Bench:</p>
${code("arci compare jobs/old jobs/new")}
<p>You can also <a href="/compare/">open two result files in your browser</a>. They stay on your computer.</p>
<p>Did you try it on your own results? <a href="${github}/discussions/new?category=general">Tell us in one sentence what it said</a>. Leave out anything private.</p>
<p>ARCI’s care has a price: it misses more real gains. In 1,000 made-up comparisons with 60 graded tests and a true gain of 20 points, it named the winner ${price[0]} times, a simple script ${price[1]} times.</p>
</div></section>
<section class="detail" id="earlier-work">
<div><h2>Earlier work</h2></div>
<div><p>We are not the first to count missing results both ways.</p>
<ul>
<li><a href="https://doi.org/10.1145/1277741.1277806">Moffat, Webber and Zobel (2007)</a> compared search engines in pairs. They showed how many pairs are clearly apart, and how many still are if every missing judgment goes against the better one.</li>
<li><a href="https://github.com/raj200501/noise-floor/blob/1c11d97f7ed8828fb57d2932c1db6381148f9a7e/docs/leaderboards/tb2.md">noise-floor</a> compared the Terminal-Bench 2.0 submissions that are next to each other in its ranking, 65 pairs. It counts every run that ended in an error or a timeout both ways, even if the run has a grade. Two pairs had a clear winner. With those runs counted both ways and luck included, neither does.</li>
<li><a href="https://github.com/h-a-forster/trialnoise/blob/486d760bcc6fb53034de441f214e915a3c0f2637/REPORT.md#infrastructure-errors">trialnoise</a> found before us that runs without a grade are rare but uneven on this leaderboard.</li>
</ul>
<p>The last two both write that the leaderboard counts a run without a grade as a fail. The archived scores support <a href="#leaderboard">the rule above</a> instead.</p>
<p>This page adds the count over all ${n(saved.pairs)} pairs. It leaves open only the runs without a grade.</p>
</div></section>
<section class="detail" id="data">
<div><h2>Count it again, or cite it</h2></div>
<div><p>The grades come from the <a href="${dataset}">public Terminal-Bench 2.0 leaderboard</a> (Apache-2.0). Two programs count the pairs separately, one in Python and one in JavaScript, and this page is only built when they agree on every pair in the table and on the totals for the leaderboard’s rule. To run the first one, clone <a href="${github}">the repository</a>, install it with <code>pip install .</code> and run:</p>
${code("python -B research/compare-check/page.py count\ngit diff --stat")}
<p>If git prints nothing, you got the same counts. <a href="${github}/blob/main/docs/results/compare-check.md#real-results-public-terminal-bench-submissions">The full report</a> also shows where <code>arci compare</code> fails.</p>
<p>ARCI (2026). <cite>${headline}</cite>. Maintained by ${maintainer.name}. <a href="citation.bib" download>Download BibTeX</a></p>
<p>AI agents did the analysis and wrote the code and the text. No independent person has checked it yet. Found a mistake? <a href="${github}/issues">Tell us on GitHub</a>.</p>
</div></section>
</main>
${footer(route)}
</body></html>
`;
}
