// Draws ARCI's picture as SVG: a white beam where nothing is decided, rounds as rings, the evidence as a
// line, and colour where a test reached an answer. GitHub shows these files as pictures, so the lettering
// is outlines. letters.json holds Red Hat Display under the SIL Open Font License
// (compare/public-site/art/RedHatFont-LICENSE.txt).
import {readFileSync} from "node:fs";

const letters = JSON.parse(readFileSync(new URL("letters.json", import.meta.url), "utf8"));
const n = v => String(Math.round(v * 10) / 10);
const rad = degrees => degrees * Math.PI / 180;

export const themes = {
  light:{ink:"#0a2230", soft:"#4d6270", ship:"#007a66", stop:"#d8323c", page:"#ffffff", ring:"#1a5a7a", ringTo:.12, rest:.17,
    up:["#d3f5ea", "#4fd6bd", "#00a48c"], down:["#ffe4d3", "#ff9474", "#ef4048"]},
  dark:{ink:"#eef4f6", soft:"#a9bac3", ship:"#5fe0c4", stop:"#ff7a72", page:"#0d1117", ring:"#9fd0e6", ringTo:.14, rest:.34,
    up:["#0d3b3a", "#119a86", "#5fe0c4"], down:["#40201f", "#c9493f", "#ff857b"]}
};

export function text(words, x, y, size, {weight = 500, fill = "#000", anchor = "start", track = -.035, extra = ""} = {}) {
  const {glyphs, kern} = letters[weight], scale = size / 1000, parts = [];
  let at = 0;
  [...words].forEach((c, i, all) => {
    if (!glyphs[c]) throw Error("No outline for " + c);
    if (glyphs[c][1]) parts.push([at, glyphs[c][1]]);
    at += glyphs[c][0] + (kern[c + all[i + 1]] ?? 0) + track * 1000;
  });
  const width = (at - track * 1000) * scale;
  const left = anchor === "end" ? x - width : anchor === "middle" ? x - width / 2 : x;
  const d = parts.map(([dx, path]) => path.replace(/([MLQC])([^MLQCZ]*)/g, (_, op, args) => op +
    args.split(" ").map((v, i) => n(i % 2 ? +v * scale + y : (+v + dx) * scale + left)).join(" "))).join("");
  return `<path fill="${fill}"${extra} d="${d}"/>`;
}

// The angle of a piece of evidence: 1 is enough for an answer. Past the line it bends a little further.
const bend = (e, B) => Math.sign(e) * rad(Math.abs(e) <= 1 ? B * Math.abs(e) : B + 9 * (1 - Math.exp(1 - Math.abs(e))));

// line: [[share of all rounds, evidence], ...]. misses: which of its points were a lost task.
// box: [top, bottom], where the light fades out so that it never meets the edge of the picture.
// move: {wait, grow} in seconds draws it once. Without it, and with reduced motion, the picture is finished.
export function scene({x, y, R, B = 17, rings = 5, line, misses = [], answer, id, box, thick = 6, dot = 5}, t, move) {
  const at = (r, a) => [x + r * Math.cos(a), y - r * Math.sin(a)], p = q => q.map(n).join(" ");
  const radius = k => R * Math.sqrt(k / rings);
  const points = line.map(([share, e]) => at(R * Math.sqrt(share), bend(e, B)));
  const decided = Math.ceil(line.at(-1)[0] * rings - 1e-9);     // the ring in which the line ended
  const sector = (r0, r1, a0, a1) => {
    const turn = a1 > a0 ? 0 : 1;
    return `M${p(at(r0, a0))}L${p(at(r1, a0))}A${n(r1)} ${n(r1)} 0 0 ${turn} ${p(at(r1, a1))}L${p(at(r0, a1))}A${n(r0)} ${n(r0)} 0 0 ${1 - turn} ${p(at(r0, a0))}z`;
  };
  const step = rings > 8 ? 5 : 1, shells = Array.from({length:rings / step}, (_, i) => [i * step, (i + 1) * step]);
  const [top, bottom] = box ?? [y - R, y + R], area = `x="${n(x)}" y="${n(top)}" width="${n(R * 1.05)}" height="${n(bottom - top)}"`, sheet = `M${n(x)} ${n(top)}h${n(R * 1.05)}v${n(bottom - top)}h-${n(R * 1.05)}z`;
  let glow = "", glass = "";
  // All light starts softly beside the first point and ends softly before the edge of the picture.
  let defs = `<linearGradient id="${id}h" gradientUnits="userSpaceOnUse" x1="${n(x)}" y1="0" x2="${n(x + R * .5)}" y2="0"><stop stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#fff"/></linearGradient>` +
    `<linearGradient id="${id}v" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#fff" stop-opacity="0"/><stop offset=".2" stop-color="#fff"/><stop offset=".78" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>` +
    `<mask id="${id}hm" maskUnits="userSpaceOnUse" ${area}><path fill="url(#${id}h)" d="${sheet}"/></mask><mask id="${id}vm" maskUnits="userSpaceOnUse" ${area}><path fill="url(#${id}v)" d="${sheet}"/></mask>`;

  // Colour on both sides of the beam. It fades away from the line and is strong where the test ended.
  for (const side of [1, -1]) {
    const name = id + (side > 0 ? "u" : "d"), colours = side > 0 ? t.up : t.down, won = answer === (side > 0 ? "ship" : "stop");
    const a = rad(B) * side, from = at(R * .55, a), to = [from[0] - Math.sin(rad(B)) * R * .6, from[1] - Math.cos(rad(B)) * R * .6 * side];
    defs += `<linearGradient id="${name}f" gradientUnits="userSpaceOnUse" x1="${n(from[0])}" y1="${n(from[1])}" x2="${n(to[0])}" y2="${n(to[1])}">` +
      `<stop stop-color="#fff" stop-opacity="0"/><stop offset=".05" stop-color="#fff"/><stop offset=".36" stop-color="#fff" stop-opacity=".8"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>` +
      `<mask id="${name}m" maskUnits="userSpaceOnUse" ${area}><path fill="url(#${name}f)" d="${sheet}"/></mask>`;
    let colour = "";
    for (const [k0, k1] of shells) {
      const r0 = radius(k0), r1 = radius(k1), away = Math.max(0, k0 / step + 1 - Math.ceil(decided / step), (Math.ceil(decided / step) - k0 / step - 1) * .7);
      const strength = won ? Math.max(.14, Math.exp(-away * .55)) : t.rest;
      defs += `<radialGradient id="${name}${k1}" gradientUnits="userSpaceOnUse" cx="${n(x)}" cy="${n(y)}" r="${n(r1)}"><stop offset="${n(100 * r0 / r1)}%" stop-color="${colours[0]}" stop-opacity="${won ? .45 : .2}"/>` +
        `<stop offset="${n(100 * (r0 + (r1 - r0) * .5) / r1)}%" stop-color="${colours[1]}" stop-opacity="${won ? .95 : .75}"/><stop offset="100%" stop-color="${colours[2]}"/></radialGradient>`;
      colour += `<path fill="url(#${name}${k1})" opacity="${strength.toFixed(2)}" d="${sector(r0, r1, a, rad(88) * side)}"/>`;
    }
    glow += `<g mask="url(#${name}m)"${won && move ? ` class="${id}won"` : ""}>${colour}</g>`;
  }

  // The rounds: glass that darkens a little towards its edge.
  for (const [k0, k1] of shells) {
    const r0 = radius(k0), r1 = radius(k1);
    defs += `<radialGradient id="${id}g${k1}" gradientUnits="userSpaceOnUse" cx="${n(x)}" cy="${n(y)}" r="${n(r1)}"><stop offset="${n(100 * (r0 + (r1 - r0) * .35) / r1)}%" stop-color="${t.ring}" stop-opacity="0"/>` +
      `<stop offset="100%" stop-color="${t.ring}" stop-opacity="${t.ringTo}"/></radialGradient>`;
    glass += `<path fill="url(#${id}g${k1})" d="${sector(r0, r1, rad(80), rad(-80))}"/>`;
  }
  const rims = [1, -1].map(s => `<path stroke="${t.ink}" stroke-opacity=".8" stroke-width="${n(thick * .45)}" stroke-dasharray=".1 ${n(thick * 1.6)}" d="M${p(at(R * .05, rad(B) * s))}L${p(at(R, rad(B) * s))}"/>`).join("");

  // Drawn once: the line grows, each lost task appears as the line reaches it, and colour comes with the answer.
  const lengths = points.map((q, i) => i ? Math.hypot(q[0] - points[i - 1][0], q[1] - points[i - 1][1]) : 0), total = lengths.reduce((a, b) => a + b, 0);
  let sum = 0;
  const when = lengths.map(l => (sum += l) / total);
  const tone = answer === "ship" ? t.ship : answer === "stop" ? t.stop : t.ink, last = points.at(-1);
  const dots = misses.map(i => `<circle cx="${n(points[i][0])}" cy="${n(points[i][1])}" r="${n(dot)}"${move ? ` style="animation-delay:${(move.wait + when[i] * move.grow).toFixed(2)}s"` : ""}/>`).join("");
  const named = part => move ? ` class="${id}${part}"` : "", done = move && move.wait + move.grow;
  return {
    defs,
    body:`<g mask="url(#${id}vm)"><g mask="url(#${id}hm)">${glass}${glow}</g></g><g fill="none" stroke-linecap="round" stroke-linejoin="round">${rims}<path${named("line")} pathLength="1" stroke="${t.ink}" stroke-width="${n(thick)}" d="M${points.map(p).join("L")}"/></g>` +
      (dots && `<g fill="${t.stop}"${named("dots")}>${dots}</g>`) + `<circle cx="${n(x)}" cy="${n(y)}" r="${n(thick * 1.6)}" fill="${t.ink}"/>` +
      `<g${named("end")}><circle cx="${n(last[0])}" cy="${n(last[1])}" r="${n(thick * 4.6)}" fill="${tone}" opacity=".2"/><circle cx="${n(last[0])}" cy="${n(last[1])}" r="${n(thick * 2.4)}" fill="${tone}" stroke="${t.page}" stroke-width="${n(thick * .8)}"/></g>`,
    css:move ? `.${id}line{stroke-dasharray:1;animation:${id}grow ${move.grow}s linear ${move.wait}s both}.${id}dots circle{animation:${id}show .01s linear both}` +
      `.${id}end{animation:${id}show .4s ease-out ${(done - .05).toFixed(2)}s both}.${id}won{animation:${id}show 1.2s ease-out ${(done - .15).toFixed(2)}s both}` +
      `@keyframes ${id}grow{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}@keyframes ${id}show{from{opacity:0}to{opacity:1}}` : "",
    place:(share, degrees) => at(R * share, rad(degrees))
  };
}

export const mark = (x, y, scale, t) => `<g transform="translate(${n(x)} ${n(y)}) scale(${scale})" fill="none" stroke="${t.ink}" stroke-width="2.6" stroke-linecap="round">` +
  `<path stroke-width="1.3" stroke-dasharray=".1 3" opacity=".75" d="M4 14 31 5M4 14l27 9"/><path d="M4 14c10 0 14-1 21-11"/>` +
  `<circle cx="4" cy="14" r="2.6" fill="${t.ink}" stroke="none"/><circle cx="25.4" cy="3.6" r="3.6" fill="${t.ship}" stroke="none"/></g>`;

export const svg = (width, height, title, {defs = "", css = "", body}) =>
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" role="img" aria-labelledby="t"><title id="t">${title}</title>` +
  (css && `<style>@media (prefers-reduced-motion:no-preference){${css}}</style>`) + (defs && `<defs>${defs}</defs>`) + body + "</svg>\n";
