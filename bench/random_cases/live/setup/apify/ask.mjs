// Sends one request with the company's own SDK and brings both kinds of answers into one form:
//   { served, stop, complete, calls: [{ toolName, input }], text, usage, request }
// An API error is thrown. The SDK has then tried MORE_TRIES more times (429, 408, 409, 5xx, no connection, too slow).
import Anthropic from './lib/anthropic.mjs';
import OpenAI from './lib/openai.mjs';
import { MODELS } from './models.mjs';

export const KEYS = { Anthropic: 'ANTHROPIC_API_KEY', OpenAI: 'OPENAI_API_KEY' };
export const MORE_TRIES = 4;
export const TRY_SECONDS = Number(process.env.APIFY_EVAL_TRY_SECONDS || 90); // for one try, not for all of them together

/** `onTry` is called before each try, so that the usage log can say how many there were. */
export async function ask(body, onTry) {
    const options = { maxRetries: MORE_TRIES, timeout: TRY_SECONDS * 1000, fetch: (url, init) => { onTry(); return fetch(url, init); } };
    return MODELS[body.model].company === 'OpenAI' ? askOpenAI(body, options) : askAnthropic(body, options);
}

async function askAnthropic(body, options) {
    const m = await new Anthropic({ ...options, apiKey: process.env[KEYS.Anthropic], authToken: null }).messages.create(body);
    if (!Array.isArray(m?.content) || !m.usage) throw new Error('this is no answer of the Messages API');
    return {
        served: m.model,
        stop: m.stop_reason,
        // Everything else was cut (max_tokens, model_context_window_exceeded) or not finished (pause_turn).
        complete: ['tool_use', 'end_turn', 'stop_sequence', 'refusal'].includes(m.stop_reason),
        calls: m.content.filter((b) => b.type === 'tool_use').map((b) => ({ toolName: b.name, input: b.input })),
        text: m.content.filter((b) => b.type === 'text').map((b) => b.text).join(' '),
        usage: Object.fromEntries(['input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens', 'output_tokens'].map((k) => [k, m.usage[k] ?? 0])),
        request: m._request_id ?? null,
    };
}

async function askOpenAI(body, options) {
    const r = await new OpenAI({ ...options, apiKey: process.env[KEYS.OpenAI] }).responses.create(body);
    if (!Array.isArray(r?.output) || !r.status || !r.usage) throw new Error('this is no answer of the Responses API');
    const parts = r.output.filter((i) => i.type === 'message').flatMap((i) => i.content);
    const refusal = parts.some((p) => p.type === 'refusal');
    // This API counts the tokens from and for the cache as input tokens too. Here each token counts once.
    const { cached_tokens: read = 0, cache_write_tokens: write = 0 } = r.usage?.input_tokens_details ?? {};
    return {
        served: r.model,
        // "completed", or why not: "max_output_tokens", "content_filter", "server_error"
        stop: r.status === 'completed' && refusal ? 'refusal' : (r.incomplete_details?.reason ?? r.error?.code ?? r.status),
        complete: r.status === 'completed',
        calls: r.output.filter((i) => i.type === 'function_call').map((i) => ({ toolName: i.name, ...parse(i.arguments) })),
        text: parts.map((p) => p.text ?? p.refusal ?? '').join(' '),
        usage: { input_tokens: (r.usage?.input_tokens ?? 0) - read - write, cache_creation_input_tokens: write, cache_read_input_tokens: read, output_tokens: r.usage?.output_tokens ?? 0 },
        request: r._request_id ?? null,
    };
}

/** The arguments come as text. If the model wrote no JSON, no client could make this call. */
function parse(text) {
    try {
        return { input: JSON.parse(text || '{}') };
    } catch {
        return { input: text, broken: true };
    }
}
