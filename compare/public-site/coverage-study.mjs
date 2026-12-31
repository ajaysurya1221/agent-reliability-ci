// The case study uses a fixed historical pair. Building the site never fetches runs.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {csv, observed, picture, results, runIds} from "../coverage.mjs";

const read = path => readFileSync(new URL(path, import.meta.url),"utf8").replaceAll("\r\n","\n");
const digest = data => createHash("sha256").update(data).digest("hex");
const verifier = read("../fixture/recount.py");
const source = "https://github.com/OpenHands/openhands-index-results/blob/";
const revisions = ["72a30fb4ff44ee1490d2db428c8eb178b22b7db8","88feb49580b1931d381ec6973175d3bf10274b83"];
const pins = Object.fromEntries([...verifier.matchAll(/^([A-Z]+)_SHA256 = "([0-9a-f]{64})"$/gm)]
  .map(([,name,hash]) => [name,hash]));
assert.deepEqual(Object.keys(pins).sort(),["APRIL","ARCHIVE","CSV","JUNE","MEMBER"]);
assert.equal(pins.CSV,digest(csv));

const reports = runIds.map((id,i) => ({
  run: id, file: i ? "june.json" : "april.json",
  agent_version: i ? "1.24.0" : "1.17.0",
  record: source + revisions[i] + "/results/claude-opus-4-7/scores.json",
  url: results + id + "/output.report.json", sha256: i ? pins.JUNE : pins.APRIL
}));
const archive = {
  url: results + runIds[0] + "/results.tar.gz", sha256: pins.ARCHIVE,
  member: "claude-opus-4-7_sdk_e9fb43d_maxiter_500_N_litellm_proxy-anthropic-claude-opus-4-7/output_errors.jsonl",
  member_sha256: pins.MEMBER, records: 144, distinct_issues: 48
};
export const headline = "Why did OpenHands resolve 37 more issues on SWE-bench Verified?";
export const title = "OpenHands on SWE-bench Verified: 37 more issues resolved | ARCI";
export const imageAlt = "OpenHands resolved 371 of 500 issues in April and 408 in June. On the 452 issues submitted in both runs, each resolved 371. The other 37 came from issues with no April submission.";
export const description = "Both OpenHands runs resolved 371 of 452 issues with submissions in common. Reproduce the 37 extra resolutions on SWE-bench Verified from the two public reports.";
export const date = "2026-12-23"; // First public record of this study in ARCI PR #107.
export const basedOn = reports.flatMap(run => [run.record,run.url]).concat(archive.url);

export function studyFiles(url, author) {
  const counts = observed().map(group => group.length);
  const bib = `@misc{senthilrajan2026coverage,
  author = {${author.name}},
  title = {Why did {OpenHands} resolve 37 more issues on {SWE-bench Verified}?},
  year = {2026},
  howpublished = {{ARCI} case study},
  url = {${url}}
}
`;
  const manifest = {
    title:headline, url, author:author.name, first_published:date,
    benchmark:"SWE-bench Verified", model:"Claude Opus 4.7",
    reports, optional_april_archive:archive,
    files:{"coverage.csv":pins.CSV,"recount.py":digest(verifier),"citation.bib":digest(bib)},
    algorithm:"SHA-256", command:"python recount.py april.json june.json --out rebuilt.csv",
    submissions:[452,500], completions:[451,498], shared_submissions:452, shared_completions:450,
    outcomes:Object.fromEntries(["both_resolved","both_unresolved","gained","lost",
      "june_only_resolved","june_only_unresolved"].map((key,i) => [key,counts[i]]))
  };
  return {"coverage.csv":csv,"recount.py":verifier,"citation.bib":bib,
    "manifest.json":JSON.stringify(manifest,null,2)+"\n"};
}

export function article(author) {
  const [april,june] = reports;
  const groups = observed();
  const {chart, sources:lists} = picture();
  const sources = lists.replace("The dates and SDK versions differ.", "The dates and agent versions differ.");
  assert.notEqual(sources, lists);
  const examples = ["django__django-11265","django__django-10097","django__django-7530"];
  examples.forEach((id,i) => assert(groups[[3,2,4][i]].includes(id)));
  return `<h1>${headline.replace("SWE-bench Verified?", '<span class="nw">$&</span>')}</h1>
<p class="study-author">Independent analysis by <a rel="author" href="${author.url}">${author.name}</a>, <a href="https://github.com/ajaysurya1221/agent-reliability-ci/pull/107">first published on GitHub</a> <time datetime="${date}">23&nbsp;December&nbsp;2026</time></p>
<p class="lede">OpenHands, an AI coding agent, resolved 371 of 500 SWE-bench Verified issues in April and 408 in June. All 37 extra resolutions came from issues that had no April submission.</p>
<figure class="study-figure">
  <figcaption>Issues resolved out of the same 500</figcaption>
  <div class="study-bars" aria-hidden="true">
    <span>April</span><div><i></i></div><b>371</b>
    <span>June</span><div><i></i><i></i></div><b>408</b>
  </div>
  <div class="study-key"><span>371 in each run on shared submissions</span><span>37 from June-only submissions</span></div>
</figure>
<p class="study-nav"><a href="#data">Reproduce the result</a> <a href="coverage.csv" download>500 rows (CSV)</a> <a href="#cite">Cite this study</a></p>
<h2>452 issues had both submissions</h2>
<p>Both runs resolved 353 of the same issues and left 63 unresolved. June gained 18 and lost 18. That leaves each run with <strong>371 of these 452 issues resolved</strong>, but not the same 371.</p>
<p>Try two IDs in the CSV. April alone resolved <code>${examples[0]}</code>. June alone resolved <code>${examples[1]}</code>. Both issues had a submission in each run.</p>
${chart}
<h2>48 had no April submission</h2>
<p>June resolved 37 of these issues, including <code>${examples[2]}</code>. The other 11 were unresolved in June. We do not know how April would have performed on those 48 issues.</p>
${sources}
<table class="study-table">
<caption>OpenHands runs on SWE-bench Verified, 2026</caption>
<thead><tr><th scope="col">Issues</th><th scope="col"><a href="${april.record}">April</a></th><th scope="col"><a href="${june.record}">June</a></th></tr></thead>
<tbody>
<tr><th scope="row">Scheduled</th><td>500</td><td>500</td></tr>
<tr><th scope="row">Submitted</th><td>452</td><td>500</td></tr>
<tr><th scope="row">Completed</th><td>451</td><td>498</td></tr>
<tr><th scope="row">Resolved overall</th><td>371</td><td>408</td></tr>
<tr><th scope="row">Resolved on 452 shared submissions</th><td>371</td><td>371</td></tr>
</tbody></table>
<p>The source reports exclude empty patches from completions. Our table counts each empty patch as submitted and unresolved. There was one in April and two in June. Restricting the comparison to the 450 issues completed in both runs still gives 18 gains and 18 losses.</p>
<aside>Both runs used Claude Opus 4.7. The dates and agent versions differed (v${april.agent_version} and v${june.agent_version}). These observations cannot isolate a cause, establish a change in agent ability or support a release verdict.</aside>
<h2 id="data">Reproduce the comparison</h2>
<ol>
<li>Save the <a href="${april.url}">April report</a> as <code>april.json</code> and the <a href="${june.url}">June report</a> as <code>june.json</code>. The two downloads have the same original filename.</li>
<li>Download <a href="recount.py" download>recount.py</a> into the same folder. Review the script, then run it with Python 3.11 or newer. It works offline with the standard library.</li>
</ol>
<pre><code>python recount.py april.json june.json --out rebuilt.csv</code></pre>
<p>The script checks the file hashes, verifies both ID sets and counts outcomes by issue ID. It prints a summary and writes a new file. Its <span class="nw">SHA-256</span> must match <code>coverage.csv</code> in the <a href="manifest.json" download>source manifest</a>. Omit <code>--out rebuilt.csv</code> to print only the summary.</p>
<details class="study-errors"><summary>Optional check · What did the April error log show?</summary>
<p>The two reports show zero explicit errors. The separate <a href="${archive.url}">April archive (365 MB)</a> contains <code>output_errors.jsonl</code>. Its 144 records cover the same 48 issue IDs. Each record reports a missing agent server image and an empty history. Repeated records do not establish separate attempts.</p>
<pre><code>python recount.py april.json june.json --archive results.tar.gz</code></pre>
<p>The script checks the archive and member hashes, then reads the records without unpacking them to disk. Without the archive, the summary shows <code>archive</code> as <code>null</code>.</p></details>
<h2>What to check in your own evaluations</h2>
<p>Keep the full task list. Compare submission and completion counts, then inspect gains and losses on shared tasks. Report all three alongside the headline score. A missing result and a failed attempt answer different questions.</p>
<p>For a release decision, <a href="/guides/ai-agent-regression-testing/">register the rule before fresh paired runs</a>. Do not use this CSV to approve a release.</p>
<h2 id="cite">Cite this study</h2>
<p>${author.name} (2026). <cite>${headline}</cite> ARCI. <a href="citation.bib" download>Download BibTeX</a>.</p>
<a class="cta" href="/">Compare my results</a></article>`;
}
