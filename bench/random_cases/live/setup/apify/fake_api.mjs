#!/usr/bin/env node
// A stand-in for the Anthropic Messages API and the OpenAI Responses API on 127.0.0.1. It costs nothing.
//   node fake_api.mjs --port 8317 --mode oracle --log logs/fake.jsonl --cases <dir of case files> [--bodies DIR]
// Modes:
//   oracle     the first expected tool with the expected arguments
//   wrong      a tool of the request that is not expected (or a text if there is none)
//   wrongargs  the expected tool, but every expected argument is changed (no expected arguments: like wrong)
//   text       only a text, no tool call;  refusal: the model refuses
//   madeup     made-up behaviour that depends on the text of the tool descriptions (see behaviour() below)
//   badjson    the expected tool, but its arguments are cut off (only possible at OpenAI, else like oracle)
//   cut        the right answer, but the API says that it was cut at the token limit
//   failed     status 200, but the answer says that the API failed (only at OpenAI, else like e500)
//   othermodel, unknownmodel   the right answer, but another model or an unknown one gave it
//   e429 e500 e529  an API error every time;  flaky429: every third request gets a 429
//   hang       no answer at all;  slowfirst: the first request gets no answer, all others the right one
//   --good-first N   the first N requests still get the oracle answer (trouble that starts in the middle)
//   --bad-for K      after K more requests everything is good again
// It wants a made-up key from each company, so a key that goes to the wrong company is seen. No header is written down.
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';

const arg = (name, fallback) => { const i = process.argv.indexOf(`--${name}`); return i < 0 ? fallback : process.argv[i + 1]; };
const mode = arg('mode', 'oracle');
const logFile = arg('log');
const bodies = arg('bodies');
const cases = fs.readdirSync(arg('cases')).filter((f) => f.endsWith('.json')).flatMap((f) => JSON.parse(fs.readFileSync(path.join(arg('cases'), f), 'utf8')));
const byQuery = new Map(cases.map((c) => [c.query, c]));
if (byQuery.size !== cases.length) throw new Error('two cases have the same query');
const PREFIX = 'mcp__apify__';
const bare = (n) => (n.startsWith(PREFIX) ? n.slice(PREFIX.length) : n);
const est = (chars) => Math.ceil(chars / 3.6);
const FAKE_KEYS = { anthropic: 'not-a-key', openai: 'Bearer not-a-key-either' };
// What the Responses API of OpenAI knows of the fields that a request of run.mjs can have. Anything else gets a 400.
const OPENAI_FIELDS = ['model', 'input', 'tools', 'tool_choice', 'reasoning', 'max_output_tokens', 'prompt_cache_options', 'store', 'service_tier'];
const inCache = new Set();
let count = 0;

/** Made-up pass chances, only so that a dry campaign has something to find. No real model was asked. */
function behaviour(testCase, tools) {
    const search = tools.find((t) => bare(t.name) === 'search-apify-docs')?.description ?? '';
    const total = tools.reduce((n, t) => n + (t.description ?? '').length, 0) / Math.max(1, tools.length);
    if (total < 200) return testCase.expectedArgs ? 0.55 : 0.75; // cut descriptions
    if (testCase.expectedTools.includes('search-apify-docs') && !search.includes('Use this when the user asks')) return 0.4;
    return 0.98;
}

function texts(content) { return typeof content === 'string' ? [content] : content.filter((b) => b.type === 'text' || b.type === 'input_text').map((b) => b.text); }

function answer(body, mode) {
    const tools = body.tools ?? [];
    const messages = body.messages ?? body.input;
    const userTexts = messages.filter((m) => m.role === 'user').flatMap((m) => texts(m.content));
    const testCase = userTexts.map((t) => byQuery.get(t.trim())).find(Boolean);
    const isSecondTurn = messages.some((m) => m.role === 'assistant');
    const text = (t) => ({ content: [{ type: 'text', text: t }], stop: 'end_turn' });
    if (isSecondTurn || !testCase) return { testCase, ...text(testCase ? 'I would have called that tool.' : 'ok') };
    const expected = tools.find((t) => testCase.expectedTools.includes(bare(t.name)));
    const other = tools.find((t) => !testCase.expectedTools.includes(bare(t.name)));
    const call = (tool, input) => ({ content: [{ type: 'tool_use', id: `toolu_fake_${count}`, name: tool.name, input }], stop: 'tool_use' });
    let kind = mode;
    if (mode === 'madeup') kind = Math.random() < behaviour(testCase, tools) ? 'oracle' : (testCase.expectedArgs && Math.random() < 0.5 ? 'wrongargs' : 'text');
    if (kind === 'refusal') return { testCase, content: [], stop: 'refusal' };
    if (!['wrong', 'wrongargs', 'text'].includes(kind)) return { testCase, ...(expected ? call(expected, testCase.expectedArgs ?? {}) : text('no expected tool here')) };
    if (kind === 'wrongargs' && expected && testCase.expectedArgs) return { testCase, ...call(expected, Object.fromEntries(Object.keys(testCase.expectedArgs).map((k) => [k, 'something else']))) };
    if (kind === 'text' || !other) return { testCase, ...text('This is how you do it, from memory.') };
    return { testCase, ...call(other, {}) };
}

/** Tokens as each company counts them. The part up to the cache mark is written to the cache once and then read. */
function usageOf(body, own, fixed, output) {
    const seen = inCache.has(fixed);
    inCache.add(fixed);
    const kept = est(fixed.length);
    if (body.input) return { input_tokens: est(own) + kept, input_tokens_details: { cached_tokens: seen ? kept : 0, cache_write_tokens: seen ? 0 : kept }, output_tokens: output, output_tokens_details: { reasoning_tokens: 0 }, total_tokens: est(own) + kept + output };
    return { input_tokens: est(own), cache_creation_input_tokens: seen ? 0 : kept, cache_read_input_tokens: seen ? kept : 0, output_tokens: output };
}

/** The answer in OpenAI's format. */
function response(a, body, model, usage, mode) {
    const output = a.content.map((b, i) => (b.type === 'tool_use'
        ? { type: 'function_call', id: `fc_fake_${count}_${i}`, call_id: `call_fake_${count}_${i}`, name: b.name, arguments: mode === 'badjson' ? '{"query": "cut o' : JSON.stringify(b.input), status: 'completed' }
        : { type: 'message', id: `msg_fake_${count}_${i}`, role: 'assistant', status: 'completed', content: [{ type: 'output_text', text: b.text, annotations: [] }] }));
    if (a.stop === 'refusal') output.push({ type: 'message', id: `msg_fake_${count}`, role: 'assistant', status: 'completed', content: [{ type: 'refusal', refusal: 'I cannot help with that.' }] });
    const cut = a.stop === 'max_tokens';
    return { id: `resp_fake_${count}`, object: 'response', created_at: 0, model, output: mode === 'failed' ? [] : [{ type: 'reasoning', id: `rs_fake_${count}`, summary: [] }, ...output], status: mode === 'failed' ? 'failed' : cut ? 'incomplete' : 'completed', incomplete_details: cut ? { reason: 'max_output_tokens' } : null, error: mode === 'failed' ? { code: 'server_error', message: 'made-up failure of the fake server' } : null, service_tier: body.service_tier, usage };
}

const server = http.createServer((req, res) => {
    const chunks = [];
    req.on('data', (c) => chunks.push(c));
    req.on('end', () => {
        const url = new URL(req.url, 'http://x');
        const send = (status, value, headers = {}) => { res.writeHead(status, { 'content-type': 'application/json', 'request-id': `req_fake_${count}`, 'x-request-id': `req_fake_${count}`, ...headers }); res.end(JSON.stringify(value)); };
        if (req.method === 'POST' && url.pathname === '/v1/messages/count_tokens') return send(200, { input_tokens: est(Buffer.concat(chunks).length) });
        const openai = url.pathname === '/v1/responses';
        if (req.method !== 'POST' || (url.pathname !== '/v1/messages' && !openai)) {
            if (logFile) fs.appendFileSync(logFile, `${JSON.stringify({ other: `${req.method} ${url.pathname}` })}\n`);
            return send(404, { type: 'error', error: { type: 'not_found_error', message: 'not here' } });
        }
        count += 1;
        const raw = Buffer.concat(chunks).toString();
        const body = JSON.parse(raw);
        const refuse = (status, message) => { if (logFile) fs.appendFileSync(logFile, `${JSON.stringify({ n: count, status, message })}\n`); send(status, { type: 'error', error: { type: 'invalid_request_error', message } }); };
        if (openai ? req.headers.authorization !== FAKE_KEYS.openai : req.headers['x-api-key'] !== FAKE_KEYS.anthropic) return refuse(401, 'a key of another company, or none');
        const strange = openai ? Object.keys(body).filter((k) => !OPENAI_FIELDS.includes(k)) : [];
        if (strange.length) return refuse(400, `unknown fields: ${strange}`);
        const bad = count - Number(arg('good-first', '0'));
        const now = bad > 0 && bad <= Number(arg('bad-for', 'Infinity')) ? mode : 'oracle';
        const a = answer(body, now);
        if (now === 'cut') a.stop = 'max_tokens';
        // What is the same in every call of a tool set, and what only this question has.
        const fixed = JSON.stringify([body.tools ?? [], body.system ?? body.input?.[0]]);
        const own = JSON.stringify(body.messages ?? body.input.slice(1)).length;
        const output = now === 'cut' ? (body.max_tokens ?? body.max_output_tokens) : est(JSON.stringify(a.content).length) + 20;
        const error = { e429: [429, 'rate_limit_error'], e500: [500, 'api_error'], e529: [529, 'overloaded_error'] }[now === 'flaky429' && count % 3 === 1 ? 'e429' : now === 'failed' && !openai ? 'e500' : now];
        const silent = now === 'hang' || (now === 'slowfirst' && count === 1);
        const model = { othermodel: body.model === 'gpt-6-luna' ? 'gpt-6.1-terra' : body.model === 'claude-haiku-5-5' ? 'claude-sonnet-5-6' : openai ? 'gpt-6-luna' : 'claude-haiku-5-5', unknownmodel: 'mystery-1' }[now] ?? body.model;
        const usage = error || silent ? null : usageOf(body, own, fixed, output);
        const { messages, input, tools, system, ...settings } = body;
        if (logFile) {
            fs.appendFileSync(logFile, `${JSON.stringify({ n: count, at: new Date().toISOString(), api: openai ? 'openai' : 'anthropic', case: a.testCase?.id ?? null, turn: (messages ?? input).length, chars: { fixed: fixed.length, own, body: raw.length }, tools: (tools ?? []).length, settings, status: silent ? 'no answer' : error ? error[0] : 200, answered_as: model, usage, answer: error || silent ? null : a.content.map((b) => (b.type === 'tool_use' ? `${bare(b.name)}(${JSON.stringify(b.input)})` : `text:${b.text.slice(0, 40)}`)) })}\n`);
        }
        if (bodies) { fs.mkdirSync(bodies, { recursive: true }); fs.writeFileSync(path.join(bodies, `${String(count).padStart(5, '0')}.json`), JSON.stringify({ query: url.search, beta: req.headers['anthropic-beta'] ?? null, body }, null, 1)); }
        if (silent) return;
        if (error) return send(error[0], { type: 'error', error: { type: error[1], message: 'made-up error of the fake server' } }, { 'retry-after': '0' });
        if (openai) return send(200, response(a, body, model, usage, now));
        const message = { id: `msg_fake_${count}`, type: 'message', role: 'assistant', model, content: a.content, stop_reason: a.stop, stop_sequence: null, usage };
        if (!body.stream) return send(200, message);
        res.writeHead(200, { 'content-type': 'text/event-stream', 'request-id': `req_fake_${count}` });
        const ev = (type, data) => res.write(`event: ${type}\ndata: ${JSON.stringify({ type, ...data })}\n\n`);
        ev('message_start', { message: { ...message, content: [], stop_reason: null, usage: { ...usage, output_tokens: 1 } } });
        a.content.forEach((b, index) => {
            if (b.type === 'tool_use') {
                ev('content_block_start', { index, content_block: { ...b, input: {} } });
                ev('content_block_delta', { index, delta: { type: 'input_json_delta', partial_json: JSON.stringify(b.input) } });
            } else {
                ev('content_block_start', { index, content_block: { type: 'text', text: '' } });
                ev('content_block_delta', { index, delta: { type: 'text_delta', text: b.text } });
            }
            ev('content_block_stop', { index });
        });
        ev('message_delta', { delta: { stop_reason: a.stop, stop_sequence: null }, usage });
        ev('message_stop', {});
        res.end();
    });
});
server.listen(Number(arg('port', '0')), '127.0.0.1', () => console.log(`fake API, mode ${mode}, http://127.0.0.1:${server.address().port}`));
// It ends by itself, so nothing keeps running if somebody forgets it.
setTimeout(() => process.exit(0), 1000 * Number(arg('max-seconds', '1500'))).unref();
