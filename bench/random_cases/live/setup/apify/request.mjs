// Builds the one request of a task. For Haiku it is the first request that the maintainers' harness sends. The other
// models get the same texts, and only the sentence that names the model is another one.
import fs from 'node:fs';
import { MODELS } from './models.mjs';
const W = import.meta.dirname;
export const PREFIX = 'mcp__apify__';
export const template = JSON.parse(fs.readFileSync(`${W}/request_template.json`, 'utf8'));
export const keyOf = (c) => `${(c.tools ?? ['(default)']).join(',')}${c.ui ? ` ui=${c.ui}` : ''}`;
export const loadVersion = (name) => JSON.parse(fs.readFileSync(`${W}/tools/${name}.json`, 'utf8'));
// Claude Code sorts the tools by name and keeps the first 4,096 characters of a description.
export function toolsFor(version, testCase) {
    const set = version.sets[keyOf(testCase)];
    if (!set) throw new Error(`no recorded tool list for "${keyOf(testCase)}" in version ${version.version}`);
    return set
        .map((t) => ({ name: PREFIX + t.name, description: t.description.slice(0, 4096), input_schema: t.input_schema }))
        .sort((a, b) => (a.name < b.name ? -1 : 1));
}
export function buildRequest(version, testCase, model) {
    const { company, sentence } = MODELS[model];
    const tools = toolsFor(version, testCase);
    const environment = template.environment.replace('{{MODEL}}', sentence);
    return company === 'OpenAI' ? forOpenAI(model, tools, testCase.query, environment) : {
        model,
        ...template.settings,
        // Tools and system prompt are the same in every call with this tool set. The mark lets the API cache them.
        system: template.system.map((text, i, all) => ({ type: 'text', text, ...(i === all.length - 1 && { cache_control: { type: 'ephemeral' } }) })),
        tools,
        messages: [
            { role: 'user', content: [{ type: 'text', text: testCase.query }] },
            { role: 'system', content: [{ type: 'text', text: environment }] },
        ],
    };
}
/** The same content in the format of OpenAI's Responses API. */
function forOpenAI(model, tools, query, environment) {
    const text = (t, more) => ({ type: 'input_text', text: t, ...more });
    return {
        model,
        input: [
            { role: 'system', content: template.system.map((t, i, all) => text(t, i === all.length - 1 && { prompt_cache_breakpoint: { mode: 'explicit' } })) },
            { role: 'user', content: [text(query)] },
            { role: 'system', content: [text(environment)] },
        ],
        // Without "strict: false" this API would change the schemas where it can. Anthropic's leaves them as they are.
        tools: tools.map((t) => ({ type: 'function', name: t.name, description: t.description, parameters: t.input_schema, strict: false })),
        tool_choice: 'auto', // the default at Anthropic too
        reasoning: { effort: template.settings.output_config.effort },
        max_output_tokens: template.settings.max_tokens,
        prompt_cache_options: { mode: 'explicit' }, // cache up to the mark and nothing behind it
        store: false,
        service_tier: 'default', // the normal price, whatever the account has set
    };
}
