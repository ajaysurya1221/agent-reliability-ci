// The five real changes that a visitor decides on the home page: what is said before and after. All numbers are counted from
// the recorded exams (study.mjs). We picked these five, and the page says so.
import assert from "node:assert/strict";
import {study} from "./study.mjs";

const sum = list => list.reduce((a, b) => a + b, 0), size = loss => Math.abs(loss).toFixed(1);
export const lost = loss => Math.abs(loss) < .05 ? "there was no difference" : loss > 0 ? `it made ${size(loss)} more mistakes in 100 tasks` : `it made ${size(loss)} fewer mistakes in 100 tasks`;
const now = s => `${s.models[0]} became ${s.models[1]}.`, then = s => `Changed on ${s.date}. Tested with ${s.models[0]}.`;
const here = " This holds for this agent and this exam only.";

const pick = [
  ["02c624cc-haiku-to-luna", "A cheaper AI model does the job.",
    s => `In 30 other exams, ${lost(s.loss)}. The first exam hid that: just ${s.old[0] - s.next[0]} task fewer.`, s => now(s) + here],
  ["02c624cc-luna", "New rules in the instructions. One is: do not say “done” before it is done.",
    s => `In 30 other exams, it made just ${size(s.loss)} more mistakes in 100 tasks. The ${s.old[0] - s.next[0]} tasks fewer were luck: after ${s.rounds} exams, both had ${sum(s.old)} of ${s.rounds * s.tasks} right.`, then],
  ["9072e8e8-terra-to-luna", "A smaller and cheaper AI model does the job.",
    s => `In 30 other exams, ${lost(s.loss)}. Cheaper can be worse, as in number 1, or better. You have to test it.`, s => now(s) + here],
  ["57728d8c", "Shorter instructions, and a checklist is now optional.",
    s => `It is a little worse: in 30 other exams, ${lost(s.loss)}. We accept 5. Ship does not mean “just as good”. It means “not worse than you allow”.`, then],
  ["38a7a7e8-haiku-to-luna", "A cheaper AI model does the job.",
    s => `In 30 other exams, ${lost(s.loss)}, a little over our limit. ARCI did not find that out. It did not say ship either.`, s => now(s) + here],
].map(([run, before, after, small]) => { const s = study.find(row => row.run === run); return {s, before, after:after(s), small:small(s)}; });

// The sentences above say these things in words.
assert.deepEqual(pick.map(({s}) => [s.old[0], s.next[0], s.tasks, s.right, s.answer, s.rounds]),
  [[19, 18, 26, "stop", "stop", 10], [17, 14, 26, "ship", "ship", 16], [41, 44, 61, "ship", "ship", 2], [49, 46, 72, "ship", "ship", 10], [31, 30, 44, "stop", "open", 20]]);
assert.equal(pick.filter(({s}) => ((s.old[0] - s.next[0]) / s.tasks * 100 > 5 ? "stop" : "ship") !== s.right).length, 3);
assert.equal(sum(pick[1].s.old), sum(pick[1].s.next));
assert.equal(sum(pick.map(({s}) => s.rounds)), 58);

const word = {ship:"ship", stop:"stop", open:"can’t tell"};
const exams = n => n + (n === 1 ? " exam" : " exams");
export const five = `const FIVE = ${JSON.stringify(pick.map(({s, before, after, small}) => [study.indexOf(s), before, after, small]))};`;

// The same five as a list: without JavaScript, on paper, and for everybody who would rather read.
export const list = `<ol>${pick.map(({s, before, after, small}) => `<li><p><b>${before}</b> First exam: ${s.old[0]} of ${s.tasks} right before, ${s.next[0]} after.</p>
<p><b class="${s.right}">${s.right === "ship" ? "Ship" : "Stop"} was right.</b> ${after} ARCI said ${word[s.answer]}, after ${exams(s.rounds)}.</p><p class="fine">${small}</p></li>`).join("")}</ol>`;
