# Release review · ForgeCode model comparison

**Worked example · 13 December 2026 · Public benchmark data, fictional release brief**

**Hold the switch and test Windows installation first.** The proposed switch saves an estimated ₹6,000 a month under the assumptions below. Windows installation is mandatory, and the candidate failed all five attempts at `install-windows-3.11`. The reference passed only three, so neither clears the requirement. Use a verified fallback or pause this workflow. The cause of those failures is unknown.

[Read the one-page version](https://arci-switch.pages.dev/#memo) · [Check the original installation task](https://hub.harborframework.com/orgs/terminal-bench/tasks/install-windows-3.11/1)

## Question and constraints

Assume the team maintains an environment setup assistant. It wants to switch from Opus 4.6 to GPT-5.4, cannot tolerate a ten-point fall in average pass rate, and needs a working Windows installation path. The decision is due after one batch. There is no benefit to stopping mid-batch. The team allows five attempts per task per version and ₹1,000 / US$10.79 for fresh runs. These are illustrative business inputs chosen after seeing the data.

## What arrived

I used the public [ForgeCode results and conversion notes](../../examples/terminal_bench/README.md) and [saved rule](../../examples/terminal_bench/rule.yaml). The reference job is dated 11 March 2026 and the candidate 7 March 2026. “Candidate” denotes the proposed choice, even though its job ran first.

| Check | Finding | Effect on the decision |
|---|---|---|
| Coverage | Both sides contain the same 89 IDs, each once in each of five rounds. No duplicates, omissions or error labels. | The task counts can be compared directly. |
| Grading | Harbor retained rewards from 53 reference and 45 candidate trials with agent timeouts. | Check whether a useful partial result after timeout would pass the product's actual deadline. |
| Matching | [Harbor conversion](../recipes/harbor.md#task-ids-and-rounds) orders each task's trials by start time, then name and ID. | Round numbers alone cannot establish common seeds or matched conditions. |
| Protocol | The submissions have different dates. Model identities come from their metadata. Caches, tool versions, shared load, retries and grader stability cannot be verified from these files. | No causal attribution to the model. |
| Rule | The supplied rule declares `fixed_before_runs: false`. | Descriptive only. No error guarantee applies to this comparison. |

## Evidence from the full files

Each side passed **364/445 (81.8%)**. The observed difference is zero percentage points. GPT-5.4 passed less often on 13 tasks, more often on 11 and equally often on 65. [Explore all 24 changed tasks](https://ajaysurya1221.github.io/agent-reliability-ci/compare/).

| Selected task | Opus successes / 5 | GPT successes / 5 | Follow-up |
|---|---:|---:|---|
| `install-windows-3.11` | 3 | 0 | Reproduce in the intended environment and inspect the installation and verification steps. |
| `qemu-startup` | 5 | 3 | Check whether a shared setup problem affected both workflows. |
| `torch-pipeline-parallelism` | 1 | 5 | Preserve the apparent benefit as a follow-up case. |
| `chess-best-move` | 0 | 5 | This gain cannot substitute for a required installation. |

For the recorded pairing, 337 pairs passed on both sides, 54 failed on both, 27 were losses and 27 were wins. Reordering attempts within each task gives between 48 and 56 disagreements overall. The task totals stay the same.

**Separate CLI result — descriptive PASS after round 2.** The supplied rule checks the equal-weight average against a ten-point loss. It stopped at 178 pairs (11 losses, 10 wins, 157 ties). The last three rounds contribute to the table above only. There is no task-level clearance or proof of equivalence.

## Would the switch pay for itself?

Assume 45,000 requests a month at ₹2 each today and ₹1 after the switch, including retries and tools. Give Windows installation 1,000 requests and each of the other 88 tasks 500. For this illustration, apply the observed success fractions to that traffic and charge extra for staff time spent fixing failures. The traffic mix, prices and recovery costs are fictional.

| Workload | Successes, current → candidate | Recovery per failure | Monthly change in failures | Net monthly savings |
|---|---|---:|---:|---:|
| Other 88 tasks | 361/440 → 364/440 | ₹10 | 300 fewer | ₹47,000 |
| Windows installation, mandatory | 3/5 → 0/5 | ₹70 | 600 more | −₹41,000 |

The lower request price saves ₹45,000. Extra Windows recovery costs ₹42,000, and fewer failures elsewhere save ₹3,000. **Monthly cost falls from ₹197,000 to ₹191,000** before migration costs.

**One grade can change the economics.** If independent review counted one more baseline Windows success, its hypothetical rate would change from 3/5 to 4/5. The baseline cost would fall by 1,000 × ₹70 ÷ 5 = ₹14,000. The switch would cost ₹8,000 more per month. The mandatory hold remains either way. This sensitivity exercise leaves the original grades unchanged.

**The switch breaks even at ₹80 per Windows failure** if other inputs stay fixed. Each ₹10 increase in that cost consumes ₹6,000 a month. Varying both recovery costs independently by ±50% gives outcomes from **₹16,500 more spent to ₹28,500 saved** per month. This stress test holds success rates fixed. Five attempts cannot establish a production failure rate.

To reproduce this locally, open **Switch**, choose **Terminal-Bench comparison** and select **Reset inputs**. Under **Assign tasks to groups**, check that only `install-windows-3.11` belongs to the mandatory group. Even the best cost scenario leaves the mandatory failure unresolved.

## Plan before spending money

1. **Resolve the blocking requirement.** Write down the product's success condition for installation and its deadline. Repeat in a clean environment. Check the Windows 3.11 desktop in QEMU, connect via VNC and verify the response to scripted keyboard input. Treat a failed mandatory check as a release hold. A single success does not establish a reliability rate.
2. **Choose what the mean should cover.** Replace unrelated leaderboard tasks with representative work if the product claim is about environment setup. The arithmetic below assumes the original 89 tasks only. Recalculate for a different suite.
3. **Plan one fixed comparison.** For the stated deadline I'd use a fixed-size paired analysis. Before collecting data, freeze the task list, versions, order, pairing, loss limit, scorer, retry policy, invalidation rules and single final analysis. Pilot the expected decision rate using separate data. Use fresh state on both sides, disable response reuse and check for shared incidents. Repeated measurements under one incident do not supply independent evidence.
4. **Budget the full batch.** At an assumed ₹1 / US$0.0108 per task attempt, 89 × 5 × 2 = 890 attempts cost ₹890 / US$9.60. An ARCI `check-change` run with the same cap would add a discovery launch of 89 attempts, taking the maximum to ₹979 / US$10.56. This omits setup, grading and investigation costs. Obtain actual rates and timings before approving a run.

### Can that budget settle a tie?

Here's a conservative planning check for **future, independent pairs**. Define each loss as reference success minus candidate success, bounded between −1 and 1. At a single predeclared look, [Hoeffding's inequality](https://doi.org/10.1080/01621459.1963.10500830) gives a one-sided allowance of `sqrt(2 × ln(40) / n)` for a 2.5% directional error budget. Add the allowance to the observed mean loss for the upper limit and subtract it for the lower limit. This is a fixed-size calculation separate from ARCI's betting rule. It assumes independent observations across pairs, a common protocol and complete equal-weight rounds.

At 445 pairs the allowance is **12.88 points**. Even a fresh exact tie would leave the upper limit above ten points. At 89 tasks, the first full round count where a tie clears ten points with this calculation is nine (801 pairs, 9.60 points). That requires 1,602 attempts, ₹1,602 / US$17.28 at the assumed rate. This is one conservative method's requirement. A more efficient preplanned paired test may need less. A tie calculation alone does not establish power.

**Decision on spend.** Within the stated budget, prioritize the mandatory workflow check. Do not promise statistical clearance from the five-round batch. Before expanding the suite run, compare a paired fixed-size method at the same margin against [ARCI's sequential plan](../recipes/plan-change.md) if early stopping becomes valuable.

### Written CI policy for a fresh campaign

| Event | Action |
|---|---|
| Missing attempt, grader outage or inconsistent setup | Mark invalid and hold. Investigate, keep all evidence and record any new campaign separately. |
| Required installation fails | Hold independently of the suite average. |
| Final upper loss limit strictly below ten points | Clear the mean-loss criterion only. Ship only if mandatory checks and the other release requirements pass. |
| Final lower loss limit strictly above ten points | Block and inspect the failing cases. |
| Anything else, including equality at the limit | Mark inconclusive and require review. Never rerun unchanged candidates until one turns green. |

## Reproduce the historical calculation

From a checkout with ARCI 3.10.0 installed, use a fresh output filename.

```sh
cd examples/terminal_bench
arci verdict rule.yaml --baseline forge-opus-4.6.jsonl --candidate forge-gpt-5.4.jsonl --json verdict.json
```

[ARCI Compare](https://ajaysurya1221.github.io/agent-reliability-ci/compare/) can show the two normalized JSONL files or inspect the saved `arci-outcomes/1` decision. Keep the original files, the rule and each run's report. A digest detects a change to the recorded inputs. It cannot establish how the submissions were run.

*Historical counts use the [derived leaderboard files](../../examples/terminal_bench/README.md#provenance-and-licence). Planning figures use the stated hypothetical inputs and [launch accounting](../recipes/check-change.md#budget-before-running). Dollar conversions use the [FBIL rate](https://data.indiadispatch.com/capital-markets/daily-benchmarks/fbil-usd-inr-reference-rate) of ₹92.7024 per US dollar on 11 December 2026. No customer engagement, fresh trials or model charges are represented.*
