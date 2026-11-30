# How can a team tell whether a harness change made its agent worse?

29 November 2026

## Read this first

- A harness includes the prompt, settings and tools around a model. Changing one prompt line affected a Claude Code evaluation.
- Repeating the same tasks can produce different scores, even with the same model and settings.
- Testing the old and new versions on the same cases lets a team compare what happened on each case.
- Tools already compare versions. Requiring a clear improvement and ruling out an unacceptable drop answer different questions.
- Whether practitioners want a statistical verdict on every change remains open.

## How this was done

The first round looked for incidents, tools, research on measurement, integration formats and regulatory requirements. The second followed up on gaps. In each round, three separate verifier agents checked each claim selected for review. A claim was kept when at least two of the three upheld it. The votes record agreement about what a source supports. The rounds did not run a comparison of the tools.

| Round | Sources fetched | Claims extracted | Claims checked | Upheld | Refuted | Findings after synthesis |
|---|---:|---:|---:|---:|---:|---:|
| Initial search | 21 | 104 | 25 | 21 | 4 | 6 |
| Gap fill | 21 | 104 | 25 | 22 | 3 | 12 |

The findings group related claims. The gap fill also listed a verifier’s unvoted lead and an inference drawn across tools. Both are labelled below. Dates on links give the publication or release date where known, or the research date for pages that can change.

## What the evidence says

### Changes, repeated runs and grading

**A harness edit can escape routine checks (high confidence).** Anthropic traced user reports to a lower default reasoning effort, a bug that cleared earlier thinking on every turn, and a new instruction to be brief. The thinking bug passed review and tests. A broader evaluation later measured a 3% drop on one evaluation after the prompt edit. This is one vendor’s account of one incident. [Anthropic postmortem, 23 Apr 2026](https://www.anthropic.com/engineering/april-23-postmortem)

**The same agent can score differently from run to run (high confidence).** On SWE-Bench-Verified, choosing a different run moved the score by 2.2 to 6.0 points. Even temperature 0 produced different runs. In that study’s calculation, detecting a two-point change took about 9 runs per version and a one-point change about 36. On OSWorld, succeeding at least once in ten attempts was much more common than succeeding every time. On four science tasks, about 54% of the variation among genuine attempts was within the same configuration. These are benchmark-specific estimates from preprints. [SWE-Bench study, 23 Mar 2026](https://arxiv.org/html/2602.07150v2) · [OSWorld study, Apr 2026](https://arxiv.org/pdf/2604.17849) · [Science tasks, 1 Oct 2026](https://arxiv.org/pdf/2610.01618)

**Changing the harness can change which model comes out ahead (medium confidence).** On 100 coding tasks, one experiment found more variation between the authors’ three harnesses than between their three models. Rankings reversed in six of nine comparisons. A separate science study found that the task information, reasoning mode and time budget affected consistency. Both studies covered a small set of configurations. [Harness study, 7 May 2026](https://arxiv.org/pdf/2605.23950) · [Science tasks, 1 Oct 2026](https://arxiv.org/pdf/2610.01618)

**Paired comparisons and three-way decisions have precedents (medium confidence).** Anthropic describes comparing variants on the same questions and analysing the difference for each question. This reduces the influence of question difficulty. The AgentAssay paper describes three possible outcomes of a regression test. The second round left the installed CLI’s exact labels unresolved. [AgentAssay paper, 3 Mar 2026](https://arxiv.org/pdf/2603.02601) · [Anthropic on paired differences, 19 Nov 2024](https://www.anthropic.com/engineering/statistical-approach-to-model-evals)

**Skill and plugin checks provide results that other tools could read (high confidence).** Claude’s experimental plugin evaluation writes JSON and checks each case’s mean against a threshold. OpenAI’s January guide runs each example case once, checks the commands and files in the JSONL trace, then applies a grading rubric. These examples check behaviour without deciding whether a new version stays within a chosen margin of an old one. The finding covers the documented workflows. [Plugin eval docs, checked 29 Nov 2026](https://code.claude.com/docs/en/plugin-evals) · [OpenAI skill-testing guide, Jan 2026](https://developers.openai.com/blog/eval-skills)

**The grader can change too (medium confidence).** When a hosted model grades the work, a different score can reflect a changed judge or rubric. A single-author preprint describes this ambiguity. The reviewers upheld the problem and disputed the claimed accuracy of the proposed way to identify the cause. [Judge drift paper, 13 Jun 2026](https://arxiv.org/pdf/2606.15474)

### What the tool and policy checks found

**MLflow can require a statistically significant improvement (high confidence).** Its experimental comparison matches two evaluation runs. It uses McNemar’s test on binary scores and a signed-rank test on other scores, and reports an interval for the mean paired difference. Its CI assertion checks the direction and significance for every selected scorer. It does not use that interval to decide whether a small drop is acceptable. The implementation of the assertion was read on the development branch. [Comparison API, checked 29 Nov 2026](https://mlflow.org/docs/latest/api_reference/_modules/mlflow/genai/evaluation/comparison/comparison.html) · [MLflow release, 2 Nov 2026](https://mlflow.org/releases/3.18.0/) · [Package metadata, checked 29 Nov 2026](https://pypi.org/pypi/mlflow/json) · [Assertion implementation, checked 29 Nov 2026](https://github.com/mlflow/mlflow/blob/master/mlflow/genai/evaluation/comparison/entities.py)

**Microsoft waza fixes the comparison plan before collecting paired attempts (medium confidence).** Its release policy bounds the difference in pass rates and evaluates the new collection at a fixed sample size. An inconclusive comparison counts as a nonpass. Mock collection checks the harness. The native collection reviewed covered single-turn text and excluded skills and client tools. Local hashes check consistency without establishing who witnessed the plan. [waza CLI reference, 21 Nov 2026](https://microsoft.github.io/waza/reference/cli/)

**Inspect logs can be paired by case and repeat (medium confidence).** The inspect-mlflow add-on matches old and new logs by sample ID and epoch. It applies McNemar’s test to binary scores and a bootstrap to continuous scores. It returns a Python result object. The review found no documented exit-code gate or repeat scheduler for that API. Inspect AI itself documents intervals for a single mean. The reviewers read only part of its changelog, so the core comparison question remains open. [Comparison API, checked 29 Nov 2026](https://inspect-mlflow.readthedocs.io/en/latest/comparison.html) · [Package release, 7 Oct 2026](https://pypi.org/project/inspect-mlflow/) · [Add-on repository, checked 29 Nov 2026](https://github.com/debu-sinha/inspect-mlflow) · [Inspect changelog, 23 Nov 2026](https://inspect.aisi.org.uk/CHANGELOG.html)

**Other Inspect add-ons are leads (low confidence, unvoted).** A verifier mentioned evalsig as a possible reader of Inspect exports with paired tests and CI outcomes, and evalconfidence as another possible comparison tool. The latter’s package page did not load. The rounds did not verify either workflow. [evalsig package, 17 May 2026](https://pypi.org/project/evalsig/)

**Claude’s plugin gate uses the score with the plugin installed (high confidence).** Its optional comparison runs the cases with and without the plugin. The difference appears in the report. The exit code depends on whether each with-plugin mean meets the absolute threshold. A grader can use a saved transcript as a reference. The CLI check covered version 2.1.322 and the reviewers read part of the changelog. [Plugin evaluation, checked 29 Nov 2026](https://code.claude.com/docs/en/plugin-evals) · [Skills guide, checked 29 Nov 2026](https://code.claude.com/docs/en/skills.md) · [Claude Code changelog, checked 29 Nov 2026](https://raw.githubusercontent.com/anthropics/claude-code/main/CHANGELOG.md)

**Skill-creator compares two versions without telling the judge which is which (high confidence).** A comparator chooses A, B or a tie using a rubric. A separate benchmark mode repeats runs and reports means and spread. The documented version comparison supplies a judge’s choice without a significance test or CI exit code. [Skills guide, checked 29 Nov 2026](https://code.claude.com/docs/en/skills.md) · [Skill evaluation guide, checked 29 Nov 2026](https://agentskills.io/skill-creation/evaluating-skills)

**Eval-bench tests a Git revision against the working tree (high confidence).** It gives both versions the same prompts, runs Claude Code and grades the answers with a model. Its gate compares the mean score change with a fixed threshold. Its docs suggest running an unchanged baseline twice to see how much the judge varies. That procedure gives a guide to choosing a threshold. It does not establish an error rate for the decision. [Eval-bench repository, checked 29 Nov 2026](https://github.com/derberg/eval-bench) · [Package release, 20 Nov 2026](https://registry.npmjs.org/eval-bench)

**November’s stable Codex releases did not announce a version-comparison gate (high confidence).** The skill changes found concerned permissions, migration and authoring. This finding covers the stable release notes reviewed through 24 November. The later alpha entries had empty notes. [Codex changelog, checked 29 Nov 2026](https://learn.chatgpt.com/docs/changelog) · [Codex CLI release, 24 Nov 2026](https://github.com/openai/codex/releases/tag/rust-v0.172.0)

**AgentAssay’s publication and release records answer different questions (medium confidence).** The last package release the round found was 0.2.3 on 17 April. It found an October policy branch that had not merged. Release and download records give a dated activity snapshot. They do not establish how many teams use the tool or what labels its CLI prints. [AgentAssay package, checked 29 Nov 2026](https://pypi.org/project/agentassay/) · [Project history, checked 29 Nov 2026](https://github.com/qualixar/agentassay) · [Download counts, checked 29 Nov 2026](https://pypistats.org/api/packages/agentassay/recent)

**Kalibra compares two groups of traces (high confidence).** It tests differences in rates and uses a bootstrap on continuous scores, treating the groups as independent. Its CI gate checks fixed thresholds. A difference that is insignificant or cannot be assessed skips the check and can pass with a warning. Repeated runs are pooled. This describes the implementation reviewed, including the June change to skipped checks. [Kalibra repository, checked 29 Nov 2026](https://github.com/khan5v/kalibra) · [Getting started, checked 29 Nov 2026](https://kalibra.pages.dev/getting-started/)

**The EU AI Act specifies test records for providers of high-risk systems (high confidence for the record requirement).** Annex IV calls for testing procedures, metrics, and dated and signed test logs and reports, including for changes planned in advance. It does not prescribe a statistical test or a verdict for every ordinary edit. The round reported later application dates of 2 December 2027 and 2 August 2028 for different categories. The timing received a split vote and came from commentary and a redline. The reviewers did not check the Official Journal. [Annex IV, checked 29 Nov 2026](https://artificialintelligenceact.eu/annex/4/) · [Commission service desk, checked 29 Nov 2026](https://ai-act-service-desk.ec.europa.eu/en/ai-act/annex-4)

**The tools address different parts of a change decision (medium confidence, inference across findings).** MLflow tests for improvement, waza assesses a fixed paired collection, and skill tools compare versions on prompts. Their existence is evidence that developers have built these workflows. It leaves open whether users want an automated decision on every edit. Evalsig remained an unverified lead in this comparison. [MLflow release, 2 Nov 2026](https://mlflow.org/releases/3.18.0/) · [waza CLI, 21 Nov 2026](https://microsoft.github.io/waza/reference/cli/) · [Eval-bench, checked 29 Nov 2026](https://github.com/derberg/eval-bench) · [Skills guide, checked 29 Nov 2026](https://code.claude.com/docs/en/skills.md) · [evalsig lead, checked 29 Nov 2026](https://pypi.org/project/evalsig/)

## Neighbouring tools

| Tool | What it does in the material reviewed | Dated source |
|---|---|---|
| Claude plugin eval | Repeats plugin cases and checks their mean scores against a threshold. | [Plugin eval docs, checked 29 Nov 2026](https://code.claude.com/docs/en/plugin-evals) |
| Codex exec | Writes event traces that a skill test can check and grade. | [OpenAI skill-testing guide, Jan 2026](https://developers.openai.com/blog/eval-skills) |
| Anthropic skill-creator | Runs a blind skill-version comparison or a repeated benchmark. | [Skills guide, checked 29 Nov 2026](https://code.claude.com/docs/en/skills.md) |
| Eval-bench | Runs prompts on two revisions and checks the change in their average score. | [Eval-bench repository, checked 29 Nov 2026](https://github.com/derberg/eval-bench) |
| MLflow | Pairs evaluation results and can require improvement in CI. | [MLflow release, 2 Nov 2026](https://mlflow.org/releases/3.18.0/) |
| Microsoft waza | Records a comparison plan, collects paired attempts and assesses that collection. | [waza CLI reference, 21 Nov 2026](https://microsoft.github.io/waza/reference/cli/) |
| Inspect AI | Records evaluation logs and reports intervals for a mean. | [Inspect changelog, 23 Nov 2026](https://inspect.aisi.org.uk/CHANGELOG.html) |
| inspect-mlflow | Aligns Inspect logs and computes per-case score changes and paired tests. | [Comparison API, checked 29 Nov 2026](https://inspect-mlflow.readthedocs.io/en/latest/comparison.html) |
| AgentAssay | Describes statistical regression testing for agent configurations. | [AgentAssay paper, 3 Mar 2026](https://arxiv.org/pdf/2603.02601) |
| Kalibra | Compares rates and continuous metrics from two sets of traces. | [Kalibra repository, checked 29 Nov 2026](https://github.com/khan5v/kalibra) |
| evalsig and evalconfidence | A verifier identified possible Inspect comparisons. Their behaviour remains unverified. | [evalsig package, 17 May 2026](https://pypi.org/project/evalsig/) (evalsig lead) |

## Refuted claims

Votes below count verifiers who upheld the claim and verifiers who rejected it, in that order.

| Claim the reviewers rejected | Vote | Source checked |
|---|---|---|
| AgentAssay’s sequential test cuts the trial count by 78% while preserving its guarantees. | 0–3 | [AgentAssay paper, 3 Mar 2026](https://arxiv.org/pdf/2603.02601) |
| Anthropic always requires a standard error derived from the central limit theorem. | 0–3 | [Anthropic on paired differences, 19 Nov 2024](https://www.anthropic.com/engineering/statistical-approach-to-model-evals) |
| The OSWorld paper’s per-task statistical tests use the same method as ARCI. | 0–3 | [OSWorld study, Apr 2026](https://arxiv.org/pdf/2604.17849) |
| The judge-drift method correctly attributed a silent update to the judge in 60 of 60 runs. | 1–2 | [Judge drift paper, 13 Jun 2026](https://arxiv.org/pdf/2606.15474) |
| A waza regression-percentage flag and four specific exit codes describe its release gate. | 0–3 | [waza CLI reference, 21 Nov 2026](https://microsoft.github.io/waza/reference/cli/) |
| The AgentAssay CLI prints PASS, FAIL and INCONCLUSIVE when comparing result files. | 1–2 | [AgentAssay package, checked 29 Nov 2026](https://pypi.org/project/agentassay/) |
| Kalibra’s reported adoption counts and release chronology establish that development stalled. | 0–3 | [Kalibra repository, checked 29 Nov 2026](https://github.com/khan5v/kalibra) |

## Open questions and gaps

- Do plugin authors, harness teams or CI owners want a statistical decision on every change? Which would use one first? The searches did not verify direct testimony from issues, forums or surveys.
- What paired tests, repeat scheduling, intervals or stopping rules do promptfoo, DeepEval/Confident AI, Braintrust, LangSmith, Langfuse, Opik and Arize Phoenix offer? Which accept Claude plugin JSON or Codex traces?
- What labels does AgentAssay actually return? How would a user exchange results with it? What do evalsig and evalconfidence support, and are they maintained? A search-result mention of a planned OpenAI Evals shutdown also remained unverified.
- Can a result travel through MCP, A2A or GitHub agentic CI? Which OpenTelemetry GenAI events or attributes describe evaluation results, and how stable are they?
- Do ISO/IEC 42001 audits or NIST AI RMF updates ask for evidence on individual changes? Would buyers or auditors accept a sealed verdict as part of a testing record?

## What this means for ARCI

- Let teams use their own test command on both versions, so the comparison measures the behaviour they care about.
- Pair repeated runs on the same tasks. Choose a tolerable drop and the points at which to check the results before collecting them.
- Keep INCONCLUSIVE available when the evidence cannot settle whether the change crossed the tolerance.
- Record the grader version and rubric alongside the harness settings so readers can investigate a score change.
- In the tools checked in these two rounds, the reviewers did not find the user’s own test command, paired rounds, a tolerance fixed beforehand, sequential looks and a sealed three-way verdict combined. The unanswered tool and demand questions limit that conclusion.
