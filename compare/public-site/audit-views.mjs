// Identical markup at build time and on interaction. Receipts are data only.
export function auditViews({submissions,tasks,tests,pairs,verdicts}) {
  const byID = new Map(submissions.map(s => [s.id,s]));
  const esc = s => String(s).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
  const label = s => esc(s.name.replaceAll("__"," · ").replaceAll("_"," "));
  const digits = n => n.toLocaleString("en-US");
  const pct = (n,d) => (100*n/d).toFixed(1) + "%";
  const pp = x => (x > 0 ? "+" : "") + x.toFixed(x !== 0 && Math.abs(x) < .005 ? 4 : 2).replace("-","−");
  const margin = i => ["10pt","5pt","2pt"][Math.floor(i/2)];
  const treatment = i => i%2 ? "adversarial" : "default_tolerance";
  const gap = r => byID.get(r[0]).passes - byID.get(r[1]).passes;
  const order = [...submissions].sort((a,b) => b.passes-a.passes || a.id.localeCompare(b.id));
  const rank = s => order.findIndex(t => t.passes === s.passes)+1;
  const options = id => order.map(s => `<option value="${s.id}"${s.id===id ? " selected" : ""}>${label(s)} · ${pct(s.passes,445)}</option>`).join("");
  const initial = pairs.findIndex(r => r.includes("s17") && r.includes("s19"));
  const indexes = pairs.map((_,i) => i).sort((i,j) => gap(pairs[i])-gap(pairs[j]));
  const filter = k => indexes.filter(i => {
    const row = pairs[i], d = gap(row);
    if (k==="adjacent") return order.indexOf(byID.get(row[1]))===order.indexOf(byID.get(row[0]))+1;
    if (k==="ties") return d===0;
    if (k==="under") return d*100<445*2;
    if (k==="large") return d*100>=445*10;
    if (k==="errors") return row.slice(0,2).some(id => byID.get(id).errors>0);
    return true;
  });
  function histogram() {
    const counts = Array(20).fill(0);
    for (const s of submissions) counts[Math.min(19,Math.floor(s.passes/445*20))]++;
    const h = Math.max(...counts)*17+26;
    return `<svg viewBox="0 0 418 ${h+32}" role="img" aria-label="Histogram of 72 submissions by pass rate in five-point bins. The tallest bin contains ${Math.max(...counts)} submissions.">
      ${[0,25,50,75,100].map(p => `<path d="M${19+p*3.8} 8V${h}" stroke="#325070" stroke-dasharray="3 4"/><text x="${19+p*3.8}" y="${h+22}" text-anchor="middle" fill="#d7e4f4">${p}%</text>`).join("")}
      ${counts.map((n,i) => Array.from({length:n},(_,j) => `<rect width="14" height="14" rx="2.5" x="${21.5+i*19}" y="${h-17*(j+1)}" fill="${i===16 ? "#ffbb73" : "#79dcca"}"/>`).join("")).join("")}
    </svg>`;
  }
  function intervals(row) {
    const x = row[2], diff = gap(row)*100/445;
    const limit = Math.ceil(Math.max(1,...x.map(Math.abs))*1.09);
    const left = n => Math.max(0,Math.min(100,50+50*n/limit));
    return `<div class="ranges">
      ${["Fixed tasks","Sampled tasks","Missing grades"].map((name,i) => {
        const lo = x[2*i], hi = x[2*i+1];
        return `<div class="range"><span>${name}</span><span class="track" aria-hidden="true"><i style="left:${left(lo)}%;width:${left(hi)-left(lo)}%"></i><b style="left:${left(diff)}%"></b></span><strong>${pp(lo)} to ${pp(hi)}</strong></div>`;
      }).join("")}
      <div class="axis"><span>−${limit}</span><span>0</span><span>+${limit} pt</span></div>
    </div>`;
  }
  function compare(row) {
    const [a,b] = row.slice(0,2).map(id => byID.get(id));
    const d = gap(row);
    const changed = tasks.filter((_,j) => a.n_pass[j]!==b.n_pass[j]).length;
    return `<div class="summary">
      ${[a,b].map((s,i) => `<div><b>${i ? "B" : "A"}</b><span>${label(s)}</span>
        <strong>${pct(s.passes,445)}</strong><small>${s.passes} passes · ${s.errors} errors · rank ${rank(s)}</small></div>`).join("")}
      </div>
      <p class="conclusion"><strong>${d ? (100*d/445).toFixed(2)+" percentage points apart." : "Tied on total passes."}</strong>
      ${changed} of 89 task scores differ. ${row[2][0]<=0 && row[2][1]>=0 ? "The fixed-task interval includes zero." : "The fixed-task interval excludes zero."}</p>
      <h3>How uncertain is the gap?</h3>
      <p class="fine">A minus B in percentage points. The diamond marks the observed gap.</p>
      ${intervals(row)}`;
  }
  function tileName(a,b,j) {
    return `${tasks[j]} · A ${a.n_pass[j]} of 5, ${a.n_error[j]} errors · B ${b.n_pass[j]} of 5, ${b.n_error[j]} errors`;
  }
  function tasksView(row,mode,focus) {
    const [a,b] = row.slice(0,2).map(id => byID.get(id));
    const ids = tasks.map((_,j) => j).filter(j => {
      if (mode==="changed") return a.n_pass[j]!==b.n_pass[j];
      if (mode==="errors") return a.n_error[j]+b.n_error[j]>0;
      if (mode==="mixed") return [a,b].some(s => s.n_pass[j]>0 && s.n_pass[j]<5-s.n_error[j]);
      return true;
    });
    const first = ids.includes(focus) ? focus : ids[0];
    const strip = j => [a,b].map(s =>
      `<span class="n${s.n_pass[j]}">${s.n_pass[j]}${s.n_error[j] ? "*" : ""}</span>`).join("");
    const squares = ids.map(j => `<button type="button" data-task="${j}" aria-label="${esc(tileName(a,b,j))}"
      aria-pressed="${first===j}" tabindex="${first===j ? 0 : -1}">${strip(j)}</button>`).join("");
    return `<div class="matrix" role="group" aria-label="Paired scores. Use arrow keys to inspect tasks.">${squares}</div>
      <div id="taskReadout" role="status">${first==null ? "No tasks match this filter." : esc(tileName(a,b,first))}</div>
      <details><summary>View ${ids.length} tasks in a table</summary>
      <div class="raw" tabindex="0" role="region" aria-label="Task counts">
      <table><caption>Each submission has five attempts per task.</caption>
      <thead><tr><th>Task</th><th>A passes</th><th>B passes</th><th>A errors</th><th>B errors</th></tr></thead>
      <tbody>${ids.map(j => `<tr><th scope="row">${esc(tasks[j])}</th><td>${a.n_pass[j]}</td><td>${b.n_pass[j]}</td><td>${a.n_error[j]}</td><td>${b.n_error[j]}</td></tr>`).join("")}</tbody></table></div></details>`;
  }
  function rounds(s) {
    const summary = `${label(s)} · ${s.jobs} job${s.jobs===1 ? "" : "s"} · ${s.errors} errors · ${s.timeouts} agent timeouts`;
    return `<p class="conclusion">${summary}</p>
      <div class="rounds" role="group" aria-label="Outcomes by round">
      ${s.round_passes.map((n,j) => {
        const e = s.round_errors[j], f=89-n-e;
        return `<div><span>Round ${j+1}</span><div aria-hidden="true"><i style="width:${100*n/89}%"></i><i style="width:${100*f/89}%"></i><i style="width:${100*e/89}%"></i></div>
        <span>${n} pass · ${f} fail · ${e} error${e===1 ? "" : "s"}</span></div>`;
      }).join("")}</div>
      <p class="fine">Across all pairs of attempts at the same task, pass and nonpass differ ${pct(s.discordance,1)} of the time. ${s.graded_discordance==null ? "" : "Among graded pairs the figure is "+pct(s.graded_discordance,1)+"."}</p>`;
  }
  const testNames = {round:"Pass counts by round",graded:"Graded rates by round",lag:"Consecutive outcomes",timeout:"Consecutive timeouts"};
  function diagnostics(s,field) {
    return `<table id="testTable"><caption>Selected submission and all tested submissions at the 5% threshold</caption>
      <thead><tr><th>Diagnostic</th><th>Selected p</th><th>Flagged</th></tr></thead>
      <tbody>${Object.entries(testNames).map(([key,title]) => {
        const t = tests[key], p = s.tests[key]?.[field];
        return `<tr><th scope="row">${title}</th><td>${p==null ? "N/A" : p.toFixed(4)}</td><td>${t[field==="p" ? "nominal" : field]} / ${t.n}</td></tr>`;
      }).join("")}</tbody></table>`;
  }
  function replay(row,i,limit,split,reverse=false) {
    const direction = reverse ? 4 : 3;
    const state = ([code,round]) => round>limit ? 2 : code;
    const outcomes = verdicts.map((_,c) => pairs.filter(x => state(x[direction][i])===c).length);
    const [code,round] = row[direction][i];
    const value = verdicts[state([code,round])];
    const aa = submissions.map(s => s.aa[split][margin(i)][treatment(i)]);
    const totals = verdicts.map(v => aa.filter(r => r.verdict===v).length);
    const block = (label,n,values) => `<div class="counts"><h3>${label}</h3>${values.map((x,k) => `<div><b>${verdicts[k]}</b><span>${digits(x)} / ${digits(n)}</span><span>${pct(x,n)}</span></div>`).join("")}</div>`;
    return `<p class="conclusion">Selected pair ${reverse ? "B → A" : "A → B"} &nbsp; <strong>${value}</strong>
      ${limit<round ? "through round "+limit : "at round "+round} · ${178*Math.min(limit,round)} replayed attempts.</p>
      <div class="two">${block("All pairs · up to "+limit+" rounds",pairs.length,outcomes)}
      ${block("A/A · two rounds",aa.length,totals)}</div>
      <p>Comparing each submission with itself produced <strong>${totals[1]} BLOCK decisions</strong> and <strong>${totals[3]} errors</strong> across ${aa.length} replays. A flagged regression could reflect timing or drift. These replays cannot measure a guaranteed false-alarm rate.</p>
      ${i%2 ? '<p class="warning">Sensitivity only. The error cutoff is disabled. Missing outcomes still count against each decision. The CLI would refuse these plans.</p>' : ""}
      ${i>=4 ? '<p class="warning">The two-round A/A replay at a two-point margin uses the statistical kernel alone. The CLI would refuse this plan.</p>' : ""}`;
  }
  return {esc,label,options,order,initial,filter,histogram,compare,tasksView,rounds,diagnostics,replay};
}
