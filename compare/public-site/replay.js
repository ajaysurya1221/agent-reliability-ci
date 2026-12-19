// The build embeds both verified aggregate reports as runs. No storage or requests.
const byId = id => document.getElementById(id);
const choices = document.querySelectorAll("[data-run]");
const slider = byId("round");
let selected = 0;
const x = round => (round - 1) / 19;
const y = score => 1 - score / 60;
const scoreLabel = score => score < 0.1 ? score.toPrecision(3) : score.toFixed(2);

function draw(number, update = false) {
  const run = runs[selected];
  const count = run.rounds.length;
  const round = Math.min(count, Math.max(1, number));
  const rows = run.rounds.slice(0, round);
  const row = rows.at(-1);
  const final = round === count;
  slider.max = count;
  slider.value = round;
  slider.setAttribute("aria-valuetext", "Round " + round + " of " + count + " recorded");
  byId("prev").disabled = round === 1;
  byId("next").disabled = final;
  for (const button of choices) button.setAttribute("aria-pressed", String(+button.dataset.run === selected));
  byId("unused").hidden = count === 20;
  byId("cursor").style.left = x(round)*100 + "%";
  for (const key of ["block","pass"]) {
    const points = rows.map(r => [760*x(r.round),240*y(r[key])].join(","));
    byId(key + "Line").setAttribute("points", points.join(" "));
    const marker = byId(key + "Dot");
    marker.style.left = x(round)*100 + "%";
    marker.style.top = y(row[key])*100 + "%";
    byId(key).textContent = scoreLabel(row[key]);
  }
  byId("graph").setAttribute("aria-label", "Through round " + round + ", BLOCK score " +
    row.block + ", PASS score " + row.pass + ". Decision threshold 40.");
  byId("step").textContent = round;
  byId("counter").textContent = "Round " + round + " of 20";
  byId("verdict").textContent = final ? row.verdict : "CONTINUE";
  byId("why").textContent = !final ? "Both scores are below 40. The next round is still needed." :
    row.verdict === "BLOCK" ? "The score rose from 35.98 to 57.37, crossing 40. Nine rounds went unused." :
    "Neither score reached 40 in the 20 rounds allowed. The result is unresolved.";
  for (const key of ["pairs","minus","zero","plus"]) byId(key).textContent = row[key];
  if (update) {
    const url = new URL(location.href);
    url.searchParams.set("run",run.id);
    url.searchParams.set("round",round);
    history.replaceState(null,"",url);
  }
}
function restore() {
  const params = new URLSearchParams(location.search);
  selected = runs.findIndex(r => r.id === params.get("run"));
  if (selected < 0) selected = 0;
  const n = Number(params.get("round"));
  const count = runs[selected].rounds.length;
  draw(Number.isInteger(n) && n > 0 && n <= count ? n : count);
}
restore();
for (const button of choices) button.onclick = () => {
  selected = Number(button.dataset.run);
  draw(runs[selected].rounds.length, true);
};
slider.oninput = () => draw(+slider.value, true);
byId("prev").onclick = () => draw(+slider.value - 1, true);
byId("next").onclick = () => draw(+slider.value + 1, true);
byId("graph").onclick = event => {
  const box = byId("graph").getBoundingClientRect();
  draw(1 + Math.round(19*(event.clientX - box.left)/box.width), true);
};
window.addEventListener("popstate",restore);
document.querySelector(".choices").hidden = false;
document.querySelector(".scrub").hidden = false;
