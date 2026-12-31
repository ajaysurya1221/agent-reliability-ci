const $ = (id) => document.getElementById(id);
const COND = [
  "A plain run. We added no fault.",
  "We made the first order lookup come back empty.",
  "We made the first order lookup fail once.",
  "We made the first order lookup time out.",
];
const decode = (rounds) => rounds.map((r) => [...r].map((c) => "-0+".indexOf(c) - 1)),
  RUNS = [decode(DATA.first), decode(DATA.again)],
  calm = matchMedia("(prefers-reduced-motion:reduce)").matches;
// Going back to this page brings back the recording and the edited parts of the command.
const kept = history.state?.arci,
  SIZE = ["tasks", "rate", "drop", "rounds"],
  keep = () => history.replaceState({arci: {run, mine: MINE, size: SIZE.map((id) => $(id).value)}}, "");
// A link inside the page makes a new entry in the history. It takes the choices along.
addEventListener("hashchange", keep);
let run = kept?.run ? 1 : 0,
  limit = 10,
  shown = Infinity,
  playing = 0,
  geo,
  line = [],
  result,
  B = 17,
  beam = 1,
  lean = 0,
  ran = 1,
  spot = 0,
  touch = false;

// ---------- one quiet line for a screen reader: the last news, a moment after the last change
let telling,
  asked = false;
function tell(text, wait = 900) {
  clearTimeout(telling);
  telling = setTimeout(() => ($("news").textContent = text), wait);
}

// ---------- the evidence line
const rad = (d) => (d * Math.PI) / 180,
  bend = (e) => {
    const a = Math.abs(e);
    return Math.sign(e) * rad(a <= 1 ? B * a : B + 8 * (1 - Math.exp(-(a - 1) * 1.3)));
  };
const at = (r, a) => (geo.down ? [geo.x - r * Math.sin(a), geo.y + r * Math.cos(a)] : [geo.x + r * Math.cos(a), geo.y - r * Math.sin(a)]);
const xy = (p) => p.map((v) => v.toFixed(1)).join(" "),
  far = (n) => geo.R * Math.sqrt(n / 480);
// Without a graphics chip, one picture of the light can take longer than a frame. Then a moving light gets fewer pictures,
// so that the page still answers. The last picture of a movement always comes.
let next = 0;
const light = (moving) => {
  const start = performance.now();
  if (!Scene || (moving && start < next)) return;
  Scene.paint($("light"), {
    x: geo.x,
    y: geo.y,
    R: geo.R,
    B: rad(B) * beam,
    K: 5,
    done: ran,
    lean,
    down: geo.down,
    hot: Math.sqrt((line.length - 1) / 480),
    calm: geo.down ? 0 : 118,
    edge: geo.down ? [geo.y - 30, geo.y + geo.R * 0.5] : [geo.x - geo.R * 0.3, geo.x + geo.R * 0.3],
  });
  const end = performance.now();
  next = end + Math.min(400, 4 * (end - start));
};
function layout() {
  const w = $("stage").clientWidth,
    h = $("stage").clientHeight,
    down = matchMedia("(max-width:73.6875em)").matches;
  B = down ? 20 : 17;
  if (down) {
    const R = Math.min((w / 2 - 10) / Math.sin(rad(B + 11)), h - 96);
    geo = {down, R, x: w / 2, y: 18};
  } else {
    const tall = h - $("dock").offsetHeight - 112,
      R = Math.min(w * 0.57, tall / 2 / 0.36);
    geo = {down, R, x: w - R - w * 0.02, y: 78 + tall / 2};
  }
  const word = (id, r, a, t, anchor) => {
    const [x, y] = at(r, rad(a));
    return `<text class="word" id="${id}" x="${x.toFixed(1)}" y="${y.toFixed(1)}" text-anchor="${anchor}" dominant-baseline="middle">${t}</text>`;
  };
  let o = "";
  for (const s of [1, -1]) {
    o += `<g id="${s > 0 ? "nu" : "nd"}" class="off">`;
    for (let k = 1; k <= 5; k++) {
      const [x, y] = at(far(96 * k) - 13, s * rad(B - (down ? (k === 1 ? 7.5 : 3.4) : k === 1 ? 3.4 : 2.2)));
      o += `<text class="num" x="${x.toFixed(1)}" y="${(y + (down ? 3 : s > 0 ? 9 : 2)).toFixed(1)}" text-anchor="${down ? "middle" : "end"}">${k === 1 ? "Round 1" : k}</text>`;
    }
    o += "</g>";
    o += `<path class="rim" d="M${xy(at(30, rad(B * s)))}L${xy(at(geo.R, rad(B * s)))}"/>`;
  }
  o += down
    ? word("w1", geo.R * 0.9, B + 9, "Ship", "middle") +
      word("w2", geo.R * 0.9, -B - 9, "Stop", "middle") +
      word("w3", geo.R + 38, 0, "Can’t tell yet", "middle")
    : word("w1", geo.R * 0.85, B + 4.6, "Ship", "middle") +
      word("w2", geo.R * 0.85, -B - 4.6, "Stop", "middle") +
      word("w3", geo.R - 22, 3.1, "Can’t tell yet", "end");
  $("fan").removeAttribute("viewBox");
  $("fan").innerHTML =
    o +
    `<circle id="halo" r="24"/><path id="trail"/><g id="misses"></g><circle id="origin" cx="${geo.x}" cy="${geo.y}" r="7" fill="var(--ink)"/><circle id="head" r="11"/><circle id="seek" r="13" visibility="hidden"/>`;
}
function compute() {
  result = Rule.decide(RUNS[run], limit);
  line = Rule.trail(RUNS[run].flat(), limit).slice(0, result.round * 96 + 1);
  $("fan").setAttribute("aria-valuemax", line.length - 1);
}
function draw() {
  const n = Math.min(shown, line.length - 1),
    done = n === line.length - 1,
    pts = [],
    miss = [],
    flat = RUNS[run].flat(),
    size = geo.down ? (run ? 2.4 : 3) : run ? 3.2 : 4;
  for (let i = 0; i <= n; i++) {
    const p = at(far(i), bend(line[i]));
    pts.push(xy(p));
    if (i && flat[i - 1] < 0) miss.push(`<circle class="miss" cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="${size}"/>`);
  }
  $("trail").setAttribute("d", "M" + pts.join("L"));
  $("misses").innerHTML = miss.join("");
  const [hx, hy] = at(far(n), bend(line[n])),
    a = done ? result.answer : "",
    tone = a === "ship" ? "var(--ship)" : a === "stop" ? "var(--red)" : "var(--ink)";
  for (const id of ["head", "halo"]) {
    $(id).setAttribute("cx", hx);
    $(id).setAttribute("cy", hy);
    $(id).setAttribute("fill", tone);
  }
  for (const [i, v] of [
    ["w1", "ship"],
    ["w2", "stop"],
    ["w3", "unclear"],
  ])
    $(i).classList.toggle("on", a === v);
  // A word that the end of the line would cover steps aside: outward on a phone, else to the right.
  for (const [i, out] of [
    ["w1", -1],
    ["w2", 1],
  ]) {
    const box = $(i).getBBox(),
      off = box.y + box.height / 2 - hy,
      room = box.height * 0.36 + 15,
      near = done && Math.abs(off) < room && hx > box.x - 15 && hx < box.x + box.width + 15;
    $(i).setAttribute("transform", near ? (geo.down ? `translate(0 ${out * room - off})` : `translate(${Math.min(hx + 19, $("stage").clientWidth - box.width - 1) - box.x} 0)`) : "");
  }
  const high = line[n] > 0.12;
  $("nu").classList.toggle("off", high);
  $("nd").classList.toggle("off", !high);
  ran = Math.max(1, Math.ceil(n / 96));
  glide(Math.max(-1, Math.min(1, line[n])));
  if (!spot) $("fan").setAttribute("aria-valuenow", n);
  if (done) say();
}
let gliding = 0;
function glide(to) {
  cancelAnimationFrame(gliding);
  if (calm || playing) {
    lean = to;
    light(playing);
    return;
  }
  const from = lean,
    t0 = performance.now(),
    go = (t) => {
      const x = Math.max(0, Math.min(1, (t - t0) / 420));
      lean = from + (to - from) * (1 - (1 - x) ** 3);
      light(x < 1);
      if (x < 1) gliding = requestAnimationFrame(go);
    };
  go(t0);
}
function say() {
  const k = result.round,
    all = 96 * k,
    lost = RUNS[run]
      .slice(0, k)
      .flat()
      .filter((d) => d < 0).length,
    gap = (lost / all) * 100,
    drop = gap >= 20 ? Math.round(gap) : gap.toFixed(1),
    a = result.answer,
    saw = `The old version passed all ${all} task runs, the new one ${all - lost} (${+(100 - drop).toFixed(1)}%)`;
  const big = {
    stop: "<i>Stop.</i> It is worse by more than you accept.",
    ship: "<i>Ship.</i> It is not worse by more than you accept.",
    unclear: "<i>Can’t tell yet.</i> The evidence is not clear.",
  }[a];
  const why =
    limit === 10
      ? a === "stop"
        ? `${saw}: a drop of ${drop} points, clear after one round.`
        : `${saw}: a drop of ${drop} points. That is too close to 10 to settle in five rounds.`
      : a === "unclear"
        ? run
          ? `With a limit of ${limit} points, five rounds would not have settled it.`
          : `With a limit of ${limit} points, one round would not have settled it. This recording has only one.`
        : `With a limit of ${limit} points, ARCI would have said ${a} after ${k === 1 ? "one round" : `round ${k}`}. ${saw}.`;
  if (asked) tell(`With a limit of ${limit} points: ${{ship: "ship", stop: "stop", unclear: "can’t tell yet"}[a]}.`);
  $("ans").dataset.a = a;
  if ($("big").innerHTML !== big) $("big").innerHTML = big;
  $("why").textContent = why;
}
function text() {
  $("lv").textContent = limit;
  $("limit").value = limit;
  $("limit").setAttribute("aria-valuetext", limit + " points");
  $("lnote").textContent =
    limit === 10
      ? "Move it and watch the answer. In a real test you choose it before you start. We chose 10."
      : "Moved to show the effect. For the real test we chose 10 before it ran.";
  $("about").textContent = run
    ? "A separate test after a reader’s question: the same agent and tasks, new seeds, five rounds. Here both models can try again after a wrong call."
    : "An order desk agent moved from Gemma 12B to a smaller AI model, Qwen 4B. Each did 24 tasks four times: once as usual, three times with a fault we added. One wrong tool call ended a task.";
  $("p0").setAttribute("aria-pressed", !run);
  $("p1").setAttribute("aria-pressed", !!run);
}
// The slider's track shows which answer each limit would have given on this recording.
const tracks = RUNS.map((r) => {
  const col = {stop: "#e8675f", unclear: "#e9eef0", ship: "#2bb8a3"},
    l = Array.from({length: 29}, (_, i) => col[Rule.decide(r, i + 2).answer]);
  return "linear-gradient(90deg," + l.map((c, i) => c + " " + ((i / 28) * 100).toFixed(1) + "%").join(",") + ")";
});
function refresh(animate) {
  cancelAnimationFrame(playing);
  playing = 0;
  compute();
  text();
  hide();
  $("limit").style.setProperty("--track", tracks[run]);
  if (!animate || calm) {
    shown = Infinity;
    beam = 1;
    draw();
    return;
  }
  // The answer stands there at once. The drawing then shows how the evidence led to it.
  say();
  const t0 = performance.now(),
    first = !$("trail").getAttribute("d"),
    total = line.length - 1,
    ms = 1000 + 160 * result.round,
    wait = first ? 320 : 0;
  const tick = (t) => {
    if (first) beam = 1 - (1 - Math.max(0, Math.min(1, (t - t0) / 900))) ** 3;
    shown = Math.max(0, Math.min(total, Math.round(((t - t0 - wait) / ms) * total)));
    playing = shown < total ? requestAnimationFrame(tick) : 0;
    draw();
    if (!playing) shown = Infinity;
  };
  playing = requestAnimationFrame(tick);
}
// ---------- point at a task run
function hide() {
  $("tip").hidden = true;
  $("seek").setAttribute("visibility", "hidden");
  $("fan").removeAttribute("aria-valuetext");
  if (spot) $("fan").setAttribute("aria-valuenow", Math.min(shown, line.length - 1));
  spot = 0;
}
function point(i) {
  const flat = RUNS[run].flat();
  i = Math.max(1, Math.min(line.length - 1, i));
  spot = i;
  const [x, y] = at(far(i), bend(line[i])),
    e = line[i],
    fail = flat[i - 1] < 0,
    share = Math.min(99, Math.round(Math.abs(e) * 100));
  $("seek").setAttribute("cx", x);
  $("seek").setAttribute("cy", y);
  $("seek").setAttribute("visibility", "visible");
  const way =
    share < 1
      ? "No evidence either way so far."
      : Math.abs(e) >= 1
        ? `Enough evidence to say ${e < 0 ? "stop" : "ship"}${i % 96 ? ", if it holds until the round ends" : ""}.`
        : `${share}% of the evidence needed to say ${e < 0 ? "stop" : "ship"}.`;
  $("tip").innerHTML =
    `<b>${DATA.ask[((i - 1) % 96) >> 2]}</b><span>Round ${Math.ceil(i / 96)}. ${fail ? "The old version passed, the new one failed." : "Both versions passed."} ${way}</span>${fail && !run ? '<button type="button" tabindex="-1">See the steps</button>' : ""}`;
  $("tip").hidden = false;
  $("tip").classList.toggle("tap", touch);
  const W = $("stage").clientWidth,
    tw = 276,
    th = $("tip").offsetHeight;
  // Under a finger the box goes to the other end of the picture, where it covers no neighbour of the dot. If the screen
  // does not show that end, it stands above or below the finger, or beside it on a phone held sideways.
  if (touch) {
    const from = 8 - $("stage").getBoundingClientRect().top,
      to = from + innerHeight - 16 - th,
      fits = ([left, top]) => top >= from && top <= to && left >= 8 && left + tw <= W - 8,
      mid = (W - tw) / 2,
      end = y < geo.y + geo.R * 0.55 ? $("dock").offsetTop - $("stage").offsetTop - th - 14 : 8,
      beside = [x > W / 2 ? x - tw - 34 : x + 34, Math.max(from, Math.min(to, y - th / 2))],
      [left, top] = [[mid, end], [mid, y - th - 34], [mid, y + 34], beside].find(fits) ?? [mid, Math.max(from, to)];
    $("tip").style.left = left + "px";
    $("tip").style.top = top + "px";
  }
  let tx = x + 22,
    ty = y - th - 18;
  if (tx + tw > W - 12) tx = x - tw - 22;
  if (tx < 12) tx = Math.max(12, Math.min(W - tw - 12, x - tw / 2));
  if (ty < 8) ty = y + 24;
  if (!touch) {
    $("tip").style.left = tx + "px";
    $("tip").style.top = ty + "px";
  }
  $("fan").setAttribute("aria-valuenow", i);
  $("fan").setAttribute("aria-valuetext", $("tip").querySelector("b").textContent + " " + $("tip").querySelector("span").textContent);
}
function nearest(ev, reach = 60) {
  const b = $("fan").getBoundingClientRect(),
    px = ev.clientX - b.left,
    py = ev.clientY - b.top;
  let best = 0,
    d = reach * reach;
  const flat = RUNS[run].flat();
  for (let i = 1; i < line.length; i++) {
    const [x, y] = at(far(i), bend(line[i])),
      q = ((x - px) ** 2 + (y - py) ** 2) * (flat[i - 1] < 0 ? 0.45 : 1);
    if (q < d) {
      d = q;
      best = i;
    }
  }
  return best;
}
const steps = () => {
  if (spot && !run && RUNS[0].flat()[spot - 1] < 0) {
    show(DATA.fails.findIndex((f) => f[0] === spot - 1));
    $("broke").scrollIntoView();
  }
};
// On the way from a dot to its box, the box keeps its text unless the pointer rests on another dot.
let met = 0,
  resting;
const settle = () => {
  clearTimeout(resting);
  met = 0;
};
$("fan").addEventListener("pointermove", (e) => {
  if (shown !== Infinity || e.pointerType === "touch") return;
  touch = false;
  const box = !$("tip").hidden && $("tip").getBoundingClientRect(),
    dot = $("seek").getBoundingClientRect(),
    within = box && e.clientX >= Math.min(box.left, dot.left) && e.clientX <= Math.max(box.right, dot.right) &&
      e.clientY >= Math.min(box.top, dot.top) && e.clientY <= Math.max(box.bottom, dot.bottom),
    i = nearest(e, within ? 9 : 60) || (within && spot);
  $("fan").style.cursor = i && !run && RUNS[0].flat()[i - 1] < 0 ? "pointer" : "";
  if (within && i !== spot) {
    if (i === met) return;
    settle();
    met = i;
    resting = setTimeout(() => point(i), 150);
    return;
  }
  settle();
  i ? point(i) : hide();
});
// The mouse may move on into the box, so the box waits a moment before it goes.
let leaving;
for (const e of [$("fan"), $("tip")]) {
  e.addEventListener("pointerleave", (e) => {
    settle();
    if (e.pointerType !== "touch") leaving = setTimeout(hide, 260);
  });
  e.addEventListener("pointerenter", () => clearTimeout(leaving));
}
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") hide();
});
$("fan").addEventListener("click", (e) => {
  if (shown !== Infinity) return;
  touch = e.pointerType === "touch";
  const i = (!touch && (nearest(e, 9) || spot)) || nearest(e); // with a mouse, the dot under it or the one whose box is open
  settle();
  if (!i) hide();
  else {
    point(i);
    if (!touch) steps();
  }
});
$("tip").addEventListener("click", steps);
document.addEventListener("pointerdown", (e) => {
  if (!$("stage").contains(e.target)) hide();
});
$("fan").addEventListener("keydown", (e) => {
  if (e.altKey || e.ctrlKey || e.metaKey) return;
  const k = {ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1, PageUp: 10, PageDown: -10}[e.key];
  if (k) {
    e.preventDefault();
    point((spot || (k > 0 ? 0 : line.length)) + k);
  } else if (e.key === "Home" || e.key === "End") {
    e.preventDefault();
    point(e.key === "Home" ? 1 : line.length - 1);
  } else if (e.key === "Enter" && spot && !run && RUNS[0].flat()[spot - 1] < 0) {
    steps();
    document.querySelector('#dots [aria-pressed="true"]').focus({preventScroll: true});
  }
});
$("limit").addEventListener("input", (e) => {
  limit = +e.target.value;
  asked = true;
  refresh(false);
});
$("p0").onclick = () => {
  run = 0;
  keep();
  asked = true;
  refresh(true);
};
$("p1").onclick = () => {
  run = 1;
  keep();
  asked = true;
  refresh(true);
};

// ---------- what broke
const money = (c) => "$" + (c / 100).toFixed(2),
  nb = (t) => t.replace(/(SKU|ORD)-\d+/g, '<span class="nb">$&</span>');
function words([tool, arg, ok, val, forced]) {
  if (tool === "lookup_order")
    return [
      `Looks up order ${arg[0]}`,
      forced
        ? ok
          ? "Comes back empty, as we planted it"
          : "Does not answer, as we planted it"
        : ok
          ? `Product ${val[0]}, paid ${money(val[1])}`
          : "Not found",
    ];
  if (tool === "check_stock") return [`Checks the stock of ${arg[0]}`, ok ? `${val} left` : `There is no product called ${arg[0]}`];
  if (tool === "issue_refund") return [`Refunds ${money(arg[1])}`, ok ? "Refunded" : "Refused: that is not what was paid"];
  return [`Adds the note “${arg[1]}”`, ok ? "Saved" : "Not saved"];
}
const call = ([tool, arg]) => `${tool}(${arg.map((a) => (typeof a === "string" ? `"${a}"` : a)).join(", ")})`;
const KIND = [
  ["used the wrong product code", "It used the order number where a product code belongs, and the tool refused."],
  ["tried to refund $0", "The lookup came back empty. It tried to refund $0 instead of looking again, and the tool refused."],
  ["wrote the letter N", "The lookup came back empty. It wrote the letter N where the number belongs."],
];
const kind = (f) => {
    const t = f[2].at(-1)[0];
    return t === "check_stock" ? 0 : t === "issue_refund" ? 1 : 2;
  },
  ORDER = [0, 1, 2].flatMap((g) => DATA.fails.map((f, k) => k).filter((k) => kind(DATA.fails[k]) === g));
$("dots").innerHTML = KIND.map(([t], g) => {
  const l = ORDER.filter((k) => kind(DATA.fails[k]) === g);
  return `<div><p>${l.length} ${t}</p><span>${l.map((k) => `<button type="button" data-k="${k}" aria-label="Failure ${ORDER.indexOf(k) + 1}, ${DATA.ask[DATA.fails[k][0] >> 2]}"></button>`).join("")}</span></div>`;
}).join("");
$("dots").onclick = (e) => {
  const b = e.target.closest("button");
  if (b) turn(0, +b.dataset.k);
};
// The 26 dots are one stop of the Tab key.
$("dots").onkeydown = (e) => {
  if (e.altKey || e.ctrlKey || e.metaKey) return; // the browser's own shortcuts, such as Back
  const at = ORDER.indexOf(which),
    to = {ArrowRight: at + 1, ArrowDown: at + 1, ArrowLeft: at - 1, ArrowUp: at - 1, Home: 0, End: 25}[e.key];
  if (to === undefined) return;
  e.preventDefault();
  turn(to - at);
  document.querySelector('#dots [aria-pressed="true"]').focus();
};
let which = 1;
function turn(d, k = ORDER[(ORDER.indexOf(which) + d + 26) % 26]) {
  show(k);
  tell(`${$("count").textContent}: ${$("ask").textContent} ${$("reason").textContent}`, 500);
}
// The recorded steps of one failure, as list items for the old and the new version.
function rows(k) {
  const [, o, n] = DATA.fails[k],
    why = KIND[kind(DATA.fails[k])][1],
    wide = Math.max(o.length, n.length + 1),
    list = (steps, bad) =>
      steps
        .map((s, j) => {
          const [a, b] = words(s),
            wrong = bad && j === steps.length - 1;
          return `<li class="${wrong ? "bad" : s[4] ? "forced" : ""}"><b>${nb(a)}</b><em>${nb(b)}</em><code>${call(s)}</code></li>`;
        })
        .join("");
  return {wide, html:[list(o), list(n, true) + `<li class="note" style="grid-column:span ${wide - n.length}">${why}</li>`]};
}
function fill(lists, k) {
  const {wide, html} = rows(k);
  lists.forEach((ol, i) => {
    ol.style.setProperty("--n", wide);
    ol.innerHTML = html[i];
  });
}
// Room for the longest failure, measured in a hidden copy, keeps the buttons in place between failures.
function reserve() {
  const runs = document.querySelector(".runs"),
    copy = runs.cloneNode(true);
  runs.style.removeProperty("--room");
  if (matchMedia("(max-width:73.6875em)").matches) return;
  for (const e of copy.querySelectorAll("[id]")) e.removeAttribute("id");
  copy.setAttribute("aria-hidden", "true");
  copy.style.cssText = `position:absolute;visibility:hidden;width:${runs.offsetWidth}px`;
  runs.parentNode.append(copy);
  const lists = [...copy.querySelectorAll("ol")];
  const most = Math.max(...ORDER.map((k) => (fill(lists, k), copy.offsetHeight)));
  copy.remove();
  runs.style.setProperty("--room", most + "px");
  join();
}
// Let both curves end where the two lines are.
function join() {
  const split = document.querySelector(".split"),
    box = split.getBoundingClientRect();
  if (!box.height) return;
  const [up, down] = [$("ol"), $("nl")].map((ol) => ol.getBoundingClientRect().top + 1 - box.top);
  split.style.setProperty("--up", up + "px");
  split.style.setProperty("--down", down - box.height / 2 + "px");
}
function show(k) {
  which = k;
  const [i, , , os, ns, finished] = DATA.fails[which];
  $("count").textContent = `Failure ${ORDER.indexOf(which) + 1} of 26`;
  $("ask").innerHTML = nb(`“${DATA.ask[i >> 2]}”`);
  $("cond").textContent = COND[i & 3];
  $("ot").textContent = `Passed in ${os} seconds`;
  $("nt").textContent = finished ? `Finished in ${ns} seconds with a wrong result` : `Failed after ${ns} seconds`;
  $("reason").textContent = KIND[kind(DATA.fails[which])][1];
  fill([$("ol"), $("nl")], which);
  join();
  for (const b of $("dots").querySelectorAll("button")) {
    b.setAttribute("aria-pressed", +b.dataset.k === which);
    b.tabIndex = +b.dataset.k === which ? 0 : -1;
  }
}
$("prev").onclick = () => turn(-1);
$("next").onclick = () => turn(1);

// ---------- your own test. [[key]] is a part of the command that the reader edits in place.
const MINE = {
  base: "main",
  mvar: "AGENT_MODEL",
  mold: "old-model",
  mnew: "new-model",
  tests: "tests/agent",
  dfile: "test_agent.py",
  cold: "old.yaml",
  cnew: "new.yaml",
  cfg: "promptfooconfig.yaml",
  ifile: "agent_suite.py",
  imodel: "NAME",
  script: "run_tests.py",
};
if (kept) Object.assign(MINE, kept.mine);
const LABEL = {
  base: "branch you started from",
  mvar: "variable your tests read",
  mold: "old model",
  mnew: "new model",
  tests: "folder with your tests",
  dfile: "your DeepEval test file",
  cold: "config with the old version",
  cnew: "config with the new version",
  cfg: "your promptfoo config",
  ifile: "your Inspect task file",
  imodel: "model name",
  script: "your test script",
};
const PF = "--no-cache --no-table --no-progress-bar --no-share -o {out}",
  here = (c) => `'${c}'`,
  IN = "python -m arci.inspect_launch --out {out} -- inspect eval [[ifile]]";
const HERE = {pytest: "tests", promptfoo: "cold", DeepEval: "dfile", "Inspect AI": "ifile", "my own script": "script"};
const RECIPE = "https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/docs/recipes/check-change.md",
  variable =
    "Your tests must use the model named in <b>[[mvar]]</b>. If they ignore it, both sides run the same agent and the answer means nothing.",
  // One command for both versions: ARCI copies the files as they are now and the version where the branch started.
  files = `ARCI compares your files as they are now with the version where your branch left <b>[[base]]</b>. Did you add a file? Use <code>git add</code> first. Do your tests need a file that Git ignores, such as <code>.env</code>? Add <code>--copy .env</code> to the command. <a href="${RECIPE}#check-your-branch-against-main">How it works</a>.`,
  side = ` Do you keep both prompts as two files? <a href="${RECIPE}#a-pytest-example">Compare those instead</a>.`,
  branch = (fmt, cmd, more = "") => ({prompt: [fmt, here(cmd), null, files + more + side], code: [fmt, here(cmd), null, files + more]});
const env = (fmt, cmd) => ({
  ...branch(fmt, cmd),
  model: [fmt, here(`env [[mvar]]=[[mold]] ${cmd}`), here(`env [[mvar]]=[[mnew]] ${cmd}`), variable],
});
const two = [
    "promptfoo",
    here(`promptfoo eval -c [[cold]] ${PF}`),
    here(`promptfoo eval -c [[cnew]] ${PF}`),
    "<b>[[cold]]</b> and <b>[[cnew]]</b> must differ in what you changed, and in nothing else. If they are the same, the answer means nothing.",
  ],
  own =
    "Your script must run the version it is told to, <b>old</b> or <b>new</b>, and write a CSV to the path given as the last argument, with the columns task_id and outcome (pass, fail or error). If it ignores the word, the answer means nothing.";
const TOOLS = {
  pytest: env("", "python -m pytest [[tests]] --junitxml={out}"),
  promptfoo: {
    ...branch("promptfoo", `promptfoo eval -c [[cfg]] ${PF}`, " If your agent uses npm packages, add <code>--copy node_modules</code>. If your prompt is inside <b>[[cfg]]</b>, add <code>--tests none</code>."),
    model: two,
  },
  DeepEval: env("junit", "deepeval test run [[dfile]] --junitxml={out}"),
  "Inspect AI": {
    ...branch("jsonl", `${IN} --model [[imodel]]`),
    model: ["jsonl", here(`${IN} --model [[mold]]`), here(`${IN} --model [[mnew]]`), "Give every sample an id. ARCI pairs the two versions by it."],
  },
  "my own script": {
    ...branch("csv", "python [[script]] {out}", " Your script writes a CSV to the path given as its argument, with the columns task_id and outcome (pass, fail or error). If the script is new, run <code>git add [[script]]</code> and add <code>--tests [[script]]</code> to the command."),
    model: ["csv", here("python [[script]] old {out}"), here("python [[script]] new {out}"), own],
  },
};
$("tool").innerHTML = Object.keys(TOOLS)
  .map((t) => `<option>${t}</option>`)
  .join("");
const pen = document.createElement("canvas").getContext("2d"),
  fit = () => {
    for (const id of ["tool", "what"]) {
      const t = $(id),
        c = getComputedStyle(t),
        z = parseFloat(c.fontSize);
      pen.font = `${c.fontWeight} ${z}px ${c.fontFamily}`;
      t.style.width = pen.measureText(t.value).width + z * 0.8 - t.value.length * z * 0.012 + "px";
    }
  };
const whole = (id, lo, hi) => {
    const v = +$(id).value;
    return $(id).value !== "" && Number.isInteger(v) && v >= lo && v <= hi ? v : null;
  },
  gcd = (a, b) => (b ? gcd(b, a % b) : a),
  esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;"),
  clean = (s) => s.replace(/[\s"'`$\\&;|<>]/g, "");
let parts = [];
const SMALL = $("small").textContent;
function command(m, r) {
  const [fmt, a, b, must] = TOOLS[$("tool").value][$("what").value],
    g = gcd(m, 100);
  const next = [
    `arci check-change${b ? "" : " --against [[base]]"}${fmt ? " --format " + fmt : ""} \\`,
    ...(b ? [`  --baseline ${a} \\`, `  --candidate ${b} \\`] : [`  --command ${a} \\`]),
    `  --margin ${m / g}/${100 / g} --max-rounds ${r}`,
  ];
  // Drawing the same command again would throw the reader out of the part they are typing in.
  if (next.join() === parts.join()) return;
  parts = next;
  // With a changed model the command passes a word and then the file, so the script reads both.
  $("small").textContent =
    $("what").value !== "model"
      ? SMALL
      : SMALL.replace("sys.argv[1]", "path")
          .replace("answer(question)", "answer(question, model)")
          .replace("# your own agent\n", '# your own agent\n\nmodels = {"old": "your-old-model", "new": "your-new-model"}\nmodel, path = models[sys.argv[1]], sys.argv[2]\n');
  const seen = {};
  $("cmd").innerHTML = parts
    .map(
      (l) =>
        `<div>${esc(l).replace(/\[\[(\w+)\]\]/g, (_, k) => {
          seen[k] = (seen[k] || 0) + 1;
          return `<input data-k="${k}"${MINE[k].trim() ? "" : ' class="void"'} value="${esc(MINE[k]).replace(/"/g, "&quot;")}" style="width:${Math.max(2, MINE[k].length)}ch" spellcheck="false" autocapitalize="off" autocomplete="off" aria-label="${LABEL[k]}${seen[k] > 1 ? ", new version" : ""}">`;
        })}</div>`,
    )
    .join("");
  const spot = $("what").value !== "model" && $("tool").value === "promptfoo" ? "cfg" : HERE[$("tool").value];
  $("here").innerHTML = `<span data-v="${spot}">${esc(MINE[spot])}</span>`;
  // pytest and DeepEval write a broken judge into the report as a failed test.
  $("judge").hidden = !["pytest", "DeepEval"].includes($("tool").value);
  $("must").innerHTML = must.replace(/\[\[(\w+)\]\]/g, (_, k) => `<span data-v="${k}">${esc(MINE[k])}</span>`);
}
$("cmd").addEventListener("input", (e) => {
  const k = e.target.dataset.k;
  if (!k) return;
  const v = clean(e.target.value);
  if (v !== e.target.value) e.target.value = v;
  MINE[k] = v;
  keep();
  for (const x of $("cmd").querySelectorAll(`[data-k="${k}"]`)) {
    if (x !== e.target) x.value = v;
    x.style.width = Math.max(2, v.length) + "ch";
    x.classList.toggle("void", !v.trim());
  }
  for (const x of $("setup").querySelectorAll(`[data-v="${k}"]`)) x.textContent = v;
  ready();
});
// ARCI refuses more than 100,000 pairs, and a size at which even two identical versions could not get a ship.
let refused = "";
function refuse(n, m, r) {
  if (n * r > 100000)
    return `ARCI refuses more than 100,000 pairs of runs. With ${n.toLocaleString("en")} tasks, use at most ${Math.floor(100000 / n).toLocaleString("en")} rounds.`;
  if (Rule.forecast(n, m, r, 0).answer === "ship") return "";
  const need = Rule.smallest(n, m);
  return need
    ? `ARCI refuses a test this small: even if both versions got the same grade every time, it could not say ship. Use ${need > 500 ? "" : `at least ${need} rounds, `}more tasks or a bigger drop.`
    : "ARCI refuses this test. Use more tasks or a bigger drop.";
}
const plain = () => parts.join("\n").replace(/\[\[(\w+)\]\]/g, (_, k) => MINE[k]);
let good = true;
const ready = () => {
  const filled = [...$("cmd").querySelectorAll("input")].every((x) => x.value.trim());
  $("copy").disabled = !good || !filled;
};
// A few tries that end the way all of them did: 3 of 8 with a stop if 34 of 100 had one.
function some(S, few) {
  const kinds = ["ship", "stop", "unclear"],
    all = S.ship + S.stop + S.unclear,
    parts = kinds.map((a) => (S[a] / all) * few),
    take = parts.map(Math.floor);
  for (let left = few - take[0] - take[1] - take[2]; left > 0; left--) {
    const i = parts.reduce((best, v, j) => (v - take[j] > parts[best] - take[best] ? j : best), 0);
    take[i]++;
  }
  return kinds.flatMap((a, i) => S.paths.filter((t) => t.answer === a).slice(0, take[i]));
}
// The same drawing, flat and small: a dozen possible tries for each case.
// The new version is as good as the old one, a little worse than the limit, or far worse.
const falls = (m, p) => [0, Math.min(p, Math.max(m + 1, Math.round(1.5 * m))), Math.min(p, 3 * m)],
  tries = (n, m, r, p) => (d) => Rule.simulate(n, m, r, p / 100, (p - d) / 100);
function preview(n, m, r, p) {
  $("plan").removeAttribute("viewBox");
  const W = $("pl").clientWidth,
    H = $("pl").clientHeight;
  if (!W) return;
  const X = 34,
    Y = H / 2,
    R = W - X - 26,
    b = Math.min(17, (Math.asin((H / 2 - 38) / R) * 180) / Math.PI),
    P = (k, e) => {
      const q = Math.abs(e),
        a = Math.sign(e) * rad(q < 1 ? b * q : b + 5 * (1 - Math.exp(1 - q))),
        d = R * Math.sqrt(k / r);
      return [X + d * Math.cos(a), Y - d * Math.sin(a)];
    },
    f = (q) => q.map((v) => v.toFixed(1)).join(" ");
  const [, near, fall] = falls(m, p),
    games = Rule.games(r),
    [A, M, Z] = falls(m, p).map(tries(n, m, r, p));
  if (Scene) Scene.paint($("pl"), {x: X, y: Y, R, B: rad(b), K: 1, done: 1, lean: 0, glass: 0, rest: 0.34, hot: 0.5, edge: [-W * 0.1, W * 0.4]});
  let o = "";
  const every = Math.max(1, Math.round(r / 20));
  for (let k = every; k <= r; k += every) {
    const d = R * Math.sqrt(k / r),
      five = (k / every) % 5 === 0;
    o += `<path d="M${f(P(k, 1))}A${d} ${d} 0 0 1 ${f(P(k, -1))}" fill="none" stroke="var(--ink)" stroke-opacity="${five ? 0.3 : 0.11}"/>`;
    if (five || r < 5) {
      const [x, y] = P(k, -1);
      o += `<text class="num" x="${x.toFixed(1)}" y="${(y + 27).toFixed(1)}" text-anchor="middle">${k}</text>`;
    }
  }
  for (const s of [1, -1]) o += `<path class="rim" d="M${f(P(r * 0.002, s))}L${f(P(r, s))}"/>`;
  for (const S of [M, A, Z])
    for (const t of some(S, S === M ? 8 : 12)) {
      const [x, y] = P(t.round, t.path.at(-1)),
        col = t.answer === "ship" ? "var(--ship)" : t.answer === "stop" ? "var(--red)" : "var(--ink)";
      o += `<path d="M${t.path.map((e, k) => f(P(k, e))).join("L")}" fill="none" stroke="var(--ink)" stroke-opacity=".34" stroke-width="1.6" stroke-linejoin="round"/><circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="4.5" fill="${col}"/>`;
    }
  $("plan").innerHTML =
    o +
    `<circle cx="${X}" cy="${Y}" r="5.5" fill="var(--ink)"/><text class="lbl" x="${X - 8}" y="30">Ship</text><text class="lbl" x="${X - 8}" y="${H - 18}">Stop</text>`;
  const pct = (v) => {
    const x = (v / games) * 100;
    return x > 0 && x < 1 ? "under 1" : x > 99 && x < 100 ? "over 99" : String(Math.round(x));
  };
  const chance = (S, d) => {
    const say = d ? "stop" : "ship",
      other = d ? "ship" : "stop",
      rest = [other, "unclear"].filter((a) => S[a] / games >= 0.02),
      // two shares always add up to 100
      left = (a) => (S[say] + S[a] === games && /^\d+$/.test(pct(S[say])) ? 100 - pct(S[say]) : pct(S[a])),
      k = S.rounds < 2.95 ? +Math.max(1, S.rounds).toFixed(1) : Math.round(S.rounds);
    return `${say} in ${pct(S[say])} of 100 tries${rest.map((a) => `, ${a === other ? other : "no answer"} in ${left(a)}`).join("")}${S[say] / games > 0.5 ? `, after about ${k === 1 ? "1 round" : k + " rounds"} or ${Math.min((2 * r + 1) * n, Number(((2 * S.rounds + 1) * n).toPrecision(2))).toLocaleString("en")} task runs` : ""}`;
  };
  if (!refused)
    $("feas").innerHTML =
      (p > m ? "" : `<strong>This limit can never be broken.</strong> Your agent passes ${p} in 100, so it cannot lose more than ${m} points. Choose a smaller limit.<br>`) +
      `<b>What to expect:</b> we simulated this test ${games.toLocaleString("en")} times for each case. Each line in the picture is one try, and the numbers are rounds.<br><b>If nothing changed:</b> ${chance(A, 0)}.<br><b>If the pass rate fell by ${near} ${near === 1 ? "point" : "points"}:</b> ${chance(M, near)}.${fall > near ? `<br><b>If it fell by ${fall}:</b> ${chance(Z, fall)}.` : ""}<br>The closer the drop is to your limit, the more tasks or rounds you need. Real agents vary.`;
  $("plan").setAttribute("aria-label", "Simulated tries with these numbers. " + $("feas").textContent);
}
let later;
// Numbers that do not fit have no forecast. The one of the last numbers must not stay.
function noForecast() {
  $("feas").textContent = "The command is switched off until the numbers fit.";
  $("plan").innerHTML = "";
  $("plan").setAttribute("aria-label", "No forecast. " + $("feas").textContent);
}
// What is wrong stands right under the sentence, and the numbers it means are marked.
function fault(ids, text) {
  $("wrong").hidden = !text;
  $("wrong").textContent = text;
  for (const id of ["tasks", "rate", "drop", "rounds"]) {
    $(id).setAttribute("aria-invalid", ids.includes(id));
    if (ids.includes(id)) $(id).setAttribute("aria-describedby", "wrong");
    else $(id).removeAttribute("aria-describedby");
  }
  if (text) tell(text);
}
function build(now) {
  const n = whole("tasks", 1, 5000),
    m = whole("drop", 1, 50),
    r = whole("rounds", 1, 500),
    p = whole("rate", 1, 100);
  for (const id of ["tasks", "drop", "rounds", "rate"]) $(id).style.setProperty("--n", Math.max(1, $(id).value.length));
  good = !!(n && m && r && p);
  $("cmd").classList.toggle("stale", !good);
  fit();
  clearTimeout(later);
  if (!good) {
    ready();
    noForecast();
    $("cost").textContent = "";
    fault(
      Object.entries({tasks: n, rate: p, drop: m, rounds: r}).filter(([, v]) => v === null).map(([id]) => id),
      "Use whole numbers: 1 to 5,000 tasks, a pass rate of 1 to 100, a drop of 1 to 50 points, and 1 to 500 rounds.",
    );
    return;
  }
  command(m, r);
  ready();
  const runs = 2 * r + 1;
  $("cost").innerHTML =
    `<b>What it costs:</b> at most ${(runs * n).toLocaleString("en")} task runs: your ${n === 1 ? "one task" : n.toLocaleString("en") + " tasks"}, ${runs.toLocaleString("en")} times. ARCI runs them once to list them, then twice per round, and stops as soon as the answer is clear. ARCI is free, but your model provider may charge for each run.`;
  refused = refuse(n, m, r);
  fault(refused ? (n * r > 100000 ? ["tasks", "rounds"] : ["tasks", "drop", "rounds"]) : [], refused);
  if (refused) {
    good = false;
    ready();
    $("cmd").classList.add("stale");
    $("cost").textContent = "";
    $("feas").innerHTML = "The command is switched off until the numbers fit.";
    if (n * r > 100000) return noForecast();
  } else if (now instanceof Event) tell(`At most ${(runs * n).toLocaleString("en")} task runs.`);
  if (now === "first") return falls(m, p).map((d) => () => tries(n, m, r, p)(d));
  if (now === true) preview(n, m, r, p);
  else later = setTimeout(() => preview(n, m, r, p), 140);
}
for (const id of SIZE) for (const f of [keep, build]) $(id).addEventListener("input", f);
for (const id of ["tool", "what"]) $(id).addEventListener("change", build);
async function copy(b, t) {
  let done = false;
  try {
    await navigator.clipboard.writeText(t);
    done = true;
  } catch {
    // Selecting the command on the page would lose the parts that are input fields.
    const area = document.createElement("textarea");
    area.value = t;
    area.readOnly = true;
    area.setAttribute("aria-label", "Command to copy");
    area.style.cssText = "position:fixed;top:0;left:0;width:1px;height:1px;opacity:0;font-size:16px";
    document.body.append(area);
    area.select();
    done = document.execCommand("copy");
    if (done) {
      area.remove();
      b.focus({preventScroll: true});
    } else area.onblur = () => area.remove();
  }
  b.textContent = done ? "Copied" : "Press Ctrl+C";
  tell(b.textContent, 0);
  setTimeout(() => (b.textContent = "Copy"), 1800);
}
$("copy").onclick = () => copy($("copy"), plain());
for (const b of document.querySelectorAll("[data-copy]")) b.onclick = () => copy(b, $(b.dataset.copy).textContent);
if (navigator.share && matchMedia("(pointer:coarse)").matches) {
  $("share").hidden = false;
  $("share").onclick = () => navigator.share({title: "Set up a test with ARCI", url: location.origin + "/#setup"}).catch(() => {});
}

$("form").addEventListener("submit", (e) => e.preventDefault());

// ---------- the three answers, drawn flat
function stills() {
  const a = rad(15);
  for (const [id, l, reach] of [
    ["c1", 1, 0.62],
    ["c2", -1, 0.5],
    ["c3", 0, 1],
  ]) {
    const c = $(id),
      w = c.clientWidth,
      h = c.clientHeight,
      x = 30,
      R = w - 58;
    if (!w) continue;
    if (Scene) Scene.paint(c, {x, y: h / 2, R, B: a, K: 5, done: 5, lean: l, glass: 0, rest: 0.1, hot: reach, edge: [-w * 0.1, w * 0.36]});
    else {
      c.width = w;
      c.height = h;
    }
    const g = c.getContext("2d"),
      d = c.width / w,
      end = R * reach;
    g.save();
    g.scale(d, d);
    g.strokeStyle = "#0a223038";
    g.lineWidth = 1;
    for (let k = 1; k <= 5; k++) {
      g.beginPath();
      g.arc(x, h / 2, R * Math.sqrt(k / 5), -a, a);
      g.stroke();
    }
    g.fillStyle = "#0a223080";
    for (const s of [1, -1])
      for (let q = 26; q < R; q += 8) {
        g.beginPath();
        g.arc(x + q * Math.cos(a), h / 2 + s * q * Math.sin(a), 0.8, 0, 7);
        g.fill();
      }
    g.lineWidth = 4.5;
    g.lineCap = g.lineJoin = "round";
    g.strokeStyle = "#0a2230";
    g.beginPath();
    let p;
    for (let i = 0; i <= 60; i++) {
      const t = i / 60,
        e = l ? l * 1.13 * t ** 1.7 : Math.sin(t * 7) * 0.16 * t,
        r = end * t;
      p = [x + r * Math.cos(e * a), h / 2 - r * Math.sin(e * a)];
      g[i ? "lineTo" : "moveTo"](...p);
    }
    g.stroke();
    for (const [q, s, col] of [
      [[x, h / 2], 6.5, "#0a2230"],
      [p, 13.5, "#fff"],
      [p, 10, l > 0 ? "#007a66" : l < 0 ? "#d8323c" : "#0a2230"],
    ]) {
      g.fillStyle = col;
      g.beginPath();
      g.arc(...q, s, 0, 7);
      g.fill();
    }
    g.restore();
  }
}
// The first screen comes first. The drawings further down wait until the browser has time.
const idle = window.requestIdleCallback ? (f) => requestIdleCallback(f, {timeout: 1500}) : (f) => setTimeout(f, 120),
  // for the tests
  done = () => ($("stage").dataset.drawn = innerWidth + "x" + innerHeight);
layout();
refresh(true);
show(1);
reserve();
if (kept?.size) SIZE.forEach((id, i) => ($(id).value = kept.size[i]));
// The forecast is played in parts, so that a slow phone can answer a tap in between.
const chores = [stills, ...(build("first") ?? []), () => (build(true), done())],
  chore = () => (chores.shift()(), chores.length && idle(chore));
idle(chore);
// The Plan page hands its numbers over in the part of the address that never leaves the browser.
const handed = /^#own=(\d{1,4}),(\d{1,3}),(\d{1,2}),(\d{1,3})$/.exec(location.hash);
if (handed) {
  SIZE.forEach((id, i) => ($(id).value = handed[i + 1]));
  history.replaceState(null, "", "#own");
  keep();
  build(true);
  $("own").scrollIntoView();
}
// A link can lead to a closed line of help. Then it opens.
function unfold() {
  const e = document.getElementById(location.hash.slice(1));
  if (e && e.tagName === "DETAILS") {
    e.open = true;
    e.scrollIntoView();
  }
}
addEventListener("hashchange", unfold);
unfold();
// More room between letters or a larger text makes the first screen higher. Then the picture is drawn again.
let high = $("stage").clientHeight;
new ResizeObserver(() => {
  if (high === (high = $("stage").clientHeight)) return;
  layout();
  if (!playing) draw();
}).observe($("stage"));
// After Back, the browser can fill in earlier choices when all of this has already run, and it does not say so.
const choices = () => ["limit", "tasks", "rate", "drop", "rounds", "tool", "what"].map((id) => $(id).value).join();
const started = choices();
addEventListener("pageshow", (e) => {
  if (e.persisted || choices() === started) return;
  build(true);
  limit = +$("limit").value;
  refresh(false);
});
// Paper gets the finished answer, not a moment of the animation.
addEventListener("beforeprint", () => refresh(false));
let timer;
addEventListener("resize", () => {
  clearTimeout(timer);
  timer = setTimeout(() => {
    layout();
    reserve();
    build(true);
    stills();
    refresh(false);
    done();
  }, 80);
});
// Larger text changes the rows without a resize of the window.
if (window.ResizeObserver) {
  const watch = new ResizeObserver(join);
  for (const e of document.querySelectorAll(".runs, .runs h3")) watch.observe(e);
}
document.fonts &&
  document.fonts.ready.then(() => {
    fit();
    reserve();
    if (!playing) {
      layout();
      draw();
    }
  });
window.arciReady?.();
