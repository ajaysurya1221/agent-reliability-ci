import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import test from "node:test";
import {runInNewContext} from "node:vm";
import {fixture} from "../build.mjs";

const {counts, rank, selection, changedFirst} = runInNewContext(
  readFileSync(new URL("../investigation.js", import.meta.url), "utf8") + "\nArciInvestigation"
);
const ids = rows => Array.from(rows, row => row.task.id);
const task = (id, oldPass, newPass, errors = 0) => ({id, oldPass, newPass, errors});

test("the descriptive count uses all five rounds while a correction can erase exactly five declines", () => {
  const c = fixture().comparison;
  const original = JSON.stringify(c);
  for (const t of c.tasks) Object.freeze(t);
  Object.freeze(c.tasks);
  assert.deepEqual({...counts(c)}, {lower:11, higher:9, zero:3, sensitive:9});
  const suggestions = rank(c);
  assert.equal(suggestions.filter(s => s.drop === 1).length, 5);
  assert.equal(suggestions.filter(s => s.drop > 1).length, 6);
  const urgent = ["account-restore", "billing-receipt", "cancel-order"];
  assert.deepEqual(ids(suggestions).slice(0,3), urgent);
  assert.deepEqual([...selection(c, true).snapshot()].sort(), urgent.sort());
  assert.equal(selection(c, false).size, 0);
  assert.equal(JSON.stringify(c), original);
});

test("the map shows lower tasks first, then higher ones, and the unchanged tasks last", () => {
  const tasks = [task("a", 3, 3), task("b", 1, 2), task("c", 2, 2), task("d", 4, 0), task("e", 2, 1)];
  assert.deepEqual(Array.from(changedFirst(tasks), t => t.id), ["d", "e", "b", "a", "c"]);
});

test("errors cannot masquerade as declines, requirements survive gains and dual failures", () => {
  const c = {roundCount:5, errors:1, tasks:[
    task("up",3,4), task("zero",3,0), task("b",4,1), task("a",5,2),
    task("missing",5,0,1), task("both",0,0), task("required",1,0),
    task("better",0,2), task("steady",3,3), task("perfect",3,5)
  ]};
  const required = new Set(["required","better","both","perfect","missing"]);
  const list = rank(c, required);
  assert.deepEqual(ids(list), ["missing","required","both","better","zero","a","b","up"]);
  assert.deepEqual(Array.from(list, t => t.priority), [1,2,2,2,3,4,4,5]);
  assert.equal(list[0].drop, 0);
  assert.equal(list[1].reasons.length, 4);
  assert.deepEqual({...counts(c)}, {lower:4, higher:3, zero:2, sensitive:2});
  const blocked = selection(c, true);
  blocked.set("up", true);
  assert.equal(blocked.size, 0);
  assert.deepEqual(ids(rank(c)), ["missing","zero","required","a","b","up"]);
});

test("steady and all-failed suites have no spurious drops, private choices use exact IDs", () => {
  const c = {roundCount:2, tasks:[task("A",0,0),task("a",0,0),task("__proto__",0,0)]};
  assert.deepEqual(ids(rank(c)), []);
  assert.deepEqual(ids(rank(c, new Set(["A"]))), ["A"]);
  const choices = selection(c, false);
  for (const id of ["a","__proto__","unknown","a"]) choices.set(id,true);
  assert.equal(choices.size, 2);
  assert.equal(choices.has("A"), false);
  const snapshot = choices.snapshot();
  choices.set("a",false);
  assert.deepEqual([...choices.snapshot()], ["__proto__"]);
  choices.clear();
  assert.equal(choices.size,0);
  assert.equal(snapshot.size,2);
  assert.deepEqual(ids(rank({roundCount:2,tasks:[task("all",2,2)]},new Set(["all"]))), []);
});
