// One box with a Copy button for every command and file that a reader would copy. A box that shows an output stays a plain <pre>.
import assert from "node:assert/strict";
import {hash, read} from "./shell.mjs";

export const copyScript = read("copy.js");
export const code = (text, id = "") => `<div class="code"><pre tabindex="0"><code${id && ` id="${id}"`}>${text}</code></pre>` +
  '<button type="button" aria-live="polite" hidden>Copy</button></div>';

// The last step of the build. A long line wraps with an indent, so that its rest never looks like a new command, and it
// never breaks inside a name like agent-reliability-ci or after the dashes of an option. In YAML the indent has a meaning,
// so the rest of a line never starts further left than the line.
const indent = line => line.match(/^ */)[0].length;
export const wrapped = html => html.replace(/(<div class="code"><pre tabindex="0"><code[^>]*>)([\s\S]*?)(?=<\/code>)/g, (_, open, text) =>
  open + text.split("\n").map(line => `<span class="line"${indent(line) > 4 ? ` style="--in:${indent(line)}"` : ""}>` + line.replace(
    /(?<=^|\s)(?=\S*\w-\w|--\w)(?:[^\s<>&]|<span>@<\/span>)+(?=\s|$)/g, '<span class="nw">$&</span>') + "</span>").join("\n"));

// For a page that has no script of its own. Its policy then allows exactly this one.
export function withCopy(html) {
  if (!html.includes('<div class="code">')) return html;
  assert(!/<script(?! type="application\/ld\+json")/.test(html) && !/script-src/.test(html), "Add copy.js to the script of this page");
  const requests = html.includes("connect-src 'none'") ? "" : " connect-src 'none';";
  return html.replace("default-src 'none';", `$& script-src 'sha256-${hash(copyScript)}';${requests}`)
    .replace(/<\/body>/, () => `<script>${copyScript}</script></body>`);
}

// The drawn sign on the buttons that go one step back or on.
export const chevron = way => `<svg viewBox="0 0 16 16" aria-hidden="true"><path d="${way === "back" ? "M10 2 4 8l6 6" : "m6 2 6 6-6 6"}"/></svg>`;
