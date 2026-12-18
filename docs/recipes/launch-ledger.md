# Use one launch budget across campaigns

**Experimental.** This feature is opt-in for the local `check-change` command.
Keep enforcement off production traffic until the [rollout checks](#rollout-checks) pass. The
hosted Action and the default command do not share a ledger.

Use **one trusted, persistent POSIX runner** for each stream. The scheduler
must serialize every campaign in the stream. Before admission, bind one
opaque ID to the immutable change under review and its registered comparison.
Keep that binding across worker restarts and cancellations. Reject duplicate
submissions of the same change even if they carry a fresh build number.
Never cancel a run to obtain a fresh statistical test. Do not let the evaluated
command or an untrusted checkout control the state directory, the scheduler
or the receipt archive. If they share write
access, use this only with trusted commands. Do not put a ledger on a network
filesystem, in a cache, in the checkout or in the campaign output directory.

## Initialize once

Use a private local directory on storage that supports SQLite locking, durable
syncs and atomic rename. Preserve both the database and its `.owner` file.
Reserve their filenames and all SQLite sidecars for this stream. Keep evidence
on a separate path. ARCI rejects output paths that would occupy a database,
its owner or a SQLite journal, WAL or shared memory file. Do not run
initialization as a fallback when status fails.

```sh
umask 077
mkdir -p "$HOME/.local/state/arci"
ledger="$HOME/.local/state/arci/service.sqlite"
arci ledger init --ledger "$ledger"
```

Save the returned stream ID and initial head outside the runner. Before each
new campaign compare the latest independently archived stream, count and head
to `arci ledger verify`. Keep every receipt in sequence in an append-only
archive. Require its stream ID and previous digest to match the prior head,
and advance the external count and head before admitting the next change.
Local hashes detect inconsistent edits. They cannot detect restoration of a consistent older
copy or a rewrite of the entire chain. A mismatch, missing file or unsupported
storage must stop the stream.

## Run a campaign

Use the same two commands and registered horizon as in the
[pytest example](check-change.md#a-pytest-example). Use a fresh output path.
The ID must begin with an ASCII letter or digit and may contain letters,
digits, underscores, periods and hyphens, up to 128 characters. A consumed ID
cannot be reused. Keep your scheduler's mapping to the hashed IDs private.

```sh
arci check-change \
  --baseline 'env AGENT_PROMPT=prompts/old.txt python -m pytest tests/agent --junitxml={out}' \
  --candidate 'env AGENT_PROMPT=prompts/new.txt python -m pytest tests/agent --junitxml={out}' \
  --max-rounds 20 --out-dir prompt-comparison-017 \
  --ledger "$ledger" --campaign-id build-017
```

Treat PASS, BLOCK, INCONCLUSIVE and ERROR as exit codes 0, 1, 2 and 3. A
signal may instead return 128 plus the signal number. Require a matching
settled receipt, manifest digest, verified evidence and exit status before
acting on a decision. A printed receipt begins with `Launch ledger receipt: `.
Archive it even for an inconclusive outcome. Do not rely on a verdict string
found in logs. Reject missing or contradictory evidence.

The command uses version 2 campaign artifacts. It stages evidence privately,
checks the manifest and replays decisions before settlement, then publishes
the directory. The ledger flags must be used together. Example, plan-only
and same-command diagnostic modes cannot enroll. The ledger has no effect
on the statistical horizon or crossing thresholds. Existing launch, time
and cost limits may still stop the campaign earlier. The statistical rule
may need more rounds than the available launch credit allows.

### Check small suites

After discovery and before the first scored launch, ARCI warns on stderr if
the available whole rounds cannot reach PASS even with all gains, or if
they could reach PASS with gains but cannot do so with all ties. The warning
also appears in the sealed transcript. It never aborts a campaign or changes
its verdict. A regression can still trigger BLOCK if enough rounds fit.

For example, under the default pair rule with margin 1/10, five tasks that
always pass on both versions need 16 rounds, or 33 launches including
discovery. Starting empty, a stream that always uses the full available
whole rounds alternates between 19 and 21 launches. These suites can stay
INCONCLUSIVE indefinitely. Inspect the registered plan before opting in.
Use the ledger only where the available credit suits the intended workload.
Never reset credit or retry a change after seeing an inconclusive result.

## What gets charged

One discovery attempt and two attempts per evaluated pair count. A launch
means one attempt to start the outer command. Worker retries, tool calls,
tokens and dollars inside that command are outside this guarantee. ARCI
persists each debit before dispatch. A failed spawn or interrupted pair can
leave an odd or even charge. When a further pair cannot fit, an undecided
campaign ends INCONCLUSIVE. A decision on the last admitted round stands.

A stream starts at zero and holds at most 60 credits. Given opening credit
`a`, freeze the ceiling at `1 + 2 * min(20, (19 + a) // 2)` before discovery,
then apply a smaller user launch limit if present. Zero credit allows 19
launches. One credit allows 21. At least 21 credits allow 41. For example,
using 9 launches on the first successful campaign leaves 11 credits, enough
for 31 launches on the next one.

For a verified PASS, BLOCK or INCONCLUSIVE with an evaluated pair, closing
credit is `min(60, a + 20 - charged)`. For errors, cancellation, discovery
alone and forfeitures, replace 60 with `a` so no credit is earned. These
rules imply `charged <= 20 + opening - closing`. Summing cancels all interior
balances. Every prefix from empty costs at most `20K` launches and every
consecutive window of K admitted campaigns costs at most **20K + 60**, with
a separate ceiling of 41 per campaign. This requires one never-restored ledger
on one trusted persistent runner, with serial accounting of every outer attempt.
Count all admissions, including failed ones. A selected subgroup can average
more than 20.

This limit holds regardless of the outcome sequence. For a given campaign
the budget can remove later opportunities to cross, never add a crossing.
The original anytime error guarantees require the campaign assumptions to
hold conditional on prior history. They do not jointly control repeated
campaigns or retries after seeing a verdict. Spending less can reduce power.

## Interruptions and recovery

```sh
arci ledger status --ledger "$ledger"
arci ledger verify --ledger "$ledger"
```

Status includes the remaining balance, count, head, maximum window excess
and any pending campaign digest. Verification checks the chain and all
windows and refuses unresolved reservations. The scheduler must reconcile
receipts against its own log. A failed output write after settlement cannot
undo a debit. If no receipt arrived, pause and inspect the last admission.
For a settled campaign, retrieve the receipt without launching anything.

```sh
arci ledger receipt --ledger "$ledger" --campaign-id build-017
```

This read-only command prints the settled receipt as JSON after auditing
the chain. A missing or pending ID returns exit 3. Match the previous digest,
sequence and stream to the external archive before recording a missing
settlement. A receipt proves neither successful publication nor a valid
decision on its own. If publication failed, keep the debit, quarantine any
private evidence and withhold the verdict. Do not resubmit the change.

A live owner blocks new writers and recovery. After a crash stop the entire
worker tree, check scheduler history and identify the exact unresolved ID.
Only then run the following once, substituting that ID.

```sh
arci ledger recover --ledger "$ledger" --campaign-id build-017
arci ledger verify --ledger "$ledger"
```

Recovery forfeits the entire reserved limit. It never restores credit from
unverified evidence. Archive the recovery receipt and verified head. Keep
any `.arci-pending-*` directories private. Never publish them as decisions.
If the files are corrupt, the owner cannot be reconciled, or the expected
head is uncertain, halt admission. Do not reset, restore, branch, skip IDs,
or silently retry without the ledger to continue the same budget.

## Rollout checks

1. Review the storage and runner separately. Require the frozen checks,
   full CI and POSIX fault tests on the intended merge revision. Rehearse
   termination, exclusive recovery, a failed write and receipt reconciliation
   on the target filesystem before using it.
2. Start a prospective, non-gating shadow study on one real ordered stream.
   Record every ordinary `check-change --provenance` campaign from a fixed
   starting point, including errors. Fix the number of campaigns in advance.
   Keep the statistical horizon. Omit the ledger and outer launch, elapsed
   time and dollar caps. Before inspecting
   results, pin the scheduler's complete index and each manifest digest in an
   independent archive. Follow the [private index format](../../bench/ledger_shadow.py).
3. From the matching checkout with the package installed, run
   `python -B -m bench.ledger_shadow PRIVATE_INDEX.json --index-sha256 SHA256`.
   The reader makes no model calls. Exit 3 means invalid evidence and exit 4
   means a missed gate. Require at least 1,000 consecutive campaigns, 100
   decisive reference outcomes, at least 95% retention of those decisions,
   at most 1% lost decisions among all campaigns and no budget violations.
   Both loss thresholds must also pass the reader's fixed, one-sided tests
   at 95% joint confidence. These tests cover conditional risks along the
   enrolled chronology. They allow dependence between successive campaigns.
   At 1,000 campaigns with 100 decisive references, even one miss fails.
   Report failures without extending the stream. Inspect cold starts, errors
   and subgroup losses. Retention measures agreement with the released rule.
   Independent statistical qualification and comparison to known truth
   remain separate requirements.
4. Only after independent review, enable a small separate non-gating stream
   on that runner. Check every dispatch against the debit journal and every
   published decision against its receipt. Stop on accounting divergence,
   an orphan, an unverifiable decision, unexpected loss or a broken trust
   assumption. Pause enrollment before rollback and preserve the entire ledger.
   Resume the budget only from the verified head. Keep the default off and
   qualify research rules separately.
