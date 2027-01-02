#!/usr/bin/env node
// Runs the tool-selection eval of mapbox/mcp-server for ARCI, with the project's own runner.
//
//   node adapter/eval-adapter.mjs --model claude-haiku-5-5 --version today --out result.xml
//
// Without ARCI_CHANGE_CASE it runs all tasks of the list that the model can do, with it only the task of that
// name. The result is JUnit XML with one testcase for each task. The versions are in versions.json, the models
// with their prices in prices.json.
//
//   ANTHROPIC_BASE_URL, OPENAI_BASE_URL   the address of the API, for the company of the model
//   LIVE_ALLOW_PAID=yes  needed for every address that is not this computer
//   LIVE_USAGE_LOG       a file that gets two lines for each model call (default usage.jsonl in the main folder)
//   LIVE_MAX_USD         emergency stop: no new run starts once the log says that this much is spent
//   LIVE_CONCURRENCY     how many tasks run at the same time if all run (default 8, as in the project)
import { spawn } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { randomBytes } from 'node:crypto';
import { basename, dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { priceName, prices, readLog, spent } from './cost.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const main = resolve(here, '..');
const CLASS = 'tool-selection';

function stop(code, message) {
  console.error(`eval-adapter: ${message}`);
  process.exit(code);
}

const args = process.argv.slice(2);
const option = (name) => (args.includes(name) ? args[args.indexOf(name) + 1] : undefined);
const versionName = option('--version');
const out = option('--out') && resolve(option('--out'));
const versions = JSON.parse(readFileSync(join(here, 'versions.json'), 'utf8'));
const version = versions[versionName];
const model = option('--model');
if (!version?.server || !out || !model) stop(2, 'usage: eval-adapter.mjs --model MODEL --version NAME --out FILE.xml');
if (model === '//' || !Object.hasOwn(prices, model)) {
  stop(2, `${JSON.stringify(model)} is not in prices.json. Known models: ${Object.keys(prices).filter((m) => m !== '//').join(', ')}`);
}

const xml = (s) =>
  String(s)
    .replace(/[^\t\n\r\x20-\uD7FF\uE000-\uFFFD]/g, '?')
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

function writeReport(results) {
  const count = (kind) => results.filter((r) => r.kind === kind).length;
  const cases = results.map((r) => {
    const inner = r.kind === 'pass' ? '' : `<${r.kind} message="${xml(r.why)}"/>`;
    const notes = r.notes ? `<system-out>${xml(r.notes)}</system-out>` : '';
    return `  <testcase classname="${CLASS}" name="${xml(r.name)}" time="${(r.seconds ?? 0).toFixed(3)}">${inner}${notes}</testcase>`;
  });
  writeFileSync(
    out,
    `<?xml version="1.0" encoding="utf-8"?>\n<testsuites>\n <testsuite name="mapbox-tool-selection" tests="${results.length}" ` +
      `failures="${count('failure')}" errors="${count('error')}" timestamp="${new Date().toISOString()}">\n${cases.join('\n')}\n </testsuite>\n</testsuites>\n`,
    { flag: 'wx' }
  );
}

// --- which tasks
const all = readFileSync(join(main, version.cases), 'utf8').split('\n').map((l) => l.trim()).filter((l) => l && !l.startsWith('#'));
const wanted = process.env.ARCI_CHANGE_CASE;
const possible = all.filter((id) => prices[model].modes.includes(id.split('__')[1]));
const names = wanted === undefined ? possible : possible.filter((id) => id === wanted);
if (!names.length) {
  writeReport([]);
  stop(2, `there is no task ${JSON.stringify(wanted)} for ${model}`);
}
const short = names.map((id) => id.slice(CLASS.length + 2)); // without "tool-selection::"

// --- money
const COMPANIES = {
  anthropic: { address: 'ANTHROPIC_BASE_URL', usual: 'https://api.anthropic.com', key: 'ANTHROPIC_API_KEY' },
  openai: { address: 'OPENAI_BASE_URL', usual: 'https://api.openai.com/v1', key: 'OPENAI_API_KEY' }
};
const company = COMPANIES[prices[model].company];
const base = process.env[company.address] || company.usual;
const local = ['127.0.0.1', 'localhost', '[::1]'].includes(new URL(base).hostname);
const log = resolve(process.env.LIVE_USAGE_LOG || join(main, 'usage.jsonl'));
if (!local && process.env.LIVE_ALLOW_PAID !== 'yes') {
  stop(3, `${new URL(base).origin} costs money. Set LIVE_ALLOW_PAID=yes, or ${company.address} to the fake server`);
}
// Without a key the SDK looks for other sign-ins on this computer. Those must not pay for this test.
if (!local && !process.env[company.key]) stop(3, `${company.key} is not set`);
if (process.env.LIVE_MAX_USD) {
  const most = Number(process.env.LIVE_MAX_USD);
  const already = spent(log); // not a number if a model without a price answered, and that stops too
  if (!(already < most)) stop(4, `the log says that $${already.toFixed(4)} are spent, and LIVE_MAX_USD is ${most}. Nothing was started`);
}

// --- the project's own runner, unchanged
const harness = resolve(main, version.harness);
const evals = join(harness, 'evals/tool-selection');
const flow = join(dirname(out), `${basename(out, '.xml')}-eval`);
if (existsSync(flow) || existsSync(out)) stop(5, `${flow} or ${out} exists already. The runner would take old answers from there`);
mkdirSync(flow, { recursive: true });
const unique = (list) => [...new Set(list)];
// The project's code gets only these variables of ours. So no other key, address, header or setting of this
// computer can reach it. HOME is an empty folder.
const KEEP = ['PATH', 'TMPDIR', 'TEMP', 'TMP', 'LANG', 'LC_ALL', 'HTTPS_PROXY', 'https_proxy', 'NO_PROXY', 'no_proxy',
  'NODE_EXTRA_CA_CERTS', 'SSL_CERT_FILE', 'ARCI_CHANGE_ROUND', 'ARCI_CHANGE_ARM'];
const env = Object.fromEntries(KEEP.filter((name) => process.env[name] !== undefined).map((name) => [name, process.env[name]]));
const home = join(flow, 'home');
mkdirSync(home);
const run = randomBytes(6).toString('hex');
Object.assign(env, {
  HOME: home,
  [company.address]: base,
  [company.key]: local ? 'no-key-for-the-fake-server' : process.env[company.key],
  EVAL_PROVIDER: prices[model].company,
  EVAL_SERVER_ROOT: resolve(main, version.server),
  EVAL_CASES: unique(short.map((n) => n.split('__')[0])).join(','),
  EVAL_MODES: unique(short.map((n) => n.split('__')[1])).join(','),
  LIVE_USAGE_LOG: log,
  LIVE_MAX_USD: process.env.LIVE_MAX_USD ?? '',
  LIVE_VERSION: versionName,
  LIVE_RUN_ID: run,
  LIVE_CASES_JSON: join(evals, 'cases.json')
});
// The fetch of Node uses a proxy only if it is told to.
if (!local && (env.HTTPS_PROXY || env.https_proxy)) env.NODE_USE_ENV_PROXY = '1';
const concurrency = names.length === 1 ? 1 : Number(process.env.LIVE_CONCURRENCY || 8);
const child = spawn(
  process.execPath,
  [
    '--import', pathToFileURL(join(here, 'usage-log.mjs')).href, '--import', 'tsx',
    join(evals, 'run-eval.mjs'),
    '--flow', flow, '--variant', 'baseline', '--model', model, '--reps', '1',
    '--concurrency', String(concurrency), '--timeout-s', '600', '--approve-harness'
  ],
  { cwd: harness, env, stdio: ['ignore', 'inherit', 'inherit'] }
);
const code = await new Promise((done) => {
  child.on('error', (e) => { console.error(e.message); done(-1); });
  child.on('exit', (c, signal) => done(c ?? `signal ${signal}`));
});

// --- the result of each task
const rows = (name) => {
  const path = join(flow, 'baseline', name);
  if (!existsSync(path)) return new Map();
  const lines = readFileSync(path, 'utf8').split('\n').filter((l) => l.trim());
  return new Map(lines.map((l) => { const row = JSON.parse(l); return [row.prompt_id, row]; }));
};
const done = rows('results.jsonl');
const failed = rows('errors.jsonl');
// The API reports a tool search that could not run inside a normal answer. That is an outage, no choice of the model.
const OUTAGE = /found: error: (unavailable|too_many_requests|execution_time_exceeded)/;
// OpenAI can report a breakdown inside a normal answer too. Only these three ends come from the model.
const ENDS = ['completed', 'max_output_tokens', 'content_filter'];
// The runner looks at the model of the last call only. Here every call of the task counts.
const others = new Map(readLog(log).filter((c) => c.run === run && c.model && priceName(c.model) !== model).map((c) => [c.task, c.model]));

const results = short.map((name) => {
  const row = done.get(name);
  if (!row) {
    const e = failed.get(name);
    return { name, kind: 'error', seconds: e?.latency_s, why: e ? `${e.failure_class}: ${e.error}` : `the runner ended (${code}) without a result` };
  }
  const trace = readFileSync(join(flow, 'baseline', 'traces', `${name}_rep0.json`), 'utf8');
  const notes = JSON.stringify({ trajectory: row.trajectory, status: row.status, model: row.model, usage: row.usage, grade: row.grade, unstubbed: row.unstubbed, retries: row.meta?.retries ?? 0 });
  const common = { name, seconds: row.latency_s, notes };
  const outage = trace.match(OUTAGE);
  if (outage) return { ...common, kind: 'error', why: `tool search did not run (${outage[1]})` };
  if (others.has(name)) return { ...common, kind: 'error', why: `${others.get(name)} answered a call, not ${model}` };
  if (prices[model].company === 'openai' && !ENDS.includes(row.stop_reason)) {
    return { ...common, kind: 'error', why: `the API ended the answer with ${row.stop_reason}` };
  }
  // The project keeps these two out of its averages. Here they are the agent's own failure.
  if (row.status !== 'ok') return { ...common, kind: 'failure', why: `the answer ended with ${row.status}` };
  return row.grade.pass === 1 ? { ...common, kind: 'pass' } : { ...common, kind: 'failure', why: row.explanation.pass };
});
// Notes that the runner keeps only for itself. The answers and transcripts stay.
for (const name of ['_state.json', 'home', 'baseline/ref', 'baseline/progress.txt']) rmSync(join(flow, name), { recursive: true, force: true });
writeReport(results);
// Exit 3 is "no result" for ARCI. So a campaign whose first run lost tasks has no first pair, and starts again with all tasks.
const lost = !process.env.ARCI_CHANGE_CASE && results.some((r) => r.kind === 'error');
process.exit(lost ? 3 : results.every((r) => r.kind === 'pass') ? 0 : 1);
