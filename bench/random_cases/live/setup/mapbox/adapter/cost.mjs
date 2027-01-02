// Prices, and the sum of a usage log. usage: node cost.mjs usage.jsonl [more.jsonl ...]
//
// The log has two lines for each call: "start" before the request leaves, "end" when it is over. A call
// without an "end" was still open when somebody stopped the run. Nobody knows what it cost, so it counts
// with the most that it can have cost.
import { readFileSync, existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

export const prices = JSON.parse(readFileSync(new URL('./prices.json', import.meta.url), 'utf8'));

// The name in the price list for a model: the same name, or the name with a date behind it.
export function priceName(model) {
  const name = String(model ?? '').replace(/[-@](\d{8}|\d{4}-\d{2}-\d{2})$/, '');
  return name !== '//' && Object.hasOwn(prices, name) ? name : undefined;
}

function usd(name, t) {
  const p = t.input + t.cache_write + t.cache_read > (prices[name].upTo ?? Infinity) ? prices[name].over : prices[name];
  return (t.input * p.input + t.cache_write * p.cacheWrite + t.cache_read * p.cacheRead + t.output * p.output) / 1e6;
}

// The request did not reach the other side, so it cost nothing.
const NOT_SENT = ['ECONNREFUSED', 'ENOTFOUND', 'EAI_AGAIN', 'UND_ERR_CONNECT_TIMEOUT'];
// "1M tokens is roughly 2.5M Unicode characters" (models page of Anthropic). So this is a high count of tokens.
const CHARACTERS_PER_TOKEN = 2.5;

// {usd, sure}. usd is NaN if a model answered that has no price here.
export function costOf(call) {
  if (call.http === 200 && call.output !== null) {
    const name = priceName(call.model);
    return { usd: name ? usd(name, call) : NaN, sure: true };
  }
  if (call.http > 200 || NOT_SENT.includes(call.error)) return { usd: 0, sure: true }; // an error answer has no usage
  const most = { input: 0, cache_write: call.chars / CHARACTERS_PER_TOKEN, cache_read: 0, output: call.max_output };
  const name = priceName(call.asked);
  return { usd: name ? usd(name, most) : NaN, sure: false };
}

export function readLog(path) {
  if (!existsSync(path)) return [];
  const calls = new Map();
  for (const text of readFileSync(path, 'utf8').split('\n').filter((l) => l.trim())) {
    const line = JSON.parse(text);
    calls.set(line.id, { ...calls.get(line.id), ...line });
  }
  return [...calls.values()];
}

// What the log says that is spent, calls without an answer at their most.
export const spent = (path) => readLog(path).reduce((sum, call) => sum + costOf(call).usd, 0);

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const groups = new Map();
  for (const call of process.argv.slice(2).flatMap(readLog)) {
    const model = call.model ?? call.asked;
    for (const key of ['ALL', `model ${model}`, `model ${model}, version ${call.version}`, `model ${model}, mode ${call.task?.split('__')[1] ?? '?'}`]) {
      const g = groups.get(key) ?? { calls: 0, failed: 0, open: 0, tiers: 0, runs: new Set(), input: 0, cache_write: 0, cache_read: 0, output: 0, usd: 0, most: 0, ms: 0 };
      const cost = costOf(call);
      g.calls++;
      if (call.event === 'start') g.open++;
      else if (call.http !== 200) g.failed++;
      if (call.tier && !['default', 'standard'].includes(call.tier)) g.tiers++;
      g.runs.add(`${call.run}|${call.task}`);
      for (const k of ['input', 'cache_write', 'cache_read', 'output']) g[k] += call[k] ?? 0;
      g[cost.sure ? 'usd' : 'most'] += cost.usd;
      g.ms += call.ms ?? 0;
      groups.set(key, g);
    }
  }
  const money = (x, digits) => (Number.isNaN(x) ? 'unknown (a model without a price answered)' : `$${x.toFixed(digits)}`);
  for (const [key, g] of [...groups].sort()) {
    const n = g.runs.size;
    console.log(
      `${key}: ${n} task runs, ${g.calls} calls (${g.failed} failed, ${g.open} without an end), tokens: input ${g.input}, cache write ${g.cache_write}, ` +
        `cache read ${g.cache_read}, output ${g.output}. Cost ${money(g.usd, 4)}, ${money(g.usd / n, 5)} for each task run` +
        (g.most ? `, and at most ${money(g.most, 4)} more for calls without an answer` : '') +
        `. ${(g.calls / n).toFixed(2)} calls and ${(g.ms / n / 1000).toFixed(1)} s of waiting for each task run.` +
        (g.tiers ? ` CAREFUL: ${g.tiers} calls had another service tier, so their price can be different.` : '')
    );
  }
}
