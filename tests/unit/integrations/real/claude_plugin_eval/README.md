# Claude Code 2.1.322 plugin eval exports

These are scrubbed re-serialisations of real launches on 29 November 2026. The examples are under `examples/plugin_eval/`. Each launch used the model and judge alias `haiku`. These aliases identify the requests. The export does not identify the underlying dated model builds.

The table identifies each invocation by its plugin folder, run count, ablation and threshold. Each round was a separate invocation. The command template uses the recipe's publication, trust and budget flags. The JSON does not record the full command line.

```sh
claude plugin eval ./verdict-explainer-VERSION --runs RUNS --ablation ABLATION \
  THRESHOLD_FLAGS --model haiku --judge-model haiku --trust-plugin --no-publish \
  --max-cost-usd 0.5 --json OUTPUT.json
```

| Scrubbed file | VERSION | RUNS | ABLATION | THRESHOLD_FLAGS |
| --- | --- | --- | --- | --- |
| v1-r1, v1-r2, v1-r3 | v1 | 1 | none | `--threshold 0` |
| v2-r1, v2-r2, v2-r3 | v2 | 1 | none | `--threshold 0` |
| v3-r1, v3-r2, v3-r3 | v3 | 1 | none | `--threshold 0` |
| v1-runs3 | v1 | 3 | none | `--threshold 0` |
| v1-withwithout | v1 | 1 | with-without | `--threshold 0` |
| threshold-one (original v1-r1) | v1 | 1 | none | omitted, default 1 |

Run `python scrub.py ORIGINAL.json NEW.json` on one export. The script replaces the suite root and plugin paths with their folder names, preserves key order and checks the random temporary trace-path format. The paths identify individual runs for the reuse check. No trace contents are included. Each row's `source_sha256` refers to the scrubbed bytes.

The default-threshold file exercises campaign refusal. All v3 threshold-zero launches exited 0. Both INCONCLUSIVE cases failed in all three, and pass-equal also failed in round three. The example's grader decisions, including the model judge's votes, are preserved.
