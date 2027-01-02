// The field of all 51. The nearest dot to the mouse or the finger tells its story in one fixed line. The slider does the same
// for the keyboard. "One exam" lets one drawn exam of each version decide. No dot moves for that, just its colour changes.
const Field = (() => {
  const field = $("field"),
    clouds = [...field.querySelectorAll("svg")],
    dot = clouds.map((svg) => [...svg.querySelectorAll("circle")]),
    slide = $("f-slide"),
    ns = "http://www.w3.org/2000/svg",
    make = (svg, name, set) => {
      const e = document.createElementNS(ns, name);
      for (const [k, v] of Object.entries(set)) e.setAttribute(k, v);
      return svg.appendChild(e);
    },
    rings = clouds.map((svg) => make(svg, "circle", {class: "aim"}));
  let at = +slide.value - 1,
    yours = {}, // the dots that the visitor decided, with their numbers
    once = null; // the draw of "one exam": [old, new, says] of each dot
  const wrong = (i) => once && cases[i].right && once[i][2] !== cases[i].right;
  function text(i) {
    const c = cases[i],
      switched = c.models.length > 1,
      what = switched ? (c.models[0].includes("Terra") ? "A smaller and cheaper AI model" : "A cheaper AI model") : "New instructions";
    let then = {ship: `ARCI said ship, after ${many(c.old.length)}.`, stop: `ARCI said stop, after ${many(c.old.length)}.`, open: "ARCI could not tell after 20 exams."}[c.answer];
    if (c.answer === "open" && c.right === "stop") then += " So it did not catch this one.";
    if (!c.right) then += " Even 30 exams do not show whether that is over the limit.";
    if (once) then = `One exam, ${once[i][0]} and ${once[i][1]} of ${c.tasks} right, says ${once[i][2]}.` + (wrong(i) ? " That is wrong." : "");
    return {
      big: `${what}, ${c.tasks} tasks. ${upper(lost(c.loss))}. ${then}`,
      small: (yours[i] ? `You decided this one, as number ${yours[i]}. ` : "") + range(c) + " " + (switched ? `${c.models[0]} became ${c.models[1]}.` : `In our words: ${c.told}. Changed on ${c.date}, tested with ${c.models[0]}.`),
    };
  }
  function show(i) {
    at = i;
    slide.value = i + 1;
    const {big, small} = text(i);
    $("f-big").textContent = big;
    $("f-small").textContent = small;
    slide.setAttribute("aria-valuetext", yours[i] ? big + ` You decided this one, as number ${yours[i]}.` : big);
    rings.forEach((ring, k) => {
      const d = dot[k].find((e) => +e.dataset.i === i);
      for (const name of ["cx", "cy"]) ring.setAttribute(name, d.getAttribute(name));
      ring.setAttribute("r", +d.getAttribute("r") + (k ? 2.5 : 5));
    });
  }
  slide.oninput = () => show(slide.value - 1);
  // The dot next to the pointer.
  function point(e) {
    const k = clouds[0].getBoundingClientRect().width ? 0 : 1,
      box = clouds[k].getBoundingClientRect(),
      scale = clouds[k].viewBox.baseVal.width / box.width,
      x = (e.clientX - box.left) * scale,
      y = (e.clientY - box.top) * scale;
    let best = at,
      far = Infinity;
    for (const d of dot[k]) {
      const away = Math.hypot(d.getAttribute("cx") - x, (d.getAttribute("cy") - y) * (e.pointerType === "mouse" ? 1 : 0.35));
      if (away < far) [best, far] = [+d.dataset.i, away];
    }
    if (best !== at) show(best);
  }
  const area = field.querySelector(".cloud");
  area.addEventListener("pointermove", point);
  area.addEventListener("pointerdown", point);
  area.addEventListener("click", () => matchMedia("(hover: hover)").matches && slide.focus({preventScroll: true, focusVisible: false})); // now the arrow keys go on from this dot
  function colour() {
    for (const list of dot)
      for (const d of list) d.setAttribute("class", once ? once[+d.dataset.i][2] : cases[+d.dataset.i].answer);
    clouds.forEach((svg, k) => {
      svg.querySelector(".x")?.remove();
      const r = +dot[k][0].getAttribute("r") * 0.42;
      if (once)
        make(svg, "path", {
          class: "x",
          d: dot[k].filter((d) => wrong(+d.dataset.i)).map((d) => {
            const [x, y] = [+d.getAttribute("cx"), +d.getAttribute("cy")];
            return `M${x - r} ${y - r}l${2 * r} ${2 * r}m0 ${-2 * r}l${-2 * r} ${2 * r}`;
          }).join(""),
        });
      svg.append(rings[k]);
      // An empty ring needs a dark number, a filled dot a white one.
      for (const e of svg.querySelectorAll("text")) {
        e.classList.toggle("on-open", !once && cases[+e.dataset.i].answer === "open");
        e.style.display = wrong(+e.dataset.i) ? "none" : ""; // a cross takes its place
      }
    });
    const count = (says) => (once ? once.filter((o) => o[2] === says) : cases.filter((c) => c.answer === says)).length;
    $("f-ship").textContent = count("ship") + " times ship";
    $("f-stop").textContent = count("stop") + " times stop";
    const bad = once && cases.filter((_, i) => wrong(i)).length;
    $("f-said").textContent = once
      ? `One exam: ${bad} of the 47 clear cases wrong, 5 on average. ARCI: none wrong, and 8 left open.`
      : "How many exams are enough? In 22 of the 39, ARCI needed 6 or fewer. In the others, up to 20.";
    $("f-key").textContent = once ? "Its colour is what one exam says, and a cross means wrong." : "Its colour is ARCI’s answer, and an empty ring means can’t tell.";
    for (const b of field.querySelectorAll(".pick button")) b.setAttribute("aria-pressed", (b.dataset.by === "once") === !!once);
    $("f-again").style.visibility = once ? "" : "hidden";
    show(at);
  }
  const by = (one) => {
    once = one
      ? cases.map(({sides: [a, b], tasks}) => {
          const [x, y] = [a, b].map((v) => exams[v].passed[chance(30)]);
          return [x, y, ((x - y) / tasks) * 100 > LOSS ? "stop" : "ship"];
        })
      : null;
    colour();
    say($("f-said").textContent);
  };
  for (const b of field.querySelectorAll(".pick button")) b.onclick = () => by(b.dataset.by === "once");
  $("f-again").onclick = () => by(true);
  show(at);
  return {
    // The longest story decides how much room the line gets, so nothing below it moves.
    room() {
      const box = $("f-big").parentNode,
        was = [once, yours];
      yours = Object.fromEntries(FIVE.map(([i], k) => [i, k + 1]));
      box.style.minHeight = "";
      let high = 0;
      for (const way of [null, cases.map((c) => [c.tasks, c.tasks, "stop"])]) {
        once = way;
        cases.forEach((_, i) => {
          const {big, small} = text(i);
          $("f-big").textContent = big;
          $("f-small").textContent = small;
          high = Math.max(high, box.offsetHeight);
        });
      }
      [once, yours] = was;
      box.style.minHeight = high + "px";
      show(at);
    },
    // The dots that the visitor has decided carry their numbers.
    mine(number, i) {
      yours[i] = number;
      clouds.forEach((svg, k) => {
        const d = dot[k].find((e) => +e.dataset.i === i);
        if (k) make(svg, "circle", {class: "yours", cx: d.getAttribute("cx"), cy: d.getAttribute("cy"), r: +d.getAttribute("r") + 2});
        else make(svg, "text", {class: "yours", "data-i": i, x: d.getAttribute("cx"), y: +d.getAttribute("cy") + 5.5}).textContent = number;
      });
      colour();
      $("f-yours").hidden = false;
    },
  };
})();
