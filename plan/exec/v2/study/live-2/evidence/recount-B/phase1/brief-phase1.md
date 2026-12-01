# Live-2 recount B, phase 1: grade every receipt from the raw answers, blind

Work only in `/private/var/tmp/arci-live2-recountB/`. Read ONLY files under its `input/` folder:
`PREREGISTRATION-note-0.md` (the "Grade" rule, lines 60-67, and the error/failure rules),
`PREREGISTRATION-live-1.md` and `PREREGISTRATION-live-2.md` (context: the grader is unchanged),
`tasks.json` (each task's key), and the receipt extracts in `input/<CAMPAIGN>/` (15 campaigns).
Do not read anything else on this machine (no repository, no other folder, no `~/.claude`,
`~/.codex`, `~/.realornoise`, `~/arci-data`). No network; do not contact any server. Python 3
stdlib only; write your own code from the registration (do not look for existing graders).
Read each input file type once; write code early (a previous worker looped re-reading files).

The registered grade rule, stated precisely (a previous recount mis-stated it; this wording is
the one the registered grader implements): take the final assistant text, trim surrounding
whitespace; it must be ONE line; split it ONCE at the first run of whitespace into an order id
and the rest (the phone field); strip ONE trailing period from the end of the line; the order id
must equal the key's order id exactly; the phone field, after removing spaces, parentheses and
hyphens, must equal the key's phone with the same characters removed. Anything else fails.

Each receipt holds `exchanges`, each with `response_b64` (the exact HTTP response bytes from the
model server, base64) and a `fault` field (a transport-level fault recorded by the harness, or
null). For each receipt:

1. Decide the final assistant text: the content of the first assistant message (decoded from the
   response bytes, Ollama `/api/chat` JSON) that has no tool calls. Apply the registration's error
   rules (transport fault, deadline, non-200, body not JSON, missing `done: true`, model not the
   requested tag, malformed message, failed delivery check as recorded) and failure rules (request
   or tool budget exhausted, empty or wrong text) from the bytes and the recorded faults.
2. Grade it: outcome pass, fail or error.

Write `grades-B.jsonl`: one line per receipt, sorted by file name:
`{"receipt": NAME, "campaign": ..., "round": ..., "side": ..., "task_id": ..., "outcome": ...}`
(round, side and task id from the receipt's own fields; round 0 is discovery). Write your code to
`grade_b.py` and a table of pass/fail/error counts per campaign, round and side to `phase1.md`.

Final message (under 250 words): number of receipts graded per campaign; any receipt you could
not grade and why; the SHA-256 of `grades-B.jsonl`. Do not paste the full table.
