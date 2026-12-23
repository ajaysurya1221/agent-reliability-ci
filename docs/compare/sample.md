# Release review · Synthetic support workflow

**Hold the switch until account recovery works.** All numbers here come from a fictional exercise. The example demonstrates how an average can hide a required workflow.

## What changed

Both versions pass 388 of 445 attempts across 89 tasks. Eleven task scores drop, nine improve and 69 stay the same. In the required `account-restore` task, the baseline passes three of five attempts and the candidate passes none. Check whether the user can regain access and sign in after a verified password reset. Keep a tested fallback until this works.

## Cost assumptions

The worksheet prices 45,000 monthly requests at ₹2 for baseline and ₹1 for candidate. Of those, 1,000 are account recovery requests. A failed recovery costs ₹70. Each other failure costs ₹10. There are no setup costs in this example.

| Per month | Baseline | Candidate |
|---|---:|---:|
| Requests | ₹90,000 | ₹45,000 |
| Other failures | ₹55,000 | ₹52,000 |
| Recovery failures | ₹28,000 | ₹70,000 |
| Total | ₹173,000 | ₹167,000 |

The projected ₹6,000 saving disappears if each failed recovery costs ₹80. Regrading a single baseline recovery failure as a success would reduce baseline cost by ₹14,000 and make the candidate ₹8,000 more expensive. That is a sensitivity check. The saved grades stay unchanged.

## Reproduce

Use the [synthetic files](https://github.com/ajaysurya1221/agent-reliability-ci/tree/main/compare/fixture/support). From that directory, run the following command with ARCI 3.11.0.

```sh
arci verdict rule.yaml --baseline baseline.jsonl --candidate candidate.jsonl
```

The descriptive PASS used 178 pairs through round two. The rule was set after outcomes existed, so it carries no prospective error guarantee. Even with a prospective rule, an average cannot clear an individual task. Use a separate assertion for a mandatory outcome. Read the [review guide](review.md) before testing a real release.
