# ARCI

For the complete arcievals.com deployment, use the [public site builder](public-site/README.md). It publishes this tool at `/compare/`, `/switch/` and `/plan/`. The staging instructions below cover the standalone tools.

[Compare](https://arcievals.com/compare/) · [Switch](https://arcievals.com/switch/) · [Plan](https://arcievals.com/plan/)

**OpenHands resolved 37 more issues on SWE-bench Verified.** On the 452 issues with submissions in both runs, each run resolved 371. Inspect the [coverage breakdown](https://arcievals.com/case-studies/evaluation-coverage/) before drawing conclusions from a score.

Use the separate synthetic support example for repeated trials, cost estimates and replay. Navigate in the same tab to keep your inputs. Reloading starts a new session.

[Email Ajay](mailto:ajaysuryasenthilrajan@gmail.com) · [LinkedIn](https://www.linkedin.com/in/ajay-surya-senthilrajan/)

**Work offline.** Open [index.html](index.html) from a checkout, or save the raw HTML and open the file in a current browser. The standalone release file `offline/ARCI-Switch.html` opens directly on Switch. Both files work without a server, account, API key or package installation.

## Try the comparison

1. At the top of the standalone page, or in the [case study](https://arcievals.com/case-studies/evaluation-coverage/) on the site, switch between **452 shared** and **48 June-only submissions**. The 18 gains and 18 losses on shared submissions cancel out. June resolved 37 of the 48 issues without an April submission. These records cannot supply a release verdict.
2. In the separate **synthetic support** example, choose **Explore 20 changed tasks**. Inspect `account-restore`. Support A passed three of five attempts and Support B passed none. **Change** is the new version minus the old one, in percentage points.
3. Choose **Replay the decision**. Both versions passed 388 of 445 attempts across five rounds. The recorded rule used the first two rounds (178 pairs) and says **ship**. In the saved file that is `PASS`. The rule was chosen after the grades existed, so the result carries no prospective error guarantee.
4. Choose **Compare my results** (on the site: **Open your results**) and open the synthetic [old version](fixture/support/baseline.jsonl) and [new version](fixture/support/candidate.jsonl). This starts a private comparison. The answer is **can’t tell yet**: 9 tests went up and 11 went down, which luck can explain. Alternatively select **Decision JSON** and inspect the [saved record](fixture/support/decision.json). A decision alone cannot supply the full pair of runs for estimating costs.

## ARCI Switch

**Reproduce the [sample assessment](../docs/compare/sample.md).** Open [Switch](https://arcievals.com/switch/) and select **Synthetic support example**. The worksheet uses all five rounds. Task grades, traffic, prices and requirements are fictional. The candidate would save $6,000 per month under these assumptions but failed every account recovery attempt. [Read the one-page memo](https://arcievals.com/compare/#memo).

**Use your data.** After opening two [normalized JSONL files](#local-input-and-exports), choose **Switch**. A missing or errored pair blocks the estimate. Enter prices in one currency, monthly production volume and the extra cost of handling one failure. Add groups for different costs, then assign tasks by name. Empty groups need tasks or removal. You can also enter rates or success counts manually. Resetting or switching examples discards worksheet edits.

**Check the arithmetic.** Each group contributes monthly volume × (current request price − replacement price − extra cost per failure × drop in success probability). Tasks have equal weight within each group. Production volumes set the weights across groups. The worksheet allocates shared overhead and amortized setup costs equally per request. Any candidate failure on a required workflow or a group with zero candidate successes puts the switch on hold.

For counts, Switch ranks the effect of a plausible one-grade change on either side. It also finds the nearest positive break-even failure price by relative change, holding other inputs fixed. The stress test varies each failure cost independently from 50% to 150%. It leaves out sampling error, traffic changes and correlated failures.

Switch supports 1–20 nonempty groups with up to a billion monthly requests each and prices up to a million currency units with eight decimal places. Budget fields accept six decimals. Changing currency relabels amounts without converting them.

### Other cost examples

- The [quick calculation](https://arcievals.com/compare/#quick) assumes one recovery price. The first loss occurs strictly beyond break-even.
- The [$98,000 routing example](https://arcievals.com/compare/#experiment) compares two fictional support systems. Each spends $120,000 on AI and resolves 95,400 of 100,000 requests. Moving 200 failures from FAQs to billing adds 200 × ($500 − $10). Against today's total of $740,000, system A saves $84,000 and B loses $14,000.
- The **Support inbox** worksheet models a different, full replacement. Both versions resolve 95% of requests. The candidate saves $100,000 on inference and $4,000 on FAQ failures, but 400 extra billing failures cost $200,000. Net monthly cost rises by $96,000.

<details>
<summary>How the routing example keeps the overall score fixed</summary>

One possible joint table for the demo lists successes on both models, only the current model, only the replacement and neither, in that order. The FAQ counts are 75,600 / 400 / 800 / 3,200. The billing counts are 18,400 / 600 / 200 / 800. Route FAQs to the cheaper model and billing to the current model. In each queue send 200 the other way. At slider position t, the 200 are drawn from 200 − t both-success and t current-only cases in each queue. This constructs a possible outcome table for illustration. A real router must act before grading. Test the actual policy on fresh cases.

</details>

## Plan a fresh test

In [Plan](https://arcievals.com/plan/), choose **All tasks** for the suite, **One workflow** for a group from Switch or **Selected tasks** for an investigation from Compare.

**Try Plan a recheck.** The demo selects three tasks that lost every candidate pass. Private comparisons start with nothing selected. Resolve missing grades and errors first. A one-success difference could disappear after correcting one grade on that task. This sensitivity does not tell you whether a grade is wrong.

Under the standard ten-point rule, the maximum falls from 979 to 807 task executions but rises from 11 to 269 command launches. Enter 3 per execution and 2 per launch for equal costs. Increase overhead to 3 and the selection costs more. Actual runs can stop early. Preview the aggregate Markdown before saving. Filter both commands to exactly your chosen tasks, fix the rule and collect **new** results. Both rules test average loss on the chosen set. A subset cannot clear the suite or guarantee a required workflow.

- **Set limits before testing.** Selected tasks support both the standard rule and the [optional interval rule](../docs/recipes/check-change.md). The other scopes use the interval planner. Its limits use half-point steps. Measure disagreement on independent repeats of the **same version** for the planned tasks. A difference between models cannot supply that rate. A break-even loss under 0.5 points cannot be protected by its PASS limit. Costs alone carry no statistical guarantee.
- **Check power and budget.** For a cap of R rounds and N tasks, allow N × (2R + 1) attempts including discovery. Use a conservative cost per attempt. Run the generated `arci plan change` command to check feasibility and power without calling a model. The [advanced calculator](https://arcievals.com/plan/calculator/) covers public presets. The 89-task example, custom scenarios, private runs and workflow plans use the exact local command.
- **Prepare a CI step.** After checking a cap for one workflow, select it to generate an optional GitHub Actions step. Replace both placeholders with trusted JUnit commands for that group. Check the task list and run mandatory tests separately. Live evaluations may cost money.
- **Review the decision.** In Switch, read the brief before downloading Markdown or printing to PDF. It includes financial assumptions and anonymized groups in input order. Disable print headers if your path is sensitive.

[Review a model change](../docs/compare/review.md) with the [worked example](https://arcievals.com/compare/#memo). The calculation runs locally. You can inspect it without sharing your results.

## Local input and exports

**The answer** comes from a copy of the rules of [`arci compare`](../docs/recipes/compare.md) in `second-opinion.js`. It reads JSONL, CSV, SWE-bench reports, skill-creator benchmarks and `claude plugin eval` files up to 64 MiB, and it opens the file that `arci compare --json` writes for any other tool. If a file leaves a choice open, the page asks for it. `tests/unit/compare/vectors.json` holds whole files with the command's answers. A test fails if the page says one word differently.

**The view of single tasks** needs pass or fail and the same rounds on both sides. In JSONL, supply one UTF-8 object per line, for example `{"task_id":"case-7","round":1,"outcome":"pass"}`. Valid outcomes are `pass`, `fail` and `error`. A single unnumbered attempt per task is round 1. No fuzzy matching is performed. Missing rows are shown across the union of task IDs. If a pair is incomplete, this view suppresses global rates and excludes the affected task from the counts of changes.

- The view of single tasks is limited to 8 MiB of names and outcomes per side, 10,000 task IDs, 10,000 rounds and 100,000 task-round pairs. Beyond that the page shows the answer alone. Task IDs are limited to 512 UTF-16 units. The map previews the first 180 tasks for large imports. Search and pagination cover all tasks.
- To see the single tasks of other tools, use the [Promptfoo](../docs/recipes/promptfoo.md), [Inspect AI](../docs/recipes/inspect.md) or [Harbor](../docs/recipes/harbor.md) converter. Copy both commands from the import dialog. Confirm grading, ordering, timeouts and errors before comparing.
- The decision inspector displays `arci-outcomes/1` records from `arci verdict --json` with evaluated rounds. It checks shape and reconciles counts. It neither verifies signatures nor establishes whether the rule was fixed in advance. Use the [CLI and trusted inputs](../docs/recipes/verdict.md) to verify evidence. Other decision schemas and zero-round setup errors need the CLI.
- Local files never go into an upload, storage API, query string or fragment. **Export** creates aggregate-only PNG, Markdown and print output locally. Check totals before distributing. Disable browser print headers if the local path is sensitive. For private work use the standalone file in a trusted browser. A hosting site or browser extension is outside the page’s control.

### Try a comparison with no model call

Open **Two prompts. Different results.** in Compare (on the site: **What luck alone can change**). Download both normalized files and open them under **Compare my runs** (on the site: **Open your results**). The [scripted provider](../tests/unit/integrations/real/promptfoo/provider.js.txt) reads a test variable and ignores both prompts. It has a [30% chance of replying incorrectly](../tests/unit/integrations/real/promptfoo/two-prompts.yaml.txt). The captured run scored 8/12 on both sides. Two of four task scores changed, with two paired losses, two gains and eight ties. Repeating the simulation can give different outcomes.

To reproduce the exact files, download the captured Promptfoo 0.126.0 export as `prompts.json`. In an empty output directory with ARCI 3.10.0 installed, run

```sh
arci convert --from promptfoo prompts.json --prompt 0 --out old.jsonl
arci convert --from promptfoo prompts.json --prompt 1 --out new.jsonl
```

Compare the bytes with [old](fixture/promptfoo-old.jsonl) and [new](fixture/promptfoo-new.jsonl) using LF line endings. **Compare my runs** includes commands for two prompts, two providers or separate exports. On 14 December 2026 we checked all three layouts using fresh [Promptfoo 0.128.0](https://github.com/promptfoo/promptfoo/releases/tag/0.128.0) scripted exports with three repeats and cache disabled. ARCI 3.10.0's reader returned 12 rows per side in each layout and preserved the deliberate errors in the separate exports. This check covers only those fixtures. ARCI still reports versions outside its original test list.

For pytest JUnit XML, choose **pytest** in the import guide. Run the two commands locally, then open **Decision JSON**. A saved verdict shows only the evaluated rounds. Use two normalized runs for task investigation and cost planning. See [saved verdicts](../docs/recipes/verdict.md#pytest-junit-xml) for repeated runs.

### Reproduce the evidence

The [coverage table](fixture/coverage.csv) joins the [April](https://results.eval.all-hands.dev/swebench/litellm_proxy-anthropic-claude-opus-4-7/24583721908/output.report.json) and [June](https://results.eval.all-hands.dev/swebench/litellm_proxy-anthropic-claude-opus-4-7/26818006424/output.report.json) OpenHands reports by issue ID. Start with all submitted and incomplete IDs. For each run, mark an issue absent from `submitted_ids` as unsubmitted. Among submissions, use membership in `resolved_ids` to count resolutions. This counts an empty patch as submitted and unresolved. The dates and SDK versions differed. ARCI did not run the agents. The CSV holds both runs side by side, so the file picker does not open it. It opens the two original reports.

To reproduce the separate support decision, install agent-reliability-ci **3.11.0**. Start from the repository root using the original LF files. Keep paths relative. Choose a new output filename.

```sh
cd compare/fixture/support
arci verdict rule.yaml --baseline baseline.jsonl --candidate candidate.jsonl --json replay.json
```

Compare the result with [the recorded decision](fixture/support/decision.json). The CLI hashes input bytes. A CRLF checkout changes the digests. The offline builder normalizes the checked-in sources to LF, checks hashes and reconciles the supplied counts against each evaluated prefix. The browser never decides about a release.

The optional 89-task planning example uses [the original planner JSON](fixture/plan-89.json). Its 10% disagreement is hypothetical. The default field is blank. Only an exact match in the public demo shows the stored projections. Reproduce them from any directory with the released CLI.

```sh
arci plan change --rule interval --tasks 89 --max-rounds 3,5,10,20,30 --differ 1/10 --loss 3/100 --block-above 1/50 --pass-below 1/20 --target-probability 4/5 --format json
```

## Build and verify

Use Node.js 22 or newer at the repository root. No package installation is needed.

```sh
node compare/build.mjs
node compare/build.mjs --check
node --test compare/tests/*.test.mjs
```

Edit `page.html`, `style.css` and the source modules. `index.html` is generated. The answer panel lives in the `second-opinion*` files. Both the standalone page and the site use them as they are. The bundled Inter font and SIL Open Font License come from the calculator page at `e6128e19`. To refresh `social-card.png`, run `node compare/public-site/card.mjs --write home` and inspect the generated preview. Font rasterization can vary across browsers.

### Stage an offline release

```sh
node compare/stage.mjs /absolute/path/to/an-empty-folder
node compare/browser-checks.mjs /absolute/path/to/an-empty-folder
```

Choose a new or empty directory outside the repository. The staging script uses local Git objects for the calculator at `e6128e19`, the numerical baseline `61c7edc5` and releases v3.8.0 and v3.10.0. It preserves `pages/` as an internal test baseline, runs the original offline verifier and leaves branch state untouched. Browser checks use the calculator’s headless driver with Chrome or Edge. No command above publishes anything.

### Publish a verified build

1. Run the repository’s [POSIX checks](../.github/workflows/ci.yml). Retain `SHA256SUMS`, the previous release and the `offline/` download separately from the website.
2. Use the [public site build and checks](public-site/README.md) for arcievals.com. Keep the standalone staging tree separate. Its historical review links now open the worked example.
3. Publish `space/` to the static Hugging Face Space. Verify the embedded app, downloads and clipboard behavior.
4. After the Cloudflare routes work, copy the two HTML files from `redirects/` to the matching `index.html` and `compare/index.html` paths on the existing `gh-pages` branch. Preserve its history and `dev/` checks. Verify old calculator bookmarks and Compare shortcuts. Keep `pages/` for tests, since publishing it would restore the former site.
