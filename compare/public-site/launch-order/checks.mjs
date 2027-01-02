// The picture on the page about Random Launch Order, with the keyboard, for every draw. The expected words come from draws.json.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";

export const route = "/research/random-launch-order/";
const {passed_in_first_launch:first, passed_in_second_launch:second, draws, totals, other_campaign:other} = JSON.parse(readFileSync(new URL("draws.json", import.meta.url), "utf8"));

// What a reader can see: the numbers beside the bars, the answer, and the sides with the good minutes.
const seen = () => {
  const shown = selector => [...document.querySelectorAll(selector)].filter(e => e.checkVisibility({visibilityProperty:true}));
  const middle = document.querySelector("#comb").getBoundingClientRect();
  return {
    passed:shown("#order .side strong > span").map(e => +e.textContent),
    panel:shown(".says p, .says strong").map(e => e.innerText.replace(/\s+/g, " ").trim()),
    marks:shown("#comb .mark").map(e => [e.dataset.said, Math.round((e.getBoundingClientRect().left + 1 - middle.left) / middle.width * 40)]),
    up:[...document.querySelectorAll("#comb b")].map(b => b.firstChild.getBoundingClientRect().bottom < middle.top + middle.height / 2 ? "O" : "N").join(""),
    wide:document.documentElement.scrollWidth
  };
};
const said = {PASS:["Ship", "s"], BLOCK:["Stop", "t"], INCONCLUSIVE:["Can’t tell", "c"]};
const truth = "In truth, both sides are the same version.";

export async function checkOrder(page, width) {
  // The page opens with the drawn order. One choice back with the keyboard, the old version always runs first.
  const now = () => page.evaluate(seen), opened = await now();
  assert.deepEqual([opened.passed, opened.marks, opened.panel[3], opened.panel[4]], [[80, 69], [["s", 35]], "Ship", "after round 35. That is right."]);
  await page.evaluate(() => document.getElementById("chance").focus());
  await page.key("ArrowLeft");
  const still = await now();
  assert.deepEqual([still.passed, still.marks, still.up, still.wide], [[93, 56], [["t", 4]], "O".repeat(40), width]);
  assert.deepEqual(still.panel.slice(0, 6), ["The new version looks 37 points worse.", "It ran second in all 40 rounds.", "ARCI’s default rule says", "Stop", "after round 4. That is wrong.", truth]);
  assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll("#how tbody tr:has(td)")].map(row => [...row.cells].slice(1).map(cell => +cell.textContent))),
    [totals, other.totals].flatMap(found => ["random_order", "default_rule"].map(rule => ["PASS", "INCONCLUSIVE", "BLOCK"].map(verdict => found[rule][verdict]))));
  // One choice further, then every draw with the button.
  await page.key("ArrowRight");
  assert(await page.evaluate(() => document.activeElement.id === "chance" && document.activeElement.checked));
  const wrong = [];
  for (const [i, {first:order, random_order:[verdict, round], default_rule:[control, last]}] of (width === 1280 ? draws : draws.slice(0, 12)).entries()) {
    const {passed, panel, marks, up, wide} = await now();
    const side = old => Math.round([...order].reduce((sum, one, j) => sum + ((one === "O") === old ? first[j] : second[j]), 0) / 6);
    const words = panel.join(" "), [word, letter] = said[verdict];
    const right = passed.join() === [side(true), side(false)].join() && up === order && wide === width && panel[3] === word && panel[5] === truth &&
      panel[1] === `It ran second in ${order.split("O").length - 1} of 40 rounds.` &&
      panel[0].includes(String(Math.abs(side(true) - side(false)) || "the same")) && panel[0].includes("worse") === side(false) < side(true) &&
      words.includes(`after ${verdict === "INCONCLUSIVE" ? "all 40 rounds" : "round " + round}.`) && words.includes(`Draw ${i + 1} of 400`) &&
      marks.join() === (letter === "c" ? "" : letter + "," + round) && !words.includes("undefined") &&
      panel[6] === "ARCI’s default rule " + {PASS:verdict === "PASS" ? `says ship too, after round ${last}.` : `says ship, after round ${last}. That is right.`, BLOCK:`says stop, after round ${last}. That is wrong.`,
        INCONCLUSIVE:`can’t tell${verdict === "INCONCLUSIVE" ? " either" : ""}, after all 40 rounds.`}[control];
    if (!right) wrong.push([i + 1, passed, panel, marks, up, order]);
    await page.evaluate(() => document.getElementById("again").focus());
    await page.key("Enter");
  }
  assert.deepEqual(wrong.slice(0, 2), []);
  if (width === 1280) assert((await now()).panel.join(" ").includes("Draw 1 of 400"), "After the last draw comes the first one");
  assert.match(await page.evaluate(() => document.getElementById("command").textContent),
    /^pip install 'agent-reliability-ci>=3\.16\.0'\narci check-change \\\n  --baseline '.+' \\\n  --candidate '.+' \\\n  --rule random-order$/);
  // With a forced dark palette, the button keeps dark words on its white ground, also under the mouse.
  page.media["forced-colors"] = "active";
  await page.emulate({colorScheme:"dark"});
  assert.deepEqual(await page.evaluate(() => [getComputedStyle(document.getElementById("again"))].map(e => [e.color, e.backgroundColor])), [["rgb(7, 28, 40)", "rgb(255, 255, 255)"]]);
  delete page.media["forced-colors"];
  delete page.media["prefers-color-scheme"];
  await page.emulate();
  // Back to the other choice. It says the same as before.
  await page.evaluate(() => document.getElementById("chance").focus());
  await page.key("ArrowLeft");
  assert.deepEqual(await now(), still);
}
