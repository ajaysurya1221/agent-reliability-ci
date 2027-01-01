// The shop: cross out a sentence, and the answer that needs it goes wrong. All answers are in the page, and one of each shows.
{
  const ticks = [...document.querySelectorAll("#sheet input")],
    has = (n) => ticks[n - 1].checked;
  const turn = (tick) => {
    const shows = {
      a: has(4) ? 1 : 2,
      b: has(3) ? 1 : has(4) ? 2 : 3,
      c: has(5) ? 1 : 2,
    };
    const bad = [];
    let changed = tick === ticks[1] ? (has(2) ? " The answers sound friendly again." : " The answers sound less friendly now.") : "";
    // The friendly words may take a line with them. Each answer keeps its room, so nothing below it moves.
    const shop = $("sheet").closest(".shop"),
      ways = [...shop.querySelectorAll(".ways")];
    shop.classList.remove("curt");
    for (const e of ways) e.style.minHeight = "";
    const room = ways.map((e) => e.getBoundingClientRect().height);
    ways.forEach((e, i) => (e.style.minHeight = room[i] + "px"));
    shop.classList.toggle("curt", !has(2));
    for (const [who, n] of Object.entries(shows)) {
      if (n > 1) bad.push({a: "order 118", b: "order 999", c: "the shoes"}[who]);
      for (const e of $("talk-" + who).querySelectorAll("[data-n]")) {
        const on = +e.dataset.n === n,
          fresh = on && !e.classList.contains("on");
        e.classList.toggle("on", on);
        if (fresh) changed += ` ${$("talk-" + who).querySelector(".ask").textContent} ${e.innerText.replace(/\s+/g, " ").trim()}`;
      }
    }
    $("result").textContent =
      (bad.length ? "All 3 answers sound fine. " + (bad.length === 3 ? "All 3 are wrong." : `${bad.length} ${bad.length === 1 ? "is" : "are"} wrong: ${bad.join(" and ")}.`) : "All 3 answers are right." + (has(2) ? "" : " They only sound less friendly.")) +
      (tick === ticks[0] && !tick.checked ? " That sentence changed nothing." : "");
    $("back").style.visibility = ticks.every((e) => e.checked) ? "hidden" : "";
    if (tick !== undefined) say($("result").textContent + changed);
  };
  for (const e of ticks) e.onchange = () => turn(e);
  $("back").onclick = () => {
    for (const e of ticks) e.checked = true;
    turn(null);
    ticks[0].focus({preventScroll: true});
  };
  turn();
  addEventListener("resize", () => turn());
  document.fonts?.ready.then(() => turn());
}
