// The finding page. Every pair is also checked against Python while the page is built.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import test from "node:test";
import {bib, count, description, dots, fingerprint, headline, missingGrades, missingPage, side, title} from "../public-site/missing.mjs";

const saved = JSON.parse(readFileSync(new URL("../../research/compare-check/terminal-bench.json", import.meta.url), "utf8"));

test("the downloaded pairs give every number on the page", () => {
  const gaps = missingGrades(), html = missingPage(gaps, "<time>today</time>").replaceAll("&nbsp;", " ");
  const [head, ...rows] = gaps.csv.trimEnd().split("\n").map(line => line.split(","));
  const at = name => head.indexOf(name), number = (row, name) => Number(row[at(name)]);
  assert.equal(rows.length, 2016);
  for (const row of rows) for (const side of ["first", "second"]) {
    assert.equal(number(row, side + "_passed") + number(row, side + "_failed") + number(row, side + "_no_grade"), 445);
  }
  assert.equal(fingerprint(gaps.csv), saved["fingerprint of all pairs"]);
  const swap = {first:"second", second:"first"};
  assert.notEqual(fingerprint(gaps.csv.replace(/(first|second)(?=(?:,(?:first|second|cannot tell))*$)/gm, word => swap[word])), saved["fingerprint of all pairs"]);
  const wins = keep => {
    const clear = rows.filter(keep).filter(row => row[at("winner_gaps_left_out")] !== "cannot tell");
    return [clear.length, clear.filter(row => row[at("winner_gaps_counted_both_ways")] === "cannot tell").length];
  };
  const most = row => Math.max(number(row, "first_no_grade"), number(row, "second_no_grade"));
  assert.deepEqual(wins(() => true), [1330, 146]);
  assert.deepEqual(wins(row => most(row) <= 44), [1201, 80]);
  assert.deepEqual(wins(row => most(row) <= 10), [767, 34]);
  const undone = rows.filter(row => row[at("winner_gaps_left_out")] !== row[at("winner_gaps_counted_both_ways")]);
  assert.equal(undone.filter(row => row[at("winner_gaps_counted_as_fails")] === row[at("winner_gaps_left_out")]).length, 122);
  assert(undone.every(row => ["cannot tell", row[at("winner_gaps_left_out")]].includes(row[at("winner_gaps_counted_as_fails")])));
  for (const text of ["146 of them", "1 in 15", "80 (1 in 15)", "34 (1 in 23)", "122 of the 146", "311 of the 659", "2.3%",
    "183 fails and leaves out 476", "we count 1,336 pairs with a clear winner", "98 of them, 1 in 14, again each pair on its own", "37 of 1,208, 1 in 33", "have 43.2% and 57.3%", "435 of the 445 runs", "333 of all 496 runs", "give 42.5% and 41.5%", " 51 submissions fit a row exactly", "For 6 of them", "18 of these fit a row. With every gap as a fail, none does", "the 146 cases cannot all happen at once"]) assert(html.includes(text), text);
  assert(html.match(/<h1>(.*?)<\/h1>/)[1].replace(/<[^>]*>/g, "") === headline && html.includes(`<title>${title}</title>`));
  assert(title.length <= 65 && description.length <= 160 && !/<script/.test(html));
  assert(!/\b(?:first|only) tool\b|guarantee|proves?\b/i.test(html.replace(/<style>[\s\S]*?<\/style>/, "")));
  assert(bib.includes("url = {https://arcievals.com/research/missing-grades/}"));
});

test("a reversed winner would be seen, whichever side comes first", () => {
  const winner = side("a", Array(89).fill("PEEEE")), loser = side("b", Array(89).fill("FEEEE"));
  for (const sides of [[winner, loser], [loser, winner]]) {
    const {counted, pairs} = count(sides);
    assert.equal(pairs[0].ignored.word, sides[0] === winner ? "first" : "second");
    assert.deepEqual(["ignored, settled, could be undone", "undone, other winner", "undone, other side could be ahead"].map(name => counted[name]), [1, 1, 1]);
  }
});

test("a range that touches zero names no winner", () => {
  // The same 89 tests as in test_results_page.py. Their range ends 0.0000000009 above zero.
  const tests = [["PFFFF", "PFFFE"], ["PFFEE", "PPFFF"], ["PFEEE", "PPPFF"], ["PFFFE", "PPPFF"], ["FFFFF", "PFEEE"],
    ...Array(4).fill(["PFFFE", "PPPPF"]), ...Array(2).fill(["FFFFF", "PPFEE"]), ...Array(78).fill(["FFFFF", "FFFFF"])];
  const sides = [0, 1].map(i => side("ab"[i], tests.map(pair => pair[i])));
  for (const order of [sides, [...sides].reverse()]) {
    const {pairs:[{ignored}], counted} = count(order);
    assert(Math.max(ignored.low, -ignored.high) > 0 && Math.max(ignored.low, -ignored.high) < 1e-9);
    assert.equal(counted["ignored, settled"], 0);
  }
});

test("the picture draws one dot for each clear win", () => {
  for (const across of [38, 70]) {
    // Each path covers whole 10×10 tiles, so its area is 100 for each dot.
    const areas = [...dots(saved, across).matchAll(/ d="([^"]+)"/g)].map(([, path]) => {
      let x = 0, y = 0, area = 0;
      for (const [, letter, a, b] of path.matchAll(/([MHVv])([\d.]+)(?: ([\d.]+))?/g)) {
        const [toX, toY] = letter === "M" ? [+a, +b] : letter === "H" ? [+a, y] : [x, letter === "v" ? y + +a : +a];
        if (letter !== "M") area += x * toY - toX * y;
        [x, y] = [toX, toY];
      }
      const [, startX, startY] = path.match(/^M([\d.]+) ([\d.]+)/);
      return Math.abs(area + x * startY - startX * y) / 200;
    });
    assert.deepEqual(areas, [146, 1184]);
  }
});
