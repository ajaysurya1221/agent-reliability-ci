# Synthetic support workflows

These invented binary grades exercise the offline viewer, cost calculator and recorded replay. They contain no customer results. Each row has a task ID, a round number and a pass or fail. Both files cover the same 89 checks in five rounds. The task count matches the viewer's separate illustrative planning table.

Reproduce the descriptive record from this directory with ARCI 3.11.0. Write a fresh filename.

```sh
arci verdict rule.yaml --baseline baseline.jsonl --candidate candidate.jsonl --json replay.json
```

The rule was set after the grades existed. Its PASS describes only the first two rounds, carries no error guarantee and cannot clear account recovery. See the [cost calculation](../../../docs/compare/sample.md).
