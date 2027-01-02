#!/usr/bin/env node
// One run of the apify-mcp-server tool-call cases for ARCI.
//   node run.mjs --version docs --model gpt-6-luna --out result.xml [--cases cases.txt] [--parallel 4]
// All tasks of the case list, or only the one in ARCI_CHANGE_CASE. One request per task, graded with THEIR
// resolveFirstToolMatch(). No tool is executed. The models are in models.mjs, and every run has to name one.
//   ANTHROPIC_API_KEY or OPENAI_API_KEY   the key for the model     ANTHROPIC_BASE_URL, OPENAI_BASE_URL   as in the SDKs
//   APIFY_EVAL_USAGE    usage log, default usage/usage.jsonl        APIFY_EVAL_MAX_USD   stop when the log has cost this much
//   APIFY_EVAL_TRY_SECONDS   longest time for one try, default 90
// Exit codes: 0 all passed, 1 a task failed, 3 an API call or the set-up failed (ARCI then counts the run as lost).
import fs from 'node:fs';
import path from 'node:path';
import { parseArgs } from 'node:util';
import { ask, KEYS, TRY_SECONDS } from './ask.mjs';
import { readCaseFiles, resolveFirstToolMatch } from './lib/graders.mjs';
import { dollars, known, MODELS } from './models.mjs';
import { buildRequest, loadVersion } from './request.mjs';

const W = import.meta.dirname;
const { values: o } = parseArgs({ options: { version: { type: 'string' }, model: { type: 'string' }, out: { type: 'string' }, cases: { type: 'string', default: `${W}/cases.txt` }, parallel: { type: 'string', default: '4' } } });
const SUITE = 'apify-mcp-server.evals.pr';
const usageLog = process.env.APIFY_EVAL_USAGE || `${W}/usage/usage.jsonl`;
const maxUsd = Number(process.env.APIFY_EVAL_MAX_USD || 'Infinity');

// Everything that can be wrong before the first call is checked before the first call.
function refuse(why) { console.error(why); process.exit(3); }
process.on('uncaughtException', refuse); // a broken set-up is no failed task
const { model } = o;
if (!Object.hasOwn(MODELS, model ?? '')) refuse(`--model has to be one of ${Object.keys(MODELS).join(', ')}, not ${model}`);
if (!process.env[KEYS[MODELS[model].company]]) refuse(`${model} needs ${KEYS[MODELS[model].company]}`);
if (!(maxUsd >= 0)) refuse('APIFY_EVAL_MAX_USD is no amount of dollars');
if (!(TRY_SECONDS > 0)) refuse('APIFY_EVAL_TRY_SECONDS is no number of seconds');
if (!o.out || !fs.existsSync(path.dirname(path.resolve(o.out)))) refuse('--out needs a file in a folder that exists');

function log(line) { fs.mkdirSync(path.dirname(usageLog), { recursive: true }); fs.appendFileSync(usageLog, `${JSON.stringify(line)}\n`); }
function spent() {
    if (maxUsd === Infinity || !fs.existsSync(usageLog)) return 0;
    return fs.readFileSync(usageLog, 'utf8').split('\n').filter(Boolean).reduce((sum, line) => sum + (JSON.parse(line).usd ?? 0), 0);
}

/** Why an answer cannot be graded, or undefined. It was paid for all the same. */
function trouble(answer) {
    const served = known(answer.served);
    if (!served) return `the unknown model ${answer.served} answered. The log has it at the highest price of models.mjs`;
    if (served !== model) return `${answer.served} answered, not ${model}`;
    if (!answer.complete) return `the answer is not complete (${answer.stop})`;
}

function grade(testCase, calls) {
    if (calls[0]?.broken) return { isMatch: false, comment: `${calls[0].toolName}: the arguments are no JSON: ${calls[0].input}` };
    return resolveFirstToolMatch(calls, testCase.expectedTools, testCase.expectedArgs);
}

async function runTask(version, testCase) {
    const started = Date.now();
    const seconds = () => (Date.now() - started) / 1000;
    let tries = 0;
    const about = { at: new Date().toISOString(), version: o.version, case: testCase.id, pair: process.env.ARCI_CHANGE_ROUND ?? null, model };
    const lost = (comment) => ({ id: testCase.id, status: 'error', comment, text: '', seconds: seconds() });
    let answer;
    try {
        if (spent() >= maxUsd) throw new Error(`the budget of $${maxUsd} is used up`);
        answer = await ask(buildRequest(version, testCase, model), () => { tries += 1; });
    } catch (error) {
        // No answer is no failed task. A rate limit, an outage or a wrong key must not look like a worse prompt.
        const comment = error.status ? `API error ${error.status}: ${error.message}` : `${error}`;
        log({ ...about, usd: 0, seconds: seconds(), tries, error: comment.slice(0, 300) });
        return lost(comment);
    }
    const why = trouble(answer);
    const { isMatch, comment } = grade(testCase, answer.calls);
    log({ ...about, served_by: answer.served, ...answer.usage, usd: dollars(answer.served, answer.usage), seconds: seconds(), tries, stop: answer.stop, request: answer.request, ...(why ? { error: why } : { passed: isMatch }) });
    if (why) return lost(why);
    return { id: testCase.id, status: isMatch ? 'pass' : 'fail', comment: `${comment} [stop: ${answer.stop}]`, text: answer.text.slice(0, 300), seconds: seconds() };
}

// XML 1.0 has no control characters, not even escaped ones.
const esc = (s) => String(s).replace(/[^\t\n\r\u0020-\uD7FF\uE000-\uFFFD]/g, '?').replace(/[<>&"\n\r\t]/g, (c) => `&#${c.charCodeAt(0)};`);
function junit(results) {
    const count = (s) => results.filter((r) => r.status === s).length;
    const rows = results.map((r) => {
        const inner = { pass: '', fail: `<failure message="${esc(r.comment)}"/>`, error: `<error message="${esc(r.comment)}"/>` }[r.status];
        return `<testcase classname="${SUITE}" name="${esc(r.id)}" time="${r.seconds.toFixed(3)}">${inner}<system-out>${esc(`${r.comment}\n${r.text}`)}</system-out></testcase>`;
    });
    return `<?xml version="1.0" encoding="utf-8"?>\n<testsuites><testsuite name="${SUITE}" tests="${results.length}" failures="${count('fail')}" errors="${count('error')}" timestamp="${new Date().toISOString()}" id="${process.pid}">\n${rows.join('\n')}\n</testsuite></testsuites>\n`;
}

const wanted = process.env.ARCI_CHANGE_CASE;
const listed = new Set(fs.readFileSync(o.cases, 'utf8').split('\n').map((l) => l.trim()).filter((l) => l && !l.startsWith('#')));
const all = readCaseFiles(`${W}/src/7b7a209/evals/cases/pr`).filter((c) => listed.has(c.id));
if (all.length !== listed.size) { console.error(`${o.cases} names ${listed.size} tasks, but only ${all.length} exist`); process.exit(3); }
const chosen = wanted === undefined ? all : all.filter((c) => `${SUITE}::${c.id}` === wanted);
if (chosen.length === 0) { console.error(`no task is named ${wanted}`); process.exit(3); }

const version = loadVersion(o.version);
const results = [];
let errorsInARow = 0;
const queue = [...chosen];
await Promise.all(Array.from({ length: Math.min(Number(o.parallel), queue.length) }, async () => {
    for (let c = queue.shift(); c; c = queue.shift()) {
        // If nobody answers, the other tasks of a run of all tasks are not tried. They count as errors too.
        const down = errorsInARow >= 4;
        const r = down ? { id: c.id, status: 'error', comment: 'not tried after 4 API errors in a row', text: '', seconds: 0 } : await runTask(version, c);
        if (!down) errorsInARow = r.status === 'error' ? errorsInARow + 1 : 0;
        results.push(r);
    }
}));
results.sort((a, b) => (a.id < b.id ? -1 : 1));
fs.writeFileSync(o.out, junit(results));
for (const r of results.filter((x) => x.status !== 'pass')) console.log(`${r.status} ${r.id}: ${r.comment}`);
console.log(`${o.version}, ${model}: ${results.filter((r) => r.status === 'pass').length} of ${results.length} passed`);
process.exitCode = results.some((r) => r.status === 'error') ? 3 : results.some((r) => r.status === 'fail') ? 1 : 0;
