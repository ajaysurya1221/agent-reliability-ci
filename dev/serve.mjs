// Tiny static file server for the page and its dev tooling.
// Usage: node dev/serve.mjs [port]
//   import { startServer } from './serve.mjs';
//   const server = await startServer({ root, port: 0, gzip: true });
//   ... server.url ... await server.close();

import http from 'node:http';
import zlib from 'node:zlib';
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

// The folder above dev/ holds index.html.
export const DEFAULT_ROOT = path.resolve(fileURLToPath(new URL('..', import.meta.url)));

// Only these types are served; every other extension is a 404.
const TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.png': 'image/png',
  '.svg': 'image/svg+xml',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.txt': 'text/plain; charset=utf-8',
  '.woff2': 'font/woff2',
};

// PNG and WOFF2 are already compressed, so they are sent as is.
const COMPRESSIBLE = new Set(['.html', '.svg', '.js', '.mjs', '.css', '.json', '.txt']);

function acceptsGzip(header) {
  if (!header) return false;
  return String(header)
    .split(',')
    .some((part) => {
      const [name, ...params] = part.trim().toLowerCase().split(';');
      if (name !== 'gzip' && name !== '*') return false;
      const q = params.map((p) => p.trim()).find((p) => p.startsWith('q='));
      return !q || Number(q.slice(2)) > 0;
    });
}

function send(res, status, body, headers = {}) {
  const buf = Buffer.from(body);
  res.writeHead(status, {
    'Content-Type': 'text/plain; charset=utf-8',
    'Content-Length': buf.length,
    'Cache-Control': 'no-store',
    ...headers,
  });
  res.end(res.req.method === 'HEAD' ? undefined : buf);
}

// Map a URL path to a file inside root, or null when it is not allowed.
async function resolveFile(root, rawUrl, index) {
  let pathname;
  try {
    pathname = decodeURIComponent(new URL(rawUrl, 'http://localhost').pathname);
  } catch {
    return null;
  }
  if (pathname.includes('\0')) return null;
  // Refuse any dot segment or dotfile (.., .git, .env and so on).
  const segments = pathname.split(/[\\/]+/).filter(Boolean);
  if (segments.some((s) => s.startsWith('.'))) return null;
  let file = path.resolve(root, ...segments);
  if (file !== root && !file.startsWith(root + path.sep)) return null;
  let stat = await fs.stat(file).catch(() => null);
  if (stat?.isDirectory()) {
    file = path.join(file, index);
    stat = await fs.stat(file).catch(() => null);
  }
  if (!stat?.isFile()) return null;
  // Symlinks must not lead outside root either.
  const real = await fs.realpath(file).catch(() => null);
  const realRoot = await fs.realpath(root).catch(() => root);
  if (!real || (real !== realRoot && !real.startsWith(realRoot + path.sep))) return null;
  return file;
}

/**
 * Start the server. Resolves to { url, port, close() }.
 * Options: root (folder to serve), port (0 picks a free one), gzip (level 6),
 * index (file served for "/"), log (print one line per request).
 */
export async function startServer({
  root = DEFAULT_ROOT,
  port = 0,
  gzip = true,
  index = 'index.html',
  log = false,
} = {}) {
  root = path.resolve(root);
  const server = http.createServer(async (req, res) => {
    try {
      if (req.method !== 'GET' && req.method !== 'HEAD') {
        send(res, 405, 'Method not allowed\n', { Allow: 'GET, HEAD' });
        return;
      }
      const file = await resolveFile(root, req.url, index);
      const ext = file ? path.extname(file).toLowerCase() : '';
      if (!file || !TYPES[ext]) {
        send(res, 404, 'Not found\n');
        if (log) console.log(`${req.method} ${req.url} 404`);
        return;
      }
      let body = await fs.readFile(file);
      const headers = {
        'Content-Type': TYPES[ext],
        'Cache-Control': 'no-store',
        'X-Content-Type-Options': 'nosniff',
      };
      if (COMPRESSIBLE.has(ext)) headers.Vary = 'Accept-Encoding';
      if (gzip && COMPRESSIBLE.has(ext) && acceptsGzip(req.headers['accept-encoding'])) {
        body = zlib.gzipSync(body, { level: 6 });
        headers['Content-Encoding'] = 'gzip';
      }
      headers['Content-Length'] = body.length;
      res.writeHead(200, headers);
      res.end(req.method === 'HEAD' ? undefined : body);
      if (log) console.log(`${req.method} ${req.url} 200 ${body.length}`);
    } catch (err) {
      if (!res.headersSent) send(res, 500, 'Server error\n');
      else res.destroy();
      if (log) console.log(`${req.method} ${req.url} 500 ${err.message}`);
    }
  });

  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(port, '127.0.0.1', () => {
      server.off('error', reject);
      resolve();
    });
  });
  const actual = server.address().port;
  return {
    url: `http://127.0.0.1:${actual}/`,
    port: actual,
    root,
    close: () =>
      new Promise((resolve) => {
        server.closeAllConnections?.();
        server.close(() => resolve());
      }),
  };
}

// CLI: node dev/serve.mjs [port]
// Run only when this file is the entry point, also on a Node without import.meta.main.
const isMain = import.meta.main ?? (process.argv[1] !== undefined && path.resolve(process.argv[1]).toLowerCase() === fileURLToPath(import.meta.url).toLowerCase());
if (isMain) {
  const port = Number(process.argv[2] ?? 8000);
  if (!Number.isInteger(port) || port < 0 || port > 65535) {
    console.error('Usage: node dev/serve.mjs [port]');
    process.exit(1);
  }
  const server = await startServer({ port, log: true });
  console.log(`Serving ${server.root} at ${server.url}`);
  for (const signal of ['SIGINT', 'SIGTERM']) {
    process.on(signal, () => server.close().then(() => process.exit(0)));
  }
}
