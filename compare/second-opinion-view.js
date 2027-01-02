// Shows the answer of second-opinion.js. Text from files only ever enters text nodes.
const ArciOpinion = (() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const make = (tag, text, cls) => {
    const element = document.createElement(tag);
    if (cls) element.className = cls;
    if (text != null) element.textContent = text;
    return element;
  };
  const plural = (n, noun) => n + " " + noun + (n === 1 ? "" : "s");
  const capital = text => text[0].toUpperCase() + text.slice(1);
  const causes = {crashed: "Crashed", absent: "No result", "no grade": "No grade"};
  const listed = 200;
  // The files on show, with what was chosen and planned for them, and the names of the two versions.
  let opened = null, choices = {}, planned = {}, names = [], asked = 0, reason = "", activate;

  async function decode(file) {
    let bytes;
    try { bytes = await file.arrayBuffer(); } catch {
      throw new Error(`Cannot read “${file.name}”. If it changed after you chose it, choose it again.`);
    }
    try {
      return new TextDecoder("utf-8", {fatal: true, ignoreBOM: true}).decode(bytes);
    } catch {
      throw new Error(`“${file.name}” is not text in UTF-8. Choose another file, or save it as UTF-8.`);
    }
  }

  // The command writes "cannot tell", OLD and NEW, and calls a task a test. The page says "can’t tell yet" and "task",
  // as everywhere else, needs no capitals and puts commas in large numbers. Names in quotes stay as they are.
  const wording = [
    [/\bOLD\b/g, "Old"], [/\bNEW\b/g, "New"], [/(?<![^ (])-(?=\d)/g, "−"],
    [/(c)annot tell( yet| either|(?=,))?/gi, (_, c, end = " yet") => c + "an’t tell" + end],
    [/\b(different|same) task (or|and the same) check\b/g, "$1 input $2 check"],
    [/\b([Tt])est(s?)\b(?! the change)/g, "$1ask$2"],
    [/\d{4,}(?=(?: of \d+| more)? (?:tasks?|runs?|went)\b|\/\d)|(?<=\d\/|\bof )\d{4,}(?! ?points)/g, digits => Number(digits).toLocaleString("en")],
  ];
  const plain = text => text.split(/('[^']*'|"[^"]*")/).map((part, i) =>
    i % 2 ? part : wording.reduce((said, [words, own]) => said.replace(words, own), part)).join("");
  // The command names its options. The page points to its own fields.
  const field = text => plain(text)
    .replace("with --runs", "in the field “Runs per task”")
    .replace(/for example --runs (\S+) if/, "for example $1 in the field “Runs per task”, if")
    .replace("with --plan", "with the list “Planned tasks”");
  const refused = error => capital(plain(error.message).replace(/^(Old|New): /, "$1 version: ")
    .replace("; choose one with --grade", ". Choose one above")
    .replace("; choose one grade that both files hold with --grade", ". Choose a grade above that both files hold")
    .replace(/--grade (\w+): the file holds no such grade/, "the file holds no such grade. Choose the other one above")
    .replace(/so --grade \w+ finds no (.+)$/, "and no $1")
    .replace("Say which is which with --old NAME --new NAME, or give a second file", "Choose above which is old and which is new, or add a second file")
    .replace(/Say which with --(old|new) NAME/, "Choose the $1 version above")
    .replace("--old and --new name the same side", "the old and the new version are the same. Choose two different ones above")
    .replace(/so --(old|new) does not apply/, "so there is nothing to choose")
    .replace(/--(old|new) (?='|")/, "")
    .replace(/so --runs cannot say (\d+)/, "so $1 does not fit")
    .replace("task_id must be a text", "task_id is missing, or is not text").replace(/must be a text\b/, "must be text")
    .replace("--plan is one", "the list is one").replace(/^--plan:/, "the list:").replace("--plan must", "the list must")) + ".";
  // The first sentence is the answer. The rest explains it.
  function split(answer) {
    const text = plain(answer.replace(/^Answer: /, "")), at = text.indexOf(". ");
    return at < 0 ? [capital(text), ""] : [capital(text.slice(0, at)), text.slice(at + 2)];
  }

  // Why an answer stands alone, without the view of single tasks. Switch needs that view too.
  const alone = ({tests, runs}) => "The view of single tasks and Switch " + (tests.length > ArciData.limits.maxTasks ? "hold at most 10,000 tasks" :
    runs && runs[0] !== runs[1] ? "need the same number of runs on both sides" :
    tests.some(({name}) => /\p{Cc}/u.test(name)) ? "cannot show a task name with a tab or a line break in it" : "are not available for these files") + ". The answer is complete.";
  function evaluate(files, options) {
    const table = ArciCompare.prepare(files, options), rows = ArciCompare.rows(table);
    reason = alone(table);
    let comparison = null;
    // The view of single tasks needs a known plan and the same rounds on both sides. The answer does not.
    if (rows && table.runs) {
      try { comparison = withPlanned(ArciData.compare(...rows), table); } catch { comparison = null; }
    }
    return {answer: ArciCompare.describe(table), comparison};
  }
  // Planned tests that ran on neither side belong in the view too, as incomplete. Changed tests do
  // not: they have grades that cannot be compared, and the panel lists them.
  function withPlanned(c, table) {
    if (table.runs.some(runs => runs !== c.roundCount)) return null;
    const seen = new Set(c.tasks.map(task => task.id)), n = c.roundCount;
    const absent = table.tests.filter(test => !seen.has(test.name) && !ArciCompare.differs(test));
    if (!absent.length) return c;
    const more = absent.length * n;
    if (c.taskCount + absent.length > ArciData.limits.maxTasks || c.pairs + more > ArciData.limits.maxPairs) return null;
    const lost = absent.map(({name}) => ({
      id: name, old: Array(n).fill(null), new: Array(n).fill(null), losses: 0, wins: 0, ties: 0, errors: n,
      oldPass: 0, newPass: 0, oldMissing: n, newMissing: n, oldErrors: 0, newErrors: 0}));
    return {...c, tasks: [...c.tasks, ...lost].sort((a, b) => a.id < b.id ? -1 : 1), taskCount: c.taskCount + lost.length,
      pairs: c.pairs + more, errors: c.errors + more, oldMissing: c.oldMissing + more, newMissing: c.newMissing + more,
      oldRate: null, newRate: null, loss: null};
  }

  // --- the import dialog: ask what the command would ask

  // Pass or fail on one side and scores on the other: is there a grade that both files hold?
  const share = (files, options) => ["pass", "score"].some(grade => {
    try { ArciCompare.prepare(files, {...options, grade}); return true; } catch (error) { return !error.message.includes("the file holds no such grade"); }
  });
  function ask(refusal) {
    // A choice that was made stays in sight, so it can be changed when the next file refuses it.
    const grade = refusal.ask === "grade" || !!$("askGrade").value, sides = refusal.ask === "sides";
    $("ask").hidden = !grade && !sides && !$("askOld").value && !$("askNew").value;
    $("askGrade").closest("label").hidden = !grade;
    for (const [id, side] of [["askOld", "OLD"], ["askNew", "NEW"]]) {
      const here = sides && (!refusal.side || refusal.side === side);
      if (here) {
        const chosen = $(id).value;
        $(id).replaceChildren(new Option("Choose", ""), ...refusal.options.map(name => new Option(name, name)));
        if (refusal.options.includes(chosen)) $(id).value = chosen;
      }
      $(id).closest("label").hidden = !here && !$(id).value;
    }
    [...$("ask").querySelectorAll("label:not([hidden]) select")].find(select => !select.value)?.focus();
  }
  function forget() {
    $("ask").hidden = true;
    for (const id of ["askGrade", "askOld", "askNew"]) {
      if (id !== "askGrade") $(id).replaceChildren(new Option("Choose", ""));
      $(id).value = "";
      $(id).closest("label").hidden = true;
    }
  }
  // A table keeps its name when it was saved as .txt. What it is shows in its first line.
  function known(file) {
    if (/\.(jsonl|ndjson|csv|json|tsv|tab|xlsx?|ods|xml)$/i.test(file.name)) return file;
    const text = file.text.replace(/^\uFEFF/, "").trimStart(), first = text.split("\n", 1)[0];
    const type = /^\{.*\}\s*$/.test(first) ? ".jsonl" : /^[^{[<]*\btask_id\b/.test(first) && first.includes(",") ? ".csv" : "";
    if (!type && !/^[{[]/.test(text)) throw new Error(`“${file.name}” is not a kind of file that this page reads. Choose a .jsonl, .csv or .json file.`);
    return {...file, name: file.name + type, label: file.name};
  }
  function open(chosen) {
    const files = chosen.map(known), saved = files.length === 1 ? ArciCompare.load(files[0].text) : null;
    if (saved) {
      opened = null;
      forgetPlan();
      return {answer: saved, comparison: null};
    }
    const options = {grade: $("askGrade").value || null, old: $("askOld").value || null, new: $("askNew").value || null};
    try {
      const result = evaluate(files, options);
      opened = files;
      choices = options;
      forgetPlan();
      return result;
    } catch (error) {
      if (error instanceof ArciCompare.Refusal) {
        if (error.ask === "grade" && !options.grade && error.message.startsWith("one side has") && !share(files, options))
          throw new Error("These two files cannot be compared: one has only pass or fail, the other has only scores. Save both with the same kind of grade.");
        ask(error);
        throw Object.assign(new Error(refused(error)), {choice: !!error.ask});
      }
      throw error;
    }
  }

  // --- the panel

  function chart(answer) {
    const rows = [[answer.main, answer.missing.length ? "Range, missing grades left open" : "Range"]];
    if (answer.sentences.second) rows.push([answer.undelivered_as_fail, "Range, crashed or absent counts as fail"]);
    const drawn = rows.filter(([part]) => part.range);
    $("opChart").hidden = !drawn.length;
    if (!drawn.length) return;
    const most = Math.max(...drawn.flatMap(([part]) => [...part.range, ...part.change].map(Math.abs)));
    const reach = [2, 5, 10, 20, 30, 40, 60, 80, 100].find(size => size >= most) ?? 100;
    const place = value => 50 + 50 * value / reach;
    const scale = make("div", null, "opScale");
    scale.setAttribute("aria-hidden", "true");
    scale.append(make("span", "New is behind"), make("span", "No change"), make("span", "New is ahead"));
    $("opChart").replaceChildren(scale, ...drawn.map(([part, name]) => {
      const row = make("div", null, "opRow " + part.answer.replace(" ", "-")), track = make("div", null, "opTrack");
      const [low, high] = part.range.map(place), [from, to] = part.change.map(place);
      const line = make("i", null, "opLine"), span = make("i", null, "opSpan");
      line.style.left = low + "%";
      line.style.width = high - low + "%";
      span.style.left = (from + to) / 2 + "%";
      span.style.width = to - from + "%";
      const text = make("b", plain(ArciCompare.rangeText(part.range.map(value => value / 100), part.answer)));
      // Under its range, and moved only as far as it must be to stay inside.
      const half = text.textContent.length * .25 + "em";
      text.style.left = `clamp(${half}, ${(low + high) / 2}%, 100% - ${half})`;
      track.append(line, span, text);
      row.append(make("span", name), track);
      return row;
    }));
    const open = drawn.filter(([part]) => part.change[1] > part.change[0]).length;
    const key = make("p", (open ? "Thick line: where the average can be, depending on the missing grades. " : "") +
      (open < drawn.length ? "Dot: the average change. " : "") + "Thin line: the 95% range, which allows for luck. All in points.");
    key.setAttribute("aria-hidden", "true");
    $("opChart").append(key);
  }

  function missing(answer) {
    const groups = new Map();
    for (const {test, side, why, runs} of answer.missing) {
      const name = why === "different check" ? "Different input or check" : causes[why] + " in the " + side + " version";
      if (!groups.has(name)) groups.set(name, new Map());
      const tests = groups.get(name);
      tests.set(test, Math.max(runs, tests.get(test) || 0));
    }
    $("opMissing").hidden = !groups.size;
    $("opMissing").open = false;
    const [summary, body] = $("opMissing").children;
    summary.textContent = "See the tasks with missing grades";
    body.replaceChildren(...[...groups].map(([name, tests]) => {
      const part = make("p"), names = [...tests];
      part.append(make("b", `${name}: `));
      names.slice(0, listed).forEach(([test, runs], i) => {
        part.append(i ? ", " : "", make("bdi", test), runs > 1 ? ` (${runs} runs)` : "");
      });
      if (names.length > listed) part.append(` and ${names.length - listed} more`);
      return part;
    }));
  }

  const fill = (id, lines) => {
    $(id).replaceChildren(...lines.map(line => make("li", line)));
    $(id).hidden = !lines.length;
  };
  function show(answer, local, tasks) {
    const panel = $("opinion"), {sentences, main} = answer ?? {sentences: null, main: null};
    panel.hidden = !answer;
    // Nothing of the previous file stays behind, not even hidden.
    for (const part of [$("opWord"), $("opFrom"), $("opText"), $("opSecond"), $("opGrade"), $("opSides"), $("opChart"), $("opLines").tBodies[0],
      $("opNotes"), $("opNext"), $("opLimits"), $("opMissing").lastElementChild, $("opError")]) part.replaceChildren();
    if (!answer) return;
    panel.dataset.answer = main.answer;
    const [word, rest] = split(opened ? field(sentences.answer) : sentences.answer);
    $("opWord").textContent = word;
    panel.classList.toggle("short", word.length < 18);
    // The two ends of the range stay on one line.
    $("opText").replaceChildren(...rest.split(/(Range .*?\(95%\)\.?)/).map((part, i) => i % 2 ? make("span", part) : part));
    $("opSecond").textContent = plain(sentences.second || "");
    $("opSecond").hidden = !sentences.second;
    $("opGrade").textContent = plain(sentences.headline);
    // Mixed up files turn the answer around. So the names stand beside it, with a button that exchanges them.
    names = [answer.old.name, answer.new.name];
    const sides = ["Old", "New"].map((label, i) => [label, names[i], opened?.length === 2 ? opened[i].label ?? opened[i].name : null])
      .filter(([, ...known]) => known.some(name => name !== null));
    for (const [label, ...known] of sides) {
      const line = make("span", label + ": ");
      known.filter(name => name !== null).forEach((name, i) => line.append(i ? " in " : "", make("bdi", name)));
      $("opSides").append(line);
    }
    if (sides.length && opened) {
      const exchange = make("button", "Swap old and new", "txt");
      exchange.type = "button";
      exchange.onclick = swap;
      $("opSides").append(exchange);
    }
    $("opSides").hidden = !sides.length;
    panel.querySelector(".opAsk").hidden = local;
    chart(answer);
    $("opKind").textContent = answer.grade === "pass" ? "Passed" : "Average score";
    $("opLines").tBodies[0].replaceChildren(...answer.lines.map(line => {
      const row = make("tr"), name = make("th", plain(line.label));
      name.scope = "row";
      row.append(name, ...line.shown.map(plain).map(text => {
        const cell = make("td"), parts = text.split("  ");
        // A long count may break after its slash.
        cell.append(...parts.map(part => {
          const [count, all] = part.split("/"), shown = make("span", count);
          if (all) shown.append("/", ...(part.length > 7 ? [make("wbr")] : []), all);
          return shown;
        }));
        return cell;
      }));
      return row;
    }));
    const imported = local && !opened;
    $("opFrom").textContent = imported ? "Imported answer, not checked. This page shows what the file says and did not compute it." : "";
    $("opFrom").hidden = !imported;
    const changed = new Set(answer.missing.filter(({why}) => why === "different check").map(({test}) => test)).size;
    const view = !local || imported || answer.grade !== "pass" ? [] :
      !answer.plan.runs ? ["The view of single tasks needs the planned number of runs."] :
      !tasks ? [reason] :
        changed ? [`${plural(changed, "changed task")} ${changed === 1 ? "is" : "are"} not in the view of single tasks below.`] : [];
    fill("opNotes", [...sentences.notes.map(plain), ...sentences.remarks.map(plain), ...view]);
    fill("opNext", sentences.next.map(opened ? field : plain));
    fill("opLimits", sentences.limits.map(plain));
    missing(answer);
    $("opPlan").hidden = !local || !opened;
    $("opPlan").open = local && main.reason === "planned runs unknown";
    // The example shows its tasks first. With real files the answer comes first.
    const map = panel.parentNode.querySelector(".comparison");
    if (local) map.before(panel); else map.after(panel);
    panel.parentNode.classList.toggle("answerOnly", !tasks);
  }

  function swap() {
    const files = opened.length === 2 ? [opened[1], opened[0]] : opened;
    const {grade, old = null, new: now = null} = choices, {plan = null, runs} = planned;
    const turned = {grade, ...(files.length === 2 ? {old: now, new: old} : {old: names[1], new: names[0]})};
    const exchanged = {plan, runs: runs ? [runs[1], runs[0]] : null};
    const result = evaluate(files, {...turned, ...exchanged});
    asked++;
    [opened, choices, planned] = [files, turned, exchanged];
    if (runs && runs[0] !== runs[1]) $("opRuns").value = exchanged.runs.join(",");
    activate(result.comparison, null, true, false, result.answer);
    $("opinion").focus({preventScroll: true}); // the answer, which a screen reader then says
  }
  async function again() {
    const turn = ++asked;
    $("opError").textContent = "";
    try {
      const typed = $("opRuns").value.trim(), runs = /^(\d{1,9})(?:\s*,\s*(\d{1,9}))?$/.exec(typed);
      if (typed && !(runs && Number(runs[1]) && Number(runs[2] ?? 1))) {
        throw new Error("Runs per task must be a whole number from 1, or two numbers for old,new.");
      }
      const file = $("opTests").files[0], files = opened;
      if (file && file.size > ArciData.limits.maxBytes) throw new Error("The list must be 8 MiB or smaller.");
      const plan = file ? {name: file.name, text: await decode(file)} : null;
      if (turn !== asked || files !== opened || !files) return;
      const given = {plan, runs: runs ? [Number(runs[1]), Number(runs[2] ?? runs[1])] : null};
      const result = evaluate(files, {...choices, ...given});
      planned = given;
      activate(result.comparison, null, true, false, result.answer);
      $("opPlan").open = true;
      $("opinion").focus({preventScroll: true});
      $("opinion").scrollIntoView();
    } catch (error) {
      if (turn === asked) $("opError").textContent = error instanceof ArciCompare.Refusal ? refused(error) : error.message;
    }
  }

  // The aggregate lines for exports. They hold counts only, never a name from a file.
  function summary(answer) {
    const {main, sentences} = answer, [word, rest] = split(sentences.answer);
    const range = main.range ? `Range ${plain(ArciCompare.rangeText(main.range.map(value => value / 100), main.answer))} points (95%)` : "No range yet";
    const scope = "Tasks must fail independently. Nothing may be chosen after seeing the results.";
    // The words of an imported file could be anything. Its export holds checked numbers and fixed text.
    if (!opened) return {title: plain(capital(main.answer)), score: "Imported answer, not checked by the page that exported it",
      counts: range, detail: plain(plural(answer.plan.tests, "test")), scope, notes: []};
    // The tests and runs that the answer is about, not whatever else the files hold.
    // The first line counts whole files. When a plan leaves tests out, only its rates hold for the rest too.
    const shared = answer.lines.find(({name}) => name === "shared"), whole = answer.plan.left_out || answer.plan.extra_runs?.some(Boolean);
    const line = shared ?? {shown: answer.lines[0].shown.map(text => whole ? text.split("  ").at(-1) : text)};
    const lost = answer.missing.reduce((all, {runs}) => all + runs, 0);
    return {
      title: word.split(",")[0],
      // Two rates over different tests would look like progress. Then only the range speaks.
      score: lost ? `${plural(lost, "grade")} missing.` + (main.range ? " Each was tried both ways." : "") :
        `Old ${line.shown[0]}   →   New ${line.shown[1]}`.replace(/(\S) {2}(?=\S)/g, "$1 · "),
      counts: range, detail: plain(sentences.headline), scope,
      notes: [rest, ...[sentences.second || "", ...sentences.remarks, "Next: " + sentences.next.join(" "), ...sentences.limits].map(plain)].filter(Boolean),
    };
  }

  function example(comparison) {
    opened = null;
    const text = side => comparison.tasks.flatMap(task => task[side].map((outcome, i) =>
      JSON.stringify({task_id: task.id, round: i + 1, outcome}))).join("\n");
    return ArciCompare.compare([{name: "old.jsonl", text: text("old")}, {name: "new.jsonl", text: text("new")}]);
  }
  function forgetPlan() {
    asked++;
    planned = {};
    $("opRuns").value = $("opTests").value = "";
    $("opTests").nextElementSibling.textContent = "Choose a list, one name per line";
  }
  function clear() {
    opened = null;
    choices = {};
    forgetPlan();
    forget();
  }
  function init(callback) {
    activate = callback;
    $("opAgain").onclick = again;
    $("opRuns").onkeydown = event => { if (event.key === "Enter") again(); };
    $("opTests").onchange = () => {
      $("opTests").nextElementSibling.textContent = $("opTests").files[0]?.name || "Choose a list, one name per line";
    };
    clear();
  }
  return {clear, decode, example, forget, init, open, show, summary};
})();
