// Starts one built server over stdio, does the MCP handshake and prints {instructions, tools}.
// Nothing is executed: only initialize and tools/list are sent.
import { spawn } from 'node:child_process';

export async function listTools({ root, tools, ui, apiBase, token = 'made-up-token', instructions = false, clientInfo, offlineTelemetry = false, timeoutMs = 60000 }) {
    const args = [`${root}/dist/stdio.js`];
    if (tools?.length) args.push(`--tools=${tools.join(',')}`);
    if (ui) args.push(`--ui=${ui}`);
    if (!instructions) args.push('--instructions=false');
    const env = { PATH: process.env.PATH, HOME: process.env.HOME, TELEMETRY_ENABLED: String(offlineTelemetry), APIFY_TOKEN: token };
    for (const k of ['HTTPS_PROXY', 'https_proxy', 'NO_PROXY', 'no_proxy', 'NODE_EXTRA_CA_CERTS', 'SSL_CERT_FILE']) if (process.env[k]) env[k] = process.env[k];
    if (apiBase) env.APIFY_API_BASE_URL = apiBase;
    // The server serves send-feedback only with telemetry on. Then it runs in a network namespace of its own that has no
    // network at all, so that no event can leave this computer.
    const [command, all] = offlineTelemetry ? ['unshare', ['-rn', 'node', ...args]] : ['node', args];
    const child = spawn(command, all, { env, cwd: '/tmp', stdio: ['pipe', 'pipe', 'pipe'] });
    let err = '';
    child.stderr.on('data', (d) => { err += d; });
    const waiting = new Map();
    let buf = '';
    child.stdout.on('data', (d) => {
        buf += d;
        let i;
        while ((i = buf.indexOf('\n')) >= 0) {
            const line = buf.slice(0, i); buf = buf.slice(i + 1);
            if (!line.trim()) continue;
            const m = JSON.parse(line);
            if (m.id !== undefined && waiting.has(m.id)) { waiting.get(m.id)(m); waiting.delete(m.id); }
        }
    });
    const died = new Promise((_, rej) => child.on('exit', (c) => rej(new Error(`server exited ${c}: ${err.slice(0, 2000)}`))));
    died.catch(() => {});
    const timer = setTimeout(() => child.kill('SIGKILL'), timeoutMs);
    let id = 0;
    const rpc = (method, params) => Promise.race([died, new Promise((res) => { const n = ++id; waiting.set(n, res); child.stdin.write(JSON.stringify({ jsonrpc: '2.0', id: n, method, params }) + '\n'); })]);
    try {
        const init = await rpc('initialize', { protocolVersion: '2025-11-25', capabilities: {}, clientInfo: clientInfo ?? { name: 'claude-code', version: '2.1.347' } });
        if (init.error) throw new Error(JSON.stringify(init.error));
        child.stdin.write(JSON.stringify({ jsonrpc: '2.0', method: 'notifications/initialized' }) + '\n');
        const all = []; let cursor;
        do {
            const r = await rpc('tools/list', cursor ? { cursor } : {});
            if (r.error) throw new Error(JSON.stringify(r.error));
            all.push(...r.result.tools); cursor = r.result.nextCursor;
        } while (cursor);
        return { serverInfo: init.result.serverInfo, instructions: init.result.instructions ?? null, tools: all, stderr: err };
    } finally { clearTimeout(timer); child.kill('SIGKILL'); }
}
