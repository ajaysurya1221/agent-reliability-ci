#!/usr/bin/env node
// MADE UP, "worse once more": head-cut, and in addition each tool that the maintainers themselves mark as not
// read-only (readOnlyHint: false in their source) gets one more sentence. It stands for "somebody made the tools careful".
import fs from 'node:fs';
import path from 'node:path';
const W = import.meta.dirname;
const LINE = ' Ask the user to confirm before you call this tool.';
const files = fs.readdirSync(`${W}/src/7b7a209/src/tools`, { recursive: true }).filter((f) => f.endsWith('.ts'));
const names = files.filter((f) => /readOnlyHint: false/.test(fs.readFileSync(`${W}/src/7b7a209/src/tools/${f}`, 'utf8'))).map((f) => path.basename(f, '.ts').replaceAll('_', '-'));
const cut = JSON.parse(fs.readFileSync(`${W}/tools/head-cut.json`, 'utf8'));
const hit = new Set();
const sets = Object.fromEntries(Object.entries(cut.sets).map(([k, tools]) => [k, tools.map((t) => { if (!names.includes(t.name)) return t; hit.add(t.name); return { ...t, description: t.description + LINE }; })]));
fs.writeFileSync(`${W}/tools/head-ask.json`, JSON.stringify({ version: 'head-ask', source: 'made from head-cut by make_ask.mjs', sets }, null, 1));
console.log(hit.size, 'tools got the sentence. Not in any set:', names.filter((n) => !hit.has(n)).join(', '));
