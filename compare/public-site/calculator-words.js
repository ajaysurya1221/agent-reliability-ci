// What the calculator says about a plan, as text and markup. The build writes the example into the page with it,
// and the page runs it after every change, so both always say the same. The numbers come only from forecast().
const GAMES = 20000, ALWAYS = "of 20,000 simulated tests";
const safe = text => text.replace("<", "&lt;");
const part = count => safe(percent(count));
const plural = (n, word) => number(n) + " " + word + (n === 1 ? "" : "s");
const rounds = row => (row.used / GAMES).toFixed(1).replace(".0", "") + " rounds";
const times = row => 2 * row.cap + 1; // both versions in every round, and one first run that lists the tasks

// An unchanged version should ship in at least 95% of the simulated tests. Below that a maximum is not recommended.
const SHIPS = .95 * GAMES;
function recommend(plan) {
  const {rows:all, pick:closest} = forecast(plan), same = forecast({...plan, loss:0}).rows;
  const rows = all.map((row, i) => ({...row, same:same[i]}));
  const strict = plan.loss === 5 || plan.loss === 10;
  const reach = rows.filter(row => row.score >= plan.target * GAMES / 100);
  const best = reach.find(row => !strict || row.same.pass >= SHIPS);
  return {rows, strict, met:Boolean(best), pick:best ?? rows.find(row => row.cap === closest.cap), early:best ? reach.filter(row => row.cap < best.cap) : []};
}
function band(count) {
  const [low, high] = interval(count);
  return (Math.floor(low * 1000) / 10).toFixed(1) + "–" + (Math.ceil(high * 1000) / 10).toFixed(1) + "%";
}
function nearly(count, target) {
  const [low, high] = interval(count);
  return low * 100 <= target && high * 100 >= target;
}
const all3 = Math.max(...allowed.tasks.flatMap(tasks => allowed.differ.flatMap(differ => forecast({tasks, differ, loss:3, target:80}).rows.map(row => row.block))));

const NAMES = {pass:"ship", inc:"can’t tell yet", block:"stop"}, SIDES = {pass:"ship", inc:"unclear", block:"stop"};
const upper = text => text[0].toUpperCase() + text.slice(1);
// The answer that is right comes first, in the bar and in the words.
const order = right => right === "pass" ? ["pass", "inc", "block"] : ["block", "inc", "pass"];
const bar = (row, right) => order(right).filter(key => row[key]).map(key => `<i class="${SIDES[key]}" style="width:${(row[key] / 200).toFixed(2)}%"></i>`).join("");
const shares = (row, right) => order(right).filter(key => row[key]).map(key => NAMES[key] + " " + part(row[key])).join(", ");
function chance(title, row, right) {
  const rest = order(right).slice(1).filter(key => row[key]).map(key => NAMES[key] + " " + part(row[key])).join(", ");
  const count = percent(row[right]);
  // Next to a certainty, the count says how many tests it was.
  const exact = /^(100%|0%|[<>])/.test(count) ? number(row[right]) + " " + ALWAYS + ". " : "";
  return `<div class="quick-row"><h3>${title}</h3><p class="quick-bar" aria-hidden="true">${bar(row, right)}</p>` +
    `<p class="quick-count"><b class="${SIDES[right]}">${upper(NAMES[right])} in ${safe(count)} of tests</b><span>${exact || (rest ? upper(rest) + ". " : "")}About ${rounds(row)}.</span></p></div>`;
}

// What to change when no listed maximum is enough. Every step is a plan of this page that is.
function nextSteps(plan) {
  if (recommend(plan).met) return [];
  const first = (key, values) => {
    for (const value of values) {
      const found = recommend({...plan, [key]:value});
      if (found.met) return [{key, value, pick:found.pick, goal:key === "target" ? value : plan.target}];
    }
    return [];
  };
  const {rows, pick} = recommend(plan), between = plan.loss === 3;
  return [
    ...between ? [] : first("tasks", allowed.tasks.filter(n => n > plan.tasks)),
    ...first("loss", allowed.loss.filter(n => n > plan.loss)),
    ...!between && pick.cap === 30 && rows[4].score > rows[3].score ? [{key:"rounds"}] : [],
    ...between ? [] : first("target", [90, 80].filter(n => n < plan.target))
  ];
}
function step({key, value, pick, goal}, plan) {
  if (key === "rounds") return `<li><p><b>Allow more rounds.</b> This page ends at 30. Give the command larger maximums, which together can add up to 100. They may still not be enough. <a href="https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md#choose---max-rounds">How to choose it</a></p>` +
    `<div class="code"><pre class="wrap"><code id="nextCmd">${command(plan, "40,60")}</code></pre><button type="button" data-copy="next">Copy</button></div></li>`;
  const near = nearly(pick.score, goal) ? `, which is close to ${goal}%` : "";
  const good = `stops ${key === "loss" ? `a ${value}-point drop` : "it"} in ${part(pick.score)} of tests${near}, and ships an unchanged version in ${part(pick.same.pass)}`;
  const [title, text, label] = {
    tasks:["Use more tasks.", `With ${value} tasks, a maximum of ${pick.cap} rounds ${good}.`, `Show ${value} tasks`],
    loss:["Accept a larger drop.", `With the same tasks, a maximum of ${pick.cap} rounds ${good}.`, `Show ${value} points`],
    target:["Stop it less often.", `A maximum of ${pick.cap} rounds ${good}.`, `Show ${value} in 100`]
  }[key];
  return `<li><p><b>${title}</b> ${text}</p><button type="button" data-apply="${key}:${value}">${label}</button></li>`;
}

// The three numbers of the answer, the reason, the two cases and the bill
function answer(plan, cost, money) {
  const {tasks, loss, target} = plan, {rows, strict, met, pick, early} = recommend(plan), right = loss ? "block" : "pass";
  const does = loss ? `stops a ${loss}-point drop` : "ships an unchanged version";
  const enough = `in at least ${target}% of tests`;
  let why = !met ? `No maximum on this page ${does} ${enough}.` :
    `This is the smallest maximum on this page that ${does} ${enough}` + (strict ? " and ships an unchanged version in at least 95%." : ".");
  if (met && nearly(pick.score, target)) why += ` It is close: the 95% simulation interval is ${band(pick.score)}.`;
  if (loss === 3) why = "3 points lie between the two limits. Stop is right above 2 points and ship is right below 5, so here neither is a wrong answer. " + why +
    ` The largest share of any plan here is ${part(all3)}. More tasks or rounds mostly make ship more likely.`;
  // Fewer rounds may reach the share as well. Say why they are not enough, and never more than holds for all of them.
  const rest = ["Most of the rest is stop.", "Most of the rest is can’t tell yet.", "Almost all the rest is can’t tell yet.", "All the rest is can’t tell yet."][
    Math.min(...early.map(({same:{inc, block}}) => !block ? 3 : inc >= 9 * block ? 2 : inc > block ? 1 : 0))];
  const fewer = early.length ? `<p class="plan-why" id="fewer">Fewer rounds reach the ${target}% too, but they ship an unchanged version too rarely: ${early.map(row => row.cap + " rounds in " + part(row.same.pass)).join(" and ")} of tests. ${rest}</p>` : "";
  const steps = nextSteps(plan).map(one => step(one, plan)).join("");
  const real = loss ? ` On average it takes <b id="runsMean">${number(pick.mean)}</b> if the drop is real and ${number(pick.same.mean)} if nothing changed.` : ` On average it takes <b id="runsMean">${number(pick.mean)}</b>.`;
  return `<div class="plan-says"><h2 id="result" tabindex="-1"><span>${met ? "Plan for at most" : "The closest maximum is"}</span> <strong><b id="capValue">${pick.cap}</b> rounds</strong></h2>` +
    `<p><span>This ${does} in</span> <strong><b id="chanceValue">${part(pick.score)}</b> <small>of tests</small></strong></p></div>` +
    `<p class="plan-why" id="why">${why}</p>${fewer}` +
    `<div id="cases">${chance("If nothing changed", loss ? pick.same : pick, "pass")}${loss ? chance(`If it drops ${loss} points`, pick, "block") : ""}${limits(plan)}</div>` +
    `<p class="plan-why">In a GitHub Action, can’t tell yet fails too, unless you <a href="#ci">allow it</a>.</p>` +
    (steps && `<div class="plan-steps"><h3>What you can do</h3><ul id="nextSteps">${steps}</ul></div>`) +
    `<div class="quick-end"><p>This test takes at most <b><span id="runsMax">${number(pick.max)}</span> task runs</b>: ${tasks} tasks, <span class="nw">${times(pick)} times each.</span>${real}` +
    `<span id="costOut"${cost === null ? " hidden" : ""}>${cost === null ? "" : bill(plan, cost, money)}</span></p><p class="plan-do"><button type="button" class="btn" id="share" data-copy="share">Share plan</button><a href="#reproduce">Get the command</a></p></div>`;
}
function bill(plan, cost, money) {
  const {pick} = recommend(plan);
  return `At your cost${money.known ? "" : ", in your currency"}: about ${money.show(cost * pick.mean)} on average` +
    (plan.loss ? ` if the drop is real, ${money.show(cost * pick.same.mean)} if nothing changed` : "") + `; at most ${money.show(cost * pick.max)}.`;
}
// One short message for a screen reader, and one line for the bar at the bottom of a phone
function spoken(plan) {
  const {met, pick} = recommend(plan);
  return (met ? "Plan for at most " : "No maximum here is enough. The closest is ") + pick.cap + " rounds. " + (plan.loss ? `Stops a ${plan.loss}-point drop in ${percent(pick.score)} of tests, and ships an unchanged version in ${percent(pick.same.pass)}.` :
    `Ships an unchanged version in ${percent(pick.score)} of tests.`);
}
const brief = plan => {
  const {met, pick} = recommend(plan);
  return `<b>${met ? "" : "Closest: "}${pick.cap} rounds</b>, ${plan.loss ? "stop" : "ship"} in ${part(pick.score)}`;
};

// The two limits of the rule on a line from 0 to 10 points, with the chosen drop
function limits({loss}) {
  const truth = !loss ? "No drop: ship is right, stop is wrong." : loss === 3 ? "At 3 points, ship and stop are both right." : `At ${loss} points, stop is right and ship is wrong.`;
  return `<div class="quick-row which"><h3>Which answer is right</h3><div class="two-limits" aria-hidden="true"><b class="ship">Ship is right</b><b class="stop">Stop is right</b><hr><i style="left:${loss * 10}%"></i>` +
    `<ol><li>0</li><li>2</li><li>5</li><li>10 points</li></ol></div><p class="quick-count" id="ruleTruth">${truth}</p></div>`;
}
const dropHint = ({loss}) => loss ? `For example, from 90% to ${90 - loss}% of tasks.` : "No drop. You see how often an unchanged version ships.";
const goal = ({loss}) => loss ? "How often to stop it, in 100 tests" : "How often to ship it, in 100 tests";

// All five maximums, as bars with details and as a table
function tag(row, {pick, met, early}) {
  return row === pick ? met ? "Recommended" : "Closest" : early.includes(row) ? "Ships too rarely" : "";
}
const low = (row, {strict}) => strict && row.same.pass < SHIPS;
function chart(plan) {
  const {loss, target, tasks} = plan, found = recommend(plan), right = loss ? "block" : "pass", name = NAMES[right];
  const items = found.rows.map(row => {
    const says = tag(row, found), rare = low(row, found);
    const more = [
      loss && `If it drops ${loss} points: ${shares(row, right)}. About ${rounds(row)} and ${number(row.mean)} task runs.`,
      `If nothing changed: ${shares(row.same, "pass")}. About ${rounds(row.same)} and ${number(row.same.mean)} task runs.`,
      `At most ${number(row.max)} task runs: ${tasks} tasks, ${times(row)} times each.`,
      `The 95% simulation interval for ${name} is ${band(row.score)}.`,
      loss === 3 && `It ends with stop or ship, which are both right here, in ${part(row.pass + row.block)} of tests.`,
      says === "Recommended" && `Recommended: the smallest maximum here that reaches ${target}%${found.strict ? " and ships an unchanged version in at least 95% of tests" : ""}.`,
      says === "Ships too rarely" && `It reaches ${target}%, but it ships an unchanged version in fewer than 95% of tests. So it is not recommended.`,
      says === "Closest" && `No maximum here reaches ${target}%. This one comes closest.`
    ].filter(Boolean);
    return `<li data-cap="${row.cap}"${row === found.pick ? ' class="chosen"' : ""}><details name="cap"><summary><span class="cap-name">${row.cap} rounds${says && ` <em>${says}</em>`}</span>` +
      `<span class="cap-bar" aria-hidden="true">${bar(row, right)}</span>` +
      `<span class="cap-share"><small>${upper(name)} </small>${part(row.score)}</span>` +
      (loss ? `<span class="cap-same${rare ? " rare" : ""}"><small>Ship if nothing changed </small>${part(row.same.pass)}${rare ? '<small class="sr"> (below 95%)</small>' : ""}</span>` : "") +
      `<span class="cap-runs"><small>Task runs, on average </small>${number(row.mean)}</span></summary><div>${more.map(text => `<p>${text}</p>`).join("")}</div></details></li>`;
  }).join("");
  return `<div${loss ? "" : ' class="same"'} style="--target:${target}%"><div class="cap-head" aria-hidden="true"><span>At most</span><span class="cap-scale"><b>${target}%</b></span><span>${upper(name)}</span>${loss ? "<span>Ship if nothing changed</span>" : ""}<span>Task runs, on average</span></div>` +
    `<ol id="plot" aria-label="${upper(name)}, by the largest number of rounds">${items}</ol></div>` +
    `<p class="key" aria-hidden="true">${order(right).map(key => `<span class="${SIDES[key]}">${upper(NAMES[key])}</span>`).join("")}<span class="aim">You asked for ${target}%</span></p>` +
    (found.strict ? `<p class="note" id="rareNote"><i class="rare" aria-hidden="true"></i>Below 95%: this maximum ships an unchanged version too rarely, so it is not recommended.</p>` : "");
}
function table(plan) {
  const {loss} = plan, found = recommend(plan);
  const heads = ["Stop", "Can’t tell yet", "Ship", ...loss ? ["Ship if nothing changed"] : [], "Task runs, on average", "Task runs, at most"];
  const lines = found.rows.map(row => {
    const says = tag(row, found), rare = low(row, found);
    const cells = [part(row.block), part(row.inc), part(row.pass), ...loss ? [part(row.same.pass) + (rare ? '<span class="sr"> (below 95%)</span>' : "")] : [], number(row.mean), number(row.max)];
    return `<tr role="row" data-cap="${row.cap}"${row === found.pick ? ' class="chosen"' : ""}><th scope="row" role="rowheader">${row.cap} rounds${says && ` <em>${says}</em>`}</th>` +
      cells.map((cell, i) => `<td role="cell" data-label="${heads[i]}"${rare && i === 3 ? ' class="rare"' : ""}>${cell}</td>`).join("") + "</tr>";
  }).join("");
  return `<table role="table"><caption>${loss ? `If it drops ${loss} points` : "If nothing changed"}: the answers of 20,000 simulated tests for each maximum</caption><thead role="rowgroup"><tr role="row"><th scope="col" role="columnheader">At most</th>` +
    heads.map(head => `<th scope="col" role="columnheader">${head}</th>`).join("") + `</tr></thead><tbody id="outcomes" role="rowgroup">${lines}</tbody></table>`;
}

// The command. Each part stays on one line.
const command = ({tasks, differ, loss}, caps = "3,5,10,20,30") => ["arci plan change", "--rule interval", "--tasks " + tasks, "--max-rounds " + caps, "--differ " + fraction[differ], "--loss " + fraction[loss]]
  .map(text => `<span class="nw">${text}</span>`).join(" ");
const printed = ({loss, target}) => loss ? target === 80 ? "" : `The command reports what it can stop in 80% of tests. Your ${target}% is applied only on this page.` :
  `With <code>--loss 0</code> the command prints the case in which nothing changed. Your ${target}% is applied only on this page.`;
function sums(plan) {
  const {pick} = recommend(plan), {tasks, loss} = plan;
  return `With ${tasks} tasks and at most ${pick.cap} rounds, a test takes at most ${tasks} × ${times(pick)} = ${number(pick.max)} task runs. ${times(pick)} times means ${pick.cap} rounds on both versions, and one first run of the old version that lists the tasks. ARCI stops at its first decision, so the average is ${number(pick.mean)}` +
    (loss ? ` if the drop is real and ${number(pick.same.mean)} if nothing changed.` : ".");
}
function doubt(plan) {
  const {pick} = recommend(plan), [least, most] = interval(pick.score).map(x => (x * 100).toFixed(2));
  return `At ${pick.cap} rounds the share of ${plan.loss ? "stop" : "ship"} is ${part(pick.score)}, with a 95% Wilson interval from ${least}% to ${most}%. The interval covers only the chance in the simulation. It does not say how well the assumptions fit your agent. Every share is rounded on its own.`;
}
// Every part of the page that follows the plan, by its id. "5-point" never breaks at its hyphen.
const whole = html => html.replace(/\b\d+-point\b/g, '<span class="nw">$&</span>');
const parts = (plan, cost, money) => Object.fromEntries(Object.entries({
  lossHint:dropHint(plan), targetGoal:goal(plan), display:answer(plan, cost, money), chart:chart(plan), dataTable:table(plan),
  cmd:command(plan), printed:printed(plan), sums:sums(plan), doubt:doubt(plan), echoText:brief(plan)
}).map(([id, html]) => [id, whole(html)]));
