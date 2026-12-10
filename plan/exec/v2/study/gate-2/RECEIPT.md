# Gate-2: receipts

## Part 1 (collection)

- Commit `6c1aa1b12ec9e5dad7c36dcac841ca0a4790aa6d` holds
  [PREREGISTRATION-gate-2.md](../PREREGISTRATION-gate-2.md), the runner, its settings and the
  four pilot rounds.
- It was pushed to the branch `study/gate-2`. At 2026-12-10T14:11:59Z `git ls-remote origin
  refs/heads/study/gate-2` answered with that commit.
- No study round had run at that time. The runner is started after the commit that adds this
  file is pushed. Its start time is `t0_utc` in `data/state.json`.
- To check the frozen files, from `plan/exec/v2/study` at that commit:
  `sha256sum -c gate-2/HASHES.sha256`.
- The runner is started as
  `nice -n -5 <study environment>/bin/python gate-2/runner.py collect`, with the keys file
  named by `GATE2_KEYS_FILE`. The priority keeps other work on the machine from slowing the
  runs.

## Part 2 (analysis)

Added when part 2 is pushed, before any outcome of a study round is opened.
