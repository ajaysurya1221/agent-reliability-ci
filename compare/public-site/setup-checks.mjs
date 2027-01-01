// Tests the page to set up a test through the DOM: the command builder and the forecast.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {checkControls} from "./home-checks.mjs";
import {route} from "./setup/page.mjs";
import {checkSteady, drawn} from "./setup/still.mjs";

const read = path => readFileSync(new URL(path, import.meta.url), "utf8").replaceAll("\r\n", "\n");

// [tasks, allowed drop in points, fewest rounds] from `arci plan change`. null: ARCI refuses every size.
const smallest = [[1,1,848],[1,2,421],[1,3,279],[1,5,165],[1,10,79],[1,15,51],[1,25,28],[1,50,11],[2,1,424],[2,2,211],[2,3,140],[2,5,83],[2,10,40],[2,15,26],[2,25,14],[2,50,6],[3,1,283],[3,2,141],[3,3,93],[3,5,55],[3,10,27],[3,15,17],[3,25,10],[3,50,4],[5,1,170],[5,2,85],[5,3,56],[5,5,33],[5,10,16],[5,15,11],[5,25,6],[5,50,3],[8,1,106],[8,2,53],[8,3,35],[8,5,21],[8,10,10],[8,15,7],[8,25,4],[8,50,2],[12,1,71],[12,2,36],[12,3,24],[12,5,14],[12,10,7],[12,15,5],[12,25,3],[12,50,1],[20,1,43],[20,2,22],[20,3,14],[20,5,9],[20,10,4],[20,15,3],[20,25,2],[20,50,1],[37,1,23],[37,2,12],[37,3,8],[37,5,5],[37,10,3],[37,15,2],[37,25,1],[37,50,1],[50,1,17],[50,2,9],[50,3,6],[50,5,4],[50,10,2],[50,15,2],[50,25,1],[50,50,1],[100,1,9],[100,2,5],[100,3,3],[100,5,2],[100,10,1],[100,15,1],[100,25,1],[100,50,1],[250,1,4],[250,2,2],[250,3,2],[250,5,1],[250,10,1],[250,15,1],[250,25,1],[250,50,1],[1000,1,1],[1000,2,1],[1000,3,1],[1000,5,1],[1000,10,1],[1000,15,1],[1000,25,1],[1000,50,1],[5000,1,1],[5000,2,1],[5000,3,1],[5000,5,1],[5000,10,1],[5000,15,1],[5000,25,1],[5000,50,1]];

async function checkCommands(page) {
  const own = {pytest:"python -m pytest", promptfoo:"promptfoo eval", DeepEval:"deepeval test run", "Inspect AI":"inspect eval", "my own script":"run_tests.py"};
  const commands = await page.evaluate(() => {
    const what = document.getElementById("what"), tool = document.getElementById("tool"), out = [];
    for (const a of what.options) for (const b of tool.options) {
      what.value = a.value; tool.value = b.value;
      tool.dispatchEvent(new Event("change"));
      out.push([a.value, b.value, plain(), document.getElementById("must").textContent]);
    }
    what.value = "code"; tool.value = "pytest";
    tool.dispatchEvent(new Event("change"));
    what.value = "model"; tool.value = "pytest"; // the command with two sides, for the edits below
    tool.dispatchEvent(new Event("change"));
    return out;
  });
  assert.equal(commands.length, 15);
  for (const [what, tool, command, warning] of commands) {
    assert(command.startsWith("arci check-change ") && command.includes(own[tool]) && command.includes("--margin 1/10 --max-rounds 20"), tool);
    assert(warning.length > 30 && (what === "model" || command.includes("--against main ")), what + " with " + tool);
  }
  // The small script reads what the command passes: one file, or a side and then a file.
  assert.deepEqual(await page.evaluate(() => {
    const what = document.getElementById("what"), tool = document.getElementById("tool"), small = document.getElementById("small"), seen = [];
    for (const [change, own] of [["model", "my own script"], ["code", "my own script"], ["model", "pytest"]]) {
      what.value = change;
      tool.value = own;
      tool.dispatchEvent(new Event("change"));
      seen.push([/run_tests\.py old \{out\}/.test(plain()), /models\[sys\.argv\[1\]\], sys\.argv\[2\]/.test(small.textContent), small.textContent.includes("answer(question, model)"),
        small.textContent.includes("with open(path,"), small.textContent.includes("with open(sys.argv[1],")]);
    }
    return seen;
  }), [[true, true, true, true, false], [false, false, false, false, true], [false, true, true, true, false]]);
  // One edit changes both sides. Quotes cannot leave the command, and an empty part blocks Copy.
  const edit = (index, value) => page.evaluate((index, value) => {
    const part = document.querySelectorAll("#cmd input")[index];
    part.value = value;
    part.dispatchEvent(new Event("input", {bubbles:true}));
    return [plain(), document.getElementById("copy").disabled];
  }, index, value);
  assert.equal((await edit(0, "MY_VAR"))[0].split("MY_VAR=").length, 3);
  assert.doesNotMatch((await edit(1, "a'b; rm $(x)"))[0], /[;$]/);
  assert.equal((await edit(1, ""))[1], true);
  // The mark on the empty part is the only reason given, so it stays when a number changes.
  assert.deepEqual(await page.evaluate(() => {
    const rounds = document.getElementById("rounds"), own = rounds.value, seen = [];
    for (const value of ["30", own]) {
      rounds.value = value;
      rounds.dispatchEvent(new Event("input"));
      seen.push(document.querySelectorAll("#cmd input")[1].classList.contains("void") && document.getElementById("copy").disabled);
    }
    return seen;
  }), [true, true]);
  assert.equal((await edit(1, "old.txt"))[1], false);
  // A phone's address bar changes the height of the window. The part being typed in keeps the cursor.
  const size = {...page.viewport};
  await page.evaluate(() => { const part = document.querySelectorAll("#cmd input")[1]; part.focus(); part.setSelectionRange(3, 3); });
  await page.setViewport({...size, height:size.height + 56});
  await page.waitFor(() => document.getElementById("plan").dataset.drawn === innerWidth + "x" + innerHeight);
  assert.deepEqual(await page.evaluate(() => [document.activeElement.value, document.activeElement.selectionStart]), ["old.txt", 3]);
  await page.setViewport(size);
  // Without the clipboard, Copy still takes the whole command, with the parts that are input fields.
  const copied = await page.evaluate(async () => {
    const taken = [], own = navigator.clipboard, real = document.execCommand;
    const take = () => { const area = document.activeElement; taken.push(area.value?.slice(area.selectionStart, area.selectionEnd)); };
    Object.defineProperty(navigator, "clipboard", {value:{writeText:() => Promise.reject(new Error("refused"))}, configurable:true});
    for (const works of [true, false]) {
      document.execCommand = () => { take(); return works; };
      document.getElementById("copy").click();
      await new Promise(done => setTimeout(done, 50));
      taken.push(document.getElementById("copy").textContent);
      if (!works) take();
    }
    document.activeElement.blur();
    document.execCommand = real;
    delete navigator.clipboard;
    return {taken, command:plain(), left:document.querySelectorAll("textarea").length, own:navigator.clipboard === own};
  });
  assert.deepEqual(copied, {taken:[copied.command, "Copied", copied.command, "Press Ctrl+C", copied.command], command:copied.command, left:0, own:true});
}

async function checkForecast(page) {
  const enter = values => page.evaluate(async values => {
    ["tasks", "rate", "drop", "rounds"].forEach((id, i) => { document.getElementById(id).value = values[i]; });
    document.getElementById("tasks").dispatchEvent(new Event("input"));
    await new Promise(done => setTimeout(done, 200));
    build(true); // the page waits for a pause in typing. Do not depend on the speed of the machine.
    return [document.getElementById("feas").textContent, document.getElementById("wrong").textContent || document.getElementById("cost").textContent, document.getElementById("copy").disabled];
  }, values);
  const [, refusal, off] = await enter([20, 95, 10, 2]);
  assert(off && /ARCI refuses a test this small.*Use at least \d+ rounds, more tasks/.test(refusal), refusal);
  // The reason stands beside the fields that it means, for the eye and for a screen reader.
  assert.deepEqual(await page.evaluate(() => ["tasks", "rate", "drop", "rounds"].map(id => [document.getElementById(id).getAttribute("aria-invalid"), document.getElementById(id).getAttribute("aria-describedby")])),
    [["true", "wrong"], ["false", null], ["true", "wrong"], ["true", "wrong"]]);
  assert(await page.evaluate(() => document.getElementById("wrong").getBoundingClientRect().top - document.getElementById("form").getBoundingClientRect().bottom) < 40);
  await page.waitFor(() => document.getElementById("news").textContent === document.getElementById("wrong").textContent);
  assert.match((await enter([1, 95, 1, 500]))[1], /could not say ship\. Use more tasks or a bigger drop\.$/, "The page takes at most 500 rounds, so it must not advise 848");
  assert.match((await enter([0, 95, 10, 20]))[1], /^Use whole numbers/);
  const [, half, stopped] = await enter([20, 95, 2.5, 20]);
  assert(stopped && /^Use whole numbers/.test(half), "2.5 points must not become 3 in the command");
  assert.deepEqual(await page.evaluate(() => [document.getElementById("plan").childElementCount, document.getElementById("plan").getAttribute("aria-label")]),
    [0, "No forecast. The command is switched off until the numbers fit."], "The forecast of the last numbers must not stay");
  assert.match((await enter([5000, 95, 10, 21]))[1], /more than 100,000 pairs/);
  const [chances, cost, blocked] = await enter([20, 95, 10, 20]);
  assert(!blocked);
  assert.match(chances, /^We simulated this test 5,000 times .*Nothing changedShip in over 99 of 100 tries, after about \d+ rounds or [\d,]+ task runs\.15 points worseStop in \d+ of 100 tries, no answer in \d+\.30 points worseStop in/);
  assert.match(cost, /^At most 820 task runs: your 20 tasks, 41 times/);
  // An agent that passes 5 in 100 cannot lose more than 10 points.
  assert.match((await enter([20, 5, 10, 20]))[0], /^This limit can never be broken\. Your agent passes 5 in 100.*Stop in 0 of 100 tries, ship in \d+/);
  // The forecast never says more runs than the most that the test can take.
  const [few, most] = await enter([125, 95, 10, 1]);
  assert.match(few, /after about 1 round or 375 task runs/);
  assert.match(most, /^At most 375 task runs/);
  await enter([20, 95, 10, 20]);
  assert(await page.evaluate(table => table.every(([n, m, rounds]) => Rule.smallest(n, m) === (rounds ?? 0) &&
    (rounds === null || (refuse(n, m, rounds) === "" && (rounds === 1 || refuse(n, m, rounds - 1) !== "")))), smallest), "The page and ARCI should refuse the same sizes");
  assert(await page.evaluate(() => {
    const frame = document.getElementById("pl").getBoundingClientRect(), numbers = [...document.querySelectorAll("#plan .num")], last = numbers.at(-1).getBoundingClientRect();
    return numbers.map(n => n.textContent).join() === "5,10,15,20" && last.right <= frame.right && last.bottom <= frame.bottom && last.left > frame.left + frame.width * .75;
  }), "The forecast should fill its frame");
}

// Loading the page again keeps every choice: the numbers, the two lists and the edited parts.
async function checkReload(page) {
  const shown = () => page.evaluate(() => [["what", "tool", "tasks", "drop"].map(id => document.getElementById(id).value).join(), plain()]);
  await page.evaluate(() => {
    for (const [id, value, event] of [["what", "model", "change"], ["tool", "DeepEval", "change"], ["tasks", "30", "input"]]) {
      document.getElementById(id).value = value;
      document.getElementById(id).dispatchEvent(new Event(event));
    }
  });
  const before = await shown();
  assert(before[0] === "model,DeepEval,30,10" && /deepeval test run/.test(before[1]), before.join());
  await page.reload();
  await page.waitFor(() => document.getElementById("plan").dataset.drawn);
  assert.deepEqual(await shown(), before, "A reload should keep the choices");
}

// The first drawing takes a while. Someone who already types in the command keeps the cursor.
async function checkTyping(page, origin) {
  await page.goto("about:blank");
  await page.goto(origin + route);
  await page.evaluate(() => document.querySelectorAll("#cmd input")[1].focus());
  await page.waitFor(() => document.getElementById("plan").dataset.drawn);
  assert(await page.evaluate(() => document.activeElement.value === "tests/agent"), "The first drawing took the cursor away");
}

// On a narrow screen the right edge of the command fades while there is more to see, and not at its end.
async function checkFade(page) {
  for (const what of ["model", "prompt"]) assert.deepEqual(await page.evaluate(async what => {
    document.getElementById("what").value = what;
    document.getElementById("what").dispatchEvent(new Event("change"));
    const box = document.getElementById("cmd"), faded = () => getComputedStyle(box).maskImage !== "none", long = box.scrollWidth > box.clientWidth + 2, seen = [box.checkVisibility() && box.clientHeight > 60, faded() === long];
    box.scrollLeft = box.scrollWidth;
    await new Promise(done => setTimeout(done, 100));
    seen.push(!faded());
    box.scrollLeft = 0;
    await new Promise(done => setTimeout(done, 100));
    return [...seen, faded() === long];
  }, what), [true, true, true, true], "The edge of the command");
}

// After Back, Chrome fills in earlier choices once the page has started. It sends no event for the fields.
async function checkRestored(page) {
  await page.evaluate(() => {
    for (const [id, value] of [["tasks", 77], ["drop", 5]]) document.getElementById(id).value = value;
    dispatchEvent(new PageTransitionEvent("pageshow", {persisted:false}));
  });
  assert.deepEqual(await page.evaluate(() => [plain().includes("--margin 1/20"), document.getElementById("cost").textContent.includes("77 tasks")]), [true, true], "Restored choices and the command belong together");
  await page.evaluate(() => {
    for (const [id, value] of [["tasks", 20], ["drop", 10]]) document.getElementById(id).value = value;
    build(true);
  });
}

export async function checkSetup(page, origin, width) {
  await page.emulate({reducedMotion:"reduce"});
  await page.goto(origin + route);
  await page.waitFor(() => document.getElementById("plan").dataset.drawn);
  await checkCommands(page);
  await checkForecast(page);
  await checkRestored(page);
  await checkFade(page);
  await checkControls(page);
  if (width < 700) assert.deepEqual(await page.evaluate(() => [...document.querySelectorAll(".fill input, .fill select")].filter(e => e.getBoundingClientRect().height < 44).map(e => e.id)), [], "On a phone, the fields need 44 px");
  // The README shows the same output.
  const readme = read("../../README.md"), lines = (await page.evaluate(() => document.querySelector(".seen pre").textContent)).split("\n");
  assert.equal(lines.length, 3);
  for (const line of lines) if (line !== "...") assert(readme.includes(line), "The README does not show: " + line);
  await checkTyping(page, origin);
  await checkReload(page);
  // The widths in page.html are the ones the script finds, so no word moves when it starts.
  const widths = await page.evaluate(() => ["what", "tool"].map(id => {
    document.getElementById(id).selectedIndex = 0;
    fit();
    return document.getElementById(id).style.width.slice(0, -2);
  }));
  const ready = [...read("setup/page.html").matchAll(/<select id="\w+" style="width:([\d.]+)em"/g)].map(m => m[1]);
  assert(ready.length === 2 && ready.every((w, i) => Math.abs(w - widths[i]) < .03), "The lists in setup/page.html should be " + widths.join(" and ") + "em wide");
  await checkSteady(page, origin + route);
  if (width !== 1440) return;
  // The page as built shows what its own script draws first.
  const own = {...page.viewport};
  await page.goto("about:blank");
  assert.deepEqual(await drawn(page, origin + route, "setup"), JSON.parse(read("setup/still.json")), "Run setup/still.mjs --write: the first view is out of date");
  await page.setViewport(own);
}
