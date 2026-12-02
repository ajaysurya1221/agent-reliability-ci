# Forward 1 independent recount

All 5,974 requested values matched at the registered sizes.

| Part | What was compared | Values compared | Differences |
|---|---|---:|---:|
| Planning | Size, two cutoffs and marked flag for nine rival plans. Cap and marked flag for three ARCI plans. | 42 | 0 |
| Audit | PASS and BLOCK counts on ten boundary truths for each of twelve methods, plus twelve qualification flags. | 252 | 0 |
| Evaluation | Three verdict counts and the sum of stopping rounds for each method, plus ARCI’s near-threshold look count, for each of nine head-to-heads on 70 truths. | 5,670 | 0 |
| Outcomes | Nine head-to-head labels and one overall label. | 10 | 0 |

Cutoffs matched to nine decimal places. All integer counts, sizes, caps, flags and outcome labels matched exactly. The comparison found no differences requiring explanation. The supplied clarifications resolved how to select and apply each ARCI cap, pair methods by guess and count the twelve methods in the audit. No ambiguity remained for the reported fields. [Field comparison](comparison.md)

The recount used the two Forward specs, the Forward 0 clarifications, the Stakes 1 factors, the supplied Forward 1 clarifications and the earlier independent Forward 0 recount code. Two full runs with Python 3.14.6 and NumPy 2.5.1 produced byte-identical JSON before the comparison script opened the reference. The first run took 34.73 seconds wall time, the repeat took 34.86 seconds, and the repeat’s peak resident memory was 590,905,344 bytes. The SHA-256 of the saved recount was `f77971403ca98ba28c8fbdc28b87be6ddf35225c9cbb06605bf6b239dcc20cc9`. [Recount data](recount.json)
