// The parts every page shares: the font, the theme, the header and the footer.
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";

const bytes = path => readFileSync(new URL(path, import.meta.url));
export const read = path => bytes(path).toString("utf8").replaceAll("\r\n", "\n");
export const hash = value => createHash("sha256").update(value).digest("base64");
export const origin = "https://arcievals.com";
export const github = "https://github.com/ajaysurya1221/agent-reliability-ci";
export const maintainer = {"@type":"Person", name:"Ajay Surya Senthilrajan", url:"https://github.com/ajaysurya1221"};

// Embedded, so no page asks another server for a font. Both notices stay with the file.
const face = '@font-face{font-family:"Libre Franklin";src:url(data:font/woff2;base64,' +
  bytes("art/libre-franklin-latin-wght-normal.woff2").toString("base64") +
  ') format("woff2");font-weight:100 900;font-display:swap}\n';
export const theme = "/* Libre Franklin, SIL Open Font License 1.1: /art/LibreFranklin-LICENSE.txt */\n" + face + read("theme.css");

const views = {"/compare/":["Compare","overview"], "/switch/":["Switch","switch"], "/plan/":["Plan","plan"]};
// The three tools share one tab, so links between them carry a view name. Every other link
// leaves the tab: the tool opens it in a new one while private results are in memory.
const link = (href, text, tools, extra = "") => `<a href="${href}"` +
  (!tools ? "" : views[href] ? ` data-view="${views[href][1]}"` : " data-leaves") + extra + `>${text}</a>`;

export function header(path) {
  const tools = Object.hasOwn(views, path);
  const items = [...Object.entries(views).map(([href, [text]]) => [href, text]), ["/research/", "Research"], [github, "GitHub"]];
  const here = path.startsWith("/research/") || path.startsWith("/evidence/") ? "/research/" : path.startsWith("/plan/") ? "/plan/" : path;
  return `<header class="top">
  ${link("/", "ARCI", tools, ' class="brand"')}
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
  ["Tools and research", [
    ["/compare/", "Compare my results"], ["/switch/", "Switch models"], ["/plan/", "Plan a test"],
    ["/plan/calculator/", "Test size calculator"], ["/research/", "Research"],
    ["/research/agent-evaluation-audit/", "Agent evaluation audit"],
    ["/case-studies/evaluation-coverage/", "Case study: 371 to 408"],
    ["/evidence/low-disagreement/", "When two versions rarely differ"]
  ]],
  ["The project", [
    ["/", "Home"], [github, "GitHub"], ["https://pypi.org/project/agent-reliability-ci/", "PyPI"],
    [github + "/blob/main/LICENSE", "Apache-2.0 licence"]
  ]]
];
// The paper names its maintainer without a profile link.
export function footer(path) {
  const tools = Object.hasOwn(views, path);
  const name = path === "/research/agent-evaluation-audit/" ? maintainer.name :
    `<a href="${maintainer.url}" target="_blank" rel="noopener noreferrer">${maintainer.name}</a>`;
  return `<footer class="foot on-ink">
  <div>${link("/", "ARCI", tools, ' class="brand"')}
    <p class="by">Maintained by ${name}<br><!--email_off--><a href="mailto:ajaysuryasenthilrajan@gmail.com">Email</a><!--/email_off--> · <a href="https://www.linkedin.com/in/ajay-surya-senthilrajan/" target="_blank" rel="noopener noreferrer">LinkedIn</a></p></div>
${columns.map(([title, links]) => `  <div${title === "Guides" ? ' id="guides"' : ""}><h2>${title}</h2><ul>
    ${links.map(([href, text]) => "<li>" + link(href, text, tools) + "</li>").join("\n    ")}
  </ul></div>`).join("\n")}
</footer>`;
}
