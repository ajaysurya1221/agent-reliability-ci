// Tests the page about trust through the DOM: the six boxes, and single exams from the recordings. Whatever a visitor does
// there, nothing around it may move.
import assert from "node:assert/strict";
import {checkControls} from "./home-checks.mjs";
import {route} from "./trust/page.mjs";

// Where every part of the page stands.
const places = page => page.evaluate(() => {
  window.places = () => [...document.querySelectorAll("main :is(h2, h3, p:not(.hold p), button, li, svg, #mine), footer")].map(e => Math.round(e.getBoundingClientRect().top + scrollY)).join();
});

// All 64 ways to tick the boxes. What goes wrong shows beside an open box, and is hidden or crossed out beside a ticked one.
const checkBoxes = page => page.evaluate(async () => {
  const boxes = [...document.querySelectorAll("#conditions input")], sum = document.getElementById("sum"), faults = [], seen = new Set();
  const shown = e => e.checkVisibility({visibilityProperty:true}) && !getComputedStyle(e).textDecorationLine.includes("line-through");
  const expect = (ok, text) => ok || faults.push(text);
  const calm = document.createElement("style");
  calm.textContent = "* { transition: none !important; }"; // the end of each change, not the way there
  document.head.append(calm);
  expect(boxes.length === 6 && boxes.every(e => !e.checked) && sum.textContent === "0 of 6 hold. The 1 in 40 needs all six.", "The start");
  for (let state = 1; state <= 64; state++) {
    boxes.forEach((e, i) => { if (e.checked !== !!(state % 64 >> i & 1)) document.querySelector(`label[for="${e.id}"]`).click(); });
    const n = boxes.filter(e => e.checked).length;
    expect(sum.textContent === (n === 6 ? "All six hold. Then the 1 in 40 holds for your test." : `${n} of 6 ${n === 1 ? "holds" : "hold"}. The 1 in 40 needs all six.`), "State " + state + ": " + sum.textContent);
    for (const e of boxes) {
      const [what, risk] = e.closest("li").querySelectorAll("p");
      expect(shown(what) && shown(risk) === !e.checked && risk.textContent.startsWith("If not: "), "State " + state + ": the words beside " + e.id);
    }
    seen.add(places());
  }
  expect(seen.size === 1, "The boxes move the page");
  calm.remove();
  return faults;
});

// 1,200 exams with a fixed chance. Each sentence fits a recorded exam, the count is right, and the dots show the last twenty.
const checkExams = page => page.evaluate(() => {
  const took = document.getElementById("took"), dots = [...document.querySelectorAll("#mine i")], real = Math.random, faults = [], kinds = [], seen = new Set([places()]);
  const expect = (ok, text) => ok || faults.push(text), times = kind => kinds.filter(k => k === kind).length, number = n => n.toLocaleString("en");
  let seed = 7;
  Math.random = () => (seed = seed * 48271 % 2147483647) / 2147483647;
  for (let n = 1; n <= 1200; n++) {
    document.getElementById("take").click();
    const [head, rest] = [took.querySelector("b").textContent, took.childNodes[1].textContent.trim()], [before, tasks, after = before] = rest.match(/\d+/g).map(Number);
    const kind = after < before ? "worse" : after > before ? "better" : "the same";
    kinds.push(kind);
    expect(head === `It looks ${kind}.` && rest.endsWith("That was luck.") === (kind === "worse"), n + ": " + took.textContent);
    expect(EXAMS.some(([all, old, next]) => all === tasks && old.includes(before) && next.includes(after)), n + ": no such exams, " + rest);
    expect(took.querySelector("span").textContent === `${number(n)} so far: ${number(times("worse"))} worse, ${number(times("better"))} better, ${number(times("the same"))} the same.`, n + ": the count");
    expect(dots.map(e => e.className).join() === [...kinds.slice(-20).map(k => k === "worse" ? "worse" : "even"), ...Array(20).fill("")].slice(0, 20).join(), n + ": the dots");
    seen.add(places());
  }
  Math.random = real;
  expect(seen.size === 1, "The exams move the page");
  // The page says 24 in 100. So many draws come close to it.
  expect(Math.abs(times("worse") / 12 - +document.querySelector(".duel .stop").textContent.match(/\d+/)[0]) < 4, "Worse in " + times("worse") + " of 1,200");
  return faults.slice(0, 9);
});

// Tab goes to a box and to the button, Space and Enter use them, and the focus stays. A new visit starts from nothing.
async function checkKeyboard(page) {
  const active = () => page.evaluate(() => [document.activeElement.id, !!document.activeElement.checked, document.getElementById("sum").textContent.slice(0, 6), document.querySelectorAll("#mine .worse, #mine .even").length]);
  await page.evaluate(() => {
    const heading = document.querySelector("#conditions h2");
    heading.tabIndex = -1;
    heading.focus();
  });
  await page.key("Tab");
  await page.key("Space");
  assert.deepEqual(await active(), ["c1", true, "1 of 6", 20]);
  await page.key("Space");
  assert.deepEqual(await active(), ["c1", false, "0 of 6", 20]);
  await page.reload();
  await page.evaluate(() => document.getElementById("take").focus());
  await page.key("Enter");
  await page.key("Space");
  assert.deepEqual(await active(), ["take", false, "0 of 6", 2]);
  assert.deepEqual(await page.evaluate(() => [localStorage.length, sessionStorage.length, history.state, document.cookie]), [0, 0, null, ""], "The page keeps something");
}

export async function checkTrust(page, origin, width) {
  await page.goto(origin + route);
  await places(page);
  assert.deepEqual(await checkBoxes(page), []);
  assert.deepEqual(await checkExams(page), []);
  await checkKeyboard(page);
  await checkControls(page);
  // A screen reader hears the two lines that change, and no more.
  assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll("[role=status], [aria-live]")].map(e => e.id)), ["sum", "took"]);
  if (width !== 1440) return;
  // Without JavaScript, the six conditions are a plain list, and nothing is there that would do nothing.
  await page.setJavaScriptEnabled(false);
  try {
    await page.goto(origin + route);
    assert.deepEqual(await page.evaluate(() => [...["input, button, legend, .risk, #sum, #took, #mine", "#conditions li h3", "#conditions li p"].map(part =>
      [...document.querySelectorAll("main :is(" + part + ")")].filter(e => e.checkVisibility()).length)]), [0, 6, 6]);
  } finally {
    await page.setJavaScriptEnabled(true);
  }
}
