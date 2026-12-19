# Replaying archived outcomes offline

A shallow or single-branch checkout can lack Gate-2 commit `9b4f9a0`. The Slack
grid test calls `night_eval_cells.cells`, `v21_compare.jobs` and `centered_dev.panels`.
That reaches [the original Gate-2 loader](../../bench/tuned_history.py), which reads
the exact commit with `git cat-file --batch`. A missing `HASHES.sha256` stops
reconstruction before calibration or scoring. The validator's two-phase check
reaches the same loader.

## Run from the checkout root

Use a Git checkout with Python 3.11+ and the standard library's LZMA support.
Verification uses Git locally and requires no installed ARCI or test packages.

```sh
python -B -m research.custody
```

Run the unchanged 1,084-setting grid test in the usual project environment.
For PowerShell set `$env:PYTHONPATH="src;."` and use the environment's Python.

```sh
PYTHONPATH=src:. .venv/bin/python -B -m research.custody --test
```

In the [registered numerical environment](../../bench/centered_environment.json),
with pytest installed and `src` and the repository root on `PYTHONPATH`, run
`python -B -m research.custody --validator`. This runs both the grid test and
`test_reconstruct_both_phases`. Missing agentstats is an error. Existing
registration, runtime, data and source checks still apply. The launcher sets
OpenBLAS, OMP and MKL thread counts to one for the child process.

Each run checks [the transport hashes](SHA256SUMS) against the constants in
[the verifier](__init__.py) before decompressing the archives. It checks the
ordered file list and three data manifests, creates loose objects in a fresh
temporary directory, and reads each archived path back through Git. Child
processes use that directory exclusively. Alternate object stores, object
replacement, lazy fetching and Git transports are disabled. No archive path
is extracted to disk. Exiting the context removes the directory. No local
refs, index, configuration or checkout objects change.

For other historical readers, use `with research.custody.restored() as env:`
and pass `env=env` to the child process that calls the original reader. This is
a partial object store. Commands that need the checkout's HEAD or unrelated
history should run in the original environment.

## Scope and provenance

- [Gate-2 at 9b4f9a0](https://github.com/ajaysurya1221/agent-reliability-ci/tree/9b4f9a02660aadc02500aa3897efb6c45c7c1663/plan/exec/v2/study/gate-2)
  supplies the 519 files pinned by `tuned_history.DIGEST` and 448 files pinned
  by [`real_changes.CHANGE_DIGEST`](../../bench/real_changes.py). These cover
  32 completed rounds, with the registration, suite IDs, configurations, state
  and both investigators' round lists. The commit and required ancestor trees
  under `_git/` let Git resolve the original commit and paths. Pilots, harness
  code, unrelated blobs and parent commits are omitted.
- [Note-0 at 3a63511](https://github.com/ajaysurya1221/agent-reliability-ci/tree/3a63511d95a298be13745b72e740257b1135ee90/plan/exec/v2/study/note-0/evidence)
  supplies 32 files rooted at evidence tree `6345ee967b26b06cb9dccb97940b9b5a4a111945`.
  They include the study log with the failed admission, both rules and verdicts,
  discovery and scored snapshots, seven prefix decisions, and the blind recount
  grades and report. The [custody tests](../../tests/unit/audit_custody/test_custody.py)
  reconcile all 256 snapshot rows including discovery and check the prefix links,
  including the two errored pairs. The [original report](../../plan/exec/v2/study/RESULT-note-0.md)
  records BLOCK in round 1 and CONTROL PASS in round 6. Author metadata, raw
  requests and responses, environment records and executable scripts are omitted.
  Independent regrading from raw model output still requires the original receipts.

These records preserve historical evidence only. Replaying them generates no
fresh draws and grants no qualification, deployment or live authorization.

## Independent source comparison

A full clone already containing both public commits can run
`python -B -m research.custody --compare` offline. It checks the Note-0
commit-to-tree link, reads the allowlisted bytes from Git and reconstructs
both archives in memory for exact comparison. The canonical encoder uses
lexicographically sorted USTAR members, zero timestamps and IDs, mode 0644
and XZ preset 5. Different compression library versions may produce different
transport bytes. The source comparison checks every member before comparing
compressed bytes. The data manifests hash sorted lines of the form
`<sha256>  <relative path>\n` with UTF-8 and LF. The ordinary shallow-checkout
verification uses the archived bytes and requires no encoder match.

## Replaying 3.10.0 source registrations from 3.11.0

The release changes the package version. Historical registrations include the literal bytes of `src/arci/__init__.py`. Running historical checks directly against a different initializer correctly rejects the mismatch. Keep all recorded hashes and original readers intact.

From a full checkout with the project environment active, use `python -B -m research.custody.registered --suite` for the full CI suite. The runner first executes the seven historical test modules listed in [registered.py](registered.py) in a temporary directory. It runs all remaining tests on the actual release source. Both steps must pass. A bare `pytest` invocation does not perform the historical reconstruction.

For a manual replay choose a new directory outside the checkout. Run `python -B -m research.custody.registered --stage /path/to/new-directory`, enter it and set `PYTHONPATH=src:.` (`src;.` on Windows). Use the registered numerical environment for any study that requires it. The staging command preserves the current research inputs, including unexpected files, and gives Git read access to the original object store for historical reads. It accepts the initializer if reversing its single 3.11.0 version literal reproduces the exact registered SHA-256 after normalizing line endings. Missing or altered inputs must still fail. Never build a package from this directory.

The `--test` and `--validator` archive commands above create their own temporary source views and supply a separate isolated Git object store. They still work without the original side branches.
