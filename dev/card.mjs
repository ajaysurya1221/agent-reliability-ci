#!/usr/bin/env node
// card.mjs: render dev/social-card.html to ../social-card.png at 1200x630.
//
// Usage: node dev/card.mjs [--out <file>]
// Uses headless Chrome (or Edge; set CHROME to override). The PNG is written
// to a temp file first and only copied into place when its IHDR says 1200x630.

import { execFileSync } from 'node:child_process';
import { copyFileSync, existsSync, mkdtempSync, readFileSync, rmSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const DEV = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(DEV, '..');
const SOURCE = path.join(DEV, 'social-card.html');
const WIDTH = 1200;
const HEIGHT = 630;
const WARN_BYTES = 300 * 1024;
const BROWSERS = [
  process.env.CHROME,
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/usr/bin/google-chrome',
  '/usr/bin/chromium',
].filter(Boolean);

const args = process.argv.slice(2);
const outIndex = args.indexOf('--out');
const OUT = outIndex === -1 ? path.join(ROOT, 'social-card.png') : path.resolve(args[outIndex + 1] ?? '');

// Width, height and size of a PNG file, or null if it is not a PNG.
function pngInfo(file) {
  if (!existsSync(file)) return null;
  const png = readFileSync(file);
  const signature = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
  if (png.length < 24 || !png.subarray(0, 8).equals(signature) || png.toString('latin1', 12, 16) !== 'IHDR') return null;
  return { width: png.readUInt32BE(16), height: png.readUInt32BE(20), bytes: png.length };
}

// One headless screenshot with the given window size.
// Grayscale text antialiasing (no ClearType colour fringes) and plain sRGB colours.
function shoot(browser, file, width, height, profile) {
  rmSync(file, { force: true });
  execFileSync(browser, [
    '--headless=new', '--disable-gpu', '--hide-scrollbars', '--force-device-scale-factor=1',
    `--window-size=${width},${height}`, '--default-background-color=00000000',
    '--disable-lcd-text', '--force-color-profile=srgb',
    `--user-data-dir=${profile}`, '--no-first-run', '--no-default-browser-check', '--disable-extensions',
    '--run-all-compositor-stages-before-draw', '--virtual-time-budget=3000',
    `--screenshot=${file}`, pathToFileURL(SOURCE).href,
  ], { stdio: 'ignore', timeout: 60000 });
  return pngInfo(file);
}

function main() {
  const browser = BROWSERS.find(b => existsSync(b));
  if (!browser) {
    console.log('FAIL card  no Chrome or Edge found (set CHROME=<path>)');
    process.exit(1);
  }
  const tmp = mkdtempSync(path.join(os.tmpdir(), 'arci-card-'));
  const shot = path.join(tmp, 'card.png');
  let info = null;
  try {
    // If the browser crops the viewport, grow the window by the missing pixels and retry.
    let [w, h] = [WIDTH, HEIGHT];
    for (let attempt = 1; attempt <= 3; attempt++) {
      info = shoot(browser, shot, w, h, path.join(tmp, 'profile'));
      if (!info) break;
      console.log(`     attempt ${attempt}: --window-size=${w},${h} gave ${info.width}x${info.height}`);
      if (info.width === WIDTH && info.height === HEIGHT) break;
      if (info.width > WIDTH || info.height > HEIGHT) break;
      [w, h] = [w + WIDTH - info.width, h + HEIGHT - info.height];
    }
    if (!info || info.width !== WIDTH || info.height !== HEIGHT) {
      const got = info ? `${info.width}x${info.height}` : 'no PNG';
      console.log(`FAIL card  ${path.basename(browser)} rendered ${got}, expected ${WIDTH}x${HEIGHT}; ${OUT} not changed`);
      process.exit(1);
    }
    copyFileSync(shot, OUT);
  } finally {
    rmSync(tmp, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
  }
  const final = pngInfo(OUT);
  const status = final.bytes > WARN_BYTES ? 'WARN' : 'PASS';
  console.log(`${status} card  ${OUT}`);
  console.log(`     width ${final.width}, height ${final.height}, ${final.bytes.toLocaleString('en-US')} bytes${status === 'WARN' ? ' (above 300 KB)' : ''}`);
}

main();
