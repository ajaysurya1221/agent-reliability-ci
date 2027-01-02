// The forecast at the top of the Plan page. It plays ARCI's default rule (home/rule.js) with made-up results.
const ArciQuick = (() => {
{{RULE}}
  const get = (id) => document.getElementById("quick-" + id);
  const names = {ship: "Ship", unclear: "Can’t tell yet", stop: "Stop"};
  const fields = {tasks: [1, 5000, "the number of tasks"], rate: [1, 100, "how many tasks pass today"], limit: [1, 50, "the drop you accept"],
    loss: [2, 100, "the drop that must not slip through"], rounds: [1, 500, "the rounds"]};
  const empty = (id) => !get(id).value.trim() && !get(id).validity.badInput;
  const number = (value) => value.toLocaleString("en");
  let later;
  // The page opens with the finished answer for its example (first-view.json), so nothing is played for that.
  let drawn = get("rows").childElementCount ? Object.keys(fields).map((id) => get(id).defaultValue).join() : "";
  // ARCI refuses more than 100,000 pairs, and a size at which even two identical versions could not get a ship.
  function refusal(n, m, r) {
    if (n * r > 100000) {
      const most = Math.floor(100000 / n);
      return {title: "This test is too large", text: "ARCI refuses more than 100,000 pairs of runs.", field: "rounds", note: `With ${number(n)} tasks, use at most ${number(most)}.`};
    }
    if (Rule.forecast(n, m, r, 0).answer === "ship") return null;
    const need = Rule.smallest(n, m), fits = need && need <= 500;
    return {title: "This test is too small", text: `It could never say ship, so ARCI refuses it. ${fits ? "Use more rounds, more tasks" : "Use more tasks"} or accept a larger drop.`,
      field: fits ? "rounds" : "tasks", note: fits ? `Use at least ${need}, or more tasks.` : "Use more, or accept a larger drop."};
  }
  // Every field on its own, then the numbers that do not fit together. An empty field only waits.
  function check() {
    const values = {}, notes = {}, waiting = [];
    for (const [id, [low, high, name]] of Object.entries(fields)) {
      const text = get(id).value.trim(), value = /^-?\d+$/.test(text) ? +text : null;
      if (empty(id)) waiting.push(name);
      else if (value === null) notes[id] = "Use a whole number.";
      else if (value < low || value > high) notes[id] = `Use ${low} to ${number(high)}.`;
      else values[id] = value;
    }
    const {rate, limit, loss} = values;
    if (loss && limit && loss <= limit) notes.loss = `Use more than ${limit}, the drop you accept.`;
    else if (loss && rate && loss > rate) notes.loss = `Use at most ${rate}. No more tasks pass today.`;
    return {values, notes, waiting};
  }
  // Never round to a certainty that the tries do not show.
  const share = (part) => (part > 0 && part < 1 ? "under 1" : part > 99 && part < 100 ? "over 99" : String(Math.round(part)));
  function row(title, right, {ship, unclear, stop, rounds}, games) {
    const parts = {ship: (100 * ship) / games, unclear: (100 * unclear) / games, stop: (100 * stop) / games}, wrong = right === "ship" ? "stop" : "ship";
    const turns = Math.max(1, Math.round(rounds));
    // Two shares that are left alone add up to 100.
    const left = (key) => (!parts[key === "unclear" ? wrong : "unclear"] && /^\d+$/.test(share(parts[right])) ? String(100 - share(parts[right])) : share(parts[key]));
    const rest = [["unclear", "can’t tell yet"], [wrong, `${wrong}, which is wrong`]].filter(([key]) => parts[key]).map(([key, text]) => `${left(key)} in 100 ${text}`);
    return `<div class="quick-row"><h3>${title}</h3><p class="quick-bar" aria-hidden="true">${["ship", "unclear", "stop"].map((key) => `<i class="${key}" style="width:${parts[key].toFixed(2)}%"></i>`).join("")}</p>` +
      `<p class="quick-count"><b class="${right}">${names[right]} in ${share(parts[right])} of 100 tests</b><span>${rest.length ? rest.join(", ").replace(/^[a-z]/, (letter) => letter.toUpperCase()) + ". " : ""}About ${turns} ${turns === 1 ? "round" : "rounds"}.</span></p></div>`;
  }
  function say(headline, rows, cost) {
    get("says").parentElement.classList.toggle("waiting", !cost);
    get("says").textContent = headline;
    get("rows").innerHTML = rows;
    get("cost").innerHTML = cost;
  }
  // Without a forecast the panel keeps its height, so that nothing moves while someone types. On a phone the fields
  // stand above the panel and do not move anyway.
  function wait(headline, text) {
    const rows = get("rows");
    drawn = "";
    get("go").href = "/setup/#own";
    if (!rows.style.getPropertyValue("--kept")) rows.style.setProperty("--kept", rows.offsetHeight + "px");
    say(headline, `<p>${text}</p>`, "");
  }
  function show() {
    clearTimeout(later);
    const {values: {tasks: n, rate: p, limit: m, loss: d, rounds: r}, notes, waiting} = check();
    const faulty = Object.keys(notes).length, refused = !faulty && !waiting.length && refusal(n, m, r);
    if (refused) notes[refused.field] = refused.note;
    for (const id of Object.keys(fields)) ArciFields.mark(get(id), notes[id]);
    if (faulty) return wait("No forecast yet", faulty === 1 ? "One number does not fit. The note under it says what to use." : "Some numbers do not fit. The notes under them say what to use.");
    if (waiting.length) return wait("No forecast yet", `Still needed: ${waiting.join(", ")}.`);
    if (refused) return wait(refused.title, refused.text);
    const asked = [n, p, m, d, r].join();
    if (asked === drawn) return;
    drawn = asked;
    get("rows").style.removeProperty("--kept");
    // The form on /setup/ takes these numbers over. This part of an address is never sent to a server.
    get("go").href = "/setup/#own=" + [n, p, m, r];
    const games = Rule.games(r), near = Math.round((m + d) / 2);
    const play = (loss) => Rule.simulate(n, m, r, p / 100, (p - loss) / 100);
    get("games").textContent = number(games);
    const caught = play(d), runs = 2 * r + 1, div = (a, b) => (b ? div(b, a % b) : a), g = div(m, 100), points = (loss) => `If it drops ${loss} points`;
    say(`A drop of ${d} points is stopped in ${share((100 * caught.stop) / games)} of 100 tests`,
      row("If nothing changed", "ship", play(0), games) + (near > m && near < d ? row(points(near) + ", closer to your limit", "stop", play(near), games) : "") + row(points(d), "stop", caught, games),
      `This test takes at most <b>${number(runs * n)} task runs</b>: ${n === 1 ? "one task" : number(n) + " tasks"}, ${number(runs)} times. In the command, that is <code>--margin ${m / g}/${100 / g}</code> <code>--max-rounds ${r}</code>.`);
  }
  // A wrong or empty number often only means that someone is still typing, so its note waits longer.
  for (const id of Object.keys(fields)) get(id).addEventListener("input", () => {
    // Back, Forward and reload bring back what was typed last. It stays in this tab and its history, and is not kept
    // at all while results of the reader's own files are open (the links then open a new tab).
    try {
      if (!get("go").target) history.replaceState({...history.state, quick: Object.keys(fields).map((id) => get(id).value)}, "");
    } catch {} // Safari refuses after 100 changes in half a minute
    clearTimeout(later);
    const {notes, waiting} = check();
    later = setTimeout(show, Object.keys(notes).length || waiting.length ? 700 : 160);
  });
  document.querySelector(".quick-ask").addEventListener("submit", (event) => event.preventDefault());
  show();
  for (const event of ["pageshow", "popstate"]) addEventListener(event, () => {
    const kept = history.state?.quick;
    if (!Array.isArray(kept) || get("go").target) return;
    Object.keys(fields).forEach((id, i) => { get(id).value = kept[i]; });
    show();
  });
  // On a slow line someone can type before this script is there. The example does not replace that number.
  let early = get("tasks").value !== get("tasks").defaultValue;
  return {tasks(count) {
    if (early) return early = false;
    get("tasks").value = Number.isSafeInteger(count) && count > 0 && count <= 5000 ? count : 20;
    show();
  }};
})();

