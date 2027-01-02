// The home page and the shared parts of arcievals.com, without a browser.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";
import {runInNewContext} from "node:vm";
import test from "node:test";
import {homePage, title} from "../public-site/home/home.mjs";
import {researchPage} from "../public-site/research.mjs";
import {footer, header, theme} from "../public-site/shell.mjs";

const html = homePage();
const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(match => match[1]);

test("the home page pins both scripts, asks no server for anything and stays small", () => {
  const policy = html.match(/Content-Security-Policy" content="([^"]+)"/)[1];
  assert.equal(scripts.length, 2);
  for (const script of scripts) assert(policy.includes("'sha256-" + createHash("sha256").update(script).digest("base64") + "'"));
  for (const rule of ["default-src 'none'", "connect-src 'none'", "form-action 'none'", "font-src data:"]) assert(policy.includes(rule), rule);
  assert.doesNotMatch(policy, /https?:|\*/);
  assert.doesNotMatch(html, /<script[^>]+src=|<link[^>]+stylesheet|@import|url\((?!["']?(?:data:|#))|<iframe|<img/i);
  assert.doesNotMatch(html.replace(/<!--\/?email_off-->/g, ""), /<!--/, "No notes to the owner on the public page");
  assert(Buffer.byteLength(html) < 245_000);
  assert(html.includes("<title>" + title + "</title>") && title === "AI agent regression testing | ARCI");
});

test("old links to the tool leave the home page before it is drawn and its own links stay", () => {
  function open(fragment, redirectCount = 0) {
    const root = {}, location = {hash:fragment && "#" + fragment, replace(url) { this.url = url; }};
    runInNewContext(scripts[0], {location, addEventListener() {}, matchMedia:() => ({matches:false}), document:{documentElement:root},
      performance:{getEntriesByType:() => [{redirectCount}]}});
    return location.url ?? root.className;
  }
  for (const name of ["memo","review","written","replay","quick","experiment","landing","cov-detail"]) assert.equal(open(name), "/compare/?#" + name);
  for (const [name, url] of [["overview","/compare/?"], ["compare","/compare/?"], ["switch","/switch/"], ["switch-example","/switch/"], ["plan","/plan/"]]) assert.equal(open(name), url);
  for (const [name, url] of [["own","/setup/#own"], ["own=20,95,10,20","/setup/#own=20,95,10,20"], ["answers","/setup/#answers"], ["try","/setup/#try"], ["broke","/research/real-test/#broke"],
    ["real-test","/research/real-test/#broke"], ["tested","/trust/#tested"], ["saved","/compare/?"]]) assert.equal(open(name), url);
  assert.equal(open(""), "js");
  // A browser that remembers the old redirect from /compare/ lands here. It wanted the tool.
  assert.equal(open("", 1), "/compare/?");
  assert.equal(open("memo", 1), "/compare/?#memo");
  assert.equal(open("how", 1), "js");
  for (const name of ["run","setup","how","proof","live","limits","luck","decide","approve","not-a-developer","guides","owner","main","constructor","switchboard","//example.com"]) assert.equal(open(name), "js");
});

test("every page can reach every other page, and tools protect the links that leave them", () => {
  const paths = ["/","/setup/","/trust/","/compare/","/switch/","/plan/","/plan/calculator/","/research/","/research/live-test/","/research/random-launch-order/","/research/missing-grades/","/research/agent-evaluation-audit/","/case-studies/evaluation-coverage/",
    "/guides/ai-agent-regression-testing/","/guides/compare-llm-evals/","/guides/compare-deepeval-results/","/guides/llm-switching-costs/"];
  // The simulation study is a note for researchers. The research page links to it, the footer does not.
  const note = "/evidence/low-disagreement/";
  assert(researchPage().includes(`href="${note}"`));
  for (const path of [...paths, note]) {
    for (const target of paths) assert(footer(path).includes(`href="${target}"`), path + " → " + target);
    assert(!footer(path).includes(`href="${note}"`), path);
    const names = [...header(path).matchAll(/<li><a [^>]*>([^<]+)</g)].map(match => match[1]);
    const tool = ["/compare/","/switch/","/plan/"].includes(path);
    const planning = tool || path.startsWith("/plan/");
    assert.deepEqual(names, ["How it works","Evidence","Compare results",...(planning ? ["Switch","Plan"] : ["GitHub"])]);
    assert(header(path).includes('href="/setup/"'), path);
    const links = [...(header(path) + footer(path)).matchAll(/<a ([^>]*)>/g)].map(match => match[1]).filter(link => !/target=|mailto:|href="#/.test(link));
    for (const link of links) assert.equal(/data-view=|data-leaves/.test(link), tool, link);
  }
  // The one address is the name of the SVG format, which no browser loads.
  assert(theme.includes("font/woff2;base64,") && !/https?:/.test(theme.replace("xmlns='http://www.w3.org/2000/svg'", "")));
  assert.match(readFileSync(new URL("../public-site/art/RedHatFont-LICENSE.txt", import.meta.url), "utf8"), /SIL OPEN FONT LICENSE/);
});
