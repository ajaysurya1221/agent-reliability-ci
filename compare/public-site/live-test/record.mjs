// The live test of Random Case Draw, read from the report that bench/random_cases/live/report.py writes.
// Every number about the test on this site comes from here. The build stops if the report does not add up.
import assert from "node:assert/strict";
import {existsSync} from "node:fs";
import {read} from "../shell.mjs";

const live = "../../bench/random_cases/live/", here = file => existsSync(new URL("../" + live + file, import.meta.url));
export const PROJECTS = {apify:"Apify", deepagents:"Deep Agents", mapbox:"Mapbox"};
export const MODELS = {"claude-haiku-5-5":"Claude Haiku 5.5", "claude-sonnet-5-6":"Claude Sonnet 5.6", "gpt-6-luna":"GPT-6 Luna", "gpt-6.1-terra":"GPT-6.1 Terra"};
const COMPANIES = {claude:"Anthropic", gpt:"OpenAI"};
// Step 0 ran every version once, before the first test, to learn the prices. It is not in the report. PLAN.md has its cost.
const STEP_0 = {anthropic:4.23, openai:1.39};

const number = text => { const found = parseFloat(text.replace(/[$,*]/g, "")); assert(Number.isFinite(found), "No number in the report: " + text); return found; };
// How often ARCI said what.
export const verdicts = list => Object.fromEntries(["PASS", "BLOCK", "INCONCLUSIVE", "ERROR"].map(verdict => [verdict, list.filter(answer => answer.verdict === verdict).length]));
// The tables below one heading, without their first rows. report.py can write a second one below the losses.
function tables(text, title) {
  const start = text.indexOf("\n## " + title + "\n"), found = [];
  assert(start >= 0, "The report has no part “" + title + "”");
  let open;
  for (const line of text.slice(start + 1).split("\n## ")[0].split("\n")) {
    if (!line.startsWith("|")) open = null;
    else if (!open) found.push(open = []);
    else if (!/^\|[-:|]+\|$/.test(line)) open.push(line.split("|").slice(1, -1).map(cell => cell.trim()));
  }
  return found;
}
const names = (text, before) => text.match(new RegExp(before + ": (.*)\\.$", "m"))?.[1].split(", ") ?? [];

// `curves` is result/curves.json: what every draw of each planned test gave, and how the evidence grew.
export function readReport(text, curves) {
  const kindOf = kind => kind.replace(" (part 2)", ""), key = (project, model, kind) => [project, model, kindOf(kind)].join(" ");
  const [measured, unmeasured = []] = tables(text, "The losses, from the full runs, and the verdicts");
  const losses = new Map(measured.map(([project, model, kind, , , loss, , right]) => {
    assert(["PASS", "BLOCK", "not clear"].includes(right), right);
    return [key(project, model, kind), {loss:number(loss), right:right === "not clear" ? "" : right}];
  }));
  const answers = tables(text, "Every campaign")[0].map(([part, project, model, kind, no, verdict, pairs, , , cost, , checked]) => {
    const truth = losses.get(key(project, model, kind));
    assert(truth && PROJECTS[project] && MODELS[model] && ["PASS", "BLOCK", "INCONCLUSIVE", "ERROR"].includes(verdict), [project, model, kind, verdict].join(" "));
    // Too close to our limit comes first: there, nobody knows which answer is right.
    const state = !truth.right ? "close" : verdict === "ERROR" ? "error" : verdict === "INCONCLUSIVE" ? "open" : verdict === truth.right ? "right" : "wrong";
    const id = [project, model, kind, no].join("-"), played = +part === 1 ? curves[id] : {};
    assert(+part === 2 || played?.draws.length === +pairs && played.line.length === 2 * pairs, "curves.json does not fit the report: " + id);
    return {id, part:+part, project, model, kind, no:+no, verdict, ...truth, state, checked:checked === "yes", cost:number(cost), draws:played.draws, line:played.line};
  });
  const count = list => {
    const of = state => list.filter(answer => answer.state === state).length;
    return {all:list.length, clear:list.length - of("close"), right:of("right"), wrong:of("wrong"), open:of("open"), error:of("error"), close:of("close"),
      there:verdicts(list.filter(answer => answer.state === "close")), checked:list.filter(answer => answer.checked).length};
  };
  const planned = answers.filter(answer => answer.part === 1), extra = answers.filter(answer => answer.part === 2), first = count(planned), every = count(answers);
  const marks = tables(text, "The marks")[0].map(([name, found, yes, both, yesBoth]) => ({name, found, yes:yes === "yes", both, yesBoth:yesBoth === "yes"}));
  // The program's own counts and the counts here are the same.
  assert.deepEqual(marks.map(mark => mark.name), ["Wrong verdicts", "Right verdicts", "Fewer runs", "Clean records", "One task alone"]);
  for (const [mark, part] of [["found", first], ["both", every]])
    assert.deepEqual([marks[0][mark], marks[1][mark], marks[3][mark]], [`${part.wrong} of ${part.clear} clear campaigns`, `${part.right} of ${part.clear} clear campaigns`, `${part.checked} of ${part.all} campaigns`]);
  // Single runs on average in each project, live and played with the default rule on the recorded full runs.
  // For each rule also the share of right answers, where the loss is clear. Each comparison counts the same.
  const single = tables(text, "Single runs, against the other rules on the recorded full runs")[0], mean = list => list.reduce((sum, one) => sum + one, 0) / list.length;
  const work = Object.fromEntries(single.filter(row => row[2] === "mean, part 1").map(([name, , , runs, standard]) => {
    const project = name.replaceAll("*", ""), own = single.filter(row => row[0] === project && !row[2].includes("(part 2)")).flatMap(([, model, kind, , played]) => {
      const tests = planned.filter(answer => answer.project === project && answer.model === model && answer.kind === kind && answer.state !== "close"), share = played.match(/\((\d+)%\)/);
      return tests.length && share ? [{live:100 * mean(tests.map(answer => +(answer.state === "right"))), standard:+share[1]}] : [];
    });
    return [project, {live:number(runs), standard:number(standard), ...(own.length ? {right:{live:mean(own.map(one => one.live)), standard:mean(own.map(one => one.standard))}} : {})}];
  }));
  assert.deepEqual(Object.keys(work), Object.keys(PROJECTS));
  // How many percent fewer runs with the extra tests, and the runs of the tests close to the limit, where the new rule needs more.
  const saved = Object.fromEntries(single.filter(row => row[2] === "mean, both parts").map(([name, , , runs, standard]) => [name.replaceAll("*", ""), Math.round(100 - 100 * number(runs) / number(standard))]));
  const near = [3, 4].map(at => mean(single.filter(row => row[2] === "close (part 2)").map(row => number(row[at]))));
  // How often a task passed alone and in whole exams, in the planned tests of each project.
  const alone = Object.fromEntries(tables(text, "One task alone, or all tasks in one run")[0].map(([project, one, together]) => [project, {alone:number(one), together:number(together)}]));
  assert.deepEqual(Object.keys(alone), Object.keys(PROJECTS));
  const halves = text.match(/^Halves in this report: (.*)\.$/m)[1].split(" and "), [, usd] = text.match(/^The \d+ jobs in this report cost \$([\d.]+)\./m), more = text.match(/ started again cost \$([\d.]+) more\.$/m);
  assert.equal(first.all, 42 * halves.length);
  const models = Object.keys(MODELS).filter(model => planned.some(answer => answer.model === model));
  // Some of the repeats can still run when the report is made. Then it says so, and how many have a result in each half.
  const still = names(text, "^Still running when this page was made"), repeats = names(text, "^Repeats of part 2 with a result").map(one => one.match(/^(\d+) of (\d+) \((\w+)\)$/));
  assert(repeats.every(Boolean) && still.every(half => repeats.some(one => one[3] === half)), "The report does not say how many repeats are left");
  const left = repeats.filter(one => still.includes(one[3])).reduce((sum, [, done, all]) => sum + all - done, 0);
  // How often an exam or a test had to start again, and how many of these tests had already begun. Jobs that never got a result are named apart.
  const part = title => text.includes(`\n## ${title}\n`) ? tables(text, title)[0] ?? [] : [], begun = names(text, "^These jobs of part 2 began and never got a result");
  const again = part("Jobs that started again").filter(([job]) => !begun.includes(job)), tests = again.filter(([job]) => job.startsWith("campaign-"));
  const blocked = part("Tasks without a result").reduce((sum, row) => sum + number(row[5]), 0);
  return {answers, planned, extra, again:{exams:again.length - tests.length, tests:tests.length, cut:tests.filter(row => number(row[3]) > 0).length, blocked}, first, every, left, marks, work, saved, near, alone, half:halves.length < 2, models, companies:[...new Set(models.map(model => COMPANIES[model.split("-")[0]]))],
    // Extra tests that count nowhere: the money ended before their loss was measured, or before they had a result.
    unmeasured:unmeasured.length, broken:begun.filter(name => name.startsWith("campaign-")).length,
    usd:number(usd) + (more ? number(more[1]) : 0) + halves.reduce((sum, half) => sum + STEP_0[half], 0)};
}

export const record = here("result/REPORT.md") ? readReport(read(live + "result/REPORT.md"), JSON.parse(read(live + "result/curves.json"))) : null;
export const results = here("README.md"); // the page with all results and what went wrong
