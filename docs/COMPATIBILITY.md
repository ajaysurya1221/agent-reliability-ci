# The v1 public contract

ARCI 1.x supports the documented CLI, its exit meanings, and the versioned native
experiment, evidence and diagnostic formats. Existing frozen specifications and
acceptance tests remain authoritative. A major version is a compatibility
commitment, not evidence of production safety, adoption or novel algorithms.

Within 1.x, a valid existing documented command and supported record must retain
its meaning. Additive commands or optional output fields may arrive in minor
releases. Consumers should select JSON by its `schema_version`, read the fields
they need and tolerate additional fields. Removing or reinterpreting a documented
field or exit requires an explicit compatibility decision and major-version
change; frozen semantic changes also require the existing amendment process.

Human-readable text, formatting and diagnostic wording are presentation, not a
parsing API. Use `--format json` where supported. Internal Python modules are not
a promised general-purpose SDK; documented agent/oracle interfaces remain governed
by [their frozen contracts](AGENT_SEMANTICS.md).

The boundaries that matter for the new diagnosis workflow are:

- `arci triage` preserves the complete gate's PASS/0, BLOCK/1, INCONCLUSIVE/2 or
  ERROR/3. Invalid diagnosis also exits 3 and is identified separately.
- `arci trace-check` reports diagnostic MATCH/0, DRIFT/1 or INVALID/3. These labels
  do not replace a statistical decision or establish causation.
- Native integrity seals detect inconsistent records; they do not authenticate
  execution. Replay is a separate operation over trusted code and recorded
  boundaries, not a promise of deterministic fresh model inference.
- Existing archived evidence stays immutable. The release does not migrate or
  rewrite historical stores, change denominators or reinterpret prior decisions.

See [the trust model](TRUST_MODEL.md), [statistics](STATISTICS.md) and
[release procedure](RELEASING.md) for the complete constraints. POSIX is the
supported runtime; Windows installation/help smoke coverage is not full runtime
support. Live providers and arbitrary external trace formats are not covered by
the offline demo or these native-store diagnostics.

## The 2.x additions

2.0.0 added the `arci-suite/1` record kind (a grid of tasks by fault conditions,
run in balanced rounds), suite support in `run`, `gate`, `report`, `triage`,
`diff` and `plan`, Markdown/JSON/HTML suite reports with fault accounting, and
the optional `langchain` extra. 2.1.0 added a "tool outcomes" section to suite
reports and did not change any record kind, command or exit code. 2.2.0 added
the `arci-outcomes/1` record kind (a verdict from pass/fail outcomes another
tool already produced) and the commands `arci verdict`, `arci verdict-rule`
and `arci verdict --example`; it did not change any existing record kind,
command or exit code.

Kept stable through 2.x, each because an existing test pins it:

- The `arci-suite/1` schema version and the `SuiteManifest`/`SuiteDecision`
  shapes it validates against: `tests/acceptance/test_suite_schema.py` (frozen).
- Suite exit codes PASS/0, BLOCK/1, INCONCLUSIVE/2, ERROR/3, including that an
  unsupported suite operation refuses with exit 3: `tests/unit/suite_cli/test_cli.py`.
- The keys of the suite JSON report keep their names and meaning; keys may be
  added, as 2.1.0 added `tool_outcomes`. The current content is checked against
  stored fixtures: `tests/unit/suite_report/test_reports.py`.
- `arci` import and `arci --help` never load `langchain`, so the core stays
  importable without the extra: `tests/unit/adapters/test_lazy_import.py`.
- The v1 (`arci/0.5`) JSON report is pinned byte for byte:
  `tests/unit/suite_report/test_v1_json_pin.py`.
- The `arci-outcomes/1` schema version, verdict exit codes PASS/0, BLOCK/1,
  INCONCLUSIVE/2, ERROR/3, the `OutcomeDecision` JSON artifact's fields, and the
  fixed texts (including F1's descriptive-verdict label and the F15/F16 crossing
  reasons it renders in place of the suite's): `tests/acceptance/test_outcomes.py`.

Not promised: the wording and layout of the suite Markdown and HTML reports; `minimize`,
`bundle`, `replay`, `trace-check` and JUnit for suites (each currently refuses); the
LangChain adapter's internal call shape, async agents or interrupts; the terminal and
Markdown layout of an `arci verdict` report; and anything else design records 0011-0015
list as not built. Each of those may change without a major-version bump.

## Session logs in 2.3.0

2.3.0 adds `arci logs`, the `realornoise` distribution and the new record kind
`arci-logs/1`. Existing commands and records retain their meaning. Within this method
version, the record fields, exit codes and fixed texts in
[record 0016](design/0016-logs.md) are promised: REAL DROP/1, NO DROP/0, CANNOT TELL/2,
ERROR/3. With several tools the process uses the precedence in
[STATISTICS_LOGS.md](STATISTICS_LOGS.md); an ERROR for one tool does not erase the other
result. Usage and requested-output write errors exit 3.

The log formats of other vendors' tools are not promised. The checked client versions
are listed in [LOG_FORMATS.md](LOG_FORMATS.md); future formats can need reader changes.
Windows is untested for `arci logs`. A record seal checks consistency, not authenticity
or the truth of the statistical assumptions. The general presentation disclaimer above
does not remove the fixed-text commitment within this method version.

## Session logs in 2.4.0

2.4.0 writes `arci-logs/2`. [Record 0017](design/0017-logs-2.md) fixes its fields,
selection rule, tests, exits and texts. The default setting is selected by after-period
response counts, falling back to the whole window only when no candidate has an after
response. The record adds short-history dates, bounded client versions, keep options and
day sources. The result names and exit codes above are unchanged. One day uses one source
for every measure. Existing `arci-logs/1` records stay readable through
`arci.logs.schema.LogsDecisionV1`; they are not silently converted or reinterpreted.
`LogsDecision` validates version 2. Choose the model by `schema_version`.

In 2.4.0 the readers return client-version names and also return main-thread and
sub-agent responses that lack a model or an effort. Those responses count only toward
context counts and the version list, never toward responses or day values. The readers
take model and effort names from the kept table so labels stay stable across runs.
Context counts can therefore differ from those 2.3.0 printed for the same logs.
2.4.0 follows the definition in the records.

The optional kept table uses its own `schema` field, `realornoise-days/1`. Its strict row
format, merge, pruning and retention rules are defined in record 0017 and
[LOG_FORMATS.md](LOG_FORMATS.md#kept-day-table-realornoise-days1). It stores daily counts,
dates and accepted setting names. A malformed or unknown table is left unused, not
migrated or overwritten. It has no authentication; editing its counts can change a result.
The retention promise requires whole-day captures at most 29 days apart under the stated
file-deletion assumptions. It does not recover days that were never captured whole.

The 2.4.0 change leaves controlled-trial and imported-outcome contracts unchanged. Vendor
log formats, an error rate for repeated daily looks, and assumptions about a user's task
mix are not compatibility promises.

## Command trials in 2.4.1

2.4.1 changes no schema, command, option, exit code, record field or fixed text. At the
end of a command trial the boundary can now wait for its MCP tool server before stopping
it. For the same spec, `final_state`, and therefore `record_sha256`, can then differ from
what 2.4.0 sealed, in the cases the [changelog](../CHANGELOG.md) lists; that difference
is the fix. A trial can last longer when a server does not exit after its input is
closed, and in a narrow case the changelog names a trial can end in timeout instead of
completed. Nothing about the stop is recorded. Stored 2.4.0 records stay valid and are
not re-graded. `arci-logs/2` records and the kept table format `realornoise-days/1` are
unchanged. See [record 0018](design/0018-v2.4.1-release.md).

## 2.5.0

2.5.0 adds `arci check-change` and `arci convert`. Existing commands, exit codes, fixed
text and records keep their meaning. The log format `arci-logs/2` and the kept table format
`realornoise-days/1` are unchanged. `arci verdict` and `arci verdict-rule` keep their
behaviour. The `junit`, `csv`, `jsonl` and `inspect` readers handle existing input as before.

The input format in a sealed imported-outcome decision is still `csv`, `jsonl`, `junit`
or `inspect`. With `check-change --format promptfoo`, ARCI converts the results to JSONL.
The sealed decision names the converted snapshot. The `check-change` file `plan.json` is
new in 2.5.0. With `--format promptfoo`, it also records `reader`, `scored_format` and
`tool_version`. See [record 0021](design/0021-v2.5.0-release.md).

## 3.7.0

3.7.0 adds `harbor` to `arci convert --from`. Existing commands, readers, exit codes and
records keep their meaning; `promptfoo` and `claude-plugin-eval` read as before. The harbor
reader, `harbor/1`, takes a harbor job folder, a single trial folder or a single trial
`result.json`, and writes the same neutral JSONL rows as the other readers (`task_id`,
`outcome`, `round` when a task has several trials, `reader`, `source_sha256`). For a folder,
`source_sha256` is the digest of a manifest of the trial files read, not of one file. It reads
trial results of harbor `schema_version` 1 (a file without one is version 1) and refuses any
other version. See the [harbor recipe](recipes/harbor.md).

3.7.0 also adds the command `arci check-judge` (record format `arci-judge-stability/1` with
`--json`) and the `check-change` option `--judge-check`. Without that option a `check-change`
campaign and its files are as in 3.6.0. See [record 0029](design/0029-v3.7.0-release.md).

## 3.17.0

Release record: [0055](design/0055-v3.17.0-release.md).

`arci check-change` has a new rule, `--rule random-cases`. It is opt-in and never the default. Without it,
every command of `arci check-change` writes the same files and the same bytes as before. The limit for
wrong verdicts has a proof, and [a computer has checked it](../bench/random_cases/lean/README.md). No
outside specialist has checked it yet. When this version came out, there was no live test with fresh
answers. [One came later](../bench/random_cases/live/README.md). See [record
0054](design/0054-random-cases-rule.md).

- The rule has its own formats: the rule file `arci-change/11`, the decision record
  `arci-change-decision/11` and the JSON report `arci-change-report/14`. The earlier formats are unchanged.
- The folder of such a campaign has `check/`, `pairs/` and `pairs.jsonl`, and no folders of rounds. There is
  one `decision.json` for the whole campaign. The reference has [a list of all
  files](REFERENCE.md#files-of-a-campaign-with-the-random-cases-rule).
- `arci change-report` needs the result files of all pairs to check such a campaign.
- ARCI 3.16.0 and earlier refuse an `arci-change/11` rule file and a campaign of this rule with exit 3.
- The options `--max-pairs`, `--pairs-at-once` and `--old-results` are new. They are refused without this
  rule.
- With this rule, ARCI starts a command for one task at a time and gives it the name in the environment
  variable `ARCI_CHANGE_CASE`. For JUnit, it also adds a plugin of its own to `PYTEST_PLUGINS` and
  `PYTHONPATH`. It does not do this with the other rules.
- A failed launch counts as a lost pair with this rule and does not always end the campaign.
- Each campaign of this rule has its own draw. So two campaigns with the same settings have different rule
  digests and run different tasks.
- `arci check-change --resume`, `arci verdict` and `arci plan change --pilot` refuse a campaign or a rule file
  of this rule.
- The input `rule` of the GitHub Action does not take this rule.

`waza` is a new format for `arci convert --from`, `arci audit --from` and `arci compare`. Existing
commands, readers, exit codes and records keep their meaning. The reader, `waza/1`, takes one JSON file
from `waza run` with `schemaVersion` 1.x or none, and refuses any other version. It writes the same
neutral JSONL rows as the other readers (`task_id`, `outcome`, `round` when the file plans several runs,
`reader`, `source_sha256`). `arci convert --arm` now also chooses a side of a file from `waza run
--baseline`. `arci compare` recognises a Waza file by its content. ARCI 3.16.0 and earlier refuse it. See
the [Waza recipe](recipes/waza.md).

`arci change-report --markdown` and `--json` now refuse a path that exists and is not a normal file, and
everything directly in `/dev`, with exit 3. Before, they could replace a device or a pipe with a file.

## 3.16.0

Release record: [0053](design/0053-v3.16.0-release.md).

`arci check-change` has a new rule, `--rule random-order`. It is opt-in and never the default. Without it,
every command writes the same files and the same bytes as before. The limit for wrong verdicts has a
proof, but no outside specialist has checked it yet. [One live test](../bench/random_order/live/README.md)
of the rule, with one model and one project, met all pass marks that we had fixed before. It cannot show
the 2.5% itself. See [record 0052](design/0052-random-order-rule.md).

- The rule has its own formats: the rule file `arci-change/10`, the decision record
  `arci-change-decision/10` and the JSON report `arci-change-report/12`, or `arci-change-report/13` for a
  continued campaign. The earlier formats are unchanged.
- ARCI 3.15.0 and earlier refuse an `arci-change/10` rule file and a campaign of this rule with exit 3.
- With this rule, `--max-rounds` goes from 6 to 40 and the default is 40. No PASS or BLOCK comes before
  round 6. It takes at most 400 tasks.
- Each campaign of this rule draws its own launch order. So two campaigns with the same settings have
  different rule digests and different orders. Use a rule file for one comparison: with the same file
  again, there is no new draw.
- `arci plan change --pilot` refuses a campaign of this rule.
- The input `rule` of the GitHub Action also takes `random-order`.

## 3.15.0

Release record: [0051](design/0051-v3.15.0-release.md).

`arci check-change`, `arci verdict` and the Markdown of `arci change-report` print a warning if a
launch that helped the verdict passed far fewer tasks than the best round of its version, or if the
verdict is PASS and the old version never passed a task, with at least 5 fails in each round. No rule,
stored record, JSON report or exit status changes. Campaigns made before still verify. A cancel while
ARCI looks for warnings now ends the campaign without a verdict. See [record 0050](design/0050-low-launches.md).

`arci check-change` has a new experimental rule, `--rule case-history`. It is opt-in and never the
default. Without it, every command writes the same files and the same bytes as before, apart from the
warning above. See [record 0049](design/0049-case-history-rule.md).

- The rule has its own formats: the rule file `arci-change/9`, the decision record
  `arci-change-decision/9` and the JSON report `arci-change-report/10`, or `arci-change-report/11` for a
  continued campaign. The earlier formats are unchanged.
- ARCI 3.14.0 and earlier refuse an `arci-change/9` rule file and a campaign of this rule with exit 3.
- With this rule, `--max-rounds` goes from 6 to 40 and the default is 40. No PASS or BLOCK comes before
  round 6.
- `arci plan change --pilot` refuses a campaign of this rule.
- The input `rule` of the GitHub Action also takes `case-history`.

## 3.14.0

Release record: [0048](design/0048-v3.14.0-release.md).

`arci check-change` can continue a campaign that stopped on its budget. See
[record 0046](design/0046-continue-a-campaign.md). No rule, threshold, error limit or exit status
changes.

- New options: `--pause-after N` and `--resume DIR`. A continued campaign adds `continued.json` and
  `earlier-NNN/` to its directory, and its JSON report is `arci-change-report/8`, or
  `arci-change-report/9` for the interval rule. ARCI 3.13.0 and earlier refuse such a directory.
- After BLOCK or INCONCLUSIVE, and after a PASS with flagged tasks, a campaign prints a few lines
  after the pass counts that say what to do next: the tasks to look at, how to continue, that the
  cap was reached, or that no round was evaluated. They are on stdout, in `verdict.txt` and in the
  `arci change-report` Markdown.
  They are printed, not sealed. A campaign that is not continued keeps every other file, except the
  size and digest of `verdict.txt` in `manifest.json`, and its JSON report.
- `dirty` in `provenance.json` no longer counts untracked files in `arci-changes/`, where ARCI itself
  writes campaigns.
- Campaigns of earlier releases still verify. One made by 3.5.0 or later that stopped on a budget
  after at least one evaluated round can be continued. The names `continued.json` and `earlier-`
  with a number are now reserved at the top of a campaign directory. A campaign of any release
  that has a `manifest.json` and whose own command left a file under such a name no longer verifies.

`arci check-change` can compare your files with the commit where your branch left another one. See
[record 0047](design/0047-check-against-a-branch.md). No rule, threshold or error limit changes. The
form with `--baseline` and `--candidate` gives the same verdicts and records. The last three points
below apply to it too.

- New options: `--against REF`, `--command COMMAND`, `--tests PATH` and `--copy PATH`.
- Such a campaign has the object `against` in `plan.json` and in `provenance.json`, and `baseline` and
  `candidate` are `null` in its `plan.json`. `arci change-report` shows the two commits. It is a sealed
  campaign with `manifest.json`, as with `--provenance`. `--pause-after` and `--resume` refuse it.
- A closed terminal or a lost connection (SIGHUP) now stops the running launch of a sealed campaign,
  and there is no verdict. The campaign is recorded as cancelled and the exit status is 129. Under
  `nohup` the signal is still ignored.
- ARCI puts a `.gitignore` into an `arci-changes/` folder that it makes itself, without `--out-dir`.
- In the script of `sh -c`, the path that takes the place of `{out}` gets quotes if it holds a space or
  another special character, `{out}` stands once in the script, as an argument or behind `>` and not
  behind `NAME=`, the script uses no variable, it is certain that no quote is open there, and no option
  stands right before the name of the shell, as in `uv run --frozen sh -c`. In all other cases the path
  goes in as before. If such a path holds a special character and the command leaves no results, the
  message "missing results file" or "exit N" has a hint about quotes, but not after such an option.

`arci compare`, `arci plan change` and `arci --help` word some lines more clearly. For `arci compare`
some of these lines are also in `sentences` of the `--json` file. Its answers, ranges and exit
statuses stay the same.

## 3.13.0

Release record: [0045](design/0045-v3.13.0-release.md).

3.13.0 adds the command `arci compare` and its record format `arci-compare/1`, written by `--json`.
Fields may be added to `arci-compare/1`. Its answers are better, worse and cannot tell. They are not
verdicts. `cannot tell` exits 0, unless `--require-complete` finds a planned run without a grade. See [record 0044](design/0044-compare-saved-results.md).

`arci convert --from claude-plugin-eval` reads files that it refused before: a run that crashed
before Claude answered is now an `error` row. `arci check-change` still refuses them. See
[record 0043](design/0043-crashed-plugin-evals.md). `arci` without a command prints a list of
commands instead of an error, still with exit 3, and `arci --version` is new.

Every other command, output, stored record and exit status is as in 3.12.0.

## 3.12.0

Release record: [0042](design/0042-v3.12.0-release.md).

This change adds printed output and changes no rule, stored record or exit status. See
[record 0041](design/0041-crash-warning.md).

When a round that a verdict used holds failures that ended in an exception instead of a failed
check, ARCI prints a warning of five lines. It appears after the report of `arci verdict`, on
`arci check-change` stdout and in `verdict.txt`, as a paragraph in the Markdown of `arci verdict`
and `arci change-report`, and in its own form in `arci check-judge`. In a promptfoo comparison
a failed row counts when every assertion behind the failure is a judge that gave no grade or a
JavaScript assertion that threw. Rows made with `arci convert --from promptfoo` do not show it,
so `arci convert` prints a notice instead and `arci verdict` cannot warn. Those rows keep their bytes.
Only `arci check-judge` prints the warning for ERROR. If ARCI cannot look for such failures,
`arci verdict` and `arci check-change` say so in one line, unless the verdict is ERROR. When it finds none, the output is as in
3.11.0 apart from version numbers. A JUnit `<failure>` is still `fail`. Campaigns made by 3.11.0 and earlier
still verify with the same exit status and JSON report.

## 3.11.0

[Release record 0040](design/0040-v3.11.0-release.md) adds [local audit diagnostics](recipes/audit.md). The existing check-change defaults, error limits and exit meanings are unchanged. The [experimental launch ledger](recipes/launch-ledger.md) and [research shadow](recipes/low-disagreement-shadow.md) require explicit opt-in. The shadow cannot qualify or promote a change.

## 3.10.0

Release record: [0039](design/0039-v3.10.0-release.md).

This change adds printed output and changes no rule, record format or exit status. See
[record 0038](design/0038-per-task-warning.md).

After every check-change verdict that evaluated at least one round, a few printed lines list
the tasks that got worse on their own, checked across all registered tasks at a false
discovery rate of at most 1 in 40, or say `None flagged.`; they also give the losses one task
alone needs to be flagged, the rounds evaluated and, for a shorter run, that it could flag no
task or the smallest group it could flag together. On `arci check-change` stdout and in
`verdict.txt` they follow the tasks lost in two or more rounds, for every rule, including a
campaign without options. `arci verdict` prints them before the conditions when it replays
an `arci-change/2` or `arci-change/3` rule; on `arci-outcomes/1` rules it is unchanged. The
`arci change-report` Markdown, which is also the Action's job summary, gains a section
`### Tasks that got worse on their own` after the tasks lost in two or more rounds. Nothing
is printed for ERROR or when no round was evaluated.

Nothing stored changes: no sealed reason, decision record, rule digest, manifest, plan, JSON
report field or exit status. A campaign without options no longer prints the bytes of 3.9.0:
stdout and `verdict.txt` gain these lines, and every other file keeps its bytes. Campaigns
made by 3.9.0 and earlier keep their own transcript, without the lines, and still verify with
`arci change-report` with the same exit status and JSON report.

## 3.9.0

3.9.0 changes printed output and no rule, record format or exit status. See
[record 0037](design/0037-v3.9.0-release.md).

Every check-change verdict gains one printed line directly under its `VERDICT:` line:
`This covers the N tasks you gave. Behaviour that no task tests is not covered.` (`1 task`
for one task). It appears on `arci check-change` stdout and in `verdict.txt` for every rule,
in `arci verdict` when it replays an `arci-change/2` or `arci-change/3` rule, and as its own
paragraph after the verdict heading of the `arci change-report` Markdown. It is not printed
for ERROR, when no round was evaluated, or when there is no rule.

The line is presentation. No sealed reason, decision record, rule digest, manifest, plan,
JSON report or exit status changes. Campaigns made before this change keep their own
transcript, without the line, and still verify with `arci change-report` with the same exit
status. A campaign without options no longer prints the same bytes as 3.0.0: stdout and
`verdict.txt` gain this line, and every other file keeps its bytes. `arci verdict` on
`arci-outcomes/1` rules is unchanged. See [record 0036](design/0036-verdict-scope-line.md).

## 3.8.1

3.8.1 changes documentation and no behaviour. Commands, outputs and file formats are those of
3.8.0. See [record 0035](design/0035-v3.8.1-release.md).

## 3.8.0

3.8.0 adds the opt-in interval rule, `arci check-change --rule interval`. Without `--rule`,
`check-change`, `arci verdict`, `arci change-report` and `arci plan change` behave as in
3.7.0, and the default rule is unchanged. The rule has its own formats: the rule file
`arci-change/3`, the decision record `arci-change-decision/3`, the JSON report
`arci-change-report/2` and the planner output `arci.plan.change.v3`. The earlier formats are
unchanged. ARCI 3.7.0 and earlier refuse an `arci-change/3` rule file with exit 3. From 3.8.0
an invalid one is refused with a different message, still with exit 3.

3.8.0 also adds `inspect` to `arci convert --from` (reader `inspect/1`) and the launcher
module `arci.inspect_launch`. `arci verdict` and `arci verdict-rule` read Inspect JSON logs as
before and still refuse `.eval`. See [record 0034](design/0034-v3.8.0-release.md).
