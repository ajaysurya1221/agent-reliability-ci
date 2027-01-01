// The strip on the home page: 100 pairs of real exams, each pair from one and the same version. The first draw is fixed: it
// shows the average, and the page says that we picked it.
import assert from "node:assert/strict";
import {versions} from "./study.mjs";

const pairs = versions.flatMap(({tasks, passed}) => [...Array(15).keys()].map(i => (passed[2 * i + 1] - passed[2 * i]) / tasks * 100));
// A small random generator with a start value, so every build draws the same.
const from = seed => () => { seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
const draw = seed => { const next = from(seed), left = [...pairs]; return Array.from({length:100}, () => left.splice(Math.floor(next() * left.length), 1)[0]); };
const count = list => [list.filter(d => d < 0).length, list.filter(d => d > 0).length, list.filter(d => !d).length];
const share = count(pairs).map(n => Math.round(n / pairs.length * 100));
assert.deepEqual([share, pairs.length], [[35, 36, 29], 1080]);

let seed = 1;
while (count(draw(seed)).join() !== share.join()) seed++;
export const marks = draw(seed).map((d, i) => `<i${d < 0 ? ' class="down"' : d ? "" : ' class="same"'} style="--d:${Math.min(15, Math.abs(d)).toFixed(1)};--i:${i}"></i>`).join("");
