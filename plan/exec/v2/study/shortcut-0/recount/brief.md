Independent recount of a registered count. Read-only on the repo; write only inside
/private/var/tmp/arci-s0-recount/ (create it). Python 3 stdlib only. No network. Do NOT read
`plan/exec/v2/study/shortcut-0/shortcut.py`, its tests, or anything under `shortcut-0/out/`, until
your own numbers are written to /private/var/tmp/arci-s0-recount/mine.json. Never open ~/.claude,
~/.codex, ~/.realornoise, ~/arci-data. Read each input once, then write code.

Repo: <repo>. Rules: `plan/exec/v2/study/PREREGISTRATION-shortcut-0.md`
(sections "The two rules", "What is reported", "Expectations"). Input: the paired outcomes in
`plan/exec/v2/study/live-2/evidence/depcount/depcount.json` (key `campaigns`, each with `label`,
`status`, and `pairs`: objects with round, task, old, new, d; d is null when either side errored).
Verdicts: Live-2 campaigns `plan/exec/v2/study/live-2/evidence/campaigns/<L>/campaign/verdict.txt`;
Live-1 `plan/exec/v2/study/live-1/evidence/campaigns/<L>/campaign/verdict.txt` and
`plan/exec/v2/study/live-1/evidence/claude/campaign/verdict.txt`; Size-0 verdicts from Same-0's published
table in `plan/exec/v2/study/RESULT-size-0.md` or `RESULT-same-0.md` (state which you used).
Conditions: identical configuration = G-CONTROL, Q9-FLOOR, Q4-NULL-01..12, all size0-*; built-in change =
G-PLANTED; other changes = G-SUBTLE, G-MIXED, Claude, G-MIXED-CRIT.

Compute, for w = 1 and w = 3 (consecutive non-overlapping windows from round 1; drop a short tail;
gap = sum of d over pairs with d not null / their count; drop if gap <= -1/10, rise if >= 1/10, else
within; observed drop if gap < 0; exact fractions):
1. First window per campaign (reading), and counts by condition, plus the Q4-NULL counts separately.
2. All-window counts (eligible, drop, rise, within, observed drop) by condition and by study
   (Live-1, Live-2, Size-0), and Q4-NULL pooled.
3. Counts by (condition, ARCI verdict).
4. Q4-NULL pooled share (drop + rise) / eligible for w = 1 and 3 against 35-65% and 15-40%.

Write mine.json and mine.md. THEN open `plan/exec/v2/study/shortcut-0/out/shortcut-all.json` and
compare every count above; list every difference (or "none").
Final message under 200 words: the comparison result and any difference with its cause.
