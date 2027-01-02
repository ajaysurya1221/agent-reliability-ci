// Prints what a version of the server shows to the model: tools, server instructions, render hint.
// usage: EVAL_SERVER_ROOT=<checkout>/servers/mcp-server tsx dump-surface.mts <harness.ts> <out.json>
import { writeFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
const [harnessPath, out] = process.argv.slice(2);
const h = await import(pathToFileURL(harnessPath).href);
const s = await h.loadSurface();
writeFileSync(out, JSON.stringify({ instructions: s.instructions, hint: s.renderHint('REF'), tools: s.tools }, null, 1));
console.log(`${s.tools.length} tools, ${JSON.stringify(s.tools).length} chars, instructions ${s.instructions?.length ?? 0} chars`);
process.exit(0);
