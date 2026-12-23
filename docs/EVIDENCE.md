# Verify the evidence behind ARCI

## Reproduce the OpenHands comparison

Two public SWE-bench Verified runs went from 371 to 408 issues resolved out of 500.
How much of that change appeared on issues with submissions in both runs?

1. Save the [April report](https://results.eval.all-hands.dev/swebench/litellm_proxy-anthropic-claude-opus-4-7/24583721908/output.report.json)
   as `april.json` and the [June report](https://results.eval.all-hands.dev/swebench/litellm_proxy-anthropic-claude-opus-4-7/26818006424/output.report.json)
   as `june.json`. Their original filenames are identical.
2. Save [recount.py](../compare/fixture/recount.py) in the same folder. Review it, then
   run the following command there with Python 3.11 or newer. No packages or network
   access are needed after download.

```sh
python recount.py april.json june.json --out rebuilt.csv
```

The script checks the original bytes and the partition of IDs in each report.
It refuses to overwrite a file. Compare the output with [the 500 issue IDs](../compare/fixture/coverage.csv).
The script verifies the CSV digest before writing it.

| Issues | Count | What changed in June |
|---|---:|---|
| Submitted in both | 452 | 353 resolved both times, 63 unresolved both times, 18 gained and 18 lost |
| No April submission | 48 | 37 resolved in June, 11 unresolved in June |

The net change on shared submissions was zero. The reports exclude empty patches
from completions. We count them as submitted and unresolved. Restricting the comparison
to the 450 shared completions still gives 18 gains and 18 losses.

For an optional cross-check, download the [April archive](https://results.eval.all-hands.dev/swebench/litellm_proxy-anthropic-claude-opus-4-7/24583721908/results.tar.gz)
and run `python recount.py april.json june.json --archive results.tar.gz`. It checks
the archive and member hashes without extracting files. The 144 error records cover
the same 48 missing IDs. Repeated records cannot tell us how many attempts occurred.

The [study and citation](https://arcievals.com/case-studies/evaluation-coverage/#cite)
describe two historical runs. Dates and agent versions differed. The effect of a version
change and the outcomes of missing submissions remain unknown.

## Choose the evidence for your question

| Question | Where to inspect it | Limit |
|---|---|---|
| What changed in saved results? | [Inspect AI example](recipes/inspect.md) and [audit diagnostics](recipes/audit.md) | A retrospective comparison cannot give a prospective error guarantee. |
| How does a release decision work? | [Fresh paired checks](recipes/check-change.md), [decision rule](STATISTICS_CHANGE.md) and [trust model](TRUST_MODEL.md) | Set the suite, grading, margin and rule before collecting outcomes. An average can hide individual losses. |
| Can I limit launches across runs? | [Experimental ledger](recipes/launch-ledger.md) and [study results](../bench/LEDGER_RESULTS.md) | One trusted persistent runner and serialized campaigns are required. The default command and hosted Action do not share this ledger. |
| What was studied independently of the example? | [Audit paper](../research/audit/PAPER.md) and [registered studies](STUDIES.md) | Observations and simulations have different scopes. Check the registered criteria and negative outcomes alongside any gain. |
| How can I check the software? | [Linux CI](https://github.com/ajaysurya1221/agent-reliability-ci/actions/workflows/ci.yml), [recount tests](../tests/unit/examples/test_coverage_recount.py), [site checks](../compare/public-site/README.md), [changes](../CHANGELOG.md) and [security policy](../SECURITY.md) | Check the exact revision you intend to use. Passing software tests alone cannot establish that an evaluation satisfies the statistical assumptions. |
