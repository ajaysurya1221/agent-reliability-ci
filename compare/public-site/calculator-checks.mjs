// The test size calculator, for every plan it knows. The expected numbers are counted here from the pinned grid.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";

export const route = "/plan/calculator/";
const grid = JSON.parse(readFileSync(new URL("templates/calculator.html", import.meta.url), "utf8").match(/const grid=(\{.*?\});/)[1]);
const plans = [50, 96, 200, 500].flatMap(tasks => [5, 10, 20].flatMap(differ => [0, 3, 5, 10].flatMap(loss => [80, 90, 95].map(target => ({tasks, differ, loss, target})))));
const caps = [3, 5, 10, 20, 30], example = {tasks:96, differ:10, loss:5, target:80};
const number = n => Math.round(n).toLocaleString("en-US");
const share = n => !n ? "0%" : n === 20000 ? "100%" : n < 10 ? "<0.1%" : n >= 19990 ? ">99.9%" : (Math.round(n / 20) / 10).toFixed(1) + "%";

function expected({tasks, differ, loss, target}) {
  const cell = (loss, cap) => { const [ship, stop, unclear, used] = grid[[tasks, differ, loss, cap].join("-")]; return {ship, stop, unclear, mean:tasks * (1 + used / 10000)}; };
  const rows = caps.map(cap => ({cap, real:cell(loss, cap), same:cell(0, cap), max:tasks * (2 * cap + 1)}));
  const score = row => loss ? row.real.stop : row.real.ship;
  const good = rows.find(row => score(row) >= target * 200 && ([0, 3].includes(loss) || row.same.ship >= 19000));
  const pick = good ?? rows.reduce((best, row) => score(row) > score(best) ? row : best);
  const rare = row => loss >= 5 && row.same.ship < 19000;
  return {
    says:[good ? "Plan for at most" : "The closest maximum is", String(pick.cap), share(score(pick)), number(pick.max), number(pick.real.mean)],
    why:[good ? "smallest maximum on this page" : "No maximum on this page", loss === 3 ? "neither is a wrong answer" : ""],
    truth:{0:"No drop: ship is right, stop is wrong.", 3:"At 3 points, ship and stop are both right."}[loss] ?? `At ${loss} points, stop is right and ship is wrong.`,
    chart:rows.map(row => [row.cap + " rounds", share(score(row)), ...loss ? [share(row.same.ship) + (rare(row) ? " (below 95%)" : "")] : [], number(row.real.mean)]),
    table:rows.map(row => [row.cap + " rounds", share(row.real.stop), share(row.real.unclear), share(row.real.ship), ...loss ? [share(row.same.ship) + (rare(row) ? " (below 95%)" : "")] : [], number(row.real.mean), number(row.max)]),
    tags:rows.map(row => row === pick ? good ? "Recommended" : "Closest" : good && row.cap < good.cap && score(row) >= target * 200 ? "Ships too rarely" : ""),
    bars:rows.map(row => (loss ? ["stop", "unclear", "ship"] : ["ship", "unclear", "stop"]).filter(key => row.real[key]).map(key => key + " " + (row.real[key] / 200).toFixed(2)).join()),
    command:`arci plan change --rule interval --tasks ${tasks} --max-rounds 3,5,10,20,30 --differ ${{5:"1/20", 10:"1/10", 20:"1/5"}[differ]} --loss ${{0:"0", 3:"3/100", 5:"1/20", 10:"1/10"}[loss]}`,
    phone:`${good ? "" : "Closest: "}${pick.cap} rounds, ${loss ? "stop" : "ship"} in ${share(score(pick))}`
  };
}

// What the page says about each plan, read after the change that a reader would make
const read = plans => plans.map(plan => {
  const get = id => document.getElementById(id), form = get("scenario"), text = e => e.textContent.trim();
  for (const [key, value] of Object.entries(plan)) form.elements[key].value = value;
  form.elements.tasks[0].dispatchEvent(new Event("change", {bubbles:true}));
  const name = e => { const copy = e.cloneNode(true), em = copy.querySelector("em"); em?.remove(); return [text(copy), em ? text(em) : ""]; };
  const rows = [...document.querySelectorAll("#plot li")], lines = [...document.querySelectorAll("#outcomes tr")];
  const words = document.querySelector("main").cloneNode(true);
  words.querySelectorAll("code, pre, details:has(#evidence)").forEach(e => e.remove());
  return {
    says:[text(document.querySelector("#result span")), text(get("capValue")), text(get("chanceValue")), text(get("runsMax")), text(get("runsMean"))],
    why:text(get("why")), truth:text(get("ruleTruth")),
    chart:rows.map(row => [name(row.querySelector(".cap-name"))[0], ...[...row.querySelectorAll(".cap-share, .cap-same, .cap-runs")].map(e => {
      const copy = e.cloneNode(true); copy.querySelector("small:not(.sr)").remove(); return text(copy);
    })]),
    table:lines.map(row => [name(row.cells[0])[0], ...[...row.cells].slice(1).map(text)]),
    tags:rows.map(row => name(row.querySelector(".cap-name"))[1]), tableTags:lines.map(row => name(row.cells[0])[1]),
    bars:rows.map(row => [...row.querySelectorAll(".cap-bar i")].map(e => e.className + " " + parseFloat(e.style.width).toFixed(2)).join()),
    command:text(get("cmd")), phone:text(get("echoText")), query:location.search,
    // The words of the program stand only where the program prints them, in code.
    program:text(words).match(/\b(PASS|BLOCK|INCONCLUSIVE|ERROR|cap|caps|campaigns?|[Uu]ndecided|undefined|NaN|null)\b/g), wide:document.documentElement.scrollWidth
  };
});

export async function checkCalculator(page, origin, width) {
  const some = width === 1280 || width === 320 ? plans : plans.filter((_, i) => i % 7 === 0);
  const wrong = [];
  for (const [i, seen] of (await page.evaluate(read, some)).entries()) {
    const {why, ...want} = expected(some[i]), {why:reason, tableTags, query, program, wide, ...found} = seen;
    const asked = Object.entries(some[i]).filter(([key, value]) => value !== example[key]).map(([key, value]) => key + "=" + value).join("&");
    try {
      assert.deepEqual(found, want);
      assert.deepEqual([tableTags, query, program, wide], [want.tags, asked && "?" + asked, null, width]);
      assert(why.every(words => reason.includes(words)), reason);
    } catch (error) { wrong.push(JSON.stringify(some[i]) + " " + error.message); }
  }
  assert.deepEqual(wrong.slice(0, 2), []);
  await page.goto(origin + route);

  // With the keyboard: the next pill, a new address, no new history entry and one short message
  const now = () => page.evaluate(() => ({query:location.search, past:history.length, rounds:document.getElementById("result").textContent, said:document.getElementById("announce").textContent, at:document.activeElement.value || document.activeElement.id}));
  const before = await now();
  await page.evaluate(() => document.querySelector("[name=tasks]:checked").focus());
  await page.key("ArrowRight");
  await page.waitFor(() => document.getElementById("announce").textContent);
  assert.deepEqual(await now(), {query:"?tasks=200", past:before.past, rounds:"Plan for at most 20 rounds", at:"200",
    said:"Plan for at most 20 rounds. Stops a 5-point drop in 98.7% of tests, and ships an unchanged version in 100%."});
  await page.click("#restorePlan");
  assert.deepEqual([await now().then(({query, rounds}) => [query, rounds]), await page.evaluate(() => document.getElementById("feedback").textContent)], [["", "Plan for at most 30 rounds"], "The page shows the example again."]);

  // A plan that no maximum meets offers other plans, and one press shows one of them.
  await page.click('[name=target][value="95"]');
  assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll("#nextSteps button")].map(e => e.textContent)), ["Show 200 tasks", "Show 10 points", "Copy", "Show 90 in 100"]);
  await page.click('#nextSteps [data-apply^="loss"]');
  assert.deepEqual(await now().then(({query, rounds, at}) => [query, rounds, at]), ["?loss=10&target=95", "Plan for at most 10 rounds", "result"]);

  // A link that asks for more than the page knows gets a note. Only a harmless value is repeated.
  await page.goto(origin + route + "?tasks=77&differ=" + "9".repeat(30) + "&loss=5%25&target=090&view=table#compare");
  assert.deepEqual(await page.evaluate(() => [location.search + location.hash, document.getElementById("linkNote").textContent.split("\n"), document.getElementById("dataTable").checkVisibility(), document.getElementById("chart").checkVisibility()]),
    ["?target=90&view=table#compare", ["The link asked for tasks=77. This page knows only 50, 96, 200 or 500 tasks, so it shows 96. For another size, change --tasks in the command.",
      "The link asked for a disagreement that this page does not know. This page knows only 5, 10 or 20%, so it shows 10%. For another share, change --differ in the command.",
      "The link asked for loss=5%. Drops are in points here: 0, 3, 5 or 10. So the page shows 5 points."], true, false]);
  await page.click("#chartMode");
  await page.click('[name=target][value="80"]');
  assert.deepEqual(await page.evaluate(() => [location.search, document.getElementById("linkNote").hidden, document.getElementById("dataTable").checkVisibility()]), ["", true, false]);

  // Unknown words, a repeated question, an example written out, and markup or a broken fragment in the address
  for (const [link, want, note] of [["?tasks=97&loss=7&foo=1&view=chart", "", 2], ["?tasks=50&tasks=200&view=table", "?tasks=50&view=table", 0], ["?differ=10%25&target=80", "", 0],
    ["?loss=0%25#calculator", "?loss=0#calculator", 0], ["#%E0%A4", "", 0], ["?tasks=%3Cb%3Ehi%3C%2Fb%3E", "", 1]]) {
    await page.goto("about:blank");
    await page.goto(origin + route + link);
    const seen = await page.evaluate(() => { const note = document.getElementById("linkNote"); return [location.search + location.hash, note.hidden ? 0 : note.textContent.split("\n").length, note.childElementCount + /<|\bhi\b/.test(note.textContent), document.getElementById("inputs").disabled]; });
    assert.deepEqual(seen, [want, note, 0, false], link);
  }
  // Going back over a link inside the page keeps the plan on the screen.
  await page.goto("about:blank");
  await page.goto(origin + route);
  await page.click('.quick-end a[href="#reproduce"]');
  await page.click('[name=tasks][value="200"]');
  await page.evaluate(() => new Promise(done => { addEventListener("popstate", () => setTimeout(done, 50), {once:true}); history.back(); }));
  assert.deepEqual(await now().then(({query, rounds}) => [query, rounds]), ["?tasks=200", "Plan for at most 20 rounds"]);
  await page.click("#restorePlan");

  // The cost: errors stand at the field, the bill stands in the answer, and the address never holds it.
  const cost = value => page.evaluate(async value => {
    const field = document.getElementById("cost"), get = id => document.getElementById(id);
    field.value = value;
    field.dispatchEvent(new Event("input", {bubbles:true}));
    await new Promise(done => setTimeout(done, 650));
    return [field.getAttribute("aria-invalid"), get("costOut").hidden ? "" : get("costOut").textContent, field.getAttribute("aria-describedby").split(" ").map(id => get(id)?.checkVisibility() ? get(id).textContent : "")[0], get("announce").textContent, location.search];
  }, value);
  const bill = "At your cost: about $67.30 on average if the drop is real, $33.73 if nothing changed; at most $117.12.";
  assert.deepEqual(await cost("$0.02"), [null, bill, bill, bill, ""]);
  assert.equal((await cost("0,02"))[1], bill.replaceAll("$", "").replace("cost:", "cost, in your currency:"));
  assert.equal((await cost("0.02 €"))[1], bill.replace(/\$(\d+\.\d\d)/g, "$1 €"));
  const help = "Enter a number like 0.02. Use a dot or a comma for decimals and no thousands separators.";
  for (const bad of ["1,000", "about 2", "-1", "1.2.3"]) assert.deepEqual(await cost(bad), ["true", "", help, help, ""], bad);
  assert.deepEqual(await cost(""), [null, "", "", "", ""]);

  // Copying, and the window for copying by hand, which stands in the middle and closes back to its button
  await page.evaluate(() => { Object.defineProperty(navigator, "clipboard", {configurable:true, value:{writeText:async text => { window.copied = text; }}}); });
  const texts = {share:"https?://[^/]+" + route + "\\?tasks=96&differ=10&loss=5&target=80", cmd:expected(example).command, install:"pip install agent-reliability-ci==\\d+\\.\\d+\\.\\d+"};
  for (const [kind, text] of Object.entries(texts)) {
    const button = `[data-copy="${kind}"]`;
    await page.click(button);
    assert.match(await page.waitFor(() => window.copied), new RegExp("^" + text + "$"));
    assert.deepEqual(await page.evaluate(button => [document.querySelector(button).textContent, document.getElementById("feedback").textContent.endsWith("copied to the clipboard.")], button), [kind === "share" ? "Link copied" : "Copied", true]);
    await page.evaluate(() => { window.copied = ""; });
  }
  await page.evaluate(() => { navigator.clipboard.writeText = () => Promise.reject(new Error("refused")); document.getElementById("share").focus(); });
  await page.key("Enter");
  await page.waitFor(() => document.getElementById("manual").open);
  const box = await page.evaluate(() => {
    const area = document.activeElement, {left, right, top, bottom} = document.getElementById("manual").getBoundingClientRect();
    return {title:document.getElementById("manualTitle").textContent, text:area.value.slice(area.selectionStart, area.selectionEnd), left, right:innerWidth - right, top, bottom:innerHeight - bottom};
  });
  assert.match(box.text, new RegExp("^" + texts.share + "$"));
  assert(box.title === "Copy plan link" && Math.abs(box.left - box.right) <= 1 && Math.abs(box.top - box.bottom) <= 1 && box.left > 8 && box.top > 8, JSON.stringify(box));
  await page.key("Escape");
  assert.deepEqual(await page.evaluate(() => [document.getElementById("manual").open, document.activeElement.id]), [false, "share"]);

  // One open row at a time. Escape closes it and leaves the focus on its line.
  const open = () => page.evaluate(() => [...document.querySelectorAll("#plot li:has(details[open])")].map(e => +e.dataset.cap));
  await page.click('#plot li[data-cap="3"] summary');
  assert.deepEqual(await open(), [3]);
  const place = await page.evaluate(() => { const row = document.querySelector('#plot li[data-cap="20"] summary'); row.scrollIntoView({block:"center", behavior:"instant"}); row.focus(); return row.getBoundingClientRect().top; });
  await page.key("Enter");
  assert.deepEqual(await open(), [20]);
  assert(Math.abs(await page.evaluate(() => document.activeElement.getBoundingClientRect().top) - place) <= 2, "The row that opens stays where it is");
  assert(await page.evaluate(() => document.querySelector('#plot li[data-cap="20"] p').innerText === "If it drops 5 points: stop 77.3%, can’t tell yet 22.1%, ship 0.6%. About 14.6 rounds and 2,903 task runs."), "The details of a row");
  await page.key("Escape");
  assert.deepEqual([await open(), await page.evaluate(() => document.activeElement.closest("li").dataset.cap)], [[], "20"]);

  // Sizes: running text has at most about 85 letters in a line, few sizes, and controls that a finger can hit
  const looks = await page.evaluate(() => {
    document.querySelectorAll(".disclosure").forEach(e => { e.open = true; });
    const range = document.createRange(), sizes = new Set(), long = [], shown = e => e.checkVisibility({visibilityProperty:true}) && e.getBoundingClientRect().width > 1;
    for (const e of document.querySelectorAll("main :is(p, li, small, h1, h2, h3, th, td, button, summary, .label, label, b, strong)")) if (shown(e)) sizes.add(getComputedStyle(e).fontSize);
    for (const e of document.querySelectorAll("main :is(p, li, small)")) {
      if (!shown(e) || e.querySelector("p, li")) continue;
      const walk = document.createTreeWalker(e, NodeFilter.SHOW_TEXT), lines = [];
      for (let node; (node = walk.nextNode());) for (const word of node.data.matchAll(/\S+/g)) {
        range.setStart(node, word.index);
        range.setEnd(node, word.index + word[0].length);
        const {left, bottom} = range.getBoundingClientRect(), last = lines.at(-1);
        if (last && left > last.left && Math.abs(bottom - last.bottom) < 12) last.text += " " + word[0], last.left = left;
        else lines.push({left, bottom, text:word[0]});
      }
      long.push(...lines.map(line => line.text).filter(text => text.length > 86));
    }
    const small = [...document.querySelectorAll("main :is(button, input, summary)")].filter(shown).map(e => [e.id || e.textContent || e.name, Math.round(e.getBoundingClientRect().height)]).filter(([, height]) => height < 44);
    document.querySelectorAll(".disclosure").forEach(e => { e.open = false; });
    return {sizes:[...sizes].map(parseFloat).sort((a, b) => a - b), long, small};
  });
  assert.deepEqual([looks.long, looks.small], [[], []]);
  assert(looks.sizes.length <= 9 && looks.sizes[0] >= 16, "Text sizes: " + looks.sizes.join(", "));

  // On a phone, once the first choices are in view, the answer stays at the bottom until the number in its panel is there.
  if (width < 600) {
    const bar = () => page.evaluate(() => new Promise(done => setTimeout(() => { const e = document.getElementById("echo"), {top, bottom} = e.getBoundingClientRect(); done([getComputedStyle(e).visibility === "visible" && top > 0 && bottom <= innerHeight, document.activeElement.id || document.activeElement.name]); }, 200)));
    assert.deepEqual(await page.evaluate(async () => {
      const wrong = [], bar = document.getElementById("echo"), form = document.getElementById("scenario"), answer = document.getElementById("display");
      const end = bar.parentElement.getBoundingClientRect().bottom + scrollY; // the bar never leaves its part of the page
      document.activeElement.blur();
      for (let y = 0; y < end - innerHeight; y += 260) {
        scrollTo({top:y, behavior:"instant"});
        // A busy browser tells the page a little later what is in view.
        let want, seen;
        for (let waited = 0; waited < 20 && (!waited || want !== seen); waited++) {
          await new Promise(done => setTimeout(done, 90));
          const {top, bottom} = answer.getBoundingClientRect(), edge = innerHeight - 90, box = bar.getBoundingClientRect();
          want = form.querySelector(".ask").getBoundingClientRect().bottom < edge && (top >= innerHeight - 130 || bottom <= 0);
          seen = getComputedStyle(bar).visibility === "visible" && box.top > 0 && box.bottom <= innerHeight;
        }
        if (want !== seen) wrong.push([y, want, seen]);
      }
      return wrong;
    }), []);
    // The links of the bar take the focus where the page stands. Everything else stops above the bar.
    assert.deepEqual(await page.evaluate(async () => {
      const wrong = [], bar = document.getElementById("echo"), links = [...bar.querySelectorAll("a")], shown = () => getComputedStyle(bar).visibility === "visible", rest = ms => new Promise(done => setTimeout(done, ms));
      for (let y = 0; y < document.querySelector("main").offsetHeight - innerHeight; y += 200) for (const link of links) {
        document.activeElement.blur();
        scrollTo({top:y, behavior:"instant"});
        await rest(60);
        if (!shown()) continue;
        const before = scrollY;
        link.focus();
        await rest(60);
        if (scrollY !== before || document.activeElement !== link) wrong.push([link.dataset.jump, y, scrollY - before]);
      }
      for (const e of document.querySelectorAll("main :is(a, button, input, summary)")) {
        if (bar.contains(e) || !e.checkVisibility()) continue;
        document.activeElement.blur();
        scrollTo({top:e.getBoundingClientRect().top + scrollY - innerHeight - 40, behavior:"instant"});
        e.focus();
        await rest(40);
        if (document.activeElement === e && shown() && (e.closest("label") ?? e).getBoundingClientRect().bottom > bar.getBoundingClientRect().top + 1) wrong.push([e.id || e.textContent || e.name + e.value, "under the bar"]);
      }
      return wrong;
    }), []);
    await page.evaluate(() => document.querySelector("#scenario .ask").scrollIntoView({behavior:"instant"}));
    assert.equal((await bar())[0], true);
    await page.evaluate(() => document.querySelector("#echo [data-jump=result]").focus());
    await page.key("Enter");
    assert.deepEqual(await bar(), [false, "result"]);
    await page.evaluate(() => document.getElementById("limits").scrollIntoView({behavior:"instant"}));
    assert.equal((await bar())[0], true);
    await page.evaluate(() => document.querySelector("#echo [data-jump=scenario]").focus());
    await page.key("Enter");
    assert.deepEqual(await bar(), [true, "tasks"]);
  } else assert.equal(await page.evaluate(() => document.getElementById("echo").checkVisibility()), width <= 860);

  // With more room between letters, words and lines, as a reader may set it, the answer still stands in full.
  assert.deepEqual(await page.evaluate(() => {
    const style = document.head.appendChild(document.createElement("style"));
    style.textContent = "* { line-height: 1.5 !important; letter-spacing: .12em !important; word-spacing: .16em !important; } p { margin-bottom: 2em !important; }";
    const cut = [...document.querySelectorAll(".quick, .quick-out, .plan-says > *, .plan-says strong, #cases, .quick-end, #plot summary")].filter(e => e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).display !== "inline").map(e => e.className || e.tagName);
    style.remove();
    return cut;
  }), []);

  // With a forced dark palette the labels and the buttons take the reader's colours.
  page.media["forced-colors"] = "active";
  await page.emulate({colorScheme:"dark"});
  assert.deepEqual(await page.evaluate(() => {
    const probe = document.body.appendChild(document.createElement("i")), own = name => { probe.style.color = name; return getComputedStyle(probe).color; };
    const text = own("CanvasText"), button = own("ButtonText");
    probe.remove();
    return [...[...document.querySelectorAll(".two-limits :is(b, li), .quick-count, .plan-why, .cap-head span")].filter(e => getComputedStyle(e).color !== text), ...[...document.querySelectorAll("main .btn, main .code button")].filter(e => getComputedStyle(e).color !== button)].map(e => e.textContent);
  }), []);
  // Three answers, three fills, in the bars and in the key
  assert.deepEqual(await page.evaluate(() => [[".quick-bar i.", ""], [".cap-bar i.", ""], [".key .", "::before"]].map(([part, pseudo]) => new Set(["ship", "stop", "unclear"].map(side => getComputedStyle(document.querySelector(part + side), pseudo || null).backgroundColor)).size)), [3, 3, 3]);
  delete page.media["forced-colors"];
  delete page.media["prefers-color-scheme"];
  await page.emulate();
}

// Without a script the page shows the finished example, all five maximums in a table, and no control that would do nothing.
export async function checkPlainCalculator(page, origin) {
  await page.goto(origin + route);
  const live = await page.evaluate(() => Object.fromEntries([...document.querySelectorAll("[data-render]")].map(e => [e.id, e.innerHTML])));
  await page.setJavaScriptEnabled(false);
  try {
    await page.goto(origin + route + "?tasks=200");
    const plain = await page.evaluate(() => [Object.fromEntries([...document.querySelectorAll("[data-render]")].map(e => [e.id, e.innerHTML])),
      [...document.querySelectorAll("main button, #cost, #echo")].filter(e => e.checkVisibility({visibilityProperty:true})).length,
      ["display", "dataTable", "cmd"].every(id => document.getElementById(id).checkVisibility({visibilityProperty:true})), document.getElementById("inputs").disabled]);
    assert.deepEqual(plain, [live, 0, true, true]);
  } finally { await page.setJavaScriptEnabled(true); }
  // The same if the script cannot start.
  const {identifier} = await page.send("Page.addScriptToEvaluateOnNewDocument", {source:"window.URLSearchParams = class { constructor() { throw new Error('planned'); } }; console.error = () => {};"});
  try {
    await page.goto(origin + route + "?tasks=200");
    assert.deepEqual(await page.evaluate(() => [document.documentElement.classList.contains("boot-failed"), document.getElementById("bootFail").checkVisibility(),
      [...document.querySelectorAll("main button, #cost, #echo")].filter(e => e.checkVisibility({visibilityProperty:true})).length,
      ["display", "dataTable", "cmd"].every(id => document.getElementById(id).checkVisibility({visibilityProperty:true}))]), [true, true, 0, true]);
  } finally { await page.send("Page.removeScriptToEvaluateOnNewDocument", {identifier}); }
  console.log("Verified the calculator for " + plans.length + " plans, and without a script.");
}
