// Tests what a visitor can do on the home page below its first screen: cross out, draw, decide, go through the dots, play
// the example and write the letter. Each part is used through its own buttons, and nothing around it may move.
import assert from "node:assert/strict";

// What the page says about a visitor who gives the same answer five times.
const WAYS = {ship:"You: 3 of 5 right.", stop:"You: 2 of 5 right.", open:"You: 0 of 5 right."};

const all = page => page.evaluate(async WAYS => {
  const $ = id => document.getElementById(id), shown = e => e.checkVisibility({visibilityProperty:true}), high = e => Math.round(e.getBoundingClientRect().height), faults = [];
  const expect = (ok, text) => ok || faults.push(text);
  const news = () => $("news").textContent;

  // The shop, in all 32 states. Each missing sentence spoils one answer, and two of them spoil none.
  const ticks = [...document.querySelectorAll("#sheet input")], shop = $("how"), tall = new Set();
  for (let state = 31; state >= 0; state--) {
    ticks.forEach((e, i) => { if (e.checked !== !!(state >> i & 1)) e.click(); });
    const answers = [...document.querySelectorAll(".ways > div")].filter(shown).map(e => e.innerText), bad = answers.filter(t => t.includes("Wrong.")).length;
    expect(answers.length === 3 && bad === [2, 3, 4].filter(i => !(state >> i & 1)).length, "Shop state " + state + ": " + bad + " wrong");
    expect(bad ? $("result").textContent.includes(["", "1 is wrong: ", "2 are wrong: ", "All 3 are wrong."][bad]) : $("result").textContent.startsWith("All 3 answers are right."), "Shop result " + state);
    expect(answers.every(t => /trouble|Thank you|nice day/.test(t) === !!(state >> 1 & 1)), "Shop, friendly words " + state);
    tall.add(high(shop));
  }
  expect(tall.size === 1, "The shop moves: " + [...tall]);
  $("back").click();
  expect(ticks.every(e => e.checked) && $("result").textContent === "All 3 answers are right." && news().startsWith("All 3 answers are right."), "Put all back");

  // The strip: the sentence counts the marks.
  for (let n = 0; n < 12; n++) {
    $("again").click();
    const count = kind => document.querySelectorAll("#strip ." + kind).length;
    expect($("drawn").textContent === `These 100: ${count("down")} worse, ${100 - count("down") - count("same")} better, ${count("same")} the same.` && news() === $("drawn").textContent, "Strip " + $("drawn").textContent);
  }

  // The game. A clock that can be put forward, because a second tap right after an answer does not count.
  const real = performance.now.bind(performance); let ahead = 0; performance.now = () => real() + ahead;
  const game = $("game"), before = high(game), plays = [];
  const click = id => { ahead += 1000; $(id).click(); };
  const check = what => {
    expect(high(game) === before, what + ": the stage moves from " + before + " to " + high(game));
    const words = [...game.querySelectorAll(".g-talk p")].filter(shown), low = Math.max(...words.map(e => e.getBoundingClientRect().bottom)), right = Math.max(...words.map(e => e.getBoundingClientRect().right));
    for (const e of game.querySelectorAll(".dot, .g-limit b")) { const box = e.getBoundingClientRect(); expect(box.top > low || box.left > right, what + ": a dot lies on the words"); expect(box.left >= 0 && box.right <= innerWidth, what + ": a dot leaves the page"); }
    const line = game.querySelector(".g-limit").getBoundingClientRect().left;
    expect(!game.dataset.right || (game.querySelector(".g-range").getBoundingClientRect().left > line) === (game.dataset.right === "stop"), what + ": the 30 exams stand on the wrong side");
  };
  const five = (answers, name) => {
    const seen = [];
    for (let n = 0; n < 5; n++) {
      const way = answers[n % answers.length];
      expect(game.dataset.view === "ask" && !game.dataset.right, name + ": a question comes without its answer");
      check(name + " " + (n + 1));
      if (n % 2) { click("g-more"); click("g-more"); }
      if ($("g-all").style.visibility !== "hidden") { $("g-all").click(); check(name + " all " + (n + 1)); }
      if (way === "open") { while (!$("g-more").textContent.startsWith("I can’t tell")) click("g-more"); click("g-more"); } else if (game.dataset.view === "ask") click("g-" + way);
      expect(game.dataset.view === "told" && $("g-head").textContent === (game.dataset.right === "ship" ? "Ship was right." : "Stop was right."), name + ": the answer " + (n + 1));
      expect($("g-head").textContent && news().startsWith($("g-head").textContent) && news().endsWith($("g-arci").textContent) && document.activeElement === $("g-more"), name + ": spoken, and the next button has the focus");
      check(name + " told " + (n + 1));
      seen.push([game.dataset.right, $("g-old").textContent, $("g-new").textContent, $("g-small").textContent, $("g-arci").textContent].join());
      $("g-more").click(); // too early
      expect(game.dataset.view === "told", name + ": a second tap right away skips the answer");
      click("g-more");
    }
    expect(game.dataset.view === "end", name + ": the end");
    return seen;
  };
  const first = five(["ship"], "ship");
  expect(first.map(s => s.split(",")[0]).join() === "stop,ship,ship,ship,stop", "The five cases");
  expect($("e-you").textContent === WAYS.ship && $("e-arci").textContent === "ARCI: 4 of 5 right, none wrong, 1 left open, 58 exams.", "The result: " + $("e-you").textContent + $("e-arci").textContent);
  expect(document.querySelectorAll("#field .wide text.yours").length === 5 && document.querySelectorAll("#field .slim .yours").length === 5 && !$("f-yours").hidden, "The five dots carry their numbers");
  // Each number stands on the dot of its own case, and it has another colour than the dot, whoever decides.
  const numbers = who => [...document.querySelectorAll("#field .wide text.yours")].forEach((e, k) => {
    const own = document.querySelector(`#field .wide circle[data-i="${e.dataset.i}"]`);
    $("f-slide").value = +e.dataset.i + 1;
    $("f-slide").dispatchEvent(new Event("input"));
    expect(e.textContent === String(k + 1) && e.getAttribute("x") === own.getAttribute("cx") && (who !== "ARCI" || $("f-big").textContent.match(/after (\d+) exam/)[1] === first[k].match(/ARCI: .*after (\d+) exam/)[1]) && $("f-small").textContent.startsWith(`You decided this one, as number ${k + 1}.`), "Number " + (k + 1) + " stands on another dot");
    expect(getComputedStyle(e).fill !== getComputedStyle(own).fill, `Number ${k + 1} has the colour of its dot: ${who}`);
  });
  numbers("ARCI");
  document.querySelector('[data-by="once"]').click();
  numbers("one exam");
  document.querySelector('[data-by="arci"]').click();
  // Chance draws from the other 42, and none comes twice before all had their turn.
  const drawn = [];
  for (let n = 0; n < 8; n++) { $("g-five").click(); drawn.push(...five([["stop"], ["open", "ship"]][n % 2], "draw " + n)); expect(/^ARCI: \d of 5 right, none wrong/.test($("e-arci").textContent), "ARCI was never wrong in these 47: " + $("e-arci").textContent); }
  expect(new Set(drawn).size === 40 && !drawn.some(s => first.includes(s)), "40 different cases, not " + new Set(drawn).size);
  performance.now = real;

  // The field of 51. Every dot has a story, by the slider and under a finger.
  const slide = $("f-slide"), field = $("field"), same = new Set(), stories = new Set();
  const go = i => { slide.value = i; slide.dispatchEvent(new Event("input")); same.add(high(field)); return $("f-big").textContent; };
  for (let i = 1; i <= 51; i++) stories.add(go(i) + $("f-small").textContent);
  expect(stories.size > 48, "Stories: " + stories.size);
  const svg = [...field.querySelectorAll("svg")].find(shown), dot = i => svg.querySelector(`circle[data-i="${i}"]`);
  for (const i of [0, 20, 50]) {
    const box = dot(i).getBoundingClientRect(), want = go(i + 1);
    go(7);
    field.querySelector(".cloud").dispatchEvent(new PointerEvent("pointerdown", {clientX:box.left + box.width / 2, clientY:box.top + box.height / 2, pointerType:"touch"}));
    expect($("f-big").textContent === want && slide.getAttribute("aria-valuetext").startsWith(want), "Touched dot " + i + ": " + $("f-big").textContent);
  }
  document.querySelector('[data-by="once"]').click();
  let sum = 0;
  for (let n = 0; n < 200; n++) {
    $("f-again").click();
    const wrong = +$("f-said").textContent.match(/^One exam: (\d+) of the 47/)[1], crosses = (svg.querySelector(".x").getAttribute("d").match(/M/g) ?? []).length;
    expect(wrong === crosses, wrong + " wrong, " + crosses + " crosses");
    sum += wrong;
  }
  expect(Math.abs(sum / 200 - 5.2) < .8, "One exam is wrong in " + sum / 200);
  expect(+$("f-ship").textContent.split(" ")[0] + +$("f-stop").textContent.split(" ")[0] === 51, "One exam always answers");
  same.add(high(field));
  document.querySelector('[data-by="arci"]').click();
  expect($("f-ship").textContent === "33 times ship" && $("f-stop").textContent === "6 times stop" && !svg.querySelector(".x"), "Back to ARCI");
  expect(same.size === 1, "The field moves: " + [...same]);

  // The recorded example, and the letter.
  $("play").click(); $("play").click();
  expect([...document.querySelectorAll("#lines li")].filter(shown).length === 5 && $("play").textContent === "Play it again" && news().startsWith("The answer is BLOCK"), "The example");
  for (const e of document.querySelectorAll(".asked summary")) e.click();
  await new Promise(done => setTimeout(done, 400));
  expect([...document.querySelectorAll(".asked p")].filter(shown).length === 7, "The seven reasons open");
  expect(document.documentElement.scrollWidth <= innerWidth, "The page scrolls sideways");
  return faults;
}, WAYS);

// The 51 dots as the page opens: every answer of ARCI stands on its own side of the limit.
export async function checkField(page) {
  assert.deepEqual(await page.evaluate(() => {
    const field = document.getElementById("field"), limit = field.querySelector(".cloud i").getBoundingClientRect().left, svg = [...field.querySelectorAll("svg")].filter(e => e.checkVisibility());
    const boxes = kind => [...svg[0].querySelectorAll(`circle[data-i].${kind}`)].map(e => e.getBoundingClientRect()), middle = box => box.left + box.width / 2;
    return {drawings:svg.length, dots:["ship", "stop", "open"].map(kind => boxes(kind).length), wrong:boxes("ship").filter(b => middle(b) >= limit).length + boxes("stop").filter(b => middle(b) <= limit).length,
      inside:["ship", "stop", "open"].flatMap(boxes).every(b => b.left >= 0 && b.right <= innerWidth), story:document.getElementById("f-big").textContent, start:document.querySelector(".go a").getAttribute("href")};
  }), {drawings:1, dots:[33, 6, 12], wrong:0, inside:true, start:"#proof", story:"A cheaper AI model, 12 tasks. It made 10.6 more mistakes in 100 tasks. ARCI could not tell after 20 exams. So it did not catch this one."});
}

// The page moves no part by itself here (reduced motion), so one call can use all of them.
export async function checkParts(page) {
  assert.deepEqual(await all(page), []);
  // The letter takes over what is chosen and typed, and the copy is spoken.
  await page.send("Browser.grantPermissions", {permissions:["clipboardReadWrite", "clipboardSanitizedWrite"]}).catch(() => {});
  const copied = await page.evaluate(async () => {
    const texts = [], write = navigator.clipboard?.writeText;
    Object.defineProperty(navigator, "clipboard", {configurable:true, value:{writeText:async text => { texts.push(text); }}});
    const $ = id => document.getElementById(id), wait = () => new Promise(done => setTimeout(done, 50));
    $("share").click(); await wait();
    const spoken = [$("share").textContent, $("news").textContent];
    $("l-many").value = "2"; $("l-many").dispatchEvent(new Event("change"));
    $("l-never").value = " deleting a customer. ";
    delete $("share").dataset.busy;
    $("share").click(); document.querySelector("[data-copy]").click(); await wait();
    // A browser that forbids copying: the letter is there to take by hand.
    navigator.clipboard.writeText = () => Promise.reject(Error("forbidden"));
    delete $("share").dataset.busy;
    const before = $("l-own").checkVisibility();
    $("share").click(); await wait();
    const own = [before, $("l-own").checkVisibility(), $("l-text").value === texts[1], document.activeElement === $("l-text"), $("l-text").selectionEnd === texts[1].length];
    return {texts, spoken, own, note:$("l-note").textContent, write:typeof write};
  });
  assert.deepEqual(copied.spoken, ["Copied", "Copied"]);
  assert.deepEqual(copied.own, [false, true, true, true, true]);
  assert.match(copied.texts[0], /^Hello, .*https:\/\/arcievals\.com\. .*\n\nUp to 5 more mistakes in 100 tasks are fine for me\.\n\nWhat do you need/);
  assert.match(copied.texts[1], /Up to 2 more mistakes in 100 tasks are fine for me\. This must never go wrong: deleting a customer\. Please test that on its own\.\n\nWhat/);
  assert.equal(copied.texts[2], "pip install agent-reliability-ci\narci check-change --example");
  assert.match(copied.note, /^Strict\./);
}

// What nearly everybody sees: the page with its movement. The clock is the real one here. `way` is the answer to each of the five cases.
export async function checkMotion(page, way) {
  for (const part of ["first screen", "case 1", "case 2", "case 3", "case 4", "case 5", "example"]) assert.deepEqual(await page.evaluate(async (part, way, ways) => {
    const faults = [], expect = (ok, what) => ok || faults.push(what), $ = id => document.getElementById(id), game = $("game"), sleep = ms => new Promise(done => setTimeout(done, ms));
    const until = async (test, what) => { for (const end = performance.now() + 8000; !test();) { if (performance.now() > end) return expect(false, "Too late: " + what); await sleep(20); } };
    if (part === "first screen") {
      // It stands still, before, during and after a test. The switch further down keeps its choice.
      const tops = () => ["go", "dock", "stage"].map(id => Math.round($(id).getBoundingClientRect().top + scrollY)).join();
      await until(() => $("stage").dataset.drawn, "the first picture");
      const before = tops(), moved = new Set();
      for (const broken of [0, 6]) {
        document.querySelector(`[data-kind="${broken}"]`).click();
        await until(() => { moved.add(tops()); return ended && !run; }, "the answer of the first screen");
        moved.add(tops());
    }
    expect([...moved].every(at => at === before), `The first screen moves from ${before} to ${[...moved].join(" and ")}`);
    expect(document.querySelectorAll('.field .pick [aria-pressed="true"][data-by="arci"]').length === 1, "The first screen changed the switch of the 51 dots");
    return faults;
    }
    if (part.startsWith("case")) {
      const n = part.at(-1) - 1;
      await sleep(720);
      expect(game.dataset.view === "ask" && $("g-far").textContent.startsWith("So far") && game.querySelectorAll(".dot").length === 1, `Case ${n + 1} starts with its first exam`);
      if (way === "open") { while (!$("g-more").textContent.startsWith("I can’t tell")) $("g-more").click(); $("g-more").click(); expect(game.dataset.view === "ask", "A fast second press is no answer"); await sleep(720); $("g-more").click(); }
      else $("g-" + way).click();
      $("g-all").click(); // in the way, while ARCI's other exams still fall in
      $("g-more").click();
      await until(() => game.dataset.view === "told", "answer " + (n + 1));
      $("g-more").click(); // that press was meant for the question
      await sleep(600);
      const exams = +$("g-arci").textContent.match(/after (\d+) exam/)[1];
      expect(game.dataset.view === "told" && $("g-head").textContent.endsWith("was right."), `Answer ${n + 1} stays`);
      expect(game.querySelectorAll(".dot").length === exams && [...game.querySelectorAll(".dot")].every(e => e.getBoundingClientRect().width), `Answer ${n + 1}: ${game.querySelectorAll(".dot").length} dots for ${exams} exams`);
      await sleep(150);
      $("g-more").click(); $("g-more").click(); // a double click
      return faults;
    }
    expect(game.dataset.view === "end" && $("e-you").textContent === ways[way], "The result: " + $("e-you").textContent);
    // The example plays line by line, and a second press shows all of it.
    const lines = () => document.querySelectorAll("#lines li.on").length;
    $("play").click();
    await sleep(700);
    expect(lines() > 0 && lines() < 5, "The example plays: " + lines());
    $("play").click();
    expect(lines() === 5 && $("play").textContent === "Play it again", "All of the example");
    return faults;
  }, part, way, WAYS), [], `With movement, ${way}, ${part}`);
}

// The buttons whose words cannot be read well in the colours that they have now.
export function paleButtons() {
  const light = color => color.match(/[\d.]+/g).slice(0, 3).map(v => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4).reduce((sum, v, i) => sum + v * [.2126, .7152, .0722][i], 0);
  const solid = color => !/^rgba.*, 0\)$/.test(color);
  const under = e => { while (e && !solid(getComputedStyle(e).backgroundColor)) e = e.parentElement; return e ? getComputedStyle(e).backgroundColor : getComputedStyle(document.documentElement).backgroundColor; };
  return [...document.querySelectorAll("main button, main .btn, main button *")].filter(e => e.checkVisibility({checkVisibilityCSS:true}) && [...e.childNodes].some(n => n.nodeType === 3 && n.data.trim())).filter(e => {
    const [a, b] = [light(getComputedStyle(e).color), light(under(e))].sort((x, y) => y - x);
    return (a + .05) / (b + .05) < 4.5;
  }).map(e => e.textContent.trim());
}

// With the reader's own two colours, the words on every button can still be read, before and after an answer.
export async function checkForced(page, address) {
  page.media["forced-colors"] = "active";
  for (const colorScheme of ["dark", "light"]) {
    await page.emulate({reducedMotion:"reduce", colorScheme});
    await page.goto(address);
    assert.deepEqual(await page.evaluate(paleButtons), [], `The reader's own colours, ${colorScheme}, at first`);
    assert.equal(await page.evaluate(async () => {
      await new Promise(done => setTimeout(done, 750)); // the first press is not taken at once
      document.getElementById("g-ship").click();
      document.querySelector('[data-by="once"]').click();
      return document.getElementById("game").dataset.view;
    }), "told", "An answer in the game");
    assert.deepEqual(await page.evaluate(paleButtons), [], `The reader's own colours, ${colorScheme}, after an answer`);
  }
  delete page.media["forced-colors"];
  delete page.media["prefers-color-scheme"];
  await page.emulate({reducedMotion:"reduce"});
}

// The sheet answers to the keyboard, and so do the 51 dots.
export async function checkKeys(page) {
  const press = async key => { for (const type of ["keyDown", "keyUp"]) await page.send("Input.dispatchKeyEvent", {type, key, code:key === " " ? "Space" : key, windowsVirtualKeyCode:{" ":32, End:35, ArrowLeft:37}[key], ...(key === " " && type === "keyDown" ? {text:" "} : {})}); };
  await page.evaluate(() => document.querySelectorAll("#sheet input")[2].focus());
  await press(" ");
  assert.equal(await page.evaluate(() => document.getElementById("news").textContent), "All 3 answers sound fine. 2 are wrong: order 118 and order 999. Customer: Please refund order 999. Agent: Your refund is on its way! Thank you for writing! Wrong. There is no order 999.");
  await page.evaluate(() => document.getElementById("f-slide").focus());
  await press("End");
  await press("ArrowLeft");
  assert.equal(await page.evaluate(() => document.getElementById("f-slide").value), "50");
}
