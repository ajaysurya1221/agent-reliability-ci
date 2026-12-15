# Qualification for a future opt-in Centered release

**Current decision — research only.** This is a proposed future protocol.
The [development record](CENTERED_REVIEW.md) is ineligible for confirmation.
A local hash cannot certify external custody or chronology.

## Independent confirmation

1. Have an independent custodian identify three disjoint panels with new
   agents, new tasks and new observation windows. Exclude development,
   diagnostic and pilot inventories. Require a stable grading contract,
   an unchanged comparison, at least 200 ordered tasks and 32 complete
   paired rounds per panel. Establish a lawful basis to use the grades.
   The first 200 tasks must cover distinct disagreement strata across the
   three panels, below 3.5%, 3.5% to below 5.5%, and at least 5.5%.
   Disclose these sampling conditions with any results.
2. Each panel must support the registered synthetic changes. In each first
   N tasks, require at least 6% of N always failing and 6% of N plus two
   always passing. Exclude ineligible panels before scoring. Use the
   custodian's original task order. Never reorder after opening grades.
3. Use [the strict study schema](centered_confirmation.py) through the
   [four-design runner](combined_qualification.py). The manifest
   contains `custodian`, an `exclusions` array and exactly three `panels`.
   Each panel contains `agent`, ordered `tasks`, ordered `rounds` and `labels`.
   Entries are lowercase SHA-256 strings. Use stable IDs in a common namespace
   across studies and SHA-256 of the exact UTF-8 identifier. Commit to each
   full binary grade array with SHA-256 of its bytes. Lay out unsigned bytes
   0 or 1 in round, arm, task order, baseline first, with no header. Keep
   files named `<labels digest>.bin` private. Use an independent review to
   detect reuse under aliases or new identifiers. Obtain a separate
   `inventory.json` containing a `reviewer` digest different from the
   custodian and the exact ordered `exclusions` array used in the study.
   Check the inventory against the independently reviewed file digest.
   Start with all the local hashes in `next_qualification.local_exclusions()`.
   These cover historical configurations and models, suite and CLINC
   tasks, round names and the public tasks from all three pilot versions.
   Add any external or otherwise unpublished development IDs. The local
   check can establish inclusion of known IDs only.
4. Run registration on the final clean checkout with the isolated validator.
   Lodge the output with a trusted external timestamp provider before opening
   the panels. The digest covers sources, actual candidate tables, panel
   commitments, method settings, workload count, error allocation and seed
   procedure. Verify the external receipt independently. Once registered,
   obtain a fresh unpredictable public seed with dated provenance.
5. The private anchor carries `registration`, `registered_at`,
   `timestamp_receipt`, `seed` and `seed_published`. Use SHA-256 hex strings
   and timezone-aware ISO dates. The timestamp receipt field is the hash of
   the actual receipt. Verify identities, dates and signatures separately.
   The program checks internal consistency and rejects a seed dated before
   or at registration, a future timestamp and reuse of the registration
   or timestamp digest as the seed. It cannot verify an external
   institution's signature.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m bench.combined_qualification study.json --inventory inventory.json --inventory-sha256 "$INVENTORY_SHA" --out protocol.json
python -m bench.combined_qualification study.json --inventory inventory.json --inventory-sha256 "$INVENTORY_SHA" --registration protocol.json --anchor anchor.json --labels private --out results.json --jobs 4
```

In PowerShell assign the three environment variables individually with
`$env:OPENBLAS_NUM_THREADS = '1'` and the corresponding other names.
Run from the repository root using the [validator instructions](CENTERED_REVIEW.md#reproduce-offline).
Use one to eight local workers. Workload seeds and output order are fixed
independently of the worker count. Keep the machine and validator environment
under external custody until the entire run has completed.
Any policy or scoring change consumes the panel set. Repeat with a new
external commitment and new panels. Never delete failed registrations.
The [four-design dispatcher](combined_policy.py) uses the updated
forecast for 100 tasks at two points. The [earlier follow-up](next_qualification.py)
and v2.1 runners remain available for their own registrations. Never
switch a registration between studies or use the same confirmation
panels to compare registrations. The four-design runner compares the
published protocol with the current inputs before opening the private
grade files. It verifies batch shapes, launch support, paired counts and ordered
draw identities before calculating the gates. An invalid study exits 3.
An executed study with a failed gate or without a four-endpoint K10
lead exits 2. Even exit 0 leaves independent review and all operational
requirements in force.

### Statistical gates

- Each of 484 cells has 850,000 paired draws. The 120 panel cells cover
  four designs and ten workloads per panel. The remaining cells cover
  ten independent disagreement levels at nine loss levels per design
  plus four heterogeneous boundary cells. Keep the original 20- and
  50-task archive as a separate regression check.
- Compare unchanged, balanced, diffuse, concentrated, two mixed and four
  intermittent variants separately. Require paired lower differences
  strictly above −1 percentage point versus K10, registered Centered and
  Centered at 20 rounds in every panel/design/shape. Count unresolved
  cases as misses. Report raw and capped Tango separately.
- Allocate one-sided family error 0.015 over 608 power contrasts. Subtract
  `sqrt(2 log(608/.015)/n)` from each paired advantage. Use four pooled
  endpoint bounds per comparator for K10 and raw Tango. A pooled lead
  does not imply superiority in every setting. Publish individual cells.
- Allocate 0.015 over 484 cost checks. Add
  `38 sqrt(log(484/.015)/(2n))` to each mean. Require the result at most
  20 launches in every cell and the observed maximum at most 41.
- Allocate 0.02 over 88 independent boundary tails. Apply the one-sided
  bounded-mean penalty to each direction and require the applicable
  1/40 or 1/72 and 1/50 limits. Review the exact proof, oracle, native
  integration, incident stresses, operational controls and panel
  provenance independently. Simulated tail checks cannot prove validity.
- Preserve the full report under external custody and reproduce it from
  raw input in a separate environment. Any disagreement blocks progression.
  Whole-round resampling on historical panels measures conditional power.
  Claims about clients require independently adjudicated actual changes.

## Live pilot

After all previous gates pass, use the [v3 protocol](PAIRED_PILOT.md).
Require reviewed public IDs, private coin and mask commitments, separate
quotas and isolated credentials, an audited external reservation broker
and evaluator, a fixed washout, measured dispatch times and native
timing and cancellation evidence. Never place secrets in the study,
reports, repository, CI artifacts or process arguments.

Verify one current funding source and an all-in worst-case price.
The four probes have a separate $2 cap. The 32,800 remaining calls have
an $18 cap, at most 548 microdollars each. Reserve the full wave before
dispatch. Charge pending tickets at the worst case. Stop on insufficient
funds, price surprises, leaks, incomplete waves, duplicate receipts,
skew, timeouts or missing grades. Keep partial evidence, with no automatic
retry. Request additional funding before any top-up.

Review the 800 clean calls independently by arm and design before opening
shock or control waves. Investigate any miss. A clean synthetic rehearsal
cannot satisfy the live review. Reconcile timing, attempts, connection
results and unique receipts again at replay, including signed records.
Require complete reconciliation and an adverse interference upper bound
below one percentage point for each arm. The bound assumes independent
control blocks. If independence is indefensible, withhold approval.
Shared-wave masks and candidate-only interventions are replay diagnostics.
Do not promote a synthetic, re-signed or self-attested receipt.

## Shadow and rollout

Collect actual, independently adjudicated changes after pilot review.
Use a fixed registration and a private ordered ledger. Feed strictly
validated [Campaign records](centered_readiness.py) to `monitor` in order.
Shadow results do not affect existing CI. Review every failure and publish
aggregate per-design cost, error, inconclusive and drift results.

Review an externally pinned JSONL ledger with one Campaign per line.
Record the exact `verdict` and independently adjudicated `loss_side`
relative to the margin. At equality, either declaration is a directional
error. Per design, report both error counts and their respective null
denominators, unresolved cases, operational errors, drift and mean cost.
Every 100 campaigns within a stage, check the cumulative mean for each
represented design. A failed check suspends enrollment permanently for
that registration, even when a later batch lowers the mean. Enforce the
41-launch cap, valid launch grid and incident checks at every record.
Review and expand only at a completed 100-campaign check.

Set `previous_ledger` and `approval_receipt` to null in shadow. In each
later stage, repeat the preceding review's `prefix_sha256` and a unique
digest of the independent approval for that prefix on every record.
The prefix digest covers the canonical JSON array of all earlier records.
The separate `--ledger-sha256` is over the exact bytes of the full JSONL
file. Verify signatures, approval dates, prefix coverage and the append-only
history independently before enrollment. Local consistency checks cannot
establish authorization.

```sh
python -m bench.centered_readiness --ledger ledger.jsonl --ledger-sha256 "$LEDGER_SHA" --registration "$PIN"
```

Exit 3 means suspend enrollment or correct invalid evidence. Exit 2
means the stage is incomplete or awaits independent review. Nobody can
enable production by submitting a local file.

Require 500 shadow campaigns across all four designs including unchanged
versions, regressions and mixed changes. An independent reviewer must
approve the evidence before a maintainer opens a separate feature release
PR targeting 3.11.0. Preserve old readers and the existing default.
Limit the opt-in preview to defensible deployments with the registered
dependence contract. Start internally, then expose 5%, 25% and 100% of
enrolled preview users. Require 100 campaigns covering the four designs
and manual sign-off at each stage. A clean monitor result requests review
only. It cannot grant approval.

Suspend enrollment and new campaigns on incidents, drift, evidence
failures, contract breaches, excess launch cost or a premature expansion.
Keep evidence and reader support. Reregister any changed inference method
and repeat qualification. A default change needs a separate decision.
