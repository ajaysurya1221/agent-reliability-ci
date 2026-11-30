# Comparing a harness change

A threshold on one version, a paired test for improvement and a test for a tolerable loss answer different questions. The table describes the workflows in the material reviewed on 29 Nov 2026. [Research findings and scope](https://github.com/ajaysurya1221/agent-reliability-ci/blob/b3672883a2aefd93acfd06ad4d6b71e03ad54989/docs/research/2026-11-29-harness-change-needs.md)

| Tool | What it compares or records | Dated source |
|---|---|---|
| Claude plugin eval | Repeats cases and checks each with-plugin mean against an absolute threshold. Its optional comparison also reports the difference with the plugin removed. | [Plugin eval docs, checked 29 Nov 2026](https://code.claude.com/docs/en/plugin-evals) |
| Codex exec | Writes a JSONL trace. The skill-testing example checks commands and files in the trace, then grades the result with a rubric. | [OpenAI skill-testing guide, Jan 2026](https://developers.openai.com/blog/eval-skills) |
| Anthropic skill-creator | A judge compares two skill versions blind and chooses A, B or a tie. A separate benchmark repeats runs and reports means and spread. | [Skills guide, checked 29 Nov 2026](https://code.claude.com/docs/en/skills.md) |
| Eval-bench | Runs the same prompts on a Git revision and the working tree, grades both, and compares the mean score change with a fixed threshold. | [Eval-bench repository, checked 29 Nov 2026](https://github.com/derberg/eval-bench) |
| MLflow | Pairs two evaluation runs. Its experimental comparison can require a statistically significant improvement for each selected scorer in CI. | [MLflow release, 2 Nov 2026](https://mlflow.org/releases/3.18.0/) · [Comparison API, checked 29 Nov 2026](https://mlflow.org/docs/latest/api_reference/_modules/mlflow/genai/evaluation/comparison/comparison.html) |
| Microsoft waza | Records a plan before collecting paired attempts and assesses the pass-rate difference at the fixed sample size. An inconclusive comparison counts as a nonpass. | [waza CLI reference, 21 Nov 2026](https://microsoft.github.io/waza/reference/cli/) |
| Inspect AI | Records evaluation logs and reports intervals for a mean. The research left open which version comparisons core Inspect supports. | [Inspect changelog, 23 Nov 2026](https://inspect.aisi.org.uk/CHANGELOG.html) |
| inspect-mlflow | Matches Inspect logs by sample ID and epoch. It uses McNemar’s test for binary scores and a bootstrap for continuous scores. | [Comparison API, checked 29 Nov 2026](https://inspect-mlflow.readthedocs.io/en/latest/comparison.html) |
| AgentAssay | The paper describes three possible outcomes of a regression test on agent configurations. The installed CLI’s labels remained unverified. | [AgentAssay paper, 3 Mar 2026](https://arxiv.org/pdf/2603.02601) |
| Kalibra | Compares rates and continuous scores in two independent groups of traces. Its CI gate checks fixed thresholds and can skip a check with a warning. | [Kalibra repository, checked 29 Nov 2026](https://github.com/khan5v/kalibra) |
| evalsig and evalconfidence | A verifier identified both as possible tools for comparing Inspect exports. Their workflows remained unverified. | [evalsig package, 17 May 2026](https://pypi.org/project/evalsig/) |

## What ARCI adds

ARCI runs your own test command in fresh paired rounds on the same tasks. You fix a tolerance for loss beforehand. ARCI looks after every round and seals a three-way verdict of PASS, BLOCK or INCONCLUSIVE. These features were not found combined in the tools checked on 29 Nov 2026. [Check-change recipe](recipes/check-change.md)
