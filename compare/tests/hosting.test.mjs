import assert from "node:assert/strict";
import {execFileSync} from "node:child_process";
import {createHash} from "node:crypto";
import test from "node:test";
import {Script} from "node:vm";
import {hostedCalculator, redirectPage, siteRoot} from "../hosting.mjs";

const calculator = "https://arci-switch.pages.dev/plan/calculator/";
const scripts = html => Array.from(html.matchAll(/<script>([\s\S]*?)<\/script>/g), m => m[1]);
function checkPolicy(html) {
  assert.ok(html.includes('<meta name="referrer" content="no-referrer">'));
  assert.ok(html.includes("connect-src 'none'") && html.includes("form-action 'none'"));
  assert.doesNotMatch(html, /<script[^>]+src=|<iframe/i);
  for (const script of scripts(html)) {
    assert.ok(html.includes("'sha256-" + createHash("sha256").update(script).digest("base64") + "'"));
  }
}

test("Cloudflare reuses the verified calculator scripts verbatim and updates the public links", () => {
  const source = execFileSync("git", ["show", "e6128e197d66edfaae823a00af3dce7919d8cc77:index.html"], {
    cwd: new URL("../../", import.meta.url), encoding: "utf8",
    env: {...process.env, GIT_NO_LAZY_FETCH: "1", GIT_NO_REPLACE_OBJECTS: "1"}
  }).replaceAll("3.9.0", "3.10.0");
  const html = hostedCalculator(source);
  checkPolicy(html);
  assert.deepEqual(scripts(html), scripts(source));
  assert.equal(html.match(/https:\/\/arci-switch\.pages\.dev\/plan\/calculator\//g).length, 4);
  assert.ok(html.includes('rel="canonical" href="' + calculator + '"'));
  assert.ok(html.includes('href="/plan/" aria-current="location"'));
  assert.ok(html.includes('href="/">Compare') && html.includes('href="/switch/">Switch'));
  assert.ok(!html.includes("github.io"));
  const ids = html.split("<body>")[1].split("<script>")[0].match(/\bid="[^"]+"/g);
  assert.equal(ids.length, new Set(ids).size);
});

function runStub(kind, search = "", hash = "") {
  const html = redirectPage(kind);
  const elements = {warning: {hidden: true}, next: {}};
  const location = {search, hash, replace(url) { this.url = url; }};
  const script = new Script(scripts(html)[0]);
  script.runInNewContext({location, URL, URLSearchParams, document: {getElementById: key => elements[key]}});
  if (!elements.warning.hidden) {
    assert.equal(location.url, undefined);
    return {warning: true, link: elements.next.href};
  }
  return location.url;
}

test("GitHub compatibility pages use fixed fallback targets and replace the current history entry", () => {
  for (const [kind, url] of [["compare", siteRoot], ["calculator", calculator]]) {
    const html = redirectPage(kind);
    checkPolicy(html);
    assert.equal(scripts(html).length, 1);
    assert.ok(html.includes('name="robots" content="noindex"'));
    assert.ok(html.includes('rel="canonical" href="' + url + '"'));
    assert.ok(html.includes('<noscript>') && html.includes('href="' + url + '" rel="noreferrer"'));
    assert.equal(runStub(kind, "?next=https://invalid.example&cost=1234", "#%E0%A4%A"), url);
    assert.equal(runStub(kind, "?ref=team", "#//example.com"), url);
  }
  for (const [shortcut, suffix] of [["switch", "switch/"], ["switch-example", "switch/#switch-example"],
    ["review", "#review"], ["memo", "#memo"], ["written", "#written"], ["unknown", ""]]) {
    assert.equal(runStub("compare", "?tasks=500&file=private", "#" + shortcut), siteRoot + suffix);
  }
});

test("all 144 calculator presets and the table view survive the move", () => {
  for (const tasks of [50, 96, 200, 500]) for (const differ of [5, 10, 20]) {
    for (const loss of [0, 3, 5, 10]) for (const target of [80, 90, 95]) {
      const plan = "?" + new URLSearchParams({tasks, differ, loss, target, view: "table"});
      assert.equal(runStub("calculator", plan + "&cost=private", "#compare"), calculator + plan + "#compare");
    }
  }
});

test("normalize old valid forms, withhold invalid values and warn before substituting defaults", () => {
  const run = query => runStub("calculator", query, "#%72eproduce");
  assert.equal(run("?tasks=0096&loss=5+pt&target=80%25&differ=010%25"),
    calculator + "?tasks=96&differ=10&loss=5&target=80#reproduce");
  assert.equal(run("?loss=00%25&view=unknown"), calculator + "?loss=0#reproduce");
  for (const value of ["asset-name", "%3Cscript%3E", "89", "96.0", "", "500%23cost"]) {
    assert.deepEqual(run("?tasks=" + value + "&target=95"), {warning: true, link: calculator + "?target=95#reproduce"});
  }
});
