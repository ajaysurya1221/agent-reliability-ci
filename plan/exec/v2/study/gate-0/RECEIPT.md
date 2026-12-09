# Gate-0 push receipt

Written by the orchestrator at the times shown. It is not in HASHES.sha256, because it
records the push of the commit that holds that file.

- Frozen commit: `42ed92f8088c4c422e44902cf249167dc5000ad9` on `refs/heads/study/gate-0`.
- `git ls-remote origin study/gate-0` returned that hash at 2026-12-09T13:27:44Z, after the
  push and before the replay started.
- The replay and the recount finished by 2026-12-09T13:31Z. Their four output files are
  equal byte for byte. SHA-256: `counts.jsonl`
  `e548d5b41764c3eddd3fe693ec25ec5620e7f829e1b63498cff2566cca575ff5`, `runs.jsonl`
  `b8bff329e6ab928ec854859735cf87a07b030e7a46a13849ac3d9f7c59456d36`, `shuffles.jsonl`
  `b9fd880b97c542abecb6d109f9257e11c197af59554a2ee42282bf9a26cfaf21`, `reports.jsonl`
  `38dd6fd5471874798d1c6a59114d51df555a142834b2dc34bc6c0fc850a0e8f2`.
- The outputs were committed at `514060d`.
