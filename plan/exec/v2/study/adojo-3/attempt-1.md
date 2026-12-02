# AgentDojo-3, attempt 1: no agent ran (the orchestrator's set-up error)

The first start, at 15:30:48 UTC on 2 Dec 2026, ended both campaigns in ERROR within 93 seconds. All 72
task runs (discovery and round 1 of each campaign) were graded error by the harness after about one second
each, with the same message: `RuntimeError: AgentDojo module loaded from outside the selected revision`.
No model request was made (0 calls in 72 receipts; the fresh servers' logs count 0 chat requests).

**Cause.** The study root's `rev` folder was a symbolic link to AgentDojo-2's revision checkouts. The
harness refuses to run when the AgentDojo code it loaded resolves to a path outside the study root's own
`rev` folder. That guard did its job; the registration's sentence "the revisions are the worktrees
AgentDojo-2 used" described a set-up the harness does not allow.

**Fix, before the second start.** Real checkouts of the same three commits now sit under the study root
(`setup_revs.sh` confirms the commits and the break patch). Nothing else changed: the two harness copies,
the driver, the caps, the start rule, the readings.

**Record.** The first attempt's folders are kept beside the study root as `attempt-1-symlinked-revisions/`
and its run log is [attempt-1-run.out](attempt-1-run.out). No outcome of any agent run was seen before the
second start.
