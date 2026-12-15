# ARCI Compare publication record

14 December 2026 · Windows · Node 24.23.0 · Chrome 158.0.8127.109 · agent-reliability-ci 3.10.0

[Source on GitHub](https://github.com/ajaysurya1221/agent-reliability-ci/commit/ff34f90d7cdaef2fd952464877470e8f02c2c972) · [GitHub Pages](https://ajaysurya1221.github.io/agent-reliability-ci/compare/) · [Hugging Face Spaces](https://huggingface.co/spaces/ajay2112/arci-compare)

The release adds an Ubuntu job for Compare to the existing CI workflow. The CLI, statistical code, dependencies and decision schema are unchanged. The public source includes the worked assessment. Promotional and service drafts stayed local. No package release or tag was created.

## External link repair · 14 December 2026

The original Space loaded GitHub in the app frame, which Chrome blocked. The [source fix](https://github.com/ajaysurya1221/agent-reliability-ci/commit/78ed14c612e33587c214a60b3be2dda487f19580) opens the repository, example, dataset and GitHub Action in separate tabs. The [browser test](https://github.com/ajaysurya1221/agent-reliability-ci/actions/runs/49206614015/job/151376364881) failed on those four links before the patch and passed afterward. In the live Space, all four opened their intended destinations and left the comparison available.

The [Space file](https://huggingface.co/spaces/ajay2112/arci-compare/commit/6650c29e3c5db90802f051fc201f169ce0e4103f) and [published Pages app](https://github.com/ajaysurya1221/agent-reliability-ci/actions/runs/49206838618) matched the fixed build. Use `ARCI-Compare-Fixed-Links-20261214.zip` in place of the earlier archives. All 22 entries matched the manifest. The two copies of `index.html` are the only changed payload files.

- App SHA-256 `0f28d6c0f854aa74f814e5986260572607839f85d3d40d122ee558dd09f0d928`
- Archive SHA-256 `d8ae7fd1e19d34c81df82170d311cd4180b5e7abef90717fe9cd0bb2bda88a0d`

## Initial publication checks

- All 26 changed files in the published source commit match the local working files after normalizing text line endings to LF. The local checkout remains at its previous commit. Its working changes include these published files and separate unpublished drafts.
- The [Pages deployment](https://github.com/ajaysurya1221/agent-reliability-ci/actions/runs/49154787006/job/151213277960) of [c2228d1e](https://github.com/ajaysurya1221/agent-reliability-ci/commit/c2228d1e428fd897cbd35ee8ecadf57fd5444e52) succeeded on retry after the original deployment timed out while syncing. The older Pages build entry recorded that timeout. The served comparison, PNG preview and calculator each returned HTTP 200 and matched the staged bytes.
- All five files in the [Space commit](https://huggingface.co/spaces/ajay2112/arci-compare/commit/7511f45b4df34218b0975ef5464af2b70e501bc4) matched the staged Space. The host adds its own metadata before the app in the served HTML. The remaining app bytes matched.
- Chrome showed 13 lower, 11 higher and 65 unchanged tasks on both hosts. The recorded PASS at round 2 used 178 of 445 pairs. The Pages task list showed the expected 0/5 → 5/5 for `chess-best-move` and 5/5 → 2/5 for `regex-chess`.
- The local archive `ARCI-Compare-Published-20261214.zip` supersedes the earlier candidate. Its SHA-256 is `5ab01098b14f86d553f6b7ff4e3745e57c9261da225501704ea2d0eb965f5e1a`.

## Reproduce

Run at the repository root. Choose an unused staging directory outside the checkout. The [build notes](../../compare/README.md) give the local Git prerequisites and exact commands to regenerate the CLI fixtures.

```sh
node compare/build.mjs --check
node --test compare/tests/*.test.mjs
node compare/stage.mjs /absolute/path/to/an-empty-folder
node compare/browser-checks.mjs /absolute/path/to/an-empty-folder
git diff --check
```

| Check | Observed locally |
|---|---|
| Static app | SHA-256 `881a9265ef32e2d060452b0bfbdadb62d006d5995b458104c2adff84f1af2112` with LF line endings. Rebuild matched. |
| Automated tests | 29 passed, 0 failed. Includes malformed records, missing rows, identifier handling, budget arithmetic and all 144 calculator handoffs. |
| Public results | Both sides 364/445. Task counts 13 lower, 11 higher and 65 equal. Full counts 27 losses, 27 gains, 391 ties. |
| Recorded outcome | Released CLI with LF inputs and relative paths. The exported JSON matched the CLI record. Its descriptive PASS used 11 losses, 10 gains and 157 ties in 178 evaluated pairs. The stop precludes the last 267 pairs. |
| Planner | The 89-task example uses released planner output. The 96-task example refused caps 5 and 10, first allowed 11 and simulated PASS in 21.805% of unchanged campaigns at that cap. Both use hypothetical same-version disagreement of 10%. |
| Calculator | Original verifier reported 12 passed, 0 warnings, 0 failed, including 240 grid cells, seven unchanged numerical blocks and 144 matching forecasts. Original Pages worktree untouched. |
| Browser | Automated Chrome checks covered 320–1440 px widths, keyboard task access, round switching, calculator handoff, file inputs, duplicate rows, HTML-like task names, session reset and export redaction. No outbound HTTP requests were observed. No hosted frames were exercised. |
| Exports | Public PNG matched the staged 1200 × 630 social card. Public print output and a private aggregate report were each one page. Private Markdown contained no tested identifiers or links. |
| Packaging | The two deployment trees share the same HTML. ZIP contents verified against all 22 checksums in `SHA256SUMS`. The archive contains no user imports, development secrets or service drafts. The demo itself includes a public example of a closed review offer. |
| Frozen files | SHA-256 matched 99/99 files in a disposable comparison tree. Two files matched byte for byte and 97 required reversing the Windows checkout’s CRLF conversion. No frozen file in the repository was written. |
| README | The first action links to the live comparison. Documentation tests passed in the Python suites. |

A cold-reader coding agent reviewed screenshots. Its feedback led to explicit baseline and candidate labels, a clearer retrospective caveat, a visible sample review, and a worked example for 89 tasks. This supplies no evidence of human adoption, willingness to pay or commercial demand.

## POSIX verification

The [pre-publication run](https://github.com/ajaysurya1221/agent-reliability-ci/actions/runs/49149498898) passed all 21 jobs on the exact source commit above. The [workflow](../../.github/workflows/ci.yml) ran these commands on Ubuntu.

```sh
shasum -a 256 -c FROZEN.sha256
.venv/bin/ruff format --check .
.venv/bin/ruff check .
.venv/bin/basedpyright
.venv/bin/pytest -p no:cacheprovider
```

The [automatic run on main](https://github.com/ajaysurya1221/agent-reliability-ci/actions/runs/49154761685) passed all 21 jobs on the same commit. The results below match both runs.

| Check on main | Result |
|---|---|
| [Python 3.11](https://github.com/ajaysurya1221/agent-reliability-ci/actions/runs/49154761685/job/151209592644) | 8,165 passed, 37 skipped |
| [Python 3.14](https://github.com/ajaysurya1221/agent-reliability-ci/actions/runs/49154761685/job/151209592667) | 8,173 passed, 29 skipped |
| Both Ubuntu jobs | Frozen files verified. Ruff reported 1,036 files already formatted and all checks passed. Basedpyright reported 0 errors, 0 warnings, 0 notes. |
| [Compare on main](https://github.com/ajaysurya1221/agent-reliability-ci/actions/runs/49154761685/job/151209592694) | 29 Node tests passed, 0 failed. Calculator verification passed all 12 checks. Browser checks passed. |

The full suite covers acceptance, planning, outcomes, change and documentation tests. Counts overlap across Python versions. Local browser testing used synthetic files and blocked network access. Live checks used only the public demo. Browser permissions for clipboard, downloads and printing can vary in an embedded frame. The [distribution checklist](channels.md) covers checks before any promotional launch.
