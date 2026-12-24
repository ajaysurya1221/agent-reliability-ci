# Build arcievals.com

Run from a full checkout with Node 24 and Chrome. Use a new directory outside the checkout.

```sh
node compare/public-site/build.mjs "$OUTPUT"
node compare/public-site/browser-checks.mjs "$OUTPUT"
```

The first command emits the complete static site. Two builds are byte-identical. The second
serves the thirteen pages on loopback, blocks outside requests and tests six viewport widths
from 320 to 1440 px with a disposable Chrome profile. It takes about two minutes. The browser
driver comes from the same pinned Git history as the Compare tests. The Linux CI job runs both.

## What is where

| Part | Files |
|---|---|
| Every page: font, colours, header, footer | [shell.mjs](shell.mjs), [theme.css](theme.css) |
| Home page `/` | [home/](home/) |
| Tool at `/compare/`, `/switch/`, `/plan/` | [tool.mjs](tool.mjs), [tool.css](tool.css), `templates/compare.html` |
| Guides, case study, 404 | [article.css](article.css), [prose.css](prose.css), `templates/` |
| Research and the audit | [research.mjs](research.mjs), [audit.mjs](audit.mjs) and their styles |
| Simulation study | [evidence.css](evidence.css), rendered by [evidence.mjs](../preview-v4/evidence.mjs) |
| Calculator | [calculator.css](calculator.css), `templates/calculator.html` |

The look is flat: white ground, ink `#1B1DA8`, sky `#BFE3FF` for page headers, table heads and
notes. The orange `#E8360A` marks failures, stops and errors, nothing else. Two series in a chart
also differ in shape, pattern or position. The one typeface is Libre Franklin, the Latin variable
upright from Fontsource 5.3.1 under the [SIL Open Font License](art/LibreFranklin-LICENSE.txt).
It is embedded. No page asks another server for anything, and there are no analytics.

## Home page

The first screen is a claim across the page, both recorded versions as large as the window allows, and the
answer beside them. The size of one square, `--c` in [style.css](home/style.css), comes from the width and the
height of the window, so both versions stay in view on a laptop. The three answers and the example command
come before the detailed test. Inner pages open with the same
full-width heading, except where a chart stands beside it, and commands in the guides
run the full width so that long lines stay whole.

[home.mjs](home/home.mjs) draws every square from the recorded results in
[examples/outcomes/order-desk](../../examples/outcomes/order-desk/) and the requests in
`examples/langchain_quickstart/tasks.jsonl`. It stops if a number in the copy and the recording
disagree. The demo plays those results back. It runs no test and invents nothing. The page is
complete without JavaScript and under reduced motion. Keep it below 220 KB.

The Compare tool lived at `/` until December 2026. A small script in the head sends its old
links, such as `/#memo` and `/#replay`, to the new address before anything is drawn. Until then
`/compare/` answered with a permanent redirect to `/`, and a browser may repeat that from memory. So
the script sends people to `/compare/?`, which the browser asks for afresh, and treats a visit to
`/` that came through a redirect as a visit to the tool. Keep that list and the matching checks in
[home-checks.mjs](home-checks.mjs).

## The tool

Compare, Switch and Plan are one application with three addresses, so results stay in the tab
while you move between them. It comes from a pinned template. [tool.mjs](tool.mjs) lists each
change to the script and the markup. Every change must match once, and the build checks the old
script hash before pinning the new one. Leaving the tools clears local results. While an imported
comparison, an imported decision or a manual Switch result is in memory, each link marked
`data-leaves` opens a new tab. Exporting a summary keeps the session.

The page opens on two result files. The worked example is invented and labelled so. Old review
links open the sample memo. There is no enquiry form.

## Sources

The previous deployment was a direct upload. Its public HTML is the source for the templates
here. The build checks unchanged inputs against the
[original inventory](../preview-v4/baseline-v1.json). The [updated hashes](template-pins.json)
cover the public pages edited since that capture. Keep the historical pins intact.

The case study at `/case-studies/evaluation-coverage/` serves the reviewed `coverage.csv`, a
standalone [recount script](../fixture/recount.py), `manifest.json` and `citation.bib`. The
[article builder](coverage-study.mjs) checks the table against the verifier's digest. The picture
of all 500 issues comes from the [coverage loader](../coverage.mjs), which checks the CSV against
a pinned digest and the Compare engine. No build step fetches a report. To verify the source,
follow the [offline reproduction steps](../../docs/EVIDENCE.md) with local copies of both reports.
Keep the previous task-score download intact for old links.

The selection explorer recomputes the reviewed aggregate from the frozen selection inputs and
checks it against the bundled record. The [research page](research.mjs) and its CSV read the two
published plugin reports through [a checked loader](plugin-runs.mjs). The chart uses the printed
evidence scores and performs no new statistical test. Playback advances one recorded round per
second after the user presses Play. It pauses on manual navigation or when the tab goes into the
background. The static tables work without JavaScript. The separate GIF is download-only.
Regenerate it with `node compare/public-site/animate.mjs --write` and check the crossing at round 11
against the first report. A selected round can be shared with a URL such as
`/research/?run=v1-v3&round=10`.

## DeepEval guide

The [article](deepeval.html) uses the verified comparison guide layout. The [builder](deepeval.mjs)
checks both synthetic pytest reports against their reviewed digests before including them in the
site. Inspect the full XML, including failure output, before changing either digest. Never
substitute a user report. The browser reads the resulting decision JSON. The CLI reads XML. Run the
offline replay with `.venv/bin/pytest tests/unit/integrations/test_deepeval_guide.py`.

## Leaderboard audit

The working paper at `/research/agent-evaluation-audit/` requires
`research/audit/PAPER.md`, `paper.pdf`, `results.json`, `upstream.json` and `pairs.csv`.
The [loader](audit-data.mjs) verifies the reviewed results digest, source CSV archive, upstream
receipt and pair export. It reconciles the individual submissions, replay totals in both
directions and A/A counts. Reproduce the tables with `python -B -m research.audit` from an
installed research checkout before reviewing an intentional change to that digest. Keep the
release flags false.

The page and the downloadable `arci-audit-public/1` JSON share a public projection. Submission
names accompany task scores, missing-grade counts and pair comparisons. The page shows timing
checks and self-comparisons in aggregate. The full research receipt, permutation counts and
individual timing records stay out of the site. The [publication checks](audit-checks.mjs) verify
the fields in both outputs and compare them against the reviewed results. Never copy the research
directory directly to the site.

To review offline, keep all seven files in the generated `research/agent-evaluation-audit/`
directory together and open `index.html`. The final browser check repeats the controls and checks
download paths from that local file.

## Link previews and the icon

`node compare/public-site/card.mjs --write home` draws `compare/social-card.png`, which `/`,
the tools and the guides use. The other names are `icon`, `selection`, `research`, `audit`,
`deepeval` and `calculator`. The drawings read the same checked sources as the pages. Inspect each
1200 × 630 result for legibility and overlap before committing it. Font rasterization varies by
platform.

## The recording in the README

`docs/assets/demo.gif` is the home page demo, filmed from the built page:

```sh
node compare/public-site/clip.mjs SITE/index.html docs/assets/demo.gif demo
```

`SITE` is the build output. The script moves the page's clock by hand, so a slow machine does not
change the pace. The window is 836 px wide, which keeps the squares and the sign large on a phone. Two recordings of the same page can still differ in a few pixels. Use `terminal` in
place of `demo` to film the command example. Look at the first frame, both answers and the last
frame before committing a new file.

## Deploy and verify

Upload only the contents of the new output directory, including the 404 page, headers and
redirects. Do not upload this source directory, the private preview, the legacy four-route staging
tree or any capture logs. Keep a known-good deployment for rollback. Check HTML and asset hashes,
canonical URLs, headers, legacy redirects, a missing URL, the downloads and every URL in the
sitemap after deployment. `/compare/` used to redirect to `/`. Check that it now serves the tool,
also in a browser that followed the old redirect. Verify `/` and `/compare/` in Search Console.
Search impressions and clicks are separate from successful sitemap submission.

The simulator is a selection record. Publishing this site neither changes the released CLI nor
qualifies a policy for live deployment.
