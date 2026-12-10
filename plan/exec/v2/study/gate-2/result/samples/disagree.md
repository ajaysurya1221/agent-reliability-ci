# Gate-2: the two counting programs disagree; no result is reported

Counted on 11 December 2026.

> **Made-up records.** This page was written from made-up records, to test its wording. It is not a result of the study.

The count was run by two programs, `gate-2/analyze.py` and `gate-2/b/recount.py`. The registration says their output files must be equal byte for byte. **They are not.** The registration fixes what follows: no result is reported from either program. The difference and its cause are published. Part 2 of the registration decides which program is wrong, only that program is corrected, and both are run again. If part 2 is silent on the point, that is reported as a gap in the registration, and both readings are shown.

This page therefore gives no outcome of any criterion and no number from either output.

## The difference

These output files differ between the two programs: `counts.jsonl` and `summary.jsonl`. The other files of the nine are equal. The orchestrator compared them with `cmp` and entered this by hand.

## Its cause

As the orchestrator recorded it: Example entry: not yet known. The first differing line is line 14 of the counts file; both programs are being read against part 2.

## Deviations and incidents

### Recorded by the orchestrator for this collection and count

None recorded.

### Found by this program in its inputs

Nothing found.

## Data and reproduction

- Registration: [part 1, collection](PREREGISTRATION-gate-2.md) and [part 2, analysis](PREREGISTRATION-gate-2-part-2.md). Receipts of both pushes: [gate-2/RECEIPT.md](gate-2/RECEIPT.md).
- The two hash lists: [gate-2/HASHES.sha256](gate-2/HASHES.sha256) for part 1, the runner, its settings and the pilots, and [gate-2/HASHES-part-2.sha256](gate-2/HASHES-part-2.sha256) for part 2, both counting programs, the table writer, their tests and the simulations.
- Row files: on the branch `study/gate-2`, under `plan/exec/v2/study/gate-2/data/`. Each round has a folder `round-NN/` with, for every configuration, `<id>.jsonl` (one row per task with its outcome) and `<id>.meta.json`. `gate-2/data/state.json` holds the `done` list. The rows of every round are published, including rounds that do not count. The four pilot rounds are in `pilot/`, `pilot-2/`, `pilot-3/` and `pilot-4/` and are not part of any count.
- Programs: [gate-2/analyze.py](gate-2/analyze.py); the independent recount [gate-2/b/recount.py](gate-2/b/recount.py); the tables [gate-2/report.py](gate-2/report.py).
- The count ran on 11 December 2026, on a checkout of commit `0123456789abcdef0123456789abcdef01234567` of the branch `study/gate-2`, with Python 3.13.18 (entered by hand; not registered). Part 2 says the count is run on a clean checkout of the commit of the last round's push.
- Outputs: the files the first program wrote are in [gate-2/a/](gate-2/a/), those of the second in [gate-2/b/out/](gate-2/b/out/). They are published so that the difference can be checked. They are not a result.
- This page: the program and the facts file are in [gate-2/result/](gate-2/result/) as `result_page.py` and `facts.json`. The program was first pushed at commit `89abcdef0123456789abcdef0123456789abcdef` (entered by hand).

The commands of the count, from the root of a clone. `python` is Python 3.13.18 in an environment that has ARCI's own dependencies; `analyze.py` imports the rule from the checkout.

```
git fetch origin study/gate-2
git worktree add --detach gate-2-count 0123456789abcdef0123456789abcdef01234567
cd gate-2-count/plan/exec/v2/study
sha256sum -c gate-2/HASHES.sha256
sha256sum -c gate-2/HASHES-part-2.sha256
python gate-2/analyze.py --data gate-2/data --out /tmp/out-a
python gate-2/b/recount.py --data gate-2/data --out /tmp/out-b
for f in rounds runs campaigns counts forecast reference drift shuffles summary; do
  cmp /tmp/out-a/$f.jsonl /tmp/out-b/$f.jsonl
done
```

To write this page again, a checkout of the commit that holds this page is needed; the checkout above is that of the count, which is older. `FETCH_HEAD` is the head of the branch as fetched above. If the branch has moved on since this page was pushed, name the commit that holds this page in its place.

```
cd ../../../../..
git worktree add --detach gate-2-page FETCH_HEAD
cd gate-2-page/plan/exec/v2/study
python gate-2/result/result_page.py --facts gate-2/result/facts.json > /tmp/RESULT-gate-2.md
cmp /tmp/RESULT-gate-2.md RESULT-gate-2.md
```

SHA-256 of the files this page was written from:

| File | SHA-256 |
|---|---|
| `result_page.py` | `a776312d07bb245891ccd09de3c1d0dd61489555e9290fefd12a0c82e44a7363` |
| `facts.json` | `c99c367a5356ccb70b9ca1bd2af4df810fbb5aeba4cf50fb6362c15451a5fa3d` |
