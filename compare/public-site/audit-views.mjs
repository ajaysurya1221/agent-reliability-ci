// Identical markup at build time and on interaction. Receipts are data only.
export function auditViews({submissions,tasks,tests,aa,pairs,verdicts,structure}) {
  const byID = new Map(submissions.map(s => [s.id,s]));
  const esc = s => String(s).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
  const label = s => esc(s.name.replaceAll("__"," · ").replaceAll("_"," "));
  const digits = n => n.toLocaleString("en-US");
  const pct = (n,d) => (100*n/d).toFixed(1) + "%";
  const pp = x => (x > 0 ? "+" : "") + x.toFixed(x !== 0 && Math.abs(x) < .005 ? 4 : 2).replace("-","−");
  // The receipts hold the words that the program prints.
  const answer = {PASS:"Ship", BLOCK:"Stop", INCONCLUSIVE:"Can’t tell yet", ERROR:"Error"};
  const margin = i => ["10pt","5pt","2pt"][Math.floor(i/2)];
  const treatment = i => i%2 ? "adversarial" : "default_tolerance";
  const gap = r => byID.get(r[0]).passes - byID.get(r[1]).passes;
  const order = [...submissions].sort((a,b) => b.passes-a.passes || a.id.localeCompare(b.id));
  const rank = s => order.findIndex(t => t.passes === s.passes)+1;
  const options = id => order.map(s => `<option value="${s.id}"${s.id===id ? " selected" : ""}>${label(s)} · ${pct(s.passes,445)}</option>`).join("");
  // Start with the two highest scores among submissions without missing grades.
  const leaders = order.filter(s => !s.errors).slice(0,2);
  const initial = pairs.findIndex(r => leaders.every(s => r.slice(0,2).includes(s.id)));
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
  const counts = Array(20).fill(0);
  for (const s of submissions) counts[Math.min(19,Math.floor(s.passes*20/445))]++;
  function bandLabel(i) {
    const end = i===19 ? "100%" : "under "+(i+1)*5+"%";
    return i*5+"% to "+end+" · "+counts[i]+" submission"+(counts[i]===1 ? "" : "s");
  }
  function histogram() {
    const h = Math.max(...counts)*17+26;
    return `<svg viewBox="0 0 418 ${h+32}" role="img" aria-label="Histogram of 72 submissions by pass rate in five-point bins. The tallest bin contains ${Math.max(...counts)} submissions.">
      ${[0,25,50,75,100].map(p => `<path d="M${19+p*3.8} 8V${h}"/><text x="${19+p*3.8}" y="${h+22}" text-anchor="middle">${p}%</text>`).join("")}
      ${counts.map((n,i) => `<g data-band="${i}" class="${i===16 ? "current" : ""}" transform="translate(${19+i*19} 0)">
        <path d="M0 0H19V${h+4}H0Z" fill="transparent"/>
        ${Array.from({length:n},(_,j) => `<rect width="15" height="15" x="2" y="${h-17*(j+1)}"/>`).join("")}
        <path class="pointer" d="M4 ${h-17*n-13}h11l-5.5 8z"/>
      </g>`).join("")}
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
      ${changed} of 89 task scores differ. ${row[2][0]<=0 && row[2][1]>=0 ? "The fixed-task interval includes zero. That leaves open the possibility of equal average pass rates." : "The fixed-task interval excludes zero."}</p>
      <h3>How uncertain is the gap?</h3>
      <p class="fine">A minus B in percentage points. The diamond marks the observed gap.</p>
      ${intervals(row)}`;
  }
  const tileScore = (s,j) => s.n_pass[j] + (s.n_error[j] ? "*" : "");
  function tileName(a,b,j) {
    // Match the two visible values so voice-control users can name a tile.
    return `${tileScore(a,j)} ${tileScore(b,j)} · ${tasks[j]} · A ${a.n_pass[j]} of 5, ${a.n_error[j]} errors · B ${b.n_pass[j]} of 5, ${b.n_error[j]} errors`;
  }
  // The same words as in the name, with the task set apart.
  function readout(name) {
    const [task,...sides] = name.replace(/^\S+ \S+ · /, "").split(" · ");
    return [`<b>${esc(task)}</b>`,...sides.map(side => `<span class="nw">${side}</span>`)].join("<i> · </i>");
  }
  function tasksView(row,mode,focus,selectable=true) {
    const [a,b] = row.slice(0,2).map(id => byID.get(id));
    const ids = tasks.map((_,j) => j).filter(j => {
      if (mode==="changed") return a.n_pass[j]!==b.n_pass[j];
      if (mode==="errors") return a.n_error[j]+b.n_error[j]>0;
      if (mode==="mixed") return [a,b].some(s => s.n_pass[j]>0 && s.n_pass[j]<5-s.n_error[j]);
      return true;
    });
    const first = ids.includes(focus) ? focus : ids[0];
    const strip = j => [a,b].map(s =>
      `<span class="n${s.n_pass[j]}">${tileScore(s,j)}</span>`).join(" ");
    const squares = ids.map(j => `<button type="button" data-task="${j}" aria-label="${esc(tileName(a,b,j))}"
      aria-pressed="${first===j}" tabindex="${first===j ? 0 : -1}"${selectable ? "" : " disabled"}>${strip(j)}</button>`).join("");
    return `<div class="matrix" role="group" aria-label="Paired scores. Use arrow keys to inspect tasks.">${squares}</div>
      <div id="taskReadout" role="status">${first==null ? "No tasks match this filter." : readout(tileName(a,b,first))}</div>
      <details><summary>View ${ids.length} tasks in a table</summary>
      <div class="raw" tabindex="0" role="region" aria-label="Task counts">
      <table><caption>Each submission has five attempts per task.</caption>
      <thead><tr><th>Task</th><th>A passes</th><th>B passes</th><th>A errors</th><th>B errors</th></tr></thead>
      <tbody>${ids.map(j => `<tr><th scope="row">${esc(tasks[j])}</th><td>${a.n_pass[j]}</td><td>${b.n_pass[j]}</td><td>${a.n_error[j]}</td><td>${b.n_error[j]}</td></tr>`).join("")}</tbody></table></div></details>`;
  }
  function rounds() {
    const missing = structure.errors_by_round;
    const ceiling = Math.ceil(Math.max(...missing)/50)*50;
    return `<table class="rounds"><caption>${digits(submissions.length*tasks.length)} trials at each attempt number</caption>
      <thead><tr><th>Attempt</th><th>Missing grades</th><th>Graded pass rate</th></tr></thead>
      <tbody>${missing.map((n,j) => `<tr><th scope="row">${j+1}</th>
        <td><div><span aria-hidden="true"><i style="width:${100*n/ceiling}%"></i></span>${n}</div></td>
        <td>${pct(structure.mean_graded_rates[j],1)}</td></tr>`).join("")}</tbody></table>`;
  }
  const testNames = {round:"Pass counts by attempt",graded:"Graded rates by attempt",lag:"Consecutive outcomes",timeout:"Consecutive timeouts"};
  function diagnostics(field) {
    const mode = {global_holm:"Holm across all tests",holm:"Holm within each diagnostic",nominal:"Unadjusted"};
    return `<table id="testTable"><caption>${mode[field]} · 5% threshold</caption>
      <thead><tr><th>Diagnostic</th><th>Signals / tested</th></tr></thead>
      <tbody>${Object.entries(testNames).map(([key,title]) => {
        const t = tests[key];
        return `<tr><th scope="row">${title}</th><td>${t[field]} / ${t.n}</td></tr>`;
      }).join("")}</tbody></table>`;
  }
  function replay(row,i,limit,split,reverse=false) {
    const direction = reverse ? 4 : 3;
    const state = ([code,round]) => round>limit ? 2 : code;
    const outcomes = verdicts.map((_,c) => pairs.filter(x => state(x[direction][i])===c).length);
    const [code,round] = row[direction][i];
    const value = verdicts[state([code,round])];
    const totals = verdicts.map(v => aa[split][margin(i)][treatment(i)][v]);
    const block = (label,n,values) => `<div class="counts"><h3>${label}</h3>${values.map((x,k) => `<div><b>${answer[verdicts[k]]}</b><span>${digits(x)} / ${digits(n)}</span><span>${pct(x,n)}</span></div>`).join("")}</div>`;
    return `<p class="conclusion">From ${reverse ? "B to A" : "A to B"}: <strong data-answer="${value}">${answer[value]}</strong>
      ${limit<round ? "through round "+limit : "at round "+round} · ${178*Math.min(limit,round)} replayed attempts.</p>
      <div class="two">${block("All pairs · up to "+limit+" rounds",pairs.length,outcomes)}
      ${block("A/A · two rounds",submissions.length,totals)}</div>
      <p>Comparing each submission with itself produced <strong>${totals[1]} “stop” answers</strong> and <strong>${totals[3]} errors</strong> across ${submissions.length} replays. An apparent regression could reflect timing or drift. These replays cannot measure a guaranteed false-alarm rate.</p>
      ${i%2 ? '<p class="warning">Sensitivity only. The error cutoff is disabled. Missing outcomes still count against each decision. The CLI would refuse these plans.</p>' : ""}
      ${i>=4 ? '<p class="warning">The two-round A/A replay at a two-point margin uses the statistical kernel alone. The CLI would refuse this plan.</p>' : ""}`;
  }
  return {esc,label,options,order,initial,filter,histogram,bandLabel,compare,readout,tasksView,rounds,diagnostics,replay};
}
