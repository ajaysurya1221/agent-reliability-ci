const $ = (id) => document.getElementById(id),
  rad = (d) => (d * Math.PI) / 180;
// Going back to this page, or loading it again, brings back the choices and the edited parts of the command.
const kept = history.state?.arci,
  SIZE = ["tasks", "rate", "drop", "rounds"],
  PICK = ["tool", "what"],
  values = (ids) => ids.map((id) => $(id).value),
  keep = () => {
    try {
      history.replaceState({arci: {mine: MINE, size: values(SIZE), pick: values(PICK)}}, "");
    } catch {} // Safari refuses after 100 changes in half a minute
  };
// A link inside the page makes a new entry in the history. It takes the choices along.
addEventListener("hashchange", keep);

// ---------- one quiet line for a screen reader: the last news, a moment after the last change
let telling;
function tell(text, wait = 900) {
  clearTimeout(telling);
  telling = setTimeout(() => ($("news").textContent = text), wait);
}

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
const pen = document.createElement("canvas").getContext("2d"),
  fit = () => {
    for (const id of PICK) {
      const t = $(id),
        c = getComputedStyle(t);
      pen.font = `${c.fontWeight} 100px ${c.fontFamily}`;
      t.style.width = (pen.measureText(t.value).width / 100 + 0.8 - t.value.length * 0.012).toFixed(2) + "em"; // the font size of any screen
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
  more();
  const spot = $("what").value !== "model" && $("tool").value === "promptfoo" ? "cfg" : HERE[$("tool").value];
  $("here").innerHTML = `<span data-v="${spot}">${esc(MINE[spot])}</span>`;
  // pytest and DeepEval write a broken judge into the report as a failed test.
  $("judge").hidden = !["pytest", "DeepEval"].includes($("tool").value);
  $("must").innerHTML = must.replace(/\[\[(\w+)\]\]/g, (_, k) => `<span data-v="${k}">${esc(MINE[k])}</span>`);
}
// The right edge fades while there is more of the command to see.
const more = () => $("cmd").classList.toggle("cut", $("cmd").scrollWidth - $("cmd").clientWidth - $("cmd").scrollLeft > 2);
$("cmd").addEventListener("scroll", more, {passive: true});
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
  for (const x of document.querySelectorAll(`[data-v="${k}"]`)) x.textContent = v;
  more();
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
    return `<b class="${say}">${d ? "Stop" : "Ship"}</b> in ${pct(S[say])} of 100 tries${rest.map((a) => `, ${a === other ? other : "can’t tell"} in ${left(a)}`).join("")}${S[say] / games > 0.5 ? `, after about ${k === 1 ? "1 round" : k + " rounds"} or ${Math.min((2 * r + 1) * n, Number(((2 * S.rounds + 1) * n).toPrecision(2))).toLocaleString("en")} task runs` : ""}.`;
  };
  if (!refused) {
    const worse = (d) => `${d} ${d === 1 ? "point" : "points"} worse`,
      cases = [["Nothing changed", chance(A, 0)], [worse(near), chance(M, near)], ...(fall > near ? [[worse(fall), chance(Z, fall)]] : [])];
    $("feas").innerHTML =
      (p > m ? "" : `<p><strong>This limit can never be broken.</strong> Your agent passes ${p} in 100, so it cannot lose more than ${m} points. Choose a smaller limit.</p>`) +
      `<p>We simulated this test ${games.toLocaleString("en")} times for each case. Each line in the picture is one try, and the numbers are rounds.</p>` +
      `<dl class="rows">${cases.map(([name, text]) => `<div><dt>${name}</dt><dd>${text}</dd></div>`).join("")}</dl>` +
      `<p>The closer the drop is to your limit, the more tasks or rounds you need. Real agents vary.</p>`;
    $("plan").setAttribute("aria-label", "Simulated tries with these numbers. " + cases.map(([name, text]) => `${name}: ${text.replace(/<[^>]+>/g, "")}`).join(" "));
  }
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
  for (const id of SIZE) {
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
  for (const id of SIZE) $(id).style.setProperty("--n", Math.max(1, $(id).value.length));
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
    `<b>At most ${(runs * n).toLocaleString("en")} task runs:</b> your ${n === 1 ? "one task" : n.toLocaleString("en") + " tasks"}, ${runs.toLocaleString("en")} times. ARCI runs them once to list them, then twice per round, and stops as soon as the answer is clear. ARCI is free, but your model provider may charge for each run.`;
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
// Just the picture and its text. The command stays as it is, because someone can be typing in it.
function redraw() {
  const [n, r, m, p] = [whole("tasks", 1, 5000), whole("rounds", 1, 500), whole("drop", 1, 50), whole("rate", 1, 100)];
  if (n && m && r && p && n * r <= 100000) preview(n, m, r, p);
}
for (const id of SIZE) for (const f of [keep, build]) $(id).addEventListener("input", f);
for (const id of PICK) for (const f of [keep, build]) $(id).addEventListener("change", f);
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
  $("share").onclick = () => navigator.share({title: "Set up a test with ARCI", url: location.origin + "/setup/"}).catch(() => {});
}

$("form").addEventListener("submit", (e) => e.preventDefault());

// ---------- the three answers, drawn flat
function stills() {
  const a = rad(15);
  for (const [n, l, reach] of [
    [1, 1, 0.62],
    [2, -1, 0.5],
    [3, 0, 1],
  ]) {
    const w = $("c" + n).clientWidth,
      h = $("c" + n).clientHeight,
      x = 30,
      y = h / 2,
      R = w - 58,
      at = (r, e) => `${(x + r * Math.cos(e)).toFixed(1)} ${(y - r * Math.sin(e)).toFixed(1)}`,
      dot = (r, e, size, look) => `<circle cx="${at(r, e).replace(" ", '" cy="')}" r="${size}" ${look}/>`;
    if (!w) continue;
    if (Scene) Scene.paint($("c" + n), {x, y, R, B: a, K: 5, done: 5, lean: l, glass: 0, rest: 0.1, hot: reach, edge: [-w * 0.1, w * 0.36]});
    const rings = [1, 2, 3, 4, 5].map((k) => R * Math.sqrt(k / 5)).map((d) => `M${at(d, a)}A${d.toFixed(1)} ${d.toFixed(1)} 0 0 1 ${at(d, -a)}`),
      line = Array.from({length: 61}, (_, i) => i / 60).map((t) => [R * reach * t, a * (l ? l * 1.13 * t ** 1.7 : Math.sin(t * 7) * 0.16 * t)]);
    $("s" + n).innerHTML =
      `<path class="ring" d="${rings.join("")}"/>` +
      [1, -1].map((s) => `<path class="rim" d="M${at(26, s * a)}L${at(R, s * a)}"/>`).join("") +
      `<path class="line" d="M${line.map((p) => at(...p)).join("L")}"/>` +
      dot(0, 0, 6.5, 'fill="var(--ink)"') +
      dot(...line.at(-1), 12, `class="end" fill="var(--${l > 0 ? "ship" : l < 0 ? "red" : "ink"})"`);
  }
}
// The drawings wait until the browser has time.
const idle = window.requestIdleCallback ? (f) => requestIdleCallback(f, {timeout: 1500}) : (f) => setTimeout(f, 120),
  // for the tests
  done = () => ($("plan").dataset.drawn = innerWidth + "x" + innerHeight);
if (kept?.size) SIZE.forEach((id, i) => ($(id).value = kept.size[i]));
if (kept?.pick) PICK.forEach((id, i) => ($(id).value = kept.pick[i]));
// The forecast is played in parts, so that a slow phone can answer a tap in between.
const chores = [stills, ...(build("first") ?? []), () => (redraw(), done())],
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
// After Back, the browser can fill in earlier choices when all of this has already run, and it does not say so.
const choices = () => values([...SIZE, ...PICK]).join();
const started = choices();
addEventListener("pageshow", (e) => {
  if (!e.persisted && choices() !== started) build(true);
});
// The address bar of a phone changes just the height of the window. Then the pictures stay as they are.
let timer,
  wide = innerWidth;
addEventListener("resize", () => {
  clearTimeout(timer);
  timer = setTimeout(() => {
    if (wide !== (wide = innerWidth)) {
      redraw();
      stills();
      more();
    }
    if (!chores.length) done(); // the first drawings say it themselves
  }, 80);
});
document.fonts?.ready.then(() => (fit(), more()));
window.arciReady?.();
