// Offline only. This overlay is deliberately independent of the publishing path.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {existsSync, mkdirSync, readFileSync, writeFileSync} from "node:fs";
import {dirname, join, posix, resolve} from "node:path";
import {fileURLToPath} from "node:url";
import {prepare} from "../calculator.mjs";
import {claimReview, evidence, render} from "./evidence.mjs";
import {digest, selection} from "./selection.mjs";

const source = JSON.parse(readFileSync(new URL("baseline-v1.json", import.meta.url)));
const destination = "evidence/low-disagreement/index.html";
const linked = new Set(["index.html", "switch/index.html", "plan/index.html"]);
const csp = /<meta http-equiv="Content-Security-Policy" content="([^"]+)">/;
const noindex = '<meta name="robots" content="noindex,nofollow,noarchive">';

export function checkPage(html) {
  const policy = html.match(csp)?.[1];
  assert(policy?.includes("default-src 'none'") && policy.includes("form-action 'none'"));
  for (const [,attributes,body] of html.matchAll(/<script([^>]*)>([\s\S]*?)<\/script>/gi)) {
    if (attributes.includes('type="application/ld+json"')) continue;
    assert(!/\bsrc\s*=/i.test(attributes), "External script");
    assert(policy.includes("connect-src 'none'"));
    const hash = createHash("sha256").update(body).digest("base64");
    assert(policy.includes("'sha256-" + hash + "'"), "Unpinned script");
  }
}

export function overlay(file, original) {
  const root = posix.dirname(file);
  const local = path => posix.relative(root, path);
  let html = original.replace(/<meta name="robots"[^>]*>/gi, "")
    .replace('<meta charset="utf-8">', '<meta charset="utf-8">\n' + noindex);
  assert(html.includes(noindex));
  // Keep hosted metadata and script bytes. Only translate links to captured pages.
  html = html.replace(/<script\b[\s\S]*?<\/script>|<a\s[^>]*>/gi, tag =>
    tag.startsWith("<a ") ? tag.replace(/href="(?:https:\/\/arcievals\.com)?\/([^"#?]*\/)?([?#][^"]*)?"/g,
      (_, path = "", suffix = "") => {
        const page = path + "index.html";
        assert(Object.hasOwn(source, page), "Uncaptured link " + page);
        return 'href="' + local(page) + suffix + '"';
      }) : tag);
  if (linked.has(file)) {
    const marker = "</ul></section>\n</main>";
    assert.equal(html.split(marker).length, 2, "Inspect changed guide section");
    const link = `<li><a href="${local(destination)}" target="_blank" rel="noopener noreferrer">Low-disagreement benchmarks</a></li>`;
    const guide = '<details id="release-guide"><summary>Try the released CLI</summary>\n' +
      '<p>In a fresh Python environment, run <code>pip install agent-reliability-ci==3.10.0</code> and then ' +
      '<code>arci check-change --example</code>. The example uses local data.</p>\n' +
      '<p>The Bellman research rule is pending confirmation and qualification. The budget in this research counts ' +
      'whole evaluation launches, including discovery. It does not cap model tokens or the price of a model switch. ' +
      'This preview leaves the calculator and CI command unchanged.</p></details>';
    html = html.replace(marker, "\n" + link + "</ul>\n" + guide + "</section>\n</main>");
  }
  if (file === "404") html = html.replaceAll('="/favicon.png"', '="favicon.png"');
  assert.equal(html.match(csp)?.[1], original.match(csp)?.[1]);
  checkPage(html);
  return html;
}

export function build(baseline, target, research) {
  assert(!existsSync(target), "Use a new preview path");
  const data = evidence();
  if (research) assert.deepEqual(selection(research), data, "Reviewed dataset differs");
  const files = new Map();
  assert.equal(digest(JSON.stringify(source)), "19acae3988bf8ebcbfb92f09e3d5284c9401e57556024b8897564940279fedc4", "Baseline inventory changed");
  for (const [file, expected] of Object.entries(source)) {
    assert(/^[a-zA-Z0-9/-]+(\.[a-z]+)?$/.test(file) && !file.startsWith("/"));
    const bytes = readFileSync(join(baseline, file));
    assert.equal(digest(bytes), expected, "Baseline mismatch " + file);
    if (file.endsWith(".html") || file === "404") {
      files.set(file === "404" ? "404.html" : file, overlay(file, bytes.toString()));
    } else if (file === "robots.txt") {
      files.set(file, "User-agent: *\nDisallow: /\n");
    } else {
      files.set(file, bytes);
    }
  }
  const html = render(data);
  checkPage(html);
  files.set(destination, html);
  files.set("evidence/low-disagreement/selection-v1.json", JSON.stringify(data, null, 2) + "\n");
  const out = prepare(target);
  const sums = [];
  for (const [name, content] of files) {
    const path = join(out, "site", name);
    mkdirSync(dirname(path), {recursive: true});
    writeFileSync(path, content, {flag: "wx"});
    sums.push(digest(content) + "  site/" + name);
  }
  const review = claimReview(data);
  writeFileSync(join(out, "CLAIMS-REVIEW.md"), review, {flag: "wx"});
  sums.push(digest(review) + "  CLAIMS-REVIEW.md");
  writeFileSync(join(out, "SHA256SUMS"), sums.sort().join("\n") + "\n", {flag: "wx"});
  return join(out, "site", destination);
}

if (resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  assert([4,5].includes(process.argv.length),
    "Usage: node compare/preview-v4/preview.mjs <baseline> <new external path> [PR97 checkout]");
  console.log("Private, offline only. Do not upload.\n" + build(...process.argv.slice(2)));
}
