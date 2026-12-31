// The forecast at the top of the Plan page. It plays ARCI's default rule (home/rule.js) with made-up results.
const ArciQuick = (() => {
{{RULE}}
  const get = (id) => document.getElementById("quick-" + id);
  const names = {ship: "Ship", unclear: "Can’t tell yet", stop: "Stop"};
  let later;
  const whole = (id, low, high) => (/^\d+$/.test(get(id).value.trim()) && +get(id).value >= low && +get(id).value <= high ? +get(id).value : null);
  // ARCI refuses more than 100,000 pairs, and a size at which even two identical versions could not get a ship.
  function refusal(n, m, r) {
    if (n * r > 100000) return `ARCI refuses more than 100,000 pairs of runs. Use at most ${Math.floor(100000 / n).toLocaleString("en")} rounds.`;
    if (Rule.forecast(n, m, r, 0).answer === "ship") return "";
    const need = Rule.smallest(n, m);
    return need && need <= 500 ? `This test is too small to ever say ship, so ARCI refuses it. Use at least ${need} rounds, more tasks or a larger limit.` :
      "This test is too small to ever say ship, so ARCI refuses it. Use more tasks or a larger limit.";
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
      `<p class="quick-count"><b class="${right}">${names[right]} in ${share(parts[right])} of 100 tests</b><span>${rest.length ? rest.join(", ") + ". " : ""}About ${turns} ${turns === 1 ? "round" : "rounds"}.</span></p></div>`;
  }
  function say(headline, rows, cost) {
    get("says").textContent = headline;
    get("rows").innerHTML = rows;
    get("cost").innerHTML = cost;
  }
  function show() {
    clearTimeout(later);
    const n = whole("tasks", 1, 5000), p = whole("rate", 1, 100), m = whole("limit", 1, 50), d = whole("loss", 2, 100), r = whole("rounds", 1, 500);
    for (const [id, value] of Object.entries({tasks: n, rate: p, limit: m, loss: d, rounds: r})) get(id).setAttribute("aria-invalid", value === null);
    if (!(n && p && m && d && r)) return say("Use whole numbers", "", "1 to 5,000 tasks, 1 to 100 that pass, a limit of 1 to 50 points, a loss of 2 to 100 points, and 1 to 500 rounds.");
    if (d <= m) return say("Choose a loss above your limit", "", `You accept a loss of ${m} ${m === 1 ? "point" : "points"}. ARCI can say ship for any loss up to that.`);
    if (d > p) return say("That loss is not possible", "", `If ${p} in 100 tasks pass today, the new version can lose at most ${p} points.`);
    const refused = refusal(n, m, r);
    if (refused) return say("This test is too " + (n * r > 100000 ? "large" : "small"), "", refused);
    const games = n * r > 40000 ? 150 : 600, near = Math.round((m + d) / 2);
    const play = (loss) => Rule.simulate(n, m, r, p / 100, (p - loss) / 100, games);
    const caught = play(d), runs = 2 * r + 1, div = (a, b) => (b ? div(b, a % b) : a), g = div(m, 100), points = (loss) => `If it loses ${loss} points`;
    say(`A loss of ${d} points is stopped in ${share((100 * caught.stop) / games)} of 100 tests`,
      row("If nothing changed", "ship", play(0), games) + (near > m && near < d ? row(points(near) + ", closer to your limit", "stop", play(near), games) : "") + row(points(d), "stop", caught, games),
      `This test takes at most <b>${(runs * n).toLocaleString("en")} task runs</b>: ${n === 1 ? "one task" : n.toLocaleString("en") + " tasks"}, ${runs.toLocaleString("en")} times. In the command, that is <code>--margin ${m / g}/${100 / g} --max-rounds ${r}</code>.`);
  }
  for (const id of ["tasks", "rate", "limit", "loss", "rounds"]) get(id).addEventListener("input", () => {
    clearTimeout(later);
    later = setTimeout(show, 160);
  });
  document.querySelector(".quick-ask").addEventListener("submit", (event) => event.preventDefault());
  show();
  return {tasks(count) {
    get("tasks").value = Number.isSafeInteger(count) && count > 0 && count <= 5000 ? count : 20;
    show();
  }};
})();

