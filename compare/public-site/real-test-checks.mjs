// Tests the page with one recorded test through the DOM: the picture, the limit, and the 26 failures with their steps.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {checkControls, checkSpacing, text} from "./home-checks.mjs";
import {route} from "./real-test/page.mjs";
import {checkSteady, drawn} from "./setup/still.mjs";

const read = path => readFileSync(new URL(path, import.meta.url), "utf8").replaceAll("\r\n", "\n");

// Checks that passed only with the old version, straight from the two published result files.
function lost(run) {
  const passed = side => new Set(read(`../../examples/outcomes/order-desk/run-${run}/${side}.csv`).trimEnd().split("\n").slice(1)
    .filter(row => row.includes(",pass,")).map(row => row.replace(",pass", "")));
  const after = passed("candidate");
  return [...passed("baseline")].filter(row => !after.has(row)).length;
}
assert.deepEqual([lost(1), lost(2)], [26, 52]);

const middle = (page, selector, index) => page.evaluate((selector, index) => {
  const box = document.querySelectorAll(selector)[index].getBoundingClientRect();
  return [box.x + box.width / 2, box.y + box.height / 2];
}, selector, index);
const settled = async (page, word) => {
  // The answer stands there at once. The drawing takes a moment longer.
  assert((await text(page, "big")).startsWith(word), "The answer should not wait for the drawing");
  await page.waitFor(() => !playing && document.querySelector("#fan .word.on"), {timeoutMs:15000});
};

async function checkPicture(page) {
  await settled(page, "Stop.");
  assert.match(await text(page, "why"), /passed all 96 task runs, the new one 70 \(73%\): a drop of 27 points, clear after one round/);
  assert.equal(await page.evaluate(() => document.querySelectorAll("#fan .miss").length), 26);
  const height = () => page.evaluate(() => [...document.querySelectorAll("#dock > div")].map(e => Math.round(e.getBoundingClientRect().height)).join());
  const before = await height();
  await page.click("#p1");
  await settled(page, "Can’t tell yet.");
  assert.match(await text(page, "why"), /all 480 task runs, the new one 428 \(89\.2%\): a drop of 10\.8 points/);
  assert.equal(await page.evaluate(() => document.querySelectorAll("#fan .miss").length), 52);
  const limit = value => page.evaluate(value => {
    const slider = document.getElementById("limit");
    slider.value = value;
    slider.dispatchEvent(new Event("input"));
    return document.getElementById("big").textContent;
  }, value);
  for (const [value, answer] of [[5, "Stop."], [10, "Can’t tell yet."], [20, "Ship."]]) assert((await limit(value)).startsWith(answer), "Follow-up at " + value);
  assert.match(await text(page, "lnote"), /we chose 10 before it ran/);
  // Whatever the recording and the limit, no answer lies under the line, and none stands outside the panel's edges.
  assert.deepEqual(await page.evaluate(() => {
    const covered = [], own = run, still = document.createElement("style"), edge = document.getElementById("dock").getBoundingClientRect(), path = document.getElementById("trail");
    still.textContent = ".word { transition: none !important; }"; // where the words end up, not their way there
    document.head.append(still);
    for (run of [0, 1]) for (limit = 2; limit <= 30; limit++) {
      refresh(false);
      const dot = document.getElementById("head").getBoundingClientRect(), {left, top} = document.getElementById("fan").getBoundingClientRect(), end = path.getTotalLength();
      const points = Array.from({length:201}, (_, i) => { const {x, y} = path.getPointAtLength(end * i / 200); return [x + left, y + top]; });
      for (const id of ["w1", "w2", "w3"]) {
        const word = document.getElementById(id).getBoundingClientRect(), air = word.height * .14; // the box of a word is taller than its letters
        const under = points.some(([x, y]) => x > word.left && x < word.right && y > word.top + air && y < word.bottom - air);
        if (under || word.top + air < dot.bottom && word.bottom - air > dot.top && word.left < dot.right && word.right > dot.left) covered.push([id, "covered", run, limit]);
        if (word.left < edge.left - 1.5 || word.right > edge.right + 1.5) covered.push([id, "outside", run, limit, Math.round(word.left), Math.round(word.right)]);
      }
    }
    still.remove();
    run = own;
    limit = 10;
    refresh(false);
    return covered;
  }), [], "The words and the line");
  assert.deepEqual(await page.evaluate(() => {
    const high = () => [...document.querySelectorAll("#dock > div")].map(e => Math.round(e.getBoundingClientRect().height)).join(), seen = new Set();
    for (run of [0, 1]) for (limit = 2; limit <= 30; limit++) { refresh(false); seen.add(high()); }
    return [...seen];
  }), [before], "The panel should keep its height, so nothing moves under the pointer");
  await limit(10);
  await page.click("#p0");
  await settled(page, "Stop.");
  // Point at a dot, walk the line with the keyboard, and open the recorded steps.
  await page.evaluate(() => document.getElementById("stage").scrollIntoView({block:"start", behavior:"instant"}));
  await page.frames(2);
  const dot = await middle(page, "#fan .miss", 12);
  await page.mouseMove(...dot);
  await page.waitFor(() => !document.getElementById("tip").hidden);
  assert.match(await text(page, "tip"), /The old version passed, the new one failed\. \d+% of the evidence needed to say stop/);
  await page.evaluate(() => document.getElementById("fan").focus({preventScroll:true}));
  await page.key("Home");
  for (let i = 0; i < 2; i++) await page.key("ArrowRight");
  assert.equal(await page.evaluate(() => document.getElementById("fan").getAttribute("aria-valuenow")), "3");
  // Just under the limit is not enough yet, and ARCI decides only when a round ends.
  assert.deepEqual(await page.evaluate(() => [60, 90, 96].map(i => { point(i); return document.getElementById("tip").querySelector("span").textContent.split("failed. ").at(-1).split("passed. ").at(-1); })),
    ["99% of the evidence needed to say stop.", "Enough evidence to say stop, if it holds until the round ends.", "Enough evidence to say stop."]);
  // What a screen reader hears about one run ends with it.
  await page.key("Escape");
  assert.deepEqual(await page.evaluate(() => ["aria-valuenow", "aria-valuetext"].map(name => document.getElementById("fan").getAttribute(name))), ["96", null]);
  // While the drawing still runs, the slider names the run pointed at, and then the place that the drawing has reached.
  assert.deepEqual(await page.evaluate(() => {
    const now = () => document.getElementById("fan").getAttribute("aria-valuenow"), seen = [];
    shown = 40;
    point(1);
    draw();
    seen.push(now());
    hide();
    seen.push(now());
    shown = Infinity;
    draw();
    return [...seen, now()];
  }), ["1", "40", "96"]);
  await page.mouseClick(...dot);
  await page.waitFor(() => Math.abs(document.getElementById("broke").getBoundingClientRect().top) < 2); // the scroll has ended
  // On the way from a dot to its box, a click opens the dot under the mouse, or else the failure that the box shows.
  assert.deepEqual(await page.evaluate(() => {
    const fan = document.getElementById("fan"), tip = document.getElementById("tip"), wrong = [];
    const send = (kind, x, y) => fan.dispatchEvent(new PointerEvent(kind, {clientX:x, clientY:y, pointerType:"mouse", bubbles:true}));
    fan.querySelectorAll(".miss").forEach((dot, i) => {
      const {left, top, width, height} = dot.getBoundingClientRect(), x = left + width / 2, y = top + height / 2;
      hide();
      send("pointermove", x, y);
      const box = tip.getBoundingClientRect(), dx = box.left + box.width / 2 - x, dy = box.top + box.height / 2 - y, way = Math.hypot(dx, dy), at = [Math.round(x + dx / way * 14), Math.round(y + dy / way * 14)];
      send("pointermove", ...at);
      const told = nearest({clientX:at[0], clientY:at[1]}, 9) || spot;
      send("click", ...at);
      if (spot !== told || RUNS[0].flat()[told - 1] < 0 && DATA.fails[which][0] !== told - 1) wrong.push(i);
    });
    hide();
    return wrong;
  }), [], "A click near a dot opens another failure than the one in the box");
  // The whole way into the box, over other dots, the box keeps its text. It moves on when the mouse rests on another dot.
  assert.deepEqual(await page.evaluate(async () => {
    const fan = document.getElementById("fan"), tip = document.getElementById("tip"), wrong = [];
    const send = (x, y) => fan.dispatchEvent(new PointerEvent("pointermove", {clientX:x, clientY:y, pointerType:"mouse", bubbles:true}));
    const middle = e => { const {left, top, width, height} = e.getBoundingClientRect(); return [left + width / 2, top + height / 2]; };
    let rests = 0;
    await new Promise(done => setTimeout(done, 320)); // the real mouse has left the picture, and its box is gone
    for (const dot of fan.querySelectorAll(".miss")) {
      hide();
      const [x, y] = middle(dot);
      send(x, y);
      const told = spot, [to, down] = middle(tip);
      for (let i = 1; i <= 16; i++) {
        send(x + (to - x) * i / 16, y + (down - y) * i / 16);
        if (spot !== told) wrong.push([told, spot]);
        if (met && !rests) {
          const other = met;
          await new Promise(done => setTimeout(done, 200));
          rests = spot === other ? 1 : -1;
          break;
        }
      }
    }
    hide();
    return [wrong, rests];
  }), [[], 1], "The box changes on the way to it");
}

async function checkFailures(page) {
  assert(await page.evaluate(() => [...document.querySelectorAll("#dots button")].every((button, i, all) => {
    button.click();
    const steps = id => document.getElementById(id).children.length;
    return all.length === 26 && document.getElementById("count").textContent === "Failure " + (i + 1) + " of 26" &&
      steps("ol") > 1 && steps("nl") > 1 && document.documentElement.scrollWidth <= innerWidth;
  })), "Every failure should open and fit");
  await page.click("#next");
  assert.equal(await text(page, "count"), "Failure 1 of 26");
  // The 26 dots are one stop of the Tab key. The arrow keys move on from there.
  const stops = () => page.evaluate(() => [[...document.querySelectorAll("#dots button")].filter(e => e.tabIndex === 0).length, document.getElementById("count").textContent, document.activeElement.getAttribute("aria-pressed")]);
  await page.evaluate(() => document.querySelector('#dots [aria-pressed="true"]').focus());
  for (const [key, failure] of [["ArrowRight", 2], ["ArrowLeft", 1], ["ArrowLeft", 26], ["Home", 1], ["End", 26]]) {
    await page.key(key);
    assert.deepEqual(await stops(), [1, "Failure " + failure + " of 26", "true"]);
  }
  // Alt or Cmd with an arrow is the browser's own Back. The page leaves it alone.
  assert.deepEqual(await page.evaluate(() => ["dots", "fan"].flatMap(id => ["altKey", "metaKey", "ctrlKey"].map(name =>
    document.getElementById(id).dispatchEvent(new KeyboardEvent("keydown", {key:"ArrowLeft", [name]:true, bubbles:true, cancelable:true}))))), Array(6).fill(true));
  assert.deepEqual(await stops(), [1, "Failure 26 of 26", "true"]);
}

// The box of a tapped dot stands in the visible part of the screen, also on a phone held sideways.
async function checkTap(page, origin) {
  await page.emulate({reducedMotion:"reduce"});
  for (const [width, height] of [[390, 844], [844, 390], [320, 640]]) {
    await page.setViewport({width, height, mobile:true});
    await page.goto(origin + route);
    const hidden = await page.evaluate(async () => {
      const out = [], miss = document.querySelectorAll("#fan .miss");
      for (const share of [.3, .5, .85]) for (const i of [0, 12, 25]) {
        const at = () => miss[i].getBoundingClientRect();
        scrollTo({top:scrollY + at().top - innerHeight * share, behavior:"instant"});
        const {x, y, width:w, height:h} = at();
        document.getElementById("fan").dispatchEvent(new PointerEvent("click", {pointerType:"touch", clientX:x + w / 2, clientY:y + h / 2, bubbles:true}));
        const box = document.getElementById("tip").getBoundingClientRect();
        if (!box.height || box.top < 0 || box.bottom > innerHeight || box.left < 0 || box.right > innerWidth) out.push([share, i, Math.round(box.top), Math.round(box.bottom)]);
      }
      return out;
    });
    assert.deepEqual(hidden, [], "The box of a tapped dot is cut off at " + width + " x " + height);
  }
  await page.setViewport({width:390, height:844, mobile:true});
}

// The address bar of a phone changes the height of the window. That must not end a running drawing.
async function checkMoving(page, origin) {
  await page.emulate({reducedMotion:"no-preference"});
  await page.goto(origin + route);
  await page.waitFor(() => !playing);
  await page.click("#p1");
  const size = {...page.viewport};
  await page.setViewport({...size, height:size.height + 56});
  assert(await page.evaluate(() => new Promise(done => setTimeout(() => done(playing && shown < line.length - 1), 200))), "A new height ended the drawing");
  await page.waitFor(() => document.getElementById("stage").dataset.drawn === innerWidth + "x" + innerHeight && !playing);
  await page.setViewport(size);
}

// After Back, Chrome can put the slider where it was once the page has started. It sends no event for it.
async function checkRestored(page) {
  await page.evaluate(() => {
    beam = .3; // the first drawing is still opening
    document.getElementById("limit").value = 20;
    dispatchEvent(new PageTransitionEvent("pageshow", {persisted:false}));
  });
  assert.deepEqual(await page.evaluate(() => [limit, document.getElementById("fan").getAttribute("aria-valuemax") === String(line.length - 1), beam]), [20, true, 1], "The slider and the drawing belong together");
  await page.evaluate(() => {
    document.getElementById("limit").value = limit = 10;
    refresh(false);
  });
}

export async function checkRealTest(page, origin, width) {
  await page.emulate({reducedMotion:[1440, 390].includes(width) ? "no-preference" : "reduce"});
  await page.goto(origin + route);
  await checkPicture(page);
  await checkFailures(page);
  await checkRestored(page);
  await checkControls(page);
  // The headline, the key and the panel below never touch.
  assert(await page.evaluate(() => {
    if (innerWidth < 1180) return true;
    const box = selector => document.querySelector(selector).getBoundingClientRect();
    return box("#key").bottom <= box("#dock").top && box("h1").top >= box(".brand").bottom + 2;
  }), "The first screen overlaps at " + width);
  await page.emulate({reducedMotion:"reduce"});
  await checkSpacing(page, origin + route, "#p1");
  if (width === 390) {
    await checkTap(page, origin);
    await checkMoving(page, origin);
  }
  await checkSteady(page, origin + route);
  if (width !== 1440) return;
  // The page as built shows what its own script draws first.
  const own = {...page.viewport};
  assert.deepEqual(await drawn(page, origin + route, "real-test"), JSON.parse(read("real-test/still.json")), "Run setup/still.mjs --write: the first view is out of date");
  await page.setViewport(own);
}
