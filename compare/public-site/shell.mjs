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
  function note(e) { last = e.target.closest('button'); }
  addEventListener('click', note, true);
  return function () {
    removeEventListener('click', note, true);
    if (last && last.isConnected) last.click();
  };
})();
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

const views = {"/compare/":["Compare","overview"], "/switch/":["Switch","switch"], "/plan/":["Plan","plan"]};
// The three tools share one tab, so links between them carry a view name. Every other link
// leaves the tab: the tool opens it in a new one while private results are in memory.
const link = (href, text, tools, extra = "") => `<a href="${href}"` +
  (!tools ? "" : views[href] ? ` data-view="${views[href][1]}"` : " data-leaves") + extra + `>${text}</a>`;

export function header(path) {
  const tools = Object.hasOwn(views, path);
  const items = [[path === "/" ? "#setup" : "/#setup", "Set up a test"], ...Object.entries(views).map(([href, [text]]) => [href, text]), ["/research/", "Research"], [github, "GitHub"]];
  const here = /^\/(research|evidence|case-studies)\//.test(path) ? "/research/" : path.startsWith("/plan/") ? "/plan/" : path;
  return `<header class="top inner">
  ${link("/", logo, tools, ' class="brand"')}
  <nav aria-label="Main"><ul>
    ${items.map(([href, text]) => "<li>" + link(href, text, tools,
      href === here ? ` aria-current="${href === path ? "page" : "location"}"` : "") + "</li>").join("\n    ")}
  </ul></nav>
</header>`;
}

const columns = [
  ["Guides", [
    ["/guides/ai-agent-regression-testing/", "Test an AI agent after a change"],
    ["/guides/compare-llm-evals/", "Compare two sets of test results"],
    ["/guides/compare-deepeval-results/", "Compare DeepEval results"],
    ["/guides/llm-switching-costs/", "What switching models costs"]
  ]],
  ["Tools", [
    ["/#setup", "Set up a test"], ["/compare/", "Compare my results"], ["/switch/", "Switch models"], ["/plan/", "Plan a test"],
    ["/plan/calculator/", "How many eval runs?"]
  ]],
  ["Research", [
    ["/research/", "All research"],
    ["/research/#real-changes", "Is ARCI’s answer right?"],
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
    <p class="by">ARCI (Agent Reliability CI) is a free, open source tool. It tests whether a change made your AI agent worse.</p>
    <p class="by">Maintained by <a href="${maintainer.url}" target="_blank" rel="noopener noreferrer">${maintainer.name}</a><br><!--email_off--><a href="mailto:ajaysuryasenthilrajan@gmail.com">Email</a><!--/email_off--> and <a href="https://www.linkedin.com/in/ajay-surya-senthilrajan/" target="_blank" rel="noopener noreferrer">LinkedIn</a><br><a href="${coffee}" target="_blank" rel="noopener noreferrer">Buy me a coffee</a></p></div>
${columns.map(([title, links]) => `  <div${title === "Guides" ? ' id="guides"' : ""}><h2>${title}</h2><ul>
    ${links.map(([href, text]) => "<li>" + link(href, text, tools) + "</li>").join("\n    ")}
  </ul></div>`).join("\n")}
  <a class="up" href="#top">Back to top</a>
</footer>`;
}
