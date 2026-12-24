// Record a short clip of the home page as a GIF. No packages: Node 24, Chrome, and this file.
//   node compare/public-site/clip.mjs SITE/index.html OUT.gif demo|terminal
// The page runs on a clock that this script moves by hand, so a slow machine does not change the pace.
import assert from "node:assert/strict";
import {spawn} from "node:child_process";
import {mkdtempSync, readFileSync, rmSync, writeFileSync} from "node:fs";
import {tmpdir} from "node:os";
import {join, resolve} from "node:path";
import {pathToFileURL} from "node:url";
import {inflateSync} from "node:zlib";

const [page, out, scene] = process.argv.slice(2);
assert(page && out && ["demo", "terminal"].includes(scene), "node compare/public-site/clip.mjs SITE/index.html OUT.gif demo|terminal");
const chrome = process.env.CHROME ?? (process.platform === "win32" ? "C:/Program Files/Google/Chrome/Application/chrome.exe" : "google-chrome");
const profile = mkdtempSync(join(tmpdir(), "clip-"));
const child = spawn(chrome, ["--headless=new", "--remote-debugging-port=0", "--hide-scrollbars", "--disable-gpu",
  "--force-color-profile=srgb", "--user-data-dir=" + profile, "about:blank"], {stdio:["ignore", "ignore", "pipe"]});
const endpoint = await new Promise((ok, no) => { let s = ""; child.stderr.on("data", d => { s += d; const m = s.match(/ws:\/\/\S+/); if (m) ok(m[0]); }); child.on("exit", no); });
const socket = new WebSocket(endpoint); await new Promise(r => socket.onopen = r);
let id = 0; const waiting = new Map();
socket.onmessage = ({data}) => { const m = JSON.parse(data); if (waiting.has(m.id)) { const [ok, no] = waiting.get(m.id); waiting.delete(m.id); m.error ? no(Error(m.error.message)) : ok(m.result); } };
const call = (method, params = {}, sessionId) => new Promise((ok, no) => { waiting.set(++id, [ok, no]); socket.send(JSON.stringify({id, method, params, sessionId})); });
const {targetId} = await call("Target.createTarget", {url:"about:blank"});
const {sessionId} = await call("Target.attachToTarget", {targetId, flatten:true});
const send = (m, p) => call(m, p, sessionId);
const run = async (expression) => { const r = await send("Runtime.evaluate", {expression, awaitPromise:true, returnByValue:true}); if (r.exceptionDetails) throw Error(r.exceptionDetails.exception?.description ?? r.exceptionDetails.text); return r.result.value; };

function clock() {
  let now = 0, next = 0; const jobs = new Map();
  const add = (fn, ms, args, every) => { jobs.set(++next, {at:now + Math.max(0, +ms || 0), fn, args, every}); return next; };
  const real = setTimeout; window.realWait = ms => new Promise(r => real(r, ms));
  window.setTimeout = (fn, ms, ...a) => add(fn, ms, a); window.setInterval = (fn, ms, ...a) => add(fn, ms, a, ms);
  window.clearTimeout = window.clearInterval = i => jobs.delete(i);
  window.requestAnimationFrame = fn => add(() => fn(now), 16, []); performance.now = () => now; Date.now = () => 1.8e12 + now;
  window.step = dt => {
    const end = now + dt;
    for (;;) {
      let first; for (const [k, j] of jobs) if (j.at <= end && (!first || j.at < first[1].at)) first = [k, j];
      if (!first) break;
      const [k, j] = first; now = j.at; if (j.every) j.at += j.every; else jobs.delete(k); j.fn(...j.args);
    }
    now = end;
    for (const a of document.getAnimations()) {
      if (!a.held) { a.held = true; a.pause(); a.currentTime = 0; }
      else { const last = a.effect.getComputedTiming().endTime, t = a.currentTime + dt; if (t >= last) a.finish(); else a.currentTime = t; }
    }
  };
}
// Narrow enough for the squares and the sign to stay large when GitHub shrinks the picture on a phone.
const width = 836;
await send("Page.enable"); await send("Runtime.enable");
await send("Emulation.setDeviceMetricsOverride", {width, height:1000, deviceScaleFactor:1, mobile:false});
await send("Emulation.setEmulatedMedia", {features:[{name:"prefers-reduced-motion", value:"no-preference"}]});
await send("Page.addScriptToEvaluateOnNewDocument", {source:"(" + clock + ")()"});
await send("Page.navigate", {url:page.startsWith("http") ? page : pathToFileURL(resolve(page)).href + (scene === "demo" ? "#run" : "")});
for (let i = 0; i < 100 && !await run("document.readyState === 'complete' && !!window.step"); i++) await new Promise(r => setTimeout(r, 50));
await run("document.fonts.ready.then(() => realWait(300))");
// A picture has no buttons to press.
await run("document.head.append(Object.assign(document.createElement('style'), {textContent:'#acts, .copy, .deck { visibility: hidden } #again { display: none } .plate { border: 0; padding: 0 } .say { font-size: 24px }'}))");

// PNG in, palette frames out. The page uses flat colours, so ramps between them cover the smoothed edges.
function png(bytes) {
  let at = 8, w, h, depth, kind; const parts = [];
  while (at < bytes.length) { const n = bytes.readUInt32BE(at), t = bytes.toString("latin1", at + 4, at + 8), d = bytes.subarray(at + 8, at + 8 + n);
    if (t === "IHDR") { w = d.readUInt32BE(0); h = d.readUInt32BE(4); depth = d[8]; kind = d[9]; } if (t === "IDAT") parts.push(d); at += 12 + n; }
  assert(depth === 8 && (kind === 2 || kind === 6)); const c = kind === 6 ? 4 : 3, raw = inflateSync(Buffer.concat(parts)), row = w * c, px = new Uint8Array(h * row);
  for (let y = 0; y < h; y++) { const f = raw[y * (row + 1)];
    for (let x = 0; x < row; x++) { const v = raw[y * (row + 1) + 1 + x], a = x >= c ? px[y * row + x - c] : 0, b = y ? px[(y - 1) * row + x] : 0, q = x >= c && y ? px[(y - 1) * row + x - c] : 0;
      const p = a + b - q, pa = Math.abs(p - a), pb = Math.abs(p - b), pc = Math.abs(p - q);
      px[y * row + x] = v + [0, a, b, (a + b) >> 1, pa <= pb && pa <= pc ? a : pb <= pc ? b : q][f]; } }
  return {w, h, c, px};
}
const palette = [];
const hex = s => s.match(/../g).map(x => parseInt(x, 16));
const ramp = (a, b, n) => { a = hex(a); b = hex(b); for (let i = 0; i <= n; i++) { const c = a.map((v, k) => Math.round(v + (b[k] - v) * i / n)); if (!palette.some(p => p.every((v, k) => v === c[k]))) palette.push(c); } };
const sky = "BFE3FF", ink = "1B1DA8", hot = "E8360A", white = "FFFFFF";
for (const [a, b, n] of [[sky, ink, 40], [sky, hot, 26], [white, ink, 40], [white, hot, 26], [sky, white, 8], [ink, hot, 14], [ink, "FF6A45", 14], [white, "FF6A45", 14]]) ramp(a, b, n);
assert(palette.length < 255, String(palette.length)); const CLEAR = 255, cache = new Map();
const near = (r, g, b) => { const k = r << 16 | g << 8 | b; let v = cache.get(k); if (v === undefined) { let best = Infinity; palette.forEach((p, i) => { const d = (p[0] - r) ** 2 + (p[1] - g) ** 2 + (p[2] - b) ** 2; if (d < best) { best = d; v = i; } }); cache.set(k, v); } return v; };
let box, last; const frames = [];
async function frame(cs) {
  const {data} = await send("Page.captureScreenshot", {format:"png", clip:{...box, scale:1}, captureBeyondViewport:true});
  const {w, h, c, px} = png(Buffer.from(data, "base64")), now = new Uint8Array(w * h);
  for (let i = 0; i < now.length; i++) now[i] = near(px[i * c], px[i * c + 1], px[i * c + 2]);
  let l = w, t = h, r = -1, b = -1;
  if (last) for (let i = 0; i < now.length; i++) if (now[i] !== last[i]) { const x = i % w, y = (i - x) / w; l = Math.min(l, x); r = Math.max(r, x); t = Math.min(t, y); b = Math.max(b, y); }
  if (!last) { l = t = 0; r = w - 1; b = h - 1; }
  if (r < 0) { frames.at(-1).cs += cs; return; }
  const fw = r - l + 1, fh = b - t + 1, part = new Uint8Array(fw * fh);
  for (let y = 0; y < fh; y++) for (let x = 0; x < fw; x++) { const i = (y + t) * w + x + l; part[y * fw + x] = last && last[i] === now[i] ? CLEAR : now[i]; }
  frames.push({l, t, fw, fh, part, cs}); frames.w = w; frames.h = h; last = now;
}
const measure = async (sel, pad) => { box = await run(`(() => { const r = document.querySelector(${JSON.stringify(sel)}).getBoundingClientRect(); return {x:Math.max(0, Math.floor(r.left + scrollX - ${pad})), y:Math.floor(r.top + scrollY - ${pad}), width:Math.ceil(Math.min(innerWidth, r.width + ${2 * pad})), height:Math.ceil(r.height + ${2 * pad})}; })()`); };
const film = async (ms, dt = 100) => { for (let t = 0; t < ms; t += dt) { await run(`step(${dt})`); await frame(dt / 10); } };
const hold = ms => { frames.at(-1).cs += ms / 10; };
if (scene === "demo") {
  // Open on the answer, so a reader whose GIF is paused still sees the point. Then play both tests.
  await run("step(6500)"); await measure("#plate", 24); await film(100); hold(2400);
  await run("document.getElementById('again').click()"); await film(5200); hold(3000);
  await run("document.getElementById('run2').click()"); await film(6600); hold(4500);
} else {
  await run("document.getElementById('replay').click()"); await measure("#term", 20); await film(6000); hold(4500);
}
const text = await run("document.getElementById(" + JSON.stringify(scene === "demo" ? "say" : "term") + ").innerText");
assert.match(text, scene === "demo" ? /10\.8 fewer passes in 100/ : /VERDICT: BLOCK \(exit 1\)[\s\S]*18 of 20/);

function lzw(pixels) {
  const bytes = []; let bits = 0, size = 9, acc = 0, table = new Map(), next = 258;
  const put = c => { acc |= c << bits; bits += size; while (bits >= 8) { bytes.push(acc & 255); acc >>>= 8; bits -= 8; } };
  put(256); let prefix = pixels[0];
  for (let i = 1; i < pixels.length; i++) { const k = prefix << 8 | pixels[i], hit = table.get(k);
    if (hit !== undefined) { prefix = hit; continue; }
    put(prefix); prefix = pixels[i];
    if (next < 4096) { table.set(k, next++); if (next > 1 << size && size < 12) size++; } else { put(256); table = new Map(); next = 258; size = 9; } }
  put(prefix); put(257); if (bits) bytes.push(acc & 255); return Buffer.from(bytes);
}
const u16 = n => [n & 255, n >> 8], body = [Buffer.from("GIF89a"), Buffer.from([...u16(frames.w), ...u16(frames.h), 0xf7, 0, 0])];
body.push(Buffer.from(Array.from({length:256}, (_, i) => palette[i] ?? [0, 0, 0]).flat()), Buffer.from([0x21, 0xff, 11, ...Buffer.from("NETSCAPE2.0"), 3, 1, 0, 0, 0]));
for (const f of frames) {
  body.push(Buffer.from([0x21, 0xf9, 4, 0b101, ...u16(Math.round(f.cs)), CLEAR, 0, 0x2c, ...u16(f.l), ...u16(f.t), ...u16(f.fw), ...u16(f.fh), 0, 8]));
  const data = lzw(f.part); for (let i = 0; i < data.length; i += 255) { const part = data.subarray(i, i + 255); body.push(Buffer.from([part.length]), part); } body.push(Buffer.from([0]));
}
body.push(Buffer.from([0x3b])); const gif = Buffer.concat(body); writeFileSync(out, gif);
console.log(out, frames.w + "x" + frames.h, frames.length + " frames", (frames.reduce((s, f) => s + f.cs, 0) / 100).toFixed(1) + " s", (gif.length / 1024).toFixed(0) + " KB");
socket.close(); child.kill(); await new Promise(r => child.on("close", r)); for (let i = 0; i < 10; i++) try { rmSync(profile, {recursive:true, force:true}); break; } catch { await new Promise(r => setTimeout(r, 200)); }
