// The pictures at the top of the README, drawn from the recorded tests with ARCI's own rule.
//   node docs/assets/src/front_page.mjs --write    draw docs/assets/{front,answers,runs}-{light,dark}.svg
//   node docs/assets/src/front_page.mjs --check    fail if a file differs
import assert from "node:assert/strict";
import {readFileSync, writeFileSync} from "node:fs";
import {runInNewContext} from "node:vm";
import {data} from "../../../compare/public-site/real-test/record.mjs";
import {pluginRuns} from "../../../compare/public-site/plugin-runs.mjs";
import {mark, scene, svg, text, themes} from "./kit.mjs";

const Rule = runInNewContext(readFileSync(new URL("../../../compare/public-site/home/rule.js", import.meta.url), "utf8") + "\nRule");
const changes = data.first.map(round => [...round].map(c => "-0+".indexOf(c) - 1));
assert.equal(Rule.decide(changes, 10).answer, "stop");

// The first screen: one real test, 96 task runs, stop after one round. The other four rounds were not needed.
function front(t) {
  const trail = Rule.trail(changes.flat(), 10), w = 1200, h = 560;
  const picture = scene({x:548, y:262, R:640, id:"f", answer:"stop", box:[0, h], thick:6.5, dot:4.8,
    line:trail.map((e, i) => [i / 480, e]), misses:changes.flat().flatMap((d, i) => d < 0 ? [i + 1] : [])}, t, {wait:.5, grow:2.6});
  const word = (words, share, angle, size, on, anchor = "middle") => {
    const [x, y] = picture.place(share, angle);
    return text(words, x, y + size * .35, size, {fill:t.ink, anchor, weight:on ? 650 : 500, extra:on ? ' class="say"' : ' opacity=".68"'});
  };
  const body = picture.body + mark(24, 34, 1.75, t) + text("ARCI", 98, 78, 50, {weight:650, fill:t.ink, track:-.05}) +
    ["Did that change", "make your AI", "agent worse?"].map((line, i) => text(line, 22, 206 + i * 88, 84, {fill:t.ink, track:-.04})).join("") +
    word("Ship", .84, 24, 54) + word("Can’t tell yet", .985, 0, 40, false, "end") + word("Stop", .84, -25, 62, true) +
    text("old version", 30, 492, 38, {fill:t.soft}) + text("96 of 96 passed", 30, 536, 38, {fill:t.ink, weight:650}) +
    text("new version", 352, 492, 38, {fill:t.soft}) + text("70 of 96", 352, 536, 38, {fill:t.stop, weight:650});
  // The answer lights up when the line gets there.
  const css = picture.css + ".say{animation:say .5s ease-out 3.05s both}@keyframes say{from{opacity:.68}to{opacity:1}}";
  return svg(w, h, "Did that change make your AI agent worse? One real test: the old version passed 96 of 96, the new one 70 of 96. ARCI says stop.", {...picture, css, body});
}

// The three answers, side by side.
function answers(t) {
  const curve = (end, to) => Array.from({length:41}, (_, i) => [i / 40 * end, to ? to * 1.12 * (i / 40) ** .85 : Math.sin(i / 40 * 7) * .2 * (i / 40) ** .5]);
  const parts = [["ship", "Ship", curve(.42, 1)], ["unclear", "Can’t tell yet", curve(1, 0)], ["stop", "Stop", curve(.3, -1)]]
    .map(([answer, name, line], i) => {
      const x = i * 410, picture = scene({x:x + 18, y:130, R:350, B:15, id:"a" + i, box:[0, 300], answer, line, thick:5}, t);
      return {defs:picture.defs, body:picture.body + text(name, x + 8, 334, 62, {fill:t.ink, track:-.045})};
    });
  return svg(1200, 360, "The three answers: ship, can’t tell yet, and stop", {defs:parts.map(p => p.defs).join(""), body:parts.map(p => p.body).join("")});
}

// Two real edits of a Claude Code plugin. The line follows the scores that ARCI printed after each round.
function runs(t) {
  const [cut, added] = pluginRuns();
  const lines = [cut, added].map(({rounds}) => [[0, 0], ...rounds.map(r => {
    const score = Math.max(r.pass, r.block);
    return [r.round / 20, (r.pass > r.block ? 1 : -1) * Math.max(0, Math.log(score) / Math.log(40))];
  })]);
  assert.deepEqual([cut.rounds.length, cut.rounds.at(-1).verdict, added.rounds.length, added.rounds.at(-1).verdict], [11, "BLOCK", 20, "INCONCLUSIVE"]);
  assert(lines[0].at(-1)[1] < -1 && lines[0].at(-2)[1] > -1 && lines[1].at(-1)[1] > .9 && lines[1].at(-1)[1] < 1);
  const parts = [["stop", "One instruction deleted", "Stop at round 11", lines[0]], ["unclear", "One word limit added", "Can’t tell yet after 20", lines[1]]].map(([answer, edit, verdict, line], i) => {
    const x = i * 620, picture = scene({x:x + 20, y:206, R:540, B:16, rings:20, id:"r" + i, box:[0, 420], answer, line, thick:5.5}, t);
    const steps = line.slice(1, -1).map(([share, e]) => { const [px, py] = picture.place(Math.sqrt(share), Math.sign(e) * 16 * Math.min(1, Math.abs(e))); return `<circle cx="${px.toFixed(1)}" cy="${py.toFixed(1)}" r="5"/>`; }).join("");
    const numbers = [5, 10, 15, 20].map(k => { const [px, py] = picture.place(Math.sqrt(k / 20), i ? -12.5 : 12.5); return text(String(k), px - 12, py + 8, 26, {fill:t.soft, anchor:"end"}); }).join("");
    return {defs:picture.defs, body:picture.body + `<g fill="${t.ink}">${steps}</g>` + numbers + text(edit, x + 8, 416, 46, {fill:t.ink, track:-.04}) + text(verdict, x + 9, 466, 38, {weight:650, fill:answer === "stop" ? t.stop : t.ink})};
  });
  return svg(1200, 490, "Two recorded edits of a Claude Code plugin. One instruction deleted: stop at round 11. One word limit added: can’t tell yet after 20 rounds.", {defs:parts.map(p => p.defs).join(""), body:parts.map(p => p.body).join("")});
}

export const pictures = Object.fromEntries(Object.entries({front, answers, runs}).flatMap(([name, draw]) => Object.entries(themes).map(([mode, t]) => [`${name}-${mode}.svg`, draw(t)])));

if (process.argv[1]?.endsWith("front_page.mjs")) {
  assert(["--write", "--check"].includes(process.argv[2]), "Usage: node docs/assets/src/front_page.mjs --write|--check");
  for (const [name, picture] of Object.entries(pictures)) {
    const file = new URL("../" + name, import.meta.url);
    if (process.argv[2] === "--write") writeFileSync(file, picture);
    else assert.equal(readFileSync(file, "utf8"), picture, name + " is out of date: node docs/assets/src/front_page.mjs --write");
    console.log(name, Math.round(picture.length / 1024) + " KB");
  }
}
