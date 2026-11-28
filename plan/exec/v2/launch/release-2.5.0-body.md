Release page text for the tag v2.5.0. The maintainer publishes the page. Title and everything
below the line go on the page. Both packages are on PyPI and verified (28 Nov 2026): the four
hashes at the end are the workflow's SHA256SUMS and equal what PyPI serves; each file has one
trusted-publishing attestation from `release.yml`; `arci demo` exit 0, both `--example` runs
exit 1 with `RESULT: REAL DROP`, from an empty folder through `uvx`.
Pre-filled page: https://github.com/ajaysurya1221/agent-reliability-ci/releases/new?tag=v2.5.0&title=v2.5.0%3A%20check-change%20and%20five%20evaluation-tool%20routes

Title: v2.5.0: check-change and five evaluation-tool routes

---

A minor release: one new command, one new format and one new conversion. No existing command, exit code, fixed text or record changes meaning.

```sh
uvx --from agent-reliability-ci==2.5.0 arci check-change --help
```

### New
- **`arci check-change`** compares two versions of an agent, prompt, skill or setting using your own test command. It runs one unscored discovery launch, registers the rule before either evaluated side runs, then runs both commands on fresh paired rounds and answers PASS, BLOCK or INCONCLUSIVE against the margin you set. Sealed decisions name the snapshots used for replay, so `arci verdict` can reproduce them by hand. It reads pytest JUnit XML, CSV, JSONL or promptfoo JSON. See the [check-change recipe](https://github.com/ajaysurya1221/agent-reliability-ci/blob/v2.5.0/docs/recipes/check-change.md).
- **`arci convert --from promptfoo`** turns a saved promptfoo JSON export into rows for the descriptive `arci verdict`. `arci check-change --format promptfoo` compares fresh promptfoo runs.
- **Recipes for promptfoo, DeepEval, Opik, MLflow and Langfuse** ([index](https://github.com/ajaysurya1221/agent-reliability-ci/blob/v2.5.0/docs/recipes/eval-tools.md)). Each page says how its route was tested. The Langfuse page was checked against Langfuse's library, not a live Langfuse server. MLflow has its own comparison of two runs (`mlflow.genai.compare_evaluations`) and promptfoo prints pass-rate ranges with `--repeat`; the pages say so.

### Fixed
- When `arci convert` refuses and cannot remove its temporary file, the error names that file.

### What can differ from 2.4.1
- Records that carry the package version, such as `arci logs` decisions, carry 2.5.0, so their seal differs from the same input under 2.4.1. Nothing else changes meaning.

### Known limits, not fixed in 2.5.0
- Memory use of `check-change` grows slowly with the number of rounds (a few values per task per round; one results file is read at a time). Design record 0019 said it did not grow; [record 0021](https://github.com/ajaysurya1221/agent-reliability-ci/blob/v2.5.0/docs/design/0021-v2.5.0-release.md) corrects that.
- `check-change`: a Ctrl-C or a terminal write failure while a finished verdict is being printed leaves the printed verdict lines above a cancellation (exit 130) or ERROR report (exit 3). The exit status and the last line that starts with `ERROR:` or `VERDICT:` are the result.
- If the operating system refuses to remove `convert`'s temporary file, the file stays (`convert` names it).
- The two known limits of 2.4.1 stay open.
- Windows: install and `--help` only; `check-change` does not run there.
- Nobody outside the project has asked for these commands yet.

### Documents
- The log readers are checked against Claude Code 2.1.326 and 2.1.330 and Codex CLI 0.171.0 ([docs/LOG_FORMATS.md](https://github.com/ajaysurya1221/agent-reliability-ci/blob/v2.5.0/docs/LOG_FORMATS.md) says what each check was).
- A descriptive [log-signals study](https://github.com/ajaysurya1221/agent-reliability-ci/tree/v2.5.0/docs/results/log-signals-study) of public Codex sessions. It does not validate these measures against any outcome.
- CI installs uv 0.13.4.

Changelog: [v2.5.0](https://github.com/ajaysurya1221/agent-reliability-ci/blob/v2.5.0/CHANGELOG.md) · Design record: [0021](https://github.com/ajaysurya1221/agent-reliability-ci/blob/v2.5.0/docs/design/0021-v2.5.0-release.md) · Compatibility: [docs/COMPATIBILITY.md](https://github.com/ajaysurya1221/agent-reliability-ci/blob/v2.5.0/docs/COMPATIBILITY.md) · PyPI: [realornoise](https://pypi.org/project/realornoise/2.5.0/), [agent-reliability-ci](https://pypi.org/project/agent-reliability-ci/2.5.0/)

SHA-256 of the files on PyPI:
- `cdb07993b3d02608ac183b95a381f64d8702988f44a90c3304dbe2b0e00db0ad` (agent-reliability-ci wheel)
- `8e2dafbc86c738891b356a271222d7173ec27eb9d9bd7d92d6ae1da870a56ce5` (agent-reliability-ci sdist)
- `73f0b2b73a49ba736208ccae91315010c72fc5cf860a0414cb575e1caeef6794` (realornoise wheel)
- `7d87a3e4088305a3cce3fe0058fba01c9d4ef0bf3f8aec8ed664b6e1feaedac0` (realornoise sdist)
