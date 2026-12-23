# Build arcievals.com

Run from a full checkout with Node 24 and Chrome. Use a new directory outside the checkout.

```sh
node compare/public-site/build.mjs "$OUTPUT"
node compare/public-site/browser-checks.mjs "$OUTPUT"
```

The first command emits the complete static site. The second serves the twelve pages
on loopback, blocks external requests and tests six viewport widths from 320 to 1440 px with a
disposable Chrome profile. The browser driver comes from the same pinned Git
history as the Compare tests. The Linux CI job runs both commands.

## Illustrated release check

The opening separates 452 shared OpenHands submissions from 48 issues
without an April submission. The [coverage loader](../coverage.mjs) checks
the [500-row CSV](../fixture/coverage.csv) against a pinned digest, verifies
the six outcome groups and reconciles totals with the Compare engine.
Missing submissions stay ungraded. This is an observation, with no verdict.

The next illustration presents two historical plugin reports. The first
change reached BLOCK at round 11. The second ran all 20 rounds and was
inconclusive. Neither replay scores uploaded files. Separate [synthetic
support grades](../fixture/support/) drive repeated trials, replay and cost
planning. The paper preview uses the 32,040 attempts in the analysis sample,
from the same checked projection as the downloadable results.

[The build](build.mjs) inserts a static introduction, printed evidence,
a decision guide and the study preview. It updates the route description
and task accessibility text with exact replacements after checking the
source template. It checks the old script hash before pinning the new one.
[The enhancement](press.js) switches between the recorded views without
reading files, writing history or running a statistical test. Private
imports and other tool views hide the public illustration and research.
Check keyboard controls, reduced motion, the no-script fallback, imported
files, offline audit downloads and old review links with the browser suite.

The robot, typewriter, monitor and notebook are original AI-generated
illustrations packaged as local WebP images. The press mechanism and charts
use SVG. The small images are for low-density and narrow displays. The
site uses embedded Newsreader subsets from Fontsource 5.3.1 under the
[SIL Open Font License](art/Newsreader-LICENSE.txt). Both Latin subsets
cover printable ASCII and punctuation used in the story. The upright font
retains variable weight and the italic is set to weight 460. No font or
image service runs at build time or on visitors’ devices.

Regenerate the link preview with
`node compare/public-site/card.mjs --write journal`. Inspect the 1200 × 630
result for legibility and overlap before committing it. The same command
updates the standalone `compare/social-card.png`.

## DeepEval guide

The [article](deepeval.html) uses the verified comparison guide layout. The
[builder](deepeval.mjs) checks both synthetic pytest reports against their
reviewed digests before including them in the site. Inspect the full XML,
including failure output, before changing either digest. Never substitute
a user report. The browser reads the resulting decision JSON. The CLI reads XML.

Run the offline replay with
`.venv/bin/pytest tests/unit/integrations/test_deepeval_guide.py`.
The site checks also verify both downloads, the CLI commands and output,
the descriptive warning, the article metadata and the links from the
comparison and CI guides. To regenerate the social card, run
`node compare/public-site/card.mjs --write deepeval` and inspect the result.

## Sources

The previous deployment was a direct upload. Its public HTML is the source
for the templates here. The build checks unchanged inputs against the
[original inventory](../preview-v4/baseline-v1.json). The [updated hashes](template-pins.json)
cover the public pages edited since that capture. Keep the historical pins intact.
Compare, Switch and Plan share one application. It opens the worked example for
old review links and contains no enquiry form. Research opens in the same
tab by default. While an imported comparison, imported decision or manual
Switch result is in memory, its navigation link opens a separate tab.
Leaving the tools clears local results. Exporting a summary keeps the
session active. Clearing the import or removing all manual results restores
same-tab navigation.

When editing the application,
review the script diff, update its CSP hash and verify all three generated pages
before updating their template hashes. Run the browser checks on the output.

The case study at `/case-studies/evaluation-coverage/` serves the reviewed
`coverage.csv`, a standalone [recount script](../fixture/recount.py),
`manifest.json` and `citation.bib`. The [article builder](coverage-study.mjs)
checks the table against the verifier's digest. No build step fetches a report.
To verify the source, follow the [offline reproduction steps](../../docs/EVIDENCE.md)
with local copies of both reports. The optional archive checks the error records
separately. Keep the previous task-score download intact for old links.
The selection explorer recomputes the reviewed aggregate from the frozen selection inputs and
checks it against the bundled record. The [research page](research.mjs) and its
CSV read the two published plugin reports through [a checked loader](plugin-runs.mjs).
The chart uses the printed evidence scores and performs no new statistical test.
Playback advances one recorded round per second after the user presses Play.
It pauses on manual navigation or when the tab goes into the background.
The static tables work without JavaScript. The separate GIF is download-only
so the browser does not fetch or animate it when loading the page.
Regenerate it with `node compare/public-site/animate.mjs --write` and check
the crossing at round 11 against the first report. The support example
preserves the recorded order of its five synthetic rounds.
The selected report and round can be shared with a URL such as
`/research/?run=v1-v3&round=10`. No private files or future draws are read. The site retains the original Google verification tag.
There are no analytics scripts or remote fonts.

## Leaderboard audit

The working paper at `/research/agent-evaluation-audit/` requires
`research/audit/PAPER.md`, `paper.pdf`, `results.json`, `upstream.json` and `pairs.csv`.
The [loader](audit-data.mjs) verifies the reviewed results digest, source CSV
archive, upstream receipt and pair export. It reconciles the individual submissions, replay
totals in both directions and A/A counts. Reproduce the tables with
`python -B -m research.audit` from an installed research checkout before
reviewing an intentional change to that digest. Keep the release flags false.

The page and the downloadable `arci-audit-public/1` JSON share a public projection.
Submission names accompany task scores, missing-grade counts and pair comparisons.
The page shows timing checks and self-comparisons in aggregate. The full research
receipt, permutation counts and individual timing records stay out of the site.
The [publication checks](audit-checks.mjs) verify the fields in both outputs
and compare them against the reviewed results. Never copy the research directory
directly to the site.

The initial comparison, timing tables and replay counts work without JavaScript.
The browser checks also exercise pair selection, keyboard task inspection,
all three multiplicity settings, missing grades, margins and replay truncation.
To review offline, keep all seven files in the generated
`research/agent-evaluation-audit/` directory together and open `index.html`.
The final browser check repeats the controls and checks download paths from
that local file. The working paper and preview require separate approval
for publication.

To update the remaining chart images after an intentional content change,
run `node compare/public-site/card.mjs --write selection`, then repeat for
`research` and `audit`. Inspect the 1200 × 630 images against the source data.
Check that the audit card shows all 72 submissions. Font rasterization
varies by platform.

## Deploy and verify

Upload only the contents of the new output directory, including the 404 page,
headers and redirects. Do not upload this source directory, the private preview,
the legacy four-route staging tree or any capture logs. Keep a known-good
deployment for rollback. Check HTML and asset hashes, canonical URLs, headers,
legacy redirects, a missing URL, the downloads and every URL in the sitemap
after deployment. Verify the homepage and evidence URL in Search Console.
Search impressions and clicks are separate from successful sitemap submission.

The simulator is a selection record. Publishing this site neither changes the
released CLI nor qualifies a policy for live deployment.
