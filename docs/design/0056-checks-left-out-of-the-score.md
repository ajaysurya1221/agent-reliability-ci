# 0056: read plugin evals that check the skill itself

Record of 2027-01-02. It changes how `claude-plugin-eval/1` reads checks that Claude Code can leave
out of the score. It changes no rule and no stored record. This record sets no version and
authorizes no release.

## The problem

Claude Code has a check for "Claude used this skill": a grader of the type `tool_used` with
`tool: Skill`. The normal suite in its own guide has one. ARCI refused each file with such a check,
unless every run of the cases with the check had crashed:

- `arci check-change` ended in ERROR at the first run, with `withOnly contradicts grader
  eligibility`. It asks for `--ablation none`.
- `arci convert` and `arci compare` refused the saved file, with or without a second arm.

Record 0022 says that only the arm without the plugin leaves such a check out, that a result's
`withOnly` always follows from its definition, and that an `arm` inside `config` has no effect. No
real file had such a check then, and the tests used made-up ones. Claude Code does something else. We
ran 2.1.269 (the first version with the command), 2.1.322 and 2.1.358 on this machine with a stand-in
for the model, and all three agree. Four of the files are in
`tests/unit/integrations/real/plugin_eval_checks/`.

## The decision

These points replace what 0022 says about with-only graders in "Grader inventory". Point 5 also adds
an exception to rule 3 in "Outcome of one run".

1. A check can be left out if its `arm` is `with-only`, or if it is a `tool_used` check of the tool
   `Skill` whose `arm` is not `both`. ARCI reads `arm` at the top of the definition and, if it is not
   there, in `config`, which is where Claude Code writes it.
2. **One arm** (`--ablation none`): every check counts.
3. **Two arms** (`--ablation with-without`): such a check counts in neither arm. With the plugin its
   result is there with `scored: false`. Without the plugin there is no result, and ARCI accepts that.
4. **Two arms, and every check of the case can be left out:** they all count, in both arms.
5. Claude Code leaves out a `regex` check with `target: mock_calls` and an `llm` check with
   `focus: mock_calls` if the plugin itself brings every mocked server, and never with `--mocks off`.
   The definition of the check does not say that, so for these checks ARCI relies on the field `scored`
   of the results. It must be the same in all finished runs of the case, in both arms. (A run with
   active mocks also lists its mocked servers under `mocks`, with the kind `shadow` for a server that
   the plugin brings. ARCI does not read that.) If no mocked server was active in a run,
   Claude Code asks no judge for the `llm` check. It writes a fail without votes, with an explanation
   that starts `no mock stand-ins were active`. ARCI counts it as a fail. Record 0022 wanted three votes
   there, too, so one such case made the whole file unreadable.
6. `withOnly`, if it is there, must be the opposite of `scored`.

Everything else is refused as before: a `scored` that does not fit, a missing result of a check that
counts, and a run whose `passed` contradicts its checks. So an ordinary check can still not declare
itself out of the score.

## Two files that count different checks

The same plugin with the same answers can now give two different grades. With `--ablation none` a
failed check of the skill makes the run a fail. With two arms, which is the default of Claude Code, it
does not count. The definitions of the checks are the same in both files, so `arci compare` would name
a winner where nothing changed. The same can happen if one version of a plugin brings the mocked
server and the other does not.

So the reader also says which checks of each case were left out, and `arci compare` takes that as part
of "the same check". Runs with another choice are not compared. For a check of mocked calls in a file
with two arms, only a finished run shows if it counted (point 5). If no run of such a case finished
there, only the case itself (its prompt, its limits and the definitions of its checks) must be the same
in both files. `check-change` is not touched: it takes files
with one arm, and there every check counts.

The page that compares two files in the browser follows the same rules.

`2.1.358` joins the tested versions, because its files are now among the tests.

## What changes for users

- Files that ARCI refused are read now. No run that it read before gets another outcome, unless someone
  edited the file by hand.
- One kind of comparison can change. If one file has one arm and the other has two, and in the file with
  two arms all compared runs of a case with an `arm: with-only` check crashed, `arci compare` no longer
  compares that case. It can then say `cannot tell` where 3.17.0 named a winner.
- The option `--mocks` of Claude Code can leave a check of mocked calls nothing to look at. Such a check
  fails, so a file made with `--mocks off` can look worse than one with mocks. The recipe says to use the
  same option for both files.
- In `check-change` a check that Claude used the skill counts like any other check. A change that
  makes Claude skip the skill can now lead to BLOCK.

## Checks

- All four files give the outcomes that Claude Code itself reports for each run.
- A check that does not fit its export is refused, for each of the points above.
- Every saved export in the older test folder converts to the same bytes as in 3.17.0.
- Seven tests with made-up exports changed, because they demanded what no version writes.
- We let Claude Code 2.1.358 write about 350 more files with this stand-in: each kind of check, with
  and without an `arm`, mocked servers that the plugin brings or not, crashed runs, time limits, a
  judge that is down. Within a case a check had the same state in every finished run. They are not
  kept here.
- The command and the page in the browser gave the same answers on these files, on pairs of them and
  on copies with edits. The one exception is an edited file with a repeated trace path: the command
  refuses it, and the page does not look for that, as before.
- In copies with changed prompts and crashed runs, `arci compare` left out every case whose prompt had
  changed, and no other.
