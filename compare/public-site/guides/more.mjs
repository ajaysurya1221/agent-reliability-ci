// Three guides with their own text in the shell of the older ones. Every number in them comes from our recordings,
// is worked out here, or is checked against the planner by compare/verify-cli.mjs, so the text cannot drift away.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {study, versions} from "../home/study.mjs";
import {pluginRuns} from "../plugin-runs.mjs";
import {read} from "../shell.mjs";

// How often one of two runs of an unchanged agent is lower by at least so many points, if each task passes with chance p.
function lower(tasks, points, p = .8) {
  // With logarithms, because the first chances of a long test are too small for a plain number.
  let log = tasks * Math.log(1 - p), below = [0];
  const chances = [...Array(tasks + 1).keys()].map(k => { const now = Math.exp(log); log += Math.log((tasks - k) / (k + 1) * p / (1 - p)); return now; });
  for (const one of chances) below.push(below.at(-1) + one);
  const gap = Math.ceil(points * tasks / 100 - 1e-9);
  return chances.reduce((sum, one, k) => sum + (k < gap ? 0 : one * below[k - gap + 1]), 0);
}
const percent = share => share < .001 ? "under 0.1%" : (100 * share).toFixed(1) + "%";
// The article about noise in docs/blog has the same numbers for 50 tasks, and a test checks them there.
assert(Math.abs(lower(500, 0) + lower(500, .2) - 1) < 1e-9, "All chances of a long test make 1");
assert.deepEqual([percent(lower(50, 6)), percent(lower(50, 10)), percent(lower(200, 6))], ["26.5%", "13.0%", "7.5%"]);
const pairs = versions.flatMap(({passed}) => [...Array(15).keys()].map(i => passed[2 * i + 1] - passed[2 * i]));
const sizes = versions.map(({tasks}) => tasks), green = .95 ** 20;
assert.deepEqual([pairs.length, Math.min(...sizes), Math.max(...sizes)], [1080, 12, 83]);
const in100 = share => String(Math.round(100 * share));

const switches = study.filter(({models}) => models.length > 1), count = (rows, answer) => rows.filter(row => row.answer === answer).length;
// The guide on switching costs says "more tasks 3 times and fewer 14 times".
assert.deepEqual([switches.filter(({loss}) => loss < 0).length, switches.filter(({loss}) => loss > 0).length], [3, 14]);
const words = {ship:"ship", stop:"stop", open:"can’t tell yet"};
const kinds = Map.groupBy(switches, ({models}) => models.join(" to "));
assert.deepEqual([switches.length, ...Object.keys(words).map(answer => count(switches, answer))], [17, 3, 6, 8]);
function line([name, rows]) {
  const sides = new Set(rows.map(({loss}) => Math.sign(loss)));
  assert.equal(sides.size, 1, "A switch that went both ways needs other words: " + name);
  const losses = rows.map(({loss}) => Math.abs(loss)).sort((a, b) => a - b), ends = [...new Set([losses[0], losses.at(-1)])].map(n => n.toFixed(1));
  const said = Object.keys(words).filter(answer => count(rows, answer)).map(answer => `<span class="nw"><span class="${answer}">${words[answer]}</span> ${count(rows, answer) === 1 ? "once" : count(rows, answer) + " times"}</span>`);
  return `<tr><th scope="row"><b>${name.split(" to ").map(model => `<span class="nw">${model}</span>`).join(" to ")}</b>${rows.length} agent version${rows.length === 1 ? "" : "s"}</th><td>${ends.join(" to ")}&nbsp;points ${sides.has(1) ? "lower" : "higher"}</td><td>${said.join(", ").replace(/>([a-z])/, (_, first) => ">" + first.toUpperCase())}</td></tr>`;
}

// The two recorded edits of one skill. In the first one, two of the six test cases need the deleted instruction.
const skill = new URL("../../../tests/unit/integrations/real/claude_plugin_eval/plugins/", import.meta.url), cases = 6, broken = 2;
const word = ["", "", "two", "", "four", "", "six"];
const lines = version => readFileSync(new URL(`verdict-explainer-${version}/skills/verdict-explainer/SKILL.md`, skill), "utf8").split("\n");
const gone = lines("v1").slice(12, 16), [intro] = lines("v2").filter(line => !lines("v1").includes(line));
assert(gone.length === 4 && gone[0].startsWith("4. INCONCLUSIVE") && lines("v3").length === lines("v1").length - 2);
const added = intro.slice(lines("v1")[5].length + 1);
assert.equal(added, "Keep the whole reply under 15 words.");
const [stop, open] = pluginRuns().map(({old, next, rounds}) => ({old, next, rounds:rounds.length, runs:cases * rounds.length}));
const need = broken * stop.rounds, rest = stop.runs - need; // plugin-runs.mjs checks that these two never passed again
const recipe = readFileSync(new URL("../../../docs/recipes/claude-plugin-eval.md", import.meta.url), "utf8");
const [stopCost, openCost] = [stop, open].map(({old, next, runs}) =>
  recipe.match(new RegExp(`\\| ${old} of ${runs} \\| ${next} of ${runs} \\| US\\$(\\S+) \\|`))[1]);

// One turn through all test cases, in the nine saved results of this skill.
const turns = ["v1", "v2", "v3"].flatMap(version => [1, 2, 3].map(run =>
  JSON.parse(readFileSync(new URL(`../${version}-r${run}.json`, skill), "utf8")).durationSeconds));
const seconds = turns.reduce((sum, one) => sum + one) / turns.length;
assert.deepEqual([turns.length, Math.round(seconds), Math.round(seconds * 41 / 60)], [9, 37, 25]);
const question = readFileSync(new URL("verdict-explainer-v1/evals/inconclusive-cap/prompt.md", skill), "utf8").split("---")[2].trim().split("\n")[0];
assert.equal(question, "I got this from arci check-change. Is this a pass?");

// Display only: compare/verify-cli.mjs checks these chances with the planner of ARCI. The last one is for a skill that
// passes 80% of its runs.
export const skillPlan = [[6, 20, "65%"], [6, 40, "98%"], [10, 20, "94%"], [20, 10, "93%"], [20, 10, "40%", ".80"]];

export const more = {
  "/guides/flaky-llm-evals/":{
    title:"Flaky LLM evals: a real drop or just luck? | ARCI",
    description:"An unchanged agent looked worse in 35 of 100 repeat runs. See how big a drop luck alone can make, and how to tell a real one from flaky evals in CI.",
    fill:{worse:in100(pairs.filter(d => d < 0).length / pairs.length), better:in100(pairs.filter(d => d > 0).length / pairs.length), green:in100(green), thrice:in100(1 - (1 - green) ** 3),
      table:[20, 50, 100, 200, 500].map(n => `<tr><th scope="row">${n}</th><td>${percent(lower(n, 5))}</td><td>${percent(lower(n, 10))}</td></tr>`).join("\n")}
  },
  "/guides/test-a-new-llm/":{
    title:"Test a new LLM in your AI agent before you switch | ARCI",
    description:"Run your own tests with the old and the new model before you switch. The steps, the commands, and what we saw in 17 model switches of one agent.",
    fill:{all:String(switches.length), ship:String(count(switches, "ship")), stop:String(count(switches, "stop")), open:String(count(switches, "open")), table:[...kinds].map(line).join("\n")}
  },
  "/guides/test-claude-code-skill/":{
    title:"Test a Claude Code skill: did your edit make it worse? | ARCI",
    description:"You edited a Claude Code skill or plugin. Run the old and the new version on the same test cases and see if it got worse, with two real tests as examples.",
    fill:{cases:word[cases], broken:word[broken], Broken:word[broken].replace("t", "T"), others:word[cases - broken], deleted:gone.slice(0, 2).join(" ").replace(/ +/g, " "), added, stopCost, openCost, question,
      seconds:String(10 * Math.round(seconds / 10)), minutes:String(Math.round(seconds * 41 / 60)), at95:skillPlan[3][2], at80:skillPlan[4][2],
      stopRounds:String(stop.rounds), need:String(need), needOld:String(need), needNew:"0", rest:String(rest), restOld:String(stop.old - need), restNew:String(stop.next),
      openRounds:String(open.rounds), open:String(open.runs), openOld:String(open.old), openNew:String(open.next),
      table:skillPlan.slice(0, 4).map(([tasks, rounds, chance]) => `<tr><th scope="row">${tasks}</th><td>${rounds}</td><td>${tasks * (2 * rounds + 1)}</td><td>${chance}</td></tr>`).join("\n")}
  }
};
assert(more["/guides/flaky-llm-evals/"].description.includes(`in ${more["/guides/flaky-llm-evals/"].fill.worse} of 100`));

// The head and the frame of the older guide, with another preview and another article.
export function moreGuide(template, origin, route) {
  const {title, description, fill} = more[route], url = origin + route;
  const head = `<title>${title}</title>
<meta name="description" content="${description}">
<link rel="canonical" href="${url}">
<meta property="og:url" content="${url}">
<meta property="og:title" content="${title}">
<meta property="og:description" content="${description}">
<meta property="og:image" content="${origin}/social-card.png">
`;
  const markers = ["<title>", '<meta property="og:image:width"', "<h1>", "</article>"].map(marker => template.indexOf(marker));
  const [start, metadata, body, end] = markers;
  assert(start > 0 && start < metadata && metadata < body && body < end, "Guide shell changed");
  const text = read(route.slice(1, -1) + ".html").replace(/\{\{(\w+)\}\}/g, (_, key) => fill[key] ?? assert.fail("No such slot: " + key));
  return template.slice(0, start) + head + template.slice(metadata, body) + text.replace(/<\/article>\s*$/, "") + template.slice(end);
}
