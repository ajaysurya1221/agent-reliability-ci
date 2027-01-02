const $ = (id) => document.getElementById(id),
  calm = matchMedia("(prefers-reduced-motion:reduce)").matches,
  {TASKS, MOST, LIMIT} = Exam;
// One quiet line for a screen reader. Old news goes, so nobody meets it later.
let old;
const say = (text) => {
  clearTimeout(old);
  $("news").textContent = text;
  old = setTimeout(() => ($("news").textContent = ""), 12000);
};
// What the three choices say. `next` is the one that the main button offers after the answer.
const KINDS = {
  0: {what: "We changed nothing.", next: 6, go: "Now break 6 of the 20 tasks"},
  6: {what: "We broke 6 of the 20 tasks.", next: 2, go: "Now break just 2 of them"},
  2: {what: "We broke 2 of the 20 tasks.", next: 0, go: "Change nothing again"},
};
let kind = 0,
  exam = Exam.play(0, FIRST),
  seen = TASKS, // how many pairs of task runs are on the screen
  ended = false, // the answer is out
  asked = 0, // when the last answer came
  B = 17,
  beam = 1,
  lean = 0,
  glow = 1,
  flash = 1,
  geo,
  opening = false,
  run = 0;

// ---------- the picture: one ring is one exam, and the line is the evidence
const rad = (d) => (d * Math.PI) / 180,
  bend = (e) => {
    const a = Math.abs(e);
    return Math.sign(e) * rad(a <= 1 ? B * a : B + 9 * (1 - Math.exp(-(a - 1) * 1.6)));
  },
  at = (r, a) => (geo.down ? [geo.x - r * Math.sin(a), geo.y + r * Math.cos(a)] : [geo.x + r * Math.cos(a), geo.y - r * Math.sin(a)]),
  xy = (p) => p.map((v) => v.toFixed(1)).join(" "),
  far = (n) => geo.R * Math.sqrt(n / (MOST * TASKS)),
  // ARCI looks after each exam. An exam that decides nothing keeps the line between the borders, whatever happens inside it.
  evidence = (n) => {
    const t = n && exam.tests[Math.ceil(n / TASKS) - 1],
      e = n ? t.line[(n - 1) % TASKS] : 0;
    return n && Math.abs(t.line[TASKS - 1]) < 1 ? Math.max(-0.97, Math.min(0.97, e)) : e;
  },
  last = () => exam.tests.length * TASKS;
// Without a graphics chip, one picture of the light can take longer than a frame. Then a moving light gets fewer pictures,
// so that the page still answers. The last picture of a movement always comes.
let due = 0;
function light(moving) {
  const start = performance.now();
  if (!Scene || (moving && start < due)) return;
  Scene.paint($("light"), {
    x: geo.x,
    y: geo.y,
    R: geo.R,
    B: rad(B) * beam,
    K: MOST,
    done: Math.max(1, Math.ceil(seen / TASKS)),
    lean,
    down: geo.down,
    hot: 0.1 + 0.52 * glow,
    rest: 0.3,
    glass: flash,
    calm: geo.down ? 0 : 84,
    edge: geo.down ? [geo.y - 30, geo.y + geo.R * 0.5] : [geo.x - geo.R * 0.3, geo.x + geo.R * 0.3],
  });
  const end = performance.now();
  due = end + Math.min(400, 4 * (end - start));
}
function layout() {
  const w = $("stage").clientWidth,
    h = $("stage").clientHeight,
    down = matchMedia("(max-width:56.1875em)").matches,
    small = w < 600;
  B = down ? 20 : 17;
  if (down) {
    const y = small ? 12 : 16,
      R = Math.min((w / 2 - 8) / Math.sin(rad(B + 12)), h - y - (small ? 70 : 94)); // the answer in the middle stands between the tip and the panel
    geo = {down, small, R, x: w / 2, y};
  } else {
    const top = parseFloat(getComputedStyle($("run")).paddingTop),
      tall = $("dock").offsetTop - top,
      y = top + tall / 2,
      air = Math.max(w * 0.03, 44),
      // The line starts beside the words, never on them. The longest line under the answer counts, whichever one is there.
      size = parseFloat(getComputedStyle(document.documentElement).fontSize),
      words = [...document.querySelectorAll("#run h1, #why, .go, .what")].map((e) => e.getBoundingClientRect()),
      zero = $("stage").getBoundingClientRect(),
      beside = Math.max(0, ...words.filter((b) => b.top - zero.top < y + 2 * size && b.bottom - zero.top > y - 2 * size).map((b) => b.right - zero.left + size)),
      R = Math.min(w * 0.555, 1240, tall / 2 / 0.385, w - air - beside);
    geo = {down, small, tight: w < 45 * size, R, x: w - R - air, y};
  }
  // On a narrow phone, a word would leave the picture, so it moves in. Its width is measured once it is there.
  const word = (id, [x, y], text, more) =>
    `<g class="word" id="${id}"><text x="${x.toFixed(1)}" y="${y.toFixed(1)}"><tspan class="w">${text}</tspan>${small || geo.tight ? "" : `<tspan class="s" x="${x.toFixed(1)}" dy="1.5em">${more}</tspan>`}</text></g>`;
  const out = geo.R * (down ? 0.9 : 0.86),
    wide = B + (down ? 11 : 5.6);
  let o = "";
  for (const s of [1, -1]) o += `<path class="rim" d="M${xy(at(26, rad(B * s)))}L${xy(at(geo.R, rad(B * s)))}"/>`;
  for (const k of small ? [] : [1, MOST]) {
    const [x, y] = at(far(TASKS * k) - (down ? 4 : 30), -rad(B + (down ? (k === 1 ? 11 : 4) : k === 1 ? 5.5 : -1.7)));
    o += `<text class="num" id="n${k}" x="${x.toFixed(1)}" y="${y.toFixed(1)}">Exam ${k}</text>`;
  }
  const mid = at(geo.R - (down ? 0 : 74), 0);
  // On a small phone, the picture is low. There the words keep their distance from the dotted line, whatever its length.
  const side = (s) => {
    const [x, y] = at(out, s * rad(wide));
    return small ? [geo.x - s * Math.max(s * (geo.x - x), (y - geo.y + 19) * Math.tan(rad(B)) + 37), y] : [x, y];
  };
  o +=
    word("w1", side(1), "Ship", "use the new version") +
    word("w2", side(-1), "Stop", "keep the old one") +
    word("w3", down ? [mid[0], mid[1] + 30] : [mid[0], mid[1] - 26], "Can’t tell yet", "test more");
  $("fan").removeAttribute("viewBox");
  $("fan").innerHTML = o + `<circle id="halo" r="${small ? 18 : 24}"/><path id="trail"/><g id="misses"></g><circle id="origin" cx="${geo.x.toFixed(1)}" cy="${geo.y.toFixed(1)}" r="7" fill="var(--ink)"/><circle id="head" r="${small ? 9 : 11}"/>`;
  for (const id of ["w1", "w2"]) {
    const box = $(id).firstChild.getBBox(),
      shift = Math.max(0, 4 - box.x) - Math.max(0, box.x + box.width - w + 4);
    if (shift) for (const e of $(id).querySelectorAll("text, .s")) e.setAttribute("x", (+e.getAttribute("x") + shift).toFixed(1));
  }
}
function draw() {
  const pts = [],
    miss = [];
  for (let n = 0; n <= seen; n++) {
    const p = xy(at(far(n), bend(evidence(n))));
    pts.push(p);
    if (n) {
      const t = exam.tests[Math.ceil(n / TASKS) - 1],
        i = t.order[(n - 1) % TASKS];
      if (t.before[i] && !t.after[i]) miss.push(`<circle class="miss" cx="${p.replace(" ", '" cy="')}" r="${geo.small ? 3 : 4}"/>`);
    }
  }
  $("trail").setAttribute("d", "M" + pts.join("L"));
  $("misses").innerHTML = miss.join("");
  const [x, y] = at(far(seen), bend(evidence(seen))),
    a = ended ? exam.answer : "";
  for (const id of ["head", "halo"]) {
    $(id).setAttribute("cx", x.toFixed(1));
    $(id).setAttribute("cy", y.toFixed(1));
    $(id).setAttribute("fill", a === "ship" ? "var(--ship)" : a === "stop" ? "var(--red)" : "var(--ink)");
  }
  for (const [id, v] of [["w1", "ship"], ["w2", "stop"], ["w3", "unclear"]]) $(id).classList.toggle("on", a === v);
  aside();
}
// The words make room for the line and for each other, and they never leave the page's edge. A word that is in the way
// goes to the nearest free place. The numbers of the exams just go.
const places = [];
for (let x = -160; x <= 160; x += 8) for (let y = -96; y <= 96; y += 8) places.push([x, y]);
places.sort((a, b) => Math.hypot(...a) - Math.hypot(...b));
function aside() {
  const line = [],
    taken = [],
    air = geo.small ? 9 : 16,
    edge = $("dock").offsetLeft + (geo.down ? 4 : 0),
    wall = {left: edge, right: $("stage").clientWidth - edge, top: geo.down ? 4 : 72, bottom: geo.down ? $("stage").clientHeight - (geo.small ? 4 : 32) : $("dock").offsetTop - 6};
  for (let n = 0; n <= seen; n++) line.push([...at(far(n), bend(evidence(n))), n === seen ? air + 12 : air]);
  const box = (id) => {
      const {x, y, width, height} = $(id).getBBox();
      return [x, y + height * 0.12, x + width, y + height * 0.9];
    },
    free = ([l, t, r, b], dx, dy) =>
      line.every(([x, y, near]) => x < l + dx - near || x > r + dx + near || y < t + dy - near || y > b + dy + near) &&
      taken.every(([L, T, R, D]) => R + 6 < l + dx || L - 6 > r + dx || D + 2 < t + dy || T - 2 > b + dy),
    within = ([l, t, r, b], dx, dy) => l + dx >= wall.left && r + dx <= wall.right + 1 && t + dy >= wall.top && b + dy <= wall.bottom + 1;
  for (const id of geo.down ? ["w3", "w1", "w2"] : ["w1", "w2", "w3"]) {
    const b = box(id),
      home = Math.min(0, wall.right - b[2]) + Math.max(0, wall.left - b[0]),
      // On a phone, the middle word stands right below the tip, where the line cannot reach it.
      [dx, dy] = (geo.down && id === "w3" ? [0, 0] : free(b, home, 0) ? [0, 0] : places.find(([x, y]) => within(b, home + x, y) && free(b, home + x, y))) ?? [0, 0];
    taken.push([b[0] + home + dx, b[1] + dy, b[2] + home + dx, b[3] + dy]);
    $(id).style.transform = `translate(${(home + dx).toFixed(1)}px,${dy}px)`;
  }
  for (const id of ["n1", "n" + MOST]) if ($(id)) $(id).style.opacity = free(box(id), 0, 0) ? "" : 0;
}
// ---------- the score of the exam that runs
const dots = [$("old"), $("new")].map((e) => [...e.children]);
function score() {
  const k = Math.max(1, Math.ceil(seen / TASKS)),
    t = exam.tests[k - 1],
    done = seen - (k - 1) * TASKS,
    open = new Set(t.order.slice(0, done));
  [t.before, t.after].forEach((side, v) => {
    dots[v].forEach((e, i) => (e.className = !open.has(i) ? "not" : side[i] ? "" : "no"));
    $(v ? "new-n" : "old-n").textContent = side.filter((ok, i) => ok && open.has(i)).length;
  });
  $("now").textContent = `Exam ${k}. ${KINDS[kind].what}`;
}
const total = (side, k) => exam.tests.slice(0, k).reduce((sum, t) => sum + t[side].filter(Boolean).length, 0);
function why() {
  const k = exam.tests.length,
    sum = `After ${k} ${k === 1 ? "exam" : "exams together"}, it got ${total("after", k)} of ${k * TASKS} tasks right, the old one ${total("before", k)}.`;
  if (exam.answer === "ship") return `Use the new version. ${sum} That is not worse than we allow.`;
  if (exam.answer === "stop") return "Keep the old version, or repair the new one. " + sum;
  if (kind === 2) return `The new version is right at our limit. We allow ${MOST} exams here, and they cannot settle it. So ARCI does not guess.`;
  return `${MOST} exams did not settle it, so ARCI does not guess. Here, that happens in about 8 of 100 tries.`;
}
function tell(a, text) {
  const e = $("ans");
  if (e.textContent !== text) {
    e.classList.remove("in");
    void e.offsetWidth;
    e.textContent = text;
    e.classList.add("in");
  }
  e.dataset.a = a;
}
function answer() {
  ended = true;
  asked = performance.now();
  tell(exam.answer, {ship: "Ship it.", stop: "Yes. Stop.", unclear: "Can’t tell yet."}[exam.answer]);
  $("why").textContent = why();
  $("go").textContent = KINDS[kind].go;
  say($("ans").textContent + " " + $("why").textContent);
  $("fan").setAttribute("aria-label", `Picture: the line after ${exam.tests.length} exams. ` + $("ans").textContent);
}
const mix = (x) => 1 - (1 - Math.max(0, Math.min(1, x))) ** 3;
function finish() {
  cancelAnimationFrame(run);
  run = 0;
  seen = last();
  glow = flash = beam = 1;
  lean = {ship: 1, stop: -1, unclear: 0}[exam.answer];
  answer();
  score();
  draw();
  light();
}
// From `seen` on, one exam after the other. Then a moment of stillness, and the light turns.
function play() {
  if (calm) return finish();
  const first = seen / TASKS,
    k = exam.tests.length,
    each = k > 7 ? 330 : 430,
    rest = k > 7 ? 90 : 140,
    from = lean;
  ended = false;
  let t0 = performance.now(),
    turned = 0;
  const step = (t) => {
    const now = t - t0,
      at = Math.min(k - first, Math.max(0, now / (each + rest))),
      part = Math.min(1, ((at % 1) * (each + rest)) / each),
      n = at >= k - first ? last() : (first + Math.floor(at)) * TASKS + Math.round(part * TASKS);
    if (n !== seen) {
      seen = n;
      if (seen % TASKS === 0 && seen < last()) {
        const d = seen / TASKS;
        $("why").textContent = `After ${d === 1 ? "the first exam" : d + " exams together"}: the old version got ${total("before", d)} of ${d * TASKS} tasks right, the new one ${total("after", d)}.`;
      }
      score();
      draw();
    }
    flash = 1 + 0.5 * Math.max(0, 1 - (at % 1) * 3) * (at > 0.05 && seen < last() ? 1 : 0);
    if (seen < last()) {
      lean = from * (1 - mix(now / 400));
      glow = 0.55;
      light(true);
      run = requestAnimationFrame(step);
      return;
    }
    turned ||= t + 160;
    const x = (t - turned) / 1100;
    lean = {ship: 1, stop: -1, unclear: 0}[exam.answer] * mix(x);
    glow = 0.35 + 0.65 * mix(x);
    if (x > 0 && !ended) {
      answer();
      draw();
    }
    light(x < 1);
    run = x < 1 ? requestAnimationFrame(step) : 0;
    if (!run && stale) again();
  };
  run = requestAnimationFrame(step);
}
function start(what, seed) {
  cancelAnimationFrame(run);
  opening = false;
  beam = 1;
  kind = what;
  exam = Exam.play(kind, seed ?? crypto.getRandomValues(new Uint32Array(1))[0]);
  seen = lean = 0;
  settled();
  $("why").textContent = KINDS[kind].what + " Both versions take the first exam.";
  for (const b of document.querySelectorAll(".play button")) b.setAttribute("aria-pressed", +b.dataset.kind === kind);
  go();
}
function go() {
  tell("", "Not clear yet.");
  say("Both versions take the exams now. The answer comes in a few seconds.");
  $("go").textContent = "Show the answer now";
  play();
}
$("go").onclick = () => {
  if (opening) opened();
  // A second click that was meant for the running test must not throw its answer away.
  if (ended && performance.now() - asked < 700) return;
  if (run && !ended) return finish();
  if (ended) start(KINDS[kind].next);
  else go();
};
for (const b of document.querySelectorAll(".play button")) b.onclick = () => start(+b.dataset.kind);

// ---------- copy
async function copy(b, text, from) {
  const label = b.textContent;
  let done = false;
  try {
    await navigator.clipboard.writeText(text);
    done = true;
  } catch {
    if (from) {
      const range = document.createRange();
      range.selectNodeContents(from);
      getSelection().removeAllRanges();
      getSelection().addRange(range);
      done = document.execCommand("copy");
    }
  }
  if (b.dataset.busy) return done;
  b.dataset.busy = 1;
  b.textContent = done ? "Copied" : from ? "Press Ctrl+C" : "Your browser did not allow it";
  say(b.textContent);
  setTimeout(() => {
    b.textContent = label;
    delete b.dataset.busy;
  }, 1800);
  return done;
}
for (const b of document.querySelectorAll("[data-copy]")) b.onclick = () => copy(b, $(b.dataset.copy).textContent, $(b.dataset.copy));

// ---------- the first picture: the beam opens and the first exam plays once. Its result is in the page from the start.
const settled = () => ($("stage").dataset.drawn = innerWidth + "x" + innerHeight); // for the tests
function open() {
  layout();
  $("fan").style.visibility = "visible"; // turned the right way now
  draw();
  if (calm || document.hidden) {
    light();
    return settled();
  }
  const t0 = performance.now(),
    step = (t) => {
      beam = 0.5 + 0.5 * mix((t - t0) / 900);
      seen = Math.round(TASKS * Math.max(0, Math.min(1, (t - t0 - 260) / 900)));
      score();
      draw();
      light(t - t0 < 1160);
      if (t - t0 < 1160) run = requestAnimationFrame(step);
      else opened();
    };
  opening = true;
  beam = 0.5;
  $("light").animate?.({opacity: [0, 1]}, 300);
  run = requestAnimationFrame(step);
}
// The opening ends with the first exam, also when something interrupts it.
function opened() {
  cancelAnimationFrame(run);
  run = 0;
  opening = false;
  beam = 1;
  seen = TASKS;
  score();
  draw();
  light();
  settled();
}
let stale = false; // the window changed while a test ran
const halt = () => run && (opening ? opened() : finish());
open();
const again = () => {
  if (run) return void (stale = true);
  stale = false;
  layout();
  draw();
  light();
  settled();
};
let high = $("stage").clientHeight,
  timer;
new ResizeObserver(() => {
  if (high !== (high = $("stage").clientHeight)) again();
}).observe($("stage"));
// The address bar of a phone comes and goes, and then the picture stays as it is.
const size = () => innerWidth + "x" + $("stage").clientHeight;
let had = size();
addEventListener("resize", () => {
  clearTimeout(timer);
  timer = setTimeout(() => {
    if (had !== (had = size())) halt();
    again();
  }, 80);
});
addEventListener("beforeprint", halt);
document.fonts?.ready.then(again);
