# Gate-1 push receipt

Written by the orchestrator at the times shown. It is not in HASHES.sha256, because it
records the push of the commit that holds that file.

- Frozen commit: `83673eaf08a56d989b799cd240e4b7826e77f43a` on `refs/heads/study/gate-1`.
- `git ls-remote origin study/gate-1` returned that hash at 2026-12-09T18:25:24Z, after the
  push and before the count started.
- Before the count, `sha256sum -c HASHES.sha256` passed and both data folders were checked
  against their manifests.
- The count started at 18:25:30Z and ended at 18:26:56Z. The recount ended at 18:27:58Z.
  Their two output files are equal byte for byte. SHA-256: `counts.jsonl`
  `7d7ccba7a3ae7e0c795622a341a1c0a644c855d9c7da904329a5dc1968740598`, `runs.jsonl`
  `b767aaff21b856cecdd8033c310eb06b52bbb79019509691a3ae17cc451ae874`.
- The count ran once. Neither program failed.

## Changes after the freeze

- `check_gate0.py` was written after the count. It does the registered comparison of the
  part K rows with Gate-0's published counts and reads output files only. Result: 1,996
  rows, no difference, no Gate-0 row without a match.
- `tables.py` had a display error, found when the tables were first read. In the part T
  section of `tables.md`, the gate table under each setup's heading pooled every setup with
  the same number of tasks. One line was changed so that each table shows its own setup.
  `summary.json`, the criteria, the headline numbers and the reading did not depend on that
  line and are unchanged. `tables.md` as the frozen program wrote it is kept as
  `a/tables-as-frozen.md`.
