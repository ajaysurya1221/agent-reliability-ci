# Registration, study Note-0: does ARCI tell a real harness loss from no change?

Registered by the orchestrator on 30 November 2026 (IST), before any study or warm-up task of
this study was run. Decision D-43 (`plan/exec/v2/DECISIONS.md`). The study is inspired by Anthropic's
postmortem of 23 April 2026, in which a harness change cleared earlier context and the loss was
found by users first. It does not reproduce that case and nothing here says ARCI would have
caught it.

## Question

A small tool-using agent answers chained lookup tasks. The harness keeps only the last two
complete tool exchanges in the request, plus a working note that lists earlier tool calls and
their results. One harness change removes the note. On the same 16 tasks, with fresh runs:

1. Does released ARCI (`check-change` 2.5.0) give **BLOCK** for "note kept" against "note
   dropped"?
2. Does it give **PASS**, and not BLOCK, for "note kept" against an identical "note kept"?

This tests whether ARCI separates a known real loss from no change on one machine. The change
removes information the task needs, by design, so a large loss is expected. The study says
nothing about how often such changes happen, about hosted or larger models, or about real
products.

## What is fixed now

- **Harness** (`plan/exec/v2/study/note-0/`, this commit). SHA-256 of each file:
  - `world.py` `e3f041e24b35b58294a248721453996ef412d804352e24a2c32d553259c4c98f`
  - `tasks.py` `6c43715bded2e2c9bd4a62bf7869669cfd4de7d170c023a577bd9486aabf307c`
  - `tasks.json` `0a29efab23f9206645f52a886ba8c57f3ae82f6e4c431478c9979743b4aecad5`
  - `grade.py` `3568961e2a94fa46d14f8cf2481f54f488f9a5fac4b75594ac9713ad0b293ace`
  - `note0_agent.py` `bdc255dd613210f45ca5eea7e7a9f58cab95aaf31c7aa16779856ac928ab2f62`
  - `recount.py` `dc0333e4574c715d77b9ebdf4402d3c1869d669e9875148a21e34758e8f37678`
  - `run-campaign.sh` `b91ce54ff0a91918c6eb907dd90724c4fa5bade6a5c6e5e5f48055e6b1497a31`
  - `run_study.py` `7a4746e133429f17cc08806b4322bc6e989beaf4c96d38daf6d26f305a095c8e`
  - `env_record.py` `52ff7d38c2caba382a540c0713073ad73e9351104ddd1d73e9133e48430aa293`
  - `expected.json` `c9f375f33de03d150da4adf091138d1bbc7703d2076f0ccaea02d6116c632717`
  - `privacy_scan.py` `5779cfde30b86a50cdfad22f8530b2f6a1e2b2127b62cc4347dd8aedc21cccf4`
  - `blind_extract.py` `4c03a4e9222fee5d597cc9b91a36d1711a1a404f86f77817ea0cf5f959fdcb02`
  - `README.md` `0f8fb4aedcf1808e671148c05f7efe7be434e21698c5e2c29523f79c3b9be513`
- **Preflight**: `env_record.py` compares the interpreter version (3.14.7), the server version,
  both model digests and every harness file above (from `expected.json`) with the registered values before each warm-up and
  each campaign; any difference stops the launch. `run_study.py` runs the schedule below: phase
  `warmup` (warm-ups, then `cap.txt`), then phase `campaigns` under one cumulative 13-hour
  clock that cancels a running campaign with SIGINT and starts no later one.
- **Where it runs**: a copy of the harness under the neutral root `/private/var/tmp/arci-note0`
  (no home folder in any path), interpreter `/opt/homebrew/bin/python3.14` (stdlib only), the
  hashes above checked on the copy before the warm-up with `shasum -a 256 -c` against the list
  in this registration (not against `expected.json`), the output kept in the study log. The
  files under `note-0/tests/` are the harness's own tests and do not run in the study.
- **Arms.** `keep`: the note is sent as a second system message while it is non-empty. `drop`:
  the same requests without that message. Everything else is identical: tools, task text,
  window of two exchanges, limits (10 chat requests, 12 tool calls, 180 seconds per task),
  temperature 0.7, `think` off, no seed, no context override. Every request is checked for
  note delivery (`keep`) or absence (`drop`); a failed check is an error row.
- **Tasks.** `tasks.json`: 16 study tasks (world seeds 1001 to 1016) and 8 warm-up tasks
  (2001 to 2008). Each task needs five tool calls. On the canonical path of five calls the
  order id needed in the answer is absent from the final request in arm `drop`. A model can
  still carry it forward in its own messages or look it up again; for every final request the
  receipt records whether the key order id appears and where, and no trial is excluded for it.
- **Grade** (`grade.py`): the trimmed final text must be one line of exactly two fields, an
  order id and a phone number (an optional trailing period allowed; spaces, parentheses and
  hyphens inside the phone field ignored), both equal to the key. Anything else fails: prose,
  a second pair, a decoy. Errors, not failures: a transport failure, a request in flight at the
  180-second task deadline, a non-200 answer, a body that is not JSON, a missing `done: true`, a
  `model` field other than the requested tag, a malformed message, a failed delivery check.
  Failures: an exhausted request or tool budget, an empty or wrong final text. Each task
  records its terminal reason.
- **Delivery check**: before each request the harness rebuilds the expected request
  independently from the fixed messages, earlier response bytes and seeded tool outputs, and
  requires the exact fixed messages, the last two whole exchanges and, in `keep`, exactly the
  evicted calls and results in the note. This checks what the API request carried, not what the
  model attended to.
- **Models**, Ollama 0.32.14, one request at a time, the Board-0 builds:
  - M1 `qwen3.5:4b-mlx-ctx32k`, digest
    `c01efed5a36459ab6ffffa0b158636a014d8b30b4d5493167cba9916ed558430`;
  - M2 `gemma4:12b-mlx-ctx32k`, digest
    `a5c533115db870b8db2e39657686a8742a5e7182bd00403b851dd1af28e4efbc`.
  The digests are checked before each model's warm-up and before each campaign.
- **Decision tool.** Released ARCI 2.5.0 from PyPI, run by `run-campaign.sh` through
  `uvx --offline` (`arci check-change --format jsonl`), with its defaults: margin 1/10, alpha
  1/20, looks after every complete round, registered arm order. Each launch runs all 16 tasks
  once and writes one JSONL row per task.

## Order of work

0. **Environment record** (`env_record.py`) before the warm-up and before each campaign: Ollama
   version, both model digests, interpreter version, harness file hashes, UTC time. The study
   runs from a neutral root outside any home folder, with bytecode writing off.
1. **Warm-up**, per model, before any campaign: `note0_agent.py --arm keep --tasks warmup` once,
   no retries, no substitutions. Valid when it leaves eight unique receipts with no error row.
   A valid warm-up admits the model at 5 or more passes of 8 (chosen after the second smoke
   run below and before any warm-up: the admission only has to show that the `keep` arm works
   at all; a loss of more than 10 points stays detectable from a lower baseline). An invalid warm-up ("not run
   validly") is recorded apart from a capability miss ("not admitted"). A model that is not
   admitted has no campaigns. If neither model is admitted, the study stops.
2. **Cap.** From the warm-up, t = seconds per task for each admitted model (total seconds / 8),
   multiplied by 1.5 for safety (the drop arm may repeat lookups). The projected time of all
   campaigns is `sum over admitted models of 2 campaigns x (1 + 2K) launches x 16 x 1.5t`
   seconds. K is the largest whole number from 5 to 25 whose projection is at most 46,800
   seconds (13 hours); 5 is the smallest cap released check-change accepts for 16 tasks (all
   ties first cross PASS at 79 pairs). If no K qualifies, nothing is launched and the study is
   reported as "not run: too slow". The warm-up timings, the arithmetic and K are written to
   `note-0/cap.txt` and pushed before any campaign's discovery launch; the push is evidenced by
   the remote branch head (`git ls-remote`) recorded in `note-0/push-receipts.txt`, as is the
   push of this registration. If 13 hours of actual
   campaign time pass, the running campaign is cancelled, its evidence kept, and every
   unfinished campaign is reported without a verdict.
3. **Campaigns**, in this order, each with `--max-rounds K`: M1 CONTROL, M1 NOTE, M2 NOTE,
   M2 CONTROL (only admitted models; the order is reversed for M2 so that NOTE is not always
   the later campaign). CONTROL is keep against keep; NOTE is keep against drop. Within a
   campaign the released check-change arm order applies. Each campaign's exit status is
   captured, and the schedule continues after any of 0, 1, 2 or 3. No campaign is repeated,
   extended or replaced. Start and end times, restarts and any other work on the machine are
   logged.

## Readings, fixed now

- **NOTE**: a valid BLOCK meets the detection criterion: under its assumptions it supports a
  mean loss in pass probability of more than 10 percentage points on these 16 tasks for this
  model. It shows that the intervention hurt, not the size of the effect. PASS or INCONCLUSIVE
  misses the criterion and is published as a **miss**.
- **CONTROL**: a valid PASS meets the control criterion (it supports a loss strictly below 10
  points). A valid BLOCK is a **false alarm** and is published as one. INCONCLUSIVE is
  unresolved.
- **Valid** means: the campaign finished with a verdict, no row failed the delivery check, and
  the recounts below match. ERROR, a failed delivery check, a model not admitted, and
  cancellation cannot qualify.
- **Showcase success**: both models admitted, both NOTE campaigns give valid BLOCK, both
  CONTROL campaigns give valid PASS. D-43 fail rule 1 bars any claim that ARCI catches such
  changes unless both NOTE campaigns give valid BLOCK.
- The error bound is ARCI's: at most 2.5% for a wrong verdict in each direction, per campaign,
  given fresh independent pairs, task laws that stay the same across rounds and no order
  effect. Error rows count as errored pairs, and more than `ceil(16K/100)` is ERROR.

## What is published

`RESULT-note-0.md`: per campaign the verdict, stopping round, launches, wall time, absolute
pass counts per arm per round, the first-round candidate-minus-baseline gap, the number of
distinct errored pairs against `ceil(16K/100)`, the drop-arm final requests that still held the
key order id; the warm-up scores and t; the cap K; any deviation from this registration, each
named. Campaign directories (plan, rule, snapshots, decisions, transcript) are committed.
Receipts (exact request and response bytes) are committed when they total under 50 MB;
otherwise they go into an evidence zip whose SHA-256 is published. Before publication every
file, and every decoded receipt body, is scanned for home paths and e-mail addresses
(`privacy_scan.py`); sealed originals are not edited. The evidence and its digest are published
whatever the outcome, a miss or a disagreement included.

## Recounts, both before the result page

- **A**: `recount.py` reads each campaign directory, requires exactly one receipt per snapshot
  row of every evaluated round and side (extras and missing receipts are mismatches), verifies
  request hashes, regrades from stored response bytes with a separately written grader, and
  compares by task id with the snapshots. Discovery receipts are checked but not scored.
- **B**: a separate agent that has read only this registration first receives a grade-blind
  extract (`blind_extract.py`: exchanges, seeds, task ids and labels; no stored grade, terminal
  reason, final-text summary, key inventory, manifest, snapshot, decision or transcript) and
  `tasks.json`, and commits its own grades; only then does it receive the rest of the evidence; then runs released `arci
  verdict` by hand on every complete prefix of each campaign in numeric round order, with
  `--previous` from round two, and checks rule, seals, counts, stopping round and exit status
  against the stored decisions. Three altered copies (one grade, one rule, one verdict), each
  with a freshly computed archive digest, must be rejected.

## Disclosed before registration

A smoke run of the first harness version on three tasks outside both lists (seeds 3001 to 3003),
once per arm and model, on 29 November 2026 at about 18:20 UTC (about 23:50 IST):
M1 keep 3 of 3, drop 0 of 3; M2 keep 2 of 3, drop 0 of 3; about 4 to 8 seconds per M1 task and 6
to 13 seconds per M2 task. That version's grader was later found to accept contradictory
answers and was replaced before registration; the smoke grades above are from the old grader.
A second smoke run of the harness on the same three seeds (the version after the first
review; later changes touched only receipt writing, the recount, the preflight and the driver), on 29 November 2026 at
about 18:50 UTC, from the neutral root: M1 keep 2 of 3, drop 0 of 3; M2 keep 2 of 3, drop 0 of
3; no error row and no delivery failure; about 4 to 18 seconds per M1 task and 7 to 11 seconds
per M2 task. No study or warm-up task was run. The remote branch head and the UTC time at
which it was observed after this registration's push are recorded in `note-0/push-receipts.txt`.

## Wording

"Inspired by the postmortem." Never: that ARCI would have caught Anthropic's case; that this
shows how often harness changes hurt; any rate from four campaigns.
