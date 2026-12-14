# ARCI Compare

Open [index.html](index.html) from your local checkout in a current browser. It runs from disk. You can also download the raw HTML and open the saved file. No server, API key, account or package installation is needed for the demo.

[Open ARCI Compare](https://ajaysurya1221.github.io/agent-reliability-ci/compare/) or read the [worked release assessment](../docs/compare/sample.md).

## ARCI Switch

[Try the interactive example](https://arci-switch.pages.dev/) · [Read the one-page memo](https://arci-switch.pages.dev/#memo)

The dedicated Switch site uses the same local worksheet as Compare. Its **₹98,000** example compares two ways to route support requests. Each spends ₹120,000 on AI and resolves 95,400 of 100,000. Moving 200 failures from FAQs to billing adds 200 × (₹500 − ₹10). Against today's ₹740,000 total the two options save ₹84,000 and lose ₹14,000. These fictional alternatives differ from the full replacement example below.

One possible joint table for the demo lists successes on both models, only the current model, only the replacement and neither, in that order. The FAQ counts are 75,600 / 400 / 800 / 3,200. The billing counts are 18,400 / 600 / 200 / 800. Route FAQs to the cheaper model and billing to the current model. In each queue send 200 the other way. At slider position t, the 200 are drawn from 200 − t both-success and t current-only cases in each queue. This constructs a possible outcome table for illustration. A real router must act before grading. Test the actual policy on fresh cases.

The quick calculation assumes one recovery price. Its first loss occurs strictly beyond break-even. The worksheet accepts counts or rates, group price overrides, extra monthly overhead and one-time costs spread across a chosen horizon. Shared costs are allocated equally per request. For counts, it checks feasible one-grade changes in each arm and ranks by monthly impact toward reversal. It also finds the nearest positive break-even failure price by relative change, holding other inputs fixed. A mandatory failure or a group with no candidate successes holds the switch independently of money.

[Try Switch for free](https://ajaysurya1221.github.io/agent-reliability-ci/compare/#switch) · [Explore the Terminal-Bench example](https://ajaysurya1221.github.io/agent-reliability-ci/compare/#switch-example) · [Request a free review](https://arci-switch.pages.dev/#written)

Open the local [index.html](index.html) and choose **Switch**. The standalone release file `offline/ARCI-Switch.html` opens directly on Switch. No setup, model calls or data upload. The app supports the fixed shortcuts `#switch`, `#switch-example` and `#review`. Inputs stay out of the URL.

1. **See an equal score turn into a loss.** In the support example, 400 fewer FAQ failures save ₹4,000 and 400 more billing failures cost ₹200,000. Despite 95% success on both sides and ₹100,000 of model savings, the proposed switch adds ₹96,000 per month. Try invoice processing for a mandatory failure or code assistance for a potential saving. These are fictional examples.
2. **Reproduce the worked review.** Choose **Terminal-Bench comparison**. The rates come from all five rounds of the public runs. The traffic, prices, penalty and mandatory task are illustrative. The candidate saves ₹6,000 per month on those assumptions but fails the required installation. Read the [sample](../docs/compare/sample.md).
3. **Use your data.** Select **Use my saved runs** and open two [normalized JSONL files](#local-input-and-exports). Enter prices in a single currency, monthly production volume and the additional cost of handling one failure. Add groups for different costs, then assign tasks by name. A missing or errored pair blocks the estimate. Empty groups need tasks or removal. A decision JSON alone cannot supply both complete runs. Use **Enter my own rates** for a separate manual scenario. Changing source or resetting discards edits.
4. **Check the economics.** Each group contributes monthly volume × (current request price − replacement price − extra cost per failure × the drop in success probability). Task weights are equal within a group. Production volumes set the weights across groups. Break-even loss in points is 100 × price saving / cost per failure for that group alone. Each penalty varies independently from 50% to 150% in the stress test. This ignores sampling error, changing traffic, transition costs and correlated failures. A positive estimate still needs fresh evidence. A must-succeed group with any candidate failure triggers a hold.
5. **Plan one fresh test.** Choose one representative group, measure disagreement on independent runs of the same version and set your limits before collecting new data. The optional interval rule uses half-point steps. A break-even loss under 0.5 points cannot be protected by its PASS limit. The grouped scenario itself has no statistical guarantee. The [interval recipe](../docs/recipes/check-change.md) explains assumptions and limits. For a cap of R rounds and N tasks, allow N × (2R + 1) attempts including discovery. Pricing assumes a common conservative cost per attempt. Run the generated `arci plan change` command locally with ARCI 3.10.0 to check feasibility and power. It makes no model calls.
6. **Take the decision to the team.** After checking a cap you can select it to include an optional GitHub Actions step. Replace both placeholders with trusted JUnit commands scoped to precisely that group. Check the task list and run mandatory tests separately. Live evaluations may cost money. Review **Brief** before downloading Markdown or printing to PDF. The brief includes financial assumptions and anonymized groups in input order. Disable print headers if your path is sensitive.

Switch supports 1–20 nonempty groups with up to a billion monthly requests each and prices up to a million currency units with eight decimal places. Budget fields accept six decimals. Changing currency relabels the amounts. No exchange rates are fetched.

The free, open-source worksheet works without a review. The maintainer also offers [one free written review per team](../docs/compare/review.md) for the first ten qualifying teams. You need a decision within 30 days and graded results for both versions. The [private request form](https://arci-switch.pages.dev/#written) asks for a reply address and a few selections. Google Forms stores your response for the maintainer. The worksheet never attaches your results.

## Try the comparison

1. Select **Explore 24 changed tasks**. Inspect `regex-chess` or `chess-best-move`. Each trial mark opens with its task, and **Change** uses candidate minus baseline in percentage points.
2. Select **Decision replay**. Step between the two recorded looks. The full comparison covers five rounds. The retrospective rule crossed PASS after two. It provides no prospective error guarantee.
3. Select **Compare my own results**. Drop [the first JSONL](../examples/terminal_bench/forge-opus-4.6.jsonl) and [the second JSONL](../examples/terminal_bench/forge-gpt-5.4.jsonl) onto the baseline and candidate fields. These become a private session without a verdict. Alternatively select **Decision JSON** and open [the saved record](fixture/decision.json).
4. In **Plan a run**, enter disagreement from repetitions of the *same version*. For 89 tasks, copy the command for the exact scenario. The [calculator](https://ajaysurya1221.github.io/agent-reliability-ci/) has a smaller set of presets. Its planning rule is the optional interval rule.

### Local input and exports

Supply one UTF-8 object per line, for example `{"task_id":"case-7","round":1,"outcome":"pass"}`. Valid outcomes are `pass`, `fail` and `error`. A single unnumbered attempt per task is round 1. Keep round labels consistent within a file, consecutive from 1 and aligned between files. Repeated identities and inconsistent round sets are rejected. No fuzzy matching is performed. Missing rows are shown across the union of task IDs. If a pair is incomplete, the page suppresses global rates and excludes the affected task from the counts of changes. The CLI has its own stricter input contract.

- Limits per input are 8 MiB, 100,000 rows and 65,536 characters per JSONL line. The union is limited to 10,000 task IDs, 10,000 rounds and 100,000 task-round pairs. Task IDs are limited to 512 UTF-16 units. The map previews the first 180 tasks for large imports. Search and pagination cover all tasks.
- For native formats, use the [Promptfoo](../docs/recipes/promptfoo.md), [Inspect AI](../docs/recipes/inspect.md) or [Harbor](../docs/recipes/harbor.md) converter. Copy both commands from the import dialog. Confirm grading, ordering, timeouts and errors before comparing.
- The decision inspector displays `arci-outcomes/1` records from `arci verdict --json` with evaluated rounds. It checks shape and reconciles counts. It neither verifies signatures nor establishes whether the rule was fixed in advance. Use the [CLI and trusted inputs](../docs/recipes/verdict.md) to verify evidence. Other decision schemas and zero-round setup errors need the CLI.
- Local files never go into an upload, storage API, query string or fragment. **Export** creates aggregate-only PNG, Markdown and print output locally. Check totals before distributing. Disable browser print headers if the local path is sensitive. For private work use the standalone file in a trusted browser. A hosting site or browser extension is outside the page’s control.

### Reproduce the evidence

The two ForgeCode submissions come from [Terminal-Bench 2.0 leaderboard data](https://huggingface.co/datasets/harborframework/terminal-bench-2-leaderboard/tree/572b2614be2c0cb2527e14f5b1e4026f1072e6c1) under Apache-2.0. See [provenance and conversion](../examples/terminal_bench/README.md) and [NOTICE](../NOTICE). ARCI did not run the submissions.

With agent-reliability-ci **3.10.0** installed, start from the repository root using the original LF files. Keep paths relative. Choose an unused output file.

```sh
cd examples/terminal_bench
arci verdict rule.yaml --baseline forge-opus-4.6.jsonl --candidate forge-gpt-5.4.jsonl --json decision.json
```

Compare the resulting record with [fixture/decision.json](fixture/decision.json). The CLI hashes input bytes. A CRLF checkout will produce different input digests. The offline builder normalizes the checked-in sources to LF, checks hashes, and reconciles the supplied counts against each evaluated prefix. It never makes a statistical decision.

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

Edit `page.html`, `style.css` and the source modules. `index.html` is generated. The bundled Inter font and SIL Open Font License come from the calculator page at `e6128e19`. To refresh `social-card.png`, open the rebuilt demo in Chrome, select **Share** and download the public image. Font rasterization can vary across browsers.

### Stage an offline release

```sh
node compare/stage.mjs /absolute/path/to/an-empty-folder
node compare/browser-checks.mjs /absolute/path/to/an-empty-folder
```

Choose a new or empty directory outside this repository. The output contains a static Space, a GitHub Pages tree, an offline Switch file and a dedicated `site/` bundle. Upload only the contents of `site/` to Cloudflare Pages. Keep `SHA256SUMS` with the release. The staging script requires local Git objects for the calculator at `e6128e19`, the numerical baseline `61c7edc5` and releases v3.8.0 and v3.10.0. It runs the original offline verifier and leaves branch state untouched. Check for upstream changes before adopting the staged tree. Preserve the calculator’s own `dev/` checks. Its installation instructions and links point to 3.10.0.

Browser checks reuse the staged calculator’s headless driver with Chrome or Edge. They load both pages from disk with HTTP and HTTPS requests blocked. Before publication run the repository’s [POSIX checks](../.github/workflows/ci.yml). Verify the real hosting URLs, preview metadata, downloads and clipboard behavior in the hosting frame. No command above publishes anything.
