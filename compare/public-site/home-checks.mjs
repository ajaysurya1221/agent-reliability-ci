// Tests the first screen of the home page through the DOM: the made-up test and its answers. home-parts-checks.mjs does the rest.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {checkField, checkKeys, checkForced, checkMotion, checkParts} from "./home-parts-checks.mjs";
import {drawn} from "./home/still.mjs";

const still = JSON.parse(readFileSync(new URL("home/still.json", import.meta.url), "utf8"));

export const text = (page, id) => page.evaluate(id => document.getElementById(id).textContent.replace(/\s+/g, " ").trim(), id);

// Every control has a name, and everything to click is at least 24 px high and wide. A box inside a label is as large as its label.
export async function checkControls(page) {
  const {nodes} = await page.send("Accessibility.getFullAXTree");
  assert.deepEqual(nodes.filter(n => !n.ignored && ["button", "link", "slider", "spinbutton", "combobox", "textbox"].includes(n.role?.value) && !n.name?.value), [], "Every control needs a name");
  assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll("a, button, select, input:not(#cmd input), [tabindex]")]
    .filter(e => { const box = (e.closest("label") ?? e).getBoundingClientRect(); return box.width && Math.min(box.width, box.height) < 24 && !e.closest("p, dd, small, .sr"); }).map(e => e.outerHTML.slice(0, 80))), [], "Targets need 24 px");
}

const settled = (page, answer) => page.waitFor(answer => document.getElementById("ans").textContent === answer && !run && ended, {args:[answer], timeoutMs:15000});

// The example with which the page opens, and the three things that a reader can break.
async function checkExam(page, moving) {
  await page.waitFor(() => document.getElementById("stage").dataset.drawn);
  assert.deepEqual([await text(page, "ans"), await text(page, "go"), await text(page, "now"), await text(page, "old-n"), await text(page, "new-n")],
    ["Looks like it.", "Repeat the exam", "Exam 1. We changed nothing.", "20", "17"]);
  if (moving) {
    await page.click("#go");
    // While the test runs, the same button shows the answer at once.
    assert.equal(await text(page, "go"), "Show the answer now");
  }
  // A second click right after the one that brings the answer was meant for the running test. It must not throw the answer away.
  await page.evaluate(() => { const go = document.getElementById("go"); go.addEventListener("click", () => go.click(), {once:true}); });
  await page.click("#go");
  await settled(page, "Ship it.");
  assert.equal(await text(page, "news"), await text(page, "ans") + " " + await text(page, "why"), "A screen reader hears the answer");
  assert.match(await text(page, "why"), /^Use the new version\. After 6 exams together, it got \d+ of 120 tasks right, the old one \d+\. That is not worse than we allow\.$/);
  // The answer comes from ARCI's own rule, whichever example the browser draws, and the words never lie under the line.
  const seen = {wrong:[], answers:{}};
  for (const broken of [0, 2, 6]) {
    const one = await page.evaluate(broken => {
      const wrong = [], answers = {};
      document.head.append(Object.assign(document.createElement("style"), {textContent:".word { transition: none !important; }"})); // where each word comes to rest
      for (let seed = 1; seed <= 40; seed++) {
        kind = broken;
        exam = Exam.play(broken, seed);
        finish();
        const k = exam.tests.length, lost = exam.tests.map(t => t.before.filter(Boolean).length - t.after.filter(Boolean).length);
        (answers[broken] ??= {ship:0, stop:0, unclear:0})[exam.answer]++;
        if (exam.answer === "unclear" ? k !== Exam.MOST : lost.reduce((a, b) => a + b, 0) / k / Exam.TASKS * 100 > Exam.LIMIT !== (exam.answer === "stop")) wrong.push([broken, seed, exam.answer]);
        const dot = document.getElementById("head").getBoundingClientRect();
        for (const id of ["w1", "w2", "w3"]) {
          const word = document.getElementById(id).getBoundingClientRect(), air = word.height * .14; // the box of a word is taller than its letters
          if (word.top + air < dot.bottom && word.bottom - air > dot.top && word.left < dot.right && word.right > dot.left) wrong.push([id, "covered", broken, seed]);
          if (word.left < 0 || word.right > innerWidth) wrong.push([id, "off the screen", broken, seed]);
        }
        if (document.querySelectorAll("#fan .word.on").length !== 1) wrong.push(["no single answer", broken, seed]);
      }
      return {wrong, answers};
    }, broken);
    seen.wrong.push(...one.wrong);
    Object.assign(seen.answers, one.answers);
  }
  assert.deepEqual(seen.wrong, []);
  assert(seen.answers[0].ship >= 32 && !seen.answers[0].stop && seen.answers[2].unclear === 40 && seen.answers[6].stop >= 39, JSON.stringify(seen.answers));
  // The three choices say what we did, and one is pressed.
  for (const [broken, what] of [[6, "We broke 6 of the 20 tasks."], [2, "We broke 2 of the 20 tasks."], [0, "We changed nothing."]]) {
    await page.evaluate(broken => document.querySelector(`.pick [data-kind="${broken}"]`).click(), broken);
    if (moving) await page.evaluate(() => document.getElementById("go").click());
    await page.waitFor(() => ended && !run);
    assert((await text(page, "now")).endsWith(what));
    assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll(".play [aria-pressed=true]")].map(e => +e.dataset.kind)), [broken]);
  }
}

// With the text spacing of WCAG 1.4.12 the first screen grows. Nothing is cut off and nothing covers the button.
export async function checkSpacing(page, address, last = ".go .btn", columns = 1180) {
  await page.goto(address);
  await page.waitFor(() => document.getElementById("stage").dataset.drawn);
  const seen = await page.evaluate(async (last, columns) => {
    const style = document.createElement("style");
    style.textContent = "* { line-height: 1.5 !important; letter-spacing: .12em !important; word-spacing: .16em !important; } p { margin-bottom: 2em !important; }";
    document.head.append(style);
    await new Promise(done => setTimeout(done, 300));
    const box = selector => document.querySelector(selector).getBoundingClientRect(), part = document.querySelector(last), wide = innerWidth >= columns;
    part.scrollIntoView({block:"center", behavior:"instant"});
    const at = part.getBoundingClientRect(), out = [box("h1").top >= box(".brand").bottom, !wide || box(".say > :last-child").bottom <= box("#dock").top,
      part.contains(document.elementFromPoint(at.left + Math.min(at.width / 2, 60), at.top + at.height / 2)), document.documentElement.scrollWidth <= innerWidth];
    style.remove();
    return out;
  }, last, columns);
  assert.deepEqual(seen, [true, true, true, true], "More space between letters breaks the first screen");
}

export async function checkHome(page, origin, width) {
  const moving = [1440, 390].includes(width);
  await page.emulate({reducedMotion:moving ? "no-preference" : "reduce"});
  await page.goto(origin + "/");
  await checkField(page);
  await checkExam(page, moving);
  await checkControls(page);
  // The text and the panel below never touch.
  assert(await page.evaluate(() => {
    if (innerWidth < 900) return true;
    const box = selector => document.querySelector(selector).getBoundingClientRect();
    return box(".what").bottom <= box("#dock").top && box("h1").top >= box(".brand").bottom + 2;
  }), "The first screen overlaps at " + width);
  // The line starts beside the sentence under the answer, or well above or below it.
  assert(await page.evaluate(() => {
    const words = document.createRange(), tip = document.getElementById("origin").getBoundingClientRect();
    words.selectNodeContents(document.getElementById("why"));
    return innerWidth < 900 || [...words.getClientRects()].every(line => line.right < tip.left || line.top > tip.bottom + 6 || line.bottom < tip.top - 6);
  }), "The line runs through the words at " + width);
  // Also on a phone, the page says that this agent is made up, and what the limit is.
  assert(await page.evaluate(() => { const note = [...document.querySelectorAll("#dock .fine")].find(e => e.checkVisibility()); return /A made-up agent\..*Our limit: 2 more mistakes\./.test(note?.innerText.replace(/\s+/g, " ")); }));
  if (moving) {
    await page.goto(origin + "/");
    await checkMotion(page, width === 1440 ? "stop" : "open");
  }
  await page.emulate({reducedMotion:"reduce"});
  await checkSpacing(page, origin + "/", ".go .btn", 900);
  await page.goto(origin + "/");
  await checkParts(page);
  await page.goto(origin + "/");
  await checkKeys(page);
  if (width !== 1440) return;
  await checkForced(page, origin + "/");
  // A graphics chip that fails takes the light away, and nothing else.
  const {identifier} = await page.send("Page.addScriptToEvaluateOnNewDocument", {source:"WebGL2RenderingContext.prototype.getShaderParameter = () => false; WebGL2RenderingContext.prototype.getProgramParameter = () => false;"});
  await page.goto(origin + "/");
  await page.waitFor(() => document.getElementById("stage").dataset.drawn);
  assert.deepEqual(await page.evaluate(() => {
    document.getElementById("go").click();
    const scores = document.getElementById("g-old").textContent;
    document.getElementById("g-ship").click();
    return [typeof Scene, Scene, document.getElementById("ans").textContent, /^\d+$/.test(scores), document.getElementById("g-head").textContent];
  }), ["object", null, "Ship it.", true, "Stop was right."], "Without the light, the page still works");
  await page.send("Page.removeScriptToEvaluateOnNewDocument", {identifier});
  // The page as built shows what its own script draws in the same window.
  const own = {...page.viewport};
  await page.setViewport({width:1440, height:800});
  await page.goto(origin + "/");
  await page.waitFor(() => document.getElementById("stage").dataset.drawn);
  await page.evaluate(() => document.fonts.ready.then(() => new Promise(done => setTimeout(done, 300))));
  assert.deepEqual(await drawn(page), still, "Run home/still.mjs --write: the first picture is out of date");
  await page.setViewport(own);
}

// The tool lived at "/" until December 2026. Shared links to it must keep working.
export async function checkOldAddresses(page, origin, redirectTool) {
  const shows = {memo:"#paper", review:"#paper", written:"#paper", replay:"#replay", quick:"#quick", experiment:"#experiment",
    landing:"#experiment", "cov-detail":"#cov-detail", overview:"#overview", compare:"#overview", saved:"#overview", switch:"#switch", "switch-example":"#switch", plan:"#plan"};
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
  // Since January 2027, more parts have pages of their own.
  for (const [name, route, panel] of [["own", "/setup/", "#own"], ["own=50,90,10,20", "/setup/", "#own"], ["answers", "/setup/", "#answers"], ["try", "/setup/", "#try"],
    ["broke", "/research/real-test/", "#broke"], ["real-test", "/research/real-test/", "#broke"], ["tested", "/trust/", "#tested"]]) {
    await page.goto("about:blank");
    await page.goto(origin + "/#" + name);
    await page.waitFor((path, panel) => location.pathname === path && document.readyState === "complete" && Math.abs(document.querySelector(panel).getBoundingClientRect().top) < innerHeight, {args:[route, panel]});
    if (name.includes("=")) await page.waitFor(() => document.getElementById("tasks").value === "50" && document.getElementById("rate").value === "90");
  }
  // A link opened while the page is already there goes the same way. The page's own links stay.
  for (const own of ["how", "proof", "live", "limits", "setup", "not-a-developer"]) {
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
  console.log("Verified " + (Object.keys(shows).length + 8) + " old addresses, a remembered redirect and the page's own links.");
}

export async function checkStatic(page, origin, audit, lab, order, cases, tool) {
  // Test the parser's <noscript> path with script execution off before navigation.
  await page.setJavaScriptEnabled(false);
  try {
    await page.goto(origin + "/");
    const shown = selector => page.evaluate(selector => [...document.querySelectorAll(selector)].filter(e => e.checkVisibility({visibilityProperty:true})).length, selector);
    assert.deepEqual([await page.evaluate(() => document.getElementById("trail").getAttribute("d").length > 100), await shown("#go, .pick, .js, #game, #g-read"), await shown("#fan, .rows")], [true, 0, 2],
      "The first exam should be there, without the controls that need a script");
    await page.goto(origin + "/setup/");
    assert.deepEqual([await shown("#copy, [data-copy], #cmd input"), await shown("#form, #cmd, .three h3, #feas dt")], [0, 8]);
    // The real test shows its whole line, its 26 failures and the answer, and no control that would do nothing.
    await page.goto(origin + "/research/real-test/");
    assert.deepEqual([await shown("#limit, .pick, .step button, .act"), await shown("#fan .miss"), await shown("#dots button"), await page.evaluate(() =>
      [...document.querySelectorAll("#fan .trail")].filter(e => e.checkVisibility()).map(e => e.getTotalLength() > 200 && e.closest("svg").getBoundingClientRect().width > Math.min(300, innerWidth - 60)))], [0, 26, 26, [true]],
    "The real test without a script");
    for (const [route, patterns, target] of [
      ["/", [/Looks like it\./, /But we changed nothing: it was luck\./, /All 3 answers sound fine\. 1 is wrong: order 118\./, /These 100: 35 worse/, /Stop was right\. In 30 other exams, it made 12\.7 more mistakes in 100 tasks/, /39 decisions/, /1 time in 40/, /VERDICT: BLOCK/], "/trust/"],
      ["/setup/", [/VERDICT: BLOCK/, /arci check-change --example/, /Can’t tell yet/, /arci check-change --against main .{1,6} --command 'python -m pytest tests\/agent --junitxml=\{out\}'/, /Nothing changed Ship in over 99 of 100 tries/, /At most 820 task runs: your 20 tasks, 41 times/], tool],
      ["/research/real-test/", [/Without JavaScript you see the first test with our limit of 10 points\./, /Stop\. It is worse by more than you accept\./, /passed all 96 task runs, the new one 70/, /What broke/], lab],
      ["/trust/", [/It trusts your grading/, /24 in 100/, /No outside expert has read the proofs yet/], lab],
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
  console.log("Verified the first exam, the command and its cost, the real test, the tool's notice, evidence and paper links without JavaScript.");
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
    if (route === "/") assert(found.seen > 120 && !found.canvas && /^(?:Looks like it|Ship it)\./.test(found.answer), "The printed home page should give the finished answer: " + found.answer);
  }
  await page.send("Emulation.setEmulatedMedia", {media:""});
  console.log("Verified " + routes.length + " pages on paper.");
}
