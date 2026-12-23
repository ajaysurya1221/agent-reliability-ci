// Static, reproducible illustrations of the printed reports. No inference on the client.
import assert from "node:assert/strict";
import {pluginRuns} from "./plugin-runs.mjs";

const format = n => n.toLocaleString("en-US");
const paper = "/research/agent-evaluation-audit/";
const src = "https://github.com/ajaysurya1221/agent-reliability-ci/blob/v3.11.0/docs/results/plugin-eval-2026-11-30/";

function graph(run, side) {
  const {rounds, id} = run;
  const block = side === "block";
  const end = rounds.at(-1);
  const max = block ? 64 : 50;
  const start = 12;
  const x = r => start + (r.round - 1) * 477 / (end.round - 1);
  const y = n => 150 - n * 130 / max;
  const point = r => x(r).toFixed(2) + "," + y(r[side]).toFixed(2);
  const mark = r => `<circle cx="${x(r)}" cy="${y(r[side])}" r="4"/>`;
  const label = r => `<text x="${x(r)}" y="${y(r[side]) + (block ? (r === end ? -12 : 31) : 48)}" text-anchor="middle">${r[side].toFixed(2)}</text>`;
  const desc = block ? "BLOCK evidence rose from 35.98 at round 10 to 57.37 at round 11, crossing 40." :
    "PASS evidence reached 33.55 in round 20. Neither side crossed 40.";
  return `<figure class="journal-plot">
    <svg viewBox="0 0 528 185" role="img" aria-label="${desc}">
      <path d="M12 8V150H510" fill="none" stroke="currentColor"/>
      <path d="M12 ${y(40)}H510" stroke="currentColor" stroke-dasharray="1 5" stroke-linecap="round" stroke-width="2"/>
      <text x="17" y="${y(40)-9}" font-style="italic">40 to ${side}</text>
      <g stroke="#bb3a10" stroke-width="2.5" fill="var(--paper)">
        <polyline fill="none" points="${rounds.map(point).join(" ")}"/>
        ${rounds.map(mark).join("")}
      </g>
      ${block ? label(rounds.at(-2)) : ""}${label(end)}
      <text x="10" y="177">Round 1</text><text x="511" y="177" text-anchor="end">Round ${end.round}</text>
    </svg>
    <figcaption>${side.toUpperCase()} evidence · 6 tasks · 10-point tolerance</figcaption>
    <details><summary>How to read the evidence</summary>
      <p>The team set a limit of 10 percentage points for the average loss in pass rate across six tasks. ARCI tracked two scores, one for each side of that limit. A score of 40 was enough to stop. These scores measure evidence, not percentages.</p>
      <p>One maintainer ran this example once using Claude Code with Haiku as both agent and judge. The original report used the ARCI 3.0.0 release candidate.</p>
      <a href="/research/?run=${id}&amp;round=${end.round}">Inspect every round</a> · <a href="${src}${id}-report.txt">Printed report</a>
    </details>
  </figure>`;
}

export function displayFaces(bytes) {
  return ["normal","italic"].map(style =>
    "@font-face{font-family:Newsreader;src:url(data:font/woff2;base64," +
    bytes("art/newsreader-latin-wght-" + style + ".woff2").toString("base64") +
    ') format("woff2");font-weight:' + (style === 'normal' ? '200 800' : '460') + ';font-style:' + style + ';font-display:swap}'
  ).join("");
}

export function opening(press) {
  const [removed, limited] = pluginRuns();
  assert.equal(removed.rounds[9].block.toFixed(2), "35.98");
  assert.equal(removed.rounds[9].verdict, "INCONCLUSIVE");
  const rounds = removed.rounds.slice(0,-1).map(r => `<li>${r.round}</li>`).join("");
  return `<section class="journal-home" id="journal-opening" aria-labelledby="journal-title" data-scene="ready">
    <div class="journal-frame">
      <div class="journal-lead">
        <div class="journal-copy">
          <h2 id="journal-title">One instruction<br>changed. <em>Would you ship it?</em></h2>
          <p>ARCI tests AI agents for regressions in CI. Compare saved results by task or run both versions again to tell a bad change from a bad run.</p>
        </div>
        ${press}
      </div>
      <div class="journal-console">
        <div class="journal-prompt">
          <div class="journal-label">Recorded test <span>·</span> 6 tasks per round</div>
          <p>BLOCK at round 11. What crossed the limit?</p>
          <ol class="journal-track" aria-label="Completed rounds">${rounds}<li aria-label="Next round">?</li></ol>
          <div class="journal-actions" hidden>
            <button id="journal-next" class="journal-button" aria-controls="journal-result">Replay round 11 <span aria-hidden="true">→</span></button>
            <button id="journal-import" data-action="import" class="journal-text">Compare my results</button>
          </div>
        </div>
        <noscript><p>At round 11, ARCI blocked the change. A separate test of a word limit ended without a decision. <a href="/research/">Read both reports</a>.</p></noscript>
      </div>
      <section id="journal-result" tabindex="-1" aria-label="Recorded outcome" hidden>
        <div class="journal-outcome">
          <div class="journal-answer">
            <h2>Why round 11?</h2>
            <p>BLOCK evidence rose from 35.98 to 57.37. The threshold was 40.</p>
            <button id="journal-alternate" class="journal-button">Try the word limit <span aria-hidden="true">→</span></button>
          </div>
          ${graph(removed,"block")}
        </div>
        <div class="journal-outcome" hidden>
          <div class="journal-answer">
            <h2>Why stop at 20?</h2>
            <p>The test ended INCONCLUSIVE. PASS evidence reached 33.55. Neither score crossed 40.</p>
            <a class="journal-button" href="/guides/ai-agent-regression-testing/">Try a check in CI →</a>
          </div>
          ${graph(limited,"pass")}
        </div>
        <div class="journal-links">
          <button class="journal-text" id="journal-restart">Replay</button>
          <button class="journal-text" data-action="import">Compare my results</button>
          <a href="/research/">Both experiments</a>
        </div>
      </section>
      <template id="journal-block"><h2 id="journal-title">Hold this<br>change.</h2>
        <p>ARCI returned <strong>BLOCK</strong>. The original passed ${removed.old} of 66 tests. The edit passed ${removed.next}. On two tasks, the edited agent failed every time.</p>
        <details><summary>See the removed instruction</summary><p>The agent explains test results. We removed the instruction to explain an inconclusive result and help plan more rounds.</p><a href="/research/#edits">Read the original edits</a></details>
      </template>
      <template id="journal-limit"><h2 id="journal-title">Still too<br>close to call.</h2>
        <p>A different edit limited replies to fewer than 15 words. The original passed ${limited.old} of 120 tests. The edit passed ${limited.next}. ARCI returned <strong>INCONCLUSIVE</strong>.</p>
      </template>
    </div>
  </section>`;
}

export function compareBand(comparison) {
  const marks = comparison.tasks.map(t => Math.sign(t.newPass-t.oldPass));
  const counts = [-1,1,0].map(v => marks.filter(x=>x===v).length);
  assert.deepEqual(counts,[11,9,69]);
  return `<section id="journal-compare" class="journal-home journal-band">
    <div class="journal-frame">
      <div>
        <h2>Can a tie hide a broken workflow?</h2>
        <p>In this separate synthetic example, a support agent improves on gift cards and stops restoring accounts. Both versions pass 388 of 445 checks.</p>
        <button id="journal-breakdown" class="journal-text" hidden>Explore the synthetic grades ↓</button>
      </div>
      <div class="journal-dots" aria-hidden="true">${marks.map(v=>`<i data-sign="${v}"></i>`).join("")}</div>
    </div>
  </section>`;
}

export function proof({source, submissions, pairs, structure}) {
  const errors = structure.errors_by_round;
  assert.deepEqual([submissions.length,source.selected_trials,pairs.total,errors.length],[72,32040,2556,5]);
  assert.equal(source.selected_trials, submissions.length * source.tasks * errors.length);
  assert.equal(source.selected_outcomes.error, errors.reduce((sum,n) => sum+n,0));
  return `<div class="journal-home journal-guide">
    <section class="journal-method" aria-labelledby="journal-steps">
      <h2 id="journal-steps">How does ARCI decide?</h2>
      <p>Saved results show what happened. To test a change, set the rules first and collect fresh results.</p>
      <ol>
        <li><h3>Set a limit.</h3>Choose your tasks and the largest drop in average success rate you can tolerate. <a href="/plan/calculator/">Explore the budget</a></li>
        <li><h3>Run both versions.</h3>Use the same tasks and grading rules for each version. A round tests them all once. <a href="/guides/ai-agent-regression-testing/">Try a local example</a></li>
        <li><h3>Check as you go.</h3>ARCI can stop as soon as the evidence is strong enough. <a href="/research/#method">See the method</a></li>
      </ol>
      <div class="journal-rule">
        <div role="group" aria-label="Explore possible decisions" hidden>
          <button aria-pressed="true">PASS</button><button aria-pressed="false">BLOCK</button><button aria-pressed="false">INCONCLUSIVE</button>
        </div>
        <div aria-live="polite">
          <p><strong>PASS</strong> means the evidence supports a loss smaller than your limit. The new version could still be slightly worse.</p>
          <p><strong>BLOCK</strong> means the evidence supports a loss beyond your limit. Investigate the change before shipping.</p>
          <p><strong>INCONCLUSIVE</strong> means the test could not tell which side of the limit the change falls on. The question stays open.</p>
        </div>
      </div>
      <details><summary>Why can I look after every round?</summary>
        <p>Repeatedly checking an ordinary one-time test gives you more chances to be fooled. ARCI sets an error budget for the entire check. Under the test assumptions, you can inspect each registered round and stop early without spending that budget again.</p>
        <a href="/research/#method">Check assumptions and limitations</a>
      </details>
    </section>
    <section id="journal-proof" aria-labelledby="journal-paper">
      <div>
        <span class="journal-label">Working paper · Terminal-Bench 2.0</span>
        <h2 id="journal-paper">What can five attempts tell us?</h2>
        <p>We compared ${format(source.selected_trials)} attempts from ${submissions.length} submissions. How often did two graded attempts at the same task disagree? The median across submissions was ${(100*structure.median_graded_discordance).toFixed(2)}%.</p>
        <a href="${paper}#compare">Compare ${format(pairs.total)} pairs →</a>
        <a href="${paper}#tasks">Inspect individual tasks →</a>
      </div>
      <figure>
        <figcaption>Missing grades by attempt</figcaption>
        <div class="journal-bars">${errors.map((n,i)=>`<a href="${paper}#rounds" aria-description="${n} missing grades at attempt ${i+1}. Explore the study."><span>${n}</span><i style="--height:${100*n/Math.max(...errors)}%"></i>${i+1}</a>`).join("")}</div>
        <p>Each position has ${format(source.tasks*submissions.length)} attempts. The records cannot tell us why grades went missing.</p>
      </figure>
      <div class="journal-notes"><a href="${paper}">Explore the study</a><a href="${paper}paper.pdf">Paper (PDF)</a><a href="${paper}#methods">Data and limitations</a>
      <small>Observational research. AI agents conducted the analysis and review. Independent human review is pending.</small></div>
    </section>
  </div>`;
}
