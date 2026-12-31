import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import test from "node:test";
import {runInNewContext} from "node:vm";

const read = path => readFileSync(new URL(path, import.meta.url), "utf8");
const source = read("../planner.js");
const html = read("../planner.html") + read("../recheck.html");
const {handoff, economics, budget} = runInNewContext(
  source + "\nArciPlan",
  {URLSearchParams}
);
const defaults = {tasks: "96", differ: "10", target: "80", loss: "3", caps: "3,5,10,20,30", block: "2", pass: "5"};
const prices = {old: "2", next: "1", failure: "50", volume: "100000", loss: "3"};

test("all 144 published scenarios hand off exactly, with no private URL", () => {
  for (const tasks of ["50", "96", "200", "500"]) {
    for (const differ of ["5", "10", "20"]) {
      for (const loss of ["0", "3", "5", "10"]) {
        for (const target of ["80", "90", "95"]) {
          const scenario = {...defaults, tasks, differ, loss, target};
          const url = new URL(handoff(scenario, false).url);
          assert.equal(url.origin + url.pathname, "https://arci-switch.pages.dev/plan/calculator/");
          assert.deepEqual(Object.fromEntries(url.searchParams), {tasks, differ, loss, target});
          assert.equal(handoff(scenario, true).url, null);
        }
      }
    }
  }
});

test("custom inputs never round onto a preset or send changed caps or limits", () => {
  for (const edits of [{tasks: "89"}, {differ: "10.0001"}, {loss: "2.9999"}, {target: "99"},
    {block: "1.5"}, {pass: "4"}, {caps: "3,5"}]) {
    const result = handoff({...defaults, ...edits}, false);
    assert.ok(result.command);
    assert.equal(result.url, null);
  }
  const result = handoff({...defaults, tasks: "89", differ: "7.25", caps: " 12, 100 ", block: "0", pass: ".5"});
  assert.equal(result.command, "arci plan change --rule interval --tasks 89 --max-rounds 12,100 " +
    "--differ 29/400 --loss 3/100 --block-above 0 --pass-below 1/200 --target-probability 4/5 --simulations 17857");
});

test("explicit zero disagreement is valid and a PASS target never becomes a CLI detection target", () => {
  const {command} = handoff({...defaults, differ: "0", loss: "0", target: "90"});
  assert.match(command, /--differ 0 --loss 0 /);
  assert.doesNotMatch(command, /--target/);
});

test("reject blank, non-numeric, infeasible and over-precision inputs before interpolating commands", () => {
  const cases = [
    {differ: ""}, {differ: "  "}, {differ: "99"}, {differ: "-1"}, {differ: "1e1"}, {differ: ".00001"},
    {loss: "100"}, {loss: "-2"}, {target: "0"}, {target: "102"}, {target: "1; echo text"},
    {block: "1.1"}, {pass: "1.5"}, {block: "5"}, {pass: "100"}, {pass: "5.00001"},
    {tasks: ""}, {tasks: "1.5"}, {tasks: "0"}, {tasks: "100001"}, {tasks: "5000"},
    {caps: ""}, {caps: "1,1"}, {caps: "1,2,3,4,5,6,7,8,9"}, {caps: "0,1"}, {caps: "1, --tasks 2"}
  ];
  for (const edits of cases) {
    const result = handoff({...defaults, ...edits}, false);
    assert.ok(result.error, JSON.stringify(edits));
    assert.equal(result.command, undefined);
    assert.equal(result.url, undefined);
  }
});

test("business loss and unit savings stay separate, including at exact break-even", () => {
  assert.deepEqual({...economics(prices)}, {gross: 100000, points: 2, net: -50000});
  assert.equal(economics({...prices, loss: "2"}).net, 0);
  assert.equal(economics({...prices, old: ".3", next: ".1", failure: "10", loss: "2"}).net, 0);
  for (const next of ["2", "3"]) assert.equal(economics({...prices, next}).points, null);
  for (const edits of [{failure: "0"}, {failure: ""}, {old: "-1"}, {next: ""}, {volume: ".5"}, {loss: "-1"}]) {
    assert.ok(economics({...prices, ...edits}).error);
  }
});

test("evaluation spend counts discovery and both sides separately from production", () => {
  const input = {...defaults, caps: "5,11,10", price: "0.1", budget: "220.80"};
  assert.deepEqual({...budget(input)}, {runs: 2208, cost: 220.8, largest: 11, affordable: 11});
  assert.equal(budget({...input, budget: "220.799999"}).affordable, 10);
  assert.equal(budget({...input, budget: "0"}).affordable, 0);
  assert.equal(budget({...input, price: "", budget: ""}), null);
  for (const edits of [{price: ""}, {budget: ""}, {price: "0"}, {budget: "-1"}, {tasks: ""}, {caps: "-1"}]) {
    assert.ok(budget({...input, ...edits}).error);
  }
});

// Load the unmodified classic script against the real fragment's IDs and defaults.
function page() {
  const elements = {};
  for (const [tag, id] of html.matchAll(/<[\w-]+[^>]*\bid="plan-([^"]+)"[^>]*>/g)) {
    const value = tag.match(/\bvalue="([^"]*)"/)?.[1] ?? "";
    elements[id] = {
      value, defaultValue: value, hidden: tag.includes(" hidden"),
      addEventListener(name, callback) { this[name] = callback; },
      setAttribute(name, value) { this[name] = value; },
      removeAttribute(name) { delete this[name]; },
      focus() {}
    };
  }
  const document = {getElementById: id => elements[id.slice("plan-".length)]};
  // The notes at the fields need a real page. Here it is enough to see which filled field gets one.
  const ArciFields = {markAll(inputs, faults) {
    for (const [field, input] of Object.entries(inputs)) input.note = input.value.trim() && faults.find(fault => fault.field === field)?.note || "";
  }};
  const api = runInNewContext(source + "\nArciPlan", {URLSearchParams, document, ArciFields, clearTimeout, setTimeout() {}});
  api.init();
  return {api, elements};
}

test("moving between scopes preserves a private whole-suite plan until a new dataset arrives", () => {
  const {api, elements: el} = page();
  api.setTasks(96, true);
  el.differ.value = "10";
  el.budget.value = "705";
  el.price.value = "0.15";
  el.limits.open = true;
  el.price.input();
  const command = el.command.textContent;
  assert.match(command, /--tasks 96 /);
  assert.equal(el.calculator.href, undefined);
  el["workflow-button"].click();
  assert.ok(el.all.hidden && !el.workflow.hidden);
  assert.equal(el["workflow-button"]["aria-pressed"], "true");
  assert.equal(el["all-button"]["aria-pressed"], "false");
  el["selected-button"].click();
  assert.ok(el.all.hidden && el.workflow.hidden && !el.selected.hidden);
  assert.equal(el["selected-button"]["aria-pressed"], "true");
  el["all-button"].click();
  assert.ok(!el.all.hidden && el.workflow.hidden);
  assert.equal(el.command.textContent, command);
  assert.equal(el.budget.value, "705");
  assert.equal(el.differ.value, "10");
  assert.equal(el.limits.open, true);
  assert.equal(el.calculator.href, undefined);
  api.scope("workflow");
  api.setTasks(89, false);
  assert.ok(!el.all.hidden && el.workflow.hidden);
  assert.equal(el["all-button"]["aria-pressed"], "true");
  assert.equal(el.budget.value, "");
  // The public example comes with every number, so its command is there at once.
  assert.equal(el.differ.value, "10");
  assert.match(el.command.textContent, /--tasks 89 .*--differ 1\/10 /);
});

test("switching to private data removes stale links, previously entered costs and commands", () => {
  const {api, elements: el} = page();
  api.setTasks(96, false);
  assert.equal(el.grid.hidden, false);
  assert.equal(el.tasks.value, "96");
  assert.equal(el.differ.value, "10");
  assert.match(el.savings.textContent, /2 points.*\$100,000.*lose \$50,000/);
  assert.match(el.caution.textContent, /erase the savings/);
  el.loss.value = "5";
  el.loss.input();
  assert.ok(el.calculator.href);
  el.budget.value = "111";
  api.setTasks(50, true);
  // Nothing of the example fills a gap in private data, and the page only says what it waits for.
  assert.equal(el.differ.value, "");
  assert.equal(el.status.textContent, "Still needed: the same-version disagreement. Then the command for this plan appears here.");
  assert.equal(el.differ.note, "");
  assert.equal(el.grid.hidden, true);
  assert.equal(el.tasks.value, "50");
  assert.equal(el.budget.value, "");
  assert.equal(el.calculator.href, undefined);
  assert.ok(el.calculator.hidden);
  assert.equal(el.command.textContent, "");
  el.differ.value = "10";
  el.differ.input();
  assert.match(el.command.textContent, /--tasks 50 /);
  assert.equal(el.calculator.href, undefined);
  api.setTasks(89, false);
  assert.equal(el.tasks.value, "89");
  assert.equal(el.differ.value, "10");
});

test("the precomputed 89-task table shows only for its exact scenario", () => {
  const {api,elements:el} = page();
  api.setTasks(89, false);
  assert.equal(el.forecast.hidden, false);
  assert.match(el.status.textContent, /^An example with 89 tasks and 10% disagreement/);
  assert.match(el.command.textContent, /--tasks 89 --max-rounds 3,5,10,20,30 --differ 1\/10 --loss 3\/100/);
  el.loss.value = "4";
  el.loss.input();
  assert.equal(el.forecast.hidden, true);
  assert.doesNotMatch(el.status.textContent, /example/);
  // The same numbers in private data are not the example.
  api.setTasks(89, true);
  el.differ.value = "10";
  el.loss.value = "3";
  el.differ.input();
  assert.match(el.command.textContent, /--tasks 89 .*--loss 3\/100/);
  assert.equal(el.forecast.hidden, true);
});

test("the 96-task example reproduces the interval feasibility check exactly", async () => {
  const {api, elements: el} = page();
  api.setTasks(89, false);
  el.example.click();
  assert.equal(el.command.textContent, "arci plan change --rule interval --tasks 96 --max-rounds 5,10,11 " +
    "--differ 1/10 --loss 3/100 --block-above 1/100 --pass-below 1/50 --target-probability 4/5");
  assert.equal(el.calculator.href, undefined);
  assert.equal(el.caution.textContent, "");
  await el.copy.click();
  assert.equal(el.copy.textContent, "Select text to copy");
  el.differ.value = "";
  el.differ.input();
  assert.equal(el.command.textContent, "");
  assert.ok(el.run.hidden);
  assert.equal(el.differ.note, "");
});

test("a wrong number gets its note at its own field, and an empty one gets none", () => {
  const {api, elements: el} = page();
  api.setTasks(89, false);
  el.differ.value = "-1";
  el.loss.value = "";
  el.pass.value = "1";
  el.differ.input();
  assert.match(el.differ.note, /^Use /);
  assert.equal(el.loss.note, "");
  assert.match(el.pass.note, /^Use /);
  assert.equal(el.tasks.note, "");
  assert.ok(el.run.hidden && el.forecast.hidden);
  assert.ok(el.status.textContent && !el.status.textContent.startsWith("Still needed"));
  el.price.value = "0";
  el.price.input();
  assert.match(el.price.note, /^Use /);
  assert.equal(el.budget.note, "");
});
