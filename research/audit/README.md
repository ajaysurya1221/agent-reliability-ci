# Terminal-Bench replay and independent recount

This is an exploratory reanalysis of existing public records. It does not qualify a rule, run an agent, or authorize live calls. All submission pairings and error treatments are retrospective. See the [paper](PAPER.md) and [corrections](CORRECTIONS.md) for the scope of the findings.

The [numerical challenge](CHALLENGE.md) separately checks the synthetic selection results, the fixed-round limits and the plug-in power comparisons.

## Reproduce offline

From the root of this checkout with Python 3.11+ and the project installed in the active environment, run

```sh
python -B -m research.audit
python -B -m research.audit.recount
python -B -m research.audit.verify_timing
python -B -m research.audit.challenge
python -B -m pytest -p no:cacheprovider tests/unit/audit_research
```

The first command rebuilds the three outputs in memory and compares each byte, allowing CRLF checkout conversion. Pass `--write` to replace those three files. It imports the local ARCI kernel and otherwise uses only the Python standard library. No downloads or archived reviewer scripts execute. The independent recount uses only the standard library and requires assertions enabled. Tests use the project's existing development environment.

## Optional upstream verification

The [source receipt](upstream.json) covers 75 submissions and 245 jobs in the pinned public Git tree, including 73 metadata files and all 32,803 trial records. From this checkout, run `python -B -m research.audit.upstream /path/to/local-leaderboard-repo`. Use a trusted, local Git copy of the dataset with the commit and trees at `572b2614be2c0cb2527e14f5b1e4026f1072e6c1`. Keep the data outside ARCI. The required blobs under `submissions/terminal-bench/2.0/` are `*/metadata.yaml`, `*/*/config.json` and `*/*/*/result.json`. A partial clone needs those objects already present. The verifier disables lazy fetching and Git transports. It resolves the pinned tree directly, regardless of the checked-out branch.

[upstream.py](upstream.py) checks each blob against its object ID, reconstructs all 18 fields without running the original extractor, and compares the complete uncompressed CSV byte for byte. It also feeds each result through the actual Harbor trial parser to compare grades and recorded agent timeouts. This is an internal replication of the extraction from published records. It does not establish how those records were collected. Complete this step separately from the network-free CI tests, which exercise corrupted inputs and check the committed receipt.

## What is covered

- [records.py](records.py) verifies the SHA-256 of the [compressed CSV](../independent-review-2026-12/data/tb2_trials.csv.gz) extracted in [PR 101](https://github.com/ajaysurya1221/agent-reliability-ci/pull/101). The upstream revision is the [Terminal-Bench 2.0 leaderboard snapshot](https://huggingface.co/datasets/harborframework/terminal-bench-2-leaderboard/tree/572b2614be2c0cb2527e14f5b1e4026f1072e6c1). The primary replay starts at this CSV. The separate upstream check reproduces it from Git objects. Neither can recover retries or trials the original authors did not publish.
- Each trial key includes submission, job and trial. We remove the `terminal-bench/` prefix and normalize `install-windows-3-11` to `install-windows-3.11`. A submission must have at least five trials for each of the same 89 tasks. Within a task, take the first five starts, assuming UTC for timestamps without an offset and breaking ties by trial and job. The resulting rounds are ranks within each task, not synchronized execution batches.
- [results.json](results.json) is the schema 1 summary. `source` reports the candidate pool and exclusions. `submissions` uses IDs in alphabetical order of public submission name. `n_pass` and `n_error` follow the top-level `tasks` order. Round vectors start at rank one. Counts are integers and rates are proportions. A missing reward is an error. A recorded reward of one is a pass, zero a fail. An agent timeout retains the recorded grade.
- `discordance` counts disagreeing pairs of observed pass indicators across the ten possible within-task pairs per task. Errors count as nonpasses in this descriptive measure. `graded_discordance` drops pairs with either outcome missing and divides the total disagreements by the remaining pair count. Tasks with fewer grades contribute fewer pairs. Neither statistic establishes an independent future flip probability.
- `sensitivity` gives the exactly-five, largest common checksum, complete-cost and single-job subsets and the same versus different checksum comparisons. Checksums alone cannot establish that task behavior changed. The upstream check found 197 explicit zero values exported as blanks. The four submissions with complete costs remain the same. Reported USD totals cover populated fields only. There is no cost imputation or live spending.

## Comparisons

[pairs.csv](pairs.csv) has one row per unordered pair. The submission with more recorded passes is the baseline, using the lower ID for exact ties. The observed gap is baseline minus candidate passes divided by 445 and multiplied by 100. Errors count as nonpasses **for ranking only** and in the associated descriptive gap calculations. Integer counts decide ties and membership in the [0, 2), [2, 5), [5, 10) and [10, 100] point bands. Adjacent pairs depend on this ordering.

- Columns named e.g. `10pt_default_tolerance` report the first crossing at a completed round or the terminal result. The corresponding `_round` field is the stopping round. `reverse_` swaps the arms in the replay. `errored_pairs` counts pairs containing one or two errors over all five rounds, including after a possible early stop.
- [replay.py](replay.py) calls the [integer wealth kernel](../../src/arci/suite_stats.py). Both treatments score every errored pair against the direction being tested. The default halts with ERROR before testing that round if the cumulative count exceeds five for a five-round plan or two for a two-round plan. The sensitivity labeled `adversarial` removes this cutoff. Its equivalent full-error plan fails the release plan check. `screen` uses a 0.1-point margin and no cutoff. This also fails the all-ties plan check. `bands[].arci` counts BLOCK under this screen, purely to audit the historical table.
- The `aa` records compare ranks 1 and 2 with 3 and 4, then 1 and 3 with 2 and 4. The fifth rank is unused. These splits reuse trials. The two-point margin with two rounds fails the all-ties check. Consult `eligibility` for each combination. A mechanically eligible plan still needs prospective registration and valid sampling to support an error guarantee.
- `fixed_low_points` and `fixed_high_points` use a normal approximation with 1.96 standard errors and independent trial sampling within each fixed task. For a task with k successes the sample variance contribution to total pass-count variance is k(5−k)/4. `task_` bounds use the standard error across 89 task-level gaps, treating tasks as independent samples. The `_z` flags require positive standard error and a positive lower endpoint. Both intervals are unadjusted for selection, repeated looks and multiplicity. `missing_` endpoints instead allow each missing outcome to be either zero or one, with no allowance for sampling error.
- `planning_trials` reproduces a one-look planning heuristic with the observed gap and a normal multiplier of 1.96 + 0.84. It estimates attempts per task per arm on a continuous scale. For each arm and task, let p be its observed pass proportion. Multiply the sum of the variance estimates by the squared multiplier, then divide by the squared difference between the two arms' sums of proportions. A tied score gives no finite estimate and leaves the CSV field blank.

### How variance assumptions affect the planning estimate

The original plug-in variance p(1−p) uses the observed proportion as if it were known. The sample variance for five binary attempts is 5p(1−p)/4. It uses the same finite-sample correction as the fixed-task intervals. These two conventions give different medians in `pairs.planning`.

| Adjacent pairs | Plug-in | Sample variance |
|---|---:|---:|
| 56 positive gaps | `median_positive` 216.04 | `median_positive_sample_variance` 270.04 |
| All 71, with 15 ties assigned infinity | `median_with_ties` 419.44 | `median_with_ties_sample_variance` 524.30 |

Correcting the variance leaves the noisy, retrospectively selected gaps unchanged. These figures illustrate sensitivity. A prospective power calculation requires independently specified effects and sampling assumptions.

## Diagnostic tests

[permutations.py](permutations.py) uses 9,999 draws per submission. Python's `random.Random` is seeded with `tb2-slot-audit-v1:` and the submission name. For each variable task we choose a uniform ordering among the 120 permutations of five records, independently within each task. Start slots, task labels and time order stay fixed. The graded statistic restricts each permutation to the observed grades and places these in the original graded slots.

| Field | One-sided upper-tail statistic |
|---|---|
| `round` | Dispersion across five round pass totals, counting errors as nonpasses |
| `graded` | Dispersion of pass rates among graded trials in each round, with fixed denominators |
| `lag` | Lag-one autocorrelation of pass-indicator residuals in chronological order |
| `timeout` | Same lag statistic using the agent-timeout indicator |

Residuals subtract the leave-one-out task mean. Lag tests with no residual variation are omitted. Under the respective exchangeability null, each test compares the observed statistic with the same statistic on permuted records. [draws.json](draws.json) stores the number at least as extreme, including ties. Divide that count plus one by 10,000. `holm` adjusts separately within each family and `global_holm` across all defined tests. Per-submission fields give p-values. Summary fields count nominal p-values below 0.05 and adjusted p-values at most 0.05. Subset tables retain the full-sample adjustment. A rejection cannot identify the source of dependence. A non-rejection cannot certify independence.

The ForgeCode comparison checks all 890 outcomes against the [two repository fixtures](../../examples/terminal_bench/). Its exact conditional tests shuffle arm labels independently within tasks, holding each task's combined successes fixed. Integer convolution yields the probability of at least the observed number of differing task scores or the observed sum of absolute count differences. Neither test accounts for retrospective selection of the example.

[recount.py](recount.py) separately parses the pinned CSV, reconstructs task and round counts, and recomputes every two-arm verdict and stop in both directions and both A/A splits using integer products. It derives the ForgeCode masses by choosing five of ten labels. It does not import ARCI or the first implementation.

[verify_timing.py](verify_timing.py) independently rebuilds the 72 panels from that CSV. It regenerates all 9,999 permutations per submission using the same seed and task order. It computes dispersion through squared pairwise differences and directly sums products of neighboring residuals in chronological order. Only after the recount does it open the saved results. It checks 282 defined tests, six undefined lag statistics, tie-inclusive tail counts, p-values and both sets of Holm corrections. The full pass is a separate offline command. Routine tests exercise a small schedule with missing grades and validate the saved adjustments. This check replicates the computation on the same draws. It supplies no fresh statistical evidence.

## Offline protocol rehearsal

[The integrity record](INTEGRITY.md) and [server design](SERVER_STUDY.md) cover a proposed experiment, separate from the paper. Run `python -B -m research.audit.rehearsal` for a deterministic synthetic example with no enrollment or model access. See [the checklist](TODO.md) for release gates.

## Working paper and release status

Read the [decision record](LTM.md), [release checklist](TODO.md), [claim checks](CHALLENGE.md) and [paired development results](../../bench/audit_exact/PAIRED.md). For the proposed designs, run `python -B -m research.audit.design`. Neither the [draft confirmation](CONFIRMATION.md) nor the [server study](SERVER_STUDY.md) is registered or authorized.

[The PDF](paper.pdf) is typeset from [the Markdown paper](PAPER.md). To regenerate the six pages use `python research/audit/render_paper.py.txt` in a separate publishing environment with ReportLab 4.4.9. The figures read the verified result data. This optional authoring script does not ship in the CLI or change project dependencies. To stage the site and exercise all links and controls, follow the [static build instructions](../../compare/public-site/README.md).
