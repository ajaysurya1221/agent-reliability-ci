// The cost illustration, quick estimate and sample share the same local session.
const SwitchSite = (() => {
  "use strict";
  const $ = key => document.getElementById(key);
  const set = (key, value) => { $(key).textContent = value; };
  const {number, money} = SwitchBrief;
  const dollars = value => money("USD", value);
  const read = () => Object.fromEntries(["volume","current","candidate","failure","unit"]
    .map(key => [key, $("q-" + key).value]));

  function scenario(t) {
    // Both systems run 80k calls at $1 and 20k at $2.
    // Their $1.20 blended price is used for whole-system totals only.
    return SwitchMath.compute({current: "2", candidate: "1.20", groups: [
      {volume:80000, trials:80000, oldPass:76000, newPass:76400+t, failure:10, critical:false},
      {volume:20000, trials:20000, oldPass:19000, newPass:19000-t, failure:500, critical:false},
    ]});
  }
  function render() {
    const t = Number($("mix").value);
    const s = scenario(t);
    set("systemB", t === 200 ? "System B" : "Your scenario");
    set("shift", t);
    set("totalB", dollars(s.newTotal));
    set("delta", dollars(s.newTotal - scenario(0).newTotal));
    set("saving", dollars(s.net));
    $("saving").classList.toggle("loss", s.net < 0);
    const faq = 3600 - t, bills = 1000 + t;
    $("faqBar").style.width = faq * 10 / 8000 + "%";
    $("billBar").style.width = bills * 500 / 8000 + "%";
    $("mix").setAttribute("aria-valuetext", t + " additional billing failures, " + t + " fewer FAQ failures");
    set("mixMath", `$120,000 + ${number(faq)} × $10 + ${number(bills)} × $500 = ${dollars(s.newTotal)}. Moving 172 failures is enough to make this option cost more than today. Each move adds $500 − $10 = $490.`);
    set("mixStress", `If the two recovery prices vary independently by ±50%, monthly savings range from ${dollars(s.lowNet)} to ${dollars(s.highNet)}. In this stress test a loss becomes possible at 111 moves.`);
  }

  function estimate() {
    const input = read();
    const s = SwitchMath.quick(input);
    ArciFields.markAll(Object.fromEntries(["volume", "failure", "current", "candidate"].map(key => [key, $("q-" + key)])), s.faults || []);
    $("worksheet").disabled = !!s.error;
    const box = $("q-result");
    if (s.error) { box.textContent = s.error; return; }
    const heading = document.createElement("strong");
    const detail = document.createElement("p");
    if (s.positive) {
      heading.textContent = s.first === null ? "No loss within this volume" :
        number(s.first) + (s.first === 1 ? " extra failure" : " extra failures");
      const loss = number(s.loss, 8);
      const limit = s.first === null ? "Even one extra failure per request would not exceed the price saving." :
        "This is the first whole count that costs more than the price saving.";
      const exact = s.tie === null ? "" : " At " + number(s.tie) + " you break even.";
      detail.textContent = `${limit}${exact} Price savings alone are ${money(input.unit, s.discount, true)} per month. ${s.loss > 100 ? "The switch saves money even if every request fails." : `The break-even drop in success is about ${loss} percentage point${loss === "1" ? "" : "s"}.`}`;
    } else {
      heading.textContent = "No price saving";
      detail.textContent = s.discount === 0 ? "At equal prices, one additional failure costs more." :
        "Even at equal quality, the new price adds " + money(input.unit, -s.discount, true) + " a month. Check whether quality gains cover it.";
    }
    box.replaceChildren(heading, detail);
  }
  function reset() {
    for (const input of $("quick").querySelectorAll("input")) input.value = input.defaultValue;
    $("q-unit").selectedIndex = 0;
    estimate();
  }
  function init(actions) {
    $("mix").oninput = render;
    for (const button of document.querySelectorAll("[data-shift]")) button.onclick = () => {
      $("mix").value = button.dataset.shift;
      render();
    };
    $("quick").oninput = $("q-unit").onchange = estimate;
    $("q-reset").onclick = reset;
    const open = input => {
      actions.enter(input);
      if (input !== "import") reset();
    };
    $("worksheet").onclick = () => open(read());
    $("siteImport").onclick = () => open("import");
    $("reprice").onclick = () => open("terminal");
    $("printSample").onclick = () => window.print();
    render();
    reset();
  }
  return {init, reset};
})();
