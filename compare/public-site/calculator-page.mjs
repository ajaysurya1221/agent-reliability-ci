// The test size calculator. The pinned page still gives the head, the grid of simulated results and the arithmetic
// on it. The words, the layout and the page code are the site's own: calculator.html, calculator-words.js,
// calculator.js and calculator.css.
import assert from "node:assert/strict";
import {createContext, runInContext} from "node:vm";
import {footer, hash, header, read, theme} from "./shell.mjs";
import {change} from "./tool.mjs";
import {version} from "../build.mjs";

export const route = "/plan/calculator/";
const title = "How many eval runs do I need? | ARCI";
const description = "How many eval runs does your AI agent need? Estimate the sample size that catches a drop in pass rate, and how often an unchanged version ships.";
// A control that would do nothing is hidden, and the five maximums also stand in a table.
const plain = (start = "") => [...["[data-copy]", "[data-apply]", ".modes", ".cost", "#restorePlan", "#echo"].map(part => `${start}${part} { display: none !important; }`), `${start}#dataTable[hidden] { display: block !important; }`].join(" ");
const SEAM = "// Everything below is page code.";

// The arithmetic of the pinned page and the words of this one, without a browser
export function planner(source) {
  const programs = [...source.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(match => match[1]);
  assert.equal(programs.length, 2);
  const math = programs[1].split(SEAM);
  assert.equal(math.length, 2);
  const context = createContext({document:{getElementById:() => null}});
  runInContext(math[0] + read("calculator-words.js"), context);
  return {math:math[0], old:programs[1], run:code => runInContext(code, context)};
}

const field = (allowed, defaults, key, label, before = "", after = "") => `<div class="ask" role="radiogroup" aria-labelledby="${key}Label"${before || after ? ` aria-describedby="${key}Hint"` : ""}>
     <p class="label" id="${key}Label">${label}</p>${before}
     <div class="pick">${allowed[key].map(value => `<label><input type="radio" name="${key}" value="${value}"${value === defaults[key] ? " checked" : ""}><span>${value}</span></label>`).join("")}</div>${after}
    </div>`;

export function calculatorPage(source) {
  const {math, old, run} = planner(source), {allowed, defaults} = run("({allowed, defaults})");
  // The words speak of two cases only: a maximum is recommended, or none reaches the share. So a third case,
  // in which a maximum reaches it and none may be recommended, must not come up. And three answers make up every test.
  assert(run(`allowed.tasks.every(tasks => allowed.differ.every(differ => allowed.loss.every(loss => allowed.target.every(target => {
    const {rows, strict, met} = recommend({tasks, differ, loss, target});
    return rows.every(row => row.pass + row.block + row.inc === GAMES) && (met || !strict || rows.every(row => row.score < target * GAMES / 100));
  }))))`), "The calculator needs words for a new case");
  const example = run("parts(defaults, null)");
  assert.equal(example.printed, "");
  // The short answer for the people and the machines that read and do not choose: one plan for each size of a test.
  const plan = (tasks, loss) => run(`(({met, pick}) => met && pick.cap)(recommend({tasks:${tasks}, differ:10, loss:${loss}, target:80}))`);
  assert.deepEqual([plan(96, 10), plan(96, 5), plan(50, 5)], [10, 30, false], "The short answer on the calculator page has changed");
  const sizes = allowed.tasks.map(tasks => `<tr><th scope="row">${tasks}</th>${[5, 10].map(loss => `<td>${plan(tasks, loss) ? plan(tasks, loss) + " rounds" : "30 rounds are too few"}</td>`).join("")}</tr>`).join("\n");
  const short = `With 96 tasks, and 10 in 100 that luck can change, plan for up to ${plan(96, 10)} rounds to catch a drop of 10 points, or ${plan(96, 5)} to catch 5.`;
  const cost = `The plan for 96 tasks and 5 points is at most ${(96 * (2 * plan(96, 5) + 1)).toLocaleString("en-US")} task runs: 96 × (2 × ${plan(96, 5)} + 1).`;
  let main = read("calculator.html");
  for (const [key, html] of Object.entries({
    FIELDS:[
      field(allowed, defaults, "tasks", "Tasks in your test", "", `\n     <p id="tasksHint">Another size? Take the nearest as a rough idea, or use <a href="#reproduce">the command</a>.</p>`),
      field(allowed, defaults, "differ", "Same-version disagreement, in %", "", `\n     <p id="differHint">How many tasks change their result when the same version runs twice. Not measured yet? Take 10. <a href="#disagreement">Measure yours</a></p>`),
      field(allowed, defaults, "loss", "Drop to catch, in points", "", `\n     <p id="lossHint" data-render>${example.lossHint}</p>`),
      field(allowed, defaults, "target", `<span id="targetGoal" data-render>${example.targetGoal}</span>`)
    ].join("\n    "),
    SHORT:short, SIZES:sizes, COST:cost, ANSWER:example.display, CHART:example.chart, TABLE:example.dataTable, COMMAND:example.cmd,
    SUMS:example.sums, DOUBT:example.doubt, BRIEF:example.echoText, VERSION:version
  })) main = change(main, `{{${key}}}`, html);
  assert(!main.includes("{{"));

  const page = math + read("calculator-words.js") + read("calculator.js");
  let head = source.slice(0, source.indexOf("<style>"));
  head = change(head, "sha256-" + hash(old), "sha256-" + hash(page));
  head = head.replace(/<title>.*?<\/title>/, `<title>How many eval runs do I need? AI agent calculator | ARCI</title>`)
    .replace(/(<meta (?:name="description"|property="og:description"|name="twitter:description") content=")[^"]*/g, (_, start) => start + description)
    .replace(/(<meta (?:property="og:title"|name="twitter:title") content=")[^"]*/g, (_, start) => start + title)
    .replace(/<meta name="color-scheme"[^>]*>\n<meta name="theme-color"[^>]*>\n<meta name="theme-color"[^>]*>/, '<meta name="theme-color" content="#ffffff">')
    .replace(/<link rel="icon"[^>]*>/, '<link rel="icon" href="/favicon.png">');
  return `${head}<style>
${theme}${read("prose.css")}${read("quick-plan.css")}${read("calculator.css")}${plain(".boot-failed ")}</style>
<noscript><style>${plain()}</style></noscript>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
${header(route)}
${main}
${footer(route)}
<script>${page}</script>
</body>
</html>
`;
}
