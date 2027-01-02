#!/usr/bin/env node
// Turns one captured request of the maintainers' harness (cap/00001.json, see capture.sh) into request_template.json.
import fs from 'node:fs';
import { MODELS } from './models.mjs';
const W = import.meta.dirname;
const { body } = JSON.parse(fs.readFileSync(`${W}/cap/00001.json`, 'utf8'));
// The billing line says "I am Claude Code". This client is not, so the line stays out.
const system = body.system.map((b) => b.text.replaceAll(`${W}/home/`, '/home/runner/')).filter((t) => !t.startsWith('x-anthropic-billing-header'));
const theirs = body.messages.find((m) => m.role === 'system').content.map((b) => b.text).join('\n');
// request.mjs puts the sentence for the model of a run where {{MODEL}} stands.
const environment = theirs.replace(MODELS[body.model].sentence, '{{MODEL}}');
if (system.length !== 2 || environment === theirs || /powered by/.test(environment) || JSON.stringify([system, environment]).includes(W)) throw new Error('the capture looks different from what I know');
const template = {
    comment: 'From a capture of Claude Agent SDK 0.3.347 as evals/agent/claude_agent.ts starts it with claude-haiku-5-5. Frozen, so that both versions, all models and all days get the same text.',
    settings: { output_config: body.output_config, thinking: { type: body.thinking.type }, max_tokens: 16000 },
    system,
    environment,
};
fs.writeFileSync(`${W}/request_template.json`, JSON.stringify(template, null, 1));
console.log(JSON.stringify(template.settings), system.map((t) => t.length), environment.length);
