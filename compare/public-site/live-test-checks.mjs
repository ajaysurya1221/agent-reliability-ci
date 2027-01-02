// Plays the page about the live test through the DOM: every dot, the filter, every draw, the keyboard, paper, and no script.
// The page carries its own record, so these checks hold for whatever the live test finds.
import assert from "node:assert/strict";
import {checkControls, text} from "./home-checks.mjs";
import {paleButtons} from "./home-parts-checks.mjs";
import {route} from "./live-test/page.mjs";

const fits = page => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth);

// The first test stands in the page before a script runs, and the script changes nothing in it.
async function checkOpening(page, address) {
  await page.goto(address);
  const seen = () => page.evaluate(() => [...document.querySelectorAll("#w-words > *, #w-now, #w-note, #w-see svg")].map(e => e.innerHTML.replace(/\s+/g, " ").replaceAll('"></circle>', '"/>').replaceAll('"></path>', '"/>')));
  const drawn = await seen();
  await page.evaluate(() => document.getElementById("w-draw").dispatchEvent(new Event("input")));
  assert.deepEqual(await seen(), drawn, "The page opens with another first test than its script");
}

// A click on any dot shows that test. Nothing below moves, and nothing stands outside the page.
async function checkDots(page) {
  const seen = await page.evaluate(async () => {
    const wrong = [], word = {PASS:"ARCI said ship, after ", BLOCK:"ARCI said stop, after ", INCONCLUSIVE:"ARCI could not tell, after ", ERROR:"It broke off with an error, after "}, high = new Set();
    const svgs = [...document.querySelectorAll(".lane-field svg")].filter(svg => svg.getBoundingClientRect().width), dots = svgs.flatMap(svg => [...svg.querySelectorAll("g")]), found = new Set();
    for (const g of dots) {
      const i = +g.dataset.i, test = TESTS[i], at = g.firstChild.getBoundingClientRect(), x = at.left + at.width / 2, y = at.top + at.height / 2;
      g.closest(".lane-field").dispatchEvent(new PointerEvent("click", {clientX:x, clientY:y, pointerType:"mouse", bubbles:true}));
      found.add(i);
      if (document.getElementById("w-slide").value !== String(i + 1) || !document.getElementById("w-said").textContent.startsWith(word[test.said]) || document.querySelectorAll(".lane-field g.aim").length !== 2 || !g.classList.contains("aim")) wrong.push(["dot", test.id]);
      // One ring in each size stands around the chosen dot, and nothing covers the dot.
      const ring = g.parentNode.querySelectorAll(".ring"), own = ring[1]?.getBoundingClientRect();
      if (ring.length !== 2 || document.querySelectorAll(".ring").length !== 4 || Math.abs(own.left + own.width / 2 - x) > 1 || own.width < at.width * 1.3 || g !== g.parentNode.lastChild) wrong.push(["ring", test.id]);
      const loss = +document.getElementById("w-truth").textContent.match(/[\d.]+(?= in 100)/)?.[0] || 0;
      if (!test.same && Math.abs(loss - Math.abs(test.loss)) > .06) wrong.push(["loss", test.id, loss]);
      if (test.state === "wrong" !== document.getElementById("w-truth").textContent.includes("ARCI was wrong.")) wrong.push(["wrong", test.id]);
      high.add(document.documentElement.scrollHeight);
      const box = document.getElementById("w-words"), last = box.lastElementChild.getBoundingClientRect();
      if (last.bottom > box.getBoundingClientRect().bottom + 1) wrong.push(["room", test.id]);
    }
    return {wrong, all:found.size === TESTS.length, steady:high.size, lanes:dots.length === TESTS.length};
  });
  assert.deepEqual(seen, {wrong:[], all:true, steady:1, lanes:true}, "A dot of the live test");
  assert(await fits(page));
  // The mouse over another dot names that test and leaves the chosen one alone.
  assert.deepEqual(await page.evaluate(() => {
    const svg = [...document.querySelectorAll(".lane-field svg")].find(svg => svg.getBoundingClientRect().width), g = svg.querySelector("g:not(.aim)"), {left, top, width, height} = g.firstChild.getBoundingClientRect(), before = document.getElementById("w-slide").value;
    svg.parentNode.dispatchEvent(new PointerEvent("pointermove", {clientX:left + width / 2, clientY:top + height / 2, pointerType:"mouse", bubbles:true}));
    const tip = svg.parentNode.querySelector(".lane-tip"), seen = [!tip.hidden, tip.dataset.i === g.dataset.i, document.getElementById("w-slide").value === before];
    svg.parentNode.dispatchEvent(new PointerEvent("pointerleave"));
    return [...seen, tip.hidden];
  }), [true, true, true, true], "The mouse over a dot");
}

// Going over the draws shows each one, and the line ends where the answer is.
async function checkDraws(page) {
  assert.deepEqual(await page.evaluate(() => {
    // A record that does not give its answer again is named, and its line can end anywhere.
    const wrong = [], draw = document.getElementById("w-draw"), slide = document.getElementById("w-slide"), see = document.getElementById("w-see");
    const svg = [...see.querySelectorAll("svg")].find(svg => svg.getBoundingClientRect().width), [, high] = svg.getAttribute("viewBox").split(" ").slice(2).map(Number), edge = .36 * high;
    for (let i = 0; i < TESTS.length; i++) {
      slide.value = i + 1;
      slide.oninput();
      const test = TESTS[i], all = test.draws.length, end = svg.querySelector(".end circle:last-child"), y = high / 2 - end.getAttribute("cy");
      if (+draw.max !== all || +draw.value !== all) wrong.push([test.id, "length"]);
      if (test.checked === /does not give this answer again/.test(document.getElementById("w-truth").textContent)) wrong.push([test.id, "checked"]);
      if (test.checked && (test.said === "PASS" ? Math.abs(y - edge) > .2 : test.said === "BLOCK" ? Math.abs(y + edge) > .2 : Math.abs(y) >= edge)) wrong.push([test.id, "end", y]);
      for (const n of [0, 1, all >> 1, all]) {
        draw.value = n;
        draw.oninput();
        const marks = [...test.draws.slice(0, n)].filter(letter => letter === "n" || letter === "o").length;
        if (svg.querySelectorAll(".new, .old").length !== marks || n && !document.getElementById("w-now").textContent.startsWith(`Draw ${n.toLocaleString("en-US")}: `)) wrong.push([test.id, n, marks]);
      }
    }
    // The mouse over the picture finds the first and the last draw.
    const box = svg.getBoundingClientRect(), y = box.top + box.height / 2;
    for (const [x, n] of [[box.left + 1, 0], [box.right - 1, TESTS.at(-1).draws.length]]) {
      see.dispatchEvent(new PointerEvent("pointermove", {clientX:x, clientY:y, pointerType:"mouse", bubbles:true}));
      if (+draw.value !== n) wrong.push(["mouse", +draw.value, n]);
    }
    // When the page takes over a finger to scroll, the whole test stands there again.
    see.dispatchEvent(new PointerEvent("pointerdown", {clientX:box.left + 1, clientY:y, pointerType:"touch", bubbles:true}));
    if (+draw.value) wrong.push(["finger", +draw.value]);
    see.dispatchEvent(new PointerEvent("pointercancel", {pointerType:"touch", bubbles:true}));
    if (draw.value !== draw.max) wrong.push(["cancel", +draw.value]);
    return wrong;
  }), [], "The draws of a test");
}

// Each choice of project and model shows just its tests, and its counts add up. A choice without a test cannot be made.
async function checkFilter(page) {
  assert.deepEqual(await page.evaluate(() => {
    const wrong = [], of = by => [...document.querySelectorAll(`.w-by [data-by="${by}"]`)], count = () => document.getElementById("w-count").textContent;
    const reset = () => { of("project")[0].click(); of("model")[0].click(); };
    for (const project of of("project").map(b => b.dataset.is)) for (const model of of("model").map(b => b.dataset.is)) {
      reset();
      const own = TESTS.filter(test => (!project || test.project === project) && (!model || test.model === model));
      const press = (by, is) => { const b = of(by).find(b => b.dataset.is === is), off = b.disabled; b.click(); return off; };
      press("project", project);
      const off = press("model", model);
      if (off !== !own.length) wrong.push([project, model, "disabled", off]);
      if (!own.length) continue;
      const [all, ...rest] = count().match(/\d+/g).map(Number);
      if (all !== own.length || rest.reduce((sum, n) => sum + n) !== all) wrong.push([project, model, count()]);
      if (document.querySelectorAll(".lane-field g:not(.off)").length !== 2 * all || +document.getElementById("w-slide").max !== all) wrong.push([project, model, "dots"]);
      const seen = new Set();
      for (let i = 0; i < all; i++) { document.getElementById("w-next").click(); seen.add(document.querySelector(".lane-field g.aim").dataset.i); }
      if (seen.size !== all || [...seen].some(i => !own.includes(TESTS[i]))) wrong.push([project, model, "next", seen.size]);
      const at = document.getElementById("w-slide").value;
      for (const [id, same] of [["w-before", all === 1], ["w-next", true]]) { document.getElementById(id).click(); if ((document.getElementById("w-slide").value === at) !== same) wrong.push([project, model, id]); }
    }
    reset();
    return wrong;
  }), [], "The filter");
}

async function checkKeys(page, address) {
  await page.goto("about:blank");
  const id = await (async () => { await page.goto(address); return page.evaluate(() => TESTS[3].id); })();
  // An address with a test opens that test, and its picture is on the screen.
  await page.goto("about:blank");
  await page.goto(address + "#test-" + id);
  assert(await page.evaluate(() => {
    const {top, bottom} = document.getElementById("w-see").getBoundingClientRect();
    return document.getElementById("w-slide").value === "4" && top >= 0 && bottom <= innerHeight;
  }), "An address with a test opens it");
  assert.equal(await page.evaluate(() => document.activeElement.id), "w-name", "The reader stands at the test that the address names");
  await page.evaluate(() => document.getElementById("w-slide").focus({preventScroll:true}));
  await page.key("ArrowRight");
  assert.equal(await page.evaluate(() => [document.getElementById("w-slide").value, document.getElementById("w-slide").getAttribute("aria-valuetext").includes(document.getElementById("w-said").textContent)].join()), "5,true");
  await page.key("End");
  assert(await page.evaluate(() => document.getElementById("w-slide").value === String(TESTS.length)));
  await page.evaluate(() => document.getElementById("w-draw").focus({preventScroll:true}));
  await page.key("Home");
  assert.equal(await text(page, "w-now"), "Before the first draw");
  await page.key("ArrowRight");
  assert.match(await text(page, "w-now"), /^Draw 1: /);
  // The address keeps up, so the page opens with this test again when somebody loads it again.
  assert.equal(await page.evaluate(() => location.hash === "#test-" + TESTS.at(-1).id), true);
  // With less motion, every test stands there whole, so there is nothing to play.
  assert.equal(await page.evaluate(() => document.getElementById("w-play").checkVisibility()), false);
  // An address with a test that the filter hides: the filter goes, and the test is there.
  await page.evaluate(() => {
    const test = TESTS.find(test => test.project !== TESTS[0].project);
    document.querySelector(`[data-by="project"][data-is="${TESTS[0].project}"]`).click();
    location.hash = "#test-" + test.id;
  });
  await page.waitFor(() => "#test-" + TESTS[document.getElementById("w-slide").value - 1].id === location.hash && !document.querySelector(".lane-field .off"));
  // And a filter that takes the chosen test away takes its address along.
  assert(await page.evaluate(() => {
    document.querySelector(`[data-by="project"][data-is="${TESTS[0].project}"]`).click();
    return location.hash === "#test-" + TESTS[document.querySelector(".lane-field g.aim").dataset.i].id && location.hash.startsWith("#test-" + TESTS[0].project);
  }), "The address after a filter");
}

// With movement, a click brings the test into view, and then it plays to its end. On a phone its name and its answer are there, too.
async function checkMoving(page, address, width) {
  const {innerWidth, innerHeight} = await page.evaluate(() => ({innerWidth, innerHeight}));
  for (const [w, h, words] of width === 390 ? [[innerWidth, innerHeight, true], [390, 664, true], [932, 430, false]] : [[innerWidth, innerHeight, true]]) {
    if (w !== innerWidth || h !== innerHeight) await page.setViewport({width:w, height:h, mobile:true});
    await page.emulate({reducedMotion:"no-preference"});
    await page.goto("about:blank");
    await page.goto(address);
    const dot = await page.evaluate(() => {
      const g = [...document.querySelectorAll(".lane-field g")].filter(g => g.getBoundingClientRect().width).at(-1);
      g.scrollIntoView({block:"center", behavior:"instant"});
      const {x, y, width, height} = g.firstChild.getBoundingClientRect();
      return [x + width / 2, y + height / 2, +g.dataset.i];
    });
    const played = async () => {
      await page.waitFor(i => location.hash === "#test-" + TESTS[i].id && +document.getElementById("w-draw").value < TESTS[i].draws.length, {args:[dot[2]]});
      await page.waitFor(i => +document.getElementById("w-draw").value === TESTS[i].draws.length, {args:[dot[2]], timeoutMs:8000});
    };
    await page.mouseClick(dot[0], dot[1]);
    await played();
    assert.deepEqual(await page.evaluate(words => ["w-see", ...(words ? ["w-name", "w-said"] : [])].filter(id => {
      const {top, bottom} = document.getElementById(id).getBoundingClientRect();
      return top < -1 || bottom > innerHeight + 1;
    }), words), [], `Not on the screen when the test has played, at ${w}x${h}`);
    await page.click("#w-play");
    await played();
  }
  if (width === 390) await page.setViewport({width:innerWidth, height:innerHeight, mobile:true});
  await page.emulate({reducedMotion:"reduce"});
}

// On paper, and without a script, there is nothing to press, and the first test and all dots stand there.
async function checkStill(page, address) {
  const wrong = () => page.evaluate(() => {
    const seen = selector => [...document.querySelectorAll(selector)].filter(e => e.checkVisibility()).length, slim = seen(".lane-field .slim"), lanes = seen(".lane-field svg");
    return [seen("main button, main input"), lanes >= 1 && (slim === lanes || !slim), seen("#w-see svg") === 1 && seen("#w-words p") >= 3, document.querySelector("#w-see svg path").getTotalLength() > 60];
  });
  await page.goto(address);
  await page.evaluate(() => document.querySelector('[data-by="project"][data-is="mapbox"]').click());
  await page.send("Emulation.setEmulatedMedia", {media:"print"});
  assert.deepEqual(await wrong(), [0, true, true, true], "On paper");
  await page.waitFor(() => [...document.querySelectorAll(".lane-field g")].every(g => +getComputedStyle(g).opacity >= .36)); // all dots, whatever the filter
  await page.send("Emulation.setEmulatedMedia", {media:""});
  await page.emulate({reducedMotion:"reduce"});
  await page.send("Emulation.setScriptExecutionDisabled", {value:true});
  try {
    await page.goto(address);
    assert.deepEqual(await wrong(), [0, true, true, true], "Without a script");
    assert(await fits(page));
  } finally {
    await page.send("Emulation.setScriptExecutionDisabled", {value:false});
  }
}

// With the reader's own two colours: every button can be read, a chosen filter looks chosen, and every dot can be seen.
async function checkOwnColours(page, address) {
  page.media["forced-colors"] = "active";
  for (const colorScheme of ["dark", "light"]) {
    await page.emulate({reducedMotion:"reduce", colorScheme});
    await page.goto("about:blank");
    await page.goto(address);
    assert.deepEqual(await page.evaluate(paleButtons), [], `The reader's own colours, ${colorScheme}, at first`);
    assert.deepEqual(await page.evaluate(() => {
      const wrong = [], [all, one] = document.querySelectorAll('[data-by="project"]'), look = e => getComputedStyle(e).backgroundColor;
      if (look(all) === look(one)) wrong.push("the chosen filter");
      one.click();
      if (one.getAttribute("aria-pressed") !== "true" || look(all) === look(one)) wrong.push("the filter chosen now");
      const ground = getComputedStyle(document.body).backgroundColor;
      for (const dot of document.querySelectorAll(".lane-field g circle")) {
        const {fill, stroke} = getComputedStyle(dot);
        if (dot.getBoundingClientRect().width && [fill, stroke].every(colour => colour === "none" || colour === ground)) wrong.push("a dot that nobody can see");
      }
      return [...new Set(wrong)];
    }), [], `The reader's own colours, ${colorScheme}`);
    assert.deepEqual(await page.evaluate(paleButtons), [], `The reader's own colours, ${colorScheme}, after a choice`);
  }
  delete page.media["forced-colors"];
  delete page.media["prefers-color-scheme"];
  await page.emulate({reducedMotion:"reduce"});
}

export async function checkLiveTest(page, origin, width) {
  const address = origin + route;
  await page.emulate({reducedMotion:"reduce"});
  await checkOpening(page, address);
  await checkDots(page);
  await checkDraws(page);
  await checkFilter(page);
  await checkControls(page);
  await checkKeys(page, address);
  if ([1440, 390].includes(width)) await checkMoving(page, address, width);
  if ([1280, 320].includes(width)) {
    await checkOwnColours(page, address);
    await checkStill(page, address);
  }
}

// The same dots on the home page: each one says which test it is, and a click opens that test on its own page.
export async function checkLiveHome(page, origin) {
  await page.emulate({reducedMotion:"reduce"});
  await page.goto(origin + "/");
  const {wrong, count, last, tip, number} = await page.evaluate(() => {
    const wrong = [], seen = new Set();
    let last, words, number;
    for (const svg of [...document.querySelectorAll("#live .lane-field svg")].filter(svg => svg.getBoundingClientRect().width)) {
      svg.scrollIntoView({block:"center", behavior:"instant"});
      const lane = svg.parentNode, box = svg.getBoundingClientRect(), edge = lane.getBoundingClientRect(), scale = box.width / svg.viewBox.baseVal.width;
      for (const g of svg.querySelectorAll("[data-i]")) {
        const numbers = g.dataset.i.split(" "), circle = g.querySelector("circle");
        const at = circle ? [[circle.getAttribute("cx"), circle.getAttribute("cy")]] : [...g.querySelector("path").getAttribute("d").matchAll(/M([\d.]+) ([\d.]+)h0/g)].map(([, x, y]) => [x, y]);
        if (at.length !== numbers.length) wrong.push(["dots", g.dataset.i]);
        at.forEach(([x, y], k) => {
          last = [box.left + x * scale, box.top + y * scale];
          lane.dispatchEvent(new PointerEvent("pointermove", {clientX:last[0], clientY:last[1], pointerType:"mouse", bubbles:true}));
          const tip = lane.querySelector(".lane-tip"), {left, right, height} = tip.getBoundingClientRect();
          if (tip.hidden || tip.dataset.i !== numbers[k] || !height || left < edge.left || right > edge.right) wrong.push(["tip", numbers[k], tip.dataset.i]);
          seen.add(numbers[k]);
          [words, number] = [tip.textContent, numbers[k]];
        });
      }
    }
    return {wrong, count:seen.size, last, tip:words, number:+number};
  });
  assert.deepEqual([wrong, count % 42], [[], 0], "A dot of the live test on the home page");
  await page.mouseClick(...last);
  await page.waitFor(() => location.pathname === "/research/live-test/" && /^#test-/.test(location.hash) && document.readyState === "complete");
  // The test that opens is the one that the dot named.
  const opened = await page.evaluate(number => [location.hash === "#test-" + TESTS[number].id, document.getElementById("w-name").textContent.replace(/, test \d+$/, ""), {PASS:"ARCI said ship", BLOCK:"ARCI said stop", INCONCLUSIVE:"ARCI could not tell", ERROR:"It broke off with an error"}[TESTS[number].said]], number);
  assert(opened[0] && tip.startsWith(opened[1] + ": " + opened[2] + "."), `${tip} ${opened}`);
}
