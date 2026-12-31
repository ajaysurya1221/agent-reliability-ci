// Independent checks for the claims a visitor sees in the release bundle.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import test from "node:test";
import {runInNewContext} from "node:vm";
import {build, fixture} from "../build.mjs";

const read = file => readFileSync(new URL("../" + file, import.meta.url), "utf8");
const {compute, quick} = runInNewContext(read("switch-math.js") + "\nSwitchMath");

test("the demo represents feasible preassigned outcomes at every slider position", () => {
  // Cells ordered both, current alone, replacement alone, neither.
  const faq = [75600,400,800,3200], billing = [18400,600,200,800];
  for (let t=0; t<=200; t++) {
    const shifted = [200-t,t,0,0];
    assert.ok(shifted.every((x,i) => x<=faq[i] && x<=billing[i]));
    const total = (outcomes, useNew) => outcomes[0] + outcomes[1] - useNew[1] + useNew[2];
    const faqs = total(faq,faq.map((x,i)=>x-shifted[i]));
    const bills = total(billing,shifted);
    assert.deepEqual([faqs,bills,faqs+bills],[76400+t,19000-t,95400]);
  }
});

test("Compare shows the difference between one miss and none at the import limit", () => {
  const line = read("app.js").split("\n").find(line => line.includes("const percent ="));
  const format = runInNewContext(line + "\npercent");
  assert.deepEqual([0,1,99999,100000].map(n=>format(n/100000)),["0%","0.001%","99.999%","100%"]);
  // Few runs do not carry three decimals.
  assert.deepEqual([format(1/3,3),format(388/445,445),format(1/3,900),format(.5,2)],["33.3%","87.2%","33.33%","50%"]);
});

test("a field understands the common spellings of a number", () => {
  const {tidy} = runInNewContext(read("fields.js") + "\nArciFields", {});
  const told = {"1,000":"1000", "12,345,678.5":"12345678.5", "1,5":"1.5", "0,05":"0.05", "85%":"85", "85 %":"85", "$2":"2", "€ 1,000":"1000", " 7 ":"7", "3,":"3",
    "1.5":"1.5", "":"", "-4":"-4", "1e3":"1e3", "1,00,000":"1,00,000", "ten":"ten"};
  for (const [typed, meant] of Object.entries(told)) assert.equal(tidy(typed), meant, typed);
});

test("all 201 allocations preserve successes and inference spend, but change recovery costs", () => {
  for (let t = 0; t <= 200; t++) {
    const groups = [
      {volume:80000, trials:80000, oldPass:76000, newPass:76400+t, failure:10, critical:false},
      {volume:20000, trials:20000, oldPass:19000, newPass:19000-t, failure:500, critical:false},
    ];
    const s = compute({current:"2", candidate:"1.20", groups});
    // Direct counts and bills, independent of the worksheet's rate arithmetic.
    const cost = 120000 + 10 * (3600 - t) + 500 * (1000 + t);
    assert.deepEqual([s.oldRate,s.newRate,s.gross,s.oldTotal,s.newTotal,s.net],
      [95,95.4,80000,740000,cost,84000 - 490*t], "base case at " + t);
    assert.deepEqual([s.lowNet,s.highNet], [82000 - 745*t,86000 - 235*t], "stress at " + t);
    assert.equal(s.lowNet < 0, t >= 111);
    assert.equal(s.net < 0, t >= 172);
  }
});

test("quick estimates separate an exact tie from the first whole extra failure that loses money", () => {
  for (const volume of [1, 3, 100, 100000, 1000000000]) {
    for (const cents of [1, 10, 25, 99, 100, 101, 5000]) {
      const r = quick({volume, current:"1.10", candidate:".10", failure:cents / 100});
      const saved = volume * 100;
      const first = Math.floor(saved / cents) + 1;
      assert.equal(r.discount, volume);
      assert.equal(r.positive, true);
      assert.equal(r.first, first <= volume ? first : null);
      assert.equal(r.tie, saved % cents === 0 && saved / cents <= volume ? saved / cents : null);
    }
  }
});

test("the public report reconciles all 445 pairs and a hypothetical regrade leaves the veto intact", () => {
  const {comparison:c, decision} = fixture();
  const task = c.tasks.find(t => t.id === "account-restore");
  const groups = [
    {volume:44000, trials:c.pairs-c.roundCount, oldPass:c.oldPass-task.oldPass,
      newPass:c.newPass-task.newPass, failure:10, critical:false},
    {volume:1000, trials:c.roundCount, oldPass:task.oldPass, newPass:task.newPass,
      failure:70, critical:true},
  ];
  const s = compute({current:2, candidate:1, groups});
  assert.deepEqual([s.net,s.critical,s.pivot.index,s.pivot.price], [6000,true,1,80]);
  const edit = s.edits[0];
  assert.deepEqual([edit.index,edit.arm,edit.before,edit.after,edit.delta,edit.net,edit.critical],
    [1,"old",3,4,-14000,-8000,true]);
  assert.equal(task.oldPass, 3);
  assert.equal(decision.history.at(-1).round, 2);
});

test("single-grade advice agrees with exhaustive rescoring, including ties and multiple vetoes", () => {
  // Recompute the whole bill for each possible edit. Integral per-grade impact
  // ensures a zero here is an exact tie. Enumeration order resolves ties.
  const counts = n => Array.from({length:n+1}, (_,i) => i);
  for (const price of [2,3]) {
    const net = ([a,b,c,d]) => 100 + 100*(b-a) + 50*price*(d-c);
    const veto = ([,b,,d]) => b < 3 || d < 2;
    for (const a of counts(3)) for (const b of counts(3)) {
      for (const c of counts(2)) for (const d of counts(2)) {
        const groups = [
          {volume:300, trials:3, oldPass:a, newPass:b, failure:1, critical:true},
          {volume:100, trials:2, oldPass:c, newPass:d, failure:price, critical:true},
        ];
        const s = compute({current:"1.25", candidate:1, groups});
        const values = [a,b,c,d], base = net(values);
        assert.deepEqual([s.net,s.critical], [base,veto(values)]);
        const edits = [];
        for (const [i,before] of values.entries()) {
          const index = Math.floor(i/2), arm = i%2 ? "new" : "old";
          for (const after of [before-1,before+1]) {
            if (after < 0 || after > groups[index].trials) continue;
            const changed = values.with(i,after), amount = net(changed);
            edits.push({index,arm,before,after,net:amount,critical:veto(changed),reversal:base*amount < 0});
          }
        }
        const directions = base === 0 ? [-1,1] : [-Math.sign(base)];
        const wanted = directions.flatMap(direction => edits.filter(e => Math.sign(e.net-base) === direction)
          .sort((x,y) => direction*(y.net-x.net)).slice(0,1));
        const actual = Array.from(s.edits, ({index,arm,before,after,net,critical,reversal}) =>
          ({index,arm,before,after,net,critical,reversal}));
        assert.deepEqual(actual, wanted, JSON.stringify(groups));
      }
    }
  }
});

test("all public builds and guides keep service pricing out of the free review", () => {
  // Model costs and the worked examples are still essential inputs and outputs.
  // Check the old service prices and sales instructions, not all currency values.
  const price = /[₹$]\s*(?:4,?500|18,?500|31,?500)\b|(?:US)?\$\s*(?:49|200|339|539)\b(?!,\d)|(?:review|implementation)(?: costs)?\s*[·:–-]?\s*[₹$]50,?000\b/i;
  const sales = /request(?:Money|Tier)|quote currency|private (?:quote|invoice)|after payment|how to pay|pay privately|review fees?|prior fees|comprehensive (?:release )?review|optional CI implementation/i;
  function check(text, name) {
    const stale = text.match(price) || text.match(sales);
    assert.ok(!stale, name + " contains old offer wording " + stale?.[0]);
  }
  for (const mode of ["compare","switch","site"]) {
    const html = build(mode);
    check(html, mode);
    const dialog = html.match(/<dialog id="review"[\s\S]+?<\/dialog>/)?.[0] || "";
    assert.match(dialog, /\bfree\b[^<]{0,50}\breview/i, mode);
    assert.match(dialog, /\b(?:ten|10)\b/i, mode);
    assert.match(dialog, /\b48 hours\b/i, mode);
    assert.match(dialog, /\$6,000/, "Retain the sample scenario");
  }
  for (const file of ["../README.md","README.md","space.md","../docs/compare/review.md","../docs/compare/sample.md"]) {
    check(read(file), file);
  }
});

test("the Switch site is self-contained and blocks automatic submissions", () => {
  const html = build("site");
  for (const page of [html,build("switch"),build()]) {
    assert.ok(!/\{\{[A-Z]+\}\}/.test(page), "Unfilled template tag in a static page");
  }
  const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)];
  assert.equal(scripts.length, 1);
  const script = scripts[0][1];
  const hash = createHash("sha256").update(script).digest("base64");
  for (const directive of ["script-src 'sha256-" + hash + "'", "connect-src 'none'", "form-action 'none'"]) {
    assert.ok(html.includes(directive), directive);
  }
  assert.ok(html.includes('<meta name="referrer" content="no-referrer">'));
  assert.ok(!/<(?:iframe|embed|object)\b|<script\b[^>]*\bsrc=/i.test(html), "Unexpected embedded content");
  const forbidden = /\b(?:fetch|XMLHttpRequest|sendBeacon|WebSocket|localStorage|sessionStorage|indexedDB|innerHTML|outerHTML|insertAdjacentHTML|document\.write)\b/;
  assert.ok(!forbidden.test(script), "Unexpected network, storage or markup API");
  const ids = [...html.split("<script>")[0].matchAll(/\bid="([^"]+)"/g)].map(m => m[1]);
  assert.equal(ids.length, new Set(ids).size);
  assert.ok(ids.includes("landing") && ids.includes("switch"));
});
