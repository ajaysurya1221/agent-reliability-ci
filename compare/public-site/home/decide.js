// "Now you decide": the visitor sees the exams that ARCI itself saw, in the same order, and answers. What is right comes
// from 30 other exams. Green means ship and red means stop. Neither ever means that the visitor was right or wrong.
const cases = STUDY.map(([models, told, date, tasks, answer, right, loss, low, high, a, b, old, next]) => {
  const count = (text) => [...text].map((c) => (c === "~" ? 52 : c.charCodeAt(0) - 40));
  return {models: models.map((i) => MODELS[i]), told, date, tasks, answer, right, loss, low, high, sides: [a, b], old: count(old), next: count(next)};
});
const exams = EXAMS.map(([tasks, text]) => ({tasks, passed: [...text].map((c) => (c === "~" ? 52 : c.charCodeAt(0) - 40))}));
const LOSS = 5, // allowed in the study, in 100 tasks
  WORD = {ship: "ship", stop: "stop", open: "can’t tell"},
  size = (loss) => Math.abs(loss).toFixed(1),
  many = (n) => n + (n === 1 ? " exam" : " exams"),
  lost = (loss) => (Math.abs(loss) < 0.05 ? "there was no difference" : loss > 0 ? `it made ${size(loss)} more mistakes in 100 tasks` : `it made ${size(loss)} fewer mistakes in 100 tasks`),
  upper = (text) => text[0].toUpperCase() + text.slice(1),
  chance = (n) => Math.floor((crypto.getRandomValues(new Uint32Array(1))[0] / 4294967296) * n),
  draw = (list, n) => {
    const left = [...list];
    return Array.from({length: n}, () => left.splice(chance(left.length), 1)[0]);
  };
// What the 30 other exams leave open, in words. One range ends just below the limit, and the table rounds that end onto it.
const end = (x) => (x === LOSS ? "just under 5" : size(x)),
  range = (c) =>
    c.low >= 0 ? `Probably ${end(c.low)} to ${end(c.high)} more.` : c.high <= 0 ? `Probably ${size(c.high)} to ${size(c.low)} fewer.` : `Probably between ${size(c.low)} fewer and ${size(c.high)} more.`;
// The line of five dots and the plot share this scale: 25 better on the left, 25 worse on the right, the limit at 60%.
const Game = (() => {
  const on = (loss) => 50 + loss * 2,
    box = $("game"),
    plot = $("g-plot");
  let picked = true,
    set = FIVE,
    n = 0,
    shown = 1,
    mine = [], // the answers so far: [answer, exams]
    left = [],
    over = false,
    asked = -1e4, // when the last question or answer came
    full = 0; // when the last exam came
  const HIDDEN = "What was changed? We tell you afterwards. Here, it would give the answer away.",
    others = cases.map((c, i) => i).filter((i) => cases[i].right && !FIVE.some(([f]) => f === i)),
    one = () => cases[set[n][0]],
    diff = (c, k) => ((c.old[k] - c.next[k]) / c.tasks) * 100,
    mean = (c, k) => c.old.slice(0, k).reduce((sum, _, i) => sum + diff(c, i), 0) / k;
  // Each exam is a small dot. Where one stands already, the next goes on top. A full pile goes on beside itself, on its
  // own side of the limit.
  function dots() {
    const c = one(),
      wide = plot.clientWidth,
      step = wide < 600 ? 10.5 : 17,
      stand = [];
    plot.querySelectorAll(".dot").forEach((e, k) => {
      const at = (on(diff(c, k)) / 100) * wide,
        line = 0.6 * wide;
      let x = at,
        up = 0;
      for (let side = 0; stand.some(([a, b]) => b === up && Math.abs(a - x) < step - 0.1); ) {
        if (++up < (wide < 600 ? 6 : 5)) continue;
        up = 0;
        do x = at + (++side % 2 ? 1 : -1) * Math.ceil(side / 2) * step;
        while (at < line ? x > line - step / 2 : x < line + step / 2);
      }
      stand.push([x, up]);
      e.style.left = x + "px";
      e.style.bottom = `calc(var(--floor) + ${up * step}px)`;
    });
  }
  function add(from, to, pause) {
    for (let k = from; k < to; k++) {
      const e = document.createElement("i");
      e.className = "dot";
      e.style.animationDelay = (k - from) * pause + "ms";
      plot.append(e);
    }
    dots();
  }
  const soFar = () => {
    const m = mean(one(), shown);
    return Math.abs(m) < 0.05 ? "So far: no difference." : `So far: ${size(m)} ${m > 0 ? "more" : "fewer"} mistakes in 100 tasks.`;
  };
  const none = () => shown === one().old.length,
    done = () => (!none() ? "" : shown < 20 ? " ARCI had its answer here, so there are no more exams. What do you say?" : " 20 exams were the most we allowed. What do you say?");
  function scores() {
    const c = one(),
      k = shown - 1;
    if (none()) full = performance.now();
    $("g-old").textContent = c.old[k];
    $("g-new").textContent = c.next[k];
    for (const e of box.querySelectorAll(".g-of")) e.textContent = ` of ${c.tasks} right`;
    $("g-exam").textContent = "Exam " + shown;
    $("g-far").textContent = soFar() + done();
    $("g-mean").style.left = on(mean(c, shown)) + "%";
    $("g-more").innerHTML = none() ? "<b>I can’t tell</b><span>leave it open</span>" : "<b>One more exam</b><span>I can’t tell yet</span>";
    $("g-all").style.visibility = shown > 2 && !none() ? "" : "hidden";
    plot.setAttribute("aria-label", `Exam ${shown}: old version ${c.old[k]}, new version ${c.next[k]} of ${c.tasks} right. ${soFar()} Our limit is 5.`);
  }
  function fresh() {
    box.dataset.view = "ask";
    box.dataset.right = "";
    over = false;
    shown = 1;
    for (const e of plot.querySelectorAll(".dot")) e.remove();
    $("g-no").textContent = `${n + 1} of 5` + (picked ? "" : ", drawn by chance");
    $("g-what").textContent = picked ? set[n][1] : HIDDEN;
    for (const id of ["ship", "more", "stop"]) {
      $("g-" + id).removeAttribute("aria-disabled");
      $("g-" + id).classList.remove("mine");
    }
    $("g-ship").lastChild.textContent = "use the new version";
    $("g-stop").lastChild.textContent = "keep the old one";
    $("g-more").classList.remove("go-on");
    add(0, 1, 0);
    scores();
  }
  const said = (who, answer, k, right) => `${who}: ${WORD[answer]}, after ${many(k)}. ${upper(verdict([answer, k, {right}]))}.`;
  function words(c, answer, k) {
    const after = picked ? set[n][2] : `In 30 other exams, ${lost(c.loss)}.` + (c.loss > 0.05 ? " We accept 5." : "");
    return {
      head: c.right === "ship" ? "Ship was right." : "Stop was right.",
      after,
      you: said("You", answer, k, c.right),
      arci: said("ARCI", c.answer, c.old.length, c.right),
      small: picked ? set[n][3] : c.told ? `Changed on ${c.date}, in our words: ${c.told}. Tested with ${c.models[0]}.` : `${c.models[0]} became ${c.models[1]}.`,
    };
  }
  function fill(w) {
    $("g-head").textContent = w.head;
    $("g-after").textContent = w.after;
    $("g-you").textContent = w.you;
    $("g-arci").textContent = w.arci;
    $("g-small").textContent = w.small;
  }
  function decide(answer) {
    const c = one(),
      k = shown,
      all = c.old.length,
      w = words(c, answer, k);
    mine.push([answer, k, c]);
    over = true;
    asked = performance.now();
    if (answer !== "open") {
      $("g-" + answer).classList.add("mine");
      $("g-" + answer).lastChild.textContent = "your answer";
    }
    for (const id of ["ship", "stop"]) $("g-" + id).setAttribute("aria-disabled", "true");
    fill(w);
    // ARCI's other exams fall in, then the 30 others appear, then the side of the right answer lights up.
    const pause = Math.min(70, 700 / Math.max(1, all - k));
    add(k, all, calm ? 0 : pause);
    $("g-mean").style.left = on(mean(c, all)) + "%";
    $("g-range").style.cssText = `left:${on(c.low)}%;width:${(c.high - c.low) * 2}%;--at:${((c.loss - c.low) / (c.high - c.low)) * 100}%`;
    const end = () => {
      asked = performance.now();
      box.dataset.view = "told";
      box.dataset.right = c.right;
      $("g-more").innerHTML = `<b>${n < 4 ? "Next one" : "See how you did"}</b><span>${n < 4 ? `${n + 2} of 5` : "you and ARCI"}</span>`;
      $("g-more").classList.add("go-on");
      $("g-all").style.visibility = "hidden";
      $("g-more").focus({preventScroll: true});
      plot.setAttribute("aria-label", `All ${many(all)}. In 30 other exams, ${lost(c.loss)}. ${range(c)} Our limit is 5.`);
      up($("g-more"));
      say([w.head, w.after, w.you, w.arci].join(" "));
      if (picked) Field.mine(mine.length, set[n][0]);
    };
    if (calm) end();
    else setTimeout(end, all > k ? 250 + (all - k) * pause : 120);
  }
  // New words that begin above the window come into it. After an answer, that is just for the keyboard and for a low window.
  const back = () => box.getBoundingClientRect().top < 0 && box.scrollIntoView({block: "start"}),
    up = (button) => (button.matches(":focus-visible") || innerHeight < 500) && $("g-head").getBoundingClientRect().top < 0 && back();
  const verdict = ([answer, , c]) => (answer === "open" ? "left open" : answer === c.right ? "right" : "wrong");
  function result() {
    const count = (what) => mine.filter((m) => verdict(m) === what).length,
      right = count("right"),
      arci = mine.map(([, , c]) => [c.answer, c.old.length, c]),
      sum = (list) => list.reduce((s, m) => s + m[1], 0),
      tell = (list) => ["right", "wrong", "left open"].map((what) => list.filter((m) => verdict(m) === what).length);
    const row = (list) => {
      const [r, w, o] = tell(list);
      return `${w || "none"} wrong, ${o || "none"} left open, ${many(sum(list))}`;
    };
    $("e-you").textContent = `You: ${right} of 5 right.`;
    $("e-you2").textContent = upper(row(mine)) + ".";
    $("e-arci").textContent = `ARCI: ${tell(arci)[0]} of 5 right, ${row(arci)}.`;
    $("e-rows").innerHTML = mine
      .map((m, i) => `<tr><th scope="row">${i + 1}</th><td>${m[2].old[0]} and ${m[2].next[0]} of ${m[2].tasks}</td>${[m, arci[i]].map((a) => `<td><b>${upper(verdict(a))}.</b><br>${upper(WORD[a[0]])}, after ${many(a[1])}</td>`).join("")}<td>${upper(m[2].right)}</td></tr>`)
      .join("");
    $("e-note").textContent = picked ? "We picked these five. In three of them, the first exam alone points to the wrong answer. That is more often than usual. How many are enough? ARCI needed between 2 and 16, and for number 5 even 20 were not enough. Nobody knows that beforehand, so ARCI looks again after each exam." : "Chance drew these five. Some draws have no version that loses too much.";
    $("g-five").textContent = picked ? "Five others, drawn by chance" : "Draw five others";
    box.style.minHeight = box.offsetHeight + "px";
    box.dataset.view = "end";
    box.dataset.right = "";
    $("g-five").focus({preventScroll: true});
    back();
    say([$("e-you").textContent, $("e-you2").textContent, $("e-arci").textContent, $("e-note").textContent].join(" "));
  }
  const ask = () => say(`${$("g-no").textContent}. ${$("g-what").textContent} ${plot.getAttribute("aria-label")}`);
  // A second tap that was meant for the last question must not answer the next one.
  const early = () => performance.now() - asked < 700;
  function more() {
    if (over) {
      if (early() || box.dataset.view !== "told") return;
      asked = performance.now();
      if (++n === 5) return result();
      fresh();
      return ask();
    }
    if (early()) return;
    // The same button now means “I can’t tell”. A fast second tap meant one more exam.
    if (none()) return performance.now() - full < 700 ? undefined : decide("open");
    add(shown, ++shown, 0);
    scores();
    say(plot.getAttribute("aria-label") + done());
  }
  for (const id of ["ship", "stop"]) $("g-" + id).onclick = () => !over && !early() && decide(id);
  $("g-more").onclick = more;
  $("g-all").onclick = () => {
    if (over) return;
    const from = shown,
      to = one().old.length;
    shown = to;
    add(from, to, calm ? 0 : Math.min(70, 900 / (to - from)));
    scores();
    say(plot.getAttribute("aria-label") + done());
    $("g-more").focus({preventScroll: true});
  };
  $("g-five").onclick = () => {
    picked = false;
    // Each of the other 42 clear cases has the same chance. None comes twice before all had their turn.
    const rest = draw(left, Math.min(5, left.length));
    left = left.filter((i) => !rest.includes(i));
    if (rest.length < 5) {
      const again = draw(others.filter((i) => !rest.includes(i)), 5 - rest.length);
      rest.push(...again);
      left = others.filter((i) => !again.includes(i));
    }
    set = rest.map((i) => [i]);
    mine = [];
    n = 0;
    asked = performance.now();
    fresh();
    $("g-more").focus({preventScroll: true});
    back();
    ask();
  };
  // The longest words decide how much room the answers get, so nothing moves later.
  function room() {
    const talk = $("g-talk"),
      keep = ["g-head", "g-after", "g-you", "g-arci", "g-small", "g-what", "g-far"].map((id) => [id, $(id).textContent]);
    talk.style.minHeight = "";
    // While the result of all five is there, the stage is hidden and has no height. So it comes back for a moment.
    const view = box.dataset.view;
    box.dataset.view = "ask";
    let high = 0;
    const was = [picked, set, n];
    $("g-far").textContent = "So far: 10.6 fewer mistakes in 100 tasks. ARCI had its answer here, so there are no more exams. What do you say?";
    for (const list of [FIVE, others.map((i) => [i])]) {
      picked = list === FIVE;
      set = list;
      for (n = 0; n < list.length; n++) {
        fill(words(one(), one().right, 20));
        $("g-what").textContent = picked ? set[n][1] : HIDDEN;
        high = Math.max(high, talk.offsetHeight);
      }
    }
    [picked, set, n] = was;
    box.dataset.view = view;
    box.style.minHeight = "";
    for (const [id, text] of keep) $(id).textContent = text;
    talk.style.minHeight = high + "px";
    if (n < 5) dots();
  }
  $("g-read").onclick = () => {
    const open = $("g-list").classList.toggle("open");
    $("g-read").setAttribute("aria-expanded", open);
    $("g-read").textContent = open ? "Hide the five answers" : "Read the five answers instead";
  };
  fresh();
  return {room};
})();
