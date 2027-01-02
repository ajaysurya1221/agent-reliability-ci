// A name, or a share such as "1 in 40", stays on one line. This is the last step for a page. It changes how lines break and
// not one word, so no page gets a new day for it. Texts that a script writes are left alone, and so are the tools
// and the calculator: a check compares what their scripts draw with what the page held at first.
const spaced = /can’t\s+tell(?:\s+yet)?|Random\s+(?:Launch\s+Order|Case\s+Draw)|Claude\s+(?:Haiku|Sonnet|Opus)\s+[\d.]*\d|\b\d[\d,.]*\s+(?:times?\s+)?in\s+\d[\d,]*/g;
// A browser also breaks a line after a hyphen. Only an element can forbid that.
const hyphened = /GPT-[\d.]*\d\s+(?:Luna|Terra)|Terminal-Bench(?:\s+2\.0)?|SWE-bench(?:\s+Verified)?/g;
// Headings are large, and cells are narrow: there, a long name may break. The rest is no running text.
const skipped = new Set(["script", "style", "svg", "pre", "code", "textarea", "select", "button", "h1", "h2", "th", "td"]);
// In these the text runs on, so an element inside does not become a column of its own.
const running = new Set(["p", "dd", "small", "figcaption", "b", "strong", "em"]);
const empty = /^(?:area|base|br|col|hr|img|input|link|meta|source|track|wbr)$/;

export const unbroken = html => html.replace(/(<main\b[^>]*>)([\s\S]*?)(?=<\/main>)/, (_, open, main) => {
  const inside = [];
  return open + main.split(/(<!--[\s\S]*?-->|<(?:"[^"]*"|'[^']*'|[^'">])+>)/).map((part, i) => {
    if (i % 2) {
      const [, closing, name] = part.match(/^<(\/?)([a-z][\w-]*)/i) ?? [];
      if (closing) inside.splice(Math.max(0, inside.lastIndexOf(name)));
      else if (name && !empty.test(name) && !part.endsWith("/>")) inside.push(name);
      return part;
    }
    if (inside.some(name => skipped.has(name))) return part;
    const joined = part.replace(spaced, text => text.replace(/\s+/g, "\u00a0"));
    return running.has(inside.at(-1)) ? joined.replace(hyphened, '<span class="nw">$&</span>') : joined;
  }).join("");
});
