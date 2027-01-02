// The tests answer to the mouse, a finger and the keyboard. A tap on a dot plays that test, draw by draw, from its record.
const $ = (id) => document.getElementById(id),
  calm = matchMedia("(prefers-reduced-motion: reduce)");
{
  const dots = [...document.querySelectorAll(".lane-field g")],
    see = $("w-see"),
    views = [Watch.wide, Watch.slim].map((size, k) => ({size, svg: see.querySelectorAll("svg")[k]})),
    slide = $("w-slide"),
    draw = $("w-draw");
  let at = 0, // the test that is shown
    shown = TESTS.map((_, i) => i), // the tests that fit the filter
    frame = 0,
    later = 0;
  const say = (text) => ($("w-news").textContent = text);

  function paint(n) {
    const test = TESTS[at];
    for (const {size, svg} of views) svg.innerHTML = Watch.picture(test, n, ...size);
    $("w-now").textContent = Watch.now(test, n);
    draw.value = n;
    draw.setAttribute("aria-valuetext", Watch.now(test, n));
  }
  const stop = () => {
    cancelAnimationFrame(frame);
    clearTimeout(later);
    frame = later = 0;
  };
  function play() {
    stop();
    const all = TESTS[at].draws.length,
      long = Math.min(1600, 500 + all * 14);
    if (calm.matches) return paint(all);
    let from;
    const step = (t) => {
      from ??= t;
      const n = Math.min(all, Math.floor(((t - from) / long) * all));
      paint(n);
      frame = n < all ? requestAnimationFrame(step) : 0;
    };
    frame = requestAnimationFrame(step);
  }
  function words(test) {
    const {said, truth, more, just} = Watch.story(test);
    $("w-name").innerHTML = test.name;
    const name = $("w-name").textContent;
    $("w-what").textContent = test.what;
    $("w-said").textContent = said;
    $("w-truth").innerHTML = truth + (more && ` <b>${more}</b>`);
    just.forEach((times, k) => ($(["w-new", "w-old"][k]).textContent = times));
    return `${name}. ${test.what} ${said} ${truth} ${more}`.trim();
  }
  function show(i) {
    stop();
    at = i;
    const text = words(TESTS[i]);
    draw.max = TESTS[i].draws.length;
    paint(TESTS[i].draws.length);
    slide.value = shown.indexOf(i) + 1;
    slide.setAttribute("aria-valuetext", text);
    // A ring with a white gap marks the dot of this test, on top of the others.
    for (const old of document.querySelectorAll(".lane-field .ring")) old.remove();
    for (const g of dots)
      if (g.classList.toggle("aim", +g.dataset.i === i)) {
        for (const name of ["ring air", "ring"]) {
          const c = g.firstChild.cloneNode();
          c.setAttribute("class", name);
          c.setAttribute("r", g.firstChild.getAttribute("r") * 1.5);
          g.parentNode.append(c);
        }
        g.parentNode.append(g);
      }
    return text;
  }
  // Brings the name, the answer and the picture of a test on the screen, or as much of it as fits. Says if it had to move.
  function into(behavior) {
    const watch = $("watch"),
      picture = see.getBoundingClientRect(),
      first = Math.min(picture.top, $("w-words").getBoundingClientRect().top),
      all = picture.bottom - first < innerHeight - 12,
      away = (all ? first : picture.top) < 0 || picture.bottom > innerHeight;
    if (away && watch.offsetHeight < innerHeight) watch.scrollIntoView({block: "nearest", behavior});
    else if (away && all) scrollBy({top: first - 12, behavior});
    else if (away) see.scrollIntoView({block: "center", behavior});
    return away;
  }
  const open = (i) => {
    const text = show(i);
    keep();
    // The test comes into view before it plays.
    const away = into(calm.matches ? "auto" : "smooth");
    if (away && !calm.matches) {
      paint(0);
      later = setTimeout(play, 450);
    } else play();
    say(text);
  };

  const SAID = {PASS: "ARCI said ship", BLOCK: "ARCI said stop", INCONCLUSIVE: "ARCI could not tell", ERROR: "It broke off with an error"};
  answering({
    tip: (i) => `${TESTS[i].name.replace(/<.*?>/g, "")}: ${SAID[TESTS[i].said]}. Click to watch.`,
    take: open,
    fits: (i) => shown.includes(i),
  });
  const keep = () => {
    try {
      history.replaceState(null, "", "#test-" + TESTS[at].id);
    } catch {} // a browser can refuse when somebody clicks very fast
  };
  slide.oninput = () => show(shown[slide.value - 1]);
  slide.onchange = keep;
  $("w-play").onclick = () => {
    play();
    say($("w-said").textContent);
  };
  // With less motion, a test stands there whole at once, so there is nothing to watch again.
  const again = () => ($("w-play").hidden = calm.matches);
  again();
  calm.addEventListener("change", again);
  const turn = (by) => open(shown[(shown.indexOf(at) + by + shown.length) % shown.length]);
  $("w-next").onclick = () => turn(1);
  $("w-before").onclick = () => turn(-1);

  // Go over the picture to see each draw.
  const scrub = (e) => {
    const k = views[0].svg.getBoundingClientRect().width ? 0 : 1,
      box = views[k].svg.getBoundingClientRect(),
      [w, , r] = views[k].size;
    stop();
    paint(Watch.near(TESTS[at], (e.clientX - box.left) / box.width, w, r));
  };
  see.addEventListener("pointermove", (e) => (e.pointerType === "mouse" ? !frame && !later && scrub(e) : scrub(e)));
  see.addEventListener("pointerdown", scrub);
  see.addEventListener("pointercancel", () => paint(TESTS[at].draws.length)); // the finger scrolls the page
  see.addEventListener("pointerleave", (e) => e.pointerType === "mouse" && !frame && !later && paint(TESTS[at].draws.length));
  draw.oninput = () => {
    stop();
    paint(+draw.value);
  };

  // The filter: one project or all, one AI model or all.
  const wanted = {project: "", model: ""};
  const buttons = [...document.querySelectorAll(".w-by button")];
  const fits = (test) => (!wanted.project || test.project === wanted.project) && (!wanted.model || test.model === wanted.model);
  function filter() {
    shown = TESTS.map((_, i) => i).filter((i) => fits(TESTS[i]));
    for (const b of buttons) {
      const {by, is} = b.dataset;
      b.setAttribute("aria-pressed", wanted[by] === is);
      // A choice that leaves no test cannot be made: the larger models ran one project.
      b.disabled = !TESTS.some((test) => (!is || test[by] === is) && (by === "project" ? !wanted.model || test.model === wanted.model : !wanted.project || test.project === wanted.project));
    }
    for (const g of dots) g.classList.toggle("off", !shown.includes(+g.dataset.i));
    const of = (state) => shown.filter((i) => TESTS[i].state === state).length,
      rest = [[of("wrong"), "wrong"], [of("open"), "can’t tell yet"], [of("error"), of("error") === 1 ? "error" : "errors"], [of("close"), "too close to judge"]].filter(([n]) => n).map(([n, word]) => `${n} ${word}`);
    $("w-count").textContent = `${shown.length} tests: ${[of("right") + " right", ...rest].join(", ")}.`;
    slide.max = shown.length;
    const gone = !shown.includes(at);
    show(gone ? shown[0] : at);
    // The address keeps up with a test that the filter takes away.
    if (gone && location.hash.startsWith("#test-")) keep();
  }
  for (const b of buttons)
    b.onclick = () => {
      wanted[b.dataset.by] = b.dataset.is;
      filter();
    };

  // The longest texts decide how much room they get, so nothing moves while someone goes through the tests.
  function room() {
    const boxes = [$("w-words"), $("w-now"), $("w-note")],
      high = [0, 0, 0];
    for (const box of boxes) box.style.minHeight = "";
    for (const test of TESTS) {
      words(test);
      boxes[1].textContent = Watch.now(test, test.draws.length);
      boxes.forEach((box, k) => (high[k] = Math.max(high[k], box.getBoundingClientRect().height)));
    }
    boxes.forEach((box, k) => (box.style.minHeight = high[k] + "px"));
    words(TESTS[at]);
    boxes[1].textContent = Watch.now(TESTS[at], +draw.value);
  }
  // An address with a test opens it. When somebody comes back to the page or loads it again, the page stays where it was.
  const linked = (stay) => {
    const i = TESTS.findIndex((test) => location.hash === "#test-" + test.id);
    if (i < 0) return;
    if (!shown.includes(i)) {
      wanted.project = wanted.model = "";
      filter();
    }
    const text = show(i);
    if (stay) return;
    into("instant");
    $("w-name").focus({preventScroll: true});
    say(text);
    play();
  };
  filter();
  room();
  linked(performance.getEntriesByType("navigation")[0]?.type !== "navigate");
  addEventListener("hashchange", () => linked());
  // A link to the test that the address already names changes no address.
  for (const a of document.querySelectorAll(".named a"))
    a.onclick = () => {
      if (a.hash === location.hash) linked();
    };
  let wide = innerWidth;
  addEventListener("resize", () => wide !== (wide = innerWidth) && room());
  document.fonts?.ready.then(room);
}
