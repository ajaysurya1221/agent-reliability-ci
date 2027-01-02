// Only these two reviewed, synthetic JUnit reports are eligible for publication.
// Check the whole files, including the candidate's failure text, before copying.
import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFileSync} from "node:fs";

function report(arm, expected) {
  const file = new URL("../../tests/unit/integrations/real/deepeval/e2e-r1-" + arm + ".xml", import.meta.url);
  const xml = readFileSync(file, "utf8").replaceAll("\r\n", "\n");
  assert.equal(createHash("sha256").update(xml).digest("hex"), expected, "Review DeepEval " + arm + " before publishing");
  return xml;
}

export const reports = {
  baseline: report("baseline", "634c3d96df2d0513eaa36831f39dd4f2082e463962c66a80480e20f81df3b2f0"),
  candidate: report("candidate", "c2b317eeed66a0311e14830bb562133619481e8dc403f4dc2a38a2d2442689b7")
};

export const guide = "/guides/compare-deepeval-results/";

// Keep the checked guide shell (policy, navigation, typography and footer).
// Replace the search preview and article together, without copying the shell.
export function deepEvalGuide(template, origin, article) {
  const title = "Compare two DeepEval runs locally, without an account | ARCI";
  const description = "Save a pytest JUnit XML report for each version and compare them on your own computer. See which tests passed before and fail now. No account, no upload.";
  const url = origin + guide;
  const head = `<title>${title}</title>
<meta name="description" content="${description}">
<link rel="canonical" href="${url}">
<meta property="og:url" content="${url}">
<meta property="og:title" content="${title}">
<meta property="og:description" content="${description}">
<meta property="og:image" content="${url}deepeval.png">
<meta property="og:image:alt" content="Compare two saved DeepEval runs with ARCI. In this synthetic JUnit XML example, 20 of 20 tests of the old version pass and all 20 tests of the new one fail by design.">
`;
  const markers = ["<title>", '<meta property="og:image:width"', "<h1>", "</article>"];
  const [start, metadata, body, end] = markers.map(marker => template.indexOf(marker));
  assert(start > 0 && start < metadata && metadata < body && body < end, "Guide shell changed");
  return template.slice(0, start) + head + template.slice(metadata, body) + article + template.slice(end);
}
