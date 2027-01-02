// Public observations only. No access to local results and no statistical decision.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {runInNewContext} from "node:vm";

const read = path => readFileSync(new URL(path, import.meta.url), "utf8").replaceAll("\r\n","\n");
export const contact = '<!--email_off--><a href="mailto:ajaysuryasenthilrajan@gmail.com">Email Ajay</a><!--/email_off-->' +
  ' · <a href="https://www.linkedin.com/in/ajay-surya-senthilrajan/" target="_blank" rel="noopener noreferrer">LinkedIn</a>';
export const results = "https://results.eval.all-hands.dev/swebench/litellm_proxy-anthropic-claude-opus-4-7/";
export const runIds = ["24583721908", "26818006424"];
export const inputs = runIds.map((id,i) =>
  `<a href="${results}${id}/output.report.json" target="_blank" rel="noopener noreferrer">${i ? "June" : "April"} report</a>`).join(" · ");
export const csv = read("fixture/coverage.csv");
export function observed(text = csv) {
  const [header,...lines] = text.trimEnd().split("\n");
  assert.equal(header,"task_id,april,june");
  const ids = new Set();
  const rows = lines.map(line => {
    const [id,a,b,...extra] = line.split(",");
    assert(!extra.length && /^[\w][\w.-]*$/.test(id) && !ids.has(id));
    ids.add(id);
    assert(["resolved","unresolved","unsubmitted"].includes(a) && ["resolved","unresolved"].includes(b));
    return {id,a,b};
  });
  // The CSV retains the full roster. Only actual submissions have grade rows.
  const grades = {resolved:"pass",unresolved:"fail"};
  const parser = runInNewContext(read("data.js") + "\nArciData");
  const c = parser.compare(...["a","b"].map(k => rows.filter(r => r[k] !== "unsubmitted").map(r =>
    JSON.stringify({task_id:r.id,outcome:grades[r[k]]})).join("\n")));
  assert.deepEqual([c.taskCount,c.oldPass,c.newPass,c.wins,c.losses,c.ties,c.errors], [500,371,408,18,18,416,48]);
  assert.deepEqual([c.oldMissing,c.newMissing,c.oldErrors,c.newErrors], [48,0,0,0]);
  assert.deepEqual([c.oldRate,c.newRate,c.loss], [null,null,null]);
  const group = ({a,b}) => a === "unsubmitted" ? (b === "resolved" ? 4 : 5) :
    a === b ? (a === "resolved" ? 0 : 1) : (b === "resolved" ? 2 : 3);
  const sets = Array.from({length:6}, (_,i) => rows.filter(r => group(r) === i).map(r => r.id));
  assert.deepEqual(sets.map(s => s.length), [353,63,18,18,37,11]);
  assert.equal(createHash("sha256").update(text).digest("hex"),"52151d40227687bc3206eba1ed809799c560695ef5758e23e5b93c16f49f9bc3");
  return sets;
}

// One square for each of the 500 issues, and the lists and reports behind it. No script.
export function picture() {
  const groups = observed();
  const labels = ["Resolved both times","Unresolved both times","Gained","Lost","Newly resolved","Unresolved in June"];
  const list = i => `<details><summary>${groups[i].length} · ${labels[i]}</summary><ul tabindex="0" aria-label="${groups[i].length} issues, ${labels[i][0].toLowerCase() + labels[i].slice(1)}">${groups[i].map(id =>
    `<li>${id}</li>`).join("")}</ul></details>`;
  const dots = groups.map((ids,i) => `<span class="cov-type-${i}">${"<i></i>".repeat(ids.length)}</span>`).join("");
  return {
    chart: `<fieldset class="cov-chart">
      <legend>One square per issue</legend>
      <label><input type="radio" name="cov-view" value="shared" checked>452 shared</label>
      <label><input type="radio" name="cov-view" value="added">48 June-only submissions</label>
      <div class="cov-matrix" aria-hidden="true">${dots}</div>
      <div class="cov-key" aria-hidden="true"><span>Resolved in both</span><span>Unresolved<span class="cov-shared"> in both</span></span><span><span class="cov-shared">Gained in June</span><span class="cov-added">Resolved in June</span></span><span>Lost in June</span></div>
      <div class="cov-readout" aria-live="polite">
        <p class="cov-shared"><strong>18 gained, 18 lost</strong>On the 452 shared issues, each run resolved 371, but not the same 371.</p>
        <p class="cov-added"><strong>37 resolved, 11 unresolved</strong>No April submission exists for these 48 issues.</p>
      </div>
    </fieldset>`,
    sources: `<details><summary>See the task IDs and source reports</summary>
        <p>Both runs used Claude Opus 4.7. The dates and SDK versions differ. We matched issue IDs and counted empty patches as submitted but unresolved. The 48 absent April submissions have missing server image errors in the <a href="${results}24583721908/results.tar.gz" target="_blank" rel="noopener noreferrer">April archive (365 MB)</a>. We cannot tell how the agent would have performed on those tasks in April.</p>
        <div class="cov-columns"><div><b>Submitted in both</b>${[2,3,0,1].map(list).join("")}</div>
        <div><b>No April submission</b>${[4,5].map(list).join("")}</div></div>
        <p>${inputs} · <a href="https://github.com/ajaysurya1221/agent-reliability-ci/blob/main/compare/fixture/coverage.csv" target="_blank" rel="noopener noreferrer">All 500 rows</a></p>
      </details>`
  };
}

export function coverage(study = "https://arcievals.com/case-studies/evaluation-coverage/") {
  const {chart, sources} = picture();
  return `<section class="cov" id="coverage-study" aria-labelledby="cov-title">
    <div class="cov-lead">
      <div class="cov-kicker">OpenHands &nbsp; / &nbsp; SWE-bench Verified</div>
      <h1 id="cov-title">37 more issues<br>resolved.<br><em>What changed?</em></h1>
      <p>OpenHands resolved <strong>371 of 500</strong> issues in April and <strong>408</strong> in June. All 37 extra resolutions came from the 48 issues with no April submission.</p>
      <p>ARCI compares saved evaluations task by task. See where a score moved, then test your next change in CI.</p>
      <div class="cov-actions"><button class="btn primary" data-action="import">Compare my results</button>
        <a href="#cov-detail">Inspect the evidence ↓</a></div>
      <p class="cov-study"><a href="${study}"${study.startsWith("https://") ? ' target="_blank" rel="noopener noreferrer"' : ""}>Read the OpenHands study and reproduce the count</a></p>
      <small>Files stay in this tab. &nbsp; ${contact}</small>
    </div>
    ${chart}
    <div id="cov-detail">
      ${sources}
      <p>Different dates and SDK versions limit what we can conclude. These saved runs cannot establish a regression.</p>
    </div>
  </section>`;
}
