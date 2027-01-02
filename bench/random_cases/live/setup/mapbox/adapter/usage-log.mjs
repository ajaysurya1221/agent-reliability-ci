// Loaded before the project's runner (node --import). Writes two lines for each call of the Messages API of
// Anthropic or the Responses API of OpenAI: "start" before the request leaves, "end" with the token numbers that
// the API returned. It changes nothing in the request or the answer. If the first line cannot be written, the
// call does not happen. No header and no key is written, only the request id of the answer.
import { appendFileSync, readFileSync } from 'node:fs';
import { costOf, spent } from './cost.mjs';

const log = process.env.LIVE_USAGE_LOG;
const limit = process.env.LIVE_MAX_USD ? Number(process.env.LIVE_MAX_USD) : Infinity;
const prompts = new Map(
  JSON.parse(readFileSync(process.env.LIVE_CASES_JSON, 'utf8')).map((c) => [c.prompt, c.id])
);
const real = globalThis.fetch;
// OpenAI keeps the conversation: a later request has only the new part and the id of the answer before it.
const earlier = new Map();
let count = 0;

const write = (line) => appendFileSync(log, JSON.stringify(line) + '\n');

globalThis.fetch = async function (input, init) {
  const url = String(input?.url ?? input);
  const api = /\/v1\/(messages|responses)(\?|$)/.exec(url)?.[1];
  if (!log || !api) return real(input, init);
  const sent = typeof init?.body === 'string' ? init.body : Buffer.from(init?.body ?? '').toString();
  let body = {};
  try { body = JSON.parse(sent); } catch { /* not ours to judge */ }
  const before = earlier.get(body.previous_response_id);
  const deferred = (body.tools ?? []).some((t) => String(t.type ?? '').startsWith('tool_search'));
  const name = prompts.get((body.messages ?? body.input)?.[0]?.content);
  const task = before?.task ?? (name ? `${name}__${deferred ? 'deferred' : 'eager'}` : null);
  const call = api === 'messages' ? (body.messages ?? []).filter((m) => m.role === 'assistant').length + 1 : (before?.call ?? 0) + 1;
  const chars = sent.length + (before?.chars ?? 0);
  const max_output = body.max_tokens ?? body.max_output_tokens ?? 128000;
  // The most that this call can cost has to fit. Open calls count at their most too, so the limit holds. The SDK
  // sees a broken connection, and the run ends as an error.
  const all = spent(log) + costOf({ asked: body.model, chars, max_output }).usd;
  if (!(all <= limit)) throw new Error(`the call was not sent: with it, the log could reach $${all.toFixed(4)}, and LIVE_MAX_USD is ${limit}`);
  const id = `${process.env.LIVE_RUN_ID}-${++count}`;
  write({
    event: 'start', id, time: new Date().toISOString(),
    run: process.env.LIVE_RUN_ID,
    pair: process.env.ARCI_CHANGE_ROUND ?? null,
    side: process.env.ARCI_CHANGE_ARM ?? null,
    version: process.env.LIVE_VERSION,
    task, call, asked: body.model ?? null, chars, max_output
  });
  const end = { event: 'end', id, http: 0, model: null, stop: null, input: null, cache_write: null, cache_read: null, output: null };
  const start = performance.now();
  const finish = () => write({ ...end, ms: Math.round(performance.now() - start) });
  let res, text;
  try {
    res = await real(input, init);
    text = await res.text();
  } catch (e) {
    end.error = e?.cause?.code ?? e?.name ?? 'error';
    finish();
    throw e;
  }
  end.http = res.status;
  end.request = res.headers.get('request-id') ?? res.headers.get('x-request-id');
  try {
    const answer = JSON.parse(text);
    const u = answer.usage;
    end.model = answer.model ?? null;
    end.stop = answer.stop_reason ?? answer.incomplete_details?.reason ?? answer.error?.code ?? answer.error?.type ?? answer.status ?? null;
    if (u && api === 'messages') {
      end.input = u.input_tokens;
      end.cache_write = u.cache_creation_input_tokens ?? 0;
      end.cache_read = u.cache_read_input_tokens ?? 0;
      end.output = u.output_tokens;
    } else if (u) {
      // Here input_tokens is the whole prompt, with the tokens that were read from the cache or written to it.
      end.cache_write = u.input_tokens_details?.cache_write_tokens ?? 0;
      end.cache_read = u.input_tokens_details?.cached_tokens ?? 0;
      end.input = u.input_tokens - end.cache_write - end.cache_read;
      end.output = u.output_tokens;
    }
    end.tier = answer.service_tier ?? u?.service_tier;
    if (api === 'responses' && answer.id) earlier.set(answer.id, { task, call, chars: chars + text.length });
  } catch { end.stop = 'not JSON'; }
  finish();
  return new Response(text, { status: res.status, statusText: res.statusText, headers: res.headers });
};
