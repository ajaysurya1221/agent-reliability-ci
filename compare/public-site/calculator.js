// The page of the calculator. calculator-words.js says what each part shows. This file reads the form and the address.
const root = document.documentElement, quiet = matchMedia("(prefers-reduced-motion: reduce)");
let rejected = [], timers = {}, costTimer, shownSearch = null;

function say(text) {
  $("announce").textContent = "";
  if (text) requestAnimationFrame(() => { $("announce").textContent = text; });
}
function render(announce) {
  const plan = readPlan(), cost = costValue();
  for (const [id, html] of Object.entries(parts(plan, cost, money))) $(id).innerHTML = html;
  $("printed").hidden = !printed(plan);
  const costSaid = costLine(plan, cost);
  resetCopy();
  if (!announce) return;
  clearTimeout(costTimer);
  say(spoken(plan) + (cost !== null && costSaid ? " " + costSaid : ""));
}

// Optional cost per task run: never read from or written to the address.
// The currency sign typed before or after the number is kept for the output.
let unit = ["", ""];
const money = {
  get known() { return Boolean(unit[0] || unit[1]); },
  show:n => unit[0] + n.toLocaleString("en-US", {minimumFractionDigits:2, maximumFractionDigits:2}) + unit[1]
};
function costValue() {
  const input = $("cost"), value = input.value.trim();
  const before = /^[$€£¥₹]/.exec(value), after = /[$€£¥₹]$/.exec(value);
  unit = before ? [before[0], ""] : after ? ["", " " + after[0]] : ["", ""];
  const typed = value.replace(/^[$€£¥₹]\s*|\s*[$€£¥₹]$/g, ""), raw = typed.replace(",", ".");
  // 1,000 or 1,500 could be a thousands separator: refuse it rather than read 1 or 1.5.
  const bad = raw !== "" && (/^[1-9]\d{0,2}(,\d{3})+$/.test(typed) || !/^(\d+(\.\d*)?|\.\d+)$/.test(raw));
  if (bad) input.setAttribute("aria-invalid", "true");
  else input.removeAttribute("aria-invalid");
  return bad || raw === "" ? null : Number(raw);
}
function costLine(plan, cost) {
  const bad = $("cost").getAttribute("aria-invalid") === "true";
  $("costLive").textContent = bad ? "Enter a number like 0.02. Use a dot or a comma for decimals and no thousands separators." : cost === null ? "" : bill(plan, cost, money);
  return $("costLive").textContent;
}
function renderCost() {
  const plan = readPlan(), cost = costValue();
  $("costOut").hidden = cost === null;
  $("costOut").textContent = cost === null ? "" : bill(plan, cost, money);
  clearTimeout(costTimer);
  costTimer = setTimeout(() => say(costLine(readPlan(), costValue())), 500);
}

// The address holds the plan, and a link that asks for something else gets a note.
function readAddress() {
  const query = new URLSearchParams(location.search), plan = {};
  rejected = [];
  for (const [key, options] of Object.entries(allowed)) {
    const raw = query.get(key);
    let clean = raw === null ? null : raw.trim();
    if (clean !== null) {
      if (key === "differ" || key === "target") clean = clean.replace(/%$/, "");
      if (key === "loss") clean = clean.replace(/\s*pt$/i, "");
      if (key === "loss" && /^0+\s*%$/.test(clean)) clean = "0";
      clean = clean.replace(/^0+(?=\d)/, "");
    }
    const value = options.find(option => String(option) === clean);
    plan[key] = value ?? defaults[key];
    if (raw !== null && value === undefined) rejected.push([key, raw]);
  }
  return {plan, table:query.get("view") === "table"};
}
function addressURL() {
  const url = new URL(planURL(readPlan()));
  let id = "";
  try { id = decodeURIComponent(location.hash.slice(1)); } catch { /* not an id of this page */ }
  if (id && document.getElementById(id)) url.hash = location.hash;
  return url.href;
}
function syncAddress() {
  const next = addressURL();
  if (next !== location.href) { try { history.replaceState(history.state, "", next); } catch { /* a browser may refuse to rewrite a file: URL */ } }
  shownSearch = location.search;
}
const NOTES = {
  tasks:["a number of tasks", "This page knows only 50, 96, 200 or 500 tasks, so it shows 96. For another size, change --tasks in the command."],
  differ:["a disagreement", "This page knows only 5, 10 or 20%, so it shows 10%. For another share, change --differ in the command."],
  loss:["a drop", "This page knows only 0, 3, 5 or 10 points, so it shows 5 points."],
  target:["a share", "This page knows only 80, 90 or 95%, so it shows 80%."]
};
function showLinkNote() {
  $("linkNote").textContent = rejected.map(([key, raw]) => {
    const asked = /^[0-9A-Za-z.%-]{1,8}$/.test(raw) ? key + "=" + raw : NOTES[key][0] + " that this page does not know";
    return "The link asked for " + asked + ". " + (key === "loss" && /%$/.test(raw.trim()) ? "Drops are in points here: 0, 3, 5 or 10. So the page shows 5 points." : NOTES[key][1]);
  }).join("\n");
  $("linkNote").hidden = !rejected.length;
}
function view(table) {
  $("chartMode").setAttribute("aria-pressed", String(!table));
  $("tableMode").setAttribute("aria-pressed", String(table));
  $("dataTable").hidden = !table;
  $("chart").hidden = table;
}
function restore() {
  const {plan, table} = readAddress();
  for (const [key, value] of Object.entries(plan)) form.elements.namedItem(key).value = String(value);
  view(table);
  render(false);
  showLinkNote();
  syncAddress();
}
function changed(announce) {
  rejected = [];
  showLinkNote();
  render(announce);
  syncAddress();
}
function apply(spec) {
  const [key, value] = spec.split(":");
  if (!(key in defaults)) return;
  form.elements.namedItem(key).value = value;
  changed(true);
  $("result").focus();
}

// Copying, with a window for copying by hand when the browser refuses
const COPY = {
  share:["Copy plan link", "Link copied", "Link copied to the clipboard.", () => planURL(readPlan(), true)],
  cmd:["Copy command", "Copied", "Command copied to the clipboard.", () => $("cmd").textContent],
  install:["Copy install command", "Copied", "Install command copied to the clipboard.", () => $("installCmd").textContent],
  next:["Copy command", "Copied", "Command copied to the clipboard.", () => $("nextCmd").textContent]
};
function resetCopy() {
  for (const button of document.querySelectorAll("[data-copy]")) {
    clearTimeout(timers[button.dataset.copy]);
    button.textContent = button.dataset.copy === "share" ? "Share plan" : "Copy";
  }
  $("feedback").textContent = "";
}
async function transfer(button) {
  const kind = button.dataset.copy, [title, done, said, text] = COPY[kind], content = text();
  resetCopy();
  try {
    await navigator.clipboard.writeText(content);
    button.textContent = done;
    $("feedback").textContent = said;
    timers[kind] = setTimeout(resetCopy, 2100);
  } catch {
    const area = $("manual").querySelector("textarea");
    $("manualTitle").textContent = title;
    area.value = content;
    $("manual").showModal();
    area.focus();
    area.select();
  }
}

function jump(to) {
  const result = to === "result";
  $(result ? "display" : "scenario").scrollIntoView({behavior:quiet.matches ? "auto" : "smooth", block:"start"});
  (result ? $("result") : form.querySelector("input:checked")).focus({preventScroll:true});
}
// What the reader touched stays where it is when something above it grows or shrinks.
function keepInView(e, act) {
  const before = e.getBoundingClientRect().top;
  act();
  const shift = e.getBoundingClientRect().top - before;
  if (Math.abs(shift) > 1) scrollBy({top:shift, behavior:"instant"});
}
const closeRows = except => { for (const row of document.querySelectorAll("#plot details[open]")) if (row !== except) row.open = false; };

function boot() {
  $("inputs").disabled = false;
  if ("IntersectionObserver" in window) {
    // The bar at the bottom of a phone shows the answer until the first number of the answer's own panel is in view.
    // It never covers the first choices.
    let answered = true;
    // The end of the first choices is a mark of its own, because the group may be taller than the screen.
    const end = form.querySelector(".ask").appendChild(document.createElement("i"));
    const bar = () => $("echo").classList.toggle("away", end.getBoundingClientRect().bottom <= innerHeight - 90 && !answered);
    for (const part of [form, end]) new IntersectionObserver(bar, {rootMargin:"0px 0px -90px"}).observe(part);
    new IntersectionObserver(([{isIntersecting}]) => { answered = isIntersecting; bar(); }, {rootMargin:"0px 0px -130px"}).observe($("display"));
  }
  restore();
  form.addEventListener("change", e => {
    if (e.target.name in defaults) keepInView(e.target.closest(".ask"), () => changed(true));
  });
  form.addEventListener("submit", e => e.preventDefault());
  $("cost").addEventListener("input", renderCost);
  $("restorePlan").addEventListener("click", () => {
    keepInView($("restorePlan"), () => {
      form.reset();
      view(false);
      changed(false);
    });
    clearTimeout(costTimer);
    $("feedback").textContent = "The page shows the example again.";
  });
  for (const id of ["chartMode", "tableMode"]) $(id).addEventListener("click", () => { view(id === "tableMode"); syncAddress(); resetCopy(); });
  document.addEventListener("click", e => {
    const link = e.target.closest("a[data-jump]"), button = e.target.closest("button");
    if (link) { e.preventDefault(); jump(link.dataset.jump); }
    else if (button?.dataset.apply) apply(button.dataset.apply);
    else if (button?.dataset.copy) transfer(button);
  });
  // One open row at a time. The row that the reader opens stays where it is.
  $("chart").addEventListener("click", e => {
    const row = e.target.closest("summary")?.parentElement;
    if (!row || row.open || !document.querySelector("#plot details[open]")) return;
    e.preventDefault();
    keepInView(row, () => { closeRows(row); row.open = true; });
  });
  document.addEventListener("keydown", e => {
    if (e.key !== "Escape") return;
    const at = document.activeElement, open = at?.closest("#plot details[open]");
    if (open) { open.open = false; open.querySelector("summary").focus(); }
    else if (!at || at === document.body || at.closest("#chart")) closeRows();
  });
  // Edits replace the address and add no history, so a popstate with another query comes from an older
  // link inside the page: keep the plan on the screen and correct the address.
  addEventListener("popstate", () => { if (location.search !== shownSearch) syncAddress(); });
  addEventListener("pageshow", e => { if (e.persisted && location.search !== shownSearch) restore(); });
  const before = [];
  addEventListener("beforeprint", () => { for (const fold of document.querySelectorAll(".disclosure")) { before.push([fold, fold.open]); fold.open = true; } });
  addEventListener("afterprint", () => { for (const [fold, open] of before.splice(0)) fold.open = open; });
  root.classList.add("js");
}
const written = [...document.querySelectorAll("[data-render]")].map(e => [e, e.innerHTML, e.hidden]);
try { boot(); }
catch (error) {
  console.error(error);
  for (const [e, html, hidden] of written) { e.innerHTML = html; e.hidden = hidden; }
  form.reset();
  $("inputs").disabled = true;
  $("bootFail").hidden = false;
  root.classList.remove("js");
  root.classList.add("boot-failed");
}
