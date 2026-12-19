// The audit is a closed, retrospective data set. Never read visitor files or execute a receipt.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {join} from "node:path";
import {paperTitle,subtitle} from "./audit.mjs";

const sum = a => a.reduce((x,y) => x+y,0);
const count = (v,n) => Number.isInteger(v) && v >= 0 && v <= n;
const bounded = (x,n) => Number.isFinite(x) && Math.abs(x) <= n;
const pairKey = (a,b) => [a,b].sort().join("/");
const verdicts = ["PASS","BLOCK","INCONCLUSIVE","ERROR"];
const settings = ["10pt","5pt","2pt"].flatMap(m => ["default_tolerance","adversarial"].map(k => m + "_" + k));
const pick = (record,keys) => Object.fromEntries(keys.map(k => [k,record[k]]));

// Both public outputs start here. Keep the raw receipt in the verifier only.
// Stable IDs are join keys, so dropping names alone would disclose timing tests.
function publicResults(result) {
  const {source,submissions,structure,tasks,tests,aa,pairs} = result;
  const outcomes = ["pass","fail","error"];
  const counts = table => Object.fromEntries(["10pt","5pt","2pt"].map(m => [m,
    Object.fromEntries(["default_tolerance","adversarial"].map(t => [t,pick(table[m][t],verdicts)]))
  ]));
  return {
    schema:"arci-audit-public/1",
    ...pick(result,["qualified","live_authorized","eligible_for_ci","permutations"]),
    source:{
      ...pick(source,["revision","sha256","raw_trials","selected_trials","raw_submissions",
        "completed_submissions","tasks","rounds","multiple_jobs"]),
      selected_outcomes:pick(source.selected_outcomes,outcomes),
      selected_timeouts:pick(source.selected_timeouts,outcomes)
    },
    tasks,
    submissions:submissions.map(s => pick(s,["id","name","passes","errors","n_pass","n_error"])),
    structure:pick(structure,["errors_by_round","mean_graded_rates","median_discordance","median_graded_discordance"]),
    tests:Object.fromEntries(["round","graded","lag","timeout"].map(name =>
      [name,pick(tests[name],["n","nominal","holm","global_holm"])])),
    aa:{sequential:counts(aa.sequential),interleaved:counts(aa.interleaved)},
    pairs:{
      ...pick(pairs,["total","ties","median_adjacent_points"]),
      adjacent_counts:pick(pairs.adjacent_counts,["n","fixed_z","task_z"]),
      planning:pick(pairs.planning,["positive_adjacent","median_positive","median_with_ties",
        "median_positive_sample_variance","median_with_ties_sample_variance"]),
      replays:counts(pairs.replays),reverse_replays:counts(pairs.reverse_replays)
    }
  };
}

export function auditData(root) {
  const read = path => readFileSync(join(root,"research/audit",path));
  const text = path => read(path).toString("utf8").replaceAll("\r\n","\n");
  const json = text("results.json");
  const csv = text("pairs.csv");
  const result = JSON.parse(json);
  const upstream = text("upstream.json");
  assert.equal(createHash("sha256").update(upstream).digest("hex"),
    "9fb36aad810514ea249caa19ba3771f86bf18f7b9197b35b52d0968b3e530c90");
  const receipt = JSON.parse(upstream);
  assert.equal(receipt.revision,result.source.revision);
  assert.equal(receipt.uncompressed_sha256,"20e8080df1b9e50fad2c80fc305ef5d2f9d8163bb4d174abf090365f1fbe52f1");
  assert.equal(receipt.csv_fields,18);
  assert.equal(receipt.grade_and_timeout_matches,result.source.raw_trials);
  for (const panel of ["raw","selected"]) {
    const c = receipt.cost_fields[panel];
    assert.equal(c.nonzero,result.source[panel+"_cost"].reported);
    assert.equal(c.zero_exported_as_blank,197);
    assert.equal(c.nonzero+c.zero_exported_as_blank+c.absent,result.source[panel+"_trials"]);
  }
  assert.equal(createHash("sha256").update(json).digest("hex"),
    "ecc709dcf8e42f3862b3ca7e2a0970b43652a463b5039b96209b9f66f65fd1f1","Review the regenerated audit before changing this digest");
  const {source,submissions,tasks,pairs,tests} = result;
  assert.equal(result.schema,1);
  assert.equal(result.permutations,9999);
  assert.deepEqual([result.qualified,result.live_authorized,result.eligible_for_ci],[false,false,false]);
  assert.equal(createHash("sha256").update(csv).digest("hex"),result.sha256["pairs.csv"]);
  assert.equal(source.revision,"572b2614be2c0cb2527e14f5b1e4026f1072e6c1");
  assert.equal(source.sha256,"f4740bb8b48ad7b2388379b536c3fc25527b3717a912153f93ccc8e41ee7430c");
  assert.equal(createHash("sha256").update(readFileSync(join(root,
    "research/independent-review-2026-12/data/tb2_trials.csv.gz"))).digest("hex"),source.sha256);
  assert.deepEqual([source.raw_trials, source.selected_trials, source.completed_submissions, source.tasks, source.rounds],
    [32803,32040,72,89,5]);
  assert.equal(submissions.length,72);
  assert.equal(new Set(tasks).size,89);
  assert.equal(tasks.length,89);
  assert(tasks.every(t => typeof t === "string" && t.length > 0 && t.length <= 200));
  const ids = new Map();
  for (const s of submissions) {
    assert.match(s.id,/^s[0-9]{2}$/);
    assert(!ids.has(s.id) && typeof s.name === "string" && s.name.length <= 220);
    ids.set(s.id,s);
    for (const [byTask,byRound,total] of [[s.n_pass,s.round_passes,s.passes],[s.n_error,s.round_errors,s.errors]]) {
      assert(byTask.length === 89 && byTask.every(x => count(x,5)) && sum(byTask) === total);
      assert(byRound.length === 5 && byRound.every(x => count(x,89)) && sum(byRound) === total);
    }
    assert(s.n_pass.every((p,j) => p + s.n_error[j] <= 5));
    assert(s.round_passes.every((p,j) => p + s.round_errors[j] <= 89));
    assert(count(s.timeouts,445) && bounded(s.discordance,1) && s.discordance >= 0);
  }
  for (let j=0;j<source.rounds;j++) {
    assert.equal(sum(submissions.map(s => s.round_errors[j])),result.structure.errors_by_round[j]);
    const mean = sum(submissions.map(s => s.round_passes[j]/(tasks.length-s.round_errors[j]))) / submissions.length;
    assert(Math.abs(mean-result.structure.mean_graded_rates[j]) < 1e-12);
  }
  assert.equal(sum(result.structure.errors_by_round),source.selected_outcomes.error);
  for (const key of ["round","graded","lag","timeout"]) {
    const valid = submissions.map(s => s.tests[key]).filter(Boolean);
    assert.equal(valid.length,tests[key].n);
    for (const [field,name] of [["p","nominal"],["holm","holm"],["global_holm","global_holm"]]) {
      assert(valid.every(x => bounded(x[field],1) && x[field]>=0));
      assert.equal(valid.filter(x => field === "p" ? x[field]<.05 : x[field]<=.05).length,tests[key][name]);
    }
  }
  // This particular export consists solely of IDs, finite numerals and uppercase
  // verdicts. Refuse spreadsheet formulas, quoted fields or extra records.
  const [line,...rows] = csv.trimEnd().split("\n");
  const header = line.split(",");
  assert.equal(new Set(header).size,header.length);
  assert(header.every(key => /^[a-z0-9_]+$/.test(key)));
  const seen = new Set();
  const values = rows.map(row => {
    const fields = row.split(",");
    assert.equal(fields.length,header.length);
    assert(fields.every((v,i) => (!v && header[i]==="planning_trials") ||
      /^(?:s\d{2}|[A-Z]+|[-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?)$/i.test(v)));
    const r = Object.fromEntries(header.map((k,i) => [k,fields[i]]));
    const a = ids.get(r.baseline_id), b = ids.get(r.candidate_id);
    assert(a && b && a !== b && a.passes >= b.passes);
    const key = pairKey(a.id,b.id);
    assert(!seen.has(key));
    seen.add(key);
    assert.equal(a.passes-b.passes,+r.gap_passes);
    const intervals = ["fixed","task","missing"].flatMap(kind => {
      const low = +r[kind+"_low_points"], high = +r[kind+"_high_points"];
      assert(bounded(low,200) && bounded(high,200) && low <= high);
      return [low,high];
    });
    const choices = ["","reverse_"].map(prefix => settings.map(setting => {
      const key = prefix+setting;
      const code = verdicts.indexOf(r[key]), round = +r[key+"_round"];
      assert(code >= 0 && count(round,5) && round > 0);
      return [code,round];
    }));
    return [a.id,b.id,intervals,...choices];
  });
  assert.equal(values.length,2556);
  assert.equal(pairs.total,values.length);
  const near = values.filter(([a,b]) => (ids.get(a).passes - ids.get(b).passes)*100 < 2*445);
  assert.equal(near.length,180);
  assert(near.every(r => r[2][0]<=0 && r[2][1]>=0 && r[2][2]<=0 && r[2][3]>=0));
  assert.equal(values.filter(([i,j]) => ids.get(i).passes === ids.get(j).passes).length,pairs.ties);
  for (const [index,key] of settings.entries()) {
    const [m,...t] = key.split("_");
    for (const [j,table] of [pairs.replays,pairs.reverse_replays].entries()) {
      const expected = table[m][t.join("_")];
      for (const [code,label] of verdicts.entries()) {
        assert.equal(values.filter(r => r[3+j][index][0] === code).length, expected[label]);
      }
    }
    for (const split of ["sequential","interleaved"]) {
      const expected = result.aa[split][m][t.join("_")];
      for (const label of verdicts) {
        assert.equal(submissions.filter(s => s.aa[split][m][t.join("_")].verdict===label).length,expected[label]);
      }
    }
  }
  const paper = read("paper.pdf");
  assert(paper.subarray(0,5).equals(Buffer.from("%PDF-")) && paper.subarray(-32).includes("%%EOF"));
  const methods = text("PAPER.md");
  assert(methods.startsWith("# "+paperTitle+"\n") && methods.includes(subtitle));
  assert.equal(ids.get("s17").name,"Forge__GPT-5.4");
  assert.equal(ids.get("s19").name,"Forge__Opus-4.6");
  assert.deepEqual([ids.get("s17").passes,ids.get("s19").passes,result.forge.differ.observed],[364,364,24]);
  const published = publicResults(result);
  const {structure} = published;
  const data = {
    receipt,source:published.source,submissions:published.submissions,tasks,structure,tests:published.tests,
    pairs:values,verdicts,aa:published.aa,forgeChangeTail:result.forge.differ.p,
    adjacent:published.pairs.adjacent_counts,medianGap:published.pairs.median_adjacent_points,
    planning:published.pairs.planning
  };
  return {json:JSON.stringify(published,null,2)+"\n",csv,paper,methods,upstream,data};
}
