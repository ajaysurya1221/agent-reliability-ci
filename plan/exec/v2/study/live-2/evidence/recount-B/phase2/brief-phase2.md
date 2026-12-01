# Live-2 recount B, phase 2: compare your blind grades with the stored evidence and replay every verdict

Work only in `/private/var/tmp/arci-live2-recountB/`. Your phase-1 grades are `grades-B.jsonl`
(SHA-256 `71cd6676b36ce7ecd0a4420441dbe4dc4c861d8e93e4d465dd8e047a3e95de4d`, recorded before you saw anything below; verify the file still has
that digest and do not change it). New inputs: `phase2/<CAMPAIGN>/` (15 campaigns), the
check-change campaign directories: `plan.json`, `rule.yaml`, `rule.sha256`, `discovery/`,
`round-NNN/` with `baseline.snapshot.jsonl`, `candidate.snapshot.jsonl`, sealed `decision.json`,
and `verdict.txt` (release-candidate campaigns also have `manifest.json`, `provenance.json`).
Read `input/PREREGISTRATION-live-2.md` for which rule each campaign used (G-PLANTED and
Q4-NULL-01..12: released 3.0.0; Q9-FLOOR and G-MIXED-CRIT: the 3.5.0 release candidate) and the
recount rules. No network; do not contact any server; do not read outside this folder (the
package environments' interpreter link into a home folder may be followed to run Python, nothing
else). Never open ~/.claude, ~/.codex, ~/.realornoise, ~/arci-data. Read each file type once,
then write code (a previous worker looped re-reading files).

Packages, offline copies of the environments the campaigns used:
- released 3.0.0: `env/arci-3.0.0/bin/arci`
- release candidate: `env/arci-rc/bin/arci`
First verify each copy: every file listed in `lib/python3.14/site-packages/*.dist-info/RECORD`
with a hash matches (report counts; any mismatch stops phase 2).

1. For every evaluated round and side (and discovery), compare your grade with the snapshot
   outcome by task id. Report every difference, duplicate, missing or extra key (or "none").
2. For each campaign, for k = 1 .. last evaluated round, run the campaign's package:
   `arci verdict phase2/C/rule.yaml --baseline round-001/baseline.snapshot.jsonl ... round-k/...
   --candidate ... --json OUT` (files in numeric round order), with `--previous` the decision you
   produced for k-1 from round two on. Write outputs under `phase2-replay/C/`. Compare verdict,
   exit status, stopping round, per-round counts and (for the release candidate) every
   component's wealth and crossed flag with the stored `round-k/decision.json`, field by field
   where they are the same kind of record, and with the `VERDICT:` line of `verdict.txt`. If
   `arci verdict` refuses a rule format, say exactly what it printed and use the package's own
   documented replay command instead (`arci change-report --help`), stating which.
3. Mutations, each on a fresh copy of the G-PLANTED directory (and a freshly computed digest of
   the copy, so a digest is never the reason): (a) change one task's outcome in one snapshot,
   (b) change the rule's margin in `rule.yaml`, (c) change the verdict in the last
   `decision.json`. Show how each is caught (seal check, rule digest, replay mismatch) with the
   command and its output line. Repeat (a) on Q9-FLOOR with the release candidate.

Write `recount-B.md` (results, commands, every mismatch or "none", the package RECORD checks) and
keep your code in `phase2.py`. Final message under 300 words: grades vs snapshots
(matches/mismatches), replay results per campaign (rounds replayed, matches), the mutations and
how each was caught.
