// Stage only named, public assets. Never walk a checkout for upload candidates.
import assert from "node:assert/strict";
import {readFileSync, writeFileSync, mkdirSync, readdirSync} from "node:fs";
import {join, relative} from "node:path";
import {createHash} from "node:crypto";
import {build} from "./build.mjs";
import {prepare, stageCalculator} from "./calculator.mjs";
import {hostedCalculator, redirectPage} from "./hosting.mjs";

const dest = process.argv[2];
assert(dest && process.argv.length === 3, "Usage: node compare/stage.mjs <new external directory>");
const read = file => readFileSync(new URL(file, import.meta.url));
const page = build();
assert.equal(read("index.html").toString().replaceAll("\r\n", "\n"), page, "Rebuild compare/index.html first");
const image = read("social-card.png");
assert.deepEqual([image.readUInt32BE(16), image.readUInt32BE(20)], [1200, 630]);
const inputs = {
  "index.html": page, "social-card.png": image,
  "LICENSE": read("../LICENSE"), "NOTICE": read("../NOTICE")
};
const out = prepare(dest);
const pages = join(out, "pages");
stageCalculator(pages);
function emit(dir, files) {
  mkdirSync(dir);
  for (const [name, contents] of Object.entries(files)) {
    writeFileSync(join(dir, name), contents, {flag: "wx"});
  }
}
emit(join(pages, "compare"), inputs);
emit(join(out, "space"), {...inputs, "README.md": read("space.md")});
const site = join(out, "site");
emit(site, {
  "index.html": build("site"), "social-card.png": image, LICENSE: inputs.LICENSE, NOTICE: inputs.NOTICE,
  "_redirects": "/compare / 301\n/compare/ / 301\n",
  "_headers": "/*\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: no-referrer\n" +
    "  X-Frame-Options: DENY\n  Permissions-Policy: camera=(), microphone=(), geolocation=()\n"
});
emit(join(site, "switch"), {"index.html": build("site-switch")});
emit(join(site, "plan"), {"index.html": build("site-plan")});
// Keep pages/ untouched for the pinned verifier and offline browser checks.
// Only site/ ships on Cloudflare. The two redirects replace the old Pages HTML.
emit(join(site, "plan", "calculator"), {
  "index.html": hostedCalculator(readFileSync(join(pages, "index.html"), "utf8")),
  "social-card.png": readFileSync(join(pages, "social-card.png"))
});
emit(join(out, "redirects"), {"index.html": redirectPage("calculator")});
emit(join(out, "redirects", "compare"), {"index.html": redirectPage("compare")});
emit(join(out, "offline"), {
  "ARCI-Switch.html": build("switch"), LICENSE: inputs.LICENSE, NOTICE: inputs.NOTICE
});
const sums = [];
for (const dir of ["pages", "space", "offline", "site", "redirects"]) {
  for (const entry of readdirSync(join(out, dir), {recursive: true, withFileTypes: true})) {
    if (!entry.isFile()) continue;
    const path = join(entry.parentPath, entry.name);
    const digest = createHash("sha256").update(readFileSync(path)).digest("hex");
    sums.push(digest + "  " + relative(out, path).replaceAll("\\", "/"));
  }
}
writeFileSync(join(out, "SHA256SUMS"), sums.sort().join("\n") + "\n", {flag: "wx"});
console.log("Staged " + sums.length + " files locally. No upload or branch update.");
