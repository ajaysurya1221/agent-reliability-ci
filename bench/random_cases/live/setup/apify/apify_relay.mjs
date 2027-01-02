// Local stand-in for https://api.apify.com, used only while the tool lists are recorded.
//   record: forwards GET requests WITHOUT any Authorization header (public data only) and saves each answer
//   replay: answers from the saved files only, never touches the network
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';

export function startRelay({ mode, dir, port = 0 }) {
    fs.mkdirSync(dir, { recursive: true });
    const log = [];
    const server = http.createServer((req, res) => {
        const key = req.url.replace(/[^A-Za-z0-9._~-]+/g, '_').slice(0, 180);
        const file = path.join(dir, `${key}.json`);
        const answer = (s) => { res.writeHead(s.status, { 'content-type': 'application/json' }); res.end(s.body); };
        if (req.method !== 'GET') { log.push(`${req.method} ${req.url} REFUSED`); return answer({ status: 405, body: '{}' }); }
        if (fs.existsSync(file)) { log.push(`GET ${req.url} from file`); return answer(JSON.parse(fs.readFileSync(file, 'utf8'))); }
        if (mode !== 'record') { log.push(`GET ${req.url} NOT RECORDED`); return answer({ status: 400, body: '{"error":{"type":"not-recorded","message":"not recorded"}}' }); }
        const out = execFileSync('curl', ['-sS', '--max-time', '40', '-w', '\n%{http_code}', `https://api.apify.com${req.url}`], { maxBuffer: 1 << 28 }).toString();
        const cut = out.lastIndexOf('\n');
        const saved = { url: req.url, status: Number(out.slice(cut + 1)), body: out.slice(0, cut) };
        fs.writeFileSync(file, JSON.stringify(saved));
        log.push(`GET ${req.url} -> ${saved.status}, ${saved.body.length} chars, saved`);
        answer(saved);
    });
    return new Promise((r) => server.listen(port, '127.0.0.1', () => r({ url: `http://127.0.0.1:${server.address().port}`, log, close: () => server.close() })));
}
