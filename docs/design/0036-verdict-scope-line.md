# 0036: a scope line under every check-change verdict

Record of 2026-12-12. The maintainer asked for this step on 2026-12-12, after a reader of the
launch post wrote: "A prompt edit that breaks a case nobody tests reads as PASS however many
rounds you run ... Even a rough coverage line in the report would stop the verdict reading as
broader than it is." It changes no statistic, no rule, no record format and no exit status.
This record sets no version and authorizes no release.

## The decision

1. Directly under the `VERDICT:` line of a check-change verdict, ARCI prints one line that
   says which tasks the answer covers:

   ```text
   This covers the 20 tasks you gave. Behaviour that no task tests is not covered.
   ```

   With one task it reads `This covers the 1 task you gave.` and the same second sentence.
2. The line is printed for PASS, BLOCK and INCONCLUSIVE. It is not printed for ERROR, when no
   round was evaluated, or when there is no rule.
3. It is printed in these places:
   - `arci check-change` on stdout and in `verdict.txt`, for every rule: a campaign without
     options (version 1), a version-2 campaign (this includes `--example` and every GitHub
     Action run) and the interval rule;
   - `arci verdict` when it replays an `arci-change/2` or `arci-change/3` rule;
   - the Markdown of `arci change-report`, as its own paragraph after the verdict heading. This
     is the job summary and the pull request comment of the Action.
4. The line is presentation. It is not part of any sealed reason, decision record, digest,
   manifest, plan, JSON report or exit status. A campaign written before this change, without
   the line, still verifies with `arci change-report` and keeps its exit status.

## What this record supersedes

Records 0019, 0025, 0026 and 0030 are not edited. Read these sentences as amended:

- 0025, "Compatibility" and acceptance item 1: a version-1 campaign prints the same bytes as
  3.0.0 on stdout and in every file. It now prints the same bytes plus the line of item 1,
  directly after the `VERDICT:` line, on stdout and in `verdict.txt`. Every other file keeps
  its bytes. The same holds for "Without the new options every existing call prints
  byte-identical output."
- 0019, "Output": the verdict block that `arci verdict` prints for the same files is shown
  as released, with the line of item 1 inserted after its `VERDICT:` line.
- 0030, "Output and records": after the `VERDICT:` line the text now gives the line of item 1,
  then the interval line, then the rule line. The statement that
  `arci-change-report/1` and its model are unchanged still holds for the JSON report and the
  model. The Markdown of every report gains the paragraph of item 3.
- 0026, "Output", item 1 of the Markdown order: the verdict and its exit status are followed
  by the line of item 1 as its own paragraph, then the plain sentence explaining the verdict.

## Why the wording

- The docs already say that "a PASS says nothing about tasks outside the registered list".
  The report is where people read the answer, so the limit belongs next to it.
- "you gave" names the source of the tasks without the word "registered".
- The second sentence is a limit, not a measurement. ARCI cannot know what behaviour the
  tasks miss.

## What this record does not do

- It does not estimate coverage. ARCI cannot see behaviour that no task exercises.
- It does not change `arci verdict` on `arci-outcomes/1` rules, the suite gate, `arci run`,
  `check-attacks` or `check-judge`.
