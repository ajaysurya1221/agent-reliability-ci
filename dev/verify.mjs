#!/usr/bin/env node
// verify.mjs: static checks for the calculator page (index.html).
//
// Proves that the 240-cell grid and the arithmetic that reads it are
// byte-identical to the base commit of gh-pages, then checks size, external
// requests, head tags, the social card and the documentation links.
//
// Usage: node dev/verify.mjs [--base <file>] [--page <file>] [--repo <dir>] [--live]
//   --base  base page (default: git show <BASE_COMMIT>:index.html)
//   --page  page under test (default: ../index.html)
//   --repo  git checkout that resolves GitHub blob/tree links (default: main worktree)
//   --live  also GET every https link (network errors are warnings)
//
// Prints one PASS/WARN/FAIL line per check and exits 1 on any FAIL.

import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { isDeepStrictEqual } from 'node:util';
import vm from 'node:vm';
import zlib from 'node:zlib';

const DEV = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(DEV, '..');
const BASE_COMMIT = '61c7edc5194ad0616f09a9d5b4f6533ad2e1b059';
// sha256 of the base grid line followed by its LF terminator.
const GRID_SHA256 = '967740bc24465ecdc7e1e6e116100c009ac8b6295b2b8d07690135dde3b587fe';
const CANONICAL = 'https://ajaysurya1221.github.io/agent-reliability-ci/';
const GITHUB_REPO = 'https://github.com/ajaysurya1221/agent-reliability-ci';
const CARD = path.join(ROOT, 'social-card.png');
const CARD_WARN_BYTES = 300 * 1024;
const GZIP_LIMIT = 150000;

// Scenario axes of the grid and the calculator.
const TASKS = [50, 96, 200, 500];
const DIFFER = [5, 10, 20];
const LOSS = [0, 3, 5, 10];
const CAPS = [3, 5, 10, 20, 30];
const TARGETS = [80, 90, 95];
const GRID_KEY = /^(50|96|200|500)-(5|10|20)-(0|3|5|10)-(3|5|10|20|30)$/;

// Frozen blocks: a start line through the first following line that is exactly "}".
const FORECAST_LEAD =
  '// Grid tuples are PASS, BLOCK, INCONCLUSIVE and total paired rounds across campaigns.';
const FUNCTION_BLOCKS = [
  { name: 'forecast', start: /^function forecast\(/, lead: FORECAST_LEAD },
  { name: 'percent', start: /^function percent\(/ },
  { name: 'interval', start: /^function interval\(/ },
  { name: 'readPlan', start: /^function readPlan\(/ },
  { name: 'planURL', start: /^function planURL\(/ },
];
const CONST_LINE = /^const (defaults|allowed|fraction|number) =/;
const CONST_ORDER = ['defaults', 'allowed', 'fraction', 'number'];
const COMMAND_START = "['arci plan change'";


// ---------------------------------------------------------------- helpers

const sha256 = data => createHash('sha256').update(data).digest('hex');
const fmt = n => n.toLocaleString('en-US');
const clip = (s, n = 90) => (s.length > n ? `${s.slice(0, n)}…` : s).replace(/\s+/g, ' ');

function parseArgs(argv) {
  const opts = { base: null, page: path.join(ROOT, 'index.html'), repo: null, live: false };
  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    if (arg === '--live') opts.live = true;
    else if (['--base', '--page', '--repo'].includes(arg) && argv[i + 1]) opts[arg.slice(2)] = path.resolve(argv[++i]);
    else {
      console.error(`unknown argument: ${arg}`);
      console.error('usage: node dev/verify.mjs [--base <file>] [--page <file>] [--repo <dir>] [--live]');
      process.exit(2);
    }
  }
  return opts;
}

function git(repo, args, encoding = 'utf8') {
  return execFileSync('git', ['-C', repo, ...args], {
    encoding, maxBuffer: 256 * 1024 * 1024, stdio: ['ignore', 'pipe', 'pipe'],
  });
}

function tryGit(repo, args) {
  try { return git(repo, args); } catch { return null; }
}

// Decode UTF-8 strictly; keep a BOM so it can be reported.
function decode(buf) {
  try {
    return { text: new TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(buf), valid: true };
  } catch {
    return { text: buf.toString('utf8'), valid: false };
  }
}

// Lines with their character offsets. Lines keep a trailing "\r" if present.
function lineIndex(text) {
  const out = [];
  let start = 0;
  for (const line of text.split('\n')) {
    out.push({ line, start });
    start += line.length + 1;
  }
  return out;
}

const bare = line => line.replace(/\r$/, '');

function occurrences(text, needle) {
  const at = [];
  for (let i = text.indexOf(needle); i !== -1; i = text.indexOf(needle, i + 1)) at.push(i);
  return at;
}

// --------------------------------------------------------- frozen blocks

function gridLine(text) {
  const hits = lineIndex(text).filter(l => /^const grid=/.test(l.line));
  if (hits.length !== 1) throw new Error(`expected 1 line matching /^const grid=/, found ${hits.length}`);
  return hits[0];
}

function gridJSON(line) {
  const body = line.slice('const grid='.length, line.lastIndexOf(';'));
  return JSON.parse(body);
}

// Every block that starts at a line matching `start`; each ends at the first "}" line.
function findBlocks(text, { start, lead }) {
  const lines = lineIndex(text);
  const found = [];
  for (let i = 0; i < lines.length; i++) {
    if (!start.test(lines[i].line)) continue;
    let first = i;
    if (lead) {
      if (i === 0 || bare(lines[i - 1].line) !== lead) {
        found.push({ error: 'lead comment line missing right above it' });
        continue;
      }
      first = i - 1;
    }
    let end = i + 1;
    while (end < lines.length && bare(lines[end].line) !== '}') end++;
    if (end >= lines.length) {
      found.push({ error: 'no closing "}" line' });
      continue;
    }
    const from = lines[first].start;
    const to = lines[end].start + lines[end].line.length;
    found.push({ text: text.slice(from, to), from, to, lines: end - first + 1 });
  }
  return found;
}

function block(text, spec) {
  const found = findBlocks(text, spec);
  if (found.length === 0) throw new Error(`${spec.name}: not found`);
  if (found.length > 1) throw new Error(`${spec.name}: appears ${found.length} times`);
  if (found[0].error) throw new Error(`${spec.name}: ${found[0].error}`);
  return found[0];
}

function constBlock(text) {
  const hits = lineIndex(text).filter(l => CONST_LINE.test(l.line));
  const names = hits.map(l => CONST_LINE.exec(l.line)[1]);
  if (names.join() !== CONST_ORDER.join()) {
    throw new Error(`consts: expected ${CONST_ORDER.join(', ')} once each in order, found [${names.join(', ')}]`);
  }
  return { text: hits.map(l => l.line).join('\n'), lines: hits.length };
}

// Index of the "]" that closes the "[" at `open`, skipping strings and comments.
function matchBracket(text, open) {
  let depth = 0;
  for (let i = open; i < text.length; i++) {
    const c = text[i];
    if (c === "'" || c === '"' || c === '`') {
      for (i++; i < text.length && text[i] !== c; i++) {
        if (text[i] === '\\') i++;
        else if (text[i] === '\n' && c !== '`') throw new Error('unterminated string');
      }
    } else if (c === '/' && text[i + 1] === '/') {
      i = text.indexOf('\n', i);
      if (i === -1) break;
    } else if (c === '/' && text[i + 1] === '*') {
      i = text.indexOf('*/', i + 2) + 1;
      if (i === 0) break;
    } else if (c === '[') depth++;
    else if (c === ']' && --depth === 0) return i;
  }
  throw new Error('no matching "]"');
}

function commandBlock(text) {
  const at = occurrences(text, COMMAND_START);
  if (at.length !== 1) throw new Error(`command parts: expected 1 occurrence of ${COMMAND_START}, found ${at.length}`);
  const end = matchBracket(text, at[0]);
  return { text: text.slice(at[0], end + 1), lines: text.slice(at[0], end + 1).split('\n').length };
}

// All frozen blocks of one file, keyed by name.
function frozenBlocks(text) {
  const out = new Map();
  const errors = [];
  const take = (name, fn) => {
    try { out.set(name, fn()); } catch (err) { errors.push(err.message); }
  };
  for (const spec of FUNCTION_BLOCKS) take(spec.name, () => block(text, spec));
  take('consts', () => constBlock(text));
  take('command', () => commandBlock(text));
  return { blocks: out, errors };
}

// ------------------------------------------------------- forecast harness

// Evaluate the grid line and the frozen arithmetic in a fresh context.
function loadArithmetic(text, label) {
  const parts = [gridLine(text).line];
  for (const name of ['forecast', 'percent', 'interval']) {
    parts.push(block(text, FUNCTION_BLOCKS.find(b => b.name === name)).text);
  }
  const source = ["'use strict';", ...parts, '({ forecast, percent, interval });'].join('\n');
  return vm.runInContext(source, vm.createContext({}), { filename: `${label}-frozen.js`, timeout: 5000 });
}

// Canonical text for a value from any realm; keeps key order, -0 and NaN.
function canon(v) {
  if (typeof v === 'number') return Object.is(v, -0) ? '-0' : String(v);
  if (typeof v === 'string') return JSON.stringify(v);
  if (v === null || typeof v !== 'object') return String(v);
  if (Array.isArray(v)) return `[${v.map(canon).join(',')}]`;
  return `{${Object.keys(v).map(k => `${JSON.stringify(k)}:${canon(v[k])}`).join(',')}}`;
}

// Run every scenario and every count through one copy of the arithmetic.
function exercise(api, grid) {
  const scenarios = [];
  const picks = [];
  for (const tasks of TASKS) for (const differ of DIFFER) for (const loss of LOSS) for (const target of TARGETS) {
    const result = api.forecast({ tasks, differ, loss, target });
    scenarios.push(`${tasks}-${differ}-${loss}@${target} ${canon(result)}`);
    picks.push(result.pick.score);
  }
  const percents = [];
  const counts = [];
  for (const [key, [pass, blocked, inc]] of Object.entries(grid)) {
    for (const count of [pass, blocked, inc, blocked + inc]) {
      percents.push(`${key} ${count} ${canon(api.percent(count))}`);
      counts.push(count);
    }
  }
  const intervals = [...picks, ...counts].map(score => `${score} ${canon(api.interval(score))}`);
  return { scenarios, percents, intervals };
}

function firstDifference(a, b) {
  const i = a.findIndex((v, k) => v !== b[k]);
  return i === -1 && a.length === b.length ? null : `#${i}: base ${clip(a[i] ?? '-')} | page ${clip(b[i] ?? '-')}`;
}

// ------------------------------------------------------------ HTML scans

const ATTR = /([^\s"'<>/=]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+)))?/g;

function entities(s) {
  return s.replace(/&(#x[0-9a-f]+|#\d+|amp|lt|gt|quot|apos);/gi, (m, e) => {
    const named = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'" }[e.toLowerCase()];
    if (named) return named;
    const code = e[1] === 'x' || e[1] === 'X' ? parseInt(e.slice(2), 16) : parseInt(e.slice(1), 10);
    return Number.isFinite(code) ? String.fromCodePoint(code) : m;
  });
}

function parseAttrs(source) {
  const attrs = {};
  for (const m of source.matchAll(ATTR)) {
    const name = m[1].toLowerCase();
    if (!(name in attrs)) attrs[name] = entities(m[2] ?? m[3] ?? m[4] ?? '');
  }
  return attrs;
}

// Start tags with the given names, e.g. startTags(html, 'meta|link').
function startTags(html, names) {
  const re = new RegExp(`<(${names})(?=[\\s/>])((?:[^>"']|"[^"]*"|'[^']*')*)>`, 'gi');
  return [...html.matchAll(re)].map(m => ({ tag: m[1].toLowerCase(), attrs: parseAttrs(m[2]), raw: m[0] }));
}

// Markup with comments removed and script/style bodies emptied, plus those bodies.
function splitPage(html) {
  const scripts = [];
  const styles = [];
  const markup = html
    .replace(/<!--[\s\S]*?-->/g, '')
    .replace(/(<script\b[^>]*>)([\s\S]*?)(<\/script\s*>)/gi, (m, open, body, close) => {
      scripts.push(body);
      return open + close;
    })
    .replace(/(<style\b[^>]*>)([\s\S]*?)(<\/style\s*>)/gi, (m, open, body, close) => {
      styles.push(body);
      return open + close;
    });
  return { markup, scripts, styles };
}

const isRemote = url => /^\s*(?:https?:)?\/\//i.test(url ?? '');

// ------------------------------------------------------- markdown anchors

// GitHub heading slug: lowercase, drop punctuation, spaces to hyphens.
function slug(text) {
  return text.trim().toLowerCase().replace(/[^\p{L}\p{M}\p{N}_\- ]/gu, '').replace(/ /g, '-');
}

// Visible text of a heading: code spans kept literally, markdown syntax removed.
function headingText(raw) {
  return raw.split(/(`+[^`]*?`+)/).map((part, i) => {
    if (i % 2) {
      const inner = part.replace(/^`+|`+$/g, '');
      return /^ .* $/.test(inner) ? inner.slice(1, -1) : inner;
    }
    return entities(part)
      .replace(/!\[([^\]]*)\]\([^)]*\)/g, '$1')
      .replace(/\[([^\]]*)\]\([^)]*\)/g, '$1')
      .replace(/\[([^\]]*)\]\[[^\]]*\]/g, '$1')
      .replace(/<[^>]+>/g, '')
      .replace(/(^|[^\p{L}\p{N}])_+|_+(?=$|[^\p{L}\p{N}])/gu, '$1');
  }).join('');
}

// Every anchor a rendered markdown file offers, with GitHub's -1, -2 suffixes.
function markdownAnchors(md) {
  const anchors = new Set();
  const seen = new Map();
  const add = raw => {
    const s = slug(headingText(raw));
    const n = seen.get(s) ?? 0;
    anchors.add(n ? `${s}-${n}` : s);
    seen.set(s, n + 1);
  };
  const lines = md.replace(/\r/g, '').split('\n');
  let fence = null;
  let blockStart = true; // the next line would start a new paragraph
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const open = /^ {0,3}(`{3,}|~{3,})/.exec(line);
    if (fence) {
      if (open && open[1][0] === fence[0] && open[1].length >= fence.length && /^ {0,3}[`~]+\s*$/.test(line)) {
        fence = null;
        blockStart = true;
      }
      continue;
    }
    if (open) { fence = open[1]; continue; }
    const atx = /^ {0,3}#{1,6}(?=[ \t]|$)(.*)$/.exec(line);
    if (atx) {
      add(atx[1].replace(/[ \t]+#+[ \t]*$/, '').replace(/^#+$/, ''));
      blockStart = true;
      continue;
    }
    // Setext heading: a one-line paragraph underlined with === or ---.
    const next = lines[i + 1];
    const plain = line.trim() && !/^ {0,3}([-*+>|]|\d+[.)]\s)/.test(line);
    if (blockStart && plain && next !== undefined && /^ {0,3}(=+|-+)[ \t]*$/.test(next)) {
      add(line.trim());
      i++;
      continue;
    }
    blockStart = !line.trim();
  }
  for (const m of md.matchAll(/<a\s[^>]*\b(?:id|name)\s*=\s*["']([^"']+)["']/gi)) anchors.add(m[1]);
  return anchors;
}

// ------------------------------------------------------------------ checks

function checkEncoding(page) {
  const problems = [];
  if (!page.valid) problems.push('not valid UTF-8');
  if (page.text.charCodeAt(0) === 0xfeff) problems.push('starts with a BOM');
  return problems.length ? { status: 'FAIL', detail: problems.join('; ') } : { status: 'PASS', detail: 'valid UTF-8, no BOM' };
}

function checkLineEndings(page) {
  const cr = occurrences(page, '\r');
  if (!cr.length) return { status: 'PASS', detail: 'no CR bytes' };
  const line = page.slice(0, cr[0]).split('\n').length;
  return { status: 'FAIL', detail: `${fmt(cr.length)} CR bytes, first on line ${line}` };
}

function checkGridLine(base, page) {
  const b = gridLine(base).line;
  const p = gridLine(page).line;
  const hash = sha256(`${p}\n`);
  const notes = [`sha256(line + LF) ${hash}`, `sha256(line)      ${sha256(p)}`];
  if (b !== p) return { status: 'FAIL', detail: 'grid line differs from base', notes };
  if (hash !== GRID_SHA256) return { status: 'FAIL', detail: `hash is not the pinned ${GRID_SHA256.slice(0, 12)}…`, notes };
  return { status: 'PASS', detail: `one identical line, ${fmt(p.length)} chars, pinned hash matches`, notes };
}

function checkGridData(base, page) {
  const b = gridJSON(gridLine(base).line);
  const p = gridJSON(gridLine(page).line);
  const problems = [];
  if (!isDeepStrictEqual(b, p)) problems.push('page grid is not deep-equal to base');
  const keys = Object.keys(p);
  if (keys.length !== 240) problems.push(`${keys.length} keys, expected 240`);
  const bad = keys.filter(k => !GRID_KEY.test(k));
  if (bad.length) problems.push(`bad keys: ${bad.slice(0, 5).join(', ')}`);
  const missing = [];
  for (const t of TASKS) for (const d of DIFFER) for (const l of LOSS) for (const c of CAPS) {
    if (!Object.hasOwn(p, `${t}-${d}-${l}-${c}`)) missing.push(`${t}-${d}-${l}-${c}`);
  }
  if (missing.length) problems.push(`missing: ${missing.slice(0, 5).join(', ')}`);
  for (const [key, tuple] of Object.entries(p)) {
    const ok = Array.isArray(tuple) && tuple.length === 4 && tuple.every(n => Number.isSafeInteger(n) && n >= 0);
    if (!ok) problems.push(`${key}: not 4 non-negative integers`);
    else if (tuple[0] + tuple[1] + tuple[2] !== 20000) problems.push(`${key}: PASS+BLOCK+INCONCLUSIVE = ${tuple[0] + tuple[1] + tuple[2]}`);
  }
  if (problems.length) return { status: 'FAIL', detail: clip(problems.join('; '), 200) };
  return { status: 'PASS', detail: '240 keys, all combinations, every row sums to 20,000, equal to base' };
}

function checkFrozenBlocks(base, page) {
  const b = frozenBlocks(base);
  const p = frozenBlocks(page);
  const notes = [];
  let ok = b.errors.length === 0 && p.errors.length === 0;
  for (const e of b.errors) notes.push(`base: ${e}`);
  for (const e of p.errors) notes.push(`page: ${e}`);
  for (const [name, pb] of p.blocks) {
    const bb = b.blocks.get(name);
    const same = bb !== undefined && bb.text === pb.text;
    if (!same) ok = false;
    notes.push(`${same ? 'same' : 'DIFF'} ${name.padEnd(9)} ${sha256(pb.text)} (${pb.lines} lines)`);
  }
  return ok
    ? { status: 'PASS', detail: `${p.blocks.size} blocks byte-identical to base`, notes }
    : { status: 'FAIL', detail: 'frozen blocks differ or are missing', notes };
}

function checkGridReads(page) {
  const at = occurrences(page, 'grid[');
  if (at.length !== 1) return { status: 'FAIL', detail: `"grid[" occurs ${at.length} times, expected 1` };
  const fc = block(page, FUNCTION_BLOCKS[0]);
  if (at[0] < fc.from || at[0] >= fc.to) return { status: 'FAIL', detail: '"grid[" is outside the forecast block' };
  return { status: 'PASS', detail: 'one "grid[" read, inside forecast()' };
}

function checkHarness(base, page) {
  const grid = gridJSON(gridLine(base).line);
  const old = exercise(loadArithmetic(base, 'base'), grid);
  const now = exercise(loadArithmetic(page, 'page'), grid);
  const notes = [];
  let ok = true;
  for (const part of ['scenarios', 'percents', 'intervals']) {
    const diff = firstDifference(old[part], now[part]);
    if (diff) { ok = false; notes.push(`${part} differ ${diff}`); }
  }
  const all = sha256([...now.scenarios, ...now.percents, ...now.intervals].join('\n'));
  notes.push(`${old.percents.length} percent() and ${old.intervals.length} interval() calls; results sha256 ${all}`);
  return ok
    ? { status: 'PASS', detail: `${old.scenarios.length} scenarios identical`, notes }
    : { status: 'FAIL', detail: 'forecast results differ from base', notes };
}

function checkSize(buf) {
  const gz6 = zlib.gzipSync(buf, { level: 6 }).length;
  const gz9 = zlib.gzipSync(buf, { level: 9 }).length;
  const br = zlib.brotliCompressSync(buf, {
    params: {
      [zlib.constants.BROTLI_PARAM_QUALITY]: 11,
      [zlib.constants.BROTLI_PARAM_MODE]: zlib.constants.BROTLI_MODE_TEXT,
      [zlib.constants.BROTLI_PARAM_SIZE_HINT]: buf.length,
    },
  }).length;
  const detail = `raw ${fmt(buf.length)}, gzip-6 ${fmt(gz6)}, gzip-9 ${fmt(gz9)}, brotli-11 ${fmt(br)} bytes`;
  return gz6 >= GZIP_LIMIT
    ? { status: 'FAIL', detail: `${detail} (gzip-6 limit ${fmt(GZIP_LIMIT)})` }
    : { status: 'PASS', detail };
}

const NETWORK_RELS = new Set([
  'stylesheet', 'preload', 'modulepreload', 'prefetch', 'preconnect', 'dns-prefetch',
  'icon', 'apple-touch-icon', 'mask-icon', 'manifest',
]);
const SCRIPT_NETWORK = {
  'fetch(': /\bfetch\s*\(/,
  XMLHttpRequest: /\bXMLHttpRequest\b/,
  'navigator.sendBeacon': /\bnavigator\s*\.\s*sendBeacon\b/,
  WebSocket: /\bWebSocket\b/,
  EventSource: /\bEventSource\b/,
  'import(': /\bimport\s*\(/,
};

function checkExternalRefs(html) {
  const { markup, scripts, styles } = splitPage(html);
  const found = [];
  for (const t of startTags(markup, 'script')) if ('src' in t.attrs) found.push(`script src ${t.attrs.src}`);
  for (const t of startTags(markup, 'link')) {
    const rels = (t.attrs.rel ?? '').toLowerCase().split(/\s+/);
    if (rels.some(r => NETWORK_RELS.has(r)) && isRemote(t.attrs.href)) found.push(`link ${t.attrs.rel} ${t.attrs.href}`);
    if (/http|\/\//i.test(t.attrs.imagesrcset ?? '')) found.push(`link imagesrcset ${t.attrs.imagesrcset}`);
  }
  const media = 'img|iframe|video|audio|source|track|object|embed|image|use|feimage|input';
  for (const t of startTags(markup, media)) {
    for (const a of ['src', 'data', 'poster', 'href', 'xlink:href']) {
      if (isRemote(t.attrs[a])) found.push(`<${t.tag}> ${a} ${t.attrs[a]}`);
    }
    if (/http|\/\//i.test(t.attrs.srcset ?? '')) found.push(`<${t.tag}> srcset ${t.attrs.srcset}`);
  }
  // CSS: style elements plus style attributes.
  const inline = [...markup.matchAll(/\sstyle\s*=\s*(?:"([^"]*)"|'([^']*)')/gi)].map(m => m[1] ?? m[2]);
  for (const css of [...styles, ...inline]) {
    if (/@import/i.test(css)) found.push('CSS @import');
    for (const m of css.matchAll(/url\(\s*['"]?\s*((?:https?:)?\/\/[^)'"]*)/gi)) found.push(`CSS url(${m[1]})`);
  }
  for (const js of scripts) {
    for (const [name, re] of Object.entries(SCRIPT_NETWORK)) if (re.test(js)) found.push(`script uses ${name}`);
  }
  if (found.length) return { status: 'FAIL', detail: `${found.length} external references`, notes: found.map(f => clip(f)) };
  return { status: 'PASS', detail: 'no external scripts, styles, fonts, media or network calls' };
}

function checkHeadTags(html) {
  const { markup } = splitPage(html);
  const end = markup.search(/<\/head\s*>/i);
  const head = end === -1 ? markup : markup.slice(0, end);
  const meta = new Map();
  for (const t of startTags(head, 'meta')) {
    const key = (t.attrs.property ?? t.attrs.name ?? '').toLowerCase();
    if (key) meta.set(key, [...(meta.get(key) ?? []), t.attrs.content ?? '']);
  }
  const canonical = startTags(head, 'link').filter(t => (t.attrs.rel ?? '').toLowerCase().split(/\s+/).includes('canonical'));
  const problems = [];
  // Each required tag once; `ok` tests its trimmed content.
  const expect = (key, ok, what) => {
    const values = meta.get(key) ?? [];
    if (values.length !== 1) {
      problems.push(values.length ? `${key} appears ${values.length} times` : `${key} missing`);
      return '';
    }
    const value = values[0].trim();
    if (!ok(value)) problems.push(`${key} ${what}: "${value}"`);
    return value;
  };
  const image = expect('og:image', v => /^https:\/\/[^\s/]+(\/\S*)?\/social-card\.png$/.test(v), 'is not an absolute https URL ending in /social-card.png');
  expect('og:image:width', v => v === '1200', 'is not 1200');
  expect('og:image:height', v => v === '630', 'is not 630');
  expect('og:image:alt', v => v.length > 0, 'is empty');
  expect('twitter:card', v => v === 'summary_large_image', 'is not summary_large_image');
  expect('twitter:image', v => /^https:\/\/\S+$/.test(v), 'is not an absolute https URL');
  expect('color-scheme', v => v.length > 0, 'is empty');
  if (canonical.length !== 1) problems.push(`${canonical.length} canonical links, expected 1`);
  else if (canonical[0].attrs.href !== CANONICAL) problems.push(`canonical is ${canonical[0].attrs.href}`);
  return problems.length
    ? { status: 'FAIL', detail: `${problems.length} problems`, notes: problems.map(p => clip(p, 140)) }
    : { status: 'PASS', detail: `og:image ${image}` };
}

function checkSocialCard() {
  if (!existsSync(CARD)) return { status: 'FAIL', detail: `${path.relative(ROOT, CARD)} not found` };
  const png = readFileSync(CARD);
  const signature = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
  if (png.length < 24 || !png.subarray(0, 8).equals(signature) || png.toString('latin1', 12, 16) !== 'IHDR') {
    return { status: 'FAIL', detail: 'not a PNG file' };
  }
  const width = png.readUInt32BE(16);
  const height = png.readUInt32BE(20);
  const detail = `${width}x${height}, ${fmt(png.length)} bytes`;
  if (width !== 1200 || height !== 630) return { status: 'FAIL', detail: `${detail}, expected 1200x630` };
  if (png.length > CARD_WARN_BYTES) return { status: 'WARN', detail: `${detail}, above 300 KB` };
  return { status: 'PASS', detail };
}

// Default links repo: the main worktree that owns this checkout's refs.
function linksRepo(option) {
  if (option) return option;
  const common = tryGit(ROOT, ['rev-parse', '--path-format=absolute', '--git-common-dir'])?.trim();
  return common && path.basename(common) === '.git' ? path.dirname(common) : ROOT;
}

function makeResolver(repo) {
  const cache = new Map();
  const memo = (key, fn) => {
    if (!cache.has(key)) cache.set(key, fn());
    return cache.get(key);
  };
  const isCommit = ref => memo(`ref ${ref}`, () => tryGit(repo, ['rev-parse', '--verify', '--quiet', `${ref}^{commit}`]) !== null);
  const type = spec => memo(`type ${spec}`, () => tryGit(repo, ['cat-file', '-t', spec])?.trim() ?? null);
  const show = spec => memo(`show ${spec}`, () => tryGit(repo, ['cat-file', '-p', spec]));
  // Split "<ref>/<path>" where the ref itself may contain slashes.
  // A GitHub branch may exist here only as a remote-tracking ref.
  const split = segments => {
    for (let i = 1; i <= segments.length; i++) {
      const name = segments.slice(0, i).join('/');
      const ref = [name, `origin/${name}`].find(isCommit);
      if (ref) return { ref, file: segments.slice(i).join('/') };
    }
    return null;
  };
  return { isCommit, type, show, split };
}

// Check one repository link offline. Returns null when OK, else a reason.
function checkRepoLink(url, git) {
  const anchor = url.hash ? decodeURIComponent(url.hash.slice(1)) : '';
  const segments = url.pathname.split('/').filter(Boolean).slice(2).map(decodeURIComponent);
  const kind = segments.shift();
  const anchorIn = (spec, isMarkdown) => {
    if (!anchor) return null;
    const content = git.show(spec);
    if (content === null) return `${spec} not found`;
    if (isMarkdown) {
      const anchors = markdownAnchors(content);
      return anchors.has(anchor) || anchors.has(anchor.replace(/^user-content-/, '')) ? null : `no heading #${anchor} in ${spec}`;
    }
    const lines = /^L(\d+)(?:-L(\d+))?$/.exec(anchor);
    if (!lines) return `cannot check #${anchor} in a non-markdown file`;
    const count = content.split('\n').length;
    return Math.max(+lines[1], +(lines[2] ?? 0)) <= count ? null : `#${anchor} is past line ${count}`;
  };
  const readme = dir => (dir ? `${dir}/README.md` : 'README.md');
  if (kind === undefined) {
    // The repository home page renders README.md of the default branch.
    const ref = ['origin/HEAD', 'origin/main', 'main', 'HEAD'].find(git.isCommit);
    return anchor === 'readme' ? null : anchorIn(`${ref}:README.md`, true);
  }
  if (kind === 'blob' || kind === 'tree') {
    const target = git.split(segments);
    if (!target) return `unknown ref in ${segments.join('/')}`;
    const spec = `${target.ref}:${target.file}`;
    const want = kind === 'blob' ? 'blob' : 'tree';
    const got = git.type(spec);
    if (got !== want) return got ? `${spec} is a ${got}, expected a ${want}` : `${spec} does not exist`;
    if (kind === 'tree') return anchor === 'readme' ? null : anchorIn(`${target.ref}:${readme(target.file)}`, true);
    return anchorIn(spec, /\.(md|markdown)$/i.test(target.file));
  }
  if (kind === 'releases' && segments[0] === 'tag' && segments[1]) {
    return git.isCommit(segments.slice(1).join('/')) ? null : `tag ${segments.slice(1).join('/')} not found`;
  }
  if (kind === 'commit' && segments[0]) return git.isCommit(segments[0]) ? null : `commit ${segments[0]} not found`;
  return 'skip';
}

function pageLinks(html) {
  const { markup, scripts } = splitPage(html);
  // Links in the markup, plus links the script writes into the page as href="https://…".
  const built = [...scripts.join('\n').matchAll(/href="(https:\/\/[^"]+)"/g)].map(m => m[1]);
  return [...startTags(markup, 'a').map(t => t.attrs.href), ...built].filter(Boolean);
}

function checkLinks(html, repo) {
  const git = makeResolver(repo);
  const hrefs = [...new Set(pageLinks(html))];
  const notes = [];
  let failed = 0;
  let checked = 0;
  for (const href of hrefs) {
    let url;
    try { url = new URL(href); } catch { continue; }
    if (url.origin !== 'https://github.com' || !/^\/ajaysurya1221\/agent-reliability-ci(\/|$)/i.test(url.pathname)) continue;
    let reason;
    try { reason = checkRepoLink(url, git); } catch (err) { reason = err.message; }
    const short = href.slice(GITHUB_REPO.length) || '/';
    if (reason === 'skip') { notes.push(`SKIP ${short} (not checkable offline)`); continue; }
    checked++;
    if (reason) failed++;
    notes.push(`${reason ? 'FAIL' : 'OK  '} ${short}${reason ? `  (${reason})` : ''}`);
  }
  const detail = `${checked} repository links checked in ${repo}`;
  if (checked === 0) return { status: 'WARN', detail: 'no repository links found', notes };
  return failed ? { status: 'FAIL', detail: `${failed} of ${detail}`, notes } : { status: 'PASS', detail, notes };
}

async function checkLiveLinks(html) {
  const urls = [...new Set(pageLinks(html).filter(h => /^https:\/\//i.test(h)).map(h => h.replace(/#.*$/, '')))];
  const notes = [];
  let failed = 0;
  let warned = 0;
  const probe = async url => {
    try {
      const res = await fetch(url, { headers: { 'User-Agent': 'link-check' }, redirect: 'follow', signal: AbortSignal.timeout(10000) });
      await res.body?.cancel();
      if (res.status === 200) return `OK   ${res.status} ${url}`;
      if (res.status === 429) { warned++; return `WARN ${res.status} ${url} (rate limited)`; }
      failed++;
      return `FAIL ${res.status} ${url}`;
    } catch (err) {
      warned++;
      return `WARN ${url} (${err.cause?.code ?? err.name})`;
    }
  };
  // A few requests at a time, reported in page order.
  for (let i = 0; i < urls.length; i += 4) notes.push(...await Promise.all(urls.slice(i, i + 4).map(probe)));
  const detail = `${urls.length} unique https URLs`;
  if (failed) return { status: 'FAIL', detail: `${failed} of ${detail} not 200`, notes };
  if (warned) return { status: 'WARN', detail: `${warned} of ${detail} unreachable`, notes };
  return { status: 'PASS', detail: `${detail} returned 200`, notes };
}

// -------------------------------------------------------------------- main

async function main() {
  const tally = { PASS: 0, WARN: 0, FAIL: 0 };
  const run = async (name, fn) => {
    let result;
    try {
      result = await fn();
    } catch (err) {
      result = { status: 'FAIL', detail: err.message };
    }
    tally[result.status]++;
    console.log(`${result.status} ${name.padEnd(17)} ${result.detail}`);
    for (const line of result.notes ?? []) console.log(`       ${line}`);
  };

  const opts = parseArgs(process.argv.slice(2));
  let baseBuf;
  let pageBuf;
  try {
    baseBuf = opts.base ? readFileSync(opts.base) : git(ROOT, ['show', `${BASE_COMMIT}:index.html`], 'buffer');
    pageBuf = readFileSync(opts.page);
  } catch (err) {
    console.log(`FAIL load              ${err.message.split('\n')[0]}`);
    process.exit(1);
  }
  const base = decode(baseBuf).text;
  const page = decode(pageBuf);
  const repo = linksRepo(opts.repo);

  console.log(`base  ${opts.base ?? `git ${BASE_COMMIT.slice(0, 8)}:index.html`} (${fmt(baseBuf.length)} bytes)`);
  console.log(`page  ${opts.page} (${fmt(pageBuf.length)} bytes)`);
  await run('encoding', () => checkEncoding(page));
  await run('line-endings', () => checkLineEndings(page.text));
  await run('grid-line', () => checkGridLine(base, page.text));
  await run('grid-data', () => checkGridData(base, page.text));
  await run('frozen-blocks', () => checkFrozenBlocks(base, page.text));
  await run('grid-reads', () => checkGridReads(page.text));
  await run('forecast-harness', () => checkHarness(base, page.text));
  await run('size', () => checkSize(pageBuf));
  await run('external-refs', () => checkExternalRefs(page.text));
  await run('head-tags', () => checkHeadTags(page.text));
  await run('social-card', () => checkSocialCard());
  await run('links', () => checkLinks(page.text, repo));
  if (opts.live) await run('live-links', () => checkLiveLinks(page.text));

  console.log(`verify: ${tally.PASS} passed, ${tally.WARN} warnings, ${tally.FAIL} failed`);
  process.exit(tally.FAIL ? 1 : 0);
}

// Other dev scripts may import the checks without running them.
export {
  checkExternalRefs, checkFrozenBlocks, checkGridData, checkGridLine, checkGridReads,
  checkHarness, checkHeadTags, checkLineEndings, checkLinks, checkLiveLinks, checkSize, checkSocialCard,
  markdownAnchors, slug,
};

// Run main only when this file is the entry point, also on a Node without import.meta.main.
const isMain = import.meta.main ?? (process.argv[1] !== undefined && path.resolve(process.argv[1]).toLowerCase() === fileURLToPath(import.meta.url).toLowerCase());
if (isMain) await main();
