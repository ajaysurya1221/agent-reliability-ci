// Inlined behind a CSP hash. The default table remains readable without this script.
(() => {
  "use strict";
  const fields = ["population", "tasks", "margin", "loss"];
  const byId = id => document.getElementById(id);
  const metric = byId("metric");
  const definitions = {
    correct: byId("definition").textContent,
    wrong: "A wrong decision is a false BLOCK below the margin or a false PASS above it. Small percentages are better.",
    inconclusive: "The rule stopped without enough evidence to make a decision.",
    errors: "An execution error invalidated the comparison. Task failures are part of the observations.",
    launches: "Mean launches per campaign, including discovery. Individual settings can average more than 20.",
    ceiling: "Illustrative ratio to a model upper bound at the observed spend. No K10 ratio is available."
  };
  const rows = Array.from(byId("laws").tBodies[0].rows);
  const diagnostic = byId("diagnostic").tBodies[0].rows;
  function refresh() {
    let visible = 0;
    rows.forEach((row, i) => {
      const show = fields.every(key => !byId(key).value || row.dataset[key] === byId(key).value);
      row.hidden = !show;
      diagnostic[i].hidden = !show;
      if (!show) return;
      visible++;
      for (const cell of row.querySelectorAll("td")) cell.textContent = cell.dataset[metric.value];
    });
    const unit = metric.value === "launches" ? "" : " (%)";
    byId("measure").textContent = metric.selectedOptions[0].textContent + unit;
    byId("selected").textContent = visible === rows.length ? "All 24 settings" :
      visible + (visible === 1 ? " setting" : " settings") + " · " + (visible * 14400).toLocaleString("en-US") + " campaigns";
    byId("definition").textContent = definitions[metric.value];
  }
  for (const element of [...fields.map(byId), metric]) element.addEventListener("change", refresh);
  byId("reset").addEventListener("click", () => {
    for (const id of [...fields, "metric"]) byId(id).selectedIndex = 0;
    refresh();
  });
  const workload = byId("workload");
  function choosePanel() {
    for (const body of byId("breakdown").tBodies) body.hidden = body.dataset.panel !== workload.value;
  }
  workload.addEventListener("change", choosePanel);
  choosePanel();
  byId("panel-choice").hidden = false;
  byId("filters").hidden = false;
  byId("metric-choice").hidden = false;
  refresh();
  if ("ResizeObserver" in window) {
    const watch = new ResizeObserver(entries => {
      for (const {target} of entries) {
        const region = target.closest(".scroll");
        // one frame later: the hint changes the height that is being observed
        requestAnimationFrame(() => region.classList.toggle("wide", region.scrollWidth > region.clientWidth));
      }
    });
    for (const element of document.querySelectorAll(".scroll, .scroll table")) watch.observe(element);
  }
})();
