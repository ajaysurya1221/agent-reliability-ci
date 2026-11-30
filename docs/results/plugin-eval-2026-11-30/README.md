# Plugin comparisons of 30 Nov 2026: the printed reports

These are the reports `arci check-change --format claude-plugin-eval` printed for the two
comparisons described in the [plugin recipe](../../recipes/claude-plugin-eval.md#real-runs). One
maintainer ran each comparison once with Claude Code 2.1.322 and `haiku` as model and judge, six
cases and a cap of 20 rounds, on the 3.0.0 release candidate. They were not a study.

| File | Comparison | Verdict |
|---|---|---|
| [v1-v3-report.txt](v1-v3-report.txt) | v3 deleted the INCONCLUSIVE instruction | BLOCK at round 11 |
| [v1-v2-report.txt](v1-v2-report.txt) | v2 added one "under 15 words" line | INCONCLUSIVE after 20 rounds |

Each file is the report exactly as printed, except one line: the folder named after
`Files in` is shortened to the campaign's own folder name, because the full path was local.
The per-round table in each report (pairs, losses, wins, and the PASS and BLOCK evidence after
every round) is the source of the README's replay and evidence pictures.
