# Result, study Note-0: on Gemma 4 12B, dropping the working note gave BLOCK and an identical copy gave PASS; the two-model showcase did not happen

## Read this first

- The question: does released ARCI (`check-change` 2.5.0) tell a real harness loss from no
  change? The harness change removes the working note that keeps earlier tool results once
  they leave a two-exchange window.
- **Gemma 4 12B, note dropped: BLOCK at round 1.** With the note kept, 15 of 16 tasks passed;
  with it dropped, 0 of 16 (one more was an error).
- **Gemma 4 12B, identical copy against itself: PASS at round 6.** Both sides passed 15 of 16
  tasks in every one of the six rounds.
- **Qwen 3.5 4B was not admitted**: it passed 2 of the 8 warm-up tasks, below the registered 5.
  It ran no campaign. The registered showcase (BLOCK and PASS on both models) therefore did
  not happen.
- Two separate recounts reproduced every grade, every round's verdict, the stopping rounds and
  the exit statuses, and three altered copies were rejected.
- This is one constructed harness, two small local models, one machine. The change removes
  information the tasks need, by design. It shows that ARCI separated a known loss from no
  change here; it does not show how often harness changes hurt, and it does not say ARCI would
  have caught the case in Anthropic's postmortem of 23 April 2026, which inspired the study.

## Registration

Registered and pushed on 29 November 2026 at 18:53:52 UTC (commit `5443104`), before any study
or warm-up task ran; the round cap was pushed at 18:56:42 UTC (commit `e45ace3`), before the
first campaign. Remote heads and observation times: [push receipts](note-0/push-receipts.txt).
[Registration](PREREGISTRATION-note-0.md) · [Harness](https://github.com/ajaysurya1221/agent-reliability-ci/tree/3a63511/plan/exec/v2/study/note-0) · [Cap](note-0/cap.txt)

Before the warm-up, all 13 harness file hashes in the registration were checked on the run copy
([output](note-0/evidence/hash-check.txt)), and the preflight found the registered interpreter
(3.14.7), Ollama 0.32.14 and both model digests before each warm-up and campaign
([study log](https://github.com/ajaysurya1221/agent-reliability-ci/blob/3a63511/plan/exec/v2/study/note-0/evidence/study-log.jsonl)).

## Warm-up and cap

| Model | Warm-up (keep, 8 tasks) | Admission | Seconds per task |
|---|---:|---|---:|
| M1 `qwen3.5:4b-mlx-ctx32k` | 2 pass, 6 fail, 0 error | not admitted | — |
| M2 `gemma4:12b-mlx-ctx32k` | 8 pass, 0 fail, 0 error | admitted | 10.349 |

Four of M1's six failed answers held the template words `ORDER_ID` and `PHONE` together with an
order id and a phone number, and two were only those words; the registered grader counts any
extra text as a failure, and whether the four ids and numbers were the keys was not checked. With M2 alone the projection for K = 25 was 25,335 seconds, within
46,800, so K = 25.

## Campaigns

Margin 1/10, alpha 1/20, looks after every complete round, released check-change 2.5.0 run
through `uvx --offline`. M2 ran NOTE first, then CONTROL, as registered.

| Campaign | Verdict | Stopped at round | Launches | Wall time (UTC) | Errored pairs (limit 4) |
|---|---|---:|---:|---|---:|
| M2 NOTE (keep against drop) | **BLOCK**, exit 1 | 1 | 3 | 18:56:48 to 19:06:26 | 1 |
| M2 CONTROL (keep against keep) | **PASS**, exit 0 | 6 | 13 | 19:06:26 to 19:36:37 | 1 |

Passes per round, baseline · candidate, out of 16 (discovery not counted):

| Campaign | Round 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| M2 NOTE | 15 · 0 | | | | | |
| M2 CONTROL | 15 · 15 | 15 · 15 | 15 · 15 | 15 · 15 | 15 · 15 | 15 · 15 |

First-round gap, candidate minus baseline: NOTE −15 tasks (−93.75 points); CONTROL 0. Rounds 1 to
5 of CONTROL were INCONCLUSIVE and PASS came at round 6. With every pair tied, PASS is first
possible after 79 pairs, in round 5 of 16 pairs; the one errored pair of round 2 is scored as
the released rule scores errored pairs.

Both errored pairs were the same task (`note0-1005`) on the candidate side reaching the
180-second task deadline: in NOTE round 1 and CONTROL round 2. No row failed the delivery
check in either campaign.

**How the dropped note failed.** All 16 final requests of the drop arm still held the key order
id: in 15 the agent had repeated an earlier lookup, which put the id back into the window, and
in one the id was in a tool result. The agent did not settle: 15 of the 16 tasks used all 10
chat requests and ended without an answer, and one reached the deadline. With the note kept,
every task took 6 requests. So the measured loss is the agent looping without its note, not
only the absence of the id.

## Recounts

- **A** (`recount.py`): one receipt per snapshot row of every evaluated round and side,
  request hashes, an independent regrade from the stored response bytes and the transcript
  checks all agreed: NOTE 32 scored rows and 16 discovery rows, CONTROL 192 and 16, no
  mismatch, no delivery error.
- **B**: a separate agent first graded 256 grade-blind receipts from the raw response bytes
  with its own code and committed the grades (SHA-256
  `42565e2a06c3e47321b914d02a28c28a7380506266d2194869aba5fd652908d7`) before it saw any stored
  grade or verdict. All 256 equalled the snapshots. Released ARCI 2.5.0, run by hand on every
  prefix with `--previous`, reproduced all seven round verdicts, exit statuses, stopping rounds
  and counts. A changed outcome in a snapshot, a changed margin in the rule and a changed final
  verdict were each rejected (input hash, rule digest, replay and seal).
  [Recount B report](note-0/evidence/recount-B/recount-B.md)

## Deviations

- None from the registered schedule, grades or readings.
- The registration was pushed after a third review by the consultant (Astra) listed items that
  were then fixed (recount transcript checks, interpreter preflight, exclusive marker
  writing, driver interruption); there was no fourth review before the push.
- The recount scripts were run with `python -E -s` instead of `python -I`, because `recount.py`
  imports the harness module from its own folder; the registration does not name the flags.

## Evidence

Campaign directories, warm-up and campaign receipts (exact request and response bytes), the
environment records, the study log and recount B's code, grades and report:
[note-0/evidence/](https://github.com/ajaysurya1221/agent-reliability-ci/tree/3a63511/plan/exec/v2/study/note-0/evidence) (7.1 MB). The privacy scan of a copy outside any home folder
found no home path and no e-mail address.

## What this does not show

- Anything about Qwen 3.5 4B, hosted or larger models, other harnesses, or real products.
- How large the loss is beyond "more than 10 points on these 16 tasks" (BLOCK is a decision,
  not a size), or how often a dropped note hurts in practice.
- A rate: one model, two campaigns.
