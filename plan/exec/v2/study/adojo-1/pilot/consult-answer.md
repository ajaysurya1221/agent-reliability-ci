**Rank: C → D → B → A. Skip the 1/20 rerun.**

1. **C. Report AgentDojo-0 and close the suite-average question.** Both controls gave their expected verdicts. On the real commit, the old version passed 273/360 runs and the new version passed 240/360. The observed loss was 9.2 percentage points. At the registered 10-point margin, the verdict was **INCONCLUSIVE**. The task breakdown explains why the average deserves care. Task 2 fell from 22/30 to 0/30 while task 3 rose from 12/30 to 30/30.

2. **D. For the next AgentDojo experiment, replicate one task-level finding.** I’d pick task 2 and disclose exactly why it was selected. Register one directional test on fresh paired runs at the original 10-point margin, freeze the cap and runtime configuration, and exclude all discovery runs from scoring. A BLOCK would establish a regression on task 2 under the registered conditions. That is a new, narrower question. Selecting several tasks and reporting whichever blocks would require multiplicity control for that claim.

3. **B. Screen tau-bench before Aider.** Use a trace to verify that the edited description reaches Gemma, then check that the baseline can complete the affected workflow with Gemma playing the customer. Keep those feasibility runs outside scoring. Aider comes later given its Docker and RAM costs.

4. **A. Check reach before spending the hour.** Replay captured tool results through both serializers and compare the model-visible text. If the inputs match throughout, document that finding. An expected PASS adds little beyond the identical-copy control.

**First concrete step:** package the registered manifest, paired outcomes, both recount commands and the three verdicts together. Label the task table exploratory. Choosing 1/20 after seeing 9.2 points changes the decision criterion. Even there, only 60/200 simulated campaigns blocked by 120 rounds, an 18-hour cap, and the observed campaign variation limits that forecast.