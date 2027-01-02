import { listTools } from './mcp_list.mjs'; import { startRelay } from './apify_relay.mjs';
const W = import.meta.dirname; const [mode, sha, tools, ui, client] = process.argv.slice(2);
const relay = await startRelay({ mode, dir: `${W}/api_snapshot` });
const r = await listTools({ root: `${W}/src/${sha}`, tools: tools && tools !== '-' ? tools.split(',') : undefined, ui: ui && ui !== '-' ? ui : undefined, apiBase: relay.url, clientInfo: client ? { name: client, version: '1' } : undefined });
console.log(relay.log.join('\n')); console.log(r.tools.length, 'tools', JSON.stringify(r.tools).length, 'chars');
for (const t of r.tools) console.log(t.name.padEnd(34), 'desc', (t.description ?? '').length, 'schema', JSON.stringify(t.inputSchema).length, 'all', JSON.stringify(t).length);
console.log(r.stderr.slice(0, 1500)); relay.close();
