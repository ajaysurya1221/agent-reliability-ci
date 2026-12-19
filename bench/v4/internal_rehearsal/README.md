# Internal rehearsal

These fixtures test what happens when an attempt fails, a launch consumes
credit or a bill must be reconciled. They cannot estimate real agent quality.
They create no registration, beacon, operator authorization or release decision.
All keys belong to a single disposable test process. **Independent confirmation
and real-agent qualification remain outstanding.**

## Reproduce offline

Use the locked Linux validator environment in
[low-research.yml](../../../.github/workflows/low-research.yml) with its
thread limits. The commands below start after dependency and wheel installation.
Run from the repository root. Use a separate POSIX interpreter with the
shadow wheel installed for the last command.

```sh
export PYTHONPATH=src:. OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python -B -m bench.v4.internal_rehearsal.confirmation
python -B -m bench.v4.internal_rehearsal.capacity
python -B -m bench.v4.internal_rehearsal.history
python -B -m bench.v4.internal_rehearsal.external
python -B -m bench.v4.internal_rehearsal.generated --wheel-python "$RUNTIME_PYTHON" --wheel "$WHEEL"
python -B -m pytest -q -o addopts= -p no:cacheprovider tests/unit/v4/test_internal_*.py
```

Each command uses temporary storage. No API key, remote agent, provider
invoice or real scheduler index is required. Use zero live requests and zero
paid infrastructure. Do not copy these records into a study directory.

## What to inspect

- **Confirmation** exercises 14 boundary cases, interruption after writing,
  byte-for-byte recovery and rejection by the real admission parser.
  An exactness veto is distinct from corrupted evidence. See
  [the recovery rules](../assurance97/README.md).
- **Capacity** checks the 13,344-shard layout with one engineering shard per
  cohort, regenerates each twice, runs 1,152 scalar comparisons and measures
  a wide projection. Extrapolated serial hours omit full I/O, reporting and
  custody overhead. They are machine-specific and cannot certify a deadline.
- **History** exercises 1,000 synthetic changes, isolated controls in both
  directions, a canary and the maximum over consecutive campaign windows.
  An optional local inventory needs all four options from `history --help`.
  Missing objects remain missing. Inventory does not execute upstream code.
- **External** uses 48 controls and 16 artificial substitutes for natural
  campaigns. Inspect all reference intervals, including unresolved cases.
  The billing records use invented prices and usage. Reconciliation verifies
  arithmetic only, including refunds, taxes, failures and incomplete prefixes.
- **Generated** starts at genesis, checks checkpoints at 64 and 80 campaigns
  and replays the installed wheel's local subprocess results. Real admission
  must reject these fixtures. No synthetic result may authorize dispatch.

For an independent code review, reproduce the fixtures in a clean checkout,
try to break interruption recovery and admission, and report the first
divergent record, input and command. A code review cannot substitute for the
[operator and qualification protocol](../QUALIFICATION.md).
