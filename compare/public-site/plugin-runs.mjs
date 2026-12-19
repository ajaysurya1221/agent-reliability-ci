// The two printed Claude Code reports are the source of the chart, including
// their rounded evidence scores. No model calls or statistical reruns here.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";

const reports = [
  {
    id:"v1-v3", sha:"87a5037f48802a8857ac2a8bf51ba5da77243996844b0f56e9e18f2b96479be1",
    totals:[64, 43, 11, 23, 41, 2, 0.00350762, 57.3692, "BLOCK"]
  },
  {
    id:"v1-v2", sha:"22d312229adf94afe84079f82b252421592355c38baf2b9adacaa1da5417f74a",
    totals:[117, 115, 20, 5, 112, 3, 33.5466, 0.0426373, "INCONCLUSIVE"]
  }
];

function table(text, header) {
  const start = text.indexOf(header);
  assert(start >= 0, "Missing " + header);
  const rows = text.slice(start).split("\n\n", 1)[0].split("\n").slice(1);
  assert(rows.length);
  return rows.map(line => line.split("|").slice(1, -1).map(cell => cell.trim()));
}

function load({id, sha, totals}) {
  const file = new URL(`../../docs/results/plugin-eval-2026-11-30/${id}-report.txt`, import.meta.url);
  const text = readFileSync(file, "utf8").replaceAll("\r\n", "\n");
  assert.equal(createHash("sha256").update(text).digest("hex"), sha, "Unreviewed report " + id);
  assert(text.startsWith("arci check-change plan: 6 tasks, 20 rounds, at most 41 launches including discovery."));
  const counts = text.match(/^Old version passed (\d+) of (\d+) task runs\. New version passed (\d+) of \2\.$/m);
  assert(counts);
  const [old, pairs, next] = counts.slice(1).map(Number);
  const rounds = [];
  for (const cells of table(text, "| Round | Pairs |")) {
    assert.equal(cells.length, 11);
    const [round, pairs, minus, zero, plus, errors, pass, block] = cells.slice(0, 8).map(Number);
    assert.equal(round, rounds.length + 1);
    assert.equal(pairs, 6 * round);
    assert.equal(errors, 0);
    assert.equal(minus + zero + plus, pairs);
    const previous = rounds.at(-1);
    if (previous) {
      assert.equal(previous.verdict, "INCONCLUSIVE", "Report continues after a crossing");
      assert(minus >= previous.minus && zero >= previous.zero && plus >= previous.plus);
    }
    assert(pass > 0 && block > 0 && pass < 40);
    const verdict = block >= 40 ? "BLOCK" : "INCONCLUSIVE";
    assert.deepEqual(cells.slice(8), ["False", block >= 40 ? "True" : "False", verdict]);
    rounds.push({round, pairs, minus, zero, plus, pass, block, verdict});
  }
  const last = rounds.at(-1);
  assert.deepEqual([old, next, last.round, last.minus, last.zero, last.plus,
    last.pass, last.block, last.verdict], totals);
  assert.equal(last.pairs, pairs);
  assert.equal(old - next, last.minus - last.plus);
  assert(text.includes(`VERDICT: ${last.verdict} (exit ${last.verdict === "BLOCK" ? 1 : 2})`));
  assert(text.includes(`${last.round} of 20 registered rounds supplied`));
  assert(text.includes(`Absolute passes: baseline ${old}, candidate ${next}.`));

  // This table lists tasks with losses or errors. It omits tasks with wins alone.
  let losses = 0;
  for (const row of table(text, "| Task | Pairs |")) {
    const [n, baseline, candidate, minus, zero, plus, errors] = row.slice(1).map(Number);
    assert.equal(n, last.round);
    assert.equal(errors, 0);
    assert.equal(minus + zero + plus, n);
    assert.equal(baseline - candidate, minus - plus);
    if (row[0].startsWith("inconclusive-")) assert.deepEqual([baseline, candidate], [11, 0]);
    losses += minus;
  }
  assert.equal(losses, last.minus);
  return {id, old, next, rounds};
}

export function pluginRuns() {
  return reports.map(load);
}
