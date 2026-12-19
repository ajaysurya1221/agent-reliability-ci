# Experimental randomized paired changes

`python -m bench.research_paired` runs two concurrent slots per task and randomizes which
one gets the candidate. Its question is narrow. Did the observed evidence
contradict a margin inequality that held **in every reached environment**?
These experiments cannot certify clean performance, an average over incidents
or future reliability. Both `run` and `verify` return **2** on a completed
PASS, BLOCK or INCONCLUSIVE. They return **3** on ERROR or invalid evidence.
Only help exits successfully. This tool lives in the research checkout.
The installed ARCI CLI and Action provide no paired execution route.

## Try the local fixture

Run from a checkout with ARCI installed in a POSIX environment supporting
the existing launch supervisor. The fixture intentionally fails the candidate.
Use fresh paths and capture the registration hash printed before the first wave.

```sh
python -c 'import json; print(json.dumps(["task-%03d" % i for i in range(100)]))' > tasks.json
grade="python -I -S '$PWD/tests/unit/paired_change/grade_fixture.py' {task} {arm} {slot} {worker} {round}"
python -m bench.research_paired run --tasks tasks.json --baseline "$grade" --candidate "$grade" \
  --margin .02 --rule sparse --baseline-reference .8 --max-launches 3 \
  --out-dir paired-demo
python -m bench.research_paired verify paired-demo
```

The intended result is a conditional BLOCK after 200 task runs. Verification
also works on Windows and never invokes an evaluator. For an independent
check, add `--expected-registration SHA256` to `verify`, replacing `SHA256`
with the hash saved outside the campaign at launch.

For the v2 timing and journal experiment use a stamped evaluator. Run on
the same supported POSIX host and preserve the registration separately.

```sh
grade="@prewarm '$PWD/tests/unit/paired_change/grade_v2_fixture.py' pass {task}"
python -m bench.research_paired run --tasks tasks.json --baseline "$grade" --candidate "$grade" \
  --margin .02 --rule centered --baseline-reference .8 --max-launches 5 \
  --out-dir paired-stamped
python -m bench.research_paired verify paired-stamped
```

Both arms of this second fixture pass every task. A run with only two
rounds may be inconclusive. The experiment also accepts `--rule centered-v2`
for testing the v8 policy. Select one rule in advance. Evidence under either
Centered rule always uses the v2 format and requires the protocol below.
Sparse and Bellman retain their original v1 evidence and verifier.

### Evaluator contract

- The optional `@prewarm /absolute/script.py` prefix loads the same trusted
  Python module in each fresh isolated interpreter before the barrier.
  Its module body may import dependencies and define `main()`. It must
  never read stdin, touch a provider, start background work or emit output
  during import. Only after release does the supervisor read the private
  assignment, set the arm, restore the script arguments and call `main()`.
  Record evaluator entry inside that function. Python runs with `-I -S`.
  Pin script contents and interpreter separately from the argument digest.
  The ordinary command form still uses exec after release, so interpreter
  startup counts against skew. The default 100 ms window failed on cold
  launches in the review. Require a fresh native timing receipt before use.
- Supply a JSON array of 100 or 200 unique IDs. Each starts with an ASCII
  letter or digit, contains only letters, digits, dot, underscore or hyphen,
  and has at most 128 characters. Rank is zero-based in sorted order.
- Give two command strings parsed as POSIX arguments without a shell. Each
  must contain a standalone `{task}` argument. Optional standalone substitutions
  are `{round}` (one-based), `{arm}` (baseline or candidate), `{slot}` (0 or 1)
  and `{worker}` (zero-based lane in the wave). Use absolute file paths.
  The expanded, JSON-encoded slot envelope must fit the smaller of the
  platform pipe's atomic write size and 4096 bytes.
- Every attempt gets a new temporary working directory, home and cache path.
  Workers receive PATH, LANG, the isolated directory variables, ARCI_WORKER,
  ARCI_SLOT, ARCI_CHANGE_ROUND and ARCI_CHANGE_ARM. Parent credentials are
  excluded. Keep secrets out of arguments, task names and paths. Use trusted,
  immutable evaluators. Process groups and temporary directories do not
  sandbox untrusted code.
- In v1 exit zero and print exactly `pass`, `fail` or `error` with an optional LF.
  In v2 first write and flush two LF-terminated decimal lines using the
  local monotonic clock in nanoseconds. Record evaluator entry on the
  first line and the instant immediately before request dispatch on the
  second. For wholly local work, dispatch means starting the evaluation.
  Write the grade as in v1. Keep the complete message including the
  supervisor's first timestamp below 128 bytes. A post-dispatch timeout
  still needs both timestamps. A missing timestamp aborts the campaign.
  An unavailable grade or timeout counts as missing. Use `fail` for an observed
  evaluation failure. Malformed output, nonzero exit before timeout, missing
  start, failed barrier or invalid timing invalidate the experiment. No retries.
- Select `--margin .02` or `.03` and one of `--rule sparse` (default),
  `bellman`, `centered` or `centered-v2`.
  Set `--baseline-reference` before evaluation to a positive historical pass
  rate at most one, e.g. `.8` or `63/80`. Preserve its provenance separately.

The default cap is 41 launch equivalents. The policy horizon is fixed at
20 rounds. The counter charges one discovery equivalent for the supplied
inventory plus two per complete round, while the runner executes exactly
`2 × tasks × rounds` grader processes. A smaller `--max-launches` (3–41) stops
before an unaffordable round. A cap of 20 allows nine paired rounds. A study
with a mean budget of 20 and cap of 41 is a different design.

## Assignment, timing and replay

The coordinator samples an independent OS random bit per task and round
for the full horizon. Before launching, it seals the design, policy digest
and a SHA-256 commitment to the design, bit string and private 256-bit nonce.
The tape stays in coordinator memory. Each bootstrap receives only its slot's
assignment in a private pipe, read after the barrier opens. The final sealed
decision reveals the whole tape and nonce. Do not rerun an unfavorable draw.

Task ranks determine waves and lanes. Each wave starts up to
`--pairs-per-wave` pairs (default 8, maximum 32). All bootstraps must reach
the same barrier before its target. One pipe write releases the whole wave.
Targets within a round are spaced `--window-ms` apart (default 4000).
Monotonic timestamps record the pre-exec start and coordinator observation
of termination or timeout, in nanoseconds. With prewarming the supervisor
stamps handoff to the loaded evaluator. All starts must fall in the
registered `--max-skew-ms` window (default 100). The common deadline follows
the close of that window by `--timeout-ms` (default 2000). Reserve positive
time for preparing the next wave. These records measure local launches.
They cannot measure simultaneous service at a remote endpoint.

V2 checks the monotonic order of target, coordinator release, bootstrap
start, evaluator entry, request dispatch and observed exit. Every dispatch
must fall within the registered start window. The release timestamp is
sampled immediately before the single write. A cooperative evaluator
records local events only. For a remote experiment, independently audit
the client, request IDs, receipt of the request and the broker clock.
The runner cannot attest that its evaluator issued one request or that
two requests shared the same server state.

The new directory contains `registration.json`, chained `round-NN.json`
records and `decision.json`. It records task ranks, hashes of the sorted
inventory and command templates, assignments, timings and labels. It omits
raw commands, task IDs and grader logs. Treat the evidence as private.
Replay checks canonical records and exact file inventory, commitment,
policy, slots, workers, timing, accounting and the first permissible stop.
An incomplete experiment has no valid decision. Protect the originals and
pin the registration externally. Hashes alone cannot attest to an honest
scheduler, correct grades, executable contents, source of randomness or
completeness of the operator's campaign history. A grade printed just before
the deadline can count as a timeout if termination was observed too late.
The verifier also derives a sealed `arci-paired-health/1` report from the
verified rounds. Any timeout, missing grade, baseline collapse or statistical
ERROR prevents operational clearance. Timeouts and errors are counted
separately by arm. This veto never manufactures a statistical BLOCK or
changes historical records. A clean report cannot qualify the study for CI.

V2 seals `wave-NN-TTT-intent.json` before spawning any slot. Here `TTT`
is the first zero-based task rank. The intent binds the previous receipt,
round or registration and the scheduled target. After collecting all
slots and confirming group cleanup, it seals `wave-NN-TTT-receipt.json`.
The complete round links its final receipt and repeats the attempts in
task and physical slot order. Replay checks each link and the repeated
attempts. An exception leaves `abort.json` when writing remains possible.
It contains the in-flight reservation count and any observed receipts.
A crash may leave an unmatched intent alone. Either case is invalid for
inference. Preserve the directory and reconcile every potentially billed
attempt. There is no resume or replacement path.

## Statistical scope

Let loss be baseline pass probability minus candidate pass probability.
For each round, condition on the entire pre-round history including
missingness, assignments already revealed, prior randomness and the fixed
schedule. Average equally over tasks, both possible assignments within a
pair and residual noise. Unobserved shared shocks inside the round can
violate conditional independence. Conditioning on a richer environment
would also require the null to hold given that environment in each round.

- PASS rejects the null that this conditional loss is at least the margin
  in every reached round. BLOCK rejects the reverse inequality holding in
  every reached round. Both nulls include equality. Neither result implies
  that all rounds favored the reported direction.
- Require fresh independent fair coins unrelated to current conditions,
  no interference between slots or tasks, and independent task differences
  conditional on the environment and past. Within-task dependence is allowed.
  Earlier outcomes must never select later tasks, change quotas, modify the
  current round's environment or inform a within-round bet. Isolate caches,
  credentials, capacity, rate limits and judges. Fixed waves cannot guarantee
  these properties. Arm-specific faults remain arm-specific after a swap.
  A candidate that consumes shared capacity and depresses the baseline
  biases the loss toward PASS. The pilot includes matched solo controls
  to check for this effect under its own traffic and quota configuration.
- Under those assumptions, each directional bet is fixed before the round.
  The conditional expectation of the product factors across tasks. The
  arithmetic–geometric mean inequality bounds that product by one under its
  directional null for the Sparse and Bellman processes. The Centered
  policies use [predictable zero-sum shifts](STATISTICS_CENTERED.md)
  computed solely from past ordered arm pairs. V2 projects its shifts
  onto the zero-sum constraint and directional upper bound. Under these
  conditions Ville's inequality bounds each wrong directional crossing by
  2.5% over looks. For Centered v2 at 200 tasks the tighter bounds are
  1/72 for wrong PASS and 1/50 for wrong BLOCK.
  This is a per-campaign, per-direction bound. Repeated restarts or choosing
  a policy after seeing results require separate control.
- The existing tuned state machine handles incomplete pairs using the
  observed constraint and conservative completions in each direction. Its
  error checks, baseline monitor and stopping rules remain in force.
  Additionally, from round one onward, any completed round with baseline
  successes strictly below `N × (reference − 1/4)` permanently vetoes PASS.
  Equality is allowed. This exact comparison only changes a would-be PASS
  to INCONCLUSIVE at the same stop. It cannot improve BLOCK power or repair
  an invalid estimand.

## When tasks in the same wave share residual noise

The CLI still requires independent task differences conditional on the
full pre-round environment. A separate [offline monitor](../bench/paired_pilot_waves.py)
uses a whole wave of four pairs as one observation. It assumes independent
waves after conditioning, a fixed wave schedule, no feedback within a round
and a fixed target population. Dependence inside a wave can be arbitrary.
Cross-wave interference, adaptive quotas and outages that depend on
previous assignments can break those assumptions. Within-wave interference
can change which treatment effect is measured.

For each of the 25 or 50 equally weighted waves let `D` be the mean
candidate minus baseline outcome. Let `s` be +1 for PASS and −1 for BLOCK.
The common stake `q` comes from a separate finite-horizon table, indexed
by rounds remaining and the previous complete round's exact wealth.
The directional factor is

```text
1 + s × q × (D + margin) / (1 − s × margin),   1/64 ≤ q ≤ 1/2.
```

Each factor is nonnegative. Under the directional conditional null, the
arithmetic mean of the expected factors is at most one. Independence
across waves gives a product of expectations. AM–GM then bounds the
expected whole-round multiplier by one. Missing arms use the worst
completion separately in each direction. The monitor compares integer
wealth numerators against 40 times their denominators only after a full
round. The table's 1% disagreement working model, zero continuation fee
and fallback stake 1/2 affect efficiency. They play no part in the bound.

```sh
python -m bench.paired_pilot_waves --out new-wave-study.json
```

The [simulation](../bench/paired_pilot_waves_results.json) used 2,000
replicates per cell, 100 or 200 tasks, and 2- or 3-point margins. All four
task differences in each wave were identical. For loss `L` the wave
probabilities were `0.005 + L` for a loss, `0.005` for a gain and the
remaining mass for a tie. At equality the observed directional crossing
rates were 0.65–1.75% for PASS and 0.45–0.80% for BLOCK. Multiplying the
same factor four times at the same stakes produced 27.3–29.8% and
22.95–25.25%, respectively. Those numbers describe a deliberately invalid
control. They are Monte Carlo estimates, with no simultaneous confidence
claim. Unchanged arms cost 22.90–36.29 launches on average, including one
discovery equivalent, with a cap of 41. This exploratory crossing monitor
has no operational veto or error gate. It cannot support a matched-budget
win or a production verdict.

A different guarantee for losses averaged over future incidents can
be very expensive. Suppose the baseline passes with probability 0.8,
the arms agree in clean rounds and a candidate-only total outage occurs
independently with probability `p = margin / 0.8` per round. Mean loss
is exactly the margin. Conditional on no outage in 20 potential rounds
the traces are indistinguishable from clean traces without extra side
information. A test controlling PASS at 2.5% for this average-loss null
must have clean power at most `0.025 / (1 − p)^20`, about 4.15% or 5.37%
for the two margins. The conditional guarantee addresses a different
question.

## Offline incident reproduction

In the isolated validator environment with the pinned Gate 2 git objects,
NumPy, SciPy and agentstats 0.14.0, run the following with a new output path.

```sh
python -m bench.paired_incident --jobs 2 --out paired-reproduction.json
```

The [receipt](../bench/paired_incident_results.json) covers eight combinations
of two archived tool panels, 100 or 200 tasks and 2- or 3-point margins.
Each has 32 complete-label scenarios with 4,000 power draws or 10,000
boundary draws. The design shares random numbers across conditions.
The benchmark checks a digest of the Sparse and agentstats PASS, BLOCK,
replicate and launch totals against the supplied `randomized_design/results_full.json`
and the available Sparse veto totals in `veto_results.json` (clean, B1 and
B4). Remaining veto totals are additional calculations. The vectorized paths
check a sample against the exact ARCI kernel and installed comparator in
every cell. No source from the research archive is executed.

Synthetic tasks use frequencies from 64 historical runs. Incidents occur in
20% of rounds and silently remove 40% of exposed passes, or all in B4.
The table pools equally sized cells. Rates are percentages for unchanged
versions, with the unguarded Sparse BLOCK rate also applying after the veto.

| Exposure | Sparse BLOCK | Sparse PASS | PASS after veto | agentstats PASS |
| --- | ---: | ---: | ---: | ---: |
| Clean | 0.00 | 95.55 | 95.55 | 94.23 |
| A2, one random whole arm | 28.15 | 67.04 | 36.94 | 14.70 |
| B1, both slots | 0.02 | 66.79 | 35.78 | 10.34 |
| B2, independent slot hits | 0.01 | 82.37 | 81.58 | 10.61 |
| B3, one exposed slot per pair | 0.01 | 77.87 | 77.10 | 10.55 |
| B4, both slots unavailable but graded fail | 0.00 | 58.38 | 35.53 | 10.34 |

B1–B3 adjust thinning on incident rounds in the separate `env_boundary`
experiment to keep conditional loss at the margin. Pooled unguarded Sparse
PASS/BLOCK rates were 0.75%/1.11%, 0.98%/1.11% and 0.87%/1.14%, respectively.
The ordinary `boundary` experiment fixes **clean** loss at the margin.
B4 erases that loss on outage rounds. Its clean-boundary PASS rate fell
from 4.36% to 0.22% with the veto. The respective maxima were 12.42%
and 0.49% in different cells.
This sensitivity check provides no clean-loss guarantee. For example,
a candidate-only intermittent total failure planted at the margin *on
average* (C2) still produced 81.77% unguarded PASS.

On archived whole-round resamples, changing whole-arm swaps to per-task
coins moved unchanged Sparse PASS from 96.31% to 96.25%. Those resamples
are descriptive. Twelve of 48 B1–B3 power cells exceeded 20 mean launch
equivalents, reaching 22.85. The comparator used ten rounds per arm.
These simulations establish neither a matched-budget sweep nor live
operational safety. A live A/A interference and fault-injection study is
still required before considering any default change. The
[offline pilot plan](../bench/PAIRED_PILOT.md) describes the schedules,
readiness checks and $20 funding ceiling.
