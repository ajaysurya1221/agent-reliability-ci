// Screenshot matrix and contact sheet for the calculator page.
//
// Usage: node dev/shots.mjs <outDir> [--only name[,name]] [--root dir] [--index file] [--chrome path]
//   names: default, zero, nocap, table, three, nojs, fold, contact
//
// Writes <state>-<width>-<theme>.png (full page), default-<width>-<theme>-fold.png
// (first screen only), contact.html and contact-sheet.png. Prints each file with its
// size and the body background it saw. Exit code 1 on any failure.

import fs from 'node:fs';
import path from 'node:path';
import { startServer, DEFAULT_ROOT } from './serve.mjs';
import { launchChrome, sleep } from './cdp.mjs';

const WIDTHS = [
  { width: 1280, height: 800, dpr: 1, mobile: false },
  { width: 390, height: 844, dpr: 2, mobile: true },
];
const THEMES = ['light', 'dark'];
const REQUIRED = [
  { name: 'default', path: '/' },
  { name: 'zero', path: '/?loss=0' },
  { name: 'nocap', path: '/?tasks=50' },
  { name: 'table', path: '/?view=table' },
];
const EXTRAS = [
  { name: 'three', path: '/?loss=3' },
  { name: 'nojs', path: '/', js: false },
];

function parseArgs(argv) {
  const opts = { outDir: null, only: null, root: DEFAULT_ROOT, index: 'index.html', chrome: undefined };
  for (let i = 0; i < argv.length; i++) {
    const [flag, inline] = argv[i].split(/=(.*)/s);
    const value = () => inline ?? argv[++i];
    if (flag === '--only') opts.only = value().split(',').map((s) => s.trim()).filter(Boolean);
    else if (flag === '--root') opts.root = value();
    else if (flag === '--index') opts.index = value();
    else if (flag === '--chrome') opts.chrome = value();
    else if (flag.startsWith('--')) throw new Error(`unknown argument ${argv[i]}`);
    else if (!opts.outDir) opts.outDir = argv[i];
    else throw new Error(`unexpected argument ${argv[i]}`);
  }
  if (!opts.outDir) throw new Error('Usage: node dev/shots.mjs <outDir> [--only name[,name]]');
  return opts;
}

const fmtBytes = (n) => n.toLocaleString('en-US');

// Read the background the page shows: body, else html, else the canvas default.
function pageBackground() {
  const parse = (s) => {
    const m = s.match(/rgba?\(([\d.]+)[\s,]+([\d.]+)[\s,]+([\d.]+)(?:\s*[,/]\s*([\d.]+))?/);
    return m ? [+m[1], +m[2], +m[3], m[4] === undefined ? 1 : +m[4]] : null;
  };
  const body = getComputedStyle(document.body).backgroundColor;
  const html = getComputedStyle(document.documentElement).backgroundColor;
  const pick = [body, html].map((s) => [s, parse(s)]).find(([, c]) => c && c[3] > 0);
  const [text, c] = pick ?? ['canvas default', matchMedia('(prefers-color-scheme: dark)').matches ? [18, 18, 18, 1] : [255, 255, 255, 1]];
  const ch = (v) => {
    v /= 255;
    return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  };
  return { body, used: text, luminance: 0.2126 * ch(c[0]) + 0.7152 * ch(c[1]) + 0.0722 * ch(c[2]) };
}

// Fonts, finished animations, then two animation frames.
async function settle(page) {
  await page
    .send('Runtime.evaluate', { expression: 'document.fonts.ready.then(() => true)', awaitPromise: true }, 5000)
    .catch(() => {});
  if (page.javaScriptEnabled !== false) {
    await page
      .send(
        'Runtime.evaluate',
        {
          expression: `Promise.race([
            Promise.all(document.getAnimations()
              .filter(a => a.effect && a.effect.getComputedTiming().endTime !== Infinity)
              .map(a => a.finished.catch(() => null))),
            new Promise(r => setTimeout(r, 1500))
          ]).then(() => true)`,
          awaitPromise: true,
        },
        5000,
      )
      .catch(() => {});
  }
  await page.frames(2);
}

async function shoot(browser, origin, outDir, job) {
  const page = await browser.newPage();
  try {
    await page.setViewport(job.viewport);
    await page.emulate({ colorScheme: job.theme, reducedMotion: 'no-preference' });
    if (job.js === false) await page.setJavaScriptEnabled(false);
    const res = await page.goto(origin + job.path);
    if (!res.loaderId) await page.reload();
    await settle(page);
    const bg = await page.evaluate(pageBackground);
    const file = path.join(outDir, job.file);
    const buf = await page.screenshot({ path: file, fullPage: job.fullPage });
    const dark = bg.luminance < 0.2;
    const themeOk = job.theme === 'dark' ? dark : bg.luminance > 0.4;
    const note = `body ${bg.body}${bg.used !== bg.body ? `, page ${bg.used}` : ''}`;
    if (themeOk) return { ok: true, line: `PASS ${job.file} ${fmtBytes(buf.length)} bytes (${note})` };
    return {
      ok: false,
      line: `FAIL ${job.file}: ${fmtBytes(buf.length)} bytes written, but the ${job.theme} theme shows a ${dark ? 'dark' : 'light'} background (${note})`,
    };
  } finally {
    await page.close();
  }
}

// Contact sheet: the 16 required shots, labelled, on a dark background.
function contactHtml(outDir) {
  const cell = (state, w, theme) => {
    const file = `${state}-${w}-${theme}.png`;
    const exists = fs.existsSync(path.join(outDir, file));
    const img = exists ? `<img src="${file}" alt="">` : '<div class="missing">missing</div>';
    return `<figure><figcaption>${state} · ${w} · ${theme}</figcaption>${img}</figure>`;
  };
  const desktop = THEMES.map((t) => REQUIRED.map((s) => cell(s.name, 1280, t)).join('\n')).join('\n');
  const phone = REQUIRED.flatMap((s) => THEMES.map((t) => cell(s.name, 390, t))).join('\n');
  return `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Contact sheet</title>
<style>
  body { margin: 0; padding: 24px; background: #0e1116; color: #d8dee6; font: 14px/1.4 system-ui, sans-serif; }
  h2 { font-size: 16px; font-weight: 600; margin: 8px 0 12px; color: #fff; }
  section + section { margin-top: 28px; }
  .grid { display: grid; gap: 16px; align-items: start; }
  .desktop { grid-template-columns: repeat(4, 1fr); }
  .phone { grid-template-columns: repeat(8, 1fr); gap: 12px; }
  figure { margin: 0; }
  figcaption { font: 12px/1.3 ui-monospace, Consolas, monospace; margin-bottom: 6px; color: #aeb8c4; }
  img { display: block; width: 100%; height: auto; border: 1px solid #2c333d; }
  .missing { height: 120px; display: grid; place-items: center; border: 1px dashed #59606b; color: #8a939e; }
</style>
</head>
<body>
<section><h2>1280 px (light row, then dark row)</h2><div class="grid desktop">
${desktop}
</div></section>
<section><h2>390 px phone, dpr 2</h2><div class="grid phone">
${phone}
</div></section>
</body>
</html>
`;
}

async function buildContactSheet(browser, outDir) {
  const html = contactHtml(outDir);
  fs.writeFileSync(path.join(outDir, 'contact.html'), html);
  const lines = [`PASS contact.html ${fmtBytes(Buffer.byteLength(html))} bytes`];
  const server = await startServer({ root: outDir, gzip: false });
  const page = await browser.newPage();
  try {
    await page.setViewport({ width: 1600, height: 900, dpr: 1, mobile: false });
    await page.goto(`${server.url}contact.html`);
    await page.evaluate(() => Promise.all([...document.images].map((img) => img.decode().catch(() => null))));
    await page.frames(2);
    const height = await page.documentHeight();
    const buf = await page.screenshot({ path: path.join(outDir, 'contact-sheet.png'), fullPage: true });
    lines.push(`PASS contact-sheet.png ${fmtBytes(buf.length)} bytes (1600 x ${height})`);
  } finally {
    await page.close();
    await server.close();
  }
  return lines;
}

async function main() {
  let opts;
  try {
    opts = parseArgs(process.argv.slice(2));
  } catch (err) {
    console.error(err.message);
    return 1;
  }
  const want = (name) => !opts.only || opts.only.includes(name);
  const known = [...REQUIRED, ...EXTRAS].map((s) => s.name).concat('fold', 'contact');
  const unknown = (opts.only ?? []).filter((n) => !known.includes(n));
  if (unknown.length) {
    console.error(`unknown name(s): ${unknown.join(', ')}. Known: ${known.join(', ')}`);
    return 1;
  }

  const outDir = path.resolve(opts.outDir);
  fs.mkdirSync(outDir, { recursive: true });

  // Build the job list.
  const jobs = [];
  for (const state of [...REQUIRED, ...EXTRAS]) {
    if (!want(state.name)) continue;
    for (const viewport of WIDTHS) {
      for (const theme of THEMES) {
        jobs.push({ ...state, viewport, theme, fullPage: true, file: `${state.name}-${viewport.width}-${theme}.png` });
      }
    }
  }
  if (want('fold')) {
    for (const viewport of WIDTHS) {
      for (const theme of THEMES) {
        jobs.push({ name: 'fold', path: '/', viewport, theme, fullPage: false, file: `default-${viewport.width}-${theme}-fold.png` });
      }
    }
  }

  const started = Date.now();
  let failures = 0;
  let written = 0;
  let server;
  let browser;
  try {
    server = await startServer({ root: opts.root, index: opts.index });
    browser = await launchChrome({ chromePath: opts.chrome });
    const origin = server.url.replace(/\/$/, '');
    console.log(`Shooting ${opts.root} (${opts.index}) into ${outDir}`);
    for (const job of jobs) {
      try {
        const r = await shoot(browser, origin, outDir, job);
        console.log(r.line);
        written++;
        if (!r.ok) failures++;
      } catch (err) {
        console.log(`FAIL ${job.file}: ${err.message.split('\n')[0]}`);
        failures++;
      }
      await sleep(0);
    }
    if (want('contact')) {
      try {
        for (const line of await buildContactSheet(browser, outDir)) console.log(line);
        written += 2;
      } catch (err) {
        console.log(`FAIL contact-sheet.png: ${err.message.split('\n')[0]}`);
        failures++;
      }
    }
  } catch (err) {
    console.log(`FAIL setup: ${err.message}`);
    failures++;
  } finally {
    await browser?.close().catch(() => {});
    await server?.close();
  }
  const secs = ((Date.now() - started) / 1000).toFixed(1);
  console.log(`Summary: ${written} files written, ${failures} failure(s) in ${secs}s`);
  return failures ? 1 : 0;
}

process.exitCode = await main();
