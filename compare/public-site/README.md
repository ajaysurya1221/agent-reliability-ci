# Build arcievals.com

Run from a full checkout with Node 24 and Chrome. Use a new directory outside the checkout.

```sh
node compare/public-site/build.mjs "$OUTPUT"
node compare/public-site/browser-checks.mjs "$OUTPUT"
```

The first command emits the complete static site. Two builds are byte-identical. The second
serves the 24 pages on loopback, blocks outside requests and tests six viewport widths
from 320 to 1440 px with a disposable Chrome profile. Then [layout-checks.mjs](layout-checks.mjs) looks
at every page and every recorded failure at fourteen window sizes for text that overlaps, is covered or
is cut off. It takes about two and a half minutes. The browser
driver comes from the same pinned Git history as the Compare tests. The Linux CI job runs both.
[browser-checks.mjs](browser-checks.mjs) calls the checks of the single pages: [home-checks.mjs](home-checks.mjs) and
[home-parts-checks.mjs](home-parts-checks.mjs), [setup-checks.mjs](setup-checks.mjs),
[real-test-checks.mjs](real-test-checks.mjs), [live-test-checks.mjs](live-test-checks.mjs) and
[trust-checks.mjs](trust-checks.mjs).

## What is where

| Part | Files |
|---|---|
| Every page: font, colours, header, footer | [shell.mjs](shell.mjs), [theme.css](theme.css) |
| Home page `/` | [home/](home/) |
| Set up a test `/setup/` | [setup/](setup/) |
| One recorded test `/research/real-test/` | [real-test/](real-test/) |
| How far to trust ARCI `/trust/` | [trust/](trust/) |
| Tool at `/compare/`, `/switch/`, `/plan/` | [tool.mjs](tool.mjs), [tool.css](tool.css), [quick-plan.js](quick-plan.js), `templates/compare.html` |
| Guides, case study, 404 | [article.css](article.css), [prose.css](prose.css), `templates/` |
| The guides on flaky evals, on testing a new model and on testing a Claude Code skill | [guides/](guides/): the texts, and [more.mjs](guides/more.mjs), which works out their numbers and puts them into the frame of an older guide |
| Research, the audit and the missing grades | [research.mjs](research.mjs), [audit.mjs](audit.mjs) and their styles, [missing.mjs](missing.mjs) |
| “How does ARCI decide?” on the Research page | [rules/](rules/) |
| Random Launch Order | [launch-order/](launch-order/) |
| Random Case Draw | [case-draw/](case-draw/) |
| The live test of Random Case Draw `/research/live-test/`, and its section on the home page | [live-test/](live-test/) |
| Security and privacy, `/.well-known/security.txt` | [security.mjs](security.mjs) |
| Simulation study | [low-disagreement.mjs](low-disagreement.mjs) and [evidence.css](evidence.css), rendered by [evidence.mjs](../preview-v4/evidence.mjs) |
| Code boxes and their Copy button | [copy.mjs](copy.mjs), [copy.js](copy.js) |
| Calculator | [calculator-page.mjs](calculator-page.mjs), [calculator.html](calculator.html), [calculator-words.js](calculator-words.js), [calculator.js](calculator.js), [calculator.css](calculator.css). The simulated results come from `templates/calculator.html` |

## The look

White means nothing is decided. The rings are rounds, the dark line is the evidence, and strong colour
appears where a test reached an answer: `#007A66` for ship, better and passed, `#D8323C` for stop,
worse and failed. Everything else is ink `#0A2230` on white and quiet grey panels. A symbol, a
pattern or a position always repeats what colour says. Every page but the home page opens with the
same faint rings, drawn in CSS (`.band` in [theme.css](theme.css)).

The typefaces are Red Hat Display and Red Hat Mono, the Latin variable uprights from Fontsource 5.3.1
under the [SIL Open Font License](art/RedHatFont-LICENSE.txt). They are embedded. No page asks another
server for anything, and there are no analytics.

## Home page

The page is for people who have never heard of an AI eval. One round of tasks is called an “exam” there, and the words
“points”, “rounds” and “runs” belong to the other pages. The first picture is a made-up test that runs in the browser:
[exam.js](home/exam.js) makes up the results of both versions, and [rule.js](home/rule.js), ARCI's default rule, decides.
We picked the first example, and the page says so. [page.js](home/page.js) draws the line and
[scene.js](home/scene.js) paints the light with WebGL. Without WebGL, the page falls back to plain gradients.

Below the first picture, each part has its own script: [sheet.js](home/sheet.js) for the made-up shop, [strip.js](home/strip.js)
for 100 pairs of real exams, [decide.js](home/decide.js) for the five changes that a visitor decides, [field.js](home/field.js)
for the 51 dots and [finale.js](home/finale.js) for the recorded output in [example.txt](home/example.txt).
[study.mjs](home/study.mjs) counts all real exams from the published result files, and [cases.mjs](home/cases.mjs) holds
the words about the five changes. We picked these five and the first 100 pairs, and the page says so.

[proof.mjs](home/proof.mjs) draws the 51 dots, one for each comparison whose real loss was measured. It also counts the 24
in 100 and the wrong answers of the live test for the page about trust. The places and numbers come from
[TABLES.md](../../bench/decafclaw_history/results/TABLES.md) and the
[record of the live test](../../bench/random_order/live/README.md). The build stops when a sentence on the
page no longer fits those files. The 51 answers came from ARCI's default rule and the live test from Random Launch
Order, so never put a number of one beside a promise of the other.

Until January 2027, the home page also held the recorded test, the form for your own test and the six things that can go
wrong. They have [pages of their own](#set-up-a-test-the-recorded-test-and-trust) now.

The finished first view is part of the page, so it reads the same without JavaScript. After a change to
the page or its scripts, write it again:

```sh
node compare/public-site/home/still.mjs --write
```

The browser checks compare that file with what the script draws. The page is complete under reduced
motion. Keep it below 220 KB.

The Compare tool lived at `/` until December 2026. A small script in the head sends its old
links, such as `/#memo` and `/#replay`, to the new address before anything is drawn. Until then
`/compare/` answered with a permanent redirect to `/`, and a browser may repeat that from memory. So
the script sends people to `/compare/?`, which the browser asks for afresh, and treats a visit to
`/` that came through a redirect as a visit to the tool. The same script leads the old addresses of the
parts that moved, such as `/#own`, to their new pages. Keep that list and the matching checks in
[home-checks.mjs](home-checks.mjs).

## Set up a test, the recorded test and trust

The page to [set up a test](setup/) builds the command and forecasts a test of your size with the same
[rule.js](home/rule.js). The [recorded test](real-test/) shows one test run by run. [record.mjs](real-test/record.mjs) reads
it from [examples/outcomes/order-desk](../../examples/outcomes/order-desk/) and the tool calls of the 26 failures
from [docs/results/order-desk-study](../../docs/results/order-desk-study/). It stops the build if a number
in the copy and the recording disagree.

Both pages hold what their scripts write and draw first, in `setup/still.json` and `real-test/still.json`. So they read the
same, and are as high, without JavaScript. Write both files again after a change to the `page.html` or `page.js` of either
page, to rule.js or to the recording:

```sh
node compare/public-site/setup/still.mjs --write
```

The page about [trust](trust/) lists what has to be true for the promise of 1 in 40. Its [page module](trust/page.mjs) stops
the build if the guide, the statistics or the study no longer say what the page says. The button below the 100 dots draws
single exams from the recordings behind the 24 in 100. They are in the page, and nothing is stored or sent.

## The tool

Compare, Switch and Plan are one application with three addresses, so results stay in the tab
while you move between them. It comes from a pinned template. [tool.mjs](tool.mjs) lists each
change to the script and the markup. Every change must match once, and the build checks the old
script hash before pinning the new one. Leaving the tools clears local results. While an imported
comparison, an imported decision or a manual Switch result is in memory, each link marked
`data-leaves` opens a new tab. Exporting a summary keeps the session.

The home page, the three pages above and the three tools are on the screen before their script at the end of the page has
arrived. A small script in the head (`early` in [shell.mjs](shell.mjs)) remembers the last button that was clicked until then, and `arciReady()`
at the end of the page's script repeats that click.

Switch and Plan open on a finished example. [first-view.json](first-view.json) holds that answer as the script draws it,
so it is on the page from the first moment and nothing jumps. After a change to the example, to its markup or to the
script behind it, write the file again:

```sh
node compare/public-site/first-view.mjs --write
```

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
evidence scores and performs no new statistical test. The table of real changes on the same page is
counted from `bench/decafclaw_history/results/verdicts.csv`. The build stops if the counts or the
result in the study's README change, so read the text beside the table again before you change them. The chart of the rule for small losses
reads `bench/case_history/miro/TABLES.md`, and ARCI's default rule in [rule.js](home/rule.js) gives the two answers of the
made-up outage. The [module for both](release-315.mjs) stops the build if a table, the guide or the warning no longer says what the
page says. Playback advances one recorded round per
second after the user presses Play. It pauses on manual navigation or when the tab goes into the
background. The static tables work without JavaScript. The separate GIF is download-only.
Regenerate it with `node compare/public-site/animate.mjs --write` and check the crossing at round 11
against the first report. A selected round can be shared with a URL such as
`/research/?run=v1-v3&round=10`.

## Random Launch Order

The page at `/research/random-launch-order/` shows 40 recorded rounds of the live test in
[bench/random_order/live](../../bench/random_order/live/README.md). [draws.py](launch-order/draws.py) draws 400
orders for them from a fixed seed, asks ARCI's own rules about each one and writes the answers to
[draws.json](launch-order/draws.json). The page shows them in that sequence and leaves none out. The recording itself is
one of two of its kind, and the one in which Random Launch Order does better. So the script also counts the answers for
the other one, and the page gives both. Write the file again after a change, and never pick a seed or a number of draws
by its result:

```sh
PYTHONPATH=.:src python compare/public-site/launch-order/draws.py --write
```

`pytest tests/unit/website` computes everything again and compares. [words.js](launch-order/words.js) holds the sentences
beside the bars. The build and the page both use it, so the first view is complete without JavaScript. The
[page module](launch-order/page.mjs) stops the build if the report of the live test or the guide no longer says what the page
says. The [checks](launch-order/checks.mjs) go through all 400 draws with the keyboard, and look at the button in a forced dark
palette.

## Random Case Draw

The page at `/research/random-case-draw/` shows 106 recorded tasks of
[bench/case_history/miro](../../bench/case_history/miro/PLAN.md), two versions that passed about equally often.
[draws.py](case-draw/draws.py) plays 100 comparisons from a fixed seed, asks ARCI's own code for the answers of three rules
and writes them to [draws.json](case-draw/draws.json). The page shows them in that sequence, leaves none out and opens with
one that is close to the average for every rule. Never pick a seed by its result. Write the file again after a change:

```sh
PYTHONPATH=.:src python compare/public-site/case-draw/draws.py --write
```

`pytest tests/unit/website` computes everything again and compares. The numbers in the table of the page come from
[the replays](../../bench/random_cases/TABLES.md). The [page module](case-draw/page.mjs) stops the build if the tables, the
draws or the guide no longer say what the page says. The [checks](case-draw/checks.mjs) go through all draws with the
keyboard.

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
the tools and the guides use. It is the picture of the recorded test under the question of the home page. The other names are `icon`, `touch`, `selection`, `research`, `audit`, `coverage`,
`deepeval`, `calculator`, `missing`, `order` and `cases`. The drawings read the same checked sources as the pages. Inspect each
1200 × 630 result for legibility and overlap before committing it. Font rasterization varies by
platform.

## The pictures in the README

`docs/assets/{front,answers,runs}-{light,dark}.svg` come from the same recordings and the same rule:

```sh
node docs/assets/src/front_page.mjs --write
```

GitHub shows them as pictures, so the lettering is outlines. The picture at the top plays once and
rests on the answer. With reduced motion it is finished from the start.
`compare/tests/front-page.test.mjs` fails when a file and the recordings disagree.

## Dates and search engines

`dates.json` holds the day each page was first public (`first`, only for guides and studies) and the
day its words last changed. The sitemap, the structured data and the pages show these days. When the
words of a page change, the build stops and prints the line to paste. Use the day the change goes live.

Set `INDEXNOW_KEY` when you build for an upload, and the build adds the key file for
[IndexNow](https://www.indexnow.org/documentation). After the upload, send the addresses of the changed
pages to `https://api.indexnow.org/indexnow` with that key. Bing and others then visit them. Google
does not take part and reads the sitemap.

## Deploy and verify

Upload only the contents of the new output directory, including the 404 page, headers and
redirects. Do not upload this source directory, the private preview, the legacy four-route staging
tree or any capture logs. Keep a known-good deployment for rollback. Check HTML and asset hashes,
canonical URLs, headers, legacy redirects, a missing URL, the downloads and every URL in the
sitemap after deployment. `/compare/` used to redirect to `/`. Check that it now serves the tool,
also in a browser that followed the old redirect. No page may present an older release than
`pyproject.toml` as the current one. Recorded results keep the version that made them. Every file
must arrive unchanged; if not, switch off Email Address Obfuscation for the zone in Cloudflare. Every
answer must send `nel` and `report-to` with `"max_age":0`. Cloudflare Pages adds its own
values otherwise, also when Network Error Logging is off for the zone, and browsers then report failed
visits to Cloudflare. HTML pages carry no `etag`, also on the address of the deployment itself, so our
settings are not the cause. Verify `/` and `/compare/` in Search Console.
Search impressions and clicks are separate from successful sitemap submission.

The simulator is a selection record. Publishing this site neither changes the released CLI nor
qualifies a policy for live deployment.
