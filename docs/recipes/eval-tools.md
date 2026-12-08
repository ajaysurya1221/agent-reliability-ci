# Use ARCI with your evaluation tool

Your tool runs the tests. ARCI pairs the old and new results by task id and
compares them against the loss in pass probability you are willing to accept.
For the MLflow and Langfuse recipes, the helper writes JSONL, a text file with
one JSON object per task.

| Tool | Version tested | Route | How it was tested | What to watch for |
| --- | --- | --- | --- | --- |
| [promptfoo](promptfoo.md) | 0.125.1 and 0.126.0 | Convert saved JSON for a descriptive verdict, or use check-change for fresh runs. | Both versions ran word checks with a scripted provider. A local HTTP stub tested cache hits in 0.126.0. | For fresh runs, use `--no-cache` and leave repeats off. For repeated runs, promptfoo's own `repeatStability` reports per-test pass-rate ranges. |
| [DeepEval](deepeval.md) | 4.3.6 | Pass pytest JUnit XML to check-change. | Pytest ran 20 word checks with the `ContainsWord` metric. | Give each input a stable pytest id. An exception in the test body counts as a failure. |
| [Opik](opik.md) | 2.3.7 | Pass pytest JUnit XML to check-change. | Pytest ran word checks with `@opik.llm_unit()` and a Python assertion. | Experiment logging contacts the cloud by default. Turn off logging and tracing for a local run. |
| [MLflow](mlflow.md) | 3.18.0 | Export `result_df` to JSONL for check-change. | `mlflow.genai.evaluate` ran 20 items with a Python scorer and local SQLite. | Check for prediction and scorer errors before using the score. MLflow also offers an experimental paired comparison, `mlflow.genai.compare_evaluations`. |
| [Langfuse](langfuse.md) | 5.2.0 | Export `item_results` to JSONL for check-change. | The Python SDK ran 20 word checks with `run_experiment`, tracing off and no live server. | Keep the input ids. If a task crashes, its item can disappear. If the evaluator crashes, the item can have an empty score list. |
| `claude plugin eval` | 2.1.322 | [Compare plugin versions](claude-plugin-eval.md) with check-change or convert a saved arm. | Three versions of a six-case skill, including genuine scored failures. | Use one run, no ablation, threshold zero and fixed model and judge. Related comparison tools include skill-creator (model-judged versions), eval-bench (repeated samples across refs with a fixed delta) and MLflow 3.18 (experimental paired runs). |
| `harbor` | up to commit `a05affba` (result `schema_version` 1) | [Convert a job folder](harbor.md) for a descriptive verdict. | 245 Terminal-Bench 2.0 leaderboard job folders (32803 trials) read without refusal; five real trials kept as fixtures. | Trials without a valid reward, as harbor's error policy decides it, are `error`; graded timeouts count by their reward, and so do infrastructure or API failures that harbor graded, which become `fail`. Jobs with many errors need `--max-errored-pairs`. Check that both runs used the same task versions. |
