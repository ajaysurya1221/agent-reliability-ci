// Two guides with their own text in the shell of the older ones. Every number in them comes from our recordings or is
// worked out here, so the text cannot drift away from the results.
import assert from "node:assert/strict";
import {study, versions} from "../home/study.mjs";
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
