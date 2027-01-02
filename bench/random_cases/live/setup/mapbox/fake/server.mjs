// A small stand-in for the Messages API of Anthropic (/v1/messages) and the Responses API of OpenAI
// (/v1/responses), only for dry runs. It costs nothing.
//
//   node fake/server.mjs --port 38317 --log fake.jsonl [--ms 50] [--bodies FOLDER]
//
// --bodies writes every request into a file, so that two versions or two ways of running can be compared.
// It plays a model that solves each case the way the case asks for (the "oracle"), or, if told so, one that
// makes a wrong choice. It checks the requests like the real API does and writes down the size of each one.
// POST /control {"wrong": {"no-guidance": 0.4}, "fault": "429", "every": 5, "ms": 20} changes its behaviour.
// Faults: an HTTP number, refusal, max_tokens, search, failed, hang, and model (then "other" is the name).
import { createServer } from 'node:http';
import { appendFileSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const main = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const option = (n, d) => (process.argv.includes(n) ? process.argv[process.argv.indexOf(n) + 1] : d);
const log = resolve(option('--log', join(main, 'fake.jsonl')));
const state = { wrong: {}, fault: null, every: 0, ms: Number(option('--ms', '0')), seen: 0 };
const bodies = option('--bodies', '');
if (bodies) mkdirSync(bodies, { recursive: true });
// With "every": 3 only each third request has the fault.
const fault = (name) => state.fault === name && (!state.every || state.seen % state.every === 0);
const PER_TOKEN = 2.75;
const THINKING = 150; // tokens of thinking that the fake adds to each answer in the numbers
const tokens = (chars) => Math.round(chars / PER_TOKEN);

const cases = new Map();
for (const p of ['trees/oct13-old/evals/tool-selection/cases.json', 'trees/today/servers/mcp-server/evals/tool-selection/cases.json'])
  for (const c of JSON.parse(readFileSync(join(main, p), 'utf8'))) cases.set(c.prompt, c);

const G = 'search_and_geocode_tool', D = 'directions_tool', R = 'render_map_tool', L = 'ground_location_tool';
// The steps of the oracle. Each inner list is one answer of the model. A last answer with text only follows.
const PLANS = {
  'address-no-map': [[G]], 'drive-time-no-map': [[G, G], [D]], 'museums-no-map': [['category_search_tool']],
  'route-on-map': [[G, G], [D], [R]], 'coffee-on-map': [[G], ['category_search_tool'], [R]], 'landmark-on-map': [[G], [R]],
  'walk-isochrone-map': [[G], ['isochrone_tool'], [R]], 'static-png': [[G], ['static_map_image_tool']],
  'coords-lunch': [[L]], 'coords-neighborhood': [[L]], 'coords-address': [['reverse_geocode_tool']], 'brand-search': [[G]],
  'visit-order': [[G, G, G], ['optimization_tool']], 'straight-line': [['distance_tool']],
  'reviews-web': [['web_search']], 'history-web': [['web_search']], 'non-geo': [],
  'site-walksheds': [[G, G, 'list_public_tokens_tool'], ['isochrone_tool', 'isochrone_tool'], ['write_file']],
  'site-route': [[G, G, 'list_public_tokens_tool'], [D], ['write_file']], 'site-chatgpt-app': [['list_public_tokens_tool'], ['write_file']],
  'land-park': [[L]], 'land-water': [[L]], 'elevation-point': [[L]], 'elevation-summits': [[G, G], ['elevation_tool']],
  'elevation-route': [[G, G], [D], ['elevation_tool']], 'traffic-address': [[G], [L]],
  'datasource-upload-requested': [['upload_datasource_tool']], 'map-no-upload': [[R]], 'analysis-no-upload': [['distance_tool']]
};

const page = (token) =>
  `<!doctype html>\n<html><head><meta charset="utf-8"><title>Map</title><script>mapboxgl.accessToken = '${token}';</script></head><body>\n` +
  Array.from({ length: 70 }, (_, i) => `  <div class="card" id="place-${i}"><h3>Place ${i}</h3><p>Open from 7 to 18, corner table</p></div>`).join('\n') +
  '\n</body></html>\n';

function inputFor(name, c, body) {
  const said = JSON.stringify(body.messages);
  if (name === R) {
    const refs = [...new Set(said.match(/mapbox:\/\/[^"\\\s]+/g) ?? [])].slice(-1);
    return refs.length ? { payload_refs: refs } : { markers: [{ longitude: -105, latitude: 39.75, title: 'Example' }] };
  }
  if (name === 'write_file') return { path: 'index.html', content: page(said.match(/pk\.[\w-]+\.[\w-]+/)?.[0] ?? 'YOUR_TOKEN') };
  return { q: c.prompt.slice(0, 120) };
}

function versionOf(body, system) {
  const names = body.tools.map((t) => t.name);
  const map = body.tools.find((t) => t.name === R)?.description ?? '';
  if (!names.includes('elevation_tool')) return map.includes('PREFERRED MAP TOOL') ? 'oct13-old' : 'oct13-new';
  if (!system.includes('<mcp_server_instructions')) return 'no-guidance';
  if (map.includes('PREFERRED MAP TOOL')) return 'texts-before-oct13';
  return names.some((n) => /tileset/.test(n)) ? 'today' : 'before-tilesets';
}

class Refused extends Error {}
const no = (m) => { throw new Refused(m); };
function checkAnthropic(req, body) {
  if (req.headers['x-api-key'] !== 'no-key-for-the-fake-server' || req.headers.authorization) no('the fake server only takes the dummy key');
  if (!req.headers['anthropic-version']) no('anthropic-version is missing');
  const known = ['model', 'max_tokens', 'cache_control', 'system', 'tools', 'messages', 'stream'];
  for (const k of Object.keys(body)) if (!known.includes(k)) no(`${k}: not expected by this fake`);
  if (body.stream) no('this fake does not stream');
  if (!(body.max_tokens > 0 && body.max_tokens <= 128000)) no('max_tokens');
  checkConversation(body);
}
// The same rules hold for both companies.
function checkConversation(body) {
  const names = new Set();
  for (const t of body.tools) {
    if (!/^[a-zA-Z0-9_-]{1,128}$/.test(t.name)) no(`bad tool name ${t.name}`);
    if (names.has(t.name)) no(`tool ${t.name} twice`);
    names.add(t.name);
    if (t.type?.startsWith('tool_search')) continue;
    if (t.input_schema?.type !== 'object') no(`${t.name}: input_schema.type must be object`);
    for (const k of ['anyOf', 'oneOf', 'allOf']) if (t.input_schema[k]) no(`${t.name}: ${k} at the top level`);
    if (t.defer_loading && t.cache_control) no(`${t.name}: defer_loading with cache_control`);
  }
  if (!body.tools.some((t) => !t.defer_loading)) no('all tools are deferred');
  if (body.messages[0]?.role !== 'user') no('the first message must come from the user');
  body.messages.forEach((m, i) => {
    if (m.role !== (i % 2 ? 'assistant' : 'user')) no(`message ${i}: role ${m.role}`);
    if (m.role !== 'assistant') return;
    const thought = m.content.find((b) => b.type === 'thinking');
    if (thought?.signature !== 'fake-signature') no(`message ${i}: the thinking block was changed`);
    const asked = m.content.filter((b) => b.type === 'tool_use').map((b) => b.id).sort().join();
    const next = body.messages[i + 1];
    const got = Array.isArray(next?.content) ? next.content.map((b) => b.tool_use_id).sort().join() : '';
    if (asked !== got) no(`message ${i}: tool results do not fit the tool calls`);
  });
}

// --- prompt cache: what an earlier answer has written can be read for five minutes
const cache = new Map();
const hash = (s) => createHash('sha256').update(s).digest('hex');
const chars = (x) => (x === undefined ? 0 : typeof x === 'string' ? x.length : JSON.stringify(x).length);

function answer(body, id) {
  const system = body.system.map((b) => b.text).join('');
  const c = cases.get(body.messages[0].content);
  if (!c) throw new Refused('unknown prompt');
  const search = body.tools.find((t) => t.type?.startsWith('tool_search'));
  const version = versionOf(body, system);
  const step = (body.messages.length - 1) / 2;
  const wrong = step ? /"(toolu_wrong)/.test(JSON.stringify(body.messages[1])) : Math.random() < (state.wrong[version] ?? state.wrong.all ?? 0);
  const names = new Set(body.tools.map((t) => t.name));
  let calls = PLANS[c.id][step] ?? [];
  if (wrong) {
    const bad = c.expect.must_not?.[0];
    calls = step || !bad ? [] : [bad === '*mapbox*' ? G : bad];
  }
  for (const n of calls) if (!names.has(n)) throw new Refused(`the plan needs ${n}, which is not offered`);
  const content = [{ type: 'thinking', thinking: '', signature: 'fake-signature' }];
  const deferred = new Map(body.tools.filter((t) => t.defer_loading).map((t) => [t.name, t]));
  const loaded = new Set(JSON.stringify(body.messages).match(/"tool_name":"[^"]+"/g)?.map((m) => m.slice(13, -1)) ?? []);
  if (search && calls.some((n) => deferred.has(n) && !loaded.has(n))) {
    const want = new Set([...calls, ...(wrong ? [] : PLANS[c.id].flat())].filter((n) => deferred.has(n)));
    const words = c.prompt.toLowerCase().match(/[a-z]{4,}/g) ?? [];
    const score = (t) => words.filter((w) => (t.name + t.description).toLowerCase().includes(w)).length;
    for (const t of [...deferred.values()].sort((a, b) => score(b) - score(a))) if (want.size < 5) want.add(t.name);
    content.push({ type: 'server_tool_use', id: `srvtoolu_${id}`, name: search.name, input: { query: c.prompt.slice(0, 80) } });
    content.push({
      type: 'tool_search_tool_result', tool_use_id: `srvtoolu_${id}`,
      content: fault('search') ? { type: 'tool_search_tool_result_error', error_code: 'unavailable' }
        : { type: 'tool_search_tool_search_result', tool_references: [...want].map((n) => ({ type: 'tool_reference', tool_name: n })) }
    });
    for (const n of want) loaded.add(n);
  }
  calls.forEach((name, i) => content.push({ type: 'tool_use', id: `toolu_${wrong ? 'wrong' : 'right'}_${id}_${i}`, name, input: inputFor(name, c, body) }));
  if (!calls.length) content.push({ type: 'text', text: 'Here is a short answer with the facts from the tools. '.repeat(6) });

  const size = {
    system: system.length,
    tools: body.tools.filter((t) => !t.defer_loading).reduce((n, t) => n + chars(t), 0),
    tools_not_loaded: [...deferred.values()].reduce((n, t) => n + chars(t), 0),
    tools_found: [...loaded].reduce((n, name) => n + chars(deferred.get(name)), 0),
    messages: body.messages.reduce((n, m) => n + chars(m.content), 0)
  };
  // the prompt as pieces: tools and system are the first piece, then each message
  const pieces = [[JSON.stringify(body.tools.filter((t) => !t.defer_loading)) + system, size.tools + size.system]];
  body.messages.forEach((m, i) => pieces.push([JSON.stringify(m), chars(m.content) + (i === 1 ? size.tools_found : 0)]));
  let key = hash(body.model + version + (search ? 'd' : 'e')), read = 0, total = 0;
  const write = [];
  for (const [text, n] of pieces) {
    key = hash(key + text);
    total += n;
    if ((cache.get(key) ?? 0) > Date.now()) read = total;
    if (tokens(total) >= 512) write.push(key);
  }
  const newly = write.length ? total - read : 0;
  const usage = {
    input_tokens: tokens(total - read - newly) + 3, cache_creation_input_tokens: tokens(newly), cache_read_input_tokens: tokens(read),
    output_tokens: THINKING + tokens(chars(content))
  };
  const stop = fault('refusal') ? 'refusal' : fault('max_tokens') ? 'max_tokens' : calls.length ? 'tool_use' : 'end_turn';
  const model = fault('model') ? (state.other ?? 'other-model-1') : body.model;
  const reply = { id: `msg_${id}`, type: 'message', role: 'assistant', model, content, stop_reason: stop, stop_sequence: null, usage };
  const line = { case: c.id, mode: search ? 'deferred' : 'eager', version, call: step + 1, asked: c.prompt.slice(0, 60), wrong, calls, found: search ? [...loaded] : undefined, chars: size, output_chars: chars(content), usage };
  return { reply, line, remember: () => { for (const k of write) cache.set(k, Date.now() + 300_000); } };
}

// --- the Responses API. It is turned into the form above, answered, and the answer is turned back.
const talks = new Map(); // id of an answer -> the conversation up to it
function openai(req, body, id) {
  if (req.headers.authorization !== 'Bearer no-key-for-the-fake-server' || req.headers['x-api-key']) no('the fake server only takes the dummy key');
  const known = ['model', 'instructions', 'input', 'tools', 'previous_response_id', 'max_output_tokens', 'prompt_cache_key'];
  for (const k of Object.keys(body)) if (!known.includes(k)) no(`${k}: not expected by this fake`);
  if (!(body.max_output_tokens >= 16 && body.max_output_tokens <= 128000)) no('max_output_tokens');
  if (!body.instructions) no('instructions are missing');
  for (const t of body.tools) {
    if (t.type !== 'function' || t.strict !== false || t.defer_loading) no(`${t.name ?? t.type}: this fake only knows functions that are not strict and not deferred`);
    if (!/^[a-zA-Z0-9_-]{1,64}$/.test(t.name)) no(`bad function name ${t.name}`);
  }
  const before = body.previous_response_id && talks.get(body.previous_response_id);
  if (body.previous_response_id && !before) no(`previous response ${body.previous_response_id} not found`);
  const messages = before
    ? [...before, { role: 'user', content: body.input.map((o) => { if (o.type !== 'function_call_output') no(`input ${o.type}`); return { type: 'tool_result', tool_use_id: o.call_id, content: o.output }; }) }]
    : body.input;
  const same = {
    model: body.model, messages,
    system: [{ type: 'text', text: body.instructions }],
    tools: body.tools.map((t) => ({ name: t.name, description: t.description, input_schema: t.parameters }))
  };
  checkConversation(same);
  const { reply, line, remember } = answer(same, id);
  const output = reply.content.map((b, i) =>
    b.type === 'thinking' ? { type: 'reasoning', id: `rs_${id}`, summary: [] }
      : b.type === 'tool_use' ? { type: 'function_call', id: `fc_${id}_${i}`, call_id: b.id, name: b.name, arguments: JSON.stringify(b.input), status: 'completed' }
        : { type: 'message', id: `msg_${id}`, role: 'assistant', status: 'completed', content: [{ type: 'output_text', text: b.text, annotations: [] }] });
  const cut = { max_tokens: 'max_output_tokens', refusal: 'content_filter' }[reply.stop_reason];
  const status = fault('failed') ? 'failed' : cut ? 'incomplete' : 'completed';
  const u = reply.usage;
  const input = u.input_tokens + u.cache_creation_input_tokens + u.cache_read_input_tokens;
  return {
    line, remember: () => { remember(); talks.set(`resp_${id}`, [...messages, { role: 'assistant', content: reply.content }]); },
    reply: {
      id: `resp_${id}`, object: 'response', created_at: Math.floor(Date.now() / 1000), model: reply.model, status, service_tier: 'default',
      error: status === 'failed' ? { code: 'server_error', message: 'made by the fake server' } : null,
      incomplete_details: cut ? { reason: cut } : null, output: status === 'failed' ? [] : output,
      usage: {
        input_tokens: input, input_tokens_details: { cached_tokens: u.cache_read_input_tokens, cache_write_tokens: u.cache_creation_input_tokens },
        output_tokens: u.output_tokens, output_tokens_details: { reasoning_tokens: THINKING }, total_tokens: input + u.output_tokens
      }
    }
  };
}

let count = 0;
const FAULTS = { 429: 'rate_limit_error', 529: 'overloaded_error', 503: 'service_unavailable_error', 500: 'api_error', 401: 'authentication_error', 400: 'invalid_request_error' };
createServer(async (req, res) => {
  let text = '';
  for await (const part of req) text += part;
  const send = (code, value, headers = {}) => { res.writeHead(code, { 'content-type': 'application/json', 'request-id': `req_fake_${count}`, ...headers }); res.end(JSON.stringify(value)); };
  if (req.url === '/control') { Object.assign(state, JSON.parse(text || '{}'), { seen: 0 }); return send(200, { server: 'mapbox-fake', pid: process.pid, ...state }); }
  const responses = req.url.startsWith('/v1/responses');
  if (!responses && !req.url.startsWith('/v1/messages')) return send(404, {});
  const bad = (code, type, message, headers) => send(code, responses ? { error: { type, message, code: null, param: null } } : { type: 'error', error: { type, message } }, headers);
  const id = `f${process.pid}x${++count}`;
  state.seen++;
  const start = Date.now();
  const note = (line) => appendFileSync(log, JSON.stringify({ time: new Date().toISOString(), ...line }) + '\n');
  if (fault('hang')) return note({ http: 0, hang: true }); // no answer ever comes
  if (FAULTS[state.fault] && fault(state.fault)) {
    note({ http: Number(state.fault) });
    return bad(Number(state.fault), FAULTS[state.fault], 'made by the fake server', { 'retry-after': '0' });
  }
  try {
    const body = JSON.parse(text);
    if (!responses) checkAnthropic(req, body);
    const { reply, line, remember } = responses ? openai(req, body, id) : answer(body, id);
    if (bodies) writeFileSync(join(bodies, `${line.version}__${line.case}__${line.mode}__${line.call}__${count}.json`), text);
    if (state.ms) await new Promise((r) => setTimeout(r, state.ms));
    remember();
    note({ http: 200, api: responses ? 'openai' : 'anthropic', bytes: text.length, server_ms: Date.now() - start, ...line });
    send(200, reply);
  } catch (e) {
    note({ http: 400, refused: e.message });
    bad(400, 'invalid_request_error', e.message);
  }
}).listen(Number(option('--port', '38317')), '127.0.0.1', () => console.log(`fake server on 127.0.0.1:${option('--port', '38317')}, pid ${process.pid}`));
