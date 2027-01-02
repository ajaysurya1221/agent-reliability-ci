// The live test on the home page, below the study. The plan fixed the headline before anybody opened a result.
import assert from "node:assert/strict";
import {read} from "../shell.mjs";
import {field} from "./field.mjs";
import {broken, counted, halfDone, kept, many, people, route, where, wrongWords} from "./page.mjs";
import {MODELS, PROJECTS, record} from "./record.mjs";

// How many promises were kept, for every result.
export const promised = result => kept(result) === 5 ? "All five were kept." : `${["None", "One", "Two", "Three", "Four"][kept(result)]} of the five ${kept(result) < 2 ? "was" : "were"} kept. Broken: ${broken(result)}.${where(result)}`;
export const wrongCount = n => many(n, "wrong answer", "wrong answers", "no wrong answer").replace(/^1 /, "one ");
// Also how often ARCI could not tell in the extra tests, for a sentence that goes on.
export const untold = extra => { const n = extra.filter(answer => answer.verdict === "INCONCLUSIVE").length; return n ? `, and ${n === 1 ? "once" : n + " times"} it could not tell` : ""; };
export const extraWrong = ({first, every, extra, left}) => every.wrong > first.wrong ? `${left ? "So far, we" : "We"} also ran ${many(extra.length, "extra test", "extra tests")}. They do not count for the result, and our plan said so before the first test. In them, ARCI gave ${wrongCount(every.wrong - first.wrong)}${untold(extra)}.` : "";

export function liveSection(result) {
  const {first, planned, half} = result, comparisons = new Set(planned.map(({project, model, kind}) => [project, model, kind].join(" "))).size, more = extraWrong(result);
  return `<section class="live" id="live" aria-labelledby="live-title">
  <div class="live-top"><h2 id="live-title">${first.clear} tests. <span>${wrongWords(first.wrong)}</span></h2><p class="live-count">${counted(first)}${more ? ` <b>${more}</b>` : ""}${half ? ` <b>${halfDone}</b>` : ""}</p><p class="lead">We let ARCI judge three AI projects that other people built: ${comparisons} comparisons, each 3 or 4 times, with ${people(result)}. We also gave each version 4 or 8 more exams, to find out what was right. Here, our limit is 10 more mistakes in 100 tasks, not 5 as above. ARCI uses 10 if you set no limit of your own.</p></div>
  ${field(planned, true)}
  <div class="live-after"><p>Most of these tests were not hard, and ${first.all} are too few to prove that ARCI is wrong at most 1&nbsp;time&nbsp;in&nbsp;40. The plan and our five promises were public before the first test. ${promised(result)} The makers of the three projects took no part. This was ARCI’s newest rule, Random Case Draw, which you switch on with one option. The 39 decisions above come from its default rule.</p><p><a class="btn" href="${route}">See the whole test</a></p></div>
</section>`;
}

// A click on a dot opens that test on the page about the live test. The list has one line for each comparison: its name, and
// one letter for the answer and one for how it was judged, for each of its tests in the order of their numbers.
const groups = planned => {
  const lines = [];
  for (const {project, model, kind, no, verdict, state} of planned) {
    const name = [project, model, kind].join("-");
    if (lines.at(-1)?.[0] !== name) lines.push([name, ""]);
    assert.equal(no, lines.at(-1)[1].length / 2 + 1, name + " " + no);
    lines.at(-1)[1] += verdict[0] + state[0];
  }
  return lines;
};
export const liveScript = result => `// The dots of the live test.
{
  const LIVE = ${JSON.stringify(groups(result.planned))}.flatMap(([name, all]) => all.match(/../g).map(([said, state], i) => [name + "-" + (i + 1), said, state])),
    NAMES = ${JSON.stringify({...PROJECTS, ...Object.fromEntries(result.models.map(model => [model, MODELS[model]]))})},
    SAID = {P: "ARCI said ship", B: "ARCI said stop", I: "ARCI could not tell", E: "It broke off with an error"},
    RIGHT = {r: ". Right", w: ". Wrong", c: ". Too close to judge"};
  answering({
    tip: (i) => {
      const [id, said, state] = LIVE[i],
        [project, model] = Object.keys(NAMES).filter((name) => id.includes(name));
      return NAMES[project] + " with " + NAMES[model] + ": " + SAID[said] + (RIGHT[state] || "") + ". Click to watch it.";
    },
    reach: 24, // further away, a finger just touches the page
    take: (i) => (location.href = "${route}#test-" + LIVE[i][0]),
  });
}
`;
export const liveStyles = () => read("live-test/field.css") + read("live-test/home.css");

// For home/home.mjs. Without a result, all of it changes nothing.
export const live = result => result ? {css:liveStyles(), script:read("live-test/dots.js") + liveScript(result)} : {css:"", script:""};
export function withLive(html, result = record) {
  if (!result) return html;
  const put = (from, to) => { assert.equal(html.split(from).length, 2, "Once on the home page: " + from); html = html.replace(from, () => to); };
  const {first, every, extra, left} = result, more = every.wrong - first.wrong;
  put("In our study, no answer that we could check was wrong.", `In our study of one agent, no answer that we could check was wrong. In the <a href="#live">live test</a> of our newest rule on three other projects, ARCI gave ${wrongCount(first.wrong)} in the ${first.clear} planned tests${more ? `, and ${wrongCount(more)} in the ${extra.length} extra ones${left ? " so far" : ""}` : ""}.${result.half ? " Only half of that test was done." : ""}`);
  const study = html.match(/<section\b[^>]*\bid="proof"[^>]*>[\s\S]*?<\/section>/g);
  assert.equal(study?.length, 1, "One section #proof on the home page");
  put(study[0], study[0] + "\n\n" + liveSection(result));
  return html;
}
