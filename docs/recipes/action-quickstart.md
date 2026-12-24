# Try the ARCI Action without a model key

Run a deterministic fixture first. It exercises discovery, paired rounds, the job summary and the exit code. GitHub needs network access to fetch the actions and install Python packages. The fixture runs locally without a model or API key. Normal runner usage applies.

## Run the passing case

Save this as `.github/workflows/arci-smoke.yml` on your default branch. In **Actions**, select **ARCI smoke test**, then **Run workflow**. The fixture ships with ARCI, so this job needs no checkout.

```yaml
name: ARCI smoke test
on: workflow_dispatch
permissions:
  contents: read

jobs:
  compare:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0
        with:
          python-version: "3.12"
      - name: Compare two copies of the same fixture
        id: change
        uses: ajaysurya1221/agent-reliability-ci@eeed2b10c9d0c54df0f4eef3f145a7d17fc4899d # v3.12.0
        with:
          mode: check-change
          baseline: python -m arci.examples.change_fixture old {out}
          candidate: python -m arci.examples.change_fixture old {out}
          format: jsonl
          margin: "1/10"
          max-rounds: "20"
          upload-evidence: "false"
```

## Check that a failure reaches CI

In the candidate line, replace `old` with `new` and run again. The second job should fail. Compare the job summary with the [fixture checks in ARCI's CI](../../.github/workflows/ci.yml).

| Baseline | Candidate | Expected verdict | Exit code | Stopping round |
|---|---|---|---:|---:|
| old | old | PASS | 0 | 4 |
| old | new | BLOCK | 1 | 1 |

The action exposes `verdict`, `exit-code` and `report` (the report path). The fixture checks wiring and makes no claim about your agent.

| Exit code | Verdict | What happens in GitHub Actions |
|---:|---|---|
| 0 | PASS | The step passes. |
| 1 | BLOCK | The step fails. Inspect the regression. |
| 2 | INCONCLUSIVE | The step fails by default. Set `allow-inconclusive: "true"` to let this verdict pass the step. |
| 3 | ERROR | The step fails even with `allow-inconclusive` enabled. Inspect the inputs and run logs. |

## Connect a real suite

Check out trusted test code and install its dependencies first. Replace both commands with your own. Keep a literal `{out}` for each command to write its results, with identical task IDs on both sides. Choose a tolerable loss and a cap before collection. At this cap, budget for one discovery launch plus up to 40 evaluated launches. Use a fresh output directory for every check.

Keep sensitive outputs out of artifacts and logs. Do not run code from untrusted pull requests with credentials. Read [forks and secrets](check-change.md#forks-and-secrets) and the [Action inputs](../../action.yml) before enabling pull request runs.
