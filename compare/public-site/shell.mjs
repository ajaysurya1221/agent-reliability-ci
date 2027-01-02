// The parts every page shares: the font, the theme, the header and the footer.
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";

const bytes = path => readFileSync(new URL(path, import.meta.url));
// The style sheets give text sizes, and the widths where a layout changes, in px for the usual text size of 16 px. The pages
// carry them in rem and em, so both follow a reader who chose larger text in the browser.
const inUnits = (css, unit) => css.replace(/(\d*\.?\d+)px/g, (_, px) => +(px / 16).toFixed(5) + unit);
const flexible = css => css.replace(/((?:font|font-size|--h1|--h2|--mid|--h3|--lead)\s*:)([^;}]+)/g, (_, name, size) => name + inUnits(size, "rem"))
  .replace(/@media[^{]+/g, query => inUnits(query, "em"));
const text = path => bytes(path).toString("utf8").replaceAll("\r\n", "\n");
export const read = path => path.endsWith(".css") ? flexible(text(path)) : text(path);
export const hash = value => createHash("sha256").update(value).digest("base64");
// On a slow line, a button can be on the screen before the script of its page is there. This small script in the head
// remembers the last button that was clicked. The page's own script ends with arciReady(), which repeats that click.
export const early = `
var arciReady = (function () {
  var last;
  function note(e) { last = e.target.closest('button:not([popovertarget])'); }
  addEventListener('click', note, true);
  return function () {
    removeEventListener('click', note, true);
    if (last && last.isConnected) last.click();
  };
})();
addEventListener('click', function (e) {
  var menu = document.getElementById('menu');
  if (e.target.closest('#menu a') && menu.hidePopover) menu.hidePopover();
});
`;
export const origin = "https://arcievals.com";
export const github = "https://github.com/ajaysurya1221/agent-reliability-ci";
export const maintainer = {"@type":"Person", name:"Ajay Surya Senthilrajan", url:"https://github.com/ajaysurya1221"};

// Embedded, so no page asks another server for a font. Both notices stay with the files.
const face = (family, file, weight) => `@font-face{font-family:"${family}";src:url(data:font/woff2;base64,` +
  bytes("art/" + file).toString("base64") + `) format("woff2");font-weight:${weight};font-display:block}\n`;
// A browser unpacks even an embedded font a moment late. Until then it plans the page with Arial, brought to the same
// width here, so that no line breaks anew when the font is there.
const near = (names, weight, width) => `@font-face{font-family:"Arial as Red Hat";src:${names.map(name => `local("${name}")`).join(",")};font-weight:${weight};size-adjust:${width}%}\n`;
export const theme = "/* Red Hat Display and Red Hat Mono, SIL Open Font License 1.1: /art/RedHatFont-LICENSE.txt */\n" +
  face("Red Hat Display", "red-hat-display-latin-wght-normal.woff2", "300 900") +
  face("Red Hat Mono", "red-hat-mono-latin-wght-normal.woff2", "300 700") +
  near(["Arial", "Liberation Sans"], "300 549", 99) + near(["Arial Bold", "Arial-BoldMT", "Liberation Sans Bold"], "550 900", 94) + read("theme.css");

// The mark: evidence leaves the starting point and crosses the line to an answer.
export const logo = '<svg class="logo" viewBox="0 0 34 28" aria-hidden="true"><path d="M4 14 31 5M4 14l27 9"/><path d="M4 14c10 0 14-1 21-11"/>' +
  '<circle cx="4" cy="14" r="2.6"/><circle cx="25.4" cy="3.6" r="3.6"/></svg>ARCI';

const views = {"/compare/":["Compare results","overview"], "/switch/":["Switch","switch"], "/plan/":["Plan","plan"]};
// The three tools share one tab, so links between them carry a view name. Every other link
// leaves the tab: the tool opens it in a new one while private results are in memory.
const link = (href, text, tools, extra = "") => `<a href="${href}"` +
  (!tools ? "" : views[href] ? ` data-view="${views[href][1]}"` : " data-leaves") + extra + `>${text}</a>`;

// On a phone the links wait behind a button. The list is a popover, which needs no script, and a browser that does not
// know popovers shows the links below the logo. The small script above closes it after a tap, for links within the page.
export function header(path) {
  const tools = Object.hasOwn(views, path);
  // On the tools the other two take the place of GitHub, which is in the footer too.
  const items = [[path === "/" ? "#how" : "/#how", "How it works"], ["/research/", "Evidence"],
    ...(tools || path.startsWith("/plan/") ? Object.entries(views).map(([href, [text]]) => [href, text]) : [["/compare/", "Compare results"], [github, "GitHub"]])];
  const here = /^\/(research|evidence|case-studies|trust)\//.test(path) ? "/research/" : path.startsWith("/plan/") ? "/plan/" : path;
  const current = href => href === here ? ` aria-current="${href === path ? "page" : "location"}"` : "";
  return `<header class="top inner" id="top">
  ${link("/", logo, tools, ' class="brand"')}
  <nav aria-label="Main">
    <ul id="menu" popover>
    ${items.map(([href, text]) => "<li>" + link(href, text, tools, current(href)) + "</li>").join("\n    ")}
    </ul>
    ${link("/setup/", "Set up a test", tools, ' class="pill"' + current("/setup/"))}
    <button type="button" class="more" popovertarget="menu">Menu</button>
  </nav>
</header>`;
}

const columns = [
  ["Guides", [
    ["/guides/ai-agent-regression-testing/", "Test an AI agent after a change"],
    ["/guides/test-a-new-llm/", "Test a new model first"],
    ["/guides/test-claude-code-skill/", "Test a Claude Code skill"],
    ["/guides/flaky-llm-evals/", "Flaky evals: a drop or luck?"],
    ["/guides/compare-llm-evals/", "Compare two sets of test results"],
    ["/guides/compare-deepeval-results/", "Compare DeepEval results"],
    ["/guides/llm-switching-costs/", "What switching models costs"]
  ]],
  ["Tools", [
    ["/setup/", "Set up a test"], ["/compare/", "Compare my results"], ["/switch/", "Cost of a cheaper model"], ["/plan/", "Plan a test"],
    ["/plan/calculator/", "How many eval runs?"]
  ]],
  ["Research", [
    ["/research/", "All research"],
    ["/trust/", "How far can you trust ARCI?"],
    ["/research/live-test/", "ARCI in a live test"],
    ["/research/real-test/", "What broke with a smaller model"],
    ["/research/random-launch-order/", "When a bad minute hits one version"],
    ["/research/random-case-draw/", "Fewer runs: one task at a time"],
    ["/research/missing-grades/", "When missing grades undo a win"],
    ["/research/agent-evaluation-audit/", "Terminal-Bench 2.0 study"],
    ["/case-studies/evaluation-coverage/", "OpenHands on SWE-bench"]
  ]],
  ["The project", [
    ["/", "Home"], [github, "GitHub"], ["https://pypi.org/project/agent-reliability-ci/", "PyPI"], ["/security/", "Security and privacy"],
    [github + "/blob/main/LICENSE", "Apache-2.0 licence"]
  ]]
];
const coffee = "https://buymeacoffee.com/ajaysuryasenthilrajan";
export function footer(path) {
  const tools = Object.hasOwn(views, path);
  return `<footer class="foot">
  <div>${link("/", logo, tools, ' class="brand"')}
    <p class="by">ARCI (Agent Reliability CI) is a free, open source tool for AI agent regression testing. It tests whether a change to the prompt, the model or the code made your AI agent worse.</p>
    <p class="by">Maintained by <a href="${maintainer.url}" target="_blank" rel="noopener noreferrer">${maintainer.name}</a><br><!--email_off--><a href="mailto:ajaysuryasenthilrajan@gmail.com">Email</a><!--/email_off--> and <a href="https://www.linkedin.com/in/ajay-surya-senthilrajan/" target="_blank" rel="noopener noreferrer">LinkedIn</a><br><a href="${coffee}" target="_blank" rel="noopener noreferrer">Buy me a coffee</a></p></div>
${columns.map(([title, links]) => `  <div${title === "Guides" ? ' id="guides"' : ""}><h2>${title}</h2><ul>
    ${links.map(([href, text]) => "<li>" + link(href, text, tools, href === path ? ' aria-current="page"' : "") + "</li>").join("\n    ")}
  </ul></div>`).join("\n")}
  <a class="up" href="#top">Back to top</a>
</footer>`;
}

// A page with its own text, style and script, inside the shared frame.
export function page({route, title, description, main, css, script = "", type = "website"}) {
  const first = "\ndocument.documentElement.className = 'js';\n" + early.trimStart();
  // The script goes out without the lines that hold just a note, and without indents.
  const own = script && "\n" + script.replace(/^\s*\/\/.*\n/gm, "").replace(/\n\s+/g, "\n");
  const scripts = script ? [first, own] : [];
  const policy = `default-src 'none'; ${script ? `script-src ${scripts.map(one => `'sha256-${hash(one)}'`).join(" ")}; ` : ""}style-src 'unsafe-inline'; img-src 'self' data:; font-src data:; base-uri 'none'; form-action 'none'; connect-src 'none'; object-src 'none'`;
  const light = css.replace(/\/\*[\s\S]*?\*\//g, "").replace(/\n\s+/g, "\n");
  return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="${policy}">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>${title}</title>
<meta name="description" content="${description}">
<link rel="canonical" href="${origin + route}">
<link rel="icon" href="/favicon.png">
<meta property="og:url" content="${origin + route}">
<meta property="og:title" content="${title}">
<meta property="og:description" content="${description}">
<meta property="og:type" content="${type}">
<meta property="og:site_name" content="ARCI">
<meta property="og:image" content="${origin}/social-card.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
${script ? `<script>${first}</script>\n` : ""}<style>
${theme}${light}</style>
</head>
<body>
<a class="skip" href="#main">Skip to the page</a>
${header(route)}
<main id="main">
${main.replace(/\n +(?=<)/g, "\n").trim()}
</main>
${footer(route)}
${script ? `<script>${own}</script>\n` : ""}</body>
</html>
`;
}
