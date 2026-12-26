# 0046: continue a paused campaign, and say what to do next

Record of 2026-12-26. The maintainer asked for this step after a review of how often
`arci check-change` ends undecided. It changes no verdict rule, no threshold and no exit status.
A campaign that is not continued keeps its files, except for new lines in `verdict.txt`, the digest
of that file in `manifest.json`, and `dirty` in `provenance.json` where section 2 says so. This
record sets no version and authorizes no release.

## The problem

1. A campaign that stops on a budget ends INCONCLUSIVE and cannot go on. The user can only start
   again, which throws the finished rounds away and takes a new chance of a wrong verdict. In a
   simulation for this record (20 tasks, 20 rounds, the default rule, a true loss exactly at the
   margin, three outcome laws, 20,000 runs of each), one campaign gave a wrong verdict in at most
   1.2% of runs in either direction. Up to five campaigns in all gave up to 5.4%. The script is
   not kept in this repository. The proof limits one campaign to 2.5% in each direction, at
   every round up to its registered cap.
2. An INCONCLUSIVE verdict does not say what to do next. A verdict names the tasks behind it only
   far below, near the end of the output.

Records 0019, 0027, 0028, 0029 and 0034 left resuming a campaign for later. This is that step, in
a narrow form.

## What the rules already allow

The error limits of records 0019, 0025 and 0030 hold for every stopping time within the registered
rounds. Record 0026 uses this for budgets: a budget changes how often a verdict is decisive, never
its error claim. Pausing one campaign after a complete round and going on with that same campaign
is such a stopping time, also when the decision to go on was made after looking at the results.
The evidence is one process over all registered round ends, and each of those looks was charged
when the rule was registered. So no new statistic, threshold or correction is needed.

This holds for one campaign. It says nothing about choosing between campaigns: see "What this does
not prevent".

`docs/STATISTICS_OUTCOMES.md` also says what is not allowed. Raising the round cap after an
INCONCLUSIVE is a new registration and needs fresh runs. This record keeps that rule. A campaign
can be continued up to its registered `--max-rounds` and no further.

## The decision

### 1. `--pause-after N`

`arci check-change ... --max-rounds 60 --pause-after 20` registers 60 rounds and stops after 20 if
there is no verdict. It is a second spelling of the launch budget: `1 + 2N` launches for a new
campaign, which includes discovery, and `2N` for a continued one. `plan.json` and the budget
summary record it as `max_launches`, as they do today.

- A new campaign needs an explicit `--max-rounds` above N. A pause at the last registered round
  would leave nothing to continue.
- It cannot be combined with `--max-launches`, `--ledger` or `--against`
  ([record 0047](0047-check-against-a-branch.md)). N is at least 1.
- With the default rule it registers `arci-change/2`, like every budget option. The plain command
  registers `arci-outcomes/1`, which decides the same way. The launch order is drawn from the
  digest of the rule, so the two commands can run a round in a different order. A paused campaign
  and one that never pauses have the same order when they register the same rule.
- A larger cap keeps the 2.5% limits but is not free. The errored pairs a campaign tolerates are 1%
  of the registered pairs, so they grow with the cap. Under the interval rule the stake gets
  smaller, so the same rounds decide less: 20 tasks that all tie PASS at round 8 with a cap of 8,
  and at round 14 with a cap of 24. The help text and the recipe say: register the most rounds you
  would really run.

### 2. `--resume DIR`

`arci check-change --resume DIR` runs the next registered rounds of the campaign in `DIR` and
writes a new campaign directory. `DIR` is sealed and stays as it is.

Everything that was registered comes from `DIR`: both commands, the format, the rule, the tasks,
the launch order and the time limit per launch. ARCI prints both commands before it starts one,
because they come from a file and not from the command line. The only other options are `--out-dir`,
`--pause-after`, `--max-launches`, `--max-minutes` and `--max-cost-usd`. They apply to this command
alone, so `--max-minutes 60` means 60 more minutes. They run from the start of the command and
include the check of `DIR`. Any other option is refused, also when it repeats the recorded value.

**What can be continued.** A campaign that stopped on a budget with at least one evaluated round,
no verdict and rounds left, and whose evidence verifies in full with the check that
`arci change-report` makes. Campaigns of released versions qualify too. ARCI refuses the rest with
exit 3 before it creates a directory or starts a command, and gives the reason. The order below
makes sure that the reason is the true one and not "does not verify":

1. `DIR` does not exist, is a symbolic link or is not a campaign directory. If it holds campaigns,
   the reason says so. Or the current directory or the new directory is `DIR` or lies inside it: a
   file written there would break the seal.
2. It reached a verdict, used all its registered rounds, ended in ERROR, was cancelled, holds only a
   plan, or has no evaluated round. A launch that failed or was stopped belongs to a registered
   round, and running that round again would replace it. The plain command writes no
   manifest, so there the reason comes from the transcript.
3. It did not finish, so its manifest is missing. If it continued an earlier directory, this reason
   and those for ERROR and a cancelled campaign also say whether that one can be continued again.
   After a killed command ARCI cannot always tell, and then advises against it.
4. It used `--against`, and its copies of the two versions are gone. Or it belongs to a research rule.
5. Its evidence does not verify.
6. It belongs to a launch ledger. No file says so, but the sealed snapshot paths of such a campaign
   lie in a staging folder whose name starts with `.arci-pending-`.
7. For promptfoo and plugin evals, the original exports were left out of the directory.
8. The command runs in the wrong place, or the agent is not the same (next paragraph).
9. The budget given does not allow one more round.

**Is it still the same agent?** ARCI can check little of this, and says so in one line on every
continued campaign. The rest is up to the user.

- The first part recorded the Git commit of its working directory. If that checkout was clean and
  the current commit is another one or cannot be read, ARCI refuses and names the recorded commit
  and the command that goes back to it. If the checkout was not clean then, or no commit was
  recorded, or there are uncommitted changes or untracked files now, ARCI prints a warning that
  names what it knows. `DIR`, the directories of its earlier parts, the new directory and
  `arci-changes/` do not count as changes.
- A new campaign no longer counts untracked files in `arci-changes/` as changes either. ARCI wrote
  them, and with them every second campaign in a clean checkout was recorded as `dirty`, which would
  have switched off the refusal above. Another directory chosen with `--out-dir` still counts.
- The line of section 4 that continues a campaign holds the directory where it started. If the
  transcript of `DIR` has that line, the directory still exists and the current one is another,
  ARCI refuses. A command with relative paths would fail there and end the campaign.
- A different ARCI version, Python version, operating system name or machine type gives a warning
  that names each difference.

**State.** A continued campaign remembers everything an unpaused one would: the result files it has
seen (JUnit timestamps, promptfoo evaluations, plugin eval files, start times and trace paths),
the tool version, the model, the judge and the case definitions of discovery, both plugins, the
pass counts, whether all outcomes were identical, and the exceptions of record 0041. ARCI rebuilds
it by reading discovery and every earlier round again with the same readers, in the registered
order. For promptfoo and plugin evals each export must convert to its sealed snapshot byte for
byte.

**Cost.** Record 0026 estimates a round as twice the largest launch cost seen so far. A continued
campaign starts from the largest cost of the earlier parts and counts only its own launches as
spent. ARCI refuses `--max-cost-usd` if no earlier launch has a recorded cost, or if the cap is
below the estimate of one round.

### 3. The evidence of a continued campaign

The new directory is complete. It can be verified, replayed and archived without the old one.

- `rule.yaml`, `rule.sha256`, `plan.json`, `discovery/` and the finished `round-NNN/` folders are
  written from the bytes that were verified. Launch output in those folders is copied when it is
  there and checked against its recorded digest on the way. Launch output elsewhere in the old
  directory stays behind, with a warning. The new rounds follow in `round-NNN/` with the
  next numbers. Each new decision names the seal of the decision before it, also across the pause.
- `earlier-001/` holds `manifest.json`, `verdict.txt` and `provenance.json` of the campaign that was
  continued. After a second pause `earlier-002/` holds those of the second one, together with its
  `continued.json`.
- `continued.json` (`arci-continuation/1`) holds the SHA-256 of the manifest that was continued, the
  number of rounds taken over and the budget of this command. It is written before the first new
  launch and checked with the other registration files.
- `verdict.txt`, `provenance.json` and `manifest.json` are those of the new command.

After every new round, and before it prints a verdict, a continued campaign compares everything it
took over with the earlier manifest again. If something was changed or added there, the campaign
ends in ERROR and names the file, because `arci change-report` would refuse the directory.

`arci change-report` checks the directory from the newest part back to the first. For the part
before, it rebuilds the verified inventory from the files of the directory and then runs the full
check on it, which does the same for the part before that. The comparisons are:

1. The folders are `earlier-001` to `earlier-K` without a gap and hold exactly the files above.
   `continued.json` is there if and only if they are.
2. The digest in `continued.json` is that of the manifest in `earlier-K/`.
3. Every file of discovery, the registration and the rounds taken over is in that manifest with the
   same size and digest. Every evidence file of that manifest is present. Launch output may be
   missing, as in any campaign.
4. The earlier part ended INCONCLUSIVE on its budget with exactly the rounds that `continued.json`
   names. A later part may have no new round, when its minutes ran out first.
5. The budget summary of the new part counts its own launches, spend and estimates against the
   budget in `continued.json`. The first estimate uses the launch costs that the earlier part's own
   manifest gives.
6. The snapshot paths in the decisions of one part share one root. The root may change only where a
   part begins.

The report of a continued campaign says so in a table of its parts. The JSON report has the schema
`arci-change-report/8`, or `arci-change-report/9` for the interval rule. These are versions 1 and 2
with the field `parts`. Their `budget` covers the last part, and `cost_fields` counts the launches
of all parts. All other campaigns keep their schema and their bytes. ARCI 3.13.0 and earlier refuse
a continued directory as an unknown inventory.

These digests bind the parts to each other. They are not signatures. Someone who rewrites and
reseals the last part, or every part, can still make a false campaign, as before.

### 4. What to do next

`arci check-change` prints a few lines after the pass counts, and the Markdown of
`arci change-report` has them under the explanation. They are printed, never sealed: no decision
record, reason or JSON field holds them, and the only digest that covers them is that of
`verdict.txt` in the manifest. They change no verdict.

- **Tasks.** For BLOCK, up to three tasks with their losses and wins: first a critical task that
  decided the BLOCK, then the largest net losses among tasks that lost at least two rounds. If there
  are none, the line says so and points to the candidate results. When the pass-rate floor blocked,
  tasks that both versions fail count too, and they have no loss. So the text points to the
  candidate results and does not say that the listed tasks come first. For PASS and INCONCLUSIVE,
  only tasks that the check of record 0038 flags. Naming the largest losses there would mislead: in
  two identical versions some task nearly always has more losses than wins.
- **Paused.** For a campaign that can be continued: how far it got, the command with the same kind
  of budget as before, the launches that this can add, and that a directory is continued only once.
  A cost cap below the estimate of one round is raised to that estimate, rounded up to a short
  decimal, and the text says why. The transcript has the full command with both directories. If
  `arci-changes/` is itself a campaign, the command also names a new directory, because the default
  one would lie inside it. A path with a character that a terminal cannot show is left out, and the
  command says `DIR`. The report never prints a path (record 0026), so it says `DIR` too. For a run
  in GitHub Actions it says that the Action cannot continue a campaign, and that a new job is a new
  comparison.
- **At the cap.** That the registered rounds are used up and this is the answer, how a new
  comparison can register more rounds and pause on the way, and that each new comparison has its
  own chance of a wrong verdict and these add up. No `arci plan change` command is printed. For
  small suites it often cannot compute a larger cap, and most rules need rates that only the user
  can give.
- **No round.** For a campaign whose budget ended before the first evaluated round: that there is
  nothing to continue and a new comparison needs a larger budget. Without a round the report cannot
  see that a campaign belongs to a ledger, so it gives this line there too.
- **Over.** For a continued campaign that ends in ERROR or is cancelled. If one of its commands was
  started: that the campaign is over, and that continuing the earlier directory again would replace
  rounds. If none was, for example because the command was not found: that nothing is lost and the
  earlier directory can be continued again. The launch budget counts a launch before the command
  starts, so the count of launches cannot tell the two apart. The transcript says which it was, or
  stderr if the transcript cannot be written, for example on a full disk. The report repeats it for
  an ERROR. A cancelled campaign has no report, as before.

Nothing is added for a plain ERROR, for the research rules or for a ledger campaign. In the report
every task name goes through the redaction and the escaping that its other names do.

## What this does not prevent

- **Choosing between campaigns.** Pausing a campaign, leaving it because it looks bad and starting
  another is starting again. Each start has its own chance. In a second simulation (20 tasks, 60
  rounds, the default rule, a true loss exactly at the margin, 400,000 runs of each of three outcome
  laws with a loss, tie and win chance of 10/90/0, 30/50/20 and 55/0/45 percent), one campaign gave
  a wrong PASS in up to 1.5% of runs. Starting again until one passed gave it in up to 7% with five
  starts and in up to 26% with twenty. Taking the verdict of the first campaign that still looked
  good after 4 rounds gave up to 4% and 12%. This script is not kept either. Continue a campaign or
  stop it. Do not pick among several.
- Continuing the same directory twice and keeping the better result is the same thing. Two copies of
  a sealed directory look alike, so ARCI cannot see it.
- Continuing the earlier directory again after a continued run ended in ERROR replaces rounds.
- The conditions of the bound cover the whole campaign. A pause makes one of them harder to keep:
  the tasks, both versions and the model behind them must stay the same until the last round. ARCI
  sees no other checkout that a command uses, no ignored file, no installed package, no environment
  variable and no model that a provider changed.
- The per-task list of record 0038 is computed at each stop. After a continued campaign only its
  last list counts.

## What this record supersedes

These records are not edited. Read these sentences as amended:

- 0025, "Compatibility": the text of a campaign without new options gains the lines of section 4 on
  stdout and in `verdict.txt`, as it gained those of records 0036, 0038 and 0041. Every other file
  keeps its bytes.
- 0026, section 1: the Markdown gains the lines of section 4 after the explanation, and a table of
  parts for a continued campaign. The allowlist is unchanged.
- 0026, section 4: the dirty flag leaves out untracked files in `arci-changes/`.
- 0026, section 3: for a continued campaign `--max-launches` counts the launches of that command and
  has no discovery, `--max-minutes` runs from the start of that command, and the first cost estimate
  is twice the largest launch cost of the earlier parts.
- 0030, "Output and records": the interval rule has a second JSON schema, for continued campaigns.

## Not in this version, on purpose

Raising a registered cap, repeating a failed or cancelled round, running launches in parallel, an
input for the GitHub Action, and continuing a ledger campaign.

## Tests that must exist

1. A campaign that is paused and continued has the same rule, order, outcomes, wealths, verdict and
   exit status as one that ran without a pause, for the default rule, `--cluster round`, a floor
   with critical tasks, and the interval rule. The same with two pauses. Its printed verdict, pass counts
   and warnings are the same, apart from the launch record, the budget line and paths.
2. The old directory is byte for byte unchanged.
3. Each refusal above happens before a launch and before a directory is created, and gives its own
   reason. Each refused option is refused with its default value too.
4. The report verifies a continued campaign after it was moved and after its launch output was left
   out, and such a directory can be continued. It refuses one with any changed, missing, added or
   reordered part, a wrong number of rounds taken over, and a budget that was exceeded.
5. A result that repeats one from before the pause is refused after it, for JUnit, promptfoo and
   plugin evals. So is another tool version, judge, case definition or plugin.
6. The files of a campaign that is not continued differ from the released version only in the lines
   of section 4 in `verdict.txt` and in the digests that cover them. Its JSON report is unchanged.
7. A cancelled and a failed launch in a continued campaign are reported as today, with the last line
   of section 4. So is a command that could not be started, with the other text.
8. The report prints no path and no task name that `--redact-task-ids` hides.
9. A campaign that a released version paused can be continued.
10. A second campaign in a clean checkout still refuses another commit.
11. A command that changes a finished round of a continued campaign ends it in ERROR. The check of
    the campaign counts towards `--max-minutes`. A new directory that is reached through the old
    one leaves nothing in it. A full disk does not hide what to do next.
