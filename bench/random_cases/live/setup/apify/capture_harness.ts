// Runs THEIR agent code (evals/agent/claude_agent.ts, Claude Agent SDK 0.3.347) for one case against the fake server.
// CAPTURE_MODEL is the model id that their code is started with. No model answers.
// It shows what a real run of the maintainers sends. No Langfuse, no key, no real token.
import fs from 'node:fs';
import { runAgentConversation } from './src/7b7a209/evals/agent/claude_agent.ts';
import { resolveFirstToolMatch } from './src/7b7a209/evals/runner/tool_call_mode.ts';
import { readCaseFiles } from './src/7b7a209/evals/runner/case_files.ts';
import { startRelay } from './apify_relay.mjs';
const relay = await startRelay({ mode: 'replay', dir: `${import.meta.dirname}/api_snapshot` });
process.env.APIFY_API_BASE_URL = relay.url;
const cases = readCaseFiles(`${import.meta.dirname}/src/7b7a209/evals/cases/pr`);
for (const id of process.argv.slice(2)) {
    const c = cases.find((x) => x.id === id)!;
    const t = Date.now();
    const r = await runAgentConversation({ prompt: c.query, model: process.env.CAPTURE_MODEL!, effort: 'low', apifyToken: 'made-up-token', tools: c.tools, ui: c.ui, hasServerInstructions: false, toolTimeoutSeconds: 60, mcpToolsOnly: false, isToolCallMode: true });
    console.log(id, resolveFirstToolMatch(r.attemptedCalls, c.expectedTools!, c.expectedArgs), Date.now() - t, 'ms');
}
console.log(relay.log.join("\n")); relay.close();
