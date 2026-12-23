// node compare/public-site/animate.mjs --write
// Render the recorded round ends locally. No model calls or additional packages.
import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import {createHash} from "node:crypto";
import {writeFileSync} from "node:fs";
import {pluginRuns} from "./plugin-runs.mjs";
import {theme} from "./shell.mjs";

assert.deepEqual(process.argv.slice(2), ["--write"]);
const [{id, rounds}] = pluginRuns();
const threshold = 40;
assert.equal(id, "v1-v3");
assert.equal(rounds.find(row => row.block >= threshold), rounds.at(-1));
assert.deepEqual(rounds.slice(-2).map(r => [r.round, r.block.toFixed(2)]), [[10,"35.98"], [11,"57.37"]]);

// Runs in the pinned browser. Use the same palette throughout so static type
// and grid lines never shimmer. Reserve index 255 for unchanged pixels.
async function render(rounds, threshold) {
  const canvas = document.querySelector("canvas");
  const {width, height} = canvas;
  const ctx = canvas.getContext("2d", {alpha:false, willReadFrequently:true});
  if (!(await document.fonts.load("700 48px 'Libre Franklin'")).length) throw Error("Missing Libre Franklin");
  // The colours of theme.css. BLOCK is the hot line here, as in the chart on the page.
  const paper = "#BFE3FF", ink = "#1B1DA8", hot = "#E8360A", warm = "#FFC9B0", panel = "#ffffff", grid = "#B4B5E2";
  const palette = [];
  function ramp(start, end, steps) {
    const rgb = hex => hex.slice(1).match(/../g).map(x => parseInt(x, 16));
    const a = rgb(start), b = rgb(end);
    for (let step = 0; step <= steps; step++) {
      palette.push(a.map((v,i) => Math.round(v + (b[i] - v) * step / steps)));
    }
  }
  ramp(paper, ink, 40);
  for (const [color, steps] of [[ink, 48], [hot, 40], [warm, 12], [grid, 8]]) ramp(panel, color, steps);
  for (const color of [hot, ink]) ramp(warm, color, 32);

  const indices = new Map();
  function index(r, g, b) {
    const key = (r << 16) | (g << 8) | b;
    if (!indices.has(key)) {
      let best = 0, distance = Infinity;
      for (const [i, [red,green,blue]] of palette.entries()) {
        const d = (red-r)**2 + (green-g)**2 + (blue-b)**2;
        if (d < distance) { best = i; distance = d; }
      }
      indices.set(key, best);
    }
    return indices.get(key);
  }

  const frames = [];
  const previous = new Uint8Array(width * height).fill(255);
  function capture(delay) {
    const rgba = ctx.getImageData(0, 0, width, height).data;
    const pixels = new Uint8Array(previous.length).fill(255);
    let left = width, top = height, right = 0, bottom = 0;
    for (let i = 0; i < pixels.length; i++) {
      const value = index(rgba[i*4], rgba[i*4+1], rgba[i*4+2]);
      if (value === previous[i]) continue;
      previous[i] = pixels[i] = value;
      const x = i % width, y = Math.floor(i / width);
      left = Math.min(left,x); top = Math.min(top,y);
      right = Math.max(right,x); bottom = Math.max(bottom,y);
    }
    if (left === width) { frames.at(-1).delay += delay; return; }
    const rows = [];
    for (let y = top; y <= bottom; y++) {
      rows.push(String.fromCharCode(...pixels.subarray(y * width + left, y * width + right + 1)));
    }
    frames.push({left, top, w:right-left+1, h:rows.length, delay, pixels:btoa(rows.join(""))});
  }

  function text(label, x, y, size, color, weight = 620, align = "left") {
    ctx.font = weight + " " + size + "px 'Libre Franklin'";
    ctx.letterSpacing = (-size * (size > 40 ? .042 : .02)) + "px";
    ctx.fillStyle = color;
    ctx.textAlign = align;
    ctx.fillText(String(label), x, y);
  }
  function point(x,y,r,color) {
    ctx.beginPath();
    ctx.arc(x, y, r, 0, 2 * Math.PI);
    ctx.fillStyle = color;
    ctx.fill();
  }
  const x = i => 354 + 53 * i;
  const y = score => 410 - score * 3.75;
  const tasks = rounds[0].pairs;
  const base = () => {
    ctx.fillStyle = paper;
    ctx.fillRect(0,0,width,height);
    text("ARCI", 34, 57, 42, ink, 900);
    text("Research", 146, 57, 23, ink, 600);
    text("arcievals.com/research/", 926, 57, 23, ink, 700, "right");
    text("Why ARCI blocked a plugin change", 33, 126, 53, ink, 800);
    ctx.fillStyle = panel;
    ctx.fillRect(34, 154, 892, 314);
    ctx.fillStyle = ink;
    ctx.fillRect(257, 178, 2, 266);
    text("Claude Code plugin · v1 vs v3", 34, 511, 23, ink, 700);
    text("One recorded run · " + tasks + " tasks", 926, 511, 22, ink, 500, "right");
    for (const tick of [0,20,threshold,60]) {
      ctx.fillStyle = tick ? grid : ink;
      if (tick !== threshold) ctx.fillRect(343,Math.round(y(tick)),553,2);
      text(tick,330,y(tick)+7,20,ink,600,"right");
    }
    text("Round", 331, 446, 18, ink, 600, "right");
  };
  base();
  const background = ctx.getImageData(0,0,width,height);
  function draw(i, progress, pulse = 0) {
    ctx.putImageData(background,0,0);
    const row = rounds[i];
    const crossed = row.block >= threshold;
    text("Round " + row.round, 62, 215, 34, ink, 800);
    text(row.pairs + " pairs", 63, 246, 21, ink, 500);
    text("BLOCK score", 63, 304, 21, ink, 600);
    text(row.block.toFixed(2), 60, 361, 62, ink, 900);
    if (crossed) {
      ctx.fillStyle = hot;
      ctx.fillRect(62, 386, 162, 52);
      text(row.verdict, 74, 426, 39, panel, 900);
    } else text("CONTINUE", 63, 424, 25, ink, 800);
    const line = new Path2D();
    for (let j = 0; j <= i; j++) line.lineTo(x(j), y(rounds[j].block));
    // Reveal a connecting line only. Scores, verdicts and marked observations
    // change together at each completed round, never at an interpolated value.
    let end = x(i);
    if (progress) {
      end += progress * (x(i+1) - x(i));
      line.lineTo(end, y(row.block + (rounds[i+1].block - row.block) * progress));
    }
    const area = new Path2D(line);
    area.lineTo(end,y(0));
    area.lineTo(x(0),y(0));
    ctx.fillStyle = warm;
    ctx.fill(area);
    ctx.fillStyle = ink;
    for (let left = 343; left < 890; left += 12) ctx.fillRect(left,y(threshold)-2,4,4);
    text("Stop at " + threshold, 351, y(threshold)-14, 23, ink, 800);
    ctx.strokeStyle = hot;
    ctx.lineWidth = 6;
    ctx.lineJoin = "round";
    ctx.lineCap = "round";
    ctx.stroke(line);
    rounds.forEach((r,j) => {
      text(r.round, x(j), 446, 19, ink, j === i ? 900 : 500, "center");
      if (j > i) return;
      const radius = j === i ? 10 : 5;
      if (j === i && pulse > 0) {
        ctx.globalAlpha = pulse * .32;
        point(x(j), y(r.block), 22 - 7 * pulse, hot);
        ctx.globalAlpha = 1;
      }
      point(x(j), y(r.block), radius+3, panel);
      point(x(j), y(r.block), radius, hot);
    });
    if (i >= 9) text(rounds[9].block.toFixed(2), x(9)+17, y(rounds[9].block)+43, 22, ink, 700, "center");
    if (i === 10) {
      ctx.fillStyle = panel; // keeps the grid line out of the number
      ctx.fillRect(x(i)-100, y(row.block)-12, 82, 24);
      text(row.block.toFixed(2), x(i)-18, y(row.block)+10, 28, ink, 900, "right");
    }
  }
  rounds.forEach((_,i) => {
    if (i) {
      for (const pulse of [1, .6, .25]) {
        draw(i,0,pulse);
        capture(5);
      }
    }
    draw(i,0);
    capture(i === 0 ? 115 : i === 9 ? 135 : i === 10 ? 300 : 27);
    if (i === rounds.length - 1) return;
    for (let step = 1; step < 8; step++) {
      const t = step / 8;
      draw(i,t*t*(3-2*t));
      capture(5);
    }
  });
  return {width,height,palette,frames};
}

// GIF89a with a global color table and transparent frame deltas. Reset LZW
// before a tenth bit is required, keeping every code exactly nine bits.
function compress(pixels) {
  const bytes = [], dict = new Map();
  let bits = 0, count = 0;
  function emit(code) {
    bits |= code << count;
    count += 9;
    while (count >= 8) { bytes.push(bits & 255); bits >>>= 8; count -= 8; }
  }
  emit(256);
  let prefix = pixels[0];
  for (const value of pixels.subarray(1)) {
    const key = prefix * 256 + value;
    if (dict.has(key)) { prefix = dict.get(key); continue; }
    emit(prefix);
    dict.set(key, 258 + dict.size);
    if (dict.size === 252) { emit(256); dict.clear(); }
    prefix = value;
  }
  emit(prefix);
  emit(257);
  if (count) bytes.push(bits);
  return Buffer.from(bytes);
}

function encode({width,height,palette,frames}) {
  const word = n => [n & 255, n >> 8];
  const bytes = (...data) => Buffer.from(data.flat());
  assert(palette.length <= 255);
  const table = Buffer.alloc(768);
  Buffer.from(palette.flat()).copy(table);
  const parts = ["GIF89a",bytes(word(width),word(height),0xf7,0,0),table,
    bytes(0x21,0xff,11),"NETSCAPE2.0",bytes(3,1,0,0,0)];
  for (const {left,top,w,h,delay,pixels} of frames) {
    const data = compress(Buffer.from(pixels,"base64"));
    parts.push(bytes(0x21,0xf9,4,5,word(delay),255,0,0x2c,word(left),word(top),word(w),word(h),0,8));
    for (let pos = 0; pos < data.length; pos += 255) {
      const block = data.subarray(pos,pos+255);
      parts.push(bytes(block.length),block);
    }
    parts.push(bytes(0));
  }
  parts.push(bytes(0x3b));
  return Buffer.concat(parts.map(item => typeof item === "string" ? Buffer.from(item) : item));
}

const file = path => new URL(path,import.meta.url);
const driver = execFileSync("git", ["show","e6128e197d66edfaae823a00af3dce7919d8cc77:dev/cdp.mjs"], {
  cwd:file("../../"), windowsHide:true,
  env:{...process.env,GIT_NO_LAZY_FETCH:"1",GIT_NO_REPLACE_OBJECTS:"1"}
});
assert.equal(createHash("sha256").update(driver).digest("hex"),
  "9a18ae3d3f1d55be910f938e1686b59ccbe8bdd1705876911dee122ade573120");
const {launchChrome} = await import("data:text/javascript;base64," + driver.toString("base64"));
const browser = await launchChrome({args:["--host-resolver-rules=MAP * ~NOTFOUND"]});
try {
  const page = await browser.newPage();
  await page.send("Network.setBlockedURLs",{urls:["http://*","https://*"]});
  const html = `<!doctype html><meta charset="utf-8"><style>${theme}</style><canvas width="960" height="540"></canvas>`;
  await page.goto("data:text/html;base64,"+Buffer.from(html).toString("base64"));
  const animation = await page.evaluate(render,rounds,threshold);
  assert.deepEqual(page.consoleErrors(),[]);
  assert(page.network.every(r => r.url.startsWith("data:")));
  const gif = encode(animation);
  const seconds = animation.frames.reduce((s,f) => s + f.delay,0) / 100;
  assert(gif.length < 1500000 && seconds >= 10 && seconds <= 14);
  await page.evaluate(async data => {
    const image = new Image();
    image.src = "data:image/gif;base64," + data;
    await image.decode();
    if (image.naturalWidth !== 960 || image.naturalHeight !== 540) throw Error("Invalid GIF dimensions");
  }, gif.toString("base64"));
  writeFileSync(file("plugin-run.gif"),gif);
  console.log("Generated plugin-run.gif", animation.width, animation.height,
    animation.frames.length, "frames,", seconds, "seconds,", gif.length, "bytes");
} finally {
  await browser.close();
}
