#!/usr/bin/env node
// MADE UP, not a version of the maintainers: head with every tool description cut to its first sentence and without
// any description inside the input schemas. It stands for "somebody shortened the tool texts to save tokens".
import fs from 'node:fs';
const W = import.meta.dirname;
const head = JSON.parse(fs.readFileSync(`${W}/tools/head.json`, 'utf8'));
const first = (text) => { const line = text.trim().split('\n')[0]; const m = line.match(/^.*?[.!?](?=\s|$)/); return (m ? m[0] : line).trim(); };
function bare(schema) {
    if (Array.isArray(schema)) return schema.map(bare);
    if (typeof schema !== 'object' || schema === null) return schema;
    // "properties" holds the names of arguments, and an argument can be called "description".
    return Object.fromEntries(Object.entries(schema).filter(([k, v]) => !(k === 'description' && typeof v === 'string')).map(([k, v]) => [k, k === 'properties' && v && typeof v === 'object' ? Object.fromEntries(Object.entries(v).map(([n, s]) => [n, bare(s)])) : bare(v)]));
}
const sets = Object.fromEntries(Object.entries(head.sets).map(([k, tools]) => [k, tools.map((t) => ({ name: t.name, description: first(t.description), input_schema: bare(t.input_schema) }))]));
fs.writeFileSync(`${W}/tools/head-cut.json`, JSON.stringify({ version: 'head-cut', source: `made from ${head.source} by make_cut.mjs`, sets }, null, 1));
