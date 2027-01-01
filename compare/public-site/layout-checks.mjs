// No text may overlap other text, lie under something, be cut off or run off the screen, at any window size.
import assert from "node:assert/strict";
import {openFiles, vector} from "../tests/answer-checks.mjs";

// 1265 by 551 is what a common 1920 by 1080 laptop leaves for a page at 150% scaling.
const sizes = [[320,640],[345,700],[390,760],[480,800],[700,900],[820,1100],[1024,768],[1180,800],[1200,700],[1265,551],[1366,650],[1536,730],[1920,960],[2560,1300]];

// Runs in the page and returns what is wrong inside one element. The slow part, asking what lies on top, is optional.
export function wrong(covers, inside = document.body) {
  const problems = new Set(), boxes = [], seen = new Map(), range = document.createRange();
  const shown = e => { if (!seen.has(e)) seen.set(e, e.checkVisibility({opacityProperty:true, visibilityProperty:true})); return seen.get(e); };
  const at = e => { while (e.parentElement && !e.id && !e.classList.length) e = e.parentElement; return e.tagName.toLowerCase() + (e.id ? "#" + e.id : "." + e.classList[0]); };
  const paints = (top, text) => { // whether anything between the top element and the text's own box has a fill
    for (let e = top; e && !e.contains(text); e = e.parentElement) {
      const style = getComputedStyle(e);
      if (/^(IMG|CANVAS|VIDEO|INPUT|SELECT|TEXTAREA)$/.test(e.tagName) && !e.closest("label")?.contains(text) && style.opacity !== "0") return true;
      if (style.backgroundImage !== "none" || !/^rgba\(.*, 0\)$|transparent/.test(style.backgroundColor)) return true;
    }
    return false;
  };
  const words = document.createTreeWalker(inside, NodeFilter.SHOW_TEXT);
  for (let node; node = words.nextNode();) {
    const e = node.parentElement, text = node.data.trim().replace(/\s+/g, " ").slice(0, 36);
    if (!text || !shown(e) || e.closest("script, style, noscript, option, .skip, .sr")) continue;
    const size = parseFloat(getComputedStyle(e).fontSize);
    range.selectNodeContents(node);
    lines: for (const r of range.getClientRects()) {
      if (r.width < 2 || r.height < 2) continue;
      // The part of the line with ink in it, about from the top of an x to the baseline.
      const middle = r.top + r.height / 2, ink = Math.min(size, r.height) * .32;
      const box = {node, e, text, left:r.left, right:r.right, top:middle - ink + scrollY, bottom:middle + ink + scrollY, scroller:null, floats:null};
      for (let a = e; a && a !== document.documentElement; a = a.parentElement) {
        const style = getComputedStyle(a), b = a.getBoundingClientRect();
        if (/fixed|sticky/.test(style.position)) box.floats = a;
        if (box.scroller || style.overflowX === "visible" && style.overflowY === "visible") continue;
        if (b.width <= 2 || b.height <= 2) continue lines; // for screen readers only
        if (/auto|scroll/.test(style.overflowX + style.overflowY)) {
          box.scroller = a;
          if (r.left > b.right || r.right < b.left || r.top > b.bottom || r.bottom < b.top) continue lines;
        } else if (r.left < b.left - 2 || r.right > b.right + 2 || middle - ink < b.top - 2 || middle + ink > b.bottom + 2) problems.add(`cut off by ${at(a)}: ${text}`);
      }
      if (!box.scroller && (r.right > document.documentElement.clientWidth + 1 || r.left < -1)) problems.add(`off the screen in ${at(e)}: ${text}`);
      boxes.push(box);
    }
  }
  boxes.sort((a, b) => a.top - b.top);
  boxes.forEach((a, i) => {
    for (let j = i + 1; j < boxes.length && boxes[j].top < a.bottom - 1; j++) {
      const b = boxes[j];
      if (a.scroller !== b.scroller || a.floats !== b.floats) continue;
      if (Math.min(a.right, b.right) - Math.max(a.left, b.left) > 1.5) problems.add(`${at(a.e)} and ${at(b.e)} overlap: ${a.text} | ${b.text}`);
    }
  });
  if (covers) {
    const before = scrollY, checked = new Set(), area = inside.getBoundingClientRect();
    const covered = ({e, text}, r, middle) => {
      for (const x of [r.left + 2, (r.left + r.right) / 2, r.right - 2]) {
        const top = document.elementFromPoint(Math.min(Math.max(x, 1), innerWidth - 1), middle);
        let floats = false;
        for (let a = top; a; a = a.parentElement) floats ||= /fixed|sticky/.test(getComputedStyle(a).position);
        if (top && !floats && !e.contains(top) && !top.contains(e) && paints(top, e)) problems.add(`${at(top)} covers ${at(e)}: ${text}`);
      }
    };
    for (let y = Math.max(0, area.top + before - 20), end = area.bottom + before; y < end; y += innerHeight * .8) {
      scrollTo({top:y, behavior:"instant"});
      for (const box of boxes) {
        const middle = (box.top + box.bottom) / 2 - scrollY;
        if (box.scroller || box.floats || checked.has(box) || middle < 2 || middle > innerHeight - 2) continue;
        checked.add(box);
        covered(box, box, middle);
      }
      // What floats is somewhere else after each scroll, so it is measured again.
      for (const {node, e, text} of new Map(boxes.filter(box => box.floats && !box.scroller).map(box => [box.node, box])).values()) {
        range.selectNodeContents(node);
        for (const r of range.getClientRects()) {
          const middle = r.top + r.height / 2;
          if (r.width >= 2 && middle >= 2 && middle <= innerHeight - 2) covered({e, text}, r, middle);
        }
      }
    }
    scrollTo({top:before, behavior:"instant"});
  }
  return [...problems];
}

// The Compare page with real files: the answer, every part opened, and the dialog when it asks.
const opened = [
  ["the example"], ["better whatever is missing"], ["uneven runs"], ["skill-creator, public file 1"], ["names that need care"],
  ["two grades, no choice", "importer"], ["skill-creator, unknown sides", "importer"]
].map(([name, inside]) => ({name, inside, files:vector(name).files}));

// Every recorded failure fits, its curves meet its lines, and the buttons stay where they are.
function failures(wrong) {
  const problems = [], step = document.querySelector(".step"), places = new Set(), wide = innerWidth >= 1180;
  const section = document.getElementById("broke");
  const all = [...document.querySelectorAll("#dots button")];
  for (const button of all) {
    button.click();
    const name = document.getElementById("count").textContent;
    problems.push(...wrong(true, section).map(text => name + ": " + text));
    if (!wide) continue;
    places.add(Math.round(step.getBoundingClientRect().top + scrollY));
    document.querySelectorAll(".split path").forEach((path, i) => {
      const curve = path.getBoundingClientRect(), first = document.querySelectorAll(".runs ol")[i].firstElementChild;
      const mark = getComputedStyle(first, "::before"), middle = first.getBoundingClientRect().top + parseFloat(mark.top) + parseFloat(mark.height) / 2 + parseFloat(mark.borderTopWidth) * (mark.boxSizing === "border-box" ? 0 : 1);
      if (Math.abs((i ? curve.bottom : curve.top) - middle) > 1.5) problems.push(name + ": curve " + (i + 1) + " misses its line");
    });
  }
  all[0].click();
  if (places.size > 1) problems.push("The buttons move between failures: " + [...places].join(", "));
  return [all.length, problems];
}

export async function checkLayout(browser, origin, routes) {
  const work = [...routes, "/404.html"], problems = [];
  let views = 0;
  await Promise.all([0, 1, 2].map(async () => {
    const page = await browser.newPage();
    for (let route; route = work.shift();) {
      let first = true;
      for (const [width, height] of sizes) {
        await page.setViewport({width, height});
        if (first) {
          await page.goto(origin + route);
          await page.evaluate(() => document.fonts.ready.then(() => true));
          first = false;
        }
        // A page that draws its own pictures draws them again a moment after a resize, and says in data-drawn for which size.
        await page.waitFor(() => [...document.querySelectorAll("#stage, [data-drawn]")].every(e => e.dataset.drawn === innerWidth + "x" + innerHeight), {timeoutMs:20000});
        await page.evaluate(() => document.fonts.ready.then(() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => done(true))))));
        const add = list => problems.push(...list.map(text => `${route} at ${width} by ${height}: ${text}`));
        add(await page.evaluate("0, (" + wrong + ")(true)"));
        views++;
        if (route === "/research/real-test/") {
          const [count, found] = await page.evaluate("0, (" + failures + ")(" + wrong + ")");
          assert.equal(count, 26);
          add(found);
          views += count;
        } else {
          add(await page.evaluate("0, (() => { const closed = [...document.querySelectorAll('details:not([open])')]; closed.forEach(e => e.open = true); const found = (" + wrong + ")(true); closed.forEach(e => e.open = false); return found; })()"));
          views++;
        }
        if (route === "/compare/") {
          for (const {name, inside, files} of opened) {
            await page.evaluate(openFiles, files);
            const found = await page.evaluate("0, (() => { const inside = document.getElementById(" + JSON.stringify(inside || "") + ") || document.body; const closed = [...inside.querySelectorAll('details:not([open])')]; closed.forEach(e => e.open = true); const found = (" + wrong + ")(true, inside); closed.forEach(e => e.open = false); return found; })()");
            add(found.map(text => name + ": " + text));
            views++;
            // Not with Escape: Chrome also takes that key as "stop loading" for the tab in front, which is another one.
            if (inside) await page.evaluate(() => document.getElementById("importer").close());
          }
          await page.evaluate(() => document.querySelector("#local [data-action=demo]").click());
        }
      }
    }
  }));
  assert.deepEqual(problems, [], problems.length + " layout problems");
  console.log("Verified the layout of " + views + " views at " + sizes.length + " window sizes.");
}
