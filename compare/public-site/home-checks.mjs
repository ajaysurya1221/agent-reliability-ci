// Tests the home page through the DOM: the recorded test, the failures, the command builder and the forecast.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {drawn} from "./home/still.mjs";

const read = path => readFileSync(new URL(path, import.meta.url), "utf8").replaceAll("\r\n", "\n");
const still = JSON.parse(read("home/still.json"));

// Checks that passed only with the old version, straight from the two published result files.
function lost(run) {
  const passed = side => new Set(read(`../../examples/outcomes/order-desk/run-${run}/${side}.csv`).trimEnd().split("\n").slice(1)
    .filter(row => row.includes(",pass,")).map(row => row.replace(",pass", "")));
  const after = passed("candidate");
  return [...passed("baseline")].filter(row => !after.has(row)).length;
}
assert.deepEqual([lost(1), lost(2)], [26, 52]);

// [tasks, allowed drop in points, fewest rounds] from `arci plan change`. null: ARCI refuses every size.
const smallest = [[1,1,848],[1,2,421],[1,3,279],[1,5,165],[1,10,79],[1,15,51],[1,25,28],[1,50,11],[2,1,424],[2,2,211],[2,3,140],[2,5,83],[2,10,40],[2,15,26],[2,25,14],[2,50,6],[3,1,283],[3,2,141],[3,3,93],[3,5,55],[3,10,27],[3,15,17],[3,25,10],[3,50,4],[5,1,170],[5,2,85],[5,3,56],[5,5,33],[5,10,16],[5,15,11],[5,25,6],[5,50,3],[8,1,106],[8,2,53],[8,3,35],[8,5,21],[8,10,10],[8,15,7],[8,25,4],[8,50,2],[12,1,71],[12,2,36],[12,3,24],[12,5,14],[12,10,7],[12,15,5],[12,25,3],[12,50,1],[20,1,43],[20,2,22],[20,3,14],[20,5,9],[20,10,4],[20,15,3],[20,25,2],[20,50,1],[37,1,23],[37,2,12],[37,3,8],[37,5,5],[37,10,3],[37,15,2],[37,25,1],[37,50,1],[50,1,17],[50,2,9],[50,3,6],[50,5,4],[50,10,2],[50,15,2],[50,25,1],[50,50,1],[100,1,9],[100,2,5],[100,3,3],[100,5,2],[100,10,1],[100,15,1],[100,25,1],[100,50,1],[250,1,4],[250,2,2],[250,3,2],[250,5,1],[250,10,1],[250,15,1],[250,25,1],[250,50,1],[1000,1,1],[1000,2,1],[1000,3,1],[1000,5,1],[1000,10,1],[1000,15,1],[1000,25,1],[1000,50,1],[5000,1,1],[5000,2,1],[5000,3,1],[5000,5,1],[5000,10,1],[5000,15,1],[5000,25,1],[5000,50,1]];

const text = (page, id) => page.evaluate(id => document.getElementById(id).textContent.replace(/\s+/g, " ").trim(), id);
const middle = (page, selector, index) => page.evaluate((selector, index) => {
  const box = document.querySelectorAll(selector)[index].getBoundingClientRect();
  return [box.x + box.width / 2, box.y + box.height / 2];
}, selector, index);
const settled = async (page, word) => {
  // The answer stands there at once. The drawing takes a moment longer.
  assert((await text(page, "big")).startsWith(word), "The answer should not wait for the drawing");
  await page.waitFor(() => !playing && document.querySelector("#fan .word.on"), {timeoutMs:15000});
};

// The 51 dots: every answer stands on its own side of the limit, and the two fields show their numbers.
async function checkProof(page) {
  const seen = await page.evaluate(() => {
    const field = document.querySelector("#proof .field"), limit = field.querySelector(".cloud i").getBoundingClientRect().left;
    const svg = [...field.querySelectorAll("svg")].filter(e => e.checkVisibility());
    const middles = kind => [...svg[0].querySelectorAll("." + kind + " circle")].map(e => { const box = e.getBoundingClientRect(); return box.left + box.width / 2; });
    const red = [...document.querySelectorAll(".hundred .red")].map(e => (e.getAttribute("d").match(/M/g) || []).reduce((sum, _, i) => sum + Math.round((e.getAttribute("d").match(/h[\d.]+/g)[i].slice(1) - .1) / 17) + 1, 0));
    return {drawings:svg.length, dots:["ship", "stop", "open"].map(kind => middles(kind).length), wrong:middles("ship").filter(x => x >= limit).length + middles("stop").filter(x => x <= limit).length,
      inside:[...svg[0].querySelectorAll("circle")].every(e => { const box = e.getBoundingClientRect(); return box.left >= 0 && box.right <= innerWidth; }),
      red, told:[...document.querySelectorAll(".duel b")].map(e => +e.textContent.match(/\d+/)[0]), start:document.querySelector(".go a:last-child").getAttribute("href")};
  });
  // "Not one was wrong." is never broken in two.
  assert(await page.evaluate(() => { const part = document.querySelector("#proof h2 span"); return part.offsetHeight < 1.5 * parseFloat(getComputedStyle(part).fontSize) && part.getBoundingClientRect().right <= innerWidth; }), "The headline of the proof is broken in two");
  assert.deepEqual(seen, {drawings:1, dots:[33, 6, 12], wrong:0, inside:true, red:[24, 0], told:[24, 0], start:"#proof"});
}

async function checkPicture(page, phone, moving) {
  await settled(page, "Stop.");
  assert.match(await text(page, "why"), /passed all 96 task runs, the new one 70 \(73%\): a drop of 27 points, clear after one round/);
  assert.equal(await page.evaluate(() => document.querySelectorAll("#fan .miss").length), 26);
  // The page as built says what its own script says.
  if (!moving) {
    const now = await drawn(page);
    for (const id of Object.keys(still)) if (!["fan", "plan"].includes(id)) assert.equal(now[id].inside, still[id].inside, "Run home/still.mjs --write: #" + id + " is out of date");
  }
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
  // Whatever the limit, all three answers stay readable beside the end of the line.
  assert.deepEqual(await page.evaluate(() => {
    const slider = document.getElementById("limit"), covered = [];
    for (let value = +slider.min; value <= +slider.max; value++) {
      slider.value = value;
      slider.dispatchEvent(new Event("input"));
      const dot = document.getElementById("head").getBoundingClientRect();
      for (const id of ["w1", "w2", "w3"]) {
        const word = document.getElementById(id).getBoundingClientRect();
        const air = word.height * .14; // the box of a word is taller than its letters
        if (word.top + air < dot.bottom && word.bottom - air > dot.top && word.left < dot.right && word.right > dot.left) covered.push(id + " at " + value);
        if (word.left < 0 || word.right > innerWidth) covered.push(id + " leaves the picture at " + value);
      }
    }
    return covered;
  }), [], "The dot covers an answer");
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
    await page.goto(origin + "/");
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

async function checkCommands(page) {
  const own = {pytest:"python -m pytest", promptfoo:"promptfoo eval", DeepEval:"deepeval test run", "Inspect AI":"inspect eval", "my own script":"run_tests.py"};
  const commands = await page.evaluate(() => {
    const what = document.getElementById("what"), tool = document.getElementById("tool"), out = [];
    for (const a of what.options) for (const b of tool.options) {
      what.value = a.value; tool.value = b.value;
      tool.dispatchEvent(new Event("change"));
      out.push([a.value, b.value, plain(), document.getElementById("must").textContent]);
    }
    what.value = "code"; tool.value = "pytest";
    tool.dispatchEvent(new Event("change"));
    what.value = "model"; tool.value = "pytest"; // the command with two sides, for the edits below
    tool.dispatchEvent(new Event("change"));
    return out;
  });
  assert.equal(commands.length, 15);
  for (const [what, tool, command, warning] of commands) {
    assert(command.startsWith("arci check-change ") && command.includes(own[tool]) && command.includes("--margin 1/10 --max-rounds 20"), tool);
    assert(warning.length > 30 && (what === "model" || command.includes("--against main ")), what + " with " + tool);
  }
  // The small script reads what the command passes: one file, or a side and then a file.
  assert.deepEqual(await page.evaluate(() => {
    const what = document.getElementById("what"), tool = document.getElementById("tool"), small = document.getElementById("small"), seen = [];
    for (const [change, own] of [["model", "my own script"], ["code", "my own script"], ["model", "pytest"]]) {
      what.value = change;
      tool.value = own;
      tool.dispatchEvent(new Event("change"));
      seen.push([/run_tests\.py old \{out\}/.test(plain()), /models\[sys\.argv\[1\]\], sys\.argv\[2\]/.test(small.textContent), small.textContent.includes("answer(question, model)"),
        small.textContent.includes("with open(path,"), small.textContent.includes("with open(sys.argv[1],")]);
    }
    return seen;
  }), [[true, true, true, true, false], [false, false, false, false, true], [false, true, true, true, false]]);
  // One edit changes both sides. Quotes cannot leave the command, and an empty part blocks Copy.
  const edit = (index, value) => page.evaluate((index, value) => {
    const part = document.querySelectorAll("#cmd input")[index];
    part.value = value;
    part.dispatchEvent(new Event("input", {bubbles:true}));
    return [plain(), document.getElementById("copy").disabled];
  }, index, value);
  assert.equal((await edit(0, "MY_VAR"))[0].split("MY_VAR=").length, 3);
  assert.doesNotMatch((await edit(1, "a'b; rm $(x)"))[0], /[;$]/);
  assert.equal((await edit(1, ""))[1], true);
  // The mark on the empty part is the only reason given, so it stays when a number changes.
  assert.deepEqual(await page.evaluate(() => {
    const rounds = document.getElementById("rounds"), own = rounds.value, seen = [];
    for (const value of ["30", own]) {
      rounds.value = value;
      rounds.dispatchEvent(new Event("input"));
      seen.push(document.querySelectorAll("#cmd input")[1].classList.contains("void") && document.getElementById("copy").disabled);
    }
    return seen;
  }), [true, true]);
  assert.equal((await edit(1, "old.txt"))[1], false);
  // A phone's address bar changes the height of the window. The part being typed in keeps the cursor.
  const size = {...page.viewport};
  await page.evaluate(() => { const part = document.querySelectorAll("#cmd input")[1]; part.focus(); part.setSelectionRange(3, 3); });
  await page.setViewport({...size, height:size.height + 56});
  await page.waitFor(() => document.getElementById("stage").dataset.drawn === innerWidth + "x" + innerHeight);
  assert.deepEqual(await page.evaluate(() => [document.activeElement.value, document.activeElement.selectionStart]), ["old.txt", 3]);
  await page.setViewport(size);
  // Without the clipboard, Copy still takes the whole command, with the parts that are input fields.
  const copied = await page.evaluate(async () => {
    const taken = [], own = navigator.clipboard, real = document.execCommand;
    const take = () => { const area = document.activeElement; taken.push(area.value?.slice(area.selectionStart, area.selectionEnd)); };
    Object.defineProperty(navigator, "clipboard", {value:{writeText:() => Promise.reject(new Error("refused"))}, configurable:true});
    for (const works of [true, false]) {
      document.execCommand = () => { take(); return works; };
      document.getElementById("copy").click();
      await new Promise(done => setTimeout(done, 50));
      taken.push(document.getElementById("copy").textContent);
      if (!works) take();
    }
    document.activeElement.blur();
    document.execCommand = real;
    delete navigator.clipboard;
    return {taken, command:plain(), left:document.querySelectorAll("textarea").length, own:navigator.clipboard === own};
  });
  assert.deepEqual(copied, {taken:[copied.command, "Copied", copied.command, "Press Ctrl+C", copied.command], command:copied.command, left:0, own:true});
}

// After Back, Chrome fills in earlier choices once the page has started. It sends no event for the fields.
async function checkRestored(page) {
  const state = () => page.evaluate(() => [plain().includes("--margin 1/20"), document.getElementById("cost").textContent.includes("77 tasks"),
    limit === +document.getElementById("limit").value, document.getElementById("fan").getAttribute("aria-valuemax") === String(line.length - 1)]);
  await page.evaluate(() => {
    beam = .3; // the first drawing is still opening
    for (const [id, value] of [["limit", 20], ["tasks", 77], ["drop", 5]]) document.getElementById(id).value = value;
    dispatchEvent(new PageTransitionEvent("pageshow", {persisted:false}));
  });
  assert.deepEqual(await state(), [true, true, true, true], "Restored choices, the command and the drawing belong together");
  assert.equal(await page.evaluate(() => beam), 1, "The drawing must not stay half open");
  await page.evaluate(() => {
    for (const [id, value] of [["limit", 10], ["tasks", 20], ["drop", 10]]) document.getElementById(id).value = value;
    build(true);
    limit = 10;
    refresh(false);
  });
}

async function checkForecast(page) {
  const enter = values => page.evaluate(async values => {
    ["tasks", "rate", "drop", "rounds"].forEach((id, i) => { document.getElementById(id).value = values[i]; });
    document.getElementById("tasks").dispatchEvent(new Event("input"));
    await new Promise(done => setTimeout(done, 200));
    build(true); // the page waits for a pause in typing. Do not depend on the speed of the machine.
    return [document.getElementById("feas").textContent, document.getElementById("wrong").textContent || document.getElementById("cost").textContent, document.getElementById("copy").disabled];
  }, values);
  const [, refusal, off] = await enter([20, 95, 10, 2]);
  assert(off && /ARCI refuses a test this small.*Use at least \d+ rounds, more tasks/.test(refusal), refusal);
  // The reason stands beside the fields that it means, for the eye and for a screen reader.
  assert.deepEqual(await page.evaluate(() => ["tasks", "rate", "drop", "rounds"].map(id => [document.getElementById(id).getAttribute("aria-invalid"), document.getElementById(id).getAttribute("aria-describedby")])),
    [["true", "wrong"], ["false", null], ["true", "wrong"], ["true", "wrong"]]);
  assert(await page.evaluate(() => document.getElementById("wrong").getBoundingClientRect().top - document.getElementById("form").getBoundingClientRect().bottom) < 40);
  await page.waitFor(() => document.getElementById("news").textContent === document.getElementById("wrong").textContent);
  assert.match((await enter([1, 95, 1, 500]))[1], /could not say ship\. Use more tasks or a bigger drop\.$/, "The page takes at most 500 rounds, so it must not advise 848");
  assert.match((await enter([0, 95, 10, 20]))[1], /^Use whole numbers/);
  const [, half, stopped] = await enter([20, 95, 2.5, 20]);
  assert(stopped && /^Use whole numbers/.test(half), "2.5 points must not become 3 in the command");
  assert.deepEqual(await page.evaluate(() => [document.getElementById("plan").childElementCount, document.getElementById("plan").getAttribute("aria-label")]),
    [0, "No forecast. The command is switched off until the numbers fit."], "The forecast of the last numbers must not stay");
  assert.match((await enter([5000, 95, 10, 21]))[1], /more than 100,000 pairs/);
  const [chances, cost, blocked] = await enter([20, 95, 10, 20]);
  assert(!blocked);
  assert.match(chances, /^What to expect: we simulated this test 5,000 times .*If nothing changed: ship in over 99 of 100 tries, after about \d+ rounds or [\d,]+ task runs.*If the pass rate fell by 15 points: stop in \d+ of 100 tries/);
  assert.match(cost, /at most 820 task runs: your 20 tasks, 41 times/);
  // An agent that passes 5 in 100 cannot lose more than 10 points.
  assert.match((await enter([20, 5, 10, 20]))[0], /^This limit can never be broken\. Your agent passes 5 in 100.*stop in 0 of 100 tries, ship in \d+/);
  // The forecast never says more runs than the most that the test can take.
  const [few, most] = await enter([125, 95, 10, 1]);
  assert.match(few, /after about 1 round or 375 task runs/);
  assert.match(most, /at most 375 task runs/);
  await enter([20, 95, 10, 20]);
  assert(await page.evaluate(table => table.every(([n, m, rounds]) => Rule.smallest(n, m) === (rounds ?? 0) &&
    (rounds === null || (refuse(n, m, rounds) === "" && (rounds === 1 || refuse(n, m, rounds - 1) !== "")))), smallest), "The page and ARCI should refuse the same sizes");
  assert(await page.evaluate(() => {
    const frame = document.getElementById("pl").getBoundingClientRect(), numbers = [...document.querySelectorAll("#plan .num")], last = numbers.at(-1).getBoundingClientRect();
    return numbers.map(n => n.textContent).join() === "5,10,15,20" && last.right <= frame.right && last.bottom <= frame.bottom && last.left > frame.left + frame.width * .75;
  }), "The forecast should fill its frame");
}

// With the text spacing of WCAG 1.4.12 the first screen grows. Nothing is cut off and nothing covers the button.
async function checkSpacing(page, origin) {
  await page.goto(origin + "/");
  await page.waitFor(() => document.getElementById("stage").dataset.drawn);
  const seen = await page.evaluate(async () => {
    const style = document.createElement("style");
    style.textContent = "* { line-height: 1.5 !important; letter-spacing: .12em !important; word-spacing: .16em !important; } p { margin-bottom: 2em !important; }";
    document.head.append(style);
    await new Promise(done => setTimeout(done, 300));
    const box = selector => document.querySelector(selector).getBoundingClientRect(), button = document.querySelector(".go .btn");
    button.scrollIntoView({block:"center", behavior:"instant"});
    const at = button.getBoundingClientRect(), out = [box("h1").top >= box(".brand").bottom, box(".go").bottom <= box("#dock").top,
      document.elementFromPoint(at.left + at.width / 2, at.top + at.height / 2) === button, document.documentElement.scrollWidth <= innerWidth];
    style.remove();
    return out;
  });
  assert.deepEqual(seen, [true, true, true, true], "More space between letters breaks the first screen");
}

export async function checkHome(page, origin, width) {
  const phone = width < 700, moving = [1440, 390].includes(width);
  await page.emulate({reducedMotion:moving ? "no-preference" : "reduce"});
  await page.goto(origin + "/");
  await checkProof(page);
  await checkPicture(page, phone, moving);
  await checkFailures(page);
  await checkCommands(page);
  await checkForecast(page);
  await checkRestored(page);
  const {nodes} = await page.send("Accessibility.getFullAXTree");
  assert.deepEqual(nodes.filter(n => !n.ignored && ["button", "link", "slider", "spinbutton", "combobox", "textbox"].includes(n.role?.value) && !n.name?.value), [], "Every control needs a name");
  assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll("a, button, select, input:not(#cmd input), [tabindex]")]
    .filter(e => { const box = e.getBoundingClientRect(); return box.width && Math.min(box.width, box.height) < 24 && !e.closest("p"); }).map(e => e.outerHTML.slice(0, 80))), [], "Targets need 24 px");
  // The headline, the key and the panel below never touch.
  assert(await page.evaluate(() => {
    if (innerWidth < 1180) return true;
    const box = selector => document.querySelector(selector).getBoundingClientRect();
    return box(".go").bottom <= box("#key").top && box("#key").bottom <= box("#dock").top && box("h1").top >= box(".brand").bottom + 2;
  }), "The first screen overlaps at " + width);
  // The README shows the same output.
  const readme = read("../../README.md"), lines = (await page.evaluate(() => document.querySelector(".seen pre").textContent)).split("\n");
  assert.equal(lines.length, 3);
  for (const line of lines) if (line !== "...") assert(readme.includes(line), "The README does not show: " + line);
  await page.emulate({reducedMotion:"reduce"});
  await checkSpacing(page, origin);
  if (width === 390) await checkTap(page, origin);
}

// The tool lived at "/" until December 2026. Shared links to it must keep working.
export async function checkOldAddresses(page, origin, redirectTool) {
  const shows = {memo:"#paper", review:"#paper", written:"#paper", replay:"#replay", quick:"#quick", experiment:"#experiment",
    landing:"#experiment", "cov-detail":"#cov-detail", overview:"#overview", compare:"#overview", switch:"#switch", "switch-example":"#switch", plan:"#plan"};
  for (const [name, panel] of Object.entries(shows)) {
    const route = name === "plan" ? "/plan/" : name.startsWith("switch") ? "/switch/" : "/compare/";
    await page.goto("about:blank");
    await page.goto(origin + "/#" + name);
    await page.waitFor((path, panel) => location.pathname === path && document.readyState === "complete" &&
      document.querySelector(panel)?.checkVisibility(), {args:[route, panel]});
    if (panel === "#cov-detail") await page.waitFor(() => {
      const top = document.getElementById("cov-detail").getBoundingClientRect().top;
      return top > -2 && top < innerHeight;
    });
  }
  // A link opened while the page is already there goes the same way. The page's own links stay.
  for (const own of ["how", "real-test", "guides", "try"]) {
    await page.goto("about:blank");
    await page.goto(origin + "/#" + own);
    assert.equal(await page.evaluate(() => location.pathname + location.hash), "/#" + own);
  }
  await page.evaluate(() => { location.hash = "memo"; });
  await page.waitFor(() => location.pathname === "/compare/" && document.getElementById("paper")?.checkVisibility());
  // A browser that once followed the old redirect answers /compare/ from its cache. It must still reach the tool.
  await page.send("Network.setCacheDisabled", {cacheDisabled:false});
  redirectTool(true);
  await page.goto("about:blank");
  await page.goto(origin + "/compare/#how");
  assert.equal(await page.evaluate(() => location.pathname), "/", "The old redirect should have been followed once");
  redirectTool(false);
  for (const [address, panel] of [["/compare/", "#overview"], ["/#memo", "#paper"], ["/compare/#memo", "#paper"], ["/#compare", "#overview"]]) {
    await page.goto("about:blank");
    page.send("Page.navigate", {url:origin + address}).catch(() => {}); // the first page leaves before it has loaded
    await page.waitFor(panel => location.pathname === "/compare/" && document.readyState === "complete" && document.querySelector(panel)?.checkVisibility(), {args:[panel]});
  }
  await page.send("Network.clearBrowserCache");
  console.log("Verified " + (Object.keys(shows).length + 1) + " old addresses, a remembered redirect and the page's own links.");
}

export async function checkStatic(page, origin, audit, lab, order, cases) {
  // Test the parser's <noscript> path with script execution off before navigation.
  await page.setJavaScriptEnabled(false);
  try {
    await page.goto(origin + "/");
    assert(await page.evaluate(() => {
      const shown = selector => [...document.querySelectorAll(selector)].filter(e => e.checkVisibility({visibilityProperty:true})).length;
      return document.querySelectorAll("#fan .miss").length === 26 && document.getElementById("trail").getAttribute("d").length > 500 &&
        !shown("#p0, #limit, #copy, [data-copy], #prev") && shown("#cmd") && shown("#ol li") > 1;
    }), "The finished picture should be there, without the controls that need a script");
    for (const [route, patterns, target] of [
      ["/", [/Stop\. It is worse by more than you accept/, /the new one 70/, /VERDICT: BLOCK/, /Can’t tell yet/], lab],
      ["/compare/", [/Is the new version really better\?/, /reads your files with JavaScript/], lab],
      [lab, [/57\.37/, /Round 11 of 20 Stop The edit showed evidence of a drop beyond 10 points/, /ARCI said “can’t tell yet”/], audit], [audit, [/2,556/], audit + "paper.pdf"],
      [cases, [/Random Case Draw needed runs Average of all 100 draws: 339 runs/, /\b338\b/, /needed fewer runs than the default rule in 75 of the 100 draws/], cases + "draws.json"],
      [order, [/looks 11 points worse/, /after round 35\. That is right/, /both sides are the same version/], order + "draws.json"]
    ]) {
      await page.goto(origin + route);
      const {nodes} = await page.send("Accessibility.getFullAXTree");
      const words = nodes.filter(n => n.role?.value === "StaticText").map(n => n.name?.value).join(" ");
      const links = nodes.filter(n => n.role?.value === "link")
        .flatMap(n => n.properties.filter(p => p.name === "url").map(p => p.value.value));
      for (const pattern of patterns) assert.match(words.replace(/\s+/g, " "), pattern, route);
      assert(links.includes(origin + target), "Missing static link to " + target + " on " + route);
    }
    // The choice under the bars is plain HTML and CSS. Only the later draws need a script.
    await page.click("label:has(#always)");
    assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll(".says .fixed > p, .says .fixed > strong, .says .drawn > p")]
      .filter(e => e.checkVisibility({visibilityProperty:true})).map(e => e.textContent).slice(0, 5)),
    ["The new version looks 37 points worse.", "It ran second in all 40 rounds.", "ARCI’s default rule says", "Stop", "after round 4. That is wrong."]);
    assert(await page.evaluate(() => !document.getElementById("again").checkVisibility()));
    await page.goto(origin + cases);
    await page.click("label:has(#plain)");
    assert.deepEqual(await page.evaluate(() => [[...document.querySelectorAll(".says .three > span")].filter(e => e.checkVisibility({visibilityProperty:true})).map(e => e.textContent.trim()),
      ["again", "copy"].filter(id => document.getElementById(id).checkVisibility())]),
    [["ARCI’s default rule needed", "530 runs", "Average of all 100 draws: 483 runs"], []]);
  } finally {
    await page.setJavaScriptEnabled(true);
  }
  console.log("Verified the finished demo, the tool's notice, evidence and paper links without JavaScript.");
}

// Browsers drop backgrounds on paper unless a part asks to keep them. No page may leave pale words on white or cut them off.
export async function checkPaper(page, origin, routes) {
  await page.setViewport({width:718, height:1000});
  for (const route of routes) {
    await page.goto(origin + route);
    await page.send("Emulation.setEmulatedMedia", {media:"print"});
    const found = await page.evaluate(async () => {
      dispatchEvent(new Event("beforeprint"));
      await new Promise(done => setTimeout(done, 100));
      const parts = color => { const [r, g, b, a = 1] = color.match(/[\d.]+/g).map(Number); return [r, g, b, a]; };
      const light = ([r, g, b]) => [r, g, b].map(v => (v /= 255) <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4).reduce((sum, v, i) => sum + v * [.2126, .7152, .0722][i], 0);
      const over = ([r, g, b, a], back) => [r, g, b].map((v, i) => v * a + back[i] * (1 - a));
      const paper = e => {
        for (; e; e = e.parentElement) {
          const style = getComputedStyle(e), color = parts(style.backgroundColor);
          if (style.printColorAdjust === "exact" && color[3] === 1) return color;
        }
        return [255, 255, 255];
      };
      const words = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), bad = [];
      let seen = 0;
      for (let node; node = words.nextNode();) {
        const e = node.parentElement;
        if (!node.data.trim() || !e.checkVisibility({opacityProperty:true, visibilityProperty:true}) || e.closest("script, style, noscript, svg, option, .sr")) continue;
        const range = document.createRange();
        range.selectNodeContents(node);
        const box = range.getBoundingClientRect();
        if (box.width < 2) continue;
        seen++;
        const back = paper(e), [a, b] = [light(over(parts(getComputedStyle(e).color), back)), light(back)].sort((x, y) => y - x);
        if ((a + .05) / (b + .05) < 4.4) bad.push("pale: " + node.data.trim().slice(0, 40));
        if (box.right > innerWidth + 2) bad.push("cut off: " + node.data.trim().slice(0, 40));
      }
      return {seen, bad, canvas:[...document.querySelectorAll("canvas")].filter(e => e.checkVisibility()).length, answer:document.getElementById("ans")?.innerText};
    });
    assert(found.seen > 5 && !found.bad.length, route + " on paper: " + found.bad.slice(0, 8).join("; "));
    if (route === "/") assert(!found.canvas && /^Our example\s+Stop\. It is worse/.test(found.answer), "The printed home page should give the finished answer: " + found.answer);
  }
  await page.send("Emulation.setEmulatedMedia", {media:""});
  console.log("Verified " + routes.length + " pages on paper.");
}
