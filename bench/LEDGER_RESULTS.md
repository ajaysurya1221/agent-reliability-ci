# Launch ledger results

17 December 2026 · [Registered protocol](LEDGER_PROTOCOL.md) ·
[Aggregate results](ledger_results.json.gz) · [Independent audit](ledger_audit.json)

**Decision — keep Apex in research.** The launch budget held. Apex with the
ledger beat a single fixed look from agentstats on the registered stress
average by **3.67 percentage points**. On dedicated low-disagreement streams
agentstats led by **4.78 points**. The ledger also lost more than the allowed
one point relative to natural Apex on that cohort. That failed the combined
qualification rule. None of these experiments grant permission to gate live CI.

The production work in [PR 93](https://github.com/ajaysurya1221/agent-reliability-ci/pull/93)
and [PR 94](https://github.com/ajaysurya1221/agent-reliability-ci/pull/94)
budgets the released command independently. It uses the same integer admission
and credit rules. This experiment measures research Apex. The real retention
of the released rule on a scheduler's workload remains unknown.

## What won where

A correct decision means committing to the right side of the margin.
A wrong decision, error or inconclusive outcome earns zero. A boundary has
no correct direction. K10 is agentstats 0.14.0 with ten trials on each arm
and one look. Each K10 campaign costs 20 launches. The ledger starts empty
and is allowed to use up to 41 in one campaign. Both methods see the same
natural draws. Each row below excludes boundaries and counts alternatives
equally within its own cohort. The mean launch column is for ledger Apex.

| Alternatives | Campaigns | Ledger Apex | K10 | Difference, points | Natural Apex | Mean launches |
|---|---:|---:|---:|---:|---:|---:|
| Stress, all 432 settings | 25,920,000 | 24.271% | 20.600% | +3.670 | 24.911% | 17.877 |
| Stress, swaps | 12,960,000 | 22.255% | 12.163% | +10.092 | 22.882% | 17.880 |
| Stress, no swaps | 12,960,000 | 26.286% | 29.037% | −2.751 | 26.941% | 17.875 |
| Historical guards | 43,200,000 | 92.917% | 89.273% | +3.644 | 93.151% | 15.131 |
| Outside, mixed | 4,240,000 | 44.130% | 46.238% | −2.107 | 44.375% | 16.121 |
| Dedicated low disagreement, D/B | 8,640,000 | 37.564% | 42.341% | −4.777 | 38.570% | 18.378 |

The primary superiority test is the stress average. The lead comes from
swaps. Subgroups and low vs K10 are descriptive. On low disagreement the
ledger made 1,624 wrong decisions and K10 made 6,603 out of 8.64 million.
Their error profiles differ. Neither those counts nor a one-look comparison
establish error control under repeated looks for K10. Simulated historical
panels, shared shocks and mixtures cannot establish the conditional independence
assumptions of the statistical rule on a new deployment.

## Registered gates

Each independent replicate is an ordered stream with its own empty bank.
There are 460,000 streams across the five cohorts. A pooled lower bound uses
the paired stream totals, preserving the dependence introduced by sharing
credit. Simultaneous one-sided coverage uses the registered allocations of
0.015 for power, 0.015 for mean costs and 0.020 for damaging directions.

| Requirement | Audit result | Outcome |
|---|---|---|
| Every consecutive window | Worst excess over 20K was 60. All empty-start prefixes passed. | Pass |
| Single campaign | Maximum of 41 | Pass |
| 1,084 mean costs | Largest upper bound 19.602745, limit 20 | Pass |
| 648 damaging directions | Largest upper-to-allowed ratio 0.7925 | Pass |
| 144 historical guards | Weakest lower difference −0.6093 points, required above −1 | Pass |
| 12 historical pooled endpoints | Weakest lower difference +0.7203 points, required above zero | Pass |
| Stress lead over K10 | +3.6705 points, lower bound +3.5638 | Pass |
| Stress retention vs natural Apex | −0.6408 points, lower bound −0.6896, required above −1 | Pass |
| Dedicated D/B retention vs natural Apex | **−1.0057 points, lower bound −1.1463, required above −1** | **Miss** |

The observed loss exceeded one point by 492 correct decisions. The simultaneous
lower bound missed by 0.1463 points. Changing the seed, cohort, reserve size or
uncertainty calculation after observing this would invalidate the decision.

## Where to invest next

The low-disagreement gap splits into 325,871 fewer correct decisions for
natural Apex than K10 and a further 86,892 lost to the ledger. **78.95% of the
gap exists before launch truncation.** Simply refunding every lost correct
decision would still leave a 3.772-point deficit.

| True loss relative to margin | Ledger Apex | Natural Apex | K10 | Ledger minus K10, points |
|---|---:|---:|---:|---:|
| 0.50× | 72.435% | 73.682% | 78.215% | −5.780 |
| 0.75× | 20.775% | 21.596% | 30.007% | −9.232 |
| 1.25× | 19.482% | 20.430% | 18.802% | +0.680 |

These equal-size thirds are exploratory diagnostics. The 0.75× group accounts
for 265,884 of the net 412,763 fewer correct decisions. The greatest retention
loss is instead at 0.50×. The ledger cut 165,786 campaigns, of which 52.41%
would have reached a correct decision. An independent audit found that 20,553
lost correct decisions occurred in the first 20 positions and 51,813 after
position 100. The loss persists beyond startup.

Prioritize these two development experiments on new, separate development draws.

1. Improve predictable PASS-side betting at low observed disagreement, especially
   near 0.75×. Hold stopping and initial capital fixed. Prove the conditional
   factor bound and error allocation before testing a proposed stake.
2. Hold the evidence rule fixed and test balance-aware early retirement on paths
   unlikely to reach a crossing. Preserve the exact cap table, no new credit on
   errors and the original adverse-completion treatment. Compare each change
   separately and then together against frozen natural Apex.

Keep C at 60. A descriptive 200-credit replay recovered only 0.668 points on
low disagreement, reaching 38.232%. It changes the agreed budget. A hard
19-launch stop reached 17.950%. Any fresh confirmation needs a new registration
and an explicit low-vs-K10 allocation before making a superiority claim.

## How stream composition changes the result

The mixed outside cohort includes 236 laws and 4,720,000 total campaigns.
The mean including boundaries was 16.069. A single concentrated law
(`concentrated/A/200/2/6/lose6`) averaged 30.8409 among its appearances,
using credit accumulated elsewhere. Repeated without other laws in 200-campaign
streams it averaged 19.9964, with 84.19% of campaigns shortened. A per-law mean of
20 on every possible workload is a different requirement from the window bound.

| Outside subsets | Ledger Apex | K10 | Natural Apex |
|---|---:|---:|---:|
| A/B loss curves, 0.50×, 0.75×, 1.25× | 25.501% | 28.758% | 25.766% |
| D/B loss curves, same multipliers | 38.147% | 42.275% | 38.466% |
| Explicit missing outcomes | 0.082% | 44.612% | 0.082% |
| Shared shocks | 29.340% | 6.657% | 29.624% |

The mixed D/B subset loses 0.319 points to truncation, versus 1.006 in the
dedicated stream. Neighbors matter. The missing-outcome methods use different
contracts. ARCI uses adverse completions and K10 uses its infrastructure-error
convention. That comparison cannot be read as a pure difference in power.
There are no shared shocks or missing outcomes in the dedicated D/B cohort.

## Reproduction and integrity

Use the full checkout with `study/gate-2` and the isolated validator described
in the protocol. GitHub recorded [registration commit aae62d21](https://github.com/ajaysurya1221/agent-reliability-ci/commit/aae62d21)
at 03:42:03 UTC before [drand round 6734936](https://api.drand.sh/public/6734936)
at 03:45 UTC. Both public endpoints returned identical fields. The offline
identity check verifies the signature digest, without BLS authentication.
All 139 pinned inputs were unchanged. No provider calls were used.

The scored run produced 5,648 sealed shards of 20,000 campaigns each. The
registered verification rechecks every seal, redraws 320,000 campaigns in 16 strata
and regenerates the aggregate. The independent sample replay checks 19,664
campaigns and separately checks the first masked outcome of each missing law. A post-score
second implementation applied direct chronological admission to every
campaign, matched per-cell charge histograms, verdict counts and historical
paired wins and losses, and scanned prefixes to cover 18,930,720,000 windows.
Its lost-decision timing breakdown is descriptive.

```sh
# Portable numerical check from the committed aggregate
python -B -m bench.ledger_bounds bench/ledger_results.json.gz

# After the registered run and summary have been reproduced locally
python -B -m bench.ledger_study verify
python -B -m bench.ledger_crosscheck
python -B -m bench.ledger_windows
```

The registered summary and verification return **exit 4** for the recorded
statistical miss. Exit 3 signals an evidence error. A successful numerical
audit means the recorded gate decisions follow from the counts and moments.
Raw tapes are needed to check chronological order. They stay in ignored local
storage and can be regenerated using the locked protocol.

| SHA-256 input | Digest |
|---|---|
| Registration | `8a66d10afd6ace28b2d56267d747e6c37c3d488362889278f99aa88ff1fcbcab` |
| Ordered seeds and tape bodies | `a52601d89cc044797c9452f4156b700b22f8b150ba92c431cad706127ca98dcf` |
| Decompressed JSON including final newline | `c52d23e2fd62ce7cafa735fdf97566566248ddc1ffd748656e84aa4198b6cb5d` |
