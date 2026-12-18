// Public routing and presentation only. The pinned calculator remains the
// source of its data, simulator output, recommendations and formatting.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";

export const siteRoot = "https://arci-switch.pages.dev/";
const calculator = siteRoot + "plan/calculator/";
const oldRoot = "https://ajaysurya1221.github.io/agent-reliability-ci/";

function policy(scripts) {
  const hashes = scripts.map(s => "'sha256-" + createHash("sha256").update(s).digest("base64") + "'");
  return '<meta name="referrer" content="no-referrer">\n' +
    '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; script-src ' + hashes.join(" ") +
    '; style-src \'unsafe-inline\'; img-src data:; font-src data:; base-uri \'none\'; form-action \'none\'; connect-src \'none\'">';
}

const navStyle = `
.site-head{background:#fff;border-color:#dfe5ec;color:#112039}
.site-head .nav{width:min(1104px,92%);min-height:70px}
.site-head .identity{color:inherit}
.site-head .mark{width:32px;height:32px}
.site-head .word{font-size:21px;font-weight:810;letter-spacing:-.05em}
.site-head .nav-links{gap:30px}
.site-head .nav-links a{min-height:70px;color:var(--quiet);font-weight:580;font-size:14px}
.site-head .nav-links a:is(:hover,[aria-current]){color:var(--link)}
.site-head [aria-current]{box-shadow:inset 0 -3px var(--link)}
.site-head .resources{display:flex;gap:18px}
.site-head .resources a{display:inline-flex;align-items:center;min-height:44px;font-size:14px;font-weight:580;text-decoration:none}
.site-head .resources a:hover{text-decoration:underline}
.site-head :focus-visible{outline-offset:-3px}
@media(prefers-color-scheme:dark){
 .site-head{background:var(--panel);border-color:var(--line);color:var(--ink)}
 .site-head .mark rect:first-child{stroke:var(--mark-edge);stroke-width:1.5}
}
@media(min-width:761px){
 .site-head .nav{display:grid;grid-template-columns:1fr auto 1fr}
 .site-head .identity{justify-self:start}
 .site-head .resources{justify-self:end}
}
@media(max-width:760px){
 .site-head .nav{flex-wrap:wrap;gap:0;padding-top:12px}
 .site-head .nav-links{order:3;width:100%;justify-content:center}
 .site-head .nav-links a{min-height:50px}
}
@media(max-width:550px){
 .site-head .nav{padding-top:7px}
 .site-head .identity{gap:7px}
 .site-head .mark{width:27px;height:27px}
 .site-head .word{font-size:18px}
 .site-head .resources a{font-size:12px}
 .site-head .nav-links{gap:5vw}
 .site-head .nav-links a{min-height:44px;font-size:13px}
}
@media print{
 .site-head .resources{display:none}
 .site-head .nav{min-height:44px}
}
`;

export function hostedCalculator(verified) {
  const mark = readFileSync(new URL("../docs/assets/mark.svg", import.meta.url), "utf8")
    .replaceAll("\r\n", "\n").trim().replace(/role="img" aria-labelledby="title desc"/, 'class="mark" aria-hidden="true"');
  const header = `<header class="site-head">
<div class="wrap nav">
<a class="identity" href="/" aria-label="ARCI home">${mark}<span class="word">ARCI</span></a>
<nav class="nav-links" aria-label="Analysis">
<a href="/">Compare</a><a href="/switch/">Switch</a><a href="/plan/" aria-current="location">Plan</a>
</nav>
<div class="resources"><a href="/#written">Free review</a>
<a href="https://github.com/ajaysurya1221/agent-reliability-ci" target="_blank" rel="noopener noreferrer">GitHub ↗</a></div>
</div>
</header>`;
  const scripts = html => [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]);
  const original = scripts(verified);
  assert.equal(original.length, 2);
  const result = verified.replaceAll(oldRoot, calculator)
    .replace('<meta charset="utf-8">', '<meta charset="utf-8">\n' + policy(original))
    .replace(/<header class="site-head">[\s\S]*?<\/header>/, header)
    .replace("</style>", navStyle + "</style>")
    .replace('<span class="word">arci</span>', '<span class="word">ARCI</span>');
  assert(result.includes(header) && result.includes('rel="canonical" href="' + calculator + '"'));
  assert.deepEqual(scripts(result), original, "Calculator scripts changed in the site build");
  return result;
}

// Inlined in the two static GitHub Pages compatibility pages. Build a fresh
// URL from fixed destinations, never copy an arbitrary query or hash.
function forward(compare, root) {
  const dest = new URL(root);
  let anchor = "";
  try { anchor = decodeURIComponent(location.hash.slice(1)); } catch { /* Ignore malformed escapes. */ }
  if (compare) {
    if (anchor === "switch" || anchor === "switch-example") dest.pathname = "/switch/";
    if (["switch-example", "review", "memo", "written"].includes(anchor)) dest.hash = anchor;
  } else {
    const query = new URLSearchParams(location.search);
    const allowed = {tasks: [50, 96, 200, 500], differ: [5, 10, 20], loss: [0, 3, 5, 10], target: [80, 90, 95]};
    let invalid = false;
    for (const [key, options] of Object.entries(allowed)) {
      if (!query.has(key)) continue;
      let value = query.get(key).trim();
      if (key === "differ" || key === "target") value = value.replace(/%$/, "");
      if (key === "loss") value = value.replace(/\s*pt$/i, "").replace(/^0+\s*%$/, "0");
      value = value.replace(/^0+(?=\d)/, "");
      if (options.some(n => String(n) === value)) dest.searchParams.set(key, value);
      else invalid = true;
    }
    if (query.get("view") === "table") dest.searchParams.set("view", "table");
    if (["calculator", "scenario", "display", "result", "more", "compare", "chart",
      "dataTable", "outcomes", "reproduce", "limits", "uncertainty"].includes(anchor)) dest.hash = anchor;
    if (invalid) {
      document.getElementById("warning").hidden = false;
      document.getElementById("next").href = dest.href;
      return;
    }
  }
  location.replace(dest.href);
}

export function redirectPage(kind) {
  assert(["compare", "calculator"].includes(kind));
  const compare = kind === "compare";
  const label = compare ? "ARCI Compare" : "ARCI planning calculator";
  const url = compare ? siteRoot : calculator;
  const script = `(${forward.toString()})(${compare}, "${url}");`.replaceAll("\r\n", "\n");
  return `<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
${policy([script])}
<meta name="robots" content="noindex">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="canonical" href="${url}">
<title>${label} has moved</title>
<style>body{font:17px/1.6 system-ui;color:#15203a;max-width:34em;margin:12vh auto;padding:0 6%}a{color:#0b57d0}</style>
</head><body>
<h1>${label} has moved</h1>
<p id="warning" hidden>Some settings in this link are outside the available presets. Those fields will use defaults. Check the inputs before using the result.</p>
<noscript><p>JavaScript is off. The link opens the default example.</p></noscript>
<a id="next" href="${url}" rel="noreferrer">Open ${label} →</a>
<script>${script}</script>
</body></html>
`;
}
