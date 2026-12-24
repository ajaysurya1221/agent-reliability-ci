# 0041: say when a verdict counted exceptions as wrong answers

Record of 2026-12-23. The maintainer asked for this step after a test found that ARCI 3.11.0
approves a worse agent when a run breaks in one common way. It changes no verdict, no rule, no
stored record and no exit status. This record sets no version and authorizes no release.

## The problem

pytest writes an exception raised inside a test body as `<failure>`, the same tag as a failed
check. ARCI reads `<failure>` as `fail` and never looked at what was raised (record 0015). A judge
that is down is then a wrong answer.

- If it is down for both versions, the pair is a tie.
- If it is down only for the old version, a task that the new version passes is a win for it.

Both favour PASS. In the recorded case the old agent is right on 85 of 100 tasks and the new one on
66. The judge raises on 31 tasks for both, and those are tasks the new agent gets wrong. ARCI read
54 against 66, printed `VERDICT: PASS (exit 0)` and `errored pairs through round 1: 0`. The case is
rebuilt in `tests/unit/outcomes/test_crashes.py`.

How often this happens depends on where the outage falls. In simulations of the default rule with a
new version that loses 19 points and 31 tasks down in each of four rounds, 99.3% of runs passed when
only the old version was down, and 0.03% when both were down on tasks chosen at random. The
scripts are not kept in this repository.

ARCI misreads promptfoo exports in the same way. A model judge that returns an error, an empty
reply or no verdict is a failed assertion there. promptfoo marks it with `metadata.graderError`,
and ARCI ignored the mark. `arci check-judge` had the gap too: a judge that is down on the same
tasks in every run looks stable.

The statistics document lists this as condition (e), which ARCI cannot check in general:
infrastructure failures must be labelled `error`. For these files ARCI can see the evidence and
said nothing.

## The decision

1. In this record a **crash** is a `fail` for which the file shows that something was raised and no
   check said no.
   - JUnit XML as pytest writes it: the message starts with the name of an exception other than
     `AssertionError` and pytest's own `Failed`, the traceback prints the same exception, and no
     failed check is printed earlier in the chain, in the group or in the same test. pytest's texts
     for an async test that did not run, for a pytest-timeout and for a fixture called directly are
     crashes too. So is a DeepEval metric that reports `score: None` with an error, unless another
     metric in the same failure has a score.
   - promptfoo: the row failed and every assertion behind the failure is a `graderError`, or a
     javascript assertion that threw.
   - A `<failure>` with a `type` attribute, which pytest never writes, is not a crash. Neither is
     anything unclear.
2. `arci verdict` and `arci check-change` print a warning when the rounds they used hold a crash:

   ```text
   Warning: 62 failures in the rounds used ended in an exception, not in a failed check: 31 in the baseline, 31 in the candidate.
   ARCI read each one as a wrong answer. If those in the baseline hid right answers and those in the candidate did not, this would not be a PASS at round 1.
   What broke: stub.GraderCrash (62).
   An exception can be a fair failure, such as an answer the test could not parse. If a judge, an API or the test setup broke, make the test skip when that happens and start a new comparison.
   This warning does not change the verdict or the exit status.
   ```

   For promptfoo the first line says that a failure got no answer from the judge or the assertion,
   and the fourth says how to stop a comparison when that happens.

3. The second line answers one question with the registered rule itself. For PASS, ARCI replays the
   used rounds with every crash of the old version as a pass and every crash of the new one as a
   fail. For BLOCK it is the other way round. The line says what that replay gave, for the crashes
   ARCI can see, and no more.
4. `arci verdict` prints the warning after its report, and under the `VERDICT:` line and the scope
   line of record 0036 in its Markdown. `arci check-change` prints it on stdout and in
   `verdict.txt` after the verdict's explanation. The Markdown of `arci change-report` has it under
   the explanation, so that a shortened pull request comment keeps it. These three print nothing
   for ERROR. `arci check-judge` prints its own form for every verdict. None of the four prints
   anything without a crash.
5. For promptfoo, `check-change` and `change-report` read the original export beside the scored
   rows. The report uses the exports only if each one converts to its verified rows byte for byte. If
   one is missing or differs, it prints no warning. `arci convert` prints how many fails have no answer. Its rows stay byte for byte as record
   0020 fixes them, so `arci verdict` on converted rows cannot warn.
6. Both Markdown forms give counts only. What was raised comes from the user's files, and those
   reports are posted in public places. The terminal prints at most three names, 80 characters
   each. A DeepEval error gets a fixed label, because its text is free text.
7. The warning is computed apart from the decision, from the bytes the decision read. If that
   fails, `arci verdict` and `check-change` say so in one line, and the verdict, the files and the
   exit status stay as they are. `change-report` then leaves the warning out.

## Why the one replay is enough

PASS, in every released rule, is monotone: if a result of the old version turns from fail to pass,
no wealth, floor or limit moves towards PASS. A new version's crash is already a fail, its worst
value. So the replay is the least favourable of all hidden results, and PASS survives every one of
them exactly when it survives the replay. BLOCK is the mirror image. The tests check this against
all combinations of hidden results on small designs, for each kind of rule.

The replay is a statement about these files. It is not a new test, carries no error bound and is
never used to decide.

## What it cannot see

- Whose fault it was. A judge that answers in prose and an agent that answers in prose can leave
  the same `JSONDecodeError`. This is why the warning does not relabel anything. A suite whose
  check is a parser or a validator gets the warning for fair failures as well.
- An exception that the suite turned into something else: a judge client that returns `False`, or
  `None` where the test only does `assert grade`; `pytest.fail` or an assertion in an `except`
  block or inside the client; an exporter that writes `fail`.
- The base class of an exception. An `AssertionError` subclass with another name is reported, and
  so is `raise ... from None` after a failed check.
- What a group of more than 15 exceptions holds. Python prints only the first 15, so ARCI does not call
  such a group a crash.
- How a group's member ended if its message quotes a whole traceback. ARCI does not name that member.
- A few unusual tracebacks, such as an exception whose own text begins with a blank line.
- A test that records a score and asserts nothing. pytest calls it passed.
- promptfoo assertions other than model judges and javascript. The `graderError` mark was seen in
  promptfoo 0.128.0. Earlier versions were not checked for it.
- The two texts of pytest-timeout come from its source, versions 1.4.2 to 2.4.0. They were not checked
  against a file it wrote.
- Files of other tools. `arci convert --from harbor` keeps its own notice about exceptions that
  Harbor grades. The low-disagreement shadow and the research rules print no warning.

## What this record supersedes

Earlier records are not edited. Read these sentences as amended:

- 0015 and 0038: `arci verdict` on `arci-outcomes/1` rules prints the same text as before. It now
  also prints item 2 when a used round holds a crash. The outcomes, the digests and the sealed
  decision stay as recorded there: `<failure>` is still `fail`.
- 0020, "Faults count as failures in two routes, and the pages say so": they still do, and the
  output now says so as well.
- 0019, 0025, 0026, 0030 and 0036, on the bytes of stdout, `verdict.txt` and the report Markdown:
  unchanged without a crash, and with item 2 added where one was counted.

Campaigns made by 3.11.0 and earlier still verify with `arci change-report` with the same exit
status and JSON report. Their Markdown gains the warning when their files show a crash.

## What is left open

The warning does not stop a pipeline: the exit status is still 0. Whether ARCI should withhold a
PASS that depends on crashes is a separate decision, because it reinterprets a documented exit
status and also stops some good agents whose tests raise on a bad answer.

## Corrections before the first release (2026-12-24)

Two more reviews found inputs for which the warning was wrong, or for which a fault in it could reach
the result. The second review's points:

- A failed check that is followed by a pytest-timeout failure in the same traceback is a failed
  check. So is a failed check inside an exception group whose text ends like a group's own line.
- The member of a one-member group is named only if it is a builtin exception. pytest prints it
  without its module, so any other name could be text from the test.
- A DeepEval grading model can have brackets in its name.
- An assertion of a promptfoo row that does not say whether it passed settles nothing, so the row
  is not called a judge error.
- Two long exception names are counted as two kinds. Only the printed name is cut.
- `arci verdict` keeps copies of at most 64 MiB of results for the warning. Above that a regular
  file is read again, up to its first length, and is not used if its hash changed. A pipe is never
  read twice. In these cases ARCI says that it could not look for exceptions.
- A fault while ARCI looks for crashes no longer reaches `arci check-judge` or a promptfoo
  comparison. The comparison says that it could not look. `check-judge` prints no crash warning.

The third review's points:

- An error in code that Python could not read is named as the file names it, such as
  `IndentationError`, and not always `SyntaxError`.
- A failed check that comes before the last exception of a traceback now always settles the test, also
  inside an exception group. So does a group's member whose text ends like the first line of a
  traceback, and a group with members that Python did not print.
- The exception that is named is the one that ended the test. It is not a member of an earlier group,
  and not the cause of a group's member.
- An error from a process pool quotes the traceback that it had in the worker. A failed check in that
  quote settles the test.
- Only the first `error:` of a DeepEval metric is its error. The same word in its reason is free text.
- `pytest.fail` with a text that only resembles pytest-timeout's is a failed check.
- A promptfoo group of assertions that does not say whether it passed settles nothing either.
- Reading the results, keeping a copy of them and writing the text of the warning are now separate, so
  a fault in the last two leaves the verdict, the reports and the exit status as they are.
- If one run of `check-judge` could not be searched, no count is printed for the others.
- Rounds after the verdict are not read again when every file is JUnit XML.
- A pipe put in place of a campaign's snapshot does not block `check-change`, and an ERROR never gets
  the line that says that ARCI could not look.

Each point has a test in `tests/unit/outcomes/test_crashes.py` or
`tests/unit/change/test_crash_warning.py`. None of them changes a verdict.

`tests/unit/outcomes/test_crash_shapes.py` is new. It lets the installed pytest report random chains
and groups of exceptions and checks two rules. A test with a failed check anywhere in what it raised
is never called a crash. The name of a crash is that of what ended the test, or of a member of the
group that ended it. The code of pull request 114 broke them on 1,858 of 24,000 such reports, 246
times by calling a failed check a crash. The corrected code broke neither on those reports nor on
32,000 new ones. The reports hold no subclass of `AssertionError` and no `raise ... from None`, which
ARCI cannot see.
