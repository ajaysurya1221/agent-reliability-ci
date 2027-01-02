#!/usr/bin/env node
// Expected cost of one run of one task, from the real request sizes. No model call.
//   node cost.mjs MODEL OLD NEW [cases file] [seconds per run]
// Plays a campaign: a random task, once with each version, one run after the other, and a prompt cache that lives
// 5 minutes at Anthropic and 30 minutes at OpenAI.
import fs from 'node:fs';
import { readCaseFiles } from './lib/graders.mjs';
import { dollars, MODELS } from './models.mjs';
import { buildRequest, loadVersion } from './request.mjs';

const W = import.meta.dirname;
const [model, old = 'before-docs', now = 'docs', file = 'cases.txt', secondsPerRun = '3'] = process.argv.slice(2);
if (!Object.hasOwn(MODELS, model ?? '')) { console.error(`the first argument is one of ${Object.keys(MODELS).join(', ')}`); process.exit(3); }
const openai = MODELS[model].company === 'OpenAI';
const CACHE_SECONDS = openai ? 1800 : 300;
// What the API adds for the use of tools (platform.claude.com). OpenAI's pages give no number.
const EXTRA = { 'claude-haiku-5-5': 286, 'claude-sonnet-5-6': 285 }[model] ?? 0;
const ids = fs.readFileSync(`${W}/${file}`, 'utf8').trim().split('\n');
const cases = readCaseFiles(`${W}/src/7b7a209/evals/cases/pr`).filter((c) => ids.includes(c.id));
function size(version, testCase) {
    const r = buildRequest(version, testCase, model);
    return { fixed: JSON.stringify(r.tools) + JSON.stringify(r.system ?? r.input[0]), own: JSON.stringify(r.messages ?? r.input.slice(1)).length };
}
const sides = [old, now].map((name) => {
    const version = loadVersion(name);
    return cases.map((c) => size(version, c));
});
// Assumptions: characters per token, output tokens (thinking included), does the cache help.
const ASSUMED = [
    ['low', 3.6, 80, true],
    ['likely', 3.0, 250, true],
    ['likely, no cache at all', 3.0, 250, false],
    ['high', 2.5, 1000, false],
];
let state = 317;
function random() {
    state = (state * 1103515245 + 12345) % 2147483648;
    return state / 2147483648;
}
for (const [name, perToken, out, cache] of ASSUMED) {
    for (const pairs of [40, 1000]) {
        const last = new Map();
        let t = 0;
        let usd = 0;
        let hits = 0;
        let tokens = 0;
        for (let i = 0; i < pairs; i += 1) {
            const k = Math.floor(random() * cases.length);
            for (const side of sides) {
                const { fixed, own } = side[k];
                const n = fixed.length / perToken + EXTRA;
                const m = own / perToken;
                t += Number(secondsPerRun);
                tokens += n + m;
                const hit = cache && t - (last.get(fixed) ?? -1e9) < CACHE_SECONDS;
                if (hit) hits += 1;
                last.set(fixed, t);
                const write = !hit && (cache || name === 'high');
                usd += dollars(model, { input_tokens: m + (hit || write ? 0 : n), cache_creation_input_tokens: write ? n : 0, cache_read_input_tokens: hit ? n : 0, output_tokens: out });
            }
        }
        const runs = pairs * 2;
        console.log(`${model} ${name.padEnd(24)} ${String(pairs).padStart(4)} pairs: ${Math.round(tokens / runs)} input + ${out} output tokens a run, ${Math.round((100 * hits) / runs)}% cache hits, $${(usd / runs).toFixed(6)} a run`);
    }
}
const all = sides.flat();
const fixed = all.map((s) => s.fixed.length);
const mean = (list) => Math.round(list.reduce((a, b) => a + b, 0) / list.length);
console.log(`characters a request: same in every call of a tool set ${mean(fixed)} (${Math.min(...fixed)} to ${Math.max(...fixed)}), own part ${mean(all.map((s) => s.own))}; ${new Set(all.map((s) => s.fixed)).size} different prefixes`);
