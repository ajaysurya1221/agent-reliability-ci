// The live test of Random Case Draw: 84 planned tests on three open-source projects, and our verdict.
// The wording of the two headlines was fixed in bench/random_cases/live/PLAN.md before anybody opened a result.
import assert from "node:assert/strict";
import {github, origin, page, read} from "../shell.mjs";
import {field} from "./field.mjs";
import {MODELS, PROJECTS, results, verdicts} from "./record.mjs";

// The same words and the same picture as in the browser.
const Watch = new Function(read("live-test/watch.js") + "return Watch;")();

export const route = "/research/live-test/";
const bench = "/bench/random_cases/live/";
// The first version of the plan, the one that fixed the words for the result, and the pages with the result.
export const links = {first:github + "/blob/6f2e378e" + bench + "PLAN.md", plan:github + "/blob/9282f67b" + bench + "PLAN.md", now:github + "/blob/main" + bench + "PLAN.md",
  results:github + "/blob/main" + bench + "README.md", report:github + "/blob/main" + bench + "result/REPORT.md", folder:github + "/tree/main" + bench,
  wrong:github + "/blob/main" + bench + "README.md#the-wrong-verdict", opened:github + "/blob/11c6a3c7" + bench + "PLAN.md#added-later-we-open-the-results-before-the-last-repeats",
  proof:github + "/blob/main/docs/STATISTICS_RANDOM_CASES.md", lean:github + "/blob/main/bench/random_cases/lean/README.md"};
const nb = text => `<span class="nb">${text}</span>`;
export const many = (n, one, more, none) => n || !none ? `${n.toLocaleString("en-US")} ${n === 1 ? one : more}` : none;
export const spell = n => ["no", "one", "two", "three", "four"][n] ?? String(n);
export const list = (words, last = " and ") => words.length < 2 ? words.join("") : words.slice(0, -1).join(", ") + last + words.at(-1);
export const people = ({models, companies}) => `${spell(models.length)} AI ${models.length === 1 ? "model" : "models"} from ${companies.length === 1 ? "one company" : spell(companies.length) + " companies"}`;
export const halfDone = "Only half of the test was done. The full answer needs both halves.";

// The headline of the home page, from the plan, and the line below it. They add up to all planned tests in every case.
export const wrongWords = n => n === 0 ? "Not one wrong answer." : n === 1 ? "One wrong answer." : n + " wrong answers.";
// What ARCI said where nobody can judge it.
function saidThere({PASS, BLOCK, INCONCLUSIVE, ERROR}) {
  const said = [[PASS, "ship"], [BLOCK, "stop"], [INCONCLUSIVE, "“can’t tell yet”"]].filter(([n]) => n).map(([n, word]) => `${word} ${n === 1 ? "once" : n + " times"}`);
  return `There, ${said.length ? `ARCI said ${list(said)}` : ""}${ERROR ? `${said.length ? ", and " : ""}${many(ERROR, "test", "tests")} broke off with an error` : ""}.`;
}
export function counted(part) {
  const {all, clear, right, wrong, open, error, close, there} = part;
  if (right === all) return `All ${all} answers were right. There was no “can’t tell yet”, no error, and no test too close to our limit to judge.`;
  if (!clear) return `All ${all} tests were too close to our limit to judge. ${saidThere(there)}`;
  return (close ? `We know what is right in ${clear} of our ${all} tests. There: ` : `We know what is right in all ${all} tests: `) + list([many(right, "right answer", "right answers", "no right answer"), many(wrong, "wrong one", "wrong ones", "no wrong one"),
    many(open, "time “can’t tell yet”", "times “can’t tell yet”", "no “can’t tell yet”"), many(error, "test that broke off with an error", "tests that broke off with an error", "no error")]) +
    (close ? `. ${close === 1 ? "The last one was" : `The other ${close} were`} too close to our limit to judge. ${saidThere(there)}` : ". No test was too close to our limit to judge.");
}
// The five promises, one for each mark of the plan, and the ones that broke.
const PROMISES = ["At most one wrong answer", "Right at least 85 times in 100", "Less work than the default rule", "Every answer can be recalculated", "A task alone is a fair test"];
const inProjects = found => list(Object.entries(PROJECTS).filter(([id]) => found.includes(id)).map(([, name]) => name));
const names = (marks, yes) => list(marks.flatMap((mark, i) => mark[yes] ? [] : [`“${PROMISES[i]}”`]));
// Where the fifth one broke. It looks at each project.
const apart = ([,,,, alone], yes, found) => alone[yes] ? "" : ` In ${inProjects(alone[found])}, a task did not pass equally often alone and in a whole exam.`;
export const kept = ({marks}) => marks.filter(mark => mark.yes).length;
export const broken = ({marks}) => names(marks, "yes");
export const where = ({marks}) => apart(marks, "yes", "found");
// What we found when we looked at a wrong answer. bench/random_cases/live/README.md has the whole story.
const FOUND = {"mapbox-gpt-6-luna-worse-8": "We found no other cause than bad luck. ARCI draws the tasks at random. The new version fails 4 of the 29 tasks every time, and the old one never does. In 57 draws, these 4 tasks came up just once in all. About 8 times would have been normal. When a program played this comparison 3,000 more times, ARCI said ship 10 times."};
// Every wrong answer by its name. Tests of one comparison with the same mistake share a line.
const KIND = {change:"the makers’ change", later:"the makers’ later work", close:"made a little worse by us", commit:"one sentence less", wording:"the new wording alone", tools:"seven new tools"};
function named(answers) {
  const lines = new Map();
  for (const {id, part, state, project, model, kind, no, verdict, loss} of answers) if (state === "wrong") {
    const who = ["worse", "close"].includes(kind) ? "the version that we made worse" : "the makers’ new version";
    const why = kind === "same" ? "nothing had changed" : verdict === "PASS" ? `${who} lost ${loss.toFixed(1)} in 100 tasks, and we accept 10` : loss > 0 ? `${who} lost only ${loss.toFixed(1)} in 100 tasks, and we accept 10` : who + " was not worse";
    const end = `ARCI said ${verdict === "PASS" ? "ship" : "stop"}, but ${why}.`, line = [project, model, kind, end].join("|");
    lines.set(line, {start:PROJECTS[project] + " with " + MODELS[model] + (KIND[kind] ? ", " + KIND[kind] : ""), end, found:[...lines.get(line)?.found ?? [], ...FOUND[id] ? [[no, FOUND[id]]] : []], tests:[...lines.get(line)?.tests ?? [], {no, href:part === 1 && "#test-" + id}]});
  }
  // A planned test opens in the picture. One test takes its whole name as the link, and of several each has its number.
  const name = ({start, tests:[one, ...more]}) => more.length ? `${start}, ${nb("tests " + list([one, ...more].map(({no, href}) => href ? `<a href="${href}" aria-label="${start}, test ${no}">${no}</a>` : no)) + ":")}` :
    one.href ? `<a href="${one.href}">${start}, ${nb("test " + one.no)}</a>:` : `${start}, ${nb("test " + one.no)}:`;
  // An explanation belongs to one test, also if the line names several.
  const why = ({found, tests}) => found.map(([no, text]) => `<span>${tests.length > 1 ? `About test ${no}: ` : ""}${text} <a href="${links.wrong}">How we checked that</a></span>`).join("");
  return `<ul class="named">${[...lines.values()].map(line => `<li><b>${name(line)}</b> ${line.end}${why(line)}</li>`).join("")}</ul>`;
}
const known = "where we know what is right";
// All times without an answer, also where nobody can judge.
function noAnswer(name, tests) {
  const of = verdict => tests.filter(answer => answer.verdict === verdict).length, open = of("INCONCLUSIVE"), broke = of("ERROR");
  return (tests.length === 1 ? `In the ${name} test, ` : `In the ${tests.length} ${name} tests, `) +
    (open + broke ? list([open && `ARCI could not tell ${open === 1 ? "once" : open + " times"}`, broke && `${many(broke, "test", "tests")} broke off with an error`].filter(Boolean)) : "ARCI always had an answer") + "." +
    (open > 1 && tests.every(answer => answer.verdict !== "INCONCLUSIVE" || answer.state === "close") ? ` All ${open} were close to our limit.` : "");
}
function mistakes({first, every, planned, extra, left}) {
  const wrong = first.wrong, more = every.wrong - wrong, sure = every.clear - first.clear;
  const top = first.clear ? `${many(wrong, "wrong answer", "wrong answers", "No wrong answer")} in the ${first.clear} planned tests${first.close ? " " + known : ""}` : "There is no planned test " + known;
  return `<p><b>${top}${wrong || !sure || more ? "." : sure === 1 ? ", and the one extra test where we know it was not wrong either." : `, and none in the ${sure} extra ones where we know ${first.close ? "it" : "what is right"}.`}</b></p>${wrong ? named(planned) : ""}` +
    (wrong > 1 ? "<p>We had promised one at most, because most of these tests were not hard. So this is worse than we expected. Until we know why, do not use this rule for a decision that matters. ARCI uses it only if you switch it on.</p>" : "") +
    (more ? `<p><b>In the extra tests${left ? " so far" : ""}, ARCI gave ${many(more, wrong ? "more wrong answer" : "wrong answer", wrong ? "more wrong answers" : "wrong answers")}.</b> The plan said before the first test that the extra ones do not decide.</p>${named(extra)}` : "") +
    `<p>${noAnswer("planned", planned)}${extra.length ? " " + noAnswer("extra", extra) : ""}</p>`;
}
// Which promises broke, in the planned tests and with the extra ones.
function brokenLine({marks, extra}) {
  const both = names(marks, "yesBoth"), n = marks.filter(mark => mark.yesBoth).length, own = broken({marks}), here = where({marks}), then = apart(marks, "yesBoth", "both");
  const lines = [own && `<b>Broken:</b> <a href="#promises">${own}</a>.${here}`, extra.length && marks.some(mark => mark.yes !== mark.yesBoth) && `If we count the extra tests too, ${n} of 5 ${n === 1 ? "is" : "are"} kept.${both ? ` Broken then: ${both}.${then === here ? "" : then}` : ""}`].filter(Boolean);
  return lines.length ? `<p class="about">${lines.join(" ")}</p>` : "";
}

const tick = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.6 4.7L19 7.4"/></svg>`, cross = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6.5 6.5l11 11m0-11l-11 11"/></svg>`;
const share = ({right, clear}) => Math.floor(100 * right / clear) + "%";
function promises({marks, first, every, extra, alone, saved, left}) {
  const beside = left ? "With the extra tests so far" : "With all extra tests";
  const nothing = "No test " + known, all = Object.keys(PROJECTS).length;
  const fewer = found => { const n = found.includes("no project") ? 0 : found.split(",").length; return n === all ? "Fewer in all three projects" : n ? `Fewer in ${inProjects(found)}, but not in ${inProjects(Object.keys(PROJECTS).filter(id => !found.includes(id)).join())}` : "Fewer in no project"; };
  const gap = found => found.includes("no project") ? "No gap beyond chance in any project" : "A gap in " + inProjects(found);
  const rows = [
    [`Not more than one wrong “ship” or “stop” in all tests ${known}.`, part => part.clear ? `${part.wrong} wrong in ${part.clear}` : nothing],
    [`This counts the tests ${known}. “Can’t tell yet” is not right here, and neither is a test that broke off with an error.`, part => part.clear ? `${part.right} of ${part.clear}, or ${share(part)}` : nothing],
    ["A run is one version doing one task once, and each run costs money. The new rule needs fewer runs on average than ARCI’s default rule in at least two of the three projects. The default rule did not run live: a program played it on our recorded exams.", (_, found, own) => fewer(found) + (!own && found.split(",").length === all && saved.apify !== undefined ? ": " + list(Object.entries(PROJECTS).map(([id, name]) => `${saved[id]}% in ${name}`)) : "")],
    ["ARCI’s own report and the program of this test read the records, and both get the same answer. Both use ARCI’s code for the decision. So this can find a wrong record, but not a mistake in the rule.", part => `${part.checked} of ${part.all}`],
    ["ARCI’s new rule gives out one task at a time. That is fair only if a task passes as often alone as in a whole exam, or the gap is so small that chance easily explains it (up to two standard errors)." +
      (marks[4].yes && marks[4].yesBoth ? "" : " This can also fail by chance: in made-up tests with the models of one company, it did in 2 to 4 of 24."),
      (_, found, own) => found.includes("no project") || !own ? gap(found) : Object.entries(PROJECTS).filter(([id]) => found.includes(id)).map(([id, name]) => `In ${name}, tasks passed ${alone[id].alone.toFixed(1)} times in 100 alone and ${alone[id].together.toFixed(1)} times in a whole exam.`).join(" ")]
  ];
  const gaps = inProjects(marks[4].found + (extra.length ? marks[4].both : ""));
  return `<table class="marks"><thead><tr><th scope="col">What we promised</th><th scope="col">The planned tests decide</th>${extra.length ? '<th scope="col">' + beside + "</th>" : ""}</tr></thead><tbody>
${rows.map(([what, say], i) => `<tr><th scope="row"><b>${PROMISES[i]}</b><span>${what}</span></th><td class="${marks[i].yes ? "kept" : "broken"}">${marks[i].yes ? tick : cross}<b>${marks[i].yes ? "Kept" : "Broken"}</b><span>${say(first, marks[i].found, true)}</span></td>` +
    (extra.length ? `<td class="all${marks[i].yesBoth ? "" : " broken"}" data-name="${beside}: "><b>${marks[i].yesBoth ? "Kept" : "Broken"}</b><span>${say(every, marks[i].both)}</span></td>` : "") + "</tr>").join("\n")}
</tbody></table>` + (gaps ? `
  <p class="fine"><b>What a gap means:</b> In ${gaps}, a task did not pass equally often alone and in a whole exam. Random Case Draw gives out one task at a time. So there, its answer is about tasks that run alone, and that is another question than whole exams ask. <a href="${links.report}">The report</a> has the size of each gap.</p>` : "");
}

function work({work}) {
  const most = Math.max(...Object.values(work).flatMap(({live, standard}) => [live, standard])), bar = (name, runs, kind) =>
    `<p class="${kind}"><span>${name}</span><i style="width:${(runs / most * 100).toFixed(1)}%"></i><b>${runs.toLocaleString("en-US")}</b></p>`;
  return `<div class="work">${Object.entries(work).map(([id, {live, standard, right}]) => `<div><h3>${PROJECTS[id]}</h3>${bar("Random Case Draw", live, "new")}${bar("Default rule", standard, "old")}${right ? `<small>Right answers: ${Math.floor(right.live)}% with Random Case Draw, ${Math.round(right.standard)}% with the default rule</small>` : ""}</div>`).join("")}</div>`;
}

function projects({models}) {
  const luna = models.includes("gpt-6-luna"), haiku = models.includes("claude-haiku-5-5");
  const rows = [
    ["Apify", "https://github.com/apify/apify-mcp-server", "Pick the right tool to collect data from websites.", "The descriptions of two tools now say when to look into the manual.", "We cut each tool description to one sentence and told the AI to ask the user before it uses many of the tools.", "84 of 127"],
    ["Deep Agents", "https://github.com/langchain-ai/deepagents", "Plan its own steps, work with files and keep notes.", "Five tool descriptions were cut to a third.", "We told it to reply only with “Done.” when it has finished.", "120 of 227"],
    ["Mapbox", "https://github.com/mapbox/mcp-server", "Answer questions about places, maps and routes.", "Orders such as “ALWAYS use this tool” were taken out.", "We took out the advice and told the AI to ask the user before it uses one of the tools.",
      haiku ? "58, and 34 for the makers’ change" + (luna ? `. With ${nb("GPT-6 Luna")}, 29 and 17` : "") : "29, and 17 for the makers’ change"]
  ];
  return rows.map(([name, link, what, makers, us, tasks]) => `<tr><th scope="row"><a href="${link}">${name}</a></th><td data-name="The AI has to">${what}</td><td data-name="The makers changed">${makers}</td><td data-name="We made it worse">${us}</td><td data-name="Tasks">${tasks}</td></tr>`).join("\n");
}
// The small model of each half ran all three projects, the large one ran Apify.
const ran = ({models, planned}) => [true, false].map(every => list(models.filter(model => planned.some(answer => answer.model === model && answer.project !== "apify") === every).map(model => nb(MODELS[model])))).filter(Boolean)
  .map((names, i) => names + (i ? " ran Apify" : " ran all three projects")).join(", ") + ".";

function extraTests({planned, extra, first, every, unmeasured, broken, left}) {
  if (!extra.length && !unmeasured && !broken && !left) return "";
  const comparison = answer => [answer.project, answer.model, answer.kind].join(" "), before = new Set(planned.map(comparison));
  const kinds = [extra.some(answer => !before.has(comparison(answer))) && "more changes", extra.some(answer => before.has(comparison(answer))) && "the same comparisons again"].filter(Boolean);
  const more = every.clear - first.clear, wrong = every.wrong - first.wrong, hard = extra.filter(answer => answer.state === "close"), close = hard.length;
  const says = [
    more && `${more === extra.length ? `We know what is right in ${more === 1 ? "it" : "all of them"}` : `In ${more} of them we know what is right`}, and ${wrong ? `the wrong ${wrong === 1 ? "answer is" : "answers are"} named at the top of this page` : "none of these answers was wrong"}.`,
    close && `${many(close, "was", "were")} ${hard.every(answer => answer.kind === "close") ? "close to our limit on purpose, and too close to judge" : "too close to our limit to judge"}. ${saidThere(verdicts(hard))}${more ? " Those are the hardest tests, so leaving them out makes the score below look better." : ""}`,
    unmeasured && `${many(unmeasured, "more test", "more tests")} could not be judged, because the money ended before we could measure the loss.`,
    broken && `${many(broken, "more test", "more tests")} began and never had a result.`].filter(Boolean).join(" ");
  return `<section id="extra" aria-labelledby="extra-title">
  <div class="hd"><h2 id="extra-title">We also ran extra tests</h2><div><p class="lead">${extra.length ? `${left ? "So far, we ran" : "We ran"} ${many(extra.length, "extra test", "extra tests")}: ${list(kinds)}.` : "No extra test could be judged."} They cannot change the verdict.</p>
  ${says ? `<p>${says}</p>` : ""}${more ? `<p>Planned and extra tests together: ARCI was right in ${every.right === every.clear ? `all ${every.clear} tests ${known}.` : `${every.right} of the ${every.clear} tests ${known}. That is ${share(every)}.`}</p>` : ""}${left ? `
  <p><b>${many(left, "more test is", "more tests are")} still to come.</b> ${left === 1 ? "It repeats" : "They repeat"} comparisons from before. We opened the results without waiting for ${left === 1 ? "it" : "them"}, and <a href="${links.opened}">wrote that down in public</a> first. This page gets the final numbers when ${left === 1 ? "it is" : "they are"} over.</p>` : ""}</div></div>
</section>`;
}

// The plan promises to count what had to start again.
function restarts({again:{exams, tests, cut, blocked}}) {
  const often = n => n === 1 ? "once" : n + " times", all = exams ? `An exam ended without a result ${often(exams)}${tests ? `, and a test ${often(tests)}` : ""}` : tests && `A test ended without a result ${often(tests)}`;
  return all ? `<p class="fine">${all}, because a task got no answer or the work was interrupted.${blocked ? " Some answers were missing because OpenAI blocked the request." : ""} We started them again, and <a href="${links.report}">the report</a> names each time.` +
    (cut ? ` ${cut === 1 ? "One of these tests had" : `${cut} of these tests had`} already begun. This can help our rule a little: an interruption hits long tests more often, and those are close to our limit.` : "") + "</p>" : "";
}
const LATER = `<p class="fine">After its practice exams, we <a href="${links.plan}">changed the plan</a> for the half with OpenAI’s models. The other half was already running, and its first tests had ended. We had seen how long they took and what they cost, but no answer of ARCI. The five promises stayed the same, but one change makes the fifth one easier to keep: in this half, whole exams also do one task after the other.</p>`;
const BELIEVE = {one:"Two things you have to believe us: that we show every attempt, and that the records come from real answers of the AI models. Those answers are not published.",
  both:"Three things you have to believe us: that we show every attempt, that the records come from real answers of the AI models, and that we had seen no answer of ARCI when we changed the plan. The answers of the AI models themselves are not published."};

// A sentence on this page that a later release of ARCI can make false.
export const actionLine = "ARCI’s GitHub Action does not offer the new rule yet.";
export function checkAction(html, action) {
  assert(!html.includes(actionLine) || !action.includes("random-cases"), "action.yml knows random-cases now. Change this sentence in live-test/page.mjs: " + actionLine);
}

const WHAT = {same:"Nothing was changed.", change:"The makers changed something.", worse:"We made the new version worse on purpose."};
// The planned tests in the form that watch.js reads, in the order of the report.
export const tests = ({planned}) => planned.map(({id, project, model, kind, no, verdict, loss, state, right, checked, draws, line}) =>
  ({id, project, model, name:`${PROJECTS[project]} with ${nb(MODELS[model])}, ${nb("test " + no)}`, what:WHAT[kind], same:kind === "same", said:verdict, loss, state, right, checked, draws, line}));
function filter({first, models}) {
  const pills = (by, name, all) => `<div class="pick" role="group" aria-labelledby="w-${by}"><span id="w-${by}">${name}</span>` + [["", "All"], ...all].map(([is, word]) => `<button type="button" data-by="${by}" data-is="${is}" aria-pressed="${!is}">${word}</button>`).join("") + "</div>";
  return `<div class="w-by js">${pills("project", "Project", Object.entries(PROJECTS))}${pills("model", "AI model", models.map(model => [model, MODELS[model].replace("Claude ", "")]))}<p class="w-line"><span id="w-count" aria-live="polite">${first.all} tests</span> <span class="w-ask">Pick a dot to watch its test below.</span></p></div>`;
}
// One test to watch. The first one of the report stands here at the start.
function watch(list) {
  const [test] = list, {said, truth, more, just} = Watch.story(test), n = test.draws.length;
  const view = (name, [w, h, r]) => `<svg class="${name}" viewBox="0 0 ${w} ${h}" aria-hidden="true">${Watch.picture(test, n, w, h, r)}</svg>`;
  return `<div class="watch" id="watch">
    <div class="w-text"><div id="w-words"><h3 id="w-name" tabindex="-1">${test.name}</h3><p id="w-what">${test.what}</p><p class="w-said" id="w-said">${said}</p><p id="w-truth">${truth}${more && ` <b>${more}</b>`}</p></div>
      <div class="w-act js"><button type="button" class="w-pill" id="w-play">Watch it again</button><button type="button" class="txt" id="w-before">Previous test</button><button type="button" class="txt" id="w-next">Next test</button></div></div>
    <div><div class="w-see" id="w-see"><b class="ship">Ship</b>${view("wide", Watch.wide)}${view("slim", Watch.slim)}<b class="stop">Stop</b></div>
      <input class="sr js" type="range" id="w-draw" min="0" max="${n}" value="${n}" autocomplete="off" aria-label="Go through the draws of this test">
      <p class="w-now" id="w-now">${Watch.now(test, n)}</p>
      <p class="fine" id="w-note">In a draw, both versions get the same task. The line shows how strong the evidence is, and ARCI answers when it reaches a dotted line. It stays in the middle while neither answer has gained evidence. <span><i class="new"></i>Just the</span> new version was wrong: <b id="w-new">${just[0]}</b>. <span><i class="old"></i>Just the</span> old one: <b id="w-old">${just[1]}</b>. ARCI draws some tasks more often than others and corrects for that. So you cannot work out the loss from these two counts.</p></div>
    <div class="sr" id="w-news" role="status"></div>
  </div>`;
}

export const imageAlt = ({first, every}) => `${first.all} dots, one for each planned test, on a green and a red side. ${counted(first)}${every.wrong > first.wrong ? ` In the extra tests, ARCI gave ${many(every.wrong - first.wrong, "wrong answer", "wrong answers").replace(/^1 /, "one ")}.` : ""}`;
export function liveTestPage(record, day = "") {
  const {marks, first, planned, extra, half, models} = record, own = tests(record), n = kept(record), openai = record.companies.includes("OpenAI");
  const comparisons = kind => new Set(planned.filter(answer => !kind || answer.kind === kind).map(({project, model, kind}) => [project, model, kind].join(" "))).size;
  const fill = {
    day:day && ", published " + day,
    kept:`${n} of 5 promises kept.`, colour:!marks[0].yes ? "stop" : n === 5 && !half ? "ship" : "ink", half:half ? `<p class="about"><b>${halfDone}</b> The other half, with the models from ${openai ? "Anthropic" : "OpenAI"}, began too, but it has no full result.</p>` : "", broken:brokenLine(record),
    began:record.left ? "The planned tests are over, and the last extra ones still run. " : "", comparisons:comparisons(), same:comparisons("same"), change:comparisons("change"), worse:comparisons("worse"),
    mistakes:mistakes(record), people:people(record), all:first.all, counted:counted(first), filter:filter(record), field:field(planned), watch:watch(own), hardest:first.close ? " Those are the hardest tests, so leaving them out makes our score look better." : "",
    decide:half ? `For now, the ${first.all} planned tests of this half decide.` : `The ${first.all} planned tests decide.`, beside:extra.length ? " The extra tests stand beside them and cannot change the verdict." : "",
    promises:promises(record), work:work(record), projects:projects(record), ran:ran(record), extra:extraTests(record), restarts:restarts(record), actionLine,
    broke:planned.some(answer => answer.verdict === "ERROR") ? " A test that broke off with an error counts here as if it had used all 1,000 draws, because stopping early is no saving." : "",
    models:spell(models.length) + (models.length === 1 ? " model" : " models"),
    later:openai ? LATER : "", believe:openai ? BELIEVE.both : BELIEVE.one, proof:links.proof, lean:links.lean, folder:links.folder,
    cost:`$${Math.round(record.usd)} for ${record.left ? "the tests so far" : "this whole test"}`, results:results ? `<a href="${links.results}">All results, and what went wrong</a> ` : "", first:links.first, report:links.report, plan:links.plan, now:links.now,
    near:record.near[0] ? ` <b>Close to our limit, it was the other way round:</b> in the extra tests there, the new rule used about ${(Math.round(record.near[0] / 100) * 100).toLocaleString("en-US")} runs on average, and the default rule gave up after ${Math.round(record.near[1]).toLocaleString("en-US")}.` : "",
    each:Math.round(100 * planned.reduce((sum, answer) => sum + answer.cost, 0) / planned.length),
    outside:record.every.wrong > first.wrong ? (record.every.wrong - first.wrong === 1 ? " The wrong answer named above came in an extra test, so it has no dot here." : " The wrong answers in the extra tests have no dot here.") : ""
  };
  const html = page({route, title:"A live test of an AI agent regression testing tool | ARCI",
    description:`We let ARCI judge three open-source AI projects ${first.all} times and measured what was right. The plan, the five promises, every answer and every mistake.`,
    main:read("live-test/page.html").replace(/\{\{(\w+)\}\}/g, (_, key) => { assert(fill[key] !== undefined, "live-test/page.html: " + key); return fill[key]; }), css:read("live-test/field.css") + read("live-test/style.css"),
    script:read("live-test/watch.js") + "\nconst TESTS = " + JSON.stringify(own) + ";\n\n" + read("live-test/dots.js") + read("live-test/page.js")});
  const card = `content="${origin}/social-card.png">`, type = '<meta property="og:type" content="website">';
  for (const tag of [card, type]) assert.equal(html.split(tag).length, 2, tag);
  const whole = html.replace(type, type.replace("website", "article")).replace(card, () => `content="${origin + route}live-test.png">\n<meta property="og:image:alt" content="${imageAlt(record)}">`);
  checkAction(whole, read("../../action.yml"));
  const empty = whole.replace(/<(style|script)>[\s\S]*?<\/\1>/g, "").match(/.{0,60}(?:\bNaN\b|undefined|\bnull\b|Infinity|<(ul|p|span|b)\b[^>]*>\s*<\/\1>).{0,20}/);
  assert(!empty, "An empty place on the page about the live test: " + empty?.[0]);
  return whole;
}
