# Paired simulation

Run from the repository root. Local commands need the ARCI environment. The
separate validator interpreter needs agentstats 0.14.0 and its statistics
dependencies. Only the `agentstats` subcommand imports that package. There are
no model calls or network requests. Every output path must be new.

## Development

The following PowerShell commands use 500 synthetic campaigns per scenario.
Omit `--reps` only for a full-sized study. The 12 primary scenarios then total
560,000 campaigns, with 100,000 at each margin and 20,000 in each power cell.

```powershell
$localPy = ".venv/Scripts/python.exe"
$validatorPy = ".venv/validator/Scripts/python.exe"
& $localPy -m bench.tuned run --out runs/dev --stage dev --grid primary --policies v1,v3,A,B,C --caps 8,9,10,11,12,14,16,20 --jobs 5 --reps 500
& $validatorPy -m bench.tuned agentstats --input runs/dev --out runs/dev-validator --jobs 5 --verify-full 1
& $localPy -m bench.tuned compare --input runs/dev --external runs/dev-validator --out runs/dev-results.json
& $localPy -m bench.tuned select --input runs/dev --policy C --out runs/dev-C.json
```

The external worker passes each fresh baseline and candidate to the installed
curated `no_regression` gate once at K=10. It skips the unused reliability
bootstrap table. `--verify-full 1` checks the decision and complete gate rows
against one unmodified invocation per scenario and procedure. The optional
`--followups` outputs are separate experiments. A rerun adds three runs after
the first three, plus-one starts at two, and the advice policy starts at three.

Each stream uses SHA-256 over a version, stage, scenario and replicate index.
A longer cap reuses the same prefix. A manifest binds the compressed files to
their hashes. Every response has to match the index and hash of the entire draw.
For an additional method on the same draws, `compare --paired-source runs/dev`
checks the original validator manifest, identical draw jobs and per-row hashes.
This alternative comparison always stays descriptive.

## Independent check

Selection maximizes the average of PASS under no change and BLOCK at twice the
margin, breaking ties toward smaller caps. Both mean launch counts must be at
most 20, with a maximum of 20 paired rounds plus one discovery launch. A
missing feasible cell prevents confirmation. A/B/C are separate candidates.
Choose one policy and freeze the lock before inspecting independent data.

```powershell
& $localPy -m bench.tuned run --out runs/confirm --stage confirm --dev runs/dev --lock runs/dev-C.json --jobs 5
& $validatorPy -m bench.tuned agentstats --input runs/confirm --out runs/confirm-validator --jobs 5 --verify-full 1
& $localPy -m bench.tuned compare --input runs/confirm --external runs/confirm-validator --out runs/confirm-results.json
```

The primary check verifies the development selection, saves the lock and hashes,
and uses disjoint streams. Each endpoint needs at least a two-point average gain
over fresh agentstats, positive simultaneous 95% lower bounds and no individual
cell worse by more than three points. The lower bounds use paired Hoeffding
inequalities with a Bonferroni correction over the two endpoints. Boundary
costs are reported separately. Eight one-sided Wilson upper bounds with
Bonferroni correction provide an approximate 95% simultaneous diagnostic at
the boundary. An upper bound above 2.5% prevents a positive result. Empirical
calibration cannot establish anytime validity.

## Historical scenarios and costs

`--grid reference` reconstructs the 97 scenarios from the December study.
Its full sample count is 704,000. Select subsets with repeated `--family`
options such as `--family core --family margin5`. The generator implements the
reported distributions and adopts explicit reconstruction choices for details
such as integer rounding of task counts, endpoint-inclusive linear spacing,
and probability-proportional loss. The original random draws were unavailable.
Read `worlds.py` for the construction and the half-point loss encoding.

The historical v1 and v3 caps follow the report. For large suites the tuned
methods default to K=10. The committed comparison uses five stored baseline
runs, charging only candidate launches. The fresh comparison charges 2K and
ARCI charges 1 + 2R. A v3 BLOCK uses the lower margin, 0.5 points below the
PASS margin. At a single-margin boundary, both directions count as wrong.

The core and five-point guardrails compare a policy to v1 at identical
registered caps. They also estimate power at the lower observed mean cost by
mixing adjacent earlier stopping times on the more expensive path. Stakes stay
fixed to their original plan, and crossings after the early stop contribute
zero. This exploratory calculation can penalize slow policies sharply and is
reported separately from actual equal-cap outcomes.

Use `--grid reference --family shock --policies round-old,round,round-adaptive`
for the round-unit pilot. Its adaptive policy uses prior round squared
displacement to choose a rational stake. This differs from the historical
prototype. Pair-unit rates on shock draws are stress diagnostics only.
The benchmark reconstructs the scenario grid and selected procedures. It
does not recreate every historical single-look horizon or prototype.
