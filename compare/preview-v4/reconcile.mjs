// Compare an operator-supplied site build and route log with the recovered public baseline.
// No network, account permissions or deployment capability. Equality covers observed routes only.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {join, resolve} from "node:path";
import {fileURLToPath} from "node:url";
import {checkPage} from "./preview.mjs";
import {digest} from "./selection.mjs";

const files = JSON.parse(readFileSync(new URL("baseline-v1.json", import.meta.url)));
const headers = {
  "x-content-type-options": "nosniff", "x-frame-options": "DENY",
  "referrer-policy": "no-referrer", "permissions-policy": "camera=(), microphone=(), geolocation=()"
};
const redirects = {
  "/compare": [301,"/"], "/compare/": [301,"/"],
  "/plan": [308,"/plan/"], "/plan/calculator": [308,"/plan/calculator/"], "/switch": [308,"/switch/"]
};
const origin = "https://arcievals.com";

export function reconcile(root, capture) {
  assert.equal(capture.origin, origin);
  const probes = new Map(capture.requests.map(r => [r.route,r]));
  assert.equal(probes.size, capture.requests.length, "Duplicate route");
  const requireProbe = (route, status) => {
    const entry = probes.get(route);
    assert(entry, "Missing response for " + route);
    assert.equal(entry.status, status, route);
    for (const [key,value] of Object.entries(headers)) {
      assert.equal(entry.headers[key], value, "Header mismatch " + key + " at " + route);
    }
    return entry;
  };
  const expected = [];
  for (const [file, sha] of Object.entries(files)) {
    const route = "/" + file.replace(/index\.html$/, "");
    const probe = requireProbe(route,200);
    assert.equal(probe.sha256,sha,"Unexpected public response at " + route);
    const path = join(root, file);
    let bytes;
    try {
      bytes = readFileSync(path);
    } catch (error) {
      if (file !== "404" || error.code !== "ENOENT") throw error;
      bytes = readFileSync(path + ".html");
    }
    assert.equal(digest(bytes),sha,"Build differs at " + route);
    if (file.endsWith(".html")) {
      const html = bytes.toString();
      expected.push(origin + route);
      checkPage(html);
      assert(html.includes('<link rel="canonical" href="' + origin + route + '">'));
    }
  }
  for (const [route,[status,target]] of Object.entries(redirects)) {
    assert.equal(requireProbe(route,status).headers.location,target,"Redirect mismatch " + route);
  }
  assert.equal(requireProbe("/llms.txt",404).sha256,files["404"],"Custom 404 mismatch");
  const sitemap = readFileSync(join(root,"sitemap.xml"),"utf8");
  const locations = Array.from(sitemap.matchAll(/<loc>([^<]+)<\/loc>/g), m => m[1]);
  assert.deepEqual(locations.sort(),expected.sort(),"Unexpected sitemap");
  return {pages:expected.length,files:Object.keys(files).length,redirects:Object.keys(redirects).length,
    custom404:true,sourceProvenanceVerified:false,authorized:false};
}

if (resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  assert.equal(process.argv.length,4,"Usage: node reconcile.mjs <unmodified site directory> <capture.json>");
  console.log(reconcile(process.argv[2],JSON.parse(readFileSync(process.argv[3]))));
}
