import assert from "node:assert/strict";

// Display only. verify-cli.mjs checks these rounded values against the
// standard single-margin planner. No decision rule runs in this guide.
export const plannerCommand = "arci plan change --tasks 20 --baseline-rate .95 --candidate-rate .95 --margin 1/20 --max-rounds 9";
export const planningRows = [
  ["90.5%", "22.91%", "77.09%", "18.14"],
  ["98%", "51.13%", "48.87%", "17.98"],
  ["100%", "100%", "0%", "19"]
];

// Keep the two-task excerpt available to readers who prefer to type or
// inspect JSONL. Show the full, unfiltered pair on the primary path.
export function pairedGuide(html, table) {
  const start = html.indexOf("<p>Two prompts each scored");
  const provider = html.indexOf("<p>There’s a catch.");
  const excerpt = html.indexOf("<p>These rows come from");
  const instructions = html.indexOf("<h2>Compare the files in your browser");
  const scores = html.indexOf('<div class="scroll">', instructions);
  const end = html.indexOf("<h2>Apply the same checks");
  assert(start > 0 && start < provider && provider < excerpt && excerpt < instructions &&
    instructions < scores && scores < end, "Compare guide layout changed");
  const caveat = html.slice(provider, html.indexOf("</p>", provider) + 4);
  const shortFiles = html.slice(excerpt, instructions)
    .replace("Baseline · old.jsonl", "Baseline · excerpt-old.jsonl")
    .replace("Candidate · new.jsonl", "Candidate · excerpt-new.jsonl");
  const worked = `<p>Two prompts each scored <strong>8/12</strong> in a saved Promptfoo run. Did the same tasks pass? Look for one task that lost a pass and another that gained one.</p>
<details id="paired-attempts">
<summary>Reveal all 12 pairs</summary>
${table}
<p><strong>Two losses, two gains and eight ties.</strong> The candidate lost a pass on <code>word-beta</code> and gained one on <code>word-delta</code>. On <code>word-alpha</code>, the first two attempts traded places. That task still scored 2/3 both times.</p>
</details>
${caveat}
<p>Try the full comparison with these two normalized files. Both keep all four tasks and their original IDs.</p>
<div class="downloads"><a href="old.jsonl" download>↓ Baseline JSONL</a><a href="new.jsonl" download>↓ Candidate JSONL</a></div>
${html.slice(instructions, scores)}
<details id="excerpt">
<summary>Inspect just the two tasks whose scores changed</summary>
<p>Open these two excerpts together in Compare. Keep them separate from the full downloads above.</p>
${shortFiles}
${html.slice(scores, end)}
</details>\n`;
  return html.slice(0, start).replace("</head>", guideStyle + "</head>") + worked + html.slice(end);
}

export const planningExample = `<h2 id="agreement-example">Both agents pass 95% of the time. Can CI tell?</h2>
<p>Suppose you can afford nine paired rounds on <strong>20 tasks</strong>. You want evidence that the candidate loses less than <strong>five percentage points</strong> on average. Even if both versions have a 95% chance of passing each task, you can run out of rounds without an answer.</p>
<p>The difference is how often the two versions <strong>match</strong> on a pair. They can both pass or both fail. If their outcomes are independent, they match 90.5% of the time (0.95² + 0.05²). What if they tend to miss the same cases?</p>
<div class="scroll">
<table id="agreement">
<caption>Projected verdicts under the standard rule</caption>
<thead><tr><th scope="col">Matches</th><th scope="col">PASS</th><th scope="col">Incon&shy;clusive</th><th scope="col">Mean launches</th></tr></thead>
<tbody>${planningRows.map(([match,pass,inc,launches]) =>
  `<tr><th scope="row">${match}</th><td style="--share:${pass}">${pass}</td><td>${inc}</td><td>${launches}</td></tr>`).join("\n")}</tbody>
</table>
</div>
<p>At 98% agreement the chance of a PASS more than doubles at the same budget. A BLOCK is possible in the first two rows (under 0.001% each). Perfect agreement is a hypothetical limit. These projections describe repeated campaigns. They cannot tell you the probability that a particular release is safe.</p>
<p>Each scenario assumes independent pairs across tasks and rounds, stable probabilities and no errors. The cap is <strong>19 whole-suite launches</strong> including one unscored discovery run. Actual checks can stop earlier.</p>
<h3>Reproduce the projections without calling a model</h3>
<p>With ARCI 3.11.0 installed, run this once for independent outcomes. Then append <code>--agreement .98</code> and <code>--agreement 1</code> in separate runs.</p>
<pre><code id="plan-example">${plannerCommand}</code></pre>
<details id="small-sample">
<summary>What if all 20 tests pass?</summary>
<p>A <a href="https://github.com/mlflow/mlflow/issues/27116">discussion of evaluation guardrails in MLflow</a> inspired this separate example. Suppose a baseline always passes and a candidate passes each independent test with probability 89%. The candidate loses 11 points, yet it passes all 20 tests about <strong>9.72%</strong> of the time (0.89²⁰).</p>
<p>With 20 passes in 20 independent trials at a common success rate, the exact one-sided 95% upper confidence limit for the failure rate is <strong>13.91%</strong> (1 − 0.05<sup>1/20</sup>). A perfect score leaves room for a substantial loss. This fixed-sample illustration is separate from ARCI’s paired rule.</p>
</details>`;

const guideStyle = `<style>
article details{margin-top:1.1rem;background:var(--sheet);border:1px solid var(--border);border-radius:6px}
article summary{color:var(--ink);cursor:pointer;font-weight:650;line-height:1.45;padding:1rem}
article summary::marker{color:var(--umber)}
article summary:hover,article details[open] summary{background:var(--wash)}
article details[open]{padding:0 1rem 1rem}
article details[open] summary{margin-inline:-1rem}
.downloads{display:flex;flex-wrap:wrap;gap:.6rem;margin-top:.8rem}
.downloads a{background:var(--forest);color:var(--sheet);font-size:.94rem;font-weight:600;padding:.65rem 1rem;text-decoration:none;border-radius:5px}
.downloads a:hover{background:var(--umber);text-decoration:underline}
#agreement th{min-width:0;white-space:normal}
#agreement td:nth-child(2){font-weight:650;color:var(--link);background:linear-gradient(to right,var(--link) var(--share),var(--border) var(--share)) no-repeat left bottom / 100% 3px}
@media(max-width:34rem){
  article details[open]{padding:0 .5rem .75rem}
  article details[open] summary{margin-inline:-.5rem}
  .downloads a{flex:1 1 11rem;text-align:center}
  :is(#agreement,#excerpt) :is(th,td){padding:.65rem .2rem;font-size:.8rem;min-width:0;overflow-wrap:normal}
  #excerpt thead th{white-space:normal}
  #paired-attempts th:first-child{padding-left:0}
}
</style>\n`;
