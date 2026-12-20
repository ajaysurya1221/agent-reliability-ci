// Presentation only. No access to evaluation files or private comparison state.
(() => {
  "use strict";
  const get = id => document.getElementById("journal-" + id);
  const opening = get("opening");
  const copy = opening.querySelector(".journal-copy");
  const original = copy.cloneNode(true);
  const consolePanel = opening.querySelector(".journal-console");
  const answers = Array.from(opening.querySelectorAll(".journal-outcome"));
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const button = get("next");
  const local = document.getElementById("local");
  const overview = document.getElementById("overview");
  const results = get("result");

  function scene(name, focus = true) {
    const ready = name === "ready";
    opening.dataset.scene = name;
    copy.replaceChildren(...(ready ? original.cloneNode(true) : get(name).content.cloneNode(true)).childNodes);
    opening.querySelector(".press-sheet strong").textContent = name === "limit" ? "INCONCLUSIVE" : "BLOCK";
    results.hidden = ready;
    consolePanel.hidden = !ready;
    answers.forEach((outcome,i) => { outcome.hidden = (name === "limit" ? 1 : 0) !== i; });
    for (const detail of opening.querySelectorAll("details")) detail.open = false;
    if (!focus) return;
    const target = ready ? button : get("title");
    if (!ready) target.tabIndex = -1;
    target.focus({preventScroll:true});
    // Keep the beginning of the story in view even if the user scrolled to the controls.
    if (opening.getBoundingClientRect().top < 0) opening.scrollIntoView({block:"start",behavior:"instant"});
  }

  opening.querySelector(".journal-actions").hidden = false;
  button.onclick = () => scene("block");
  get("alternate").onclick = () => scene("limit");
  get("restart").onclick = () => scene("ready");

  const dots = get("compare").querySelector(".journal-dots");
  const breakdown = get("breakdown");
  breakdown.hidden = false;
  breakdown.onclick = () => {
    dots.classList.add("unfolded");
    const map = overview.querySelector(".mapPanel");
    map.tabIndex = -1;
    map.focus({preventScroll:true});
    map.scrollIntoView({block:"center",behavior:reduced.matches ? "instant" : "smooth"});
    if (!reduced.matches) {
      overview.querySelectorAll("#map .tile").forEach((tile,index) => {
        tile.animate([{transform:"translateY(8px)",opacity:0.4},{transform:"none",opacity:1}],
          {duration:280,delay:Math.floor(index/8)*26,fill:"backwards"});
      });
    }
  };

  const rules = document.querySelector(".journal-rule");
  const group = rules.querySelector('[role="group"]');
  const options = [...group.querySelectorAll("button")];
  const meanings = [...rules.querySelectorAll("p")];
  function explain(index) {
    options.forEach((option,i) => {
      option.setAttribute("aria-pressed", String(i === index));
      meanings[i].hidden = i !== index;
    });
  }
  options.forEach((option,i) => { option.onclick = () => explain(i); });
  explain(0);
  group.hidden = false;

  const headline = document.getElementById("headline");
  function sync() {
    headline.setAttribute("aria-level", local.hidden ? "2" : "1");
    if (!local.hidden || overview.hidden) {
      if (opening.dataset.scene !== "ready") scene("ready",false);
      dots.classList.remove("unfolded");
      explain(0);
    }
  }
  const observer = new MutationObserver(sync);
  for (const panel of [local,overview]) observer.observe(panel,{attributeFilter:["hidden"]});
  sync();
})();
