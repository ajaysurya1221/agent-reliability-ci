# dev/

These are tools for maintainers of the calculator page. The page does not load any of them:
`index.html` is self-contained, and `social-card.png` is the only other file it points to.

You need Node 24 (tested with Node 24.23; the scripts also ran on Node 22.23), git, and Chrome
or Edge. Nothing needs installing: the scripts use only Node built-ins. Run every command from
the repository root (the folder that holds `index.html`). The browser scripts take the browser
from `CHROME_PATH` or `--chrome`. Chrome refuses to start as root without `--no-sandbox`, so in a
container that runs as root, point `CHROME_PATH` at a small wrapper script that adds that flag.

## Files

| File | What it does |
| --- | --- |
| `verify.mjs` | Static checks on `index.html`. Prints PASS, WARN or FAIL for each check and exits 1 on any failure. |
| `social-card.html` | Source of the 1200x630 social card. System fonts only, no external requests. |
| `card.mjs` | Renders `social-card.html` to `../social-card.png` with headless Chrome and checks that the PNG is 1200x630. |
| `prerender.mjs` | Copies the page's default JavaScript render into the no-JavaScript regions of `index.html`. `--check` only reports whether anything would change. |
| `serve.mjs` | Serves the page locally for browser testing. |
| `cdp.mjs` | Small Chrome DevTools Protocol client used by the browser scripts. |
| `browser-checks.mjs` | Checks the page's behaviour in a real browser, including the recommendation rule, the note on noisy caps, the real-drop caption, the cost field, the phone jump links, even compare rows, and a readout that fits: no empty band in the desktop card and the answer on a phone's first screen. `--list` prints every check. |
| `shots.mjs` | Saves screenshots of the page to a folder. |

`browser-checks.mjs` and `shots.mjs` both use `dev/cdp.mjs` and `dev/serve.mjs`.

## Commands

```sh
node dev/serve.mjs 8080         # serve the page at http://localhost:8080/
node dev/verify.mjs             # static checks, offline
node dev/verify.mjs --live      # same, and also GET every https link
node dev/browser-checks.mjs     # checks in a real browser
node dev/prerender.mjs          # refresh the no-JavaScript regions of index.html
node dev/prerender.mjs --check  # exit 1 if they are out of date; writes nothing
node dev/shots.mjs <outDir>     # screenshots into <outDir>
node dev/card.mjs               # rebuild social-card.png from social-card.html
```

## The no-JavaScript page

The no-JavaScript page is the default render copied into the 13 `<!--@r:id-->` regions of
index.html. After changing page code, run `node dev/prerender.mjs`, then
`node dev/browser-checks.mjs --only no-js`.

Each region runs from `<!--@r:id-->` to `<!--@/r:id-->` and holds one element. The ids are
display, ruleFig, lossHint, targetHead, targetHint, echoText, more, chart, dataTable, cmd,
cliNote, explainCost and uncertainty. `prerender.mjs` serves the page, loads `/` with
JavaScript at 1280x900 and copies each region from the rendered page into the file. Nothing
outside the regions changes. It writes nothing if `#bootFail` shows, if a region is missing,
if a region holds the local server's address, or if the file changes while it renders.
`--page <file>` updates another copy of the page.

## What verify.mjs proves

The numbers on the page come from a 240-cell grid of simulation results (`const grid=` in the
page script) and a few small functions that read it. `verify.mjs` proves that the grid and that
arithmetic are byte-identical to commit `61c7edc5` of `gh-pages`, the base of the redesign:

- the grid line is byte-identical to the base, and its sha256 (line plus its LF) matches the
  pinned value;
- the grid parses to exactly 240 cells, one per combination of tasks, disagreement, drop and
  cap, and every cell's PASS, BLOCK and INCONCLUSIVE counts add up to 20,000;
- `forecast`, `percent`, `interval`, `readPlan`, `planURL`, the `defaults`, `allowed`,
  `fraction` and `number` constants, and the reproduce-command parts are byte-identical to the
  base, each appears once, and the page reads `grid[` only inside `forecast`;
- the base and page copies of that code, each run in its own sandbox, give identical results
  for all 144 scenarios.

It also checks that the page uses LF line endings, compresses below 150,000 bytes with gzip,
makes no external requests, has the social-card meta tags, that
`social-card.png` is a 1200x630 PNG, and that every GitHub link to this project, in the markup or written by the script, points to a
file, and a heading, that exists at that ref. It resolves those links with `git show` in the
main checkout, so it needs no network. Network errors under `--live` are warnings, not failures.

Options: `--page <file>` checks another copy of the page, `--base <file>` uses another base, and
`--repo <dir>` picks the git checkout used for the links.

Note: `.gitattributes` makes git check every text file out with LF line endings, even with
core.autocrlf=true. If you copied the page some other way, or checked it out before
`.gitattributes` existed, keep LF line endings: the line-ending, grid-line and frozen-block
checks fail on CRLF.
