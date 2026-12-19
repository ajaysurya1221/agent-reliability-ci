# Private evidence preview

This directory builds a local, non-indexed selection preview against the currently
deployed public pages. It has no publish action. The four-page staging build in
this checkout cannot reproduce all eight indexed routes. Do not point it at the
live deployment.

The 16 pinned files are a recovered baseline. Keep the snapshot and the capture
report outside the checkout. Start from the project root and use a new, empty
destination outside the repository.

```sh
node --test compare/preview-v4/preview.test.mjs
node compare/preview-v4/reconcile.mjs "$CAPTURE/baseline" "$CAPTURE/capture.json"
node compare/preview-v4/preview.mjs "$CAPTURE/baseline" "$NEW_PREVIEW" "$RESEARCH"
node compare/preview-v4/browser-checks.mjs "$NEW_PREVIEW" "$PINNED_CDP_DRIVER"
```

The build emits a local evidence explorer, an owner review document and a checksum
list. The release-independent data file `selection-v1.json` contains aggregate
observations from the historical screen only. The builder checks the research
inputs before comparing the derived data with the bundled JSON. Omit the research
argument only to inspect the already bundled snapshot. The browser test requires
the pinned Chrome driver. Do not upload any output.

## Linux CI

The Compare job separately derives all displayed aggregates from the pinned
PR #97 selection, checks them against the bundled data and tests the evidence
page in Chrome at four widths. It blocks network requests and verifies the
static tables with JavaScript disabled. To reproduce after staging Compare, run

~~~sh
node compare/preview-v4/browser-checks.mjs --evidence-only \
  "$NEW_PREVIEW" "$COMPARE_STAGE/pages/dev/cdp.mjs" "$RESEARCH"
~~~

The isolated check uses a local image in place of the captured favicon. It
covers only the evidence page. Full navigation and overlay review still
require the separate 16-file capture. Neither output belongs in a deployment.

## Publication checklist

1. Obtain the actual source tree, build command, headers, redirect rules, DNS
   configuration, custom domain and prior production deployment identifier.
   Compare an unchanged build with the eight sitemap routes, the 404, known
   redirects and all additional paths in the deployment inventory.
2. Keep Compare, Switch, Plan, calculator, three guides, historical case study
   and local-only browser behavior. Verify canonical URLs, navigation,
   script hashes, restrictive CSP, accessibility and no data uploads.
3. Produce separate versioned aggregate records for signed confirmation and
   independent qualification. Keep the synthetic selection distinct. Preserve
   adverse outcomes, unresolved cases, subgroup losses, cost limits and the
   difference between raw and calibrated K10. Check every number against the
   reviewed digests. Never copy a selection result into the confirmation slot.
4. Show the owner a private final preview and the complete README, description,
   release and website claim changes. Require approval before publishing.
5. Verify the signed release and both installable distributions. Publish only
   the approved deployment and smoke-test every route. If checks fail, restore
   the last known good deployment. Never rewind a ledger or replace a published
   distribution with different bytes.
