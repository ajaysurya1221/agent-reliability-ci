# Independent CLINC150 replication

Registered 2026-12-15 following a failed Banking77 infrastructure check.
Those two transport failures occurred after 25 seconds. The Banking77
ledger is closed. Leave its incomplete data out of the comparisons.
This is a separate public workload. The original [locked rules and
archived protocol](SPARSE_PROTOCOL.md) stay unchanged.

Use the two SHA-256 verified CLINC150 files from [the dataset loader](jev_calibration/data.py).
Use only in-scope test items. Rank by the SHA-256 of `sparse-clinc/1|ITEM_ID`.
Use the first 200 for evaluation, with the first 100 nested. The next
four constituted a disjoint connectivity pilot. The local protocol
fingerprint is `5a9d2cc91685c44a6a5729bf413320cc7a18a6afadec1f726841e68fb6072c2f`.
Both arms use identical gpt-4.1-mini-2025-04-14 predictions with the
150 numbered classes, temperature 0.3, at most six output tokens.
Only a correct single number with a normal stop passes. Each item uses
a separate call. No retries, no replacement tasks.

Collect 20 rounds, 200 items per arm in sequence, 26 workers, maximum
30 requests/second. Allow 80 seconds per request and retain missing labels
as infrastructure errors for both gates. Halt scheduling at 12 transport
or server errors, a client-side or protocol failure, or the USD 16 cap
including the pilot and reservations for ambiguous charges. Use the
largest prefix of fully attempted rounds in order. Require ten rounds
for exploratory comparison, report all interruptions and missing counts.

For each panel, score both margins on the same chronology. Compare
unchanged configurations plus planted m and 2m losses by flipping the
first n times the loss among candidate passes ranked by SHA-256 of
`sparse-clinc/1|ROUND|ITEM_ID` each round. Compare sparse/1, bellman/1,
and agentstats 0.14.0 curated no_regression at ten runs per arm.
Charge one discovery plus two launches through the ARCI stopping round.
Treat all results as descriptive on this one panel. No tuning, retries,
selection among providers, or pooling with the archive.
