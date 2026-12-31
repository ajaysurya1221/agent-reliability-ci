import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import test from "node:test";
import {runInNewContext} from "node:vm";

const source = readFileSync(new URL("../switch-math.js", import.meta.url), "utf8");
const {compute, check, quick} = runInNewContext(source + "\nSwitchMath");
const faq = {volume: 80000, failure: 10, oldRate: 95, newRate: 95.5, critical: false};
const billing = {volume: 20000, failure: 500, oldRate: 95, newRate: 93, critical: false};
const example = {current: 2, candidate: 1, groups: [faq, billing]};

test("equal volume-weighted success can hide higher total cost", () => {
  const {rows, ...summary} = compute(example);
  assert.deepEqual(JSON.parse(JSON.stringify(summary)), {
    current: 2, candidate: 1, volume: 100000, oldRate: 95, newRate: 95,
    oldTotal: 740000, newTotal: 836000, gross: 100000, impact: 196000, net: -96000,
    lowNet: -198000, highNet: 6000, critical: false,
    overhead:0, setup:0, months:12, monthlySetup:0, oldPerfect:false, newPerfect:false,
    zero:false, zeroGroups:[], edits:[], direction:0, pivot:{index:1, price:260},
  });
  const shared = {current:2, candidate:1, oldPerfect:false, newPerfect:false, zero:false,
    oldPass:null, newPass:null, trials:null};
  assert.deepEqual({...rows[0]}, {...faq, ...shared, extra:-400, impact:-4000, net:84000,
    breakEven:10, direction:1, gridLimit:10, portfolioLimit:-12.5, pivot:250});
  assert.deepEqual({...rows[1]}, {...billing, ...shared, extra:400, impact:200000, net:-180000,
    breakEven:.2, direction:-1, gridLimit:0, portfolioLimit:1.04, pivot:260});
  assert.equal(compute({...example, groups: [faq, {...billing, failure: 260}]}).net, 0);
});

test("every wrong value is named with its own field and group, and a complete scenario has none", () => {
  const where = input => Array.from(check(input), ({field, group, note}) => [field, group, note !== ""]);
  assert.deepEqual(where(example), []);
  assert.deepEqual(where({...example, current: "-1", setup: "x", months: "12", groups: [faq, {...billing, volume: "0", oldRate: "101"}]}),
    [["current", null, true], ["setup", null, true], ["volume", 1, true], ["oldRate", 1, true]]);
  assert.equal(compute({...example, current: "-1"}).error, check({...example, current: "-1"})[0].error);
});

test("independent penalty sensitivity covers opposite changes even when their costs cancel", () => {
  const groups = [faq, {...faq, newRate: 94.5}];
  const result = compute({current: 0, candidate: 0, groups});
  assert.equal(result.impact, 0);
  assert.equal(result.net, 0);
  assert.equal(result.lowNet, -4000);
  assert.equal(result.highNet, 4000);
});

test("signed break-even drops include uneconomic cases outside 0–100", () => {
  const group = {...faq, volume: 100, oldRate: 80, newRate: 100};
  const dearer = compute({current: 0, candidate: 1, groups: [group]});
  assert.equal(dearer.gross, -100);
  assert.equal(dearer.net, 100);
  assert.equal(dearer.lowNet, 0);
  assert.equal(dearer.highNet, 200);
  assert.equal(dearer.rows[0].breakEven, -10);
  assert.equal(compute({current: 21, candidate: 0, groups: [group]}).rows[0].breakEven, 210);
  assert.equal(compute({current: 1, candidate: 1, groups: [group]}).rows[0].breakEven, 0);
});

test("critical means any candidate failure, including an improvement with fractional failures", () => {
  const group = {...faq, volume: 1, critical: true};
  const result = compute({...example, groups: [group, billing]});
  assert.equal(result.critical, true);
  assert.equal(result.rows[0].extra, -.005);
  assert.equal(result.rows[0].critical, true);
  const clean = compute({...example, groups: [{...group, newRate: 100}, billing]});
  assert.equal(clean.critical, false);
  assert.equal(clean.rows[0].critical, true);
});

test("exact break-even for decimal strings and tiny numeric prices", () => {
  const group = {volume: " 100000 ", oldRate: "94.8", newRate: "92.8", failure: "10", critical: false};
  const result = compute({current: ".3", candidate: "0.1", groups: [group]});
  assert.equal(result.net, 0);
  assert.equal(result.rows[0].net, 0);
  assert.equal(result.rows[0].breakEven, 2);
  assert.equal(result.rows[0].extra, 2000);
  assert.equal(result.lowNet, -10000);
  assert.equal(result.highNet, 10000);
  const tiny = compute({current: 1e-8, candidate: "0", groups: [{...group, failure: "0.00000050"}]});
  assert.equal(tiny.gross, .001);
  assert.equal(tiny.net, 0);
  assert.equal(tiny.rows[0].breakEven, 2);
});

test("aggregate small differences exactly even at maximum spend and volume", () => {
  const row = {volume: 1e9, oldRate: 0, newRate: 0, failure: 1e6, critical: false};
  const groups = Array(20).fill(row);
  groups[0] = {...row, newRate: "0.000000000000001"};
  const result = compute({current: 1e6, candidate: 1e6, groups});
  assert.equal(result.volume, 2e10);
  assert.equal(result.oldTotal, 4e16);
  assert.equal(result.net, .01);
  assert.equal(result.lowNet, .005);
  assert.equal(result.highNet, .015);
});

test("imported fractions stay exact through break-even and aggregation with percentage groups", () => {
  const third = {volume: 600, failure: 3, oldPass: "2", newPass: "1", trials: "3", critical: true};
  const gain = {volume: 600, failure: 3, oldPass: 6, newPass: 9, trials: 9, critical: true};
  const flat = {volume: 600, failure: 3, oldRate: 50, newRate: 50, critical: false};
  const result = compute({...example, groups: [third, gain, flat]});
  assert.equal(result.rows[0].net, 0);
  assert.equal(result.rows[0].extra, 200);
  assert.equal(result.rows[0].oldRate, 200 / 3);
  assert.equal(result.rows[1].newRate, 100);
  assert.equal(result.impact, 0);
  assert.equal(result.oldRate, result.newRate);
  assert.equal(result.net, 1800);
  assert.equal(result.lowNet, 1200);
  assert.equal(result.highNet, 2400);
  assert.equal(result.critical, true);
  assert.equal(compute({...example, groups: [gain]}).critical, false);
});

test("imported counts must be complete, consistent and separate from manual rates", () => {
  const group = {volume: 40, failure: 1, oldPass: 0, newPass: 100000, trials: 100000, critical: false};
  assert.equal(compute({...example, groups: [group]}).newRate, 100);
  for (const edits of [{oldPass: -1}, {newPass: 100001}, {oldPass: 6.2}, {newPass: ""},
    {trials: 0}, {trials: 100001}, {trials: undefined}, {oldRate: 95}, {newRate: 100}]) {
    const result = compute({...example, groups: [{...group, ...edits}]});
    assert.match(result.error, /Group 1/);
    assert.equal(result.rows, undefined);
  }
});

test("reject incomplete groups and malformed or out-of-range values before returning a result", () => {
  function reject(input) {
    const result = compute(input);
    assert.deepEqual(Object.keys(result), ["error"]);
    assert.match(result.error, /\w+/);
  }
  reject(null);
  reject({});
  for (const groups of [[], null, {}, [null], Array(2), Array(21).fill(faq)]) {
    reject({...example, groups});
  }
  for (const value of [null, false, "", " ", [], {}, -1, NaN, Infinity, "1e-5", "0x10", "1,000",
    ".000000001", 1e-9, "1000000.00000001", "0".repeat(10000)]) {
    reject({...example, current: value});
    reject({...example, candidate: value});
    reject({...example, groups: [{...faq, failure: value}]});
  }
  for (const edits of [{volume: 0}, {volume: 1.25}, {volume: 1e9 + 1}, {failure: 0},
    {oldRate: -1}, {oldRate: "101"}, {newRate: ""}, {newRate: "100.000000000000001"},
    {critical: undefined}, {critical: "false"}, {critical: 1}]) {
    const input = {...example, groups: [billing, {...faq, ...edits}]};
    reject(input);
    assert.match(compute(input).error, /Group 2/);
  }
});

test("ignore identifiers and leave caller data intact", () => {
  const group = Object.freeze({...faq, name: "private"});
  const input = Object.freeze({...example, groups: Object.freeze([group])});
  const result = compute(input);
  assert.equal(result.rows.length, 1);
  assert.doesNotMatch(JSON.stringify(result), /private/);
});

test("quick break-even treats costs exactly and never extrapolates past monthly volume", () => {
  const input = {volume:100000, current:"2", candidate:"1", failure:50};
  assert.deepEqual({...quick(input)}, {positive:true, discount:100000, loss:2, tie:2000, first:2001});
  assert.deepEqual({...quick({...input, candidate:2})}, {positive:false, discount:0, loss:0, tie:0, first:1});
  assert.deepEqual({...quick({...input, candidate:3})}, {positive:false, discount:-100000, loss:-2, tie:null, first:0});
  assert.deepEqual({...quick({...input, failure:1})}, {positive:true, discount:100000, loss:100, tie:100000, first:null});
  assert.deepEqual({...quick({...input, failure:.1})}, {positive:true, discount:100000, loss:1000, tie:null, first:null});
  const tiny = quick({volume:3, current:".00000003", candidate:".00000002", failure:".00000002"});
  assert.equal(tiny.first, 2);
  assert.equal(tiny.tie, null);
  assert.ok(quick(null).error);
  for (const values of [{failure:0}, {failure:""}, {failure:"1e-4"}, {volume:0}, {volume:"1.0"},
    {current:null}, {candidate:false}, {candidate:"  "}, {failure:1e9}]) {
    assert.ok(quick({...input,...values}).error);
  }
});

test("per-workflow prices and setup add exactly once with fractional per-request allocation", () => {
  const group = {...faq, volume:1, oldRate:97, newRate:97, current:"", candidate:""};
  const input = {current:2, candidate:1, setup:2, overhead:1, months:3,
    groups:[group,{...group, volume:2, current:3, candidate:2.5}]};
  const s = compute(input);
  assert.equal(s.gross, 2);
  assert.equal(s.impact, 0);
  assert.equal(s.oldTotal, 8.9);
  assert.equal(s.newTotal, 257/30);
  assert.equal(s.net, 1/3);
  assert.equal(s.lowNet, s.net);
  assert.equal(s.highNet, s.net);
  assert.equal(s.monthlySetup, 2/3);
  assert.equal(s.rows[0].net, 4/9);
  assert.equal(s.rows[1].net, -1/9);
  assert.equal(s.rows[0].breakEven, 40/9);
  assert.equal(s.rows[0].gridLimit, 4);
  assert.equal(s.rows[1].gridLimit, -1);
  assert.equal(compute({...input, setup:3}).net, 0);
  assert.ok(compute({...input, setup:"3.00000001"}).net < 0);
  for (const values of [{months:""}, {months:0}, {months:1.5}, {months:1201}, {months:undefined},
    {overhead:"-1"}, {setup:false}, {setup:"1000000000.1"}, {overhead:"1.000000001"},
    {groups:[{...group, current:"foo"}]}, {groups:[{...group, candidate:null}]}]) {
    assert.ok(compute({...input, ...values}).error);
  }
});

test("half-point limit stays below a displayed grid boundary even when Number rounds up", () => {
  const groups = [{...faq, volume:1e9, failure:200}];
  const full = compute({...example, groups});
  assert.equal(full.rows[0].gridLimit, .5);
  const tiny = compute({...example, groups, setup:"0.00000001", months:1200});
  assert.equal(tiny.rows[0].breakEven, .5);
  assert.equal(tiny.rows[0].gridLimit, 0);
});

test("closest positive price pivot can come from a group where failures fall", () => {
  const groups = [{...faq, volume:100, oldRate:90, newRate:100},
    {...billing, volume:100, oldRate:90, newRate:89, failure:20}];
  const s = compute({current:1, candidate:1.30, groups});
  assert.equal(s.net, 20);
  assert.equal(s.rows[0].pivot, 8);
  assert.equal(s.rows[1].pivot, 40);
  assert.deepEqual({...s.pivot}, {index:0, price:8});
  const allGain = compute({...example, groups:[groups[0]]});
  assert.equal(allGain.pivot, null);
  assert.equal(compute({current:1, candidate:1, groups:[groups[0]]}).pivot, null);
});

test("exact regrade tie and tiny reversal use the original counts and transition costs", () => {
  const groups = [{volume:1, failure:1, oldPass:2, newPass:3, trials:3, critical:true}];
  const tied = compute({...example, groups, setup:1, months:1});
  assert.equal(tied.edits[0].net, 0);
  assert.equal(tied.edits[0].reversal, false);
  const tiny = compute({...example, groups, setup:"1.00000001", months:1});
  assert.equal(tiny.edits[0].net, -1e-8);
  assert.equal(tiny.edits[0].reversal, true);
  const veto = compute({...example, groups:[{...groups[0],oldPass:3}]});
  assert.equal(veto.edits[0].arm,"new");
  assert.equal(veto.edits[0].critical,true);
  const clears = compute({current:0, candidate:1, groups:[{...groups[0],oldPass:0,newPass:2}]});
  assert.equal(clears.edits[0].arm,"new");
  assert.equal(clears.edits[0].critical,false);
});
