// The page about the live test and its section on the home page, with small made-up reports. None of these numbers is a result.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import test from "node:test";
import {extraWrong, liveSection, promised, untold, withLive, wrongCount} from "../public-site/live-test/home.mjs";
import {actionLine, checkAction, kept, liveTestPage, many, wrongWords} from "../public-site/live-test/page.mjs";
import {readReport, record} from "../public-site/live-test/record.mjs";

const HALVES = {anthropic:["claude-haiku-5-5", "claude-sonnet-5-6"], openai:["gpt-6-luna", "gpt-6.1-terra"]};
const LOSS = {same:"0.0", change:"+1.5", worse:"+17.2", later:"-0.6", close:"+8.9"}, rows = lines => lines.map(line => "| " + line.join(" | ") + " |").join("\n");

// A made-up report in the form that report.py writes. Every answer is right, but for what `says` changes: "project model kind no" → verdict.
// `close` names comparisons whose loss is too close to the limit, and `left` is how many tests of part 2 nobody could measure.
// `gaps` says in which projects a task alone is not the same as in a whole exam, in the planned tests and with the extra ones.
function madeUp({says = {}, close = [], halves = ["anthropic", "openai"], later = true, left = 0, begun = [], repeats = "", still = "", again = [], blocked = 0, gaps = ["no project", "no project"], fewer = "apify, deepagents, mapbox", unchecked = []} = {}) {
  const comparisons = halves.flatMap(half => HALVES[half].flatMap((model, large) => (large ? ["apify"] : ["apify", "deepagents", "mapbox"]).flatMap(project =>
    (large ? ["change", "worse"] : ["change", "worse", "same"]).map(kind => ({project, model, kind, times:large ? 3 : 4, part:1})))));
  if (later) for (const half of halves) comparisons.push({project:"apify", model:HALVES[half][0], kind:"later", times:4, part:2});
  const nameOf = one => [one.project, one.model, one.kind, one.no].join(" ");
  const truth = one => close.includes([one.project, one.model, one.kind].join(" ")) ? "not clear" : one.kind === "worse" ? "BLOCK" : "PASS";
  const tests = comparisons.flatMap(one => [...Array(one.times + (later && one.part === 1 ? 1 : 0)).keys()].map(i => {
    const no = i + 1, right = truth(one);
    return {...one, no, right, part:no > one.times ? 2 : one.part, said:says[[one.project, one.model, one.kind, no].join(" ")] ?? (right === "not clear" ? "PASS" : right)};
  }));
  const counts = (list, gap) => {
    const checked = list.filter(one => !unchecked.includes(nameOf(one))).length;
    const sure = list.filter(({right}) => right !== "not clear"), wrong = sure.filter(({said, right}) => ["PASS", "BLOCK"].includes(said) && said !== right).length, right = sure.filter(one => one.said === one.right).length;
    return [[`${wrong} of ${sure.length} clear campaigns`, wrong < 2 ? "yes" : "**no**"], [`${right} of ${sure.length} clear campaigns`, sure.length && right / sure.length >= .85 ? "yes" : "**no**"],
      ["in " + fewer, fewer.includes(",") ? "yes" : "**no**"], [`${checked} of ${list.length} campaigns`, checked === list.length ? "yes" : "**no**"], ["apart in " + gap, gap === "no project" ? "yes" : "**no**"]];
  };
  const planned = counts(tests.filter(({part}) => part === 1), gaps[0]), both = counts(tests, gaps[1]);
  return `# A made-up report for the tests of the website

Halves in this report: ${halves.join(" and ")}.

## The marks
${repeats && `\nRepeats of part 2 with a result: ${repeats}.\n`}${still && `Still running when this page was made: ${still}.\n`}${begun.length ? `\nThese jobs of part 2 began and never got a result: ${begun.join(", ")}.\n` : ""}
| Mark | Part 1 | Reached | Both parts | Reached |
|---|---|---|---|---|
${rows(["Wrong verdicts", "Right verdicts", "Fewer runs", "Clean records", "One task alone"].map((name, i) => [name, ...planned[i], ...both[i]]))}

## The losses, from the full runs, and the verdicts

| Project | Model | Comparison | Old passed | New passed | Loss | Error | Right verdict | PASS | BLOCK | No verdict |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
${rows(comparisons.map(one => [one.project, one.model, one.kind + (one.part === 2 ? " (part 2)" : ""), "90.0%", "88.0%", truth(one) === "not clear" ? LOSS.close : LOSS[one.kind], "0.9", truth(one), "0", "0", "0"]))}
${left ? `\nThese have too few runs to be measured: apify gpt-6-luna close.\n\n| Campaign | Verdict | Pairs | Checked |\n|---|---|---:|---:|\n${rows([...Array(left).keys()].map(i => [`campaign-apify-gpt-6-luna-close-${i + 1}`, "PASS", "120", "yes"]))}\n` : ""}
## Every campaign

| Part | Project | Model | Comparison | No. | Verdict | Pairs | Lost | Runs | Cost | Minutes | Checked |
|---|---|---|---|---|---|---:|---:|---:|---:|---:|---:|
${rows(tests.map(one => [one.part, one.project, one.model, one.kind, one.no, one.said, "80", "0", "1,244", "$0.10", "5", unchecked.includes(nameOf(one)) ? "**no**" : "yes"]))}

## Single runs, against the other rules on the recorded full runs

| Project | Model | Comparison | Live | Default rule | Default rule, 40 rounds | Random Case Draw, replayed |
|---|---|---|---:|---:|---:|---:|
${rows(comparisons.map(one => [one.project, one.model, one.kind + (one.part === 2 ? " (part 2)" : ""), "1,240", truth(one) === "not clear" ? "1,900" : "1,900 (80%)", "2,000 (100%)", "nan"]))}
${rows(["apify", "deepagents", "mapbox"].map(project => [`**${project}**`, "", "mean, part 1", "**1,240**", "**1,900**", "**2,000**", "**nan**"]))}

## One task alone, or all tasks in one run

| Project | Alone | In a full run | Difference | Error | Both parts | Error | Both parts, every pair |
|---|---:|---:|---:|---:|---:|---:|---:|
${rows(["apify", "deepagents", "mapbox"].map(project => [project, "86.2%", "84.0%", "+2.2", "0.5", "+1.9", "0.4", "+1.8"]))}

The ${tests.length} jobs in this report cost $90.10. Attempts that started again cost $1.20 more.
${again.length ? `\n## Jobs that started again\n\n| Job | Try | Why | Pairs so far |\n|---|---|---|---:|\n${rows(again.map(job => [].concat(job)).map(([job, pairs = 0]) => [job, "1", "a task without a result", pairs]))}\n\n## When the runner stopped\n\n- one job failed three times\n` : ""}${blocked ? `\n## Tasks without a result\n\n| Project | Model | Version | Runs | Without a result | Blocked | Time limit |\n|---|---|---|---:|---:|---:|---:|\n| deepagents | gpt-6-luna | head | 1,080 | ${blocked} | ${blocked} | 0 |\n` : ""}`;
}

// The draws of each planned test in the form of curves.json: 80 made-up draws, and a line that ends where the answer is.
function curvesOf(text) {
  const DIGITS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_", code = height => DIGITS[Math.floor((height + 2000) / 64)] + DIGITS[(height + 2000) % 64];
  return Object.fromEntries([...text.matchAll(/^\| 1 \| (\S+) \| (\S+) \| (\S+) \| (\d+) \| (\w+) \| (\d+) \|/gm)].map(([, project, model, kind, no, said, pairs]) => {
    const end = {PASS:2000, BLOCK:-2000}[said] ?? 400;
    return [[project, model, kind, no].join("-"), {tasks:84, draws:"bbno".repeat(pairs / 4), line:[...Array(+pairs).keys()].map(i => code(Math.round(end * (i + 1) / pairs))).join("")}];
  }));
}
const read = text => readReport(text, curvesOf(text));

const plain = html => html.replace(/<(style|script)>[\s\S]*?<\/\1>|<svg[\s\S]*?<\/svg>/g, "").replace(/<[^>]+>/g, " ").replaceAll("&nbsp;", " ").replace(/\s+/g, " ").replace(/ ([.,:])/g, "$1");
function shown(options) {
  const result = read(madeUp(options)), page = liveTestPage(result), home = liveSection(result);
  for (const html of [page, home]) assert.doesNotMatch(html.replace(/<(style|script)>[\s\S]*?<\/\1>/g, ""), /NaN|undefined|null|Infinity|<(ul|p|span|td)\b[^>]*>\s*<\/\1>/);
  // Every planned test is one dot in each of the two sizes, and the sentence below the headline adds up to all of them.
  const names = [...home.matchAll(/ data-i="([\d ]+)"/g)].flatMap(match => match[1].split(" ").map(Number));
  assert.deepEqual([names.length, new Set(names).size, Math.max(...names)], [2 * result.first.all, result.first.all, result.first.all - 1]);
  const {clear, right, wrong, open, error, close, all} = result.first;
  assert.deepEqual([right + wrong + open + error, clear + close], [clear, all]);
  assert(plain(page).includes(plain(home).match(/(All \d+ (answers|tests) were|We know what is right in) .*? to judge(\. There,[^.]*)?\./)[0]));
  // The top of the page and the home page say the same about the promises as the table.
  const kept = (page.match(/<td class="kept">/g) ?? []).length, top = plain(page.slice(0, page.indexOf('id="answers"')));
  assert(top.includes(`${kept} of 5 promises kept.`) && top.includes("Broken: “") === (kept < 5) && plain(home).includes(promised(result)), "The promises");
  assert.equal(/class="verdict ship"/.test(page), kept === 5 && !result.half);
  return {result, page:plain(page), home:plain(home), label:home.match(/role="img" aria-label="([^"]+)"/)[1], html:page, section:home};
}

test("all answers right", () => {
  const {page, home, label, html} = shown();
  assert.match(html, /class="verdict ship">5 of 5 promises kept\.</);
  assert(page.includes("No wrong answer in the 84 planned tests, and none in the 30 extra ones where we know what is right. In the 84 planned tests, ARCI always had an answer. In the 30 extra tests, ARCI always had an answer."));
  assert(home.includes("All five were kept.") && page.includes("The 84 tests are 22 comparisons") && page.includes("In 6 of the 22 comparisons nothing was changed, in 8 the makers changed something, and in 8 we made the new version worse."));
  assert(page.includes("We know what is right in all of them, and none of these answers was wrong.") && page.includes("ARCI was right in all 114 tests where we know what is right.") && page.includes("Right answers: 100% with Random Case Draw, 80% with the default rule"));
  assert(!page.includes("What a gap means") && !page.includes("Those are the hardest tests"));
  assert(home.includes("84 tests. Not one wrong answer.") && home.includes("All 84 answers were right. There was no “can’t tell yet”, no error, and no test too close to our limit to judge."));
  assert(home.includes("four AI models from two companies") && page.includes("four AI models from two companies") && !/half of the test/.test(page + home));
  assert(home.includes("Most of these tests were not hard, and 84 are too few to prove that ARCI is wrong at most 1 time in 40."));
  assert.equal(label, "84 dots, one for each test. Nothing was changed: 24 times ship. The makers changed something: 30 times ship. We made it worse on purpose: 30 times stop. No answer is wrong.");
  assert.doesNotMatch(page + home, /Broke off|Wrong answer |broke off with an error counts/);
  assert(page.includes("cost about $97 for this whole test"), "The report, what started again, and step 0");
});

test("one wrong answer in each part is named right below the verdict", () => {
  const {page, home, html, result} = shown({says:{"mapbox claude-haiku-5-5 worse 2":"PASS", "apify gpt-6-luna later 3":"BLOCK", "apify gpt-6-luna later 4":"BLOCK"}});
  assert.match(html, /class="verdict ship">5 of 5/); // promise 1 allows one wrong answer
  const top = page.slice(0, page.indexOf("One dot for each."));
  assert(top.includes("1 wrong answer in the 84 planned tests. Mapbox with Claude Haiku 5.5, test 2: ARCI said ship, but the version that we made worse lost 17.2 in 100 tasks, and we accept 10."));
  assert(html.includes('<a href="#test-mapbox-claude-haiku-5-5-worse-2">Mapbox with Claude Haiku 5.5, <span class="nb">test 2</span></a>:') && !html.includes("#test-apify-gpt-6-luna-later"), "A planned test opens in the picture, and an extra one is not there");
  assert(!top.includes("We had promised one at most") && top.includes("If we count the extra tests too, 4 of 5 are kept. Broken then: “At most one wrong answer”."));
  assert(top.includes("In the extra tests, ARCI gave 2 more wrong answers. The plan said before the first test that the extra ones do not decide. Apify with GPT-6 Luna, the makers’ later work, tests 3 and 4: ARCI said stop, but the makers’ new version was not worse."));
  assert(page.includes("the wrong answers are named at the top of this page"));
  // Two wrong answers of one comparison share a line, and each has its own link. One in the extra tests is "the wrong answer".
  const two = shown({says:{"apify gpt-6-luna same 1":"BLOCK", "apify gpt-6-luna same 3":"BLOCK", "apify gpt-6-luna later 2":"BLOCK"}});
  assert(two.html.includes('<b>Apify with GPT-6 Luna, <span class="nb">tests <a href="#test-apify-gpt-6-luna-same-1" aria-label="Apify with GPT-6 Luna, test 1">1</a> and <a href="#test-apify-gpt-6-luna-same-3" aria-label="Apify with GPT-6 Luna, test 3">3</a>:</span></b> ARCI said stop, but nothing had changed.'));
  assert(two.page.includes("the wrong answer is named at the top of this page"));
  assert(home.includes("84 tests. One wrong answer.") && home.includes("83 right answers, 1 wrong one, no “can’t tell yet” and no error. No test was too close"));
  assert.equal(extraWrong(result), "We also ran 30 extra tests. They do not count for the result, and our plan said so before the first test. In them, ARCI gave 2 wrong answers.");
  assert(home.includes(extraWrong(result)));
  const red = shown({says:{"mapbox claude-haiku-5-5 worse 2":"PASS", "apify gpt-6-luna same 1":"BLOCK"}});
  assert.match(red.html, /class="verdict stop">4 of 5/);
  assert(red.home.includes("84 tests. 2 wrong answers.") && red.page.includes("test 1: ARCI said stop, but nothing had changed.") && red.page.includes("none of these answers was wrong"));
  assert(red.page.includes("We had promised one at most, because most of these tests were not hard. So this is worse than we expected. Until we know why, do not use this rule for a decision that matters.") && red.home.includes("Four of the five were kept. Broken: “At most one wrong answer”.") && !red.home.includes("extra tests"));
});

test("a test that broke off has its own look and its own count", () => {
  const {page, home, label, section, result} = shown({says:{"deepagents gpt-6-luna same 1":"ERROR"}});
  assert(page.includes("In the 84 planned tests, 1 test broke off with an error. In the 30 extra tests, ARCI always had an answer.") && page.includes("counts here as if it had used all 1,000 draws"));
  assert(home.includes("83 right answers, no wrong one, no “can’t tell yet” and 1 test that broke off with an error.") && home.includes("Broke off with an error"));
  assert(label.includes("Nothing was changed: 23 times ship, 1 error.") && !label.includes("can’t tell"));
  const [, i] = section.match(/<g class="error" data-i="(\d+)">/);
  assert.equal(result.planned[i].id, "deepagents-gpt-6-luna-same-1");
});

test("too close to judge, and no answer", () => {
  const close = ["mapbox gpt-6-luna change"], says = {"mapbox gpt-6-luna change 1":"INCONCLUSIVE", "mapbox gpt-6-luna change 2":"ERROR"};
  const {page, home, html} = shown({close, says:{...says, "apify claude-haiku-5-5 worse 1":"INCONCLUSIVE"}});
  assert.match(html, /class="verdict ship">5 of 5/);
  assert(home.includes("80 tests. Not one wrong answer.") && home.includes("We know what is right in 80 of our 84 tests. There: 79 right answers, no wrong one, 1 time “can’t tell yet” and no error. The other 4 were too close to our limit to judge. There, ARCI said ship 2 times and “can’t tell yet” once, and 1 test broke off with an error."));
  const sure = shown({close, later:false});
  assert(sure.home.includes("The other 4 were too close to our limit to judge. There, ARCI said ship 4 times.") && sure.page.includes("makes our score look better."));
  assert(page.includes("In the 84 planned tests, ARCI could not tell 2 times and 1 test broke off with an error.") && home.includes("Pale: too close to our limit to judge") && page.includes("Those are the hardest tests, so leaving them out makes our score look better."));
  // A test that nobody can judge can have no answer either. The page counts it.
  assert(shown({close, says}).page.includes("In the 84 planned tests, ARCI could not tell once and 1 test broke off with an error."));
  assert(shown({close}).page.includes("1 was too close to our limit to judge. There, ARCI said ship once. Those are the hardest tests, so leaving them out makes the score below look better."), "What ARCI said in the extra test that nobody can judge");
  const extra = shown({close:["apify gpt-6-luna later"]}).page;
  assert(extra.includes("makes the score below look better.") && !extra.includes("makes our score look better."));
});

test("one half", () => {
  for (const [half, company] of [["anthropic", "Claude Haiku 5.5"], ["openai", "GPT-6 Luna"]]) {
    const {page, home} = shown({halves:[half]});
    for (const text of [page, home]) assert(text.includes("Only half of the test was done.") && text.includes("two AI models from one company"), half);
    assert(home.includes("42 tests. Not one wrong answer.") && page.includes(company + " ran all three projects"));
    assert(page.includes(`The other half, with the models from ${half === "openai" ? "Anthropic" : "OpenAI"}, began too, but it has no full result.`));
    // The plan changed for one half, so the page says it wherever that half is in the result.
    assert.equal(page.includes("the half with OpenAI’s models"), half === "openai");
    assert(page.includes("For now, the 42 planned tests of this half decide.") && page.includes(half === "openai" ? "Three things you have to believe us" : "Two things you have to believe us") && page.includes("The 42 tests are 11 comparisons"));
    assert.equal(/GPT/.test(page), half === "openai");
  }
});

test("the money ended", () => {
  const {page, result} = shown({left:3, begun:["campaign-apify-gpt-6-luna-close-4", "full-apify-gpt-6-luna-head-cut-1"]});
  assert.deepEqual([result.unmeasured, result.broken, result.extra.length], [3, 1, 30]);
  assert(page.includes("3 more tests could not be judged, because the money ended before we could measure the loss. 1 more test began and never had a result."));
  const none = shown({later:false});
  assert(!none.page.includes("extra test") && !none.page.includes("We also ran extra tests"));
  assert(shown({later:false, left:1}).page.includes("No extra test could be judged."));
});

test("the last extra tests still run", () => {
  const says = {"apify gpt-6-luna later 3":"BLOCK"}, repeats = "102 of 190 (anthropic), 132 of 190 (openai)";
  const {page, home, result} = shown({repeats, still:"openai", says});
  assert.equal(result.left, 58);
  assert(page.includes("The planned tests are over, and the last extra ones still run. The plan and the five promises") && page.includes("So far, we ran 30 extra tests:") && page.includes("58 more tests are still to come. They repeat comparisons from before.") && page.includes(" for the tests so far, and "));
  assert(page.includes("In the extra tests so far, ARCI gave 1 wrong answer. The plan said") && home.includes("So far, we also ran 30 extra tests. They do not count for the result, and our plan said so before the first test. In them, ARCI gave one wrong answer."));
  // One half can be over because its money was used. Then nothing is to come there.
  for (const over of [shown({repeats, says}), shown({says})]) assert(over.result.left === 0 && !/still to come|still run|[Ss]o far/.test(over.page + over.home));
  assert(shown({repeats:"189 of 190 (openai)", still:"openai", halves:["openai"]}).page.includes("1 more test is still to come. It repeats comparisons"));
  assert.throws(() => shown({repeats, still:"other"}), /how many repeats are left/);
});

test("what had to start again is counted", () => {
  const exams = ["full-deepagents-gpt-6-luna-head-1", "full-deepagents-gpt-6-luna-head-2"], one = "campaign-mapbox-gpt-6-luna-worse-1", why = "because a task got no answer or the work was interrupted.";
  assert(shown({again:exams}).page.includes(`An exam ended without a result 2 times, ${why} We started them again, and the report names each time. After its practice exams`));
  const {page} = shown({again:[...exams, one], blocked:2});
  assert(page.includes(`An exam ended without a result 2 times, and a test once, ${why} Some answers were missing because OpenAI blocked the request.`) && !page.includes("already begun"));
  assert(shown({again:[[one, 37]]}).page.includes(`A test ended without a result once, ${why} We started them again, and the report names each time. One of these tests had already begun.`));
  // A job that began and never had a result did not start again.
  assert(!shown({again:["campaign-apify-gpt-6-luna-close-4"], begun:["campaign-apify-gpt-6-luna-close-4"]}).page.includes("ended without a result"));
  assert(!shown().page.includes("ended without a result"));
});

test("a promise that broke is named at the top, with its numbers in the table", () => {
  const {page, home, html} = shown({gaps:["apify, mapbox", "no project"]}), top = page.slice(0, page.indexOf("One dot for each."));
  assert.match(html, /class="verdict ink">4 of 5/);
  assert(top.includes("Broken: “A task alone is a fair test”. In Apify and Mapbox, a task did not pass equally often alone and in a whole exam. If we count the extra tests too, 5 of 5 are kept.") && home.includes("Four of the five were kept. Broken: “A task alone is a fair test”. In Apify and Mapbox, a task did not"));
  assert(page.includes("Broken In Apify, tasks passed 86.2 times in 100 alone and 84.0 times in a whole exam. In Mapbox, tasks passed 86.2") && page.includes("What a gap means: In Apify and Mapbox, a task did not pass equally often"));
  assert(shown({gaps:["no project", "deepagents"]}).page.includes("What a gap means: In Deep Agents,"));
  assert(shown({fewer:"deepagents"}).page.includes("Broken Fewer in Deep Agents, but not in Apify and Mapbox") && shown({fewer:"no project"}).page.includes("Broken Fewer in no project"));
});

test("a record that does not give its answer again is named", () => {
  const {page, result} = shown({unchecked:["apify claude-haiku-5-5 change 1"]});
  assert(page.includes("4 of 5 promises kept.") && page.includes("Broken: “Every answer can be recalculated”.") && page.includes("Broken 83 of 84"));
  assert.equal(result.planned.filter(answer => !answer.checked).length, 1);
  assert(page.includes("Its record does not give this answer again.") && !shown().page.includes("does not give this answer again"));
});

// The other pages and the documents say what came out, too. A new report needs them written anew.
test("every page and document says the same about the result", {skip:!record && "No live test yet"}, () => {
  const {first, every, extra, half, left, marks} = record, all = first.right === first.all, more = every.wrong - first.wrong, none = extra.filter(answer => answer.verdict === "INCONCLUSIVE").length, missed = marks.filter(mark => !mark.yes).map(mark => mark.name.toLowerCase()), read = file => readFileSync(new URL("../../" + file, import.meta.url), "utf8");
  const site = `It kept ${kept(record) === 5 ? "all five of our promises" : `${kept(record)} of our 5 promises`}, and ARCI gave ${wrongCount(first.wrong)} in the ${first.clear} planned tests.${more ? ` In ${extra.length} extra tests${left ? " so far" : ""}, it gave ${wrongCount(more)}${untold(extra)}.` : ""}${half ? " Only half of that test was done." : ""}`;
  const marked = ` The test met ${kept(record) === 5 ? "all 5" : `${kept(record)} of the 5`} marks that we had fixed before.${missed.length ? ` It missed: ${missed.join(", ")}.` : ""}${more ? ` In ${extra.length} extra campaigns${left ? " so far" : ""}, ARCI gave ${many(more, "wrong verdict", "wrong verdicts").replace(/^1 /, "one ")}${none ? `, and no verdict in ${none}` : ""}.` : ""}`;
  const said = (all ? `All ${first.all} planned campaigns gave the right verdict.` : `The right verdict is known for ${first.clear} of the ${first.all}${half ? "" : " planned"} campaigns. ARCI gave it in ${first.right}, a wrong one in ${first.wrong}, no verdict in ${first.open} and an ERROR in ${first.error}.`) + marked;
  for (const file of ["rules/section.mjs", "case-draw/page.mjs", "trust/page.html"]) assert(read("compare/public-site/" + file).includes(site), file);
  for (const file of ["README.md", "docs/REFERENCE.md", "docs/recipes/check-change.md"]) assert(read(file).replace(/\s+/g, " ").includes(said), file);
  assert(read("compare/public-site/setup/page.html").includes((kept(record) === 5 ? "all five promises kept" : `${kept(record)} of 5 promises kept`) + (more ? `, and ${wrongCount(more)} in the extra tests.` : "")));
  // The page with all results and the list of studies have these numbers, too. They say that repeats still run as long as they do.
  const results = "bench/random_cases/live/README.md";
  for (const file of [results, "docs/STUDIES.md"]) {
    const text = read(file).replace(/\s+/g, " ");
    assert(text.includes(`${extra.length} extra campaigns`), file + ": the extra campaigns");
    assert(left ? new RegExp(`\\b${left} (of the \\d+ )?repeats[^.]* still run\\b`).test(text) : !/repeats[^.]* still run\b/.test(text), file + ": the repeats that are left");
  }
  // Each wrong answer has its explanation there, below the heading that the website links to.
  assert(!every.wrong || read(results).includes("\n## The wrong verdict\n"), "The website links to #the-wrong-verdict");
  for (const {id, state} of record.answers) assert(state !== "wrong" || read(results).includes("campaign-" + id) && read("compare/public-site/live-test/page.mjs").includes(`"${id}":`), id + " has no explanation");
});

test("no test that we can judge", () => {
  const close = Object.values(HALVES).flatMap(([small, large]) => [...["apify", "deepagents", "mapbox"].flatMap(project => ["change", "worse", "same"].map(kind => [project, small, kind].join(" "))), `apify ${large} change`, `apify ${large} worse`]);
  const {page, home} = shown({close, later:false});
  assert(home.includes("All 84 tests were too close to our limit to judge.") && page.includes("There is no planned test where we know what is right."));
  assert(page.includes("Broken No test where we know what is right"));
});

test("the dots pile up where they belong", () => {
  const {html, section, result} = shown({close:["mapbox gpt-6-luna change"]});
  const pictures = html => [...html.matchAll(/<svg class="(wide|slim)" viewBox="0 0 (\d+) [\d.]+" data-r="(\d+)">([\s\S]*?)<\/svg>/g)].map(([, name, width, r, body]) => ({name, width:+width, r:+r,
    dots:[...body.matchAll(/data-i="(\d+)"><circle cx="([\d.]+)" cy="([\d.]+)"/g)].map(([, i, x, y]) => [+i, +x, +y])
      .concat([...body.matchAll(/data-i="([\d ]+)"><path class="all" stroke-width="\d+" d="M([^"]+)h0"/g)].flatMap(([, own, d]) => d.split("h0M").map((at, k) => [+own.split(" ")[k], ...at.split(" ").map(Number)]))).sort(([a], [b]) => a - b)}));
  const all = pictures(html);
  assert.deepEqual([all.length, all.flatMap(({dots}) => dots).length], [6, 2 * 84]);
  assert.deepEqual(pictures(section), all, "The home page has the same picture in fewer bytes");
  for (const {name, width, r, dots} of all) {
    const limit = (10 + 12) / 48 * width, id = i => result.planned[i].id;
    for (const [k, [i, x, y]] of dots.entries()) {
      assert.equal(x + r < limit, !id(i).includes("-worse-"), id(i) + " crosses the limit");
      for (const [other, a, b] of dots.slice(k + 1)) assert(Math.hypot(a - x, b - y) > 2 * r, `${name}: ${id(i)} covers ${id(other)}`);
    }
    const across = dots.map(([, x]) => x);
    if (id(dots[0][0]).includes("-same-")) assert(Math.max(...across) - Math.min(...across) < 6 * r, "One narrow pile");
  }
});

test("a report that does not add up stops the build", () => {
  const good = madeUp();
  assert.throws(() => read(good.replace("84 of 84 clear", "83 of 84 clear")));
  assert.throws(() => read(good.replace("| 1 | apify | gpt-6-luna | change | 1 | PASS", "| 1 | apify | gpt-6-luna | change | 1 | INCONCLUSIVE")));
  assert.throws(() => read(good.replace("## Every campaign", "## All campaigns")), /Every campaign/);
  assert.throws(() => read(good.replaceAll("**1,900**", "**nan**")), /No number/);
  assert.throws(() => readReport(good, {...curvesOf(good), "apify-gpt-6-luna-change-1":{draws:"bb", line:"AAAA"}}), /curves\.json does not fit/);
});

test("the fixed headlines, the home page and the sentence about the GitHub Action", () => {
  assert.deepEqual([0, 1, 2].map(wrongWords), ["Not one wrong answer.", "One wrong answer.", "2 wrong answers."]);
  const html = '<main><section class="proof" id="proof"><p>Before</p></section><section id="limits">In our study, no answer that we could check was wrong.</section></main>', result = read(madeUp());
  assert.equal(withLive(html, null), html);
  assert.match(withLive(html, result), /^<main><section class="proof" id="proof"><p>Before<\/p><\/section>\s*<section class="live" id="live"[\s\S]*<\/section><section id="limits">In our study of one agent, no answer that we could check was wrong\. In the <a href="#live">live test<\/a> of our newest rule on three other projects, ARCI gave no wrong answer in the 84 planned tests\.<\/section><\/main>$/);
  const template = withLive(readFileSync(new URL("../public-site/home/page.html", import.meta.url), "utf8"), result);
  assert(template.includes("84 tests. <span>Not one wrong answer.") && template.includes('id="limits"'), "The home page has a place for the live test");
  checkAction(actionLine, "interval, case-history or random-order");
  checkAction("Another sentence", "random-order or random-cases");
  assert.throws(() => checkAction(actionLine, "random-order or random-cases"), /action\.yml/);
});
