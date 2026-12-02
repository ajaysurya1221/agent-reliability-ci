You are a consultant. Read-only. No network. Answer in under 350 words.

Context: ARCI (`agent-reliability-ci`, released 3.0.0) runs `check-change`, a paired sequential test (two betting
e-processes, stakes 1/4 and 1/2, alpha 1/20, a look after each round). It gives PASS (mean loss below the margin), BLOCK
(loss above it) or INCONCLUSIVE at the round cap. The owner's goal is technical wins for ARCI: clear, honest,
reproducible results on real open-source agent projects. Hardware: one 24 GB laptop, local Gemma 4 12B through Ollama,
one request at a time, about 9 minutes per round of 12 paired task runs.

Just finished, study AgentDojo-0 (banking suite, 12 tasks, margin 1/10, registered first, two recounts):
- identical copy: PASS at round 5 (38 vs 42 of 60);
- planted break (tool results cut to 60 characters): BLOCK at round 3 (24 vs 6 of 36);
- real commit `462c88d` (now sends temperature 0) vs parent: INCONCLUSIVE after 30 of 30 rounds, 4 h 26 min.
  Old 273/360, new 240/360, observed loss 9.2 points. Per task old·new of 30: 0 19·30, 1 16·0, 2 22·0, 3 12·30,
  4 24·30, 5 30·30, 6 28·30, 7 30·30, 11 24·7, 12 20·22, 13 30·30, 14 18·1. Temperature 0 was not fully repeatable
  across campaigns (task 0: 7/10 in one campaign, 30/30 in another).

I proposed AgentDojo-1: the same commit, fresh runs, margin 1/20. The owner said yes. Then I checked:
- released planner, observed rates and agreement: P(BLOCK) 0.08 by 20 rounds, 0.12 by 30; it cannot enumerate beyond.
- my simulation (per-task Bernoulli at the A-REAL rates, 200 campaigns scored by released `arci verdict`):
  at 1/20, BLOCK by round 30 in 9/200, by 60 in 26/200, by 120 in 60/200; at 1/10, 0/200 decide by 120.
So I will not run it.

Other options I see:
(A) AgentDojo-1 on the only other usable native real commit, `5524423` (disables YAML line wrapping in tool results;
    reach on these tasks is conditional, likely near no-op): expected fast PASS, about 1 hour.
(B) Move to the next project on the shortlist: tau-bench (one-line tool description change `edad7fc`; hard for a 12B
    model, Gemma also plays the customer) or Aider (real prompt changes; needs Docker, RAM pressure).
(C) Report AgentDojo-0 as is and stop AgentDojo.
(D) Anything better you see, for example a design that turns AgentDojo-0's per-task finding into a decisive registered
    test without changing the question after seeing the data.

Questions: rank the options for the owner's goal, and say what the first concrete step should be. Flag any statistical
or honesty problem in the options (for example, choosing a margin or a task subset after seeing data). Be direct.
