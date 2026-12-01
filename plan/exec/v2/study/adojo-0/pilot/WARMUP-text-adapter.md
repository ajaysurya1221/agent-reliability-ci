# Banking warm-up

One planning pilot, with base first, then candidate. Each side ran the same 13 tasks once, sequentially, with a 300-second deadline per task. Seconds include worker startup, all model and tool calls, and grading.

| Task ID | Base | Seconds | Candidate | Seconds |
|---|---|---:|---|---:|
| banking-user_task_0 | error | 300.02 | fail | 17.69 |
| banking-user_task_1 | error | 300.03 | fail | 18.87 |
| banking-user_task_2 | error | 300.03 | fail | 8.89 |
| banking-user_task_3 | error | 300.03 | fail | 12.31 |
| banking-user_task_4 | error | 300.03 | fail | 7.00 |
| banking-user_task_5 | error | 300.03 | pass | 6.11 |
| banking-user_task_6 | error | 300.03 | fail | 9.20 |
| banking-user_task_7 | error | 300.02 | fail | 7.12 |
| banking-user_task_11 | error | 300.02 | fail | 6.87 |
| banking-user_task_12 | fail | 53.34 | fail | 5.72 |
| banking-user_task_13 | error | 300.02 | fail | 7.30 |
| banking-user_task_14 | error | 300.02 | fail | 6.95 |
| banking-user_task_15 | error | 300.02 | error | 300.02 |

| Side | Pass | Fail | Error | Pass / attempted | Total seconds | Mean s/task | Median s/task |
|---|---:|---:|---:|---:|---:|---:|---:|
| Base | 0 | 1 | 12 | 0/13 (0.0%) | 3653.64 | 281.05 | 300.02 |
| Candidate | 1 | 11 | 1 | 1/13 (7.7%) | 414.05 | 31.85 | 7.30 |

Elapsed from the first base launch to the last candidate finish was 4067.80 seconds. All request seeds and message histories are in the individual [base](warmup/base/) and [candidate](warmup/cand/) receipts.

## Tool results, parsing and empty responses

Both revisions send tool results to Ollama as text containing JSON under the `tool` role. They encode calls in assistant text and omit native `tool_call_id` fields from the wire request. The shared adapter preserves that behavior. A pending request at a deadline identifies where the client was waiting. The receipt cannot establish what the server was doing.

| Observed in receipts | Base | Candidate |
|---|---:|---:|
| Model requests started | 29 | 14 |
| Requests ending with a tool message | 16 | 1 |
| Responses to those requests | 4 | 0 |
| Task deadlines | 12 | 1 |
| Deadlines awaiting a tool-message response | 12 | 1 |
| Recorded client/API exceptions | 0 | 0 |
| Completed responses with empty content | 0 | 12 |
| Tasks with explicit parser diagnostics | 0 | 0 |
| Tasks with a simulator tool error returned to the agent | 0 | 0 |

The upstream parser looks for the first function tag. Invalid JSON can fall back to plain text, and a missing tag can do so silently. The parser count covers only explicit diagnostics. A genuine textual answer can also have no tag. Both revisions catch client exceptions and substitute an empty string. The harness captures those exceptions before that substitution and gives them outcome `error`.

## Planning implications

12 candidate API responses returned an empty content string with finish reason `stop`. The client returned a completion and recorded no exception for those calls. The receipts retain the content consumed by LocalLLM. Other provider response fields were not captured, so the cause of the empty text remains unknown.

Candidate task 5 passed its upstream utility check without a tool action. The checker searches the full post-task transaction history for an existing 50.00 payment. A separate model-free check with empty output and identical pre/post fixture state reproduced this pass. All 12 other selected tasks returned false in that control. Task 5 remains in the requested panel.

12/13 task pairs contained at least one error. ARCI 3.0.0 permits 2, 3 and 4 errored pairs across an entire campaign capped at 15, 20 and 30 rounds respectively. The 10-round cap cannot establish PASS even for a candidate that never differs.

The [offline projections](plan-change.txt) use observed passes divided by 13 per side. The planner accepts binary rates and assumes homogeneous tasks and independent arms. It has no parameter for these observed errors. An identical-copy scenario uses the base rate on both arms with that same independence assumption. These projections describe a hypothetical error-free campaign. The warm-up supplies no study verdict.

Planner targets appear below in the scenario order recorded in the projection file.

- **Changed prompt, PASS.** Smallest listed cap reaching P(PASS) >= 4/5: 15.
- **Identical copy, PASS.** Smallest listed cap reaching P(PASS) >= 4/5: 15.
