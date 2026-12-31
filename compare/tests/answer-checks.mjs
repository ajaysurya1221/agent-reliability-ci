// Open real files on the Compare page and hold the panel against the command's own answers.
// Both browser suites use this, so the live and the offline page are checked alike.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";

const root = new URL("../../", import.meta.url);
const read = path => readFileSync(new URL(path, root), "utf8");
const vectors = JSON.parse(read("tests/unit/compare/vectors.json"));
const loaded = file => file.path ? {name: file.path.split("/").pop(), text: read(file.path)} : file;
export const vector = name => {
  const found = vectors.find(item => item.name === name);
  assert(found, "No shared case is called " + name);
  return {...found, files: found.files.map(loaded)};
};

// Runs in the page: fill the dialog as a person would and press its button.
export async function openFiles(files, choices) {
  const dialog = document.getElementById("importer");
  if (!dialog.open) document.querySelector("#main [data-action=import]").click();
  if (files) ["oldFile", "newFile"].forEach((id, i) => {
    const field = document.getElementById(id), data = new DataTransfer();
    if (files[i]) data.items.add(new File([files[i].text], files[i].name));
    field.files = data.files;
    field.dispatchEvent(new Event("change"));
  });
  for (const [id, value] of Object.entries(choices || {})) document.getElementById(id).value = value;
  await document.getElementById("openFile").onclick();
  return dialog.open ? document.getElementById("importError").textContent : "";
}
const shown = () => {
  const text = id => document.getElementById(id).textContent, panel = document.getElementById("opinion");
  const items = id => [...document.getElementById(id).children].map(item => item.textContent);
  const tasks = document.querySelector("#overview .comparison");
  return {
    visible: panel.offsetHeight > 0, answer: text("opWord") + (text("opText") ? ". " + text("opText") : ""),
    second: text("opSecond"), grade: text("opGrade"), next: items("opNext"), limits: items("opLimits"),
    lines: [...document.querySelectorAll("#opLines tbody tr")].map(row => [...row.children].map(cell =>
      [...cell.children].map(part => part.textContent).join("  ") || cell.textContent)),
    ranges: [...document.querySelectorAll("#opChart b")].map(mark => mark.textContent),
    from: text("opFrom"), sides: [...document.querySelectorAll("#opSides > span")].map(line => line.textContent),
    swap: !!document.querySelector("#opSides button"), coverage: text("coverage"), heard: !document.querySelector("#opChart b")?.closest("[aria-hidden=true]"),
    missing: text("opMissing"), first: !!(panel.compareDocumentPosition(tasks) & Node.DOCUMENT_POSITION_FOLLOWING),
    tasks: tasks.offsetHeight > 0, asks: document.getElementById("opPlan").open, notes: items("opNotes"),
    print: document.getElementById("printout").textContent,
  };
};
const capital = text => text[0].toUpperCase() + text.slice(1);
// The page keeps every sentence of the command. It only says "can’t tell yet" for "cannot tell", Old and New for
// OLD and NEW, task for test, and prints a real minus sign and commas in large numbers.
const commas = digits => digits.replace(/(?=(?:\d{3})+$)(?!^)/g, ",");
const worded = text => text.split(/('[^']*')/).map((part, i) => i % 2 ? part : part.replaceAll("OLD", "Old").replaceAll("NEW", "New")
  .replace(/(^|[ (])-(?=\d)/g, "$1−").replace(/annot tell( yet)?/g, "an’t tell yet").replaceAll("tell yet either", "tell either")
  .replaceAll("different task or check", "different input or check").replaceAll("same task and the same check", "same input and the same check")
  .replace(/\b([Tt])est(s?)\b(?! the change)/g, "$1ask$2").replace(/\d{4,}(?= (tasks|runs|went|of \d))/g, commas).replace(/(\d+)\/(\d+)/g, (_, a, b) => commas(a) + "/" + commas(b))).join("");

// The command names its options. For files on this page, the answer names the field that does the same.
const fields = text => worded(text).replace("with --runs", "in the field “Runs per task”").replace("with --plan", "with the list “Planned tasks”")
  .replace(/for example --runs (\S+) if/, "for example $1 in the field “Runs per task”, if");

function matches(found, {document, files}, name) {
  const {sentences} = document, told = files ? fields : worded;
  assert(found.visible && found.first, name + ": the answer should lead");
  assert.equal(found.answer, capital(told(sentences.answer.replace("Answer: ", ""))), name);
  assert(!files || !/ --[a-z]/.test([found.answer, ...found.next].join(" ")), name + ": this page has no options");
  assert.equal(found.second, worded(sentences.second || ""), name);
  assert.deepEqual([found.grade, found.next, found.limits], [worded(sentences.headline), sentences.next.map(told), sentences.limits.map(worded)], name);
  assert.deepEqual(found.lines, document.lines.map(line => [worded(line.label), ...line.shown.map(worded)]), name);
  const said = [sentences.answer, sentences.second].flatMap(text => [...(text || "").matchAll(/[-+]?[\d.]+ to [-+]?[\d.]+(?= \(95%\))/g)].map(match => match[0]));
  for (const range of said) assert(found.ranges.includes(worded(range)), `${name}: the chart should show ${range}`);
  for (const {test} of document.missing.slice(0, 50)) assert(found.missing.includes(test), `${name}: ${test} should be listed`);
  assert.deepEqual(found.notes.slice(0, sentences.notes.length + sentences.remarks.length), [...sentences.notes, ...sentences.remarks].map(worded), name);
  // Mixed up files turn the answer around, so their names stand beside it. One file can hold both sides, which have names too.
  assert.deepEqual(found.sides, [["Old", document.old.name], ["New", document.new.name]].map(([label, side], i) =>
    [label, [side, files?.length === 2 ? files[i].name : null].filter(part => part !== null).join(" in ")])
    .filter(([, known]) => known).map(([label, known]) => `${label}: ${known}`), name);
  assert.equal(found.swap, !!files, name);
  assert(found.heard, name + ": a screen reader should reach the ranges");
  if (!found.from) assert(found.print.includes(worded(sentences.headline)), name + ": the printed report should hold the answer");
  if (document.missing.length) assert(!found.print.includes("→"), name + ": the report compares rates of different tests");
}

export async function checkAnswer(page) {
  const open = (files, choices) => page.evaluate(openFiles, files, choices);
  const state = () => page.evaluate(shown);
  const demo = await state();
  assert(demo.visible && !demo.first && demo.tasks, "The example shows its tasks first");
  assert.match(demo.answer, /^Can’t tell yet\. 9 tasks went up and 11 went down, which luck can explain\. Range −5\.9 to \+7\.2 \(95%\)\.$/);
  assert(await page.evaluate(() => document.getElementById("opPlan").hidden && document.getElementById("opMissing").hidden));

  // The same words as the command, for files of every kind that this page reads.
  for (const name of ["the example", "better", "worse", "better whatever is missing", "a small settled end", "nothing changed",
    "five runs each", "scores with gaps", "two checks changed", "names that need care", "skill-creator, public file 1",
    "plugin eval, with and without", "plugin eval, two versions", "SWE-bench, every list", "SWE-bench, empty patches"]) {
    const item = vector(name);
    assert.equal(await open(item.files), "", name);
    matches(await state(), item, name);
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), name + " is too wide");
  }

  // The largest files that the page reads: the numbers get commas and still fit on a small phone.
  const many = every => Array.from({length: 100000}, (_, i) => JSON.stringify({task_id: "t" + i, outcome: i % every ? "pass" : "fail"})).join("\n");
  assert.equal(await open([{name: "old.jsonl", text: many(8)}, {name: "new.jsonl", text: many(5)}]), "");
  const large = await state();
  assert(large.answer.startsWith("Worse on these 100,000 tasks.") && large.lines[0].join().includes("87,500/100,000"), large.lines.join(" | "));
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "100,000 tasks are too wide");

  // Scores have no view of single tasks. Links to Switch must not offer an empty worksheet.
  await open(vector("scores").files);
  assert.equal((await state()).tasks, false);
  assert(await page.evaluate(() => [...document.querySelectorAll("nav [data-view=switch]")].every(e => e.disabled || e.getAttribute("aria-disabled") === "true")));
  await page.evaluate(() => document.querySelector("nav [data-view=plan]").click());
  assert.equal(await page.evaluate(() => document.getElementById("plan-tasks").value), "30");
  await page.evaluate(() => document.querySelector("nav [data-view=overview]").click());
  assert((await state()).visible, "Plan and back must keep the answer");

  // What the command asks, the dialog asks.
  assert.equal(await open(vector("two grades, no choice").files), "Old version: the file holds outcome and score. Choose one above.");
  assert(await page.evaluate(() => document.getElementById("importError").classList.contains("choice")), "A question is not an error");
  assert.equal(await page.evaluate(() => document.activeElement.id), "askGrade");
  assert.equal(await open(null, {askGrade: "score"}), "");
  matches(await state(), vector("two grades, the score"), "the chosen grade");
  assert.match(await open(vector("skill-creator, unknown sides").files), /'mpx', 'plain'/);
  assert.deepEqual(await page.evaluate(() => [...document.getElementById("askNew").options].map(item => item.value)), ["", "mpx", "plain"]);
  assert.equal(await open(null, {askOld: "mpx", askNew: "plain"}), "");
  matches(await state(), vector("skill-creator, named sides"), "the chosen sides");
  assert.match(await open(vector("two benchmarks, no choice").files), /^Old version: /);
  assert.match(await open(null, {askOld: "with_skill"}), /^New version: /);
  assert.equal(await open(null, {askNew: "with_skill"}), "");
  matches(await state(), vector("two benchmarks"), "sides of two files");

  // Swap exchanges the files, and with them the answer and all that was chosen.
  const swapped = () => page.evaluate(() => { document.querySelector("#opSides button").click(); return document.activeElement.id; });
  await open([{name: "after.jsonl", text: vector("better").files[1].text}, {name: "before.jsonl", text: vector("better").files[0].text}]);
  const wrongWay = await state();
  assert(wrongWay.answer.startsWith("Worse on these 100 tasks.") && wrongWay.sides.join() === "Old: after.jsonl,New: before.jsonl", wrongWay.answer);
  assert.equal(await swapped(), "opinion", "A screen reader should hear the new answer");
  const rightWay = await state();
  assert(rightWay.sides.join() === "Old: before.jsonl,New: after.jsonl" && rightWay.answer.startsWith("Better on these 100 tasks."), rightWay.answer);
  assert.equal(rightWay.tasks, wrongWay.tasks, "The tasks follow the answer");
  await swapped();
  assert.deepEqual(await state(), wrongWay, "Twice is once");
  await open(vector("skill-creator, unknown sides").files);
  await open(null, {askOld: "mpx", askNew: "plain"});
  await swapped();
  assert.deepEqual((await state()).sides, ["Old: plain", "New: mpx"]);

  // A table that was saved as .txt opens. Another kind of file is refused with a reason.
  assert.equal(await open(vector("better").files.map(file => ({...file, name: file.name.replace("jsonl", "txt")}))), "");
  assert.deepEqual([(await state()).answer, (await state()).sides], [rightWay.answer, ["Old: old.txt", "New: new.txt"]]);
  assert.equal(await open([{name: "notes.txt", text: "Dear team"}, {name: "new.txt", text: "Hello"}]),
    "“notes.txt” is not a kind of file that this page reads. Choose a .jsonl, .csv or .json file.");
  assert(await page.evaluate(() => !document.getElementById("importError").classList.contains("choice")), "This one is an error");

  // Uneven runs name no winner until the plan is stated.
  await open(vector("uneven runs").files);
  let now = await state();
  assert(now.answer.startsWith("Can’t tell yet. ") && now.asks && !now.ranges.length);
  await page.evaluate(() => { document.getElementById("opRuns").value = "none"; document.getElementById("opRuns").focus(); });
  await page.key("Enter");
  await page.waitFor(() => document.getElementById("opError").textContent.startsWith("Runs per task must be"));
  await page.evaluate(() => { document.getElementById("opRuns").value = "1"; document.getElementById("opRuns").focus(); });
  await page.key("Enter");
  await page.waitFor(() => document.getElementById("opWord").textContent === "Can’t tell yet");
  matches(await state(), vector("uneven runs, one planned"), "planned runs");
  await page.evaluate(() => { document.getElementById("opRuns").value = "1, 2"; });
  await page.evaluate(() => document.getElementById("opAgain").onclick());
  matches(await state(), vector("uneven runs, one and two"), "planned runs per side");
  // A new import forgets what was planned for the last one.
  await open(vector("luck").files);
  assert.deepEqual(await page.evaluate(() => [document.getElementById("opRuns").value, document.getElementById("opTests").files.length]), ["", 0]);
  // A grade that the next file refuses stays in sight and can be changed.
  const row = more => [{name: "a.jsonl", text: JSON.stringify({task_id: "t", outcome: "pass", ...more})}, {name: "b.jsonl", text: '{"task_id":"t","outcome":"fail"}'}];
  assert.equal(await open(row({score: 1})), "Old version: the file holds outcome and score. Choose one above.");
  assert.equal(await open(null, {askGrade: "score"}), "New version: the file holds no such grade. Choose the other one above.");
  assert(await page.evaluate(() => document.getElementById("askGrade").checkVisibility()));
  assert.equal(await open(null, {askGrade: "pass"}), "");
  // Two files without a common grade: no choice helps, so none is offered.
  assert.equal(await open([row({})[0], {name: "b.jsonl", text: '{"task_id":"t","score":0.5}'}]),
    "These two files cannot be compared: one has only pass or fail, the other has only scores. Save both with the same kind of grade.");
  assert(!await page.evaluate(() => document.getElementById("askGrade").checkVisibility()));

  // A list of planned tests, and the refusal when a result is used as the list.
  const planned = vector("a plan"), wrong = vector("a result as the plan");
  const plan = file => page.evaluate(async file => {
    const data = new DataTransfer(), field = document.getElementById("opTests");
    data.items.add(new File([file.text], file.name));
    field.files = data.files;
    field.dispatchEvent(new Event("change"));
    document.getElementById("opRuns").value = "";
    await document.getElementById("opAgain").onclick();
    return document.getElementById("opError").textContent;
  }, file);
  await open(planned.files);
  assert.equal(await plan(planned.options.plan), "");
  matches(await state(), planned, "planned tests");
  await open(wrong.files);
  assert.match(await plan(wrong.files[1]), /^The list is one of the two results/);
  const marked = wrong.files.map(file => ({...file, text: "\uFEFF" + file.text}));
  await open(marked);
  assert.match(await plan(marked[1]), /^The list is one of the two results/, "a byte order mark hides nothing");
  assert.match(await plan(wrong.files[1]), /^The list is one of the two results/, "nor does leaving it out");
  // Tests that are in neither file still count, in the answer and in the view of single tasks.
  const eight = vector("luck with a gap").files.map(file => ({...file, text: file.text.replaceAll('"error"', '"fail"')}));
  await open(eight);
  const names = [...new Set(eight[0].text.trim().split("\n").map(line => JSON.parse(line).task_id))];
  assert.equal(await plan({name: "plan.txt", text: [...names, "never-ran"].join("\n")}), "");
  assert.deepEqual(await page.evaluate(() => [document.querySelectorAll("#map .tile").length, document.querySelectorAll("#map .tile.errors").length,
    document.getElementById("plan-tasks").value]), [names.length + 1, 1, String(names.length + 1)]);

  // An export speaks of the tests that the answer is about, and says what was left out.
  const line = (count, mark, from = 0) => Array.from({length: count}, (_, i) => JSON.stringify({task_id: "x" + (i + from), outcome: mark})).join("\n") + "\n";
  await open([{name: "o.jsonl", text: line(20, "fail") + line(200, "pass", 20)}, {name: "n.jsonl", text: line(20, "pass") + line(200, "fail", 20)}]);
  assert.equal(await plan({name: "plan.txt", text: Array.from({length: 20}, (_, i) => "x" + i).join("\n")}), "");
  now = await state();
  assert(now.print.includes("Old 0/20 · 0.0%   →   New 20/20 · 100.0%") && now.print.includes("200 tasks are not in the plan"), now.print);
  // Tests with a different task or check are not missing. The view below leaves them out and says so.
  await open(vector("two checks changed").files);
  now = await state();
  assert.equal(now.coverage, "All 7 pairs are complete.");
  assert(now.notes.includes("2 changed tasks are not in the view of single tasks below."));
  assert.equal(await page.evaluate(() => document.querySelectorAll("#map .tile").length), 7);
  // While nothing states the plan, the page counts no missing runs. It says why the view is absent.
  await open(vector("both uneven").files);
  now = await state();
  assert(!now.tasks && now.notes.includes("The view of single tasks needs the planned number of runs."));
  assert(now.print.includes("No range yet") && !now.print.includes("tried both ways"));
  // A decision record forgets the files and the plan of the comparison before it.
  await page.evaluate(() => { document.getElementById("opRuns").value = "7"; });
  await page.evaluate(async () => {
    document.querySelector("#main [data-action=import]").click();
    document.getElementById("one").click();
    const data = new DataTransfer(), field = document.getElementById("recordFile");
    data.items.add(new File([JSON.stringify(Demo.decision)], "decision.json"));
    field.files = data.files;
    field.dispatchEvent(new Event("change"));
    await document.getElementById("openFile").onclick();
  });
  assert.deepEqual(await page.evaluate(() => [document.getElementById("replay").hidden, document.getElementById("opinion").hidden,
    document.getElementById("opRuns").value, document.getElementById("opTests").files.length]), [false, true, "", 0]);
  // The label stands under its range, also at the edge.
  await open([{name: "o.jsonl", text: line(400, "fail")}, {name: "n.jsonl", text: line(400, "pass")}]);
  assert(await page.evaluate(() => {
    const [track, mark, label] = [".opTrack", ".opLine", ".opTrack b"].map(name => document.querySelector(name).getBoundingClientRect());
    return label.right <= track.right + 14 && label.right >= mark.left - 4;
  }), "The label should reach its range");

  // The command's own file, also for tools this page does not read. A damaged one is refused.
  const saved = {schema: "arci-compare/1", arci_version: "9.9.9", ...vector("luck with a gap").document};
  const file = document => [{name: "answer.json", text: JSON.stringify(document)}];
  assert.equal(await open(file(saved)), "");
  now = await state();
  matches(now, {document: saved}, "a saved answer");
  assert(now.from.startsWith("Imported answer, not checked.") && !now.tasks);
  // Its words could be anything, so an export holds numbers and fixed text alone.
  const planted = {...saved, lines: saved.lines.map(line => ({...line, shown: ["export-canary", "1", "2"]})),
    sentences: {...saved.sentences, headline: "export-canary", next: ["export-canary"], limits: ["export-canary"], answer: saved.sentences.answer + " export-canary"}};
  assert.equal(await open(file(planted)), "");
  assert(!(await state()).print.includes("canary"));
  for (const change of [{sentences: {...saved.sentences, answer: ""}}, {sentences: {...saved.sentences, answer: "Answer: better. All good."}}, {lines: []},
    {main: {...saved.main, answer: "better"}}, {main: {...saved.main, range: [5, 9]}}]) {
    assert.match(await open(file({...saved, ...change})), /not a complete arci-compare\/1 file/, JSON.stringify(change).slice(0, 80));
  }
  assert(await page.evaluate(() => document.getElementById("opPlan").hidden));
  assert.match(await open(file({...saved, main: {...saved.main, range: [0, 1e9]}})), /not a complete arci-compare\/1 file/);
  assert.match(await open([{name: "log.json", text: '{"eval":{},"samples":[]}'}]), /Run arci compare on your computer/);
  assert.match(await open([]), /Select your result files/);

  // A name from a file is text, whatever it holds, and never reaches an export.
  const name = '<img src="https://example.invalid/answer-canary">', rows = mark => [name, "b", "c", "d", "e", "f"]
    .map((test, i) => JSON.stringify({task_id: test, outcome: i ? "pass" : mark})).join("\n");
  await open([{name: "o.jsonl", text: rows("pass")}, {name: "n.jsonl", text: rows("error")}]);
  now = await state();
  assert(now.missing.includes(name) && !now.print.includes("canary"));
  assert(await page.evaluate(() => !document.querySelector("#opinion img")));

  // With only the keyboard: open the dialog, close it, reach the panel.
  await page.evaluate(() => document.querySelector("#main [data-action=import]").focus());
  await page.key("Enter");
  assert(await page.evaluate(() => document.getElementById("importer").open));
  await page.key("Escape");
  await page.evaluate(() => document.querySelector("#opMissing summary").focus());
  await page.key("Enter");
  assert(await page.evaluate(() => document.getElementById("opMissing").open));
  await page.key("Tab");

  await page.evaluate(() => document.querySelector("#local [data-action=demo]").click());
  const again = await state();
  assert.deepEqual([again.answer, again.first, again.tasks], [demo.answer, false, true], "Clearing should bring the example back");
  assert(await page.evaluate(() => !document.getElementById("main").textContent.includes("answer-canary")), "Nothing of a file may stay behind");
}
