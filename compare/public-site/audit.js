// Local controls operate on the same embedded rows as the opening static tables.
const el = id => document.getElementById(id);
const ui = auditViews(data);
let row = data.pairs[ui.initial], indexes = ui.filter("all");
const current = () => indexes.indexOf(data.pairs.indexOf(row));
const count = n => n.toLocaleString("en-US");

const band = el("scoreBand");
function showBand() {
  const label = ui.bandLabel(+band.value);
  el("bandReadout").textContent = label;
  band.setAttribute("aria-valuetext",label);
  for (const column of document.querySelectorAll("[data-band]")) {
    column.classList.toggle("current",column.dataset.band===band.value);
  }
}
band.addEventListener("input",showBand);
document.querySelector(".distribution svg").addEventListener("click",event => {
  const column = event.target.closest("[data-band]");
  if (!column) return;
  band.value = column.dataset.band;
  showBand();
});
showBand();

function updateTasks() {
  el("taskView").innerHTML = ui.tasksView(row,el("taskFilter").value,null);
}
function updateTests() {
  el("signals").innerHTML = ui.diagnostics(el("adjustment").value);
}
function updateReplay() {
  const budget = +el("budget").value;
  el("budgetNumber").textContent = budget;
  const index = 2*Number(el("margin").value) + Number(el("tolerance").value);
  el("replay").innerHTML = ui.replay(row,index,budget,el("split").value,el("direction").value==="reverse");
}
function select(pair,sync=true) {
  row = pair;
  const i = current();
  el("pairStatus").textContent = count(i+1)+" of "+count(indexes.length);
  if (sync) {
    el("first").value = row[0];
    el("second").value = row[1];
  }
  for (const [a,b] of [["first","second"],["second","first"]]) {
    for (const o of el(a).options) o.disabled = o.value===el(b).value;
  }
  el("comparison").innerHTML = ui.compare(row);
  // The heading asks which tasks explain the difference. Two submissions can also agree on every task.
  el("taskFilter").value = "changed";
  updateTasks();
  if (!taskButtons().length) {
    el("taskFilter").value = "all";
    updateTasks();
  }
  updateReplay();
}
function selectByName() {
  const a = el("first").value, b = el("second").value;
  el("gapFilter").value = "all";
  indexes = ui.filter("all");
  select(data.pairs.find(r => r.includes(a) && r.includes(b)),false);
}
for (const id of ["first","second"]) el(id).addEventListener("change",selectByName);
el("gapFilter").addEventListener("change",() => {
  indexes = ui.filter(el("gapFilter").value);
  select(data.pairs[indexes[0]]);
});
for (const [id,direction] of [["prevPair",-1],["nextPair",1]]) {
  el(id).addEventListener("click",() => select(data.pairs[indexes[(current()+direction+indexes.length)%indexes.length]]));
}
el("resetPair").addEventListener("click",() => {
  el("gapFilter").value="all";
  indexes=ui.filter("all");
  select(data.pairs[ui.initial]);
});
el("taskFilter").addEventListener("change",updateTasks);
const taskButtons = () => [...el("taskView").querySelectorAll("[data-task]")];
function inspect(button) {
  for (const b of taskButtons()) {
    b.tabIndex = b===button ? 0 : -1;
    b.setAttribute("aria-pressed",String(b===button));
  }
  el("taskReadout").innerHTML = ui.readout(button.getAttribute("aria-label"));
}
el("taskView").addEventListener("click",e => {
  const button = e.target.closest("[data-task]");
  if (button) inspect(button);
});
el("taskView").addEventListener("keydown",e => {
  const b = e.target.closest("[data-task]");
  if (!b) return;
  const group = taskButtons(), i = group.indexOf(b);
  const columns = getComputedStyle(b.parentNode).gridTemplateColumns.split(" ").length;
  const next = {ArrowLeft:i-1, ArrowRight:i+1, ArrowUp:i-columns, ArrowDown:i+columns,Home:0,End:group.length-1}[e.key];
  if (next==null) return;
  e.preventDefault();
  if (group[next]) {
    inspect(group[next]);
    group[next].focus();
  }
});
el("adjustment").addEventListener("change",updateTests);
for (const id of ["margin","tolerance","split","direction"]) el(id).addEventListener("change",updateReplay);
el("budget").addEventListener("input",updateReplay);
select(row);
updateTests();
for (const control of document.querySelectorAll("[data-controls]")) control.hidden=false;
if (location.protocol==="file:") {
  const base = document.querySelector('link[rel="canonical"]').href;
  for (const a of document.links) {
    const path = a.getAttribute("href");
    // A review bundle keeps the paper and downloads beside the HTML file.
    if (path?.startsWith("/")) a.href = new URL(path,base).href;
  }
}
