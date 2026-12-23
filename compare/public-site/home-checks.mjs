// Tests the home page through the DOM and compares every drawn square with the recorded files.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";

const read = path => readFileSync(new URL(path, import.meta.url), "utf8").replaceAll("\r\n", "\n");
const conditions = ["clean", "tool_timeout", "tool_error_once", "empty_result"];
const requests = read("../../examples/langchain_quickstart/tasks.jsonl").trimEnd().split("\n").map(line => JSON.parse(line).input);

// Passes per task and condition, straight from the two published result files.
function recorded(run) {
  const totals = {};
  for (const [side, file] of [["0", "baseline"], ["1", "candidate"]]) {
    for (const row of read(`../../examples/outcomes/order-desk/run-${run}/${file}.csv`).trimEnd().split("\n").slice(1)) {
      const [id, outcome] = row.split(",");
      totals[side + "/" + id] = (totals[side + "/" + id] ?? 0) + (outcome === "pass" ? 1 : 0);
    }
  }
  return totals;
}
async function checkSquares(page, run) {
  const drawn = await page.evaluate(() => [...document.querySelectorAll("#pic .t")].flatMap(column =>
    [...column.children].map((square, row) => [column.parentNode.dataset.v, +column.dataset.t, row,
      square.classList.contains("x"), square.style.getPropertyValue("--p")])));
  assert.equal(drawn.length, 224); // both versions, and the larger copy of the part that broke
  const expected = recorded(run);
  for (const [side, task, row, failed, share] of drawn) {
    const key = side + "/desk-" + String(task + 1).padStart(2, "0") + "/" + conditions[row];
    assert.equal(run === 1 ? (failed ? 0 : 1) : Math.round(parseFloat(share) / 20), expected[key], "Wrong square for " + key);
  }
}
const visible = (page, selector) => page.evaluate(selector =>
  !!document.querySelector(selector)?.checkVisibility({visibilityProperty:true}), selector);
const text = (page, selector) => page.evaluate(selector => document.querySelector(selector).textContent.replace(/\s+/g, " ").trim(), selector);
const landed = (page, sign) => page.waitFor(sign => {
  const root = document.documentElement.classList;
  return !root.contains("arm") && !root.contains("land") && document.querySelector(sign).checkVisibility({visibilityProperty:true});
}, {args:[sign], timeoutMs:12000});

async function checkFirst(page) {
  assert.equal(await text(page, "#v1"), "STOP");
  assert(!await visible(page, "#v2") && !await visible(page, "#disc"));
  assert.deepEqual([await text(page, "#n0"), await text(page, "#n1")], ["96", "70"]);
  assert.match(await text(page, "#say"), /27 fewer passes in 100\. The allowed drop was 10\./);
  await checkSquares(page, 1);
}
async function checkFollowUp(page) {
  assert.equal(await text(page, "#v2"), "NOT ENOUGH EVIDENCE YET");
  assert(!await visible(page, "#v1"));
  assert.deepEqual([await text(page, "#n0"), await text(page, "#n1")], ["480", "428"]);
  assert.match(await text(page, "#say"), /10\.8 fewer passes in 100\..*Too close to call/);
  await checkSquares(page, 2);
}

export async function checkHome(page, origin, width) {
  const phone = width < 700, moving = [1440, 390].includes(width);
  await page.emulate({reducedMotion:moving ? "no-preference" : "reduce"});
  await page.goto(origin + "/");
  if (moving) {
    // A press starts it, the counters move, and it ends on the recorded answer.
    assert(await visible(page, "#disc") && !await visible(page, "#v1"), "The demo should wait for a press");
    await page.click("#disc");
    await page.waitFor(() => /of 96 checks/.test(document.getElementById("disct").textContent) && +document.getElementById("n0").textContent > 5);
    await landed(page, "#v1");
  }
  await checkFirst(page);
  // The keyboard focus waits on the running disc and comes back to the button that was pressed.
  await page.evaluate(() => document.getElementById("run2").focus());
  await page.key("Enter");
  if (moving) {
    await page.waitFor(() => /of 5 rounds/.test(document.getElementById("disct").textContent) && document.activeElement.id === "disc");
    assert(await page.evaluate(() => { const disc = document.getElementById("disc").getBoundingClientRect(); return Math.abs(disc.width - disc.height) < 1; }), "The disc should be round");
  }
  await landed(page, "#v2");
  assert.equal(await page.evaluate(() => document.activeElement.id), "run2");
  await checkFollowUp(page);
  await page.click("#run2");
  await landed(page, "#v1");

  // Tap a column. Phones also show a larger copy of the part that broke.
  await page.click(".pic > .new.k1 .t:nth-child(5)");
  assert.equal(await text(page, "#s1"), "“" + requests[12] + "”");
  await page.click(phone ? ".zoom .t:nth-child(2)" : ".new.k3 .t:nth-child(2)");
  assert.equal(await text(page, "#s1"), "“" + requests[5] + "”");
  assert.equal(await page.evaluate(() => document.querySelectorAll("#s2 li").length), 4);
  await page.waitFor(() => { const box = document.getElementById("slip").getBoundingClientRect(); return box.top >= -2 && box.top < innerHeight; });
  await page.click("#next");
  assert.notEqual(await text(page, "#s1"), "“" + requests[5] + "”");

  // One stop for the picture, arrows inside it, and Tab leaves it.
  await page.evaluate(() => document.querySelector('.new.k3 .t[tabindex="0"], .new .t[tabindex="0"]').focus({preventScroll:true}));
  const start = await page.evaluate(() => +document.activeElement.dataset.t);
  await page.key(start === 23 ? "ArrowLeft" : "ArrowRight");
  const next = await page.evaluate(() => +document.activeElement.dataset.t);
  assert.notEqual(next, start);
  assert.equal(await text(page, "#s1"), "“" + requests[next] + "”");
  assert.equal(await page.evaluate(() => document.querySelectorAll('.pic > .new .t[tabindex="0"]').length), 1);
  assert(await page.evaluate(() => { const ring = getComputedStyle(document.activeElement, "::after"); return ring.display !== "none" && parseFloat(ring.outlineWidth) > 2; }), "The focused column needs a visible ring");

  // The clip shows the real output, types it once and can play again.
  const output = await page.evaluate(() => [...document.querySelectorAll("#term code")].map(line => line.textContent));
  const readme = read("../../README.md");
  assert.equal(output.length, 6);
  for (const line of output) if (line !== "...") assert(readme.includes(line.replace(/^\$ /, "")), "The README does not show: " + line);
  await page.click("#replay");
  if (moving) {
    assert(await page.evaluate(() => document.getElementById("clip").classList.contains("typing")));
    await page.waitFor(() => !document.getElementById("clip").classList.contains("typing"), {timeoutMs:9000});
  }
  assert(await page.evaluate(() => !document.getElementById("clip").classList.contains("typing") &&
    [...document.querySelectorAll("#term code")].every(line => line.checkVisibility({visibilityProperty:true}))));
  if (phone) {
    await page.click(".top summary");
    assert(await visible(page, '.top details a[href="#how"]'));
    await page.click('.top details a[href="#how"]');
    assert(!await visible(page, '.top details a[href="#how"]'), "The menu should close after a choice");
  }
  await page.emulate({reducedMotion:"reduce"});
}

// The tool lived at "/" until December 2026. Shared links to it must keep working.
export async function checkOldAddresses(page, origin, redirectTool) {
  const shows = {memo:"#paper", review:"#paper", written:"#paper", replay:"#replay", quick:"#quick", experiment:"#experiment",
    landing:"#experiment", "cov-detail":"#cov-detail", overview:"#overview", compare:"#overview", switch:"#switch", "switch-example":"#switch", plan:"#plan"};
  for (const [name, panel] of Object.entries(shows)) {
    const route = name === "plan" ? "/plan/" : name.startsWith("switch") ? "/switch/" : "/compare/";
    await page.goto("about:blank");
    await page.goto(origin + "/#" + name);
    await page.waitFor((path, panel) => location.pathname === path && document.readyState === "complete" &&
      document.querySelector(panel)?.checkVisibility(), {args:[route, panel]});
    if (panel === "#cov-detail") await page.waitFor(() => {
      const top = document.getElementById("cov-detail").getBoundingClientRect().top;
      return top > -2 && top < innerHeight;
    });
  }
  // A link opened while the page is already there goes the same way. The page's own links stay.
  for (const own of ["how", "real-test", "guides", "try"]) {
    await page.goto("about:blank");
    await page.goto(origin + "/#" + own);
    assert.equal(await page.evaluate(() => location.pathname + location.hash), "/#" + own);
  }
  await page.evaluate(() => { location.hash = "memo"; });
  await page.waitFor(() => location.pathname === "/compare/" && document.getElementById("paper")?.checkVisibility());
  // A browser that once followed the old redirect answers /compare/ from its cache. It must still reach the tool.
  await page.send("Network.setCacheDisabled", {cacheDisabled:false});
  redirectTool(true);
  await page.goto("about:blank");
  await page.goto(origin + "/compare/#how");
  assert.equal(await page.evaluate(() => location.pathname), "/", "The old redirect should have been followed once");
  redirectTool(false);
  for (const [address, panel] of [["/compare/", "#overview"], ["/#memo", "#paper"], ["/compare/#memo", "#paper"], ["/#compare", "#overview"]]) {
    await page.goto("about:blank");
    page.send("Page.navigate", {url:origin + address}).catch(() => {}); // the first page leaves before it has loaded
    await page.waitFor(panel => location.pathname === "/compare/" && document.readyState === "complete" && document.querySelector(panel)?.checkVisibility(), {args:[panel]});
  }
  await page.send("Network.clearBrowserCache");
  console.log("Verified " + (Object.keys(shows).length + 1) + " old addresses, a remembered redirect and the page's own links.");
}

export async function checkStatic(page, origin, audit, lab) {
  // Test the parser's <noscript> path with script execution off before navigation.
  await page.setJavaScriptEnabled(false);
  try {
    await page.goto(origin + "/");
    await checkFirst(page);
    assert(!await visible(page, "#run2") && !await visible(page, "#replay") && await visible(page, "#term"), "Controls that need a script should be hidden");
    for (const [route, patterns, target] of [
      ["/", [/STOP/, /NOT ENOUGH EVIDENCE YET/, /70 of 96/, /428 of 480/], lab],
      ["/compare/", [/See which tasks got better or worse/, /reads your files with JavaScript/], lab],
      [lab, [/57\.37/, /INCONCLUSIVE/], audit], [audit, [/2,556/], audit + "paper.pdf"]
    ]) {
      await page.goto(origin + route);
      const {nodes} = await page.send("Accessibility.getFullAXTree");
      const words = nodes.filter(n => n.role?.value === "StaticText").map(n => n.name?.value).join(" ");
      const links = nodes.filter(n => n.role?.value === "link")
        .flatMap(n => n.properties.filter(p => p.name === "url").map(p => p.value.value));
      for (const pattern of patterns) assert.match(words.replace(/\s+/g, " "), pattern, route);
      assert(links.includes(origin + target), "Missing static link to " + target + " on " + route);
    }
  } finally {
    await page.setJavaScriptEnabled(true);
  }
  console.log("Verified the finished demo, the tool's notice, evidence and paper links without JavaScript.");
}
