// Reuse the staged calculator's existing headless driver. All pages load from
// disk and all HTTP(S) requests are blocked. No server or model API is needed.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
import {build} from "./build.mjs";
import {checkAnswer} from "./tests/answer-checks.mjs";

assert(process.argv[2], "Usage: node compare/browser-checks.mjs <staged directory>");
const file = path => pathToFileURL(resolve(process.argv[2], path));
const driver = file("pages/dev/cdp.mjs");
const digest = url => createHash("sha256").update(readFileSync(url)).digest("hex");
assert.equal(digest(driver), "9a18ae3d3f1d55be910f938e1686b59ccbe8bdd1705876911dee122ade573120");
const {launchChrome} = await import(driver.href);
const index = file("space/index.html");
assert.equal(digest(index), digest(file("pages/compare/index.html")));
assert.ok(readFileSync(index, "utf8") === build(), "Stage the current public page before testing");

async function investigationJourney(page) {
  await page.goto(file("site/index.html").href);
  await page.emulate({reducedMotion:"reduce"});
  const read = id => page.evaluate(id => document.getElementById(id).textContent, id);
  const click = selector => page.evaluate(s => document.querySelector(s).click(), selector);
  const edit = values => page.evaluate(values => {
    for (const [id,value] of Object.entries(values)) {
      const e = document.getElementById(id);
      e.value = value;
      e.dispatchEvent(new Event(e.tagName === "SELECT" ? "change" : "input", {bubbles:true}));
    }
  }, values);
  await page.click("#explore");
  assert.equal(await page.evaluate(() => document.activeElement.id), "investigation");
  assert.deepEqual(await page.evaluate(() => Array.from(document.querySelectorAll("#invRows bdi"), b => b.textContent)),
    ["account-restore", "billing-receipt", "cancel-order"]);
  assert.match(await read("invNote"), /9 of 20/);
  assert.match(await read("invRows"), /Required workflow/);
  await page.evaluate(() => document.querySelector("#invRows button").focus());
  await page.key("Enter");
  assert.equal(await page.evaluate(() => document.querySelectorAll("#trialDetail tbody tr").length), 5);
  await page.key("Escape");
  await click("#invList");
  assert.equal(await page.evaluate(() => document.querySelectorAll("#invRows tr").length),15);
  await click("#invList");
  await click("#contrast > summary");
  assert.match(await read("contrast"), /8\/12/);
  for (const width of [320,390,768,1280]) {
    await page.setViewport({width, height:844, mobile:width < 600});
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await click("#invPlan");
    await edit({"rk-cost":"3","rk-overhead":"2","rk-budget":"3000"});
    assert.match(await read("rk-money"), /2,959.*2,959.*\n.*same amount/);
    await edit({"rk-overhead":"3"});
    assert.match(await read("rk-money"), /2,970.*within budget.*3,228.*over budget.*\n.*258 more/);
    await edit({"rk-baseline":"90","rk-candidate":"80","rk-agreement":"88"});
    assert.match(await read("rk-command"), /--tasks 3 .*--agreement 22\/25.*--max-rounds 134/);
    await click("#rk-preview");
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth &&
      document.activeElement.id === "rk-report"), "Recheck layout and preview focus at " + width);
    assert.match(await read("rk-report"), /Selected tasks: 3\n- Maximum command launches: 269\n- Maximum task executions: 807/);
    await click("#rk-preview");
    await click("#rk-back");
  }
  assert.equal(await read("rk-all-runs"), "979");
  assert.match(await read("rk-delta"), /17.6% fewer.*258 more/);
  await click("#invPlan");
  await edit({"rk-rule":"interval"});
  assert.equal(await read("rk-command"), "");
  await edit({"rk-differ":"10"});
  assert.match(await read("rk-command"), /--rule interval --tasks 3 .*--differ 1\/10 /);
  await click("#rk-preview");
  await click("#rk-back");
  await click("#invList");
  await click("#invRows input");
  await click("#invRows tr:nth-child(4) input");
  assert.equal(await read("invCount"), "3 tasks selected");
  assert(await page.evaluate(() => !document.querySelector("#rk-differ").value &&
    document.querySelector("#rk-cost").value === "3" && document.querySelector("#rk-export").hidden));
  assert.equal(await read("rk-command"), "");
  assert.equal(await read("rk-report"), "");

  await click("#overview [data-action=import]");
  await click("#onboarding > summary");
  for (const [format,pattern] of [["prompts",/--prompt 1/], ["providers",/--provider new/],
    ["separate",/promptfoo old.json/], ["inspect",/--score match/], ["harbor",/harbor jobs/], ["junit",/arci verdict-rule/]]) {
    await edit({"on-source":format});
    assert.match(await read("commands"), pattern);
  }
  const open = bad => page.evaluate(async bad => {
    const row = (i, outcome) => JSON.stringify({task_id:"private-canary-" + String(i).padStart(2,"0"), outcome});
    for (const key of ["oldFile","newFile"]) {
      const data = Array.from({length:31}, (_,i) => row(i,key === "oldFile" && i ? "pass" : "fail")).join("\n");
      const dt = new DataTransfer();
      dt.items.add(new File([bad ? "malformed" : data],"confidential-canary.jsonl"));
      const field = document.getElementById(key);
      field.files = dt.files;
      field.dispatchEvent(new Event("change"));
    }
    await document.querySelector("#openFile").onclick();
  }, bad);
  await open(false);
  assert.match(await read("invCount"), /^0 tasks/);
  assert.equal(await page.evaluate(() => document.querySelectorAll("#invRows tr").length),5);
  await click("#invList");
  await click("#invNext");
  await click("#invSelect");
  assert.equal(await read("invCount"), "6 tasks selected");
  await click("#invPrev");
  await click("#invRows input");
  await click("#filters [data-filter=same]");
  assert.equal(await read("invCount"), "7 tasks selected");
  await click("#priceDemo");
  await click("#sw-add");
  await page.evaluate(() => {
    const group = document.querySelector("#sw-mapping select");
    group.value = "1";
    group.dispatchEvent(new Event("change", {bubbles:true}));
    document.querySelectorAll("#sw-rows [data-field=critical]")[1].click();
  });
  await click("#home");
  assert.match(await read("invRows"), /^private-canary-00.*Required workflow/);
  await click("#priceDemo");
  await edit({"sw-source":"blank"});
  await click("#home");
  assert.doesNotMatch(await read("invRows"), /Required workflow/);
  assert.equal(await read("invCount"), "7 tasks selected");
  await click("#overview [data-action=import]");
  await open(true);
  assert(await read("importError"));
  await page.key("Escape");
  await click("#invPlan");
  await edit({"rk-cost":"12.765432","rk-candidate":"80","rk-baseline":"90"});
  await click("#rk-preview");
  const result = await page.evaluate(async () => {
    let filename, report;
    const old = HTMLAnchorElement.prototype.click;
    const create = URL.createObjectURL;
    try {
      URL.createObjectURL = blob => { report = blob.text(); return create.call(URL, blob); };
      HTMLAnchorElement.prototype.click = function () { filename = this.download; };
      document.querySelector("#rk-download").click();
      return [filename, await report, document.querySelector("#rk-report").textContent,
        document.querySelector("#rk-command").textContent, history.state, location.href,
        document.title, ...Array.from(document.links, a => a.href)];
    } finally {
      HTMLAnchorElement.prototype.click = old;
      URL.createObjectURL = create;
    }
  });
  assert.equal(result[0], "arci-investigation.md");
  assert.equal(result[1],result[2]);
  assert.match(result[1], /Selected tasks: 7/);
  assert.match(result[3], /--tasks 7 /);
  assert.equal(result[4], null);
  assert.doesNotMatch(JSON.stringify(result), /canary|12\.765432/);
  await click("#rk-back");
  await click("#invClear");
  assert.equal(await read("rk-report"), "");
  await click("#invSelect");
  await page.goto("about:blank");
  await page.goto(file("site/index.html").href);
  assert.equal(await read("invCount"), "3 tasks selected");
  assert.doesNotMatch(await read("invRows"), /canary/);
  console.log("PASS investigation, keyboard, mobile, costs, re-selection, workflow veto, private export and new session");
}

async function siteJourney(page) {
  const site = file("site/index.html");
  assert.ok(readFileSync(site, "utf8") === build("site"), "Restage the ARCI site");
  await page.emulate({reducedMotion:"reduce"});
  for (const section of ["switch","plan"]) {
    const target = file("site/" + section + "/index.html");
    assert.equal(digest(target), createHash("sha256").update(build("site-" + section)).digest("hex"));
    await page.goto(target.href);
    assert.equal(await page.evaluate(() => document.querySelector("nav [aria-current]").dataset.view),section);
  }
  await page.goto(site.href);
  await page.evaluate(async () => { await document.fonts.ready; });
  for (const width of [320,390,768,1280,1440]) {
    await page.setViewport({width, height:844, mobile:width < 600});
    for (const key of ["overview","switch","plan"]) {
      await page.click("nav [data-view=" + key + "]");
      assert(await page.evaluate(key => document.documentElement.scrollWidth <= innerWidth &&
        document.querySelector("nav [aria-current]").dataset.view === key &&
        document.getElementById(key).getBoundingClientRect().height > 0,key), key + " at " + width + "px");
    }
    await page.click("nav [data-view=switch]");
    await page.click("[data-story=experiment]");
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth &&
      document.querySelector("#landing").getBoundingClientRect().height > 0 &&
      document.querySelector("#landing").innerText.includes("98,000")), "Landing page at " + width + "px");
    assert(await page.evaluate(() => {
      const digits = document.createRange();
      digits.selectNodeContents(document.querySelector("#shift"));
      return digits.getClientRects().length === 1;
    }), "Keep the slider value on one line at " + width + "px");
  }
  assert.equal(await page.evaluate(() => document.querySelector("#mix").value), "200");
  const pdf = await page.send("Page.printToPDF", {printBackground:true});
  assert.equal(Buffer.from(pdf.data,"base64").toString("latin1").match(/\/Type\s*\/Page\b/g)?.length,1);
  const enquire = await page.evaluate(() => {
    const a = document.querySelector("#enquire");
    return [a.href,a.referrerPolicy,a.rel,a.href === document.querySelector("#review a.btn.primary").href];
  });
  assert.match(enquire[0], /^https:\/\/docs\.google\.com\/forms\/d\/e\/[\w-]+\/viewform$/);
  assert.deepEqual(enquire.slice(1),["no-referrer","noopener noreferrer",true]);
  assert.match(await page.evaluate(() => document.querySelector("#enquire").innerText), /request a free review/i);
  assert.match(await page.evaluate(() => document.querySelector("#written").innerText), /\b(?:10|ten)\b/i);
  await page.evaluate(() => document.querySelector("#mix").focus());
  await page.key("ArrowLeft");
  assert.equal(await page.evaluate(() => document.querySelector("#mix").value), "199");
  const sweep = await page.evaluate(() => {
    const mix = document.querySelector("#mix");
    const amount = id => Number(document.getElementById(id).textContent.replaceAll("−","-").replace(/[^0-9.-]/g,""));
    return Array.from({length:201}, (_,t) => {
      mix.value = t;
      mix.dispatchEvent(new Event("input", {bubbles:true}));
      return [amount("delta"),amount("saving")];
    });
  });
  for (const [t,values] of sweep.entries()) {
    assert.deepEqual(values,[490*t,84000-490*t], "Displayed monthly costs at " + t);
  }
  const values = {volume:"543217", current:"2.25", candidate:"1.25", failure:"50", unit:"USD"};
  const result = await page.evaluate(values => {
    for (const [key,value] of Object.entries(values)) {
      const input = document.getElementById("q-" + key);
      input.value = value;
      input.dispatchEvent(new Event(input.tagName === "SELECT" ? "change" : "input", {bubbles:true}));
    }
    return document.querySelector("#q-result").textContent;
  },values);
  assert.match(result, /10,?865/);
  await page.click("#worksheet");
  assert.deepEqual(await page.evaluate(() => {
    const val = id => document.querySelector(id).value;
    return [document.querySelector("#switch").getBoundingClientRect().height > 0,
      document.querySelector("#landing").getBoundingClientRect().height,
      val("#sw-rows [data-field=volume]"), val("#sw-current"), val("#sw-candidate"),
      val("#sw-rows [data-field=failure]"), val("#sw-unit"), document.querySelector("#sw-result").classList.contains("sw-wait")];
  }), [true,0,...Object.values(values),true]);
  const cleanLinks = () => page.evaluate(() => ![location.href,...Array.from(document.links, a => a.href)]
    .some(url => url.includes("543217")));
  assert(await cleanLinks(), "Private volume in link");
  await page.click("#home");
  assert(await page.evaluate(() => !document.querySelector("#overview").hidden));
  await page.click("nav [data-view=switch]");
  assert.equal(await page.evaluate(() => document.querySelector("#sw-rows [data-field=volume]").value), "543217");
  await page.click("#sw-reset");
  assert(await page.evaluate(() => ![...document.querySelectorAll("input")].some(input => input.value === "543217")));
  assert(await cleanLinks());
  await page.emulate({reducedMotion:"no-preference"});
  console.log("PASS landing page, keyboard, 201 displayed prices, private handoff and reset");
}

async function sessionJourney(page) {
  const step = direction => page.evaluate(direction => new Promise(resolve => {
    window.addEventListener("popstate", () => resolve(document.querySelector("nav [aria-current]").dataset.view), {once:true});
    history[direction]();
  }), direction);
  await page.goto("about:blank");
  await page.goto(file("site/index.html").href);
  await page.click("#priceDemo");
  assert.match(await page.evaluate(() => document.querySelector("#sw-advice").textContent), /0\/5.*account-restore.*3\/5/);
  await page.click("#sw-inspect");
  assert.equal(await page.evaluate(() => document.querySelector("#taskName").textContent),"account-restore");
  await page.key("Escape");
  await page.click("[data-story=quick]");
  await page.evaluate(() => { document.querySelector("#q-volume").value = "654321"; });
  await page.click("#siteImport");
  await page.key("Escape");
  await page.click("[data-story=quick]");
  assert.equal(await page.evaluate(() => document.querySelector("#q-volume").value),"654321");
  await page.click("#home");
  await page.click("#overview [data-action=import]");
  await page.evaluate(async () => {
    for (const [id,outcome] of [["oldFile","pass"],["newFile","fail"]]) {
      const files = new DataTransfer();
      files.items.add(new File([JSON.stringify({task_id:"history-canary",outcome})],"canary.jsonl"));
      const field = document.getElementById(id);
      field.files = files.files;
      field.dispatchEvent(new Event("change"));
    }
    await document.querySelector("#openFile").onclick();
  });
  await page.click("#priceDemo");
  await page.evaluate(() => {
    const field = document.querySelector("#sw-current");
    field.value = "3.89123";
    field.dispatchEvent(new Event("input"));
  });
  await page.click("nav [data-view=plan]");
  await page.evaluate(() => {
    const field = document.querySelector("#plan-differ");
    field.value = "7.6543";
    field.dispatchEvent(new Event("input"));
  });
  assert.equal(await step("back"),"switch");
  assert.equal(await step("forward"),"plan");
  await page.click("#home");
  assert.equal(await page.evaluate(() => document.querySelector("button.taskRow .id").textContent),"history-canary");
  await page.click("nav [data-view=switch]");
  assert.deepEqual(await page.evaluate(() => ["sw-source","sw-current","plan-tasks","plan-differ"].map(id =>
    document.getElementById(id).value)),["runs","3.89123","1","7.6543"]);
  assert.doesNotMatch(await page.evaluate(() => JSON.stringify([location.href,history.state,document.title,
    ...Array.from(document.links,a => a.href)])), /canary|3\.89123|7\.6543|654321/);
  await page.click("#local [data-action=demo]");
  assert.doesNotMatch(await page.evaluate(() => document.body.textContent +
    Array.from(document.querySelectorAll("input"),field => field.value).join(" ")), /history-canary|3\.89123|7\.6543|654321/);
  console.log("PASS in-tab history, task inspection, cancelled import, private planning, clearing and source continuity");
}

async function worksheetChecks(page) {
  const edit = (fields) => page.evaluate(fields => {
    for (const [selector,value] of Object.entries(fields)) {
      const field = document.querySelector(selector);
      if (field.type === "checkbox") field.checked = value;
      else field.value = value;
      field.dispatchEvent(new Event(field.tagName === "SELECT" ? "change" : "input", {bubbles:true}));
    }
  }, fields);
  const result = async id => page.evaluate(id => document.getElementById("sw-" + id).innerText, id);
  await edit({"#sw-source":"blank","#sw-current":"2","#sw-candidate":"1",
    "#sw-rows [data-field=volume]":"1000000000","#sw-rows [data-field=failure]":"500",
    "#sw-rows [data-field=oldRate]":"100","#sw-rows [data-field=newRate]":"99.99999",
    "#sw-rows [data-field=critical]":true});
  assert.match(await result("title"), /Hold/i);
  assert.doesNotMatch(await result("weight"), /100%\s*→\s*100%/);
  assert.match(await result("rows"), /100 extra/);
  await edit({"#sw-rows [data-field=critical]":false, "#sw-rows [data-field=oldRate]":"0",
    "#sw-rows [data-field=newRate]":"0"});
  assert.match(await result("title"), /Hold/i);
  assert.match(await result("answer"), /^Hold the switch\s+Neither model succeeds on any case\./);
  await edit({"#sw-source":"counts","#sw-current":"2","#sw-candidate":"1",
    "#sw-rows [data-field=current]":"1.50","#sw-rows [data-field=candidate]":"1.25",
    "#sw-rows [data-field=volume]":"1000","#sw-rows [data-field=failure]":"50",
    "#sw-rows [data-field=trials]":"5","#sw-rows [data-field=oldPass]":"4",
    "#sw-rows [data-field=newPass]":"4","#sw-overhead":"50","#sw-months":"5","#sw-setup":"250"});
  assert.match(await result("balance"), /150\b/);
  assert.match(await result("sensitivity"), /10,?000/);
  await edit({"#sw-rows [data-field=newPass]":"6"});
  // Six passes in five trials: the answer goes, in place, and the field itself says what is wrong.
  assert(await page.evaluate(() => {
    const field = document.querySelector("#sw-rows [data-field=newPass]"), note = document.getElementById(field.getAttribute("aria-describedby"));
    return document.querySelector("#sw-result").classList.contains("sw-wait") && document.querySelector("#sw-export").hidden &&
      document.querySelector("#sw-title").textContent === "No answer yet" && document.querySelector("#sw-net").textContent === "" &&
      field.getAttribute("aria-invalid") === "true" && note.checkVisibility() && /^Use .*5/.test(note.textContent) &&
      document.querySelectorAll("#switch [aria-invalid=true]").length === 1 && !document.querySelector("#briefPreview").textContent;
  }));
  // An empty field only waits. Nothing is red before the reader has typed.
  await edit({"#sw-source":"blank"});
  await page.click("#sw-reset");
  assert(await page.evaluate(() => !document.querySelector("#switch [aria-invalid=true]") &&
    ![...document.querySelectorAll("#switch .wrong")].some(note => note.checkVisibility()) &&
    /^Still needed: the current price, /.test(document.querySelector("#sw-advice").textContent)));
  console.log("PASS exact displayed rates, zero-success hold, overrides, migration costs and count validation");
}

async function switchExamples(page) {
  const standalone = file("offline/ARCI-Switch.html");
  assert.ok(readFileSync(standalone, "utf8") === build("switch"));
  await page.goto(standalone.href);
  assert.equal(await page.evaluate(() => document.querySelector("nav [aria-current]").dataset.view),"switch");
  await page.goto("about:blank");
  // Navigate from a different document so the initial fragment is read on boot.
  await page.goto(index.href + "#switch");
  await page.evaluate(async () => { await document.fonts.ready; });
  assert.deepEqual(await page.evaluate(() => [
    document.querySelector("#switch").hidden, document.querySelector("#sw-source").value
  ]), [false,"runs"]);
  assert.match(await page.evaluate(() => document.querySelector("#sw-net").innerText), /save \$6,000 a month/);
  await page.evaluate(() => {
    const source = document.querySelector("#sw-source");
    source.value = "support";
    source.dispatchEvent(new Event("change"));
  });
  const title = () => page.evaluate(() => document.querySelector("#sw-title").innerText);
  assert.match(await title(), /Hold/i);
  assert.match(await page.evaluate(() => document.querySelector("#sw-net").innerText), /cost \$96,000 more a month/);
  assert.match(await page.evaluate(() => document.querySelector("#sw-pivot").innerText), /\$260 per failure/);
  for (const width of [320,390,768,1280,1440]) {
    await page.setViewport({width,height:844});
    assert(await page.evaluate(() => {
      const total = document.querySelector("#sw-net").getBoundingClientRect();
      return document.documentElement.scrollWidth <= innerWidth && total.height > 0 &&
        total.top >= 0 && total.bottom <= innerHeight;
    }), "Switch first screen at " + width + "px");
  }
  await page.click("#planWorkflow");
  assert(await page.evaluate(() => !document.querySelector("#plan-workflow").hidden && !document.querySelector("#plan").hidden));
  const command = await page.evaluate(() => {
    const group = document.querySelector("#sw-group");
    group.value = "0";
    group.dispatchEvent(new Event("change", {bubbles:true}));
    for (const [key,value] of Object.entries({tasks:96, block:1, pass:2, loss:3, target:80, caps:"5,10,11", differ:10})) {
      const field = document.querySelector("#sw-" + key);
      field.value = value;
      field.dispatchEvent(new Event("input", {bubbles:true}));
    }
    return document.querySelector("#sw-plan .command code")?.textContent;
  });
  assert.equal(command, "arci plan change --rule interval --tasks 96 --max-rounds 5,10,11 " +
    "--differ 1/10 --loss 3/100 --block-above 1/100 --pass-below 1/50 --target-probability 4/5");
  const ci = await page.evaluate(() => {
    const cap = document.querySelector("#sw-cap");
    const empty = document.querySelector("#sw-step").textContent;
    cap.value = "11";
    cap.dispatchEvent(new Event("change"));
    document.querySelector("nav [data-view=switch]").click();
    document.querySelector("#sw-export").click();
    const report = document.querySelector("#briefPreview").textContent;
    document.querySelector("#brief").close();
    return {empty,report};
  });
  assert.equal(ci.empty, "");
  assert.match(ci.report, /max-rounds: '11'/);
  assert.match(ci.report, /block-above: '1\/100'/);
  const pdf = await page.send("Page.printToPDF");
  assert.ok(Buffer.from(pdf.data,"base64").length > 1000);
  assert.deepEqual(await page.evaluate(() => {
    const group = document.querySelector("#sw-group");
    group.value = "1"; // Billing breaks even at 0.2 points, below the interval grid.
    group.dispatchEvent(new Event("change", {bubbles:true}));
    return [document.querySelector("#sw-differ").value, !!document.querySelector("#sw-plan .command")];
  }),["",false]);
  const source = value => page.evaluate(value => {
    const field = document.querySelector("#sw-source");
    field.value = value;
    field.dispatchEvent(new Event("change", {bubbles:true}));
  },value);
  await source("invoices");
  assert.match(await title(), /Hold/i);
  assert.match(await page.evaluate(() => document.querySelector("#sw-answer").innerText), /^Hold the switch\s+Payment routing sometimes fails with the new model\.\s+This group must succeed/);
  assert(await page.evaluate(() => !!document.querySelector("#sw-rows [data-field=critical]:checked")));
  await source("coding");
  assert.match(await title(), /Test/i);
  assert.equal(await page.evaluate(() => document.querySelector("#sw-differ").value),"");
  await source("runs");
  assert.match(await title(), /Hold/i);
  assert.match(await page.evaluate(() => document.querySelector("#sw-net").innerText), /save \$6,000 a month/);
  assert.match(await page.evaluate(() => document.querySelector("#sw-pivot").innerText), /\$80 per failure/);
  assert.match(await page.evaluate(() => document.querySelector("#sw-sensitivity").innerText), /14,000/);
  assert.match(await page.evaluate(() => document.querySelector("#sw-range").innerText), /16,500.+28,500.+173,000.+167,000/);
  await page.evaluate(() => document.querySelector("#sw-assign").open = true);
  assert.equal(await page.evaluate(() => document.querySelectorAll("#sw-mapping select").length),12);
  await page.click("#sw-next");
  assert.match(await page.evaluate(() => document.querySelector("#sw-page").innerText), /13.+24 of 89/);
  await worksheetChecks(page);

  await page.goto("about:blank");
  await page.goto(index.href + "#review");
  assert(await page.evaluate(() => document.querySelector("#review").open && document.querySelector("#enquiry").open));
  const request = await page.evaluate(() => {
    const text = () => document.querySelector("#draft code").textContent;
    const drafts = [text()], choices = [];
    for (const id of ["requestKind","requestData","requestWindow","requestZone"]) {
      const field = document.getElementById(id);
      field.selectedIndex = 1;
      field.dispatchEvent(new Event("change", {bubbles:true}));
      drafts.push(text());
      choices.push(field.value);
    }
    return {drafts,choices,removed:!document.querySelector("#requestMoney,#requestTier")};
  });
  assert(request.removed, "No service tier or quote currency in the review form");
  assert.equal(new Set(request.drafts).size,request.choices.length + 1, "Each selection updates the local draft");
  for (const choice of request.choices) assert(choice && request.drafts.at(-1).includes(choice));
  for (const draft of request.drafts) {
    assert.match(draft,/\bfree\b/i);
    assert.doesNotMatch(draft,/quote|invoice|how to pay|USD|INR|₹|\$|96,000|arci plan change/i);
  }
  assert.equal(await page.evaluate(() => location.href),index.href + "#review");
  const denied = await page.evaluate(async () => {
    Object.defineProperty(navigator, "clipboard", {value:undefined, configurable:true});
    await document.querySelector("#draft button").onclick();
    return document.querySelector("#draft [role=status]").innerText;
  });
  assert.match(denied, /Not copied/);
  await page.goto("about:blank");
  console.log("PASS Switch layout, economics examples, fresh plan and free review draft");
}

async function switchImports(page) {
  // The preceding import had missing and errored pairs. Never price that subset.
  await page.click("nav [data-view=switch]");
  assert(await page.evaluate(() => document.querySelector("#sw-title").innerText === "No answer yet" &&
    /pairs are incomplete/.test(document.querySelector("#sw-advice").innerText) && document.querySelector("#sw-export").hidden &&
    document.querySelector("#sw-editor").hidden && document.querySelector("#sw-balance").textContent === "–"));

  await page.click("#switch [data-action=import]");
  await page.evaluate(async () => {
    const row = (id,outcome) => JSON.stringify({task_id:id + "-canary",outcome}) + "\n";
    for (const [id,data] of [["oldFile",row("a","pass")+row("b","fail")], ["newFile",row("a","fail")+row("b","pass")]]) {
      const files = new DataTransfer();
      files.items.add(new File([data],"file-canary.jsonl"));
      const field = document.getElementById(id);
      field.files = files.files;
      field.dispatchEvent(new Event("change"));
    }
    await document.querySelector("#openFile").onclick();
  });
  assert.deepEqual(await page.evaluate(() => [
    document.querySelector("#switch").hidden, document.querySelector("#sw-source").value,
    document.querySelector("#sw-differ").value
  ]),[false,"runs",""]);

  // The raw scores tie. Group A loses one task, B gains one of lower value.
  await page.evaluate(() => {
    const edit = (field,value) => {
      field.value = value;
      field.dispatchEvent(new Event(field.tagName === "SELECT" ? "change" : "input", {bubbles:true}));
    };
    document.querySelector("#sw-add").click();
    document.querySelector("#sw-assign").open = true;
    edit(document.querySelectorAll("#sw-mapping select")[1],"1");
    edit(document.querySelector("#sw-current"),"2");
    edit(document.querySelector("#sw-candidate"),"1");
    for (const i of [0,1]) {
      const field = name => document.querySelectorAll("#sw-rows [data-field=" + name + "]")[i];
      edit(field("name"),"group-canary-" + i);
      edit(field("volume"),"1000");
      edit(field("failure"),i ? "10" : "100");
    }
  });
  assert.match(await page.evaluate(() => document.querySelector("#sw-net").innerText), /88,000/);
  await page.click("#sw-export");
  assert(await page.evaluate(() => document.querySelector("#brief").open));
  const brief = await page.evaluate(async () => {
    // Inspect the actual download without writing anything to the user's disk.
    const create = URL.createObjectURL, click = HTMLAnchorElement.prototype.click;
    let content, filename;
    try {
      URL.createObjectURL = blob => { content = blob.text(); return create.call(URL,blob); };
      HTMLAnchorElement.prototype.click = function () { filename = this.download; };
      document.querySelector("#saveBrief").click();
      return {preview:document.querySelector("#briefPreview").textContent, markdown:await content, filename};
    } finally {
      URL.createObjectURL = create;
      HTMLAnchorElement.prototype.click = click;
    }
  });
  assert.match(brief.filename, /\.md$/);
  assert.match(brief.preview, /88,?000/);
  assert.match(brief.markdown, /88,?000/);
  assert.doesNotMatch(JSON.stringify(brief),/canary/i);
  assert.equal(await page.evaluate(() => location.href),index.href);
  await page.click("#brief [data-action=review]");
  assert(await page.evaluate(() => document.querySelector("#review").open &&
    !/canary|88,?000/.test(document.querySelector("#review").textContent)));
  await page.key("Escape");
  await page.send("Page.printToPDF");
  const printed = await page.evaluate(() => document.querySelector("#switchPrint").textContent);
  assert.match(printed, /88,?000/);
  assert.doesNotMatch(printed, /canary/i);
  await page.click("#local [data-action=demo]");
  assert(await page.evaluate(() => document.querySelector("#local").hidden &&
    !/canary|88,?000/.test(["switch","briefPreview","switchPrint"].map(id =>
      document.getElementById(id).textContent).join(" ")) &&
    ![...document.querySelectorAll("#switch input")].some(input => input.value.includes("canary"))));
  console.log("PASS Switch incomplete coverage, local grouping, redacted Markdown and cleanup");
}

const browser = await launchChrome();
try {
  const page = await browser.newPage();
  const requests = [];
  page.on("Network.requestWillBeSent", ({request}) => {
    if (/^https?:/.test(request.url)) requests.push(request.url);
  });
  await page.send("Network.setBlockedURLs", {urls:["http://*", "https://*"]});
  await page.goto(index.href);
  await page.evaluate(async () => { await document.fonts.ready; });
  for (const width of [320,390,768,1440]) {
    await page.setViewport({width, height:844});
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth &&
      document.querySelector("#legend").getBoundingClientRect().bottom -
        document.querySelector(".comparison").getBoundingClientRect().top < innerHeight &&
      document.querySelector("#cov-title").getBoundingClientRect().top < innerHeight));
  }
  assert.deepEqual(await page.evaluate(() => ["worse","better","same"].map(k =>
    document.querySelectorAll(".tile." + k).length)), [11,9,69]);
  await page.evaluate(() => document.querySelector(".tile").focus());
  await page.key("ArrowRight");
  await page.key("Enter");
  assert.equal(await page.evaluate(() => document.querySelector("#trialDetail tbody").rows.length),5);
  await page.key("Escape");
  await page.evaluate(() => document.querySelector("#explore").click());
  assert.equal(await page.evaluate(() => document.querySelectorAll("button.taskRow").length),20);
  await page.click("#replayLink");
  assert.match(await page.evaluate(() => document.querySelector("#readout").textContent), /178 pairs.+11 losses.+10 gains.+157 ties/);
  await page.click("#earlier");
  assert.match(await page.evaluate(() => document.querySelector("#readout").textContent), /Round 1 · Can’t tell yet/);
  console.log("PASS layouts, keyboard, 89 tasks, 20 changes and both recorded looks");

  const params = await page.evaluate(() => {
    document.querySelector("nav [data-view=plan]").click();
    for (const [key,value] of Object.entries({tasks:200,differ:5,loss:10,target:90})) {
      const field = document.querySelector("#plan-" + key);
      field.value = value;
      field.dispatchEvent(new Event("input"));
    }
    return new URL(document.querySelector("#plan-calculator").href).search;
  });
  assert.equal(params, "?tasks=200&differ=5&loss=10&target=90");
  // The Space runs in an iframe. GitHub refuses to render inside that frame.
  assert.deepEqual(await page.evaluate(() => [...document.links]
    .filter(a => /^https?:$/.test(a.protocol) &&
      (a.target !== "_blank" || !a.relList.contains("noopener") || !a.relList.contains("noreferrer")))
    .map(a => a.href)), [], "External links must leave the embedded comparison open");
  assert.equal(await page.evaluate(() => document.querySelector('a[href="#main"]').target), "");
  console.log("PASS external links open separately and in-page navigation stays local");
  for (const path of ["pages/index.html","site/plan/calculator/index.html"]) {
    await page.goto(file(path).href + params);
    assert.deepEqual(await page.evaluate(() => [
      document.querySelector("#bootFail").hidden,document.querySelector("#tasks").value,
      ...["differ","loss","target"].map(key => document.querySelector("input[name=" + key + "]:checked").value),
    ]),[true,"200","5","10","90"]);
  }
  console.log("PASS calculator handoff into both the verified original and the hosted calculator");
  await switchExamples(page);
  await page.goto(index.href);
  const result = await page.evaluate(async () => {
    const el = id => document.getElementById(id);
    const task = '<img src="https://example.invalid/canary">';
    const row = (id, outcome) => JSON.stringify({task_id:id, outcome}) + "\n";
    const select = (id, data) => {
      const files = new DataTransfer();
      files.items.add(new File([data],"private-canary.jsonl"));
      el(id).files = files.files;
      el(id).dispatchEvent(new Event("change"));
    };
    document.querySelector("#overview [data-action=import]").click();
    select("oldFile",row(task,"pass").repeat(2));
    select("newFile",row(task,"fail"));
    await el("openFile").onclick();
    const duplicate = el("importError").textContent;
    select("oldFile",row(task,"pass")+row("missing","pass")+row("error","error"));
    select("newFile",row(task,"fail")+row("error","fail"));
    await el("openFile").onclick();
    const incomplete = el("coverage").textContent;
    document.querySelector("nav [data-view=plan]").click();
    const tasks = el("plan-tasks").value;
    el("plan-example").click();
    if (el("plan-command").textContent || el("rk-command").textContent || !el("rk-work").hidden ||
      !el("invActions").hidden || !el("rk-empty").textContent.includes("Resolve")) throw Error("Incomplete recheck");
    return {
      duplicate, incomplete, tasks, link: el("plan-calculator").getAttribute("href"),
      injected: !!document.querySelector("img:not(.brand img)"), summary: el("printout").innerText,
      noPublicTools: el("publicTools").hidden, url: location.href,
      noVerdict: [...document.querySelectorAll("[data-view=replay]")].every(b => b.hidden)
    };
  });
  assert.match(result.duplicate,/a test appears twice/);
  assert.match(result.incomplete,/1 of 3 pairs/);
  assert.equal(result.tasks,"3");
  assert(result.noPublicTools && result.noVerdict && !result.injected && result.link === null);
  assert.equal(result.url,index.href);
  assert.doesNotMatch(result.summary,/canary|https?:/);
  assert.match(result.summary,/^ARCI · Comparison report\s*Can’t tell yet/);
  const pdf = await page.send("Page.printToPDF");
  assert.equal(Buffer.from(pdf.data,"base64").toString("latin1").match(/\/Type\s*\/Page\b/g)?.length,1);
  await switchImports(page);
  await page.goto(index.href);
  await checkAnswer(page);
  await investigationJourney(page);
  await siteJourney(page);
  await sessionJourney(page);
  assert.deepEqual(requests,[]);
  assert.deepEqual(page.consoleErrors(),[]);
  console.log("PASS private imports, redacted print page, no private URL state, no outbound requests");
} finally {
  await browser.close();
}
