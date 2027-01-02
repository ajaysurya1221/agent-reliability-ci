#!/usr/bin/env node
// Records tools/list of one built server version for every tool set that the cases ask for.
//   node record_tools.mjs <version name> <source folder> [record|replay]
// Every version sees the same saved public answers of api.apify.com (api_snapshot/), so only the server's text differs.
import fs from 'node:fs';
import { listTools } from './mcp_list.mjs';
import { startRelay } from './apify_relay.mjs';
const W = import.meta.dirname;
const [version, sha, mode = 'replay'] = process.argv.slice(2);
const dir = `${W}/src/7b7a209/evals/cases/pr`;
const cases = fs.readdirSync(dir).filter((f) => f.endsWith('.json')).flatMap((f) => JSON.parse(fs.readFileSync(`${dir}/${f}`, 'utf8')));
export const keyOf = (c) => `${(c.tools ?? ['(default)']).join(',')}${c.ui ? ` ui=${c.ui}` : ''}`;
const sets = new Map(cases.map((c) => [keyOf(c), { tools: c.tools, ui: c.ui }]));
const out = `${W}/tools/${version}.json`;
fs.mkdirSync(`${W}/tools`, { recursive: true });
const saved = fs.existsSync(out) ? JSON.parse(fs.readFileSync(out, 'utf8')) : { version, source: sha, sets: {} };
const relay = await startRelay({ mode, dir: `${W}/api_snapshot` });
const stop = Date.now() + 1000 * Number(process.env.MAX_SECONDS ?? 95);
for (const [key, set] of sets) {
    if (saved.sets[key]) continue;
    if (Date.now() > stop) { console.log('time is up, start me again'); break; }
    const r = await listTools({ root: `${W}/src/${sha}`, ...set, apiBase: relay.url, offlineTelemetry: set.tools?.includes('dev') });
    // Only what a client shows to the model.
    saved.sets[key] = r.tools.map((t) => ({ name: t.name, description: t.description ?? '', input_schema: t.inputSchema }));
    fs.writeFileSync(out, JSON.stringify(saved, null, 1));
    if (r.instructions) throw new Error('the server served instructions');
    if (r.stderr.trim()) console.log(key, 'stderr:', r.stderr.slice(0, 300));
}
console.log(version, Object.keys(saved.sets).length, 'of', sets.size, 'tool sets;', [...new Set(relay.log.filter((l) => !l.endsWith('from file')))].join('; '));
relay.close();
