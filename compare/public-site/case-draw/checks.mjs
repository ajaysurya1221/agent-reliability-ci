// The picture on the page about Random Case Draw, with the keyboard, for every draw. The expected words come from draws.json.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";

export const route = "/research/random-case-draw/";
const {tasks, draws} = JSON.parse(readFileSync(new URL("draws.json", import.meta.url), "utf8")), START = 8;

// What a reader can see: the height of each column in dots, the words beside it, and if a column covers a label.
const seen = () => {
  const columns = [...document.querySelectorAll("#field i")], boxes = columns.map(e => e.getBoundingClientRect());
  const words = [...document.querySelectorAll(".draws .plot p span")].map(e => {
    const range = document.createRange();
    range.selectNodeContents(e);
    return range.getBoundingClientRect();
  });
  const [up, down] = document.querySelectorAll("#field div"), line = up.getBoundingClientRect().bottom, frame = document.querySelector(".draws .plot").getBoundingClientRect();
  return {
    dots:boxes.map(box => Math.round(box.height / (up.clientHeight / 8))),
    stands:boxes.every((box, i) => !box.height || Math.abs((i < columns.length / 2 ? box.bottom : box.top) - line) < 3),
    covers:boxes.some(box => box.height && (box.bottom > frame.bottom || words.some(word => box.left < word.right && box.right > word.left && box.top < word.bottom && box.bottom > word.top))),
    panel:document.querySelector(".draws .says").innerText.replace(/\s+/g, " ").trim(),
    label:document.getElementById("field").getAttribute("aria-label"),
    size:[document.documentElement.scrollWidth, document.querySelector(".draws").getBoundingClientRect().height, down.clientHeight]
  };
};
const digits = drawn => [...drawn].map(one => parseInt(one, 36)), number = n => n.toLocaleString("en-US");
const mean = of => number(Math.round(draws.reduce((sum, draw) => sum + of(draw), 0) / draws.length));
const rules = {
  cases:["Random Case Draw", ({random_cases:[, pairs]}) => tasks + 2 * pairs],
  plain:["ARCI’s default rule", ({default_rule:[, rounds]}) => tasks * (1 + 2 * rounds)],
  order:["Random Launch Order", ({random_order:[, rounds]}) => tasks * (1 + 2 * rounds)]
};

export async function checkDraws(page, width) {
  const now = () => page.evaluate(seen), opened = await now();
  const expected = (i, rule) => {
    const draw = draws[i], [name, runs] = rules[rule];
    return {dots:rule === "cases" ? digits(draw.drawn) : Array(tasks).fill(draw[{plain:"default_rule", order:"random_order"}[rule]][1]), stands:true, covers:false,
      panel:`${name} needed ${number(runs(draw))} runs to say Ship That is right. In these recordings, both versions passed almost equally often. Average of all ${draws.length} draws: ${mean(runs)} runs Draw again Draw ${i + 1} of ${draws.length}`,
      label:`${tasks} tasks as columns of dots. With Random Case Draw, single tasks were drawn, ${draw.random_cases[1]} pairs of runs in all, and ${draw.drawn.split("0").length - 1} tasks were never drawn. With the default rule, every task ran in each of ${draw.default_rule[1]} rounds, and with Random Launch Order in each of ${draw.random_order[1]}.`,
      size:opened.size};
  };
  assert.deepEqual(opened, expected(START, "cases"));
  assert.equal(opened.size[0], width);
  assert.deepEqual([rules.cases, rules.plain, rules.order].map(([, runs]) => runs(draws[START])), [338, 530, 1590]);
  // The arrow keys go through the three rules, and the picture keeps its size.
  await page.evaluate(() => document.getElementById("cases").focus());
  for (const rule of ["order", "plain", "cases"]) {
    await page.key("ArrowLeft");
    assert.deepEqual(await now(), expected(START, rule), rule);
  }
  // Every draw with the button, and the two older rules for some of them.
  const wrong = [];
  for (let step = 1; step <= (width === 1280 ? draws.length : 60); step++) {
    await page.evaluate(() => document.getElementById("again").focus());
    await page.key("Enter");
    const i = (START + step) % draws.length;
    for (const [rule, id] of step % 20 ? [["cases"]] : [["plain", "plain"], ["order", "in-order"], ["cases", "cases"]]) {
      if (id) await page.evaluate(id => document.getElementById(id).click(), id);
      try { assert.deepEqual(await now(), expected(i, rule)); } catch (error) { wrong.push([i + 1, rule, error.message.slice(0, 600)]); }
    }
  }
  assert.deepEqual(wrong.slice(0, 2), []);
  if (width === 1280) assert.deepEqual(await now(), opened, "After the last draw comes the first one again");
  assert.match(await page.evaluate(() => document.getElementById("command").textContent),
    /^pip install 'agent-reliability-ci>=3\.17\.0'\narci check-change \\\n  --baseline '.+' \\\n  --candidate '.+' \\\n  --rule random-cases$/);
}
