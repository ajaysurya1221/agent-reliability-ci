#!/usr/bin/env node
// Writes cases.txt (all usable tasks) and cases-texts-changed.txt, and prints what differs between the versions.
import fs from 'node:fs';
import { readCaseFiles } from './lib/graders.mjs';
import { keyOf, loadVersion } from './request.mjs';
const W = import.meta.dirname;
const names = ['before-docs', 'docs', 'head', 'head-cut'];
const v = Object.fromEntries(names.map((n) => [n, loadVersion(n)]));
const cases = readCaseFiles(`${W}/src/7b7a209/evals/cases/pr`);
const tool = (n, c, t) => v[n].sets[keyOf(c)].find((x) => x.name === t);
const out = [], use = [];
for (const c of cases) {
    const why = c.kind !== 'tool-call' ? 'needs a judge' : names.filter((n) => !c.expectedTools.some((t) => tool(n, c, t))).map((n) => `no expected tool in ${n}`).join(', ')
        || names.filter((n) => c.expectedArgs && !c.expectedTools.some((t) => tool(n, c, t) && Object.keys(c.expectedArgs).every((k) => k in tool(n, c, t).input_schema.properties))).map((n) => `no such argument in ${n}`).join(', ');
    if (why) out.push(`${c.id}: ${why}`); else use.push(c);
}
fs.writeFileSync(`${W}/cases.txt`, `${use.map((c) => c.id).join('\n')}\n`);
console.log(`${cases.length} tasks, ${use.length} used, left out: ${out.join('; ') || 'none'}`);
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
for (const [a, b] of [['before-docs', 'docs'], ['before-docs', 'head'], ['docs', 'head'], ['head', 'head-cut']]) {
    const tools = new Set(), sets = new Set(); const kinds = {};
    for (const [key, list] of Object.entries(v[a].sets)) {
        const other = v[b].sets[key];
        if (!same(list.map((t) => t.name), other.map((t) => t.name))) sets.add(key);
        for (const t of list) { const u = other.find((x) => x.name === t.name); if (u && !same(t, u)) { tools.add(t.name); kinds[t.name] = [t.description === u.description ? '' : 'description', same(t.input_schema, u.input_schema) ? '' : 'schema'].filter(Boolean).join('+'); } }
    }
    const touched = use.filter((c) => c.expectedTools.some((t) => !same(tool(a, c, t), tool(b, c, t))));
    const seen = use.filter((c) => !same(v[a].sets[keyOf(c)], v[b].sets[keyOf(c)]));
    console.log(`\n${a} -> ${b}: other tool names in ${sets.size} sets; ${tools.size} tools with another text: ${JSON.stringify(kinds)}`);
    console.log(`  ${touched.length} tasks expect a tool with another text, ${seen.length} tasks see any difference`);
    if (a === 'before-docs' && b === 'head') { fs.writeFileSync(`${W}/cases-texts-changed.txt`, `${touched.map((c) => c.id).join('\n')}\n`); console.log(touched.map((c) => `   ${c.id} -> ${c.expectedTools}`).join('\n')); }
    if (a === 'before-docs' && b === 'docs') console.log(touched.map((c) => `   ${c.id}`).join('\n'));
}
for (const n of names) { const s = v[n].sets['(default)']; console.log(`\n${n}: default set ${s.length} tools, ${JSON.stringify(s).length} characters, descriptions ${s.reduce((x, t) => x + t.description.length, 0)}`); }
console.log('longest description', Math.max(...names.flatMap((n) => Object.values(v[n].sets).flat().map((t) => t.description.length))));
