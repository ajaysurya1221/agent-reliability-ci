#!/usr/bin/env node
// prerender.mjs: copy the page's default JavaScript render into its no-JavaScript regions.
//
// index.html marks 13 regions as <!--@r:ID-->...<!--@/r:ID-->. Without JavaScript the page
// shows what is stored there, so each region must hold what the script renders for the
// default plan. This script serves the page's folder, loads "/" (no query) with JavaScript
// at 1280x900, waits until <html> has the class "js", reads document.documentElement.outerHTML
// and copies each region from it back into the file text. Nothing outside the regions changes.
//
// Usage: node dev/prerender.mjs [--page <file>] [--check] [--chrome <path>]
//   --page   page to update (default: ../index.html, next to dev/)
//   --check  write nothing; exit 1 if any region would change
//   --chrome browser to use (default: CHROME_PATH, then the usual install folders)
//
// It refuses to write, and exits 1, when #bootFail is not hidden after the render, when a
// region is missing from the file or the rendered page, when a rendered region contains the
// local server's address, or when the file changed on disk while it was rendering.

import { readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { launchChrome } from './cdp.mjs';
import { startServer } from './serve.mjs';

const DEV = path.dirname(fileURLToPath(import.meta.url));

// The region contract: every id must appear exactly once in the file and in the render.
export const REGION_IDS = [
  'display', 'ruleFig', 'lossHint', 'targetHead', 'targetHint', 'echoText', 'more',
  'chart', 'dataTable', 'cmd', 'cliNote', 'explainCost', 'uncertainty',
];
const REGION = /<!--@r:([A-Za-z]+)-->([\s\S]*?)<!--@\/r:\1-->/g;
const VIEWPORT = { width: 1280, height: 900 };

const USAGE = 'usage: node dev/prerender.mjs [--page <file>] [--check] [--chrome <path>]';

function parseArgs(argv) {
  const opts = { page: path.join(DEV, '..', 'index.html'), check: false, chrome: undefined };
  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    if (arg === '--check') opts.check = true;
    else if (arg === '--page' && argv[i + 1]) opts.page = path.resolve(argv[++i]);
    else if (arg === '--chrome' && argv[i + 1]) opts.chrome = argv[++i];
    else throw new Error(`unknown argument: ${arg}\n${USAGE}`);
  }
  return opts;
}

// Region id -> list of contents, in document order.
export function regions(html) {
  const map = new Map();
  for (const m of html.matchAll(REGION)) {
    if (!map.has(m[1])) map.set(m[1], []);
    map.get(m[1]).push(m[2]);
  }
  return map;
}

// Problems that make a region map unusable: missing or repeated ids.
function regionProblems(map, where) {
  const problems = [];
  const missing = REGION_IDS.filter((id) => !map.has(id));
  if (missing.length) problems.push(`${where}: missing region(s) ${missing.join(', ')}`);
  for (const [id, list] of map) {
    if (list.length > 1) problems.push(`${where}: region ${id} appears ${list.length} times`);
  }
  return problems;
}

/**
 * Put each region's rendered content into the file text.
 * Returns { text, changed } where changed lists the ids whose content differs.
 */
export function applyRegions(fileText, rendered) {
  const changed = [];
  const text = fileText.replace(REGION, (whole, id, inner) => {
    const next = rendered.get(id)[0];
    if (next === inner) return whole;
    changed.push(id);
    return `<!--@r:${id}-->${next}<!--@/r:${id}-->`;
  });
  return { text, changed };
}

/** Load the page with JavaScript and return the rendered outerHTML and boot state. */
export async function renderPage(pageFile, { chromePath } = {}) {
  const server = await startServer({
    root: path.dirname(pageFile),
    index: path.basename(pageFile),
    gzip: false,
  });
  let browser;
  try {
    browser = await launchChrome({ chromePath });
    const page = await browser.newPage();
    await page.setViewport({ ...VIEWPORT, dpr: 1, mobile: false });
    await page.emulate({ colorScheme: 'light', reducedMotion: 'no-preference' });
    await page.goto(server.url);
    await page.waitFor("document.documentElement.classList.contains('js') || document.documentElement.classList.contains('boot-failed')", {
      timeoutMs: 10000,
    });
    await page.evaluate('document.fonts.ready.then(() => true)');
    await page.frames(2);
    const state = await page.evaluate(() => {
      const fail = document.getElementById('bootFail');
      return {
        js: document.documentElement.classList.contains('js'),
        bootFail: fail ? (fail.hidden ? 'hidden' : 'shown') : 'missing',
        href: location.href,
        html: document.documentElement.outerHTML,
      };
    });
    const exceptions = page.consoleErrors().map((m) => `${m.kind}: ${m.text.split('\n')[0]}`);
    return { ...state, exceptions, host: new URL(server.url).host };
  } finally {
    await browser?.close().catch(() => {});
    await server.close();
  }
}

async function main() {
  let opts;
  try {
    opts = parseArgs(process.argv.slice(2));
  } catch (err) {
    console.error(err.message);
    return 2;
  }
  let before;
  try {
    before = readFileSync(opts.page);
  } catch (err) {
    console.error(`prerender: cannot read ${opts.page}: ${err.message}`);
    return 1;
  }
  const fileText = before.toString('utf8');
  console.log(`page     ${opts.page} (${before.length} bytes)`);

  const fileMap = regions(fileText);
  const unknown = [...fileMap.keys()].filter((id) => !REGION_IDS.includes(id));
  const problems = regionProblems(fileMap, 'file');
  if (unknown.length) problems.push(`file: region(s) not in the contract: ${unknown.join(', ')}`);
  if (problems.length) {
    for (const p of problems) console.error(`refused  ${p}`);
    return 1;
  }

  let result;
  try {
    result = await renderPage(opts.page, { chromePath: opts.chrome });
  } catch (err) {
    console.error(`refused  the render failed: ${err.message.split('\n')[0]}`);
    return 1;
  }
  console.log(`render   ${result.href} at ${VIEWPORT.width}x${VIEWPORT.height}`);
  for (const e of result.exceptions) console.log(`warning  ${e}`);
  if (!result.js) problems.push('<html> never got the class "js" (the script did not finish booting)');
  if (result.bootFail !== 'hidden') problems.push(`#bootFail is ${result.bootFail}, want hidden`);
  const rendered = regions(result.html);
  problems.push(...regionProblems(rendered, 'rendered page'));
  // The local server's address must never end up in the page.
  const leaks = [...rendered].filter(([, list]) => list.some((s) => s.includes(result.host))).map(([id]) => id);
  if (leaks.length) problems.push(`region(s) ${leaks.join(', ')} contain the local server address ${result.host}`);
  if (problems.length) {
    for (const p of problems) console.error(`refused  ${p}`);
    return 1;
  }

  const { text: merged, changed } = applyRegions(fileText, rendered);
  const text = merged.replace(/\r\n?/g, '\n');
  const fileChanged = text !== fileText;
  console.log(`regions  ${[...fileMap.keys()].join(' ')} (${fileMap.size})`);
  console.log(`changed  ${changed.length ? changed.join(' ') : 'none'}`);
  if (fileChanged && !changed.length) console.log('note     line endings changed to LF');

  if (opts.check) {
    console.log(`check    ${fileChanged ? 'the file would change' : 'the file is up to date'}`);
    return fileChanged ? 1 : 0;
  }
  if (!fileChanged) {
    console.log('file     unchanged, nothing written');
    return 0;
  }
  // Someone may rebuild the page while it renders; never overwrite their newer copy.
  const now = readFileSync(opts.page);
  if (!now.equals(before)) {
    console.error('refused  the file changed on disk while it was rendering; run again');
    return 1;
  }
  writeFileSync(opts.page, text, 'utf8');
  console.log(`file     changed, written (${Buffer.byteLength(text, 'utf8')} bytes)`);
  return 0;
}

const isMain = import.meta.main ?? (process.argv[1] !== undefined && path.resolve(process.argv[1]).toLowerCase() === fileURLToPath(import.meta.url).toLowerCase());
if (isMain) process.exitCode = await main();
