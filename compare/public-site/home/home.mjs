// Builds the home page. The picture on it is a recorded test from this repository (record.mjs),
// drawn by ARCI's own rule (rule.js). still.json holds the finished first view, so the page reads
// the same without JavaScript.
import assert from "node:assert/strict";
import {early, footer, github, hash, header, maintainer, read as shared, theme} from "../shell.mjs";
import {dots, key as dotsKey} from "../missing.mjs";
import {bars, hundred, once, picture} from "./proof.mjs";
import {data} from "./record.mjs";

const read = file => shared("home/" + file);

export const title = "AI agent regression testing | ARCI";
export const description = "Regression testing for AI agents. ARCI runs the old and the new version on the same tasks and answers ship, stop or can’t tell yet. Free and open source.";
export const cardAlt = "Did that change make your AI agent worse? One real test: the old version passed all 96 task runs, the new one 70 of 96. ARCI’s answer: stop.";
export const identity = JSON.stringify({"@context":"https://schema.org", "@type":"WebSite", name:"ARCI",
  alternateName:["ARCI Evals", "Agent Reliability CI", "agent-reliability-ci"], url:"https://arcievals.com/", maintainer,
  about:{"@type":"SoftwareSourceCode", name:"agent-reliability-ci", description:"AI agent regression testing for CI", codeRepository:github,
    programmingLanguage:"Python", license:"https://www.apache.org/licenses/LICENSE-2.0", sameAs:[github, "https://pypi.org/project/agent-reliability-ci/"]}});

// Runs before anything is drawn. The page is complete without it.
const start = `
(function (root) {
  // The Compare tool used to live on this page. Its old links go on to its new address.
  // /compare/ used to redirect here, and a browser may remember that for good. The bare "?" is
  // a new address to its cache. A visit that was redirected here was meant for the tool.
  function moved() {
    var h = location.hash.slice(1), visit = performance.getEntriesByType('navigation')[0];
    var to = /^(memo|review|written|replay|quick|experiment|landing|cov-detail)$/.test(h) ? '/compare/?#' + h :
      /^(overview|compare)$/.test(h) || (!h && visit && visit.redirectCount) ? '/compare/?' : /^switch(-example)?$/.test(h) ? '/switch/' : h === 'plan' ? '/plan/' : '';
    if (to) { root.hidden = true; location.replace(to); }
    return to;
  }
  addEventListener('hashchange', moved);
  if (!moved()) root.className = 'js';
})(document.documentElement);
` + early.trimStart();

// The script without the lines that hold just a note, and without indents.
export const script = "\n" + ["rule.js", "scene.js"].map(read).join("\n").concat("\nconst DATA = " + JSON.stringify(data) + ";\n\n" + read("page.js"))
  .replace(/^\s*\/\/.*\n/gm, "").replace(/\n\s+/g, "\n");

// The styles without their notes and indents. The licence of the fonts stays.
const light = css => css.replace(/\/\*(?! Red Hat Display)[\s\S]*?\*\//g, "").replace(/\n\s+/g, "\n");

// Write the finished first view into the empty places of the template.
export function finish(html, still = JSON.parse(read("still.json"))) {
  for (const [id, {inside, box}] of Object.entries(still)) {
    const place = new RegExp(`(<(\\w+)\\b[^>]*\\bid="${id}"[^>]*)></\\2>`);
    assert.equal(html.match(new RegExp(place, "g"))?.length, 1, "One empty place for #" + id);
    html = html.replace(place, (_, open, tag) => open + (box ?? "") + ">" + inside + "</" + tag + ">");
  }
  return html;
}

export function homePage(still) {
  const counted = JSON.parse(shared("../../research/compare-check/terminal-bench.json"));
  const fill = {
    dots:dots(counted, 70), dotsKey:dotsKey(counted),
    picture, once, onceDots:hundred(once), noneDots:hundred(0), bars,
    title, description, cardAlt, identity, start, js:script, header:header("/"), footer:footer("/"), css:light(theme + read("field.css") + read("style.css")),
    policy:"default-src 'none'; script-src " + [start, script].map(s => "'sha256-" + hash(s) + "'").join(" ") +
      "; style-src 'unsafe-inline'; img-src 'self' data:; font-src data:; base-uri 'none'; form-action 'none'; connect-src 'none'; object-src 'none'"
  };
  const html = finish(read("page.html").replace(/\n +(?=<)/g, "\n"), still) // without indents
    .replace(/\{\{(\w+)\}\}/g, (_, key) => { assert(Object.hasOwn(fill, key), "No such slot: " + key); return fill[key]; });
  const words = html.replace(/<(style|script)>[\s\S]*?<\/\1>/g, "").replace(/<[^>]+>/g, " ");
  assert.doesNotMatch(words, /margin of|non-inferior|anytime|wealth|paired round|trusted by|guaranteed/i, "A word the page must not use");
  assert(Buffer.byteLength(html) < 220_000, "The home page is too heavy");
  return html;
}
