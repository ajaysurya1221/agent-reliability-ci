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
  const capital = text => text[0].toUpperCase() + text.slice(1);
  const causes = {crashed: "Crashed", absent: "No result", "no grade": "No grade"};
  const listed = 200;
  let opened = null, choices = {}, activate;

  // The first sentence is the answer. The rest explains it.
  function split(answer) {
    const text = answer.replace(/^Answer: /, ""), at = text.indexOf(". ");
    return at < 0 ? [capital(text), ""] : [capital(text.slice(0, at)), text.slice(at + 2)];
  }

  function evaluate(files, options) {
    const table = ArciCompare.prepare(files, options), rows = ArciCompare.rows(table);
    let comparison = null;
    if (rows) {
      // The view of single tasks needs the same rounds on both sides. The answer does not.
      try { comparison = ArciData.compare(...rows); } catch { comparison = null; }
    }
    return {answer: ArciCompare.describe(table), comparison};
  }

  // --- the import dialog: ask what the command would ask

  function ask(refusal) {
    const grade = refusal.ask === "grade", sides = refusal.ask === "sides";
    $("ask").hidden = !grade && !sides;
    $("askGrade").closest("label").hidden = !grade;
    for (const [id, side] of [["askOld", "OLD"], ["askNew", "NEW"]]) {
      const here = sides && (!refusal.side || refusal.side === side);
      if (here) $(id).replaceChildren(new Option("Choose", ""), ...refusal.options.map(name => new Option(name, name)));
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
  function open(files) {
    const saved = files.length === 1 ? ArciCompare.load(files[0].text) : null;
    if (saved) {
      opened = null;
      return {answer: saved, comparison: null};
    }
    const options = {grade: $("askGrade").value || null, old: $("askOld").value || null, new: $("askNew").value || null};
    try {
      const result = evaluate(files, options);
      opened = files;
      choices = options;
      return result;
    } catch (error) {
      if (error instanceof ArciCompare.Refusal) {
        ask(error);
        throw new Error(capital(error.message) + ".");
      }
      throw error;
    }
  }

  // --- the panel

  function chart(answer) {
    const rows = [[answer.main, answer.missing.length ? "Range, missing grades left open" : "Range"]];
    if (answer.undelivered_as_fail) rows.push([answer.undelivered_as_fail, "Range, crashed or absent counts as fail"]);
    const drawn = rows.filter(([part]) => part.range);
    $("opChart").hidden = !drawn.length;
    if (!drawn.length) return;
    const most = Math.max(...drawn.flatMap(([part]) => [...part.range, ...part.change].map(Math.abs)));
    const reach = [2, 5, 10, 20, 30, 40, 60, 80, 100].find(size => size >= most) ?? 100;
    const place = value => 50 + 50 * value / reach;
    const scale = make("div", null, "opScale");
    scale.append(make("span", "NEW behind"), make("span", "No change"), make("span", "NEW ahead"));
    $("opChart").replaceChildren(scale, ...drawn.map(([part, name]) => {
      const row = make("div", null, "opRow " + part.answer.replace(" ", "-")), track = make("div", null, "opTrack");
      const [low, high] = part.range.map(place), [from, to] = part.change.map(place);
      const line = make("i", null, "opLine"), span = make("i", null, "opSpan");
      line.style.left = low + "%";
      line.style.width = high - low + "%";
      span.style.left = (from + to) / 2 + "%";
      span.style.width = to - from + "%";
      const text = make("b", ArciCompare.rangeText(part.range.map(value => value / 100), part.answer));
      text.style.left = Math.min(82, Math.max(18, (low + high) / 2)) + "%";
      track.append(line, span, text);
      row.append(make("span", name), track);
      return row;
    }));
    const open = drawn.some(([part]) => part.change[1] > part.change[0]);
    $("opChart").append(make("p", (open ? "Thick: the average, depending on the missing grades." : "Dot: the average change.") +
      " Thin: with luck included, 95%. In points."));
  }

  function missing(answer) {
    const groups = new Map();
    for (const {test, side, why, runs} of answer.missing) {
      const name = why === "different check" ? "Graded by different checks" : causes[why] + " in " + side.toUpperCase();
      if (!groups.has(name)) groups.set(name, new Map());
      const tests = groups.get(name);
      tests.set(test, Math.max(runs, tests.get(test) || 0));
    }
    $("opMissing").hidden = !groups.size;
    $("opMissing").open = false;
    const [summary, body] = $("opMissing").children;
    summary.textContent = "See the tests with missing grades";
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
  function show(answer, local) {
    const panel = $("opinion"), {sentences, main} = answer ?? {sentences: null, main: null};
    panel.hidden = !answer;
    // Nothing of the previous file stays behind, not even hidden.
    for (const part of [$("opWord"), $("opText"), $("opSecond"), $("opGrade"), $("opChart"), $("opLines").tBodies[0],
      $("opNotes"), $("opNext"), $("opLimits"), $("opMissing").lastElementChild, $("opError")]) part.replaceChildren();
    if (!answer) return;
    panel.dataset.answer = main.answer;
    const [word, rest] = split(sentences.answer);
    $("opWord").textContent = word;
    panel.classList.toggle("short", word.length < 18);
    $("opText").textContent = rest;
    $("opSecond").textContent = sentences.second || "";
    $("opSecond").hidden = !sentences.second;
    $("opGrade").textContent = sentences.headline;
    panel.querySelector(".opAsk").hidden = local;
    chart(answer);
    $("opKind").textContent = answer.grade === "pass" ? "Passed" : "Average score";
    $("opLines").tBodies[0].replaceChildren(...answer.lines.map(line => {
      const row = make("tr"), name = make("th", line.label);
      name.scope = "row";
      row.append(name, ...line.shown.map(text => {
        const cell = make("td"), parts = text.split("  ");
        cell.append(...parts.map(part => make("span", part)));
        return cell;
      }));
      return row;
    }));
    const saved = local && !opened ? [`Read from a file that ARCI ${answer.arci_version} wrote. This page did not compute it again.`] : [];
    fill("opNotes", [...saved, ...sentences.notes, ...sentences.remarks]);
    fill("opNext", sentences.next);
    fill("opLimits", sentences.limits);
    missing(answer);
    $("opPlan").hidden = !local || !opened;
    $("opPlan").open = local && main.reason === "planned runs unknown";
    // The example shows its tasks first. With real files the answer comes first.
    const tasks = panel.parentNode.querySelector(".comparison");
    if (local) tasks.before(panel); else tasks.after(panel);
    panel.parentNode.classList.toggle("answerOnly", false);
  }

  async function again() {
    $("opError").textContent = "";
    try {
      const typed = $("opRuns").value.trim(), runs = /^(\d{1,9})(?:\s*,\s*(\d{1,9}))?$/.exec(typed);
      if (typed && !(runs && Number(runs[1]) && Number(runs[2] ?? 1))) {
        throw new Error("Runs per test must be a whole number from 1, or two numbers for OLD,NEW.");
      }
      const file = $("opTests").files[0], files = opened;
      if (file && file.size > ArciData.limits.maxBytes) throw new Error("The list must be 8 MiB or smaller.");
      const plan = file ? {name: file.name, text: await file.text()} : null;
      if (files !== opened || !files) return;
      const options = {...choices, plan, runs: runs ? [Number(runs[1]), Number(runs[2] ?? runs[1])] : null};
      const result = evaluate(files, options);
      activate(result.comparison, null, true, false, result.answer);
      $("opPlan").open = true;
      $("opinion").focus({preventScroll: true});
      $("opinion").scrollIntoView();
    } catch (error) {
      $("opError").textContent = error instanceof ArciCompare.Refusal ? capital(error.message) + "." : error.message;
    }
  }

  // The aggregate lines for exports. They hold counts only, never a name from a file.
  function summary(answer) {
    const [word, rest] = split(answer.sentences.answer), [line] = answer.lines;
    return {
      title: word, score: `OLD ${line.shown[0]}   →   NEW ${line.shown[1]}`.replace(/(\S) {2}(?=\S)/g, "$1 · "),
      counts: answer.main.range ? `Range ${ArciCompare.rangeText(answer.main.range.map(value => value / 100), answer.main.answer)} points (95%)` :
        "No range yet",
      detail: answer.sentences.headline, scope: "Tests must fail independently. Nothing may be chosen after seeing the results.",
      notes: [rest, answer.sentences.second, "Next: " + answer.sentences.next.join(" "), ...answer.sentences.limits].filter(Boolean),
    };
  }

  function example(comparison) {
    opened = null;
    const text = side => comparison.tasks.flatMap(task => task[side].map((outcome, i) =>
      JSON.stringify({task_id: task.id, round: i + 1, outcome}))).join("\n");
    return ArciCompare.compare([{name: "old.jsonl", text: text("old")}, {name: "new.jsonl", text: text("new")}]);
  }
  function clear() {
    opened = null;
    choices = {};
    $("opRuns").value = $("opTests").value = "";
    $("opTests").nextElementSibling.textContent = "Choose a list, one name per line";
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
  return {clear, example, forget, init, open, show, summary};
})();
