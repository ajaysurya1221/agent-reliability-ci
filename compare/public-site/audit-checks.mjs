// Check the staged downloads and the independent, offline copy inside the page.
// Read their JSON as data. Never import a script from the deployment directory.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync,readdirSync} from "node:fs";
import {join} from "node:path";
import {paperTitle,subtitle} from "./audit.mjs";

const digest = data => createHash("sha256").update(data).digest("hex");
const fields = (record,keys) => assert.deepEqual(Object.keys(record).sort(),keys.split(" ").sort());
const maintainer = {"@type":"Person",name:"Ajay Surya Senthilrajan"};
const labels = ["PASS","BLOCK","INCONCLUSIVE","ERROR"];
const settings = ["10pt","5pt","2pt"];

function replayCounts(block,n) {
  fields(block,"10pt 5pt 2pt");
  for (const margin of settings) {
    fields(block[margin],"adversarial default_tolerance");
    for (const counts of Object.values(block[margin])) {
      fields(counts,labels.join(" "));
      const values = Object.values(counts);
      assert(values.every(v => Number.isInteger(v) && v>=0));
      assert.equal(values.reduce((a,b) => a+b),n);
    }
  }
}

export function checkPublication(folder) {
  const read = file => readFileSync(join(folder,file),"utf8");
  assert.deepEqual(readdirSync(folder).sort(),
    ["audit.png","index.html","methods.md","pairs.csv","paper.pdf","results.json","upstream.json"]);
  const raw = JSON.parse(readFileSync(new URL("../../research/audit/results.json",import.meta.url),"utf8"));
  const results = JSON.parse(read("results.json"));
  fields(results,"schema qualified live_authorized eligible_for_ci permutations source tasks submissions structure tests aa pairs");
  assert.equal(results.schema,"arci-audit-public/1");
  assert.deepEqual([results.qualified,results.live_authorized,results.eligible_for_ci],[false,false,false]);
  assert.equal(results.permutations,9999);
  fields(results.source,"revision sha256 raw_trials selected_trials raw_submissions completed_submissions tasks rounds multiple_jobs selected_outcomes selected_timeouts");
  for (const name of ["selected_outcomes","selected_timeouts"]) fields(results.source[name],"pass fail error");
  for (const [key,value] of Object.entries(results.source)) assert.deepEqual(value,raw.source[key]);
  assert.deepEqual(results.tasks,raw.tasks);
  assert.deepEqual(results.submissions,raw.submissions.map(({id,name,passes,errors,n_pass,n_error}) =>
    ({id,name,passes,errors,n_pass,n_error})));
  fields(results.structure,"errors_by_round mean_graded_rates median_discordance median_graded_discordance");
  for (const [key,value] of Object.entries(results.structure)) assert.deepEqual(value,raw.structure[key]);
  fields(results.tests,"graded round lag timeout");
  for (const test of Object.values(results.tests)) fields(test,"n nominal holm global_holm");
  assert.deepEqual(results.tests,raw.tests);
  fields(results.aa,"sequential interleaved");
  for (const [key,counts] of Object.entries(results.aa)) {
    replayCounts(counts,72);
    for (const margin of settings) assert.deepEqual(counts[margin],raw.aa[key][margin]);
  }
  fields(results.pairs,"total ties median_adjacent_points adjacent_counts planning replays reverse_replays");
  fields(results.pairs.adjacent_counts,"n fixed_z task_z");
  fields(results.pairs.planning,"positive_adjacent median_positive median_with_ties median_positive_sample_variance median_with_ties_sample_variance");
  for (const key of ["replays","reverse_replays"]) {
    replayCounts(results.pairs[key],2556);
    assert.deepEqual(results.pairs[key],raw.pairs[key]);
  }
  assert.equal(digest(read("pairs.csv")),raw.sha256["pairs.csv"]);
  assert.equal(digest(read("upstream.json")),"9fb36aad810514ea249caa19ba3771f86bf18f7b9197b35b52d0968b3e530c90");

  const html = read("index.html");
  const embedded = JSON.parse(html.match(/^const data=(.*);$/m)[1]);
  fields(embedded,"submissions tasks tests aa structure pairs verdicts");
  for (const key of ["submissions","tasks","tests","aa","structure"]) assert.deepEqual(embedded[key],results[key]);
  assert.deepEqual(embedded.verdicts,labels);
  assert.equal(embedded.pairs.length,2556);
  const ids = new Set(results.submissions.map(s => s.id));
  for (const row of embedded.pairs) {
    const [a,b,bounds,...replays] = row;
    assert(ids.has(a) && ids.has(b) && bounds.length===6 && bounds.every(Number.isFinite));
    assert.equal(replays.length,2);
    for (const replay of replays) {
      assert.equal(replay.length,6);
      for (const entry of replay) assert(entry.length===2 && labels[entry[0]] && Number.isInteger(entry[1]) && entry[1]>=1 && entry[1]<=5);
    }
  }
  const timing = html.split('<section id="rounds"')[1].split("</section>")[0];
  assert.doesNotMatch(html,/id="submission"|Selected p\b|Flagged|round_timeouts|round_errors|round_passes/);
  for (const s of results.submissions) {
    assert(!timing.includes(s.name) && !timing.includes(s.name.replaceAll("__"," · ").replaceAll("_"," ")));
  }
  for (const count of ["6 / 72","3 / 72","4 / 71","0 / 67"]) assert(timing.includes(count));
  assert.equal([...timing.matchAll(/<th scope="row">[1-5]<\/th>/g)].length,5);
  assert(html.includes('href="https://github.com/ajaysurya1221/agent-reliability-ci/issues"'));
  assert(html.includes("<h1>"+paperTitle.replace("Terminal-Bench 2.0", '<span class="nw">$&</span>')+"</h1>") && html.includes('name="citation_title" content="'+paperTitle+'"'));
  assert(html.includes('property="og:title" content="'+paperTitle+'"'));
  assert.doesNotMatch(html,/citation_author|How much can you trust an AI agent leaderboard/);
  // The paper names its maintainer without a profile link. The footer of the site has one, on every page.
  assert.doesNotMatch(html.split("<footer")[0],/github\.com\/ajaysurya1221"/);
  const info = JSON.parse(html.match(/<script type="application\/ld\+json">(.*?)<\/script>/)[1]);
  assert.deepEqual(info.maintainer,maintainer);
  assert.deepEqual(info.isPartOf.maintainer,maintainer);
  assert(!("author" in info || "creator" in info));
  assert.equal(info.name,paperTitle);
  assert.equal(info.alternativeHeadline,subtitle);
  const methods = read("methods.md");
  assert(methods.startsWith("# "+paperTitle+"\n"));
  // The page links the maintainer's name, so its words are read without the tags.
  for (const doc of [methods,html.replace(/<[^>]+>/g,"")]) {
    assert(doc.includes(subtitle) && doc.includes("Maintained by "+maintainer.name));
    assert(doc.includes("AI agents") && doc.includes("Independent human review is pending"));
  }
  return results;
}
