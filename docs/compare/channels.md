# GitHub distribution drafts

Prepared 13 December 2026 for maintainer review. These are copy and readiness checks only. No release, Marketplace submission or sponsorship enrollment is part of this page.

## GitHub Actions Marketplace

**Listing name** · agent-reliability-ci

**Short description** · Compare two versions of an AI agent on the same tasks and send a PASS, BLOCK or INCONCLUSIVE result to CI.

### Listing body

Keep the tests you already run. ARCI repeats your baseline and candidate commands on the same tasks and checks the mean pass-rate loss after each complete round. Set the loss you can tolerate and the budget before running. The job summary shows what changed and where to investigate.

Try this step on a trusted Ubuntu runner with Python 3.12. Both commands use a bundled offline fixture. No API key is needed.

```yaml
- name: Compare two example agents
  id: comparison
  uses: ajaysurya1221/agent-reliability-ci@0deae733bc848606a06abeb7fc09bc550abdad49 # v3.10.0
  with:
    mode: check-change
    baseline: python -m arci.examples.change_fixture old {out}
    candidate: python -m arci.examples.change_fixture new {out}
    format: jsonl
    margin: '1/10'
    max-rounds: '20'
    out-dir: arci-change
    redact-task-ids: 'true'
```

The fixture deliberately fails the job with **BLOCK** in round one. For a passing example, change the candidate's `new` to `old`. With the settings above, it reaches PASS in round four. Use a fresh runner or output directory each time.

For your agent, install your test dependencies first and replace both commands. Each must write results to `{out}`. The ten-point margin is an example. A PASS can allow a smaller loss, and the mean can hide a task you care about. One discovery launch plus two launches per evaluated round means a maximum of 41 launches here. Real commands can incur charges.

The `verdict` output names the decision. In `check-change` mode, `exit-code` records the command's original exit status and `report` points to its verified Markdown report when available. By default only PASS (0) succeeds. BLOCK (1), INCONCLUSIVE (2) and ERROR (3) fail the check. An invalid configuration can fail before any comparison outputs exist. Review uncertainty separately from a regression.

Keep credentials out of jobs running untrusted code. Redacting task IDs in the report does not sanitize arbitrary logs or evidence. Evidence uploads and PR comments are off by default for this example.

[Setup, operating assumptions and budget](https://github.com/ajaysurya1221/agent-reliability-ci/blob/v3.10.0/docs/recipes/check-change.md) · [Explore saved comparisons](https://ajaysurya1221.github.io/agent-reliability-ci/compare/)

### Readiness before a listing

- [ ] Confirm the repository's current publication status, ownership permissions, Marketplace eligibility, terms, name availability and category in GitHub's release UI. Keep the current root [Action metadata](../../action.yml) as the source of truth. It also supports manifest mode, which is the default. The short description above is a proposal.
- [ ] Inspect the exact public commit, its release notes and [licence](../../LICENSE). Confirm the pin resolves to the intended release and review dependency installation and permissions. Do not move an existing tag or cut a package release just for a listing.
- [ ] Verify both fixture outcomes on clean hosted runners, including the summary, report and original exit code. Check [the CI matrix](../../.github/workflows/ci.yml) and [fixture](../../src/arci/examples/change_fixture.py) for expected behavior. The fixture itself is offline. Installing the Action and dependencies can require network access.
- [ ] Check the rendered listing against the real release, the [fork and secret guidance](../recipes/check-change.md#forks-and-secrets) and the published example. Keep the listing pending until each public destination works and the maintainer chooses to publish.

## GitHub Sponsors

Use this profile text only if GitHub confirms eligibility and the maintainer has completed the required account and payout setup. A profile and a funding button are separate steps. Avoid adding a link until the destination exists.

> I maintain ARCI, an open-source tool for comparing AI agent changes. Sponsorship helps me keep result importers working, test the release checks and publish reproducible comparisons, including results that stay inconclusive.
>
> The code and public examples remain available under Apache-2.0. Sponsorship supports maintenance. It does not buy a favorable evaluation, private support or control over the findings.

Keep any paid release review under a separate written order. Never count an expression of interest as sponsorship revenue.

Once the public Sponsors profile works and the owner approves activation, the proposed content for `.github/FUNDING.yml` is below. Check for existing organization funding links first.

```yaml
github: [ajaysurya1221]
```

## Publication checklist

1. Run the [offline build, staging and browser checks](../../compare/README.md). On the supported POSIX development environment, check frozen files and run the normal test, formatting, lint and type jobs. Do not publish from a failed build.
2. After explicit authorization, compare the staged Pages root against the latest `gh-pages` tree. Retain unrelated changes, verify the calculator again and serve Compare at `/agent-reliability-ci/compare/`. Check that the canonical page, sample download and 1200 × 630 preview work.
3. Use the standalone contents of `space/` for a static Hugging Face Space. Check the dataset credit, file picker, print, copy and download buttons in the actual host frame. Use the canonical Pages URL as a fallback for restricted browsers.
4. Switch the first README action from the offline instructions to the verified public URL. Remove the preview notice and keep the offline link. Check the example on a phone from outside the maintainer account before posting.
5. Keep checkout off Pages. Only after the service listing is accepted and published, replace the closed-order notice with a link to the marketplace listing. Collect redacted inputs through the private order flow. Keep the local comparison independent of purchasing.
