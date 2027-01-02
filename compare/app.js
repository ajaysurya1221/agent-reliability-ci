// User-supplied strings go through text nodes. History only stores fixed public paths.
(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const set = (id, text) => { $(id).textContent = text; };
  const make = (tag, text, cls) => {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text != null) el.textContent = text;
    return el;
  };
  const btn = (text, cls, click) => {
    const el = make("button", text, cls);
    el.onclick = click;
    return el;
  };
  // At most 100,000 pairs, so one success always changes the display. Fewer runs need fewer digits.
  const percent = (fraction, runs) => +(fraction * 100).toFixed(runs <= 500 ? 1 : runs <= 5000 ? 2 : 3) + "%";
  const plural = (n, unit, many = unit + "s") => n.toLocaleString("en") + " " + (n === 1 ? unit : many);
  const frac = raw => {
    const [n, d] = raw.split("/");
    return Number(n) / Number(d);
  };
  const {group} = ArciInvestigation;
  const marks = {worse: "↓", better: "↑", same: "–", errors: "!"};
  const titles = {worse: "Lower", better: "Higher", same: "Unchanged", errors: "Incomplete"};
  // The words a visitor reads, and those that ARCI prints and writes into the file.
  const verdicts = {PASS: "Ship", BLOCK: "Stop", INCONCLUSIVE: "Can’t tell yet", ERROR: "Error"};
  const code = text => make("code", text);
  const note = t => t.errors ? plural(t.errors, "incomplete pair") :
    `${t.oldPass}/${comparison.roundCount} → ${t.newPass}/${comparison.roundCount}`;
  const pairLine = c => plural(c.pairs, "pair") + ": " + [plural(c.losses, "loss", "losses"), plural(c.wins, "gain"), plural(c.ties, "tie")].join(", ") +
    (c.errors ? `, ${c.errors.toLocaleString("en")} incomplete` : "");
  const coverage = c => {
    if (!c.errors) return c.pairs === 1 ? "The one pair is complete." : `All ${plural(c.pairs, "pair")} are complete.`;
    const gaps = [["old", c.oldMissing, c.oldErrors], ["new", c.newMissing, c.newErrors]].map(([side, missing, errored]) => {
      const kinds = [missing && plural(missing, "missing run"), errored && plural(errored, "errored run")].filter(Boolean);
      return `The ${side} version has ${kinds.join(" and ") || "every grade"}.`;
    });
    return `${gaps.join(" ")} ${(c.pairs - c.errors).toLocaleString("en")} of ${plural(c.pairs, "pair")} ${c.pairs - c.errors === 1 ? "is" : "are"} complete.`;
  };
  let comparison, record, opinion, local, names, counts, filter, page;
  let selection, recommendations, shown, expanded, suggestionPage, requirements;
  const choices = new WeakMap();
  const pageSize = 24;
  const trialSigns = {pass: "✓", fail: "×", error: "!", missing: "?"};
  function mark(outcome) {
    const kind = outcome || "missing";
    const icon = make("span", trialSigns[kind], "trial " + kind);
    icon.setAttribute("aria-hidden", "true");
    icon.title = kind;
    return icon;
  }

  function openTask(t) {
    set("taskName", t.id);
    const body = $("trialDetail");
    const message = t.errors ? coverage({...t, pairs: comparison.roundCount}) :
      names.map((name, i) => name + " " + percent((i ? t.newPass : t.oldPass) / comparison.roundCount, comparison.roundCount)).join(" → ");
    body.replaceChildren(make("p", message), make("p", pairLine({...t, pairs: comparison.roundCount})));
    const box = make("div");
    box.tabIndex = 0;
    const table = make("table");
    const row = table.createTHead().insertRow();
    for (const name of ["Round", ...names]) row.append(make("th", name));
    const rows = table.createTBody();
    for (let i = 0; i < comparison.roundCount; i++) {
      const item = rows.insertRow();
      item.append(make("th", i + 1));
      for (const outcome of [t.old[i], t.new[i]]) item.insertCell().append(mark(outcome), outcome || "missing");
    }
    box.append(table);
    body.append(box);
    if (!comparison.errors) {
      const toggle = make("label", null, "invChoice");
      toggle.append(checkbox(t), "Include in the fresh recheck");
      body.append(toggle);
    }
    $("inspectTask").showModal();
  }

  function checkbox(task) {
    const input = make("input", null, "invPick");
    input.type = "checkbox";
    input.checked = selection.has(task.id);
    input.autocomplete = "off";
    input.setAttribute("aria-label", "Recheck " + task.id);
    choices.set(input, task.id);
    input.onchange = () => {
      selection.set(task.id, input.checked);
      syncSelection();
    };
    return input;
  }

  function syncSelection() {
    for (const input of document.querySelectorAll(".invPick")) {
      input.checked = selection.has(choices.get(input));
    }
    const n = selection.size;
    set("invCount", plural(n, "task") + " selected");
    $("invPlan").disabled = $("invClear").disabled = !n;
    $("invSelect").hidden = !shown.length;
    $("invSelect").disabled = shown.every(item => selection.has(item.task.id));
    $("invReview").hidden = !n;
    set("invReview", "Plan a recheck for " + plural(n, "task"));
    ArciRecheck.update(comparison, selection.snapshot());
  }

  function suggestions() {
    // Show the urgent group together on first view, then allow all priorities.
    const urgent = recommendations.filter(item => item.priority <= 3).length;
    const limit = expanded ? pageSize : Math.min(urgent || 5, 5);
    const start = suggestionPage * limit;
    shown = recommendations.slice(start, start + limit);
    const total = recommendations.length;
    $("invTable").hidden = !total;
    $("invList").hidden = !expanded && total <= limit;
    $("invList").setAttribute("aria-expanded", String(expanded));
    set("invList", expanded ? "Show fewer" : "See all " + total + " suggestions");
    $("invPaging").hidden = !expanded || total <= limit;
    $("invPrev").disabled = start === 0;
    $("invNext").disabled = start + limit >= total;
    set("invPage", (start + 1) + "–" + (start + shown.length) + " of " + total);
    $("invRows").replaceChildren();
    for (const {task, reasons, drop, priority} of shown) {
      const row = $("invRows").insertRow();
      const th = make("th");
      th.scope = "row";
      const inspect = btn(null, "txt", () => openTask(task));
      inspect.append(make("bdi", task.id));
      inspect.setAttribute("aria-label", "Inspect attempts for " + task.id);
      th.append(inspect);
      row.append(th);
      for (const [label, n] of [["Old version", task.oldPass], ["New version", task.newPass]]) {
        const cell = row.insertCell();
        cell.append(make("span", label + " ", "mobileLabel"), task.errors ? "—" : n + "/" + comparison.roundCount);
      }
      const why = row.insertCell();
      why.className = "invWhy";
      why.append(make("strong", reasons[0], drop > 0 || priority === 2 ? "loss" : ""));
      for (const reason of reasons.slice(1)) why.append(", " + reason[0].toLowerCase() + reason.slice(1));
      const pick = row.insertCell();
      if (!comparison.errors) {
        const label = make("label", null, "invChoice");
        label.append(checkbox(task));
        pick.append(label);
      } else pick.textContent = "—";
    }
  }

  function investigate(required) {
    const c = comparison;
    const {zero, sensitive} = ArciInvestigation.counts(c);
    requirements = required;
    recommendations = ArciInvestigation.rank(c, required);
    suggestionPage = 0;
    expanded = false;
    suggestions();
    $("explore").firstChild.textContent = recommendations.length ? "See what to check next" : counts.changed ? "Explore " + plural(counts.changed, "changed task") : "Explore all tasks";
    const failed = recommendations.filter(item => item.priority === 2).length;
    const text = c.errors ? "Resolve incomplete pairs before planning a recheck. Inspect the missing or errored attempts first." :
      zero ? plural(zero, "task") + " passed at least once before and " + (zero === 1 ? "never passes" : "never pass") + " now." :
      failed ? plural(failed, "required task") + " failed with the new version." :
      !c.oldPass && !c.newPass ? "Neither version passed any task. Check the grader and the failed attempts before rerunning." :
      counts.worse ? plural(counts.worse, "task") + " scored lower. Start with the largest drops." :
      sensitive ? "Check the grading behind small differences." :
      "No observed declines or required failures. Check any task in the breakdown.";
    set("invLead", text + (failed ? " “Required” marks a task set to “Must succeed” on the Switch page." : ""));
    set("invNote", (sensitive ? sensitive + " of " + counts.changed + (sensitive === 1 ? " changes comes" : " changes come") + " down to one pass. One lucky run or one wrong grade could explain each. " : "") +
      "This list says where to look first. The answer is about the average.");
    $("invActions").hidden = $("invHint").hidden = !!c.errors;
  }

  function focusInvestigation() {
    $("investigation").focus({preventScroll:true});
    $("investigation").scrollIntoView();
  }
  $("invSelect").onclick = () => {
    for (const item of shown) selection.set(item.task.id, true);
    syncSelection();
  };
  $("invClear").onclick = () => { selection.clear(); syncSelection(); };
  $("invList").onclick = () => {
    expanded = !expanded;
    suggestionPage = 0;
    suggestions();
    syncSelection();
  };
  for (const [id, delta] of [["invPrev", -1], ["invNext", 1]]) {
    $(id).onclick = () => {
      suggestionPage += delta;
      suggestions();
      syncSelection();
      focusInvestigation();
    };
  }
  $("invReview").onclick = () => $("invPlan").click();
  $("invPlan").onclick = () => {
    if (!selection.size || comparison.errors) return;
    go("plan");
    ArciPlan.reveal("selected");
  };

  function resultCell(t, side, name) {
    const cell = make("span");
    cell.append(make("span", name, "mobileLabel"));
    const trials = make("span", null, "outcomes");
    if (comparison.roundCount <= 8) {
      for (const outcome of t[side]) trials.append(mark(outcome));
      cell.append(trials);
    }
    cell.append(t.errors ? t[side + "Pass"] + " passed" :
      percent(t[side + "Pass"] / comparison.roundCount, comparison.roundCount));
    return cell;
  }

  function renderRows() {
    const q = $("find").value.trim().toLowerCase();
    const matching = comparison.tasks.filter(t => {
      if (!t.id.toLowerCase().includes(q)) return false;
      if (filter === "changed") return !t.errors && t.oldPass !== t.newPass;
      return filter === "all" || group(t) === filter;
    });
    const start = page * pageSize;
    const end = Math.min(start + pageSize, matching.length);
    const head = make("div", null, "taskRow head");
    for (const value of ["Task", ...names, "Change"]) head.append(make("span", value));
    head.lastChild.className = "change";
    $("rows").replaceChildren(head);
    for (const t of matching.slice(start, end)) {
      const row = btn(null, "taskRow", () => openTask(t));
      const difference = +((t.newPass - t.oldPass) * 100 / comparison.roundCount).toFixed(2);
      const delta = t.errors ? "Incomplete" : difference === 0 && t.newPass !== t.oldPass ?
        (t.newPass > t.oldPass ? "+<0.01" : "−<0.01") + " pp" : (difference > 0 ? "+" : "") + String(difference).replace("-", "−") + " pp";
      const tag = make("span", null, "change");
      tag.append(make("span", delta, "tag " + group(t)));
      row.append(make("bdi", t.id, "id"), resultCell(t, "old", names[0]), resultCell(t, "new", names[1]), tag);
      // The visible text stays the name of the row. The extra detail comes after it.
      row.setAttribute("aria-description", note(t) + ". Opens all runs");
      $("rows").append(row);
    }
    if (!matching.length) {
      const elsewhere = filter === "all" ? 0 : comparison.tasks.filter(t => t.id.toLowerCase().includes(q)).length;
      const none = make("p", q && elsewhere ? "No match in this list. " : "No matching tasks.", "panel");
      if (q && elsewhere) none.append(btn(`Search all ${comparison.taskCount} tasks`, "txt", () => { choose("all"); $("find").focus(); }));
      $("rows").append(none);
    }
    set("pageCount", matching.length ? `${start + 1}–${end} of ${matching.length}` : "0 tasks");
    $("prev").disabled = !page;
    $("next").disabled = end >= matching.length;
    for (const button of $("filters").children) {
      button.setAttribute("aria-pressed", String(filter === button.dataset.filter));
    }
  }

  function choose(key, jump = false) {
    filter = key;
    page = 0;
    if (jump) $("find").value = "";
    renderRows();
    if (jump) {
      $("details").focus({preventScroll: true});
      $("details").scrollIntoView();
    }
  }
  $("prev").onclick = () => { page--; renderRows(); $("details").scrollIntoView(); };
  $("next").onclick = () => { page++; renderRows(); $("details").scrollIntoView(); };
  $("find").oninput = () => choose(filter);
  function renderMap(c) {
    $("map").replaceChildren();
    $("legend").replaceChildren();
    $("filters").replaceChildren();
    const hint = c.taskCount > 180 ? "The task breakdown below lists every task" : "Select a tile to see all runs of a task";
    const reset = () => set("mapHint", hint);
    reset();
    for (const t of ArciInvestigation.changedFirst(c.tasks).slice(0, 180)) {
      const key = group(t);
      const tile = btn(marks[key], "tile " + key, () => openTask(t));
      tile.style.setProperty("--delay", ($("map").childElementCount * 4) + "ms");
      tile.tabIndex = $("map").childElementCount ? -1 : 0;
      const value = `${t.id}: ${titles[key].toLowerCase()}, ${note(t)}`;
      tile.setAttribute("aria-label", value);
      tile.onmouseenter = () => set("mapHint", value);
      tile.onfocus = () => {
        $("map").querySelector('[tabindex="0"]').tabIndex = -1;
        tile.tabIndex = 0;
        set("mapHint", value);
      };
      tile.onmouseleave = tile.onblur = reset;
      $("map").append(tile);
    }
    // Large tiles for fingers leave little room, so the unchanged tasks wait behind a button there (style sheet).
    const same = $("map").querySelectorAll(".same").length, mixed = same > 0 && same < $("map").childElementCount;
    $("mapRest").hidden = !mixed;
    $("mapRest").onclick = () => foldMap(!$("map").classList.contains("folded"), same);
    foldMap(mixed, same);
    const labels = {all: "All", changed: "Changed", ...titles};
    for (const [key, title] of Object.entries(labels)) {
      const f = btn(title + " " + counts[key], "", () => choose(key));
      f.dataset.filter = key;
      $("filters").append(f);
      if (!marks[key] || (key === "errors" && !counts.errors)) continue;
      const legend = btn(null, key, () => choose(key, true));
      legend.append(make("i", marks[key]), make("b", counts[key].toLocaleString("en")), title.toLowerCase());
      $("legend").append(legend);
    }
    set("mapCaption", (c.taskCount > 180 ? "First 180 of " : "") + plural(c.taskCount, "task") +
      ", " + plural(c.roundCount, "round") + " each");
    set("mapDirection", names[1] + " compared with " + names[0]);
    $("explore").onclick = () => {
      const suggest = recommendations.length > 0;
      $("find").value = "";
      choose(counts.changed ? "changed" : "all", !suggest);
      if (suggest) focusInvestigation();
    };
    choose(counts.changed ? "changed" : "all");
  }
  function foldMap(folded, same) {
    $("map").classList.toggle("folded", folded);
    $("mapRest").setAttribute("aria-expanded", String(!folded));
    set("mapRest", (folded ? "Show the " : "Hide the ") + plural(same, "unchanged task"));
  }
  $("map").onkeydown = event => {
    const grid = $("map"), tiles = [...grid.children].filter(tile => tile.offsetParent);
    const cols = getComputedStyle(grid).gridTemplateColumns.split(" ").length;
    const i = tiles.indexOf(event.target);
    const steps = {ArrowUp: -cols, ArrowDown: cols, ArrowLeft: -1, ArrowRight: 1,
      Home: -i, End: tiles.length - 1 - i};
    if (!Object.hasOwn(steps, event.key)) return;
    event.preventDefault();
    tiles[i + steps[event.key]]?.focus();
  };

  const demoHeading = $("headline").cloneNode(true);
  function renderComparison(c) {
    counts = {worse: 0, better: 0, same: 0, errors: 0, all: c.taskCount};
    for (const t of c.tasks) counts[group(t)]++;
    counts.changed = counts.worse + counts.better;
    set("source", local ? "Local files, descriptive comparison" : "Synthetic example: a support agent");
    if (local) {
      const title = c.errors ? "Some grades are missing." : percent(c.oldRate, c.pairs) + " → " + percent(c.newRate, c.pairs);
      const message = counts.errors === c.taskCount ? "No task has every grade." : plural(counts.changed, "task score") + " changed.";
      $("headline").replaceChildren(title, make("br"), make("span", message));
    } else $("headline").replaceChildren(...demoHeading.cloneNode(true).childNodes);
    $("intro").hidden = local;
    $("coverage").hidden = !local;
    set("coverage", local ? coverage(c) + (c.errors ? " Only tasks with every grade count as higher, lower or unchanged." :
      "") : "");
    $("models").hidden = !!c.errors;
    for (const label of document.querySelectorAll("#models small")) label.hidden = local;
    set("baseName", names[0]);
    set("nextName", names[1]);
    set("relation", c.oldPass === c.newPass ? "=" : "→");
    $("baseScore").replaceChildren(c.oldPass + " ", make("em", "/ " + c.pairs));
    $("nextScore").replaceChildren(c.newPass + " ", make("em", "/ " + c.pairs));
    set("pairs", pairLine(c));
    $("alignment").hidden = local;
    renderMap(c);
  }

  function showRound(index) {
    const step = record.history[index];
    $("earlier").disabled = index === 0;
    $("later").disabled = index === record.history.length - 1;
    $("round").selectedIndex = index;
    const panel = $("readout");
    panel.replaceChildren(make("h3", `Round ${step.round}: ${verdicts[step.verdict].toLowerCase()}`), make("p", pairLine(step)));
    const scores = make("div", null, "evidence");
    for (const [key, label, score] of [["better", "ship", step.passWealth], ["worse", "stop", step.blockWealth]]) {
      const cell = make("div", "Evidence for " + label, key);
      const value = Number(score);
      const display = value >= .001 && value < 1e5 ? String(+value.toPrecision(6)) : score;
      cell.append(make("b", display));
      scores.append(cell);
    }
    const threshold = +(2 / frac(record.alpha)).toPrecision(8);
    panel.append(scores, make("p", "ARCI says ship or stop when a score reaches " + (Number.isInteger(threshold) ? "" : "about ") + threshold +
      ". Both scores count all runs up to this round. They come from the saved file."));
  }
  $("round").onchange = () => showRound($("round").selectedIndex);
  $("earlier").onclick = () => showRound($("round").selectedIndex - 1);
  $("later").onclick = () => showRound($("round").selectedIndex + 1);
  // A button that switches itself off hands the keyboard focus to its partner.
  for (const [id, next] of Object.entries({prev: "next", next: "prev", earlier: "later", later: "earlier", invSelect: "invClear", invClear: "invSelect"}))
    $(id).addEventListener("click", () => { if ($(id).disabled) $(next).focus({preventScroll: true}); });

  function renderRecord(r) {
    set("recordType", r.descriptive ? "Rule chosen after the runs, so no error guarantee" : "Imported answer, not checked");
    set("recordTitle", `${verdicts[r.verdict]} at round ${r.roundCount}`);
    // The example can’t tell on the first page and says ship here, for the same runs. That needs a reason.
    $("recordNote").replaceChildren((local ? "" : "Compare asks if the new version is better, and it can’t tell yet. This rule asks something easier: is it " +
      "worse by 10 points or more? Here the answer is no, so it says ship. ") + "ARCI wrote ", code(r.verdict), " into this file" +
      (r.verdict === "ERROR" ? ". " : r.verdict === "INCONCLUSIVE" ? ", which means can’t tell yet. " : `, which means ${verdicts[r.verdict].toLowerCase()}. `) +
      `It used ${r.pairs} of the ${r.suppliedRounds * r.taskCount} pairs of runs: ${plural(r.taskCount, "task")}, ` +
      `${plural(r.suppliedRounds, "round")} in the files, at most ${r.maxRounds} in the rule. ` +
      (r.roundCount < r.suppliedRounds ? "Later rounds do not count." : ""));
    $("round").replaceChildren();
    for (const step of r.history) $("round").append(new Option("Round " + step.round));
    showRound(r.history.length - 1);
    const paragraphs = local ? r.limitations : [
      "The score for ship rose from 8.61 to 162.201 and crossed 40 in round two. The score for stop stayed below 40. The last three rounds count in the comparison of all tasks, but not in this answer.",
      "The rule accepts an average loss of less than 10 percentage points. So ARCI can say ship although one task fails every time. Here, account-restore fell from 2/2 to 0/2 in these two rounds.",
      "ARCI needs at least eight rounds before it can warn about a single task. These files have five, so the 20 changed tasks only show where to look.",
      "The rule was written after the runs, so this example has no error guarantee. For a real release, fix the rule and the list of tasks first. Then run both versions again."
    ];
    $("explanation").replaceChildren(...paragraphs.map(line => make("p", line)));
    $("recordInfo").replaceChildren(
      make("p", `${r.schema}, exit ${r.exitCode}, margin ${r.margin}` + (r.descriptive ? "" : ", alpha " + r.alpha)),
      make("p", "Recorded SHA-256: " + r.seal),
      make("p", "A displayed digest does not authenticate a record. Verify it against trusted input files using the CLI."));
    $("recordInfo").parentNode.open = false;
  }

  const start = document.body.dataset.start;
  const site = start.startsWith("site");
  const paths = {overview:"/", switch:"/switch/", plan:"/plan/", replay:"/#replay"};
  const stories = ["experiment","quick","memo","written"];
  const hosted = site && /^https?:$/.test(location.protocol);

  function view(key, focus = true, push = false) {
    const asked = key;
    if (key === "replay" && !record) key = "overview";
    if (!comparison && (key === "overview" || key === "switch")) key = opinion ? "overview" : "replay";
    const story = site && stories.includes(key);
    const active = story ? "switch" : key === "replay" ? "overview" : key;
    if (key === "overview" && comparison) {
      const required = ArciSwitch.requiredTasks(comparison);
      if (required.size !== requirements.size || [...required].some(id => !requirements.has(id))) {
        investigate(required);
        syncSelection();
      }
    }
    if (site) $("landing").hidden = !story;
    for (const section of ["overview", "replay", "plan", "switch"]) $(section).hidden = section !== key;
    set("shareLabel", local ? "Export" : "Share demo");
    $("shareLabel").closest("button").hidden = story || key === "plan";
    $("overview").classList.toggle("answerOnly", !comparison);
    $("shareLabel").closest("button").disabled = false;
    if (key === "switch") ArciSwitch.enableBrief();
    for (const tab of document.querySelectorAll("nav button")) {
      if (tab.dataset.view === active) tab.setAttribute("aria-current", "page");
      else tab.removeAttribute("aria-current");
    }
    if (site) {
      const title = {overview:"Compare agent runs", replay:"Decision replay", switch:"Estimate switching costs",
        plan:"Plan a fresh test", experiment:"FAQ and billing example", quick:"Quick estimate",
        memo:"Sample report", written:"Free written review"};
      document.title = "ARCI · " + title[key];
      const path = story ? "/#" + key : paths[key];
      const target = hosted ? path : "#" + key;
      if (push && target !== (hosted ? location.pathname + location.search + location.hash : location.hash)) {
        history.pushState(null, "", target);
      } else if (!push && hosted && key !== asked) {
        history.replaceState(null, "", target);
      }
    }
    if (focus) {
      const anchor = story && key !== "experiment" ? $(key) : $("main");
      anchor.tabIndex = -1;
      anchor.focus({preventScroll:true});
      if (anchor === $("main")) window.scrollTo(0, 0);
      else anchor.scrollIntoView({block:"start"});
    }
  }
  function activate(c, r, privateMode, focus = true, answer = null) {
    comparison = c;
    opinion = answer;
    record = r;
    local = privateMode;
    selection = ArciInvestigation.selection(c, !local);
    requirements = new Set();
    recommendations = shown = [];
    $("invRows").replaceChildren();
    if (!c) {
      counts = null;
      for (const id of ["invLead", "invNote", "invCount", "invReview", "invList", "invPage",
        "headline", "coverage", "baseScore", "nextScore", "pairs", "filters", "pageCount", "mapCaption"]) {
        $(id).replaceChildren();
      }
      $("explore").firstChild.textContent = "Explore tasks";
    }
    $("contrast").hidden = local;
    $("contrast").open = false;
    names = local ? ["Old version", "New version"] : ["Support A", "Support B"];
    $("local").hidden = !local;
    for (const link of document.querySelectorAll(".reviewLink")) link.hidden = local;
    if (site) {
      $("reprice").hidden = local;
      $("worksheet").hidden = !c;
    }
    set("shareLabel", local ? "Export" : "Share demo");
    for (const button of document.querySelectorAll("[data-view]")) {
      button.hidden = (button.dataset.view === "switch" && !c && !button.closest("nav")) ||
        (button.dataset.view === "replay" && !r);
      if (button.dataset.view === "switch") {
        button.disabled = !c;
        button.title = c ? "" : "Needs pass or fail results with the same runs on both sides, for at most 10,000 tasks";
      }
    }
    $("find").value = "";
    for (const id of ["taskName", "trialDetail", "map", "mapHint", "rows", "legend", "recordInfo",
      "readout", "printout", "recordNote", "recordTitle", "explanation", "round"]) $(id).replaceChildren();
    if (c) renderComparison(c);
    if (r) renderRecord(r);
    ArciOpinion.show(answer, local, c);
    ArciPlan.setTasks(c || r ? (c || r).taskCount : answer.plan.tests, local, !!c?.errors);
    const stayInSwitch = local && c && !$("switch").hidden;
    ArciSwitch.reset(c, local);
    ArciRecheck.update(null, new Set());
    $("plan-selected-button").disabled = !c;
    if (c) {
      investigate(ArciSwitch.requiredTasks(c));
      syncSelection();
    }
    ArciShare.prepare({comparison: c, record: r, local, counts: c ? counts : null, answer});
    view(stayInSwitch ? "switch" : c || answer ? "overview" : "replay", focus, focus);
  }

  let single = false, ticket = 0;
  const inputs = [...document.querySelectorAll("#importer input")];
  // A box with a file looks different from an empty one, and so does the one whose file cannot be read.
  function box(input, wrong = false) {
    input.parentNode.classList.toggle("filled", !!input.files[0]);
    input.parentNode.classList.toggle("wrong", wrong);
    if (wrong) input.setAttribute("aria-invalid", "true");
    else input.removeAttribute("aria-invalid");
  }
  function clearFiles() {
    ticket++;
    $("openFile").disabled = false;
    set("importError", "");
    for (const input of inputs) {
      input.value = "";
      input.nextElementSibling.textContent = "Drop or select " + (input.id === "recordFile" ? "JSON" : "a file");
      box(input);
    }
    ArciOpinion.forget();
  }
  function mode(one) {
    single = one;
    clearFiles();
    $("inputs").hidden = $("help").hidden = one;
    $("single").hidden = !one;
    $("two").setAttribute("aria-pressed", String(!one));
    $("one").setAttribute("aria-pressed", String(one));
    set("openFile", one ? "Inspect decision" : "Compare locally");
  }
  $("two").onclick = () => { if (single) mode(false); };
  $("one").onclick = () => { if (!single) mode(true); };
  // The event comes a moment after closing. By then the dialog can be open again with new files.
  $("importer").onclose = () => { if (!$("importer").open) clearFiles(); };
  for (const input of inputs) {
    input.onchange = () => {
      ticket++;
      $("openFile").disabled = false;
      input.nextElementSibling.textContent = input.files[0]?.name || "Select a file";
      ArciOpinion.forget();
      set("importError", "");
      for (const each of inputs) box(each);
    };
  }
  // Prevent the browser navigating to a dropped file outside a file input.
  for (const type of ["dragover", "drop"]) document.addEventListener(type, event => {
    if (!inputs.includes(event.target)) event.preventDefault();
  });
  async function read(id) {
    const file = $(id).files[0];
    if (!file) throw new Error(single ? "Select a decision JSON file." : "Select your result files.");
    const {maxBytes} = (single ? ArciData : ArciCompare).limits;
    if (file.size > maxBytes) throw new Error(`Each file must be ${maxBytes / 1048576} MiB or smaller.`);
    return ArciOpinion.decode(file);
  }
  // A file for the other half of the dialog.
  function misplaced(files) {
    const docs = files.map(file => { try { return JSON.parse(file.text); } catch { return null; } });
    if (!single) {
      const at = docs.findIndex(doc => doc?.rule && doc.round_digests);
      return at < 0 ? "" : (docs.length < 2 ? "This" : at ? "The new version" : "The old version") + " is a decision. Choose Decision JSON above and open it there.";
    }
    if (!docs.length || docs[0]?.rule || docs[0]?.round_digests) return "";
    return docs[0]?.lines && docs[0].plan ? "This is a comparison. Choose Results above and open it there."
      : "This does not look like a decision. For test results, choose Results above.";
  }
  $("openFile").onclick = async () => {
    const pending = ++ticket;
    let files = [];
    $("openFile").disabled = true;
    try {
      const chosen = single ? ["recordFile"] : ["oldFile", "newFile"].filter(id => $(id).files[0]);
      files = await Promise.all((chosen.length ? chosen : ["oldFile"]).map(async id =>
        ({text: await read(id), name: $(id).files[0].name})));
      if (ticket !== pending || !$("importer").open) return;
      if (single) {
        const decision = ArciData.inspect(files[0].text);
        ArciOpinion.clear();
        activate(null, decision, true);
      } else {
        const opened = ArciOpinion.open(files);
        activate(opened.comparison, null, true, true, opened.answer);
      }
      $("importer").close();
      $(single ? "recordTitle" : "opinion").focus({preventScroll: true}); // the answer, which a screen reader then says
    } catch (error) {
      const xml = ["oldFile", "newFile"].some(id => /\.xml$/i.test($(id).files[0]?.name || ""));
      if (ticket === pending) set("importError", xml
        ? "This is an XML report. Open “Using Promptfoo, Inspect AI, Harbor or pytest?” below and choose pytest. It shows the commands to run first."
        : misplaced(files) || error.message);
      $("importError").classList.toggle("choice", !!error.choice);
      if (ticket === pending) inputs.forEach((input, i) => box(input, single ? !!input.files[0] : $("importError").textContent.startsWith(["Old version:", "New version:"][i])));
    } finally {
      if (ticket === pending) {
        $("openFile").disabled = false;
        if ($("importer").open && !$("importer").contains(document.activeElement)) $("openFile").focus();
      }
    }
  };
  ArciOnboarding.init();
  // The same tasks again: keep the selection and what was typed in Switch and Plan.
  ArciOpinion.init((c, r, privateMode, focus, answer) => {
    const same = c ? JSON.stringify(c) === JSON.stringify(comparison) : !comparison && opinion?.plan.tests === answer.plan.tests;
    if (!same) return activate(c, r, privateMode, focus, answer);
    opinion = answer;
    ArciOpinion.show(answer, local, c);
    ArciShare.prepare({comparison, record, local, counts, answer});
  });
  function demo(focus = true) {
    clearFiles();
    ArciOpinion.clear();
    if (site) SwitchSite.reset();
    activate(Demo.comparison, ArciData.inspect(JSON.stringify(Demo.decision)), false, focus,
      ArciOpinion.example(Demo.comparison));
  }
  const go = key => view(key, true, true);
  $("home").onclick = () => go("overview");
  $("sw-inspect").addEventListener("inspect-task", event => openTask(event.detail));
  $("planWorkflow").onclick = () => {
    go("plan");
    ArciPlan.reveal("workflow");
  };
  for (const b of document.querySelectorAll("[data-view]")) b.onclick = () => {
    go(b.dataset.view);
  };
  for (const b of document.querySelectorAll("[data-story]")) b.onclick = () => go(b.dataset.story);
  function review() {
    if ($("brief").open) $("brief").close();
    $("enquiry").open = true;
    if (!$("review").open) $("review").showModal();
    $("review").scrollTop = 0;
  }
  for (const b of document.querySelectorAll("[data-action]")) b.onclick = () => {
    switch (b.dataset.action) {
      case "demo": demo(); break;
      case "share": $("switch").hidden ? $("exporter").showModal() : ArciSwitch.preview(); break;
      case "review": review(); break;
      case "import": mode(false); $("importer").showModal(); break;
      case "close": b.closest("dialog").close(); break;
    }
  };
  window.addEventListener("pagehide", () => {
    clearFiles();
    for (const dialog of document.querySelectorAll("dialog[open]")) dialog.close();
    demo(false);
  });
  ArciPlan.init();
  ArciRecheck.init({back() {
    go("overview");
    focusInvestigation();
  }});
  if (site) {
    SwitchSite.init({
      enter(input) {
        go("switch");
        if (input === "terminal") ArciSwitch.openTerminal();
        else if (input === "import") { mode(false); $("importer").showModal(); }
        else ArciSwitch.start(input);
      },
    });
  }
  demo(false);
  // Links inside the page only move the focus. With #main in the address, Back and reload would lose the view.
  for (const link of document.querySelectorAll('a[href="#main"], a[href="#top"]')) link.onclick = event => {
    event.preventDefault();
    $("main").focus({preventScroll: true});
    if (link.hash === "#top") window.scrollTo(0, 0); else $("main").scrollIntoView();
  };
  function shortcut() {
    const fragment = location.hash.slice(1);
    for (const dialog of document.querySelectorAll("dialog[open]")) dialog.close();
    if (fragment === "review") return review();
    if (site && stories.includes(fragment)) return view(fragment);
    if (site && fragment === "landing") return view("experiment");
    if (fragment === "switch-example") return view("switch");
    if (Object.hasOwn(paths,fragment)) return view(fragment);
    const path = hosted ? location.pathname : "";
    const initial = Object.keys(paths).find(key => paths[key] === path);
    view(initial || (start === "site-plan" ? "plan" : start.endsWith("switch") ? "switch" : "overview"), false);
  }
  shortcut();
  window.addEventListener("popstate", shortcut);
  window.addEventListener("pageshow", event => { if (event.persisted) shortcut(); });
  if (!site) window.addEventListener("hashchange", shortcut);
})();
