#!/usr/bin/env node
// 1. Compares the requests that run.mjs builds with the ones that the maintainers' harness sent to the fake server.
// 2. Compares what the four models get: the same texts, tools, schemas and settings, only another name for the model.
import fs from 'node:fs';
import { readCaseFiles } from './lib/graders.mjs';
import { MODELS } from './models.mjs';
import { buildRequest, loadVersion } from './request.mjs';
const W = import.meta.dirname;
const cases = readCaseFiles(`${W}/src/7b7a209/evals/cases/pr`);
const neutral = (x) => JSON.parse(JSON.stringify(x, (k, v) => (k === 'cache_control' ? undefined : v)).replaceAll(`${W}/home/`, '/home/runner/'));
for (const [dir, version] of [['cap', 'head'], ['cap2', 'head'], ['cap3', 'before-docs']]) {
    if (!fs.existsSync(`${W}/${dir}`)) continue;
    for (const file of fs.readdirSync(`${W}/${dir}`).sort()) {
        const theirs = neutral(JSON.parse(fs.readFileSync(`${W}/${dir}/${file}`, 'utf8')).body);
        if (theirs.messages.length !== 2) continue; // the second turn, after the denied call
        const c = cases.find((x) => x.query === theirs.messages[0].content[0].text);
        const ours = neutral(buildRequest(loadVersion(version), c, 'claude-haiku-5-5'));
        const their = { tools: theirs.tools.filter((t) => t.name !== 'DeferredToolPlaceholder'), system: theirs.system.filter((s) => !s.text.startsWith('x-anthropic-billing-header')), messages: theirs.messages.map(({ output_config: per, ...m }) => { if (per && JSON.stringify(per) !== JSON.stringify(theirs.output_config)) throw new Error('another effort in a message'); return m; }), model: theirs.model, output_config: theirs.output_config };
        const diff = Object.keys(their).filter((k) => JSON.stringify(their[k]) !== JSON.stringify(ours[k]));
        console.log(`${version} ${c.id}: ${their.tools.length} tools, ${diff.length ? `DIFFERENT: ${diff}` : 'same tools, system, messages, model and effort'}`);
        if (diff.includes('tools')) console.log('  only in one of them:', their.tools.concat(ours.tools).map((t) => t.name).filter((n, _, all) => all.filter((x) => x === n).length === 1).join(' '));
    }
}

/** What a request of either company tells the model. */
function content(request) {
    const texts = (blocks) => blocks.map((b) => b.text);
    if (!request.input) return { system: texts(request.system), messages: request.messages.map((m) => [m.role, texts(m.content)]), tools: request.tools, choice: request.tool_choice ?? 'auto', effort: request.output_config.effort, limit: request.max_tokens };
    const [system, ...messages] = request.input;
    return { system: texts(system.content), messages: messages.map((m) => [m.role, texts(m.content)]), tools: request.tools.map((t) => ({ name: t.name, description: t.description, input_schema: t.parameters })), choice: request.tool_choice, effort: request.reasoning.effort, limit: request.max_output_tokens };
}
const versions = ['before-docs', 'docs', 'head', 'head-cut'].map(loadVersion);
for (const [model, { sentence }] of Object.entries(MODELS)) {
    let same = 0;
    for (const version of versions) for (const c of cases) {
        const text = JSON.stringify(content(buildRequest(version, c, model)));
        if (text.split(sentence).length !== 2) throw new Error(`${model}: its name does not stand in the request once`);
        const haiku = JSON.stringify(content(buildRequest(version, c, 'claude-haiku-5-5')));
        same += text.replace(sentence, '') === haiku.replace(MODELS['claude-haiku-5-5'].sentence, '');
    }
    console.log(`${model}: ${same} of ${versions.length * cases.length} requests have the same content as for Haiku, except the sentence "${sentence}"`);
}
