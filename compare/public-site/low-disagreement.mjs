// The simulation study. Its page comes from ../preview-v4 with checked numbers. The changes below are exact: each one must
// match once, or the build stops. Visitors read ship, stop and can’t tell yet in place of the program's own words.
import {change} from "./tool.mjs";
import {footer, hash, header, origin, read, theme} from "./shell.mjs";

export const route = "/evidence/low-disagreement/";
export const imageAlt = "In simulations, an experimental ARCI rule was right in 43% of the tests, a simpler check in 42%.";

const words = [
  ["Low-disagreement benchmarks · ARCI research preview", "When AI agents rarely disagree: a simulation study | ARCI"],
  ['<meta name="robots" content="noindex,nofollow,noarchive">', `<link rel="canonical" href="${origin}${route}">`],
  ["Explore correct decisions, launch costs and limitations in a registered synthetic comparison of Bellman and agentstats K10.",
    "We simulated AI agent versions that rarely disagree. In the main set, an experimental ARCI rule was right in 43% of the tests, a simpler check in 42%."],
  ["When agents rarely disagree", "When AI agents rarely disagree"],
  ['<div class="intro">', '<div class="intro band">'],
  ["The correct decision is PASS.", "The correct decision is “ship”."],
  ["Correct decisions include PASS below the margin and BLOCK above it. Inconclusive results and errors stay in the denominator.",
    "The correct decision is “ship” below the margin and “stop” above it. “Can’t tell yet” and errors stay in the total, and they are not correct."],
  ['<th scope="col">Inconclusive</th>', '<th scope="col">Can’t tell yet</th>'],
  ['<option value="inconclusive">Inconclusive</option>', '<option value="inconclusive">Can’t tell yet</option>'],
  ["At 0.50× and 0.75×, a wrong verdict is a false BLOCK. At 1.25× it is a false PASS.", "At 0.50× and 0.75×, a wrong decision is a wrong “stop”. At 1.25× it is a wrong “ship”."],
  [" false PASS checks and ", " checks for a wrong “ship” and on "],
  [" false BLOCK checks.</strong>", " for a wrong “stop”.</strong>"],
  ['<th colspan="2" scope="colgroup">False PASS</th>', '<th colspan="2" scope="colgroup">Wrong ship</th>'],
  ['<th colspan="2" scope="colgroup">False BLOCK</th>', '<th colspan="2" scope="colgroup">Wrong stop</th>'],
  ["the limits are 1/72 for PASS and 1/50 for BLOCK.", "the limits are 1/72 for a wrong “ship” and 1/50 for a wrong “stop”."],
  // the names of the other rules in the table
  ['<p class="sub" id="definition">', '<p class="sub">PR #95 and Ledger Apex are two other rules that we tried for ARCI. v2 + ledger is ARCI’s rule from that time, with a limit on the average number of launches.</p>\n<p class="sub" id="definition">'],
  // the two long tables keep their heading in view
  ['<div class="scroll" role="region" aria-label="Dedicated comparison"', '<div class="scroll tall" role="region" aria-label="Dedicated comparison"'],
  ['<div class="scroll" role="region" aria-label="Independent K10 development results"', '<div class="scroll tall" role="region" aria-label="Independent K10 development results"']
];
const script = [
  ["A wrong decision is a false BLOCK below the margin or a false PASS above it.", "A wrong decision is a wrong “stop” below the margin or a wrong “ship” above it."],
  ["The rule stopped without enough evidence to make a decision.", "The rule ended without enough evidence for a decision."]
];

export function lowDisagreementPage(html, published) {
  for (const [from, to] of words) html = change(html, from, to);
  html = change(html, '<p class="label">ARCI &nbsp; / &nbsp; Private research preview</p>', `<p class="kind"><a href="/research/">Research</a>, simulation study published ${published}</p>`);
  // This page pins its one stylesheet and its one script by hash. Keep that stricter policy.
  const [, sheet] = html.match(/<style>([\s\S]*?)<\/style>/), newSheet = "\n" + theme + read("prose.css") + read("evidence.css");
  html = change(html, "style-src 'sha256-" + hash(sheet) + "'", "style-src 'sha256-" + hash(newSheet) + "'; font-src data:");
  html = change(html, "<style>" + sheet, "<style>" + newSheet);
  const [, code] = html.match(/<script>([\s\S]*?)<\/script>/), newCode = script.reduce((out, [from, to]) => change(out, from, to), code);
  html = change(html, "script-src 'sha256-" + hash(code) + "'", "script-src 'sha256-" + hash(newCode) + "'");
  html = change(html, "<script>" + code, "<script>" + newCode);
  return html.replaceAll('class="cta"', 'class="btn"')
    .replace(/<link rel="icon"[^>]*>/, '<link rel="icon" href="/favicon.png">')
    .replace(/<header>[\s\S]*?<\/header>/, () => header(route))
    .replace(/<footer>[\s\S]*?<\/footer>/, () => footer(route));
}
