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
// Going back to this page brings back the recording.
const keep = () => history.replaceState({arci: {run}}, "");
let run = history.state?.arci?.run ? 1 : 0,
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
const done = () => ($("stage").dataset.drawn = innerWidth + "x" + innerHeight); // for the tests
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
    calm: geo.down ? 0 : 84,
    edge: geo.down ? [geo.y - 30, geo.y + geo.R * 0.5] : [geo.x - geo.R * 0.3, geo.x + geo.R * 0.3],
  });
  const end = performance.now();
  next = end + Math.min(400, 4 * (end - start));
};
function layout() {
  const down = matchMedia("(max-width:73.6875em)").matches,
    w = $("stage").clientWidth,
    h = $(down ? "stage" : "run").clientHeight; // beside the text, the light goes on below the first screen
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
    return `<text class="word${id === "w3" ? " mid" : ""}" id="${id}" x="${x.toFixed(1)}" y="${y.toFixed(1)}" text-anchor="${anchor}" dominant-baseline="middle">${t}</text>`;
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
  $("fan").innerHTML =
    o +
    `<circle class="halo" id="halo" r="24"/><path class="trail" id="trail"/><g id="misses"></g><circle class="origin" id="origin" cx="${geo.x.toFixed(1)}" cy="${geo.y.toFixed(1)}" r="7" fill="var(--ink)"/><circle class="head" id="head" r="11"/><circle id="seek" r="13" visibility="hidden"/>`;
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
    pts.push(p);
    if (i && flat[i - 1] < 0) miss.push(`<circle class="miss" cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="${size}"/>`);
  }
  $("trail").setAttribute("d", "M" + pts.map(xy).join("L"));
  $("misses").innerHTML = miss.join("");
  const [hx, hy] = pts[n],
    a = done ? result.answer : "",
    tone = a === "ship" ? "var(--ship)" : a === "stop" ? "var(--red)" : "var(--ink)";
  for (const id of ["head", "halo"]) {
    $(id).setAttribute("cx", hx.toFixed(1));
    $(id).setAttribute("cy", hy.toFixed(1));
    $(id).setAttribute("fill", tone);
  }
  for (const [i, v] of [
    ["w1", "ship"],
    ["w2", "stop"],
    ["w3", "unclear"],
  ])
    $(i).classList.toggle("on", a === v);
  aside(pts);
  const high = line[n] > 0.12;
  $("nu").classList.toggle("off", high);
  $("nd").classList.toggle("off", !high);
  ran = Math.max(1, Math.ceil(n / 96));
  glide(Math.max(-1, Math.min(1, line[n])));
  if (!spot) $("fan").setAttribute("aria-valuenow", n);
  if (done) say();
}
// The words make room for the line, and they never leave the page's edge. The home page has the same rule.
function aside(pts) {
  const air = geo.down ? 10 : 16,
    edge = $("dock").offsetLeft + (geo.down ? 4 : 0),
    limit = {left: edge, right: $("stage").clientWidth - edge, top: geo.down ? 0 : 72, bottom: geo.down ? $("stage").clientHeight : $("dock").offsetTop - 4},
    [x, y] = pts.at(-1),
    hit = (box, dx, dy, near = air) =>
      pts.some(([px, py], n) => {
        const room = near + (n === pts.length - 1 ? 12 : 0);
        return px > box.x + dx - room && px < box.x + dx + box.width + room && py > box.y + dy - room && py < box.y + dy + box.height + room;
      }),
    inside = (box, dx, dy) => box.x + dx >= limit.left - 1 && box.x + dx + box.width <= limit.right + 1 && box.y + dy >= limit.top && box.y + dy + box.height <= limit.bottom;
  for (const id of ["w1", "w2", "w3"]) {
    const box = $(id).getBBox(),
      home = Math.min(0, limit.right - box.x - box.width) + Math.max(0, limit.left - box.x);
    let to = [home, 0];
    if (hit(box, home, 0)) {
      const over = pts.filter(([px]) => px > box.x + home - air && px < box.x + home + box.width + air).map((p) => p[1]),
        up = [home, Math.min(...over) - air - 13 - box.y - box.height],
        under = [home, Math.max(...over) + air + 13 - box.y],
        beside = [
          [x - air - 14 - box.x - box.width, 0],
          [x + air + 14 - box.x, 0],
        ],
        ways = id === "w3" ? (-up[1] < under[1] ? [up, under] : [under, up]) : geo.down ? [under, ...beside] : [...beside, id === "w1" ? up : under, id === "w1" ? under : up];
      to = ways.find((way) => inside(box, ...way) && !hit(box, ...way)) ?? ways.find((way) => inside(box, ...way)) ?? to;
    }
    $(id).style.transform = `translate(${to.map((v) => v.toFixed(1) + "px")})`;
  }
  // A number that the line runs into goes.
  for (const e of document.querySelectorAll("#fan .num")) e.style.opacity = hit(e.getBBox(), 0, 0, 4) ? 0 : "";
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
  $("lnote").innerHTML =
    limit === 10
      ? "<span class='act'>Move it and watch the answer. </span>In a real test you choose it before you start. We chose 10."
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
    done();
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
    if (first) beam = 1 - 0.5 * (1 - Math.max(0, Math.min(1, (t - t0) / 900))) ** 3; // it starts half open
    shown = Math.max(0, Math.min(total, Math.round(((t - t0 - wait) / ms) * total)));
    playing = shown < total ? requestAnimationFrame(tick) : 0;
    draw();
    if (playing) return;
    shown = Infinity;
    done();
  };
  if (first) $("light").animate?.({opacity: [0, 1]}, 300);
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

// Now the picture is one to walk along. Without this script it is just a picture.
for (const [name, value] of Object.entries({role: "slider", tabindex: 0, "aria-label": "Evidence, one task run at a time", "aria-valuemin": 0})) $("fan").setAttribute(name, value);
layout();
refresh(true);
show(1);
reserve();
// More room between letters or a larger text makes the first screen higher. Then the picture is drawn again.
let high = $("stage").clientHeight;
new ResizeObserver(() => {
  if (high === (high = $("stage").clientHeight)) return;
  layout();
  if (!playing) draw();
}).observe($("stage"));
// After Back, the browser can put the slider where it was when all of this has already run, and it does not say so.
addEventListener("pageshow", (e) => {
  if (e.persisted || +$("limit").value === limit) return;
  limit = +$("limit").value;
  refresh(false);
});
// Paper gets the finished answer, not a moment of the animation.
addEventListener("beforeprint", () => refresh(false));
let timer;
// A running drawing goes on in the new size. The address bar of a phone changes just the height of the window, and not the picture.
const size = () => innerWidth + "x" + $("stage").clientHeight;
let was = size();
addEventListener("resize", () => {
  clearTimeout(timer);
  timer = setTimeout(() => {
    if (was !== (was = size())) {
      hide();
      layout();
      reserve();
      if (!playing) draw();
    }
    if (!playing) done();
  }, 80);
});
// Larger text changes the rows without a resize of the window.
if (window.ResizeObserver) {
  const watch = new ResizeObserver(join);
  for (const e of document.querySelectorAll(".runs, .runs h3")) watch.observe(e);
}
document.fonts &&
  document.fonts.ready.then(() => {
    reserve();
    if (!playing) {
      layout();
      draw();
    }
  });
window.arciReady?.();
