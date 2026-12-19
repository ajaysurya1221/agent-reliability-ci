# Build arcievals.com

Run from a full checkout with Node 24 and Chrome. Use a new directory outside the checkout.

```sh
node compare/public-site/build.mjs "$OUTPUT"
node compare/public-site/browser-checks.mjs "$OUTPUT"
```

The first command emits the complete static site. The second serves the nine pages
on loopback, blocks external requests and tests three viewport widths with a
disposable Chrome profile. The browser driver comes from the same pinned Git
history as the Compare tests. The Linux CI job runs both commands.

## Sources

The previous deployment was a direct upload. Its public HTML is the source
for the templates here. The build checks unchanged inputs against the
[original inventory](../preview-v4/baseline-v1.json). The [updated hashes](template-pins.json)
cover the public pages edited since that capture. Keep the historical pins intact.
Compare, Switch and Plan share one application. It opens the worked example for
old review links and contains no enquiry form. When editing the application,
review the script diff, update its CSP hash and verify all three generated pages
before updating their template hashes. Run the browser checks on the output.

The CSV and Terminal-Bench counts come from the two repository fixtures. The
explorer recomputes the reviewed aggregate from the frozen selection inputs and
checks it against the bundled record. No private files, live agent results or
future studies are read. The site retains the original Google verification tag.
There are no analytics scripts or remote fonts.

To regenerate the chart images after an intentional content change, run
`node compare/public-site/card.mjs --write terminal-bench` and
`node compare/public-site/card.mjs --write selection`. Review both 1200 × 630
images against the source data. Font rasterization varies by platform.

## Deploy and verify

Upload only the contents of the new output directory, including the 404 page,
headers and redirects. Do not upload this source directory, the private preview,
the legacy four-route staging tree or any capture logs. Keep a known-good
deployment for rollback. Check HTML and asset hashes, canonical URLs, headers,
legacy redirects, a missing URL, both downloads and every URL in the sitemap
after deployment. Verify the homepage and evidence URL in Search Console.
Search impressions and clicks are separate from successful sitemap submission.

The simulator is a selection record. Publishing this site neither changes the
released CLI nor qualifies a policy for live deployment.
