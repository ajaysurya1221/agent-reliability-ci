// The build embeds both verified aggregate reports as runs. No storage or requests.
const byId = id => document.getElementById(id);
const choices = document.querySelectorAll("[data-run]");
const slider = byId("round");
const play = byId("play");
const result = document.querySelector(".result");
let timer = null;
let selected = 0;
const x = round => (round - 1) / 19;
const y = score => 1 - score / 60;
// The reports print the words of the program.
const answers = {PASS:"Ship", BLOCK:"Stop", INCONCLUSIVE:"Can’t tell yet"};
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
  slider.setAttribute("aria-valuetext", "Round " + round + " of " + count + " recorded. Stop score " +
    scoreLabel(row.block) + ", ship score " + scoreLabel(row.pass));
  if ((round === 1 && document.activeElement === byId("prev")) ||
      (final && document.activeElement === byId("next"))) slider.focus({preventScroll:true});
  byId("prev").disabled = round === 1;
  byId("next").disabled = final;
  for (const button of choices) button.setAttribute("aria-pressed", String(+button.dataset.run === selected));
  byId("unused").hidden = count === 20;
  byId("cursor").style.left = x(round)*100 + "%";
  for (const key of ["block","pass"]) {
    const points = rows.map(r => [760*x(r.round),240*y(r[key])].join(","));
    byId(key + "Line").setAttribute("points", points.join(" "));
    byId(key + "Area").setAttribute("points", ["0,240", ...points, 760*x(round) + ",240"].join(" "));
    const marker = byId(key + "Dot");
    marker.style.left = x(round)*100 + "%";
    marker.style.top = y(row[key])*100 + "%";
    byId(key).textContent = scoreLabel(row[key]);
  }
  // Mark the recorded round ends on the higher series. The other stays near zero.
  const lead = row.block > row.pass ? "block" : "pass";
  byId("marks").replaceChildren(...rows.slice(0,-1).map(r => {
    const dot = document.createElement("i");
    dot.className = lead;
    dot.style.left = x(r.round)*100 + "%";
    dot.style.top = y(r[lead])*100 + "%";
    return dot;
  }));
  byId("graph").setAttribute("aria-label", "Through round " + round + ", stop score " +
    row.block + ", ship score " + row.pass + ". ARCI answers at 40.");
  byId("step").textContent = round;
  byId("counter").textContent = "Round " + round + " of 20";
  byId("verdict").textContent = final ? answers[row.verdict] : "Keep testing";
  byId("verdict").dataset.state = final ? row.verdict : "CONTINUE";
  byId("why").textContent = !final ? "Both scores are below 40. The next round is still needed." :
    row.verdict === "BLOCK" ? "The edit showed evidence of a drop beyond 10 points. The stop score rose from 35.98 to 57.37, crossing 40 with nine rounds left." :
    "Neither score reached 40 in 20 rounds. The test ran out of rounds before it could settle the question.";
  for (const key of ["pairs","minus","zero","plus"]) byId(key).textContent = row[key];
  if (update) {
    const url = new URL(location.href);
    url.searchParams.set("run",run.id);
    url.searchParams.set("round",round);
    history.replaceState(null,"",url);
  }
}
function pause() {
  if (timer === null) return;
  clearInterval(timer);
  timer = null;
  play.textContent = "Play";
  play.classList.remove("playing");
  result.setAttribute("aria-live", "polite");
}
play.onclick = () => {
  if (timer !== null) return pause();
  play.textContent = "Pause";
  play.classList.add("playing");
  result.setAttribute("aria-live", "off");
  if (slider.value === slider.max) draw(1, true);
  timer = setInterval(() => {
    const next = +slider.value + 1;
    if (next >= +slider.max) pause();
    draw(next, true);
  }, 1000);
};
function seek(round) {
  pause();
  draw(round, true);
}
function restore() {
  pause();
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
  seek(runs[selected].rounds.length);
};
slider.oninput = () => seek(+slider.value);
byId("prev").onclick = () => seek(+slider.value - 1);
byId("next").onclick = () => seek(+slider.value + 1);
byId("graph").onclick = event => {
  const box = byId("graph").getBoundingClientRect();
  seek(1 + Math.round(19*(event.clientX - box.left)/box.width));
};
window.addEventListener("popstate",restore);
window.addEventListener("pagehide",pause);
document.addEventListener("visibilitychange", () => { if (document.hidden) pause(); });
document.querySelector(".choices").hidden = false;
document.querySelector(".scrub").hidden = false;
byId("replayHint").hidden = false;
if (!location.hash && new URLSearchParams(location.search).get("run") === runs[selected].id) {
  byId("recording").scrollIntoView({block:"start"});
}
