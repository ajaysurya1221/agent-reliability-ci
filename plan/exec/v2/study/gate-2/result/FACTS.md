# The facts file of `result_page.py`

A JSON object, filled by hand after the collection, with exactly these 19 keys. A missing key, an unknown key, a key written twice or a wrong type makes the program refuse (exit 2). Free texts are one line each of plain words: no e-mail address, no personal name, no link, none of the characters `<`, `>`, `[`, `]`, `|`, `*`, `~`, backtick or backslash, no underscore outside a word, and no start with `#`, `-`, `+`, `=`, `:` or a number and a dot.

- `count_date`: the day the count ran, written like `11 December 2026`. It must be a day of the calendar, not before the day of `collection_end_utc`.
- `count_commit`: the full 40-digit id of the commit the count ran on: the head of `study/gate-2` after the last round's push.
- `collection_start_utc`, `collection_end_utc`: `t0_utc` of `state.json` and the end of the last run, like `2026-12-10T14:20:00Z`.
- `rounds_done`: how many labels the `done` list of the last pushed `state.json` holds (0 to 48).
- `rounds_not_done`: one entry per round that is not in `done`, in round order: `{"round": "round-NN", "state": "missed" | "cut short" | "not run", "reason": text}`. It must name exactly the rounds that `rounds.jsonl` marks `not done`; together with `rounds_done` it must give 48.
- `spend_usd`: `{"anthropic": x, "openai": y}`, the collection's cost as the runner summed it at list prices (pilots left out), with at most two decimals. It may not be below the cost of the complete rounds in `runs.jsonl`.
- `byte_identical`: `true` only if `cmp` found all nine pairs of output files equal. If `false`, the program prints only a short page that reports the disagreement and names no result; `--out` and `--tables` are then not opened.
- `differing_files`, `difference_cause`: with `byte_identical` false, the names that differ (among `rounds`, `runs`, `campaigns`, `counts`, `forecast`, `reference`, `drift`, `shuffles`, `summary`) and the cause in one line, or that it is not yet known; otherwise `[]` and `""`.
- `frozen_files_verified`: `true` if `sha256sum -c` passed for both hash lists on the checkout of the count. If `false`, the page says so at its top and `deviations` must say what differed.
- `programs_as_frozen`: `true` if `--out` was written by the two programs as frozen. If `false` (a fault was corrected in both after the freeze), `--out` is the corrected programs' folder, `--out-frozen DIR` must name the nine files the frozen programs wrote, `paths` needs `outputs_frozen`, and `deviations` must say what the fault was. The page then shows both results. Without such files the program refuses.
- `python_version`: the Python the count ran on, like `3.13.18`. Any other version than the registered 3.13.18 puts a notice at the top of the page.
- `paths`: `{"outputs_a", "outputs_b", "page_files"}`, folders relative to `plan/exec/v2/study/` on the branch: the two output folders, and the folder that holds `result_page.py`, `facts.json` and `tables.md`. With `programs_as_frozen` false also `outputs_frozen`, and never otherwise.
- `page_program_commit`, `page_program_before_count`: the full id of the commit that first holds `result_page.py` as it was run, and `true` only if that commit was pushed before the count ran. If `false`, the page says so at its top and `deviations` must say why.
- `deviations`: a list of one-line texts: every deviation from the two registration pages and every incident (a stopped or restarted provider, a stopped runner, a replaced machine, failed pushes, lost raw logs). `[]` prints "None recorded."
- `extra_limits`: a list of one-line texts: limits of this collection that the registration could not foresee. `[]` prints "None recorded."
- `made_up_records`: `false` for the count of the study. `true` puts a banner on the page that says it was written from made-up records.
