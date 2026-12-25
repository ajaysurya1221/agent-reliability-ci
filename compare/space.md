---
title: ARCI
emoji: 🔬
colorFrom: blue
colorTo: indigo
sdk: static
app_file: index.html
license: apache-2.0
short_description: Compare agent runs, estimate costs and plan a fresh test.
tags:
  - evaluation
  - agents
  - swe-bench

---

# ARCI

**OpenHands resolved 37 more issues on SWE-bench Verified.** On 452 issues with submissions in both runs, the [April](https://results.eval.all-hands.dev/swebench/litellm_proxy-anthropic-claude-opus-4-7/24583721908/output.report.json) and [June](https://results.eval.all-hands.dev/swebench/litellm_proxy-anthropic-claude-opus-4-7/26818006424/output.report.json) runs each resolved 371. June resolved 37 of the 48 issues without an April submission. The dates and SDK versions differed. [Inspect the coverage table](https://arcievals.com/case-studies/evaluation-coverage/) to see which issues changed. This example has no release verdict.

1. **Compare** the separate synthetic support runs. Both versions passed 388 of 445 trials. Support B scored lower on 11 tasks and higher on nine. The descriptive PASS used the first two rounds (178 pairs) under a retrospective rule with no error guarantee.
2. **Switch** to the cost worksheet. Choose **Synthetic support example** to price the invented grades with fictional traffic, costs and requirements. See why a required account recovery failure can outweigh a projected saving.
3. **Plan** a fresh test for all tasks, one workflow or a selection. Try **Plan a recheck** on the three tasks that lost all candidate passes. At the default cap the workload falls from 979 to 807 task executions, while command launches rise from 11 to 269. A subset result covers that subset alone. For the interval rule, measure disagreement between repetitions of the same version.

Try the captured Promptfoo example to see how random results can change two task scores even when the scripted provider ignores the prompts. No model calls are needed.

Open the saved results of two versions to see whether the average really moved: JSONL, CSV, a SWE-bench report, a skill-creator benchmark, a `claude plugin eval` file, or the file that `arci compare --json` writes. An `arci-outcomes/1` record opens too. The page has no upload or tracking endpoint. For sensitive data, download the standalone `index.html` and open it offline in a trusted browser, outside any host frame.

[Open ARCI](https://arcievals.com/) · [Read the sample report](https://arcievals.com/compare/#memo) · [Advanced calculator](https://arcievals.com/plan/calculator/) · [Source and instructions](https://github.com/ajaysurya1221/agent-reliability-ci/tree/main/compare) · [Email Ajay](mailto:ajaysuryasenthilrajan@gmail.com) · [LinkedIn](https://www.linkedin.com/in/ajay-surya-senthilrajan/)

See LICENSE and NOTICE for source credits. The embedded Inter font retains its SIL Open Font License in the HTML.
