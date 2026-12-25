# 0043: read a saved plugin eval whose run crashed

Record of 2026-12-25. It changes no verdict, no rule, no stored record and no exit status of a
file that ARCI reads today. This record sets no version and authorizes no release.

## The problem

Record 0022 says that a crashed run of `claude plugin eval` is a row with outcome `error`, not a
refusal. The reader did the opposite for the crashes it had never seen. When a run stops before
Claude answers, Claude Code writes the error text, an empty list of grader results and an empty
trace path. The reader wanted a result for every grader and a trace path for every run, so it
refused the whole file with `missing grader result`.

Two public files show it, from Claude Code 2.1.277 and 2.1.337. They are in
`tests/unit/integrations/real/plugin_eval_crashed/`. One crashed run was enough to make the
results of every other case unreadable.

## The decision

1. `claude_plugin_eval.read()` gets a switch, `crashed_runs`, which is off by default. With it on,
   a run counts as crashed when `error` is a text or `aborted` is an object. Such a run is an
   `error` row. Its grader results are not read, and its start time and trace path are not
   compared with those of other runs, because nothing ran.
2. `arci convert` turns the switch on. A saved file describes what happened, and a crash happened.
3. `arci check-change` leaves it off. A fresh comparison needs complete launches, and an empty
   trace path takes away one of the signs that a launch was reused. It still refuses the file.
4. A run without an error text is read as before. A missing grader result or an empty trace path
   there is still a refusal.
5. A trace path that starts with `/` counts as absolute on every system. Since Python 3.13,
   `os.path.isabs` says no on Windows, so a file written on macOS could not be read there.

A partial export and cases with different numbers of runs are still refused by `convert`.

## Checks

- Both public files convert to one `error` row.
- Both are refused without the switch, which is how `check-change` reads them.
- With the switch on, a run that finished is held to the same rules as before.
- Every saved export in the test folder converts to the same bytes as in 3.12.0.
