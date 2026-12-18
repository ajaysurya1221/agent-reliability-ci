# Independent exactness audit for Bellman with gate 5

Commit this procedure and its implementation in the signed addendum before
registration. The screened generator and confirmation protocol remain frozen.
The independent observer runs the check in a separately pinned validator
with one BLAS thread per worker, against the immutable 13,344-shard snapshot.
The observer first authenticates the lock, time witness, beacon, build, disk
custody and complete archive digest using the [archive witness](../reports/archive.py).
Compare with the full coordinator replay separately. None of these inputs may
be supplied solely by the builder.

```sh
python -B -m bench.v4.assurance97.exact \
  --snapshot "$SNAPSHOT" --lock "$LOCK" --registration "$REGISTRATION" \
  --round "$ROUND" --randomness "$RANDOMNESS" --tape-sha256 "$TAPE_SHA256" \
  --workers 4
```

Both paths must be absolute. Preserve stdout, stderr, exit status and all
evidence. Accept only a successful receipt signed by the independent observer.
Exit 4 indicates arithmetic divergence. It vetoes promotion even if the
coordinator passes. Exit 3 indicates invalid or unavailable evidence. A crash
or any other nonzero exit also prevents acceptance. Only a proven infrastructure
interruption permits recovery using the same lock and seed. Do not replace
shards, samples, registrations or beacons after a mismatch.

## Locked sampling rule

For each shard, rank the 10,000 zero-based indices by the SHA-256 of compact
ASCII JSON `["arci-bellman-5/observer-exact/1", seed, section, index, offset, i]`.
Here `seed` is the lowercase hex confirmation master seed, `index` is the
original law position and `offset` is the first stream index of the shard.
Use the eight smallest hashes, breaking ties by smaller index. This fixes
106,752 distinct campaign records before any outcomes are available.

Initialize the pinned generator once per shard with the original integer salt.
Recreate the five 2,000-row batches in order, consuming all omitted draws.
The 70-byte stored records are summaries. Rebuild paired tasks including
the separate missing-arm masks from the regenerated arrays. Compute the
direct and local routes with the locked scalar integer reference for all
deadlines 9 through 20 inclusive. Compare stops and codes against columns
21–32 and 33–44 respectively. This yields 2,562,048 comparisons. Independently
verify the natural Apex stop and verdict, truncate the prior at admission,
apply ERROR precedence, audit credit settlement and compare all three flags
in column 69. The registered replay separately verifies stream chronology,
actual admission balances, routing and every launch window.

`rows_sha256` starts with compact ASCII JSON `[domain, seed, tape_sha256]`
and absorbs one raw SHA-256 per shard in archive order. Each inner digest
starts with the 32-byte shard salt and absorbs the selected indices in
ascending numerical order as four-byte big-endian integers, each followed
by its complete 70-byte record. Worker scheduling does not affect this order.

## Final pair and packed policy identity

At the last pair the vector scorer computes an ordinary stake, but the
terminal decision uses the action from the separate final table. Compare the
actual terminal identifiers and continuation scores against the scalar
selector over both sides of the noise threshold, all four designs, all
12 deadlines and all 321 distance bins per side. The 30,816 cases pair
opposite bin indices. Each bin is covered individually. A final action can
be a signed event identifier.

The observer verifies the SHA-256 values of the original packed BLOCK and
action tables before and after inspection. It never refits either table.
Only the original locked validator performs its prescribed fit check.
Sampling adds a veto and cannot prove equivalence on unsampled rows or
replace proof review, regeneration or live qualification.
