import assert from "node:assert/strict";

// Compare, Switch and Plan each contain the same three tools. Both alternative
// panels need their own level-two heading when opened below the Plan title.
export function themeFixes(html, path) {
  if (!["/", "/switch/", "/plan/"].includes(path)) return html;
  for (const text of ["What drop should the test catch?", "Test one group from Switch"]) {
    const heading = "<h3>" + text + "</h3>";
    assert.equal(html.split(heading).length, 2, "Expected one Plan heading for " + text);
    html = html.replace(heading, "<h2>" + text + "</h2>");
  }
  return html;
}
