import { listTools } from './mcp_list.mjs';
const [root, tools, ui, apiBase] = process.argv.slice(2);
const t = Date.now();
const r = await listTools({ root, tools: tools && tools !== '-' ? tools.split(',') : undefined, ui: ui && ui !== '-' ? ui : undefined, apiBase });
console.log(r.serverInfo, 'instructions', r.instructions, r.tools.length, 'tools', JSON.stringify(r.tools).length, 'chars', Date.now() - t, 'ms');
console.log(r.tools.map((x) => x.name).join(' ')); console.log(r.stderr.slice(0, 1500));
