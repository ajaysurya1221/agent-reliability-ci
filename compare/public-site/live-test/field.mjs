// The planned tests of the live test in three lanes. A dot stands at the loss that the full runs measured. So a green dot
// belongs on the green side of the limit and a red one on the red side, and a wrong answer shows without a word.

const limit = 10, to = 36, most = 30; // points lost. A larger loss stands at the right edge.
const lanes = [
  ["same", "Nothing was changed", "“Ship” is right. The thin line means: as good as before."],
  ["change", "The makers changed something", "We measured what is right."],
  ["worse", "We made it worse on purpose", "We measured by how much."]
];
const tones = {PASS:"ship", BLOCK:"stop", INCONCLUSIVE:"open", ERROR:"error"};
const tone = answer => tones[answer.verdict];
const many = (n, one, more) => n + " " + (n === 1 ? one : more);

// Each dot takes the free spot nearest to its place. A step to the side costs much more than a step up, so the dots pile up
// where they belong, and none crosses the limit.
function spots(answers, place, width, r, gap) {
  const dots = [], air = (2 * r + gap) ** 2, line = place(limit) * width, step = r / 4;
  for (const answer of [...answers].sort((a, b) => a.loss - b.loss)) {
    const x = place(answer.loss) * width, side = answer.right ? (answer.right === "PASS" ? -1 : 1) : Math.sign(x - line) || -1;
    let best;
    for (let dx = -14 * r; dx <= 14 * r; dx += step) for (let dy = -24 * r; dy <= 0; dy += step) {
      const cost = dx * dx * 30 + dy * dy, at = x + dx;
      if (best && cost >= best.cost || (at - line) * side < r + 3 || at < r + 2 || at > width - r - 2) continue;
      if (dots.every(dot => (dot.x - at) ** 2 + (dot.y - dy) ** 2 >= air)) best = {cost, x:at, y:dy, answer};
    }
    dots.push(best);
  }
  return dots;
}

const cross = (x, y, s) => `M${(x - s).toFixed(1)} ${(y - s).toFixed(1)}l${2 * s} ${2 * s}m0 ${-2 * s}l${-2 * s} ${2 * s}`, bar = (x, y, s) => `M${(x - s).toFixed(1)} ${y.toFixed(1)}h${2 * s}`;
// data-i is the place of the test in the list that the scripts use. The home page has the plain dots of one colour in one shape,
// which takes a tenth of the room: each "h0" draws a round end of a thick line.
function lane(answers, place, width, r, gap, name, light) {
  if (!answers.length) return "";
  const dots = spots(answers, place, width, r, gap), edge = r + 4, top = Math.min(...dots.map(dot => dot.y)) - edge, high = Math.max(...dots.map(dot => dot.y)) + edge - top, size = +(r * .4).toFixed(1);
  const look = answer => [...new Set([tone(answer), answer.state])].filter(name => name !== "right").join(" "), plain = light ? [...new Set(dots.map(({answer}) => look(answer)).filter(name => /^(ship|stop)( close)?$/.test(name)))] : [];
  return `<svg class="${name}" viewBox="0 0 ${width} ${high}" data-r="${r}">` + plain.map(name => {
    const own = dots.filter(({answer}) => look(answer) === name);
    return `<g class="${name}" data-i="${own.map(({answer}) => answer.i).join(" ")}"><path class="all" stroke-width="${2 * r}" d="${own.map(({x, y}) => `M${+x.toFixed(1)} ${+(y - top).toFixed(1)}h0`).join("")}"/></g>`;
  }).join("") + dots.filter(({answer}) => !plain.includes(look(answer))).map(({x, y, answer}) => `<g class="${look(answer)}" data-i="${answer.i}"><circle cx="${x.toFixed(1)}" cy="${(y - top).toFixed(1)}" r="${r}"/>` +
    (answer.state === "wrong" ? `<path d="${cross(x, y - top, size)}"/>` : answer.verdict === "ERROR" ? `<path d="${bar(x, y - top, size)}"/>` : "") + "</g>").join("") + "</svg>";
}

// All of them in one lane, for the link preview.
const start = answers => Math.min(-12, Math.floor(Math.min(...answers.map(answer => answer.loss))) - 3); // the picture begins left of the best new version
export function heap(tests, width, r, gap) {
  const from = start(tests), place = loss => (Math.min(loss, most + 2) - from) / (to - from);
  return {at:place(limit) * 100, svg:lane(tests.map((answer, i) => ({...answer, i})), place, width, r, gap, "wide", true)};
}

const count = answers => Object.entries({ship:["time ship", "times ship"], stop:["time stop", "times stop"], open:["time can’t tell yet", "times can’t tell yet"], error:["error", "errors"]})
  .map(([tint, text]) => [answers.filter(answer => tone(answer) === tint).length, text]).filter(([n]) => n).map(([n, text]) => many(n, ...text)).join(", ") || "no test";
export function field(tests, light = false) {
  const answers = tests.map((answer, i) => ({...answer, i}));
  const from = start(answers);
  const place = loss => (Math.min(loss, most + 2) - from) / (to - from), at = loss => `style="left:${(place(loss) * 100).toFixed(2)}%"`;
  const rows = lanes.map(([kind, title, note]) => ({title, note, own:answers.filter(answer => answer.kind === kind)}));
  const of = state => answers.filter(answer => answer.state === state).length, close = of("close"), wrong = of("wrong");
  const label = `${answers.length} dots, one for each test. ${rows.map(({title, own}) => `${title}: ${count(own)}.`).join(" ")} ` +
    `${wrong ? many(wrong, "answer is wrong", "answers are wrong") : "No answer is wrong"}.${close ? ` ${many(close, "test was", "tests were")} too close to our limit to judge.` : ""}`;
  const sign = (tint, path) => `<svg class="${tint}" viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="10"/><path d="${path}"/></svg>`;
  return `<div class="lanes" style="--at:${(place(limit) * 100).toFixed(2)}%;--zero:${(place(0) * 100).toFixed(2)}%" role="img" aria-label="${label}">
    <div class="lane-ends"><p><b class="ship">“Ship” is right here</b></p><p><b class="stop">“Stop” is right here</b></p></div>
${rows.map(({title, note, own}) => `    <div class="lane"><p><b>${title}</b><span>${note}</span></p><div class="lane-field">${lane(own, place, 1000, 11, 4, "wide", light)}${lane(own, place, 346, 6, 2.5, "slim", light)}</div></div>`).join("\n")}
    <div class="lane-scale"><span class="lane-far" style="left:0;translate:none">Better</span><span class="lane-far" ${at(0)}>The same</span><span class="lane-near">Better</span><span ${at(limit)}><b>Our limit:<br> 10 in 100 <i class="lane-far">tasks </i>lost</b></span><span class="lane-far" ${at(20)}>20 lost</span><span class="lane-far" ${at(most + 2)}>30 or more</span><span class="lane-near">Worse</span></div>
  </div>
  <p class="lane-key"><span><i class="ship"></i>ARCI said ship</span><span><i class="stop"></i>ARCI said stop</span>${answers.some(answer => answer.verdict === "INCONCLUSIVE") ? `<span><i class="open"></i>ARCI could not tell</span>` : ""}${answers.some(answer => answer.verdict === "ERROR") ? `<span>${sign("error", bar(10, 10, 4))}Broke off with an error</span>` : ""}${close ? "<span><i class=\"pale\"></i>Pale: too close to our limit to judge</span>" : ""}${wrong ? `<span>${sign("wrong", cross(10, 10, 3.5))}Wrong answer</span>` : ""}<span class="lane-note">Where dots would cover each other, they step aside a little.${light ? ` <span class="live-hint">Pick a dot to watch its test.</span>` : ""}</span></p>`;
}
