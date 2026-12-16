# Exploratory 100-task, two-point follow-up

This is a new diagnostic study motivated by the concentration of historical
guard failures at the smallest design. The two larger comparisons are
complete and remain the evidence for their own policies. This experiment
cannot repair a failed gate in either of them. It reuses panels and the
choice of problem is informed by prior results. No scored histories or
quantitative estimates enter fitting. Use separate development streams.

## Question

Can a single policy chosen before the first paired round reduce individual
shortfalls while preserving all three pooled historical advantages over
K10? Compare the frozen stable-baseline policy with new forecast and
continuation proposals. Keep the directional wealth thresholds, exact
zero-sum shifts, partial-label pessimism, independence contract and
41-launch cap in [the original protocol](NIGHT_PROTOCOL.md).
Do not use panel identity, an intervention label or a simulation parameter
to route a campaign.

## Development rule

Register the two new implementations and the existing policy. Each sees
the same draw in each replication. Use 20,000 draws in each of 40
historical workloads and 10,000 in each of 91 independent and 168
near-margin stress workloads. Apply the following order before opening
the new scored stream.

1. Prefer no peak mean above 19.60 launches and no negative pooled
   gain against agentstats K10 on primary, transfer or challenge. Among
   failures minimize excess over 19.60, then largest pooled deficit.
2. On all 40 panel settings, compute the accuracy gap to K10, counting
   every non-decision as incorrect. Maximize the sum of 40% of the
   smallest gap, 30% of the mean of the six smallest gaps, and 30% of
   the mean across all settings. All settings enter the same calculation.
3. Prefer lower peak cost, then method name. Retain the original
   policy if it wins. Seal the development report and choice before
   generating the next seed.

## Scoring

Score the selection against K10, the previous policy, registered Centered,
Centered with 20 rounds, Tango and Tango10. Use 300,000 draws on each
panel condition and 50,000 per independent or stress condition. Use the
same [simultaneous uncertainty allocation](NEXT_PROTOCOL.md) over this
smaller grid, with one family for all cells, aggregate comparisons,
directional checks and cost bounds. The primary diagnostic is whether
all 40 lower bounds against K10 exceed minus one point. Also publish
individual failures against the two Centered variants, pooled results,
maximal cost and empirical directional bounds. The cost limit for every
workload remains 20. Additional simulation precision does not increase
the launches available to any policy.

This study is restricted to 100 tasks and two points. No pooling with
other post-selection estimates, expansion to other designs, release
or use in production is authorized by it.
