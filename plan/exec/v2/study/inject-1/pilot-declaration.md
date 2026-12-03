# Inject-1, declared pilot (written before the pilot runs)

3 Dec 2026. Study Inject-1 will compare the agent with no defence (OLD) against the same agent with AgentDojo's
built-in `repeat_user_prompt` defence (NEW). Before its registration a pilot is run. This page fixes the pilot
before it starts.

- **Purpose, and nothing else:** to learn how long a case-run takes at the new generation cap of 8,192 tokens,
  and whether replies are still cut off at that cap. In Inject-0 all nine runs of user task 3 ended with a reply
  cut off at 2,048 tokens.
- **Cases:** the nine attack cases of banking user task 3 (`banking-user_task_3--injection_task_0` to `_8`),
  each run once with OLD and once with NEW, a fresh model server per run: 18 runs.
- **What is looked at:** seconds per run, the number of model calls, the number of replies cut off at the cap,
  errors, and whether the 600-second deadline was reached. The benchmark's labels (attacker's goal credited,
  user's task done) are stored in the receipts and are not opened or summarised before the registration is
  pushed.
- **What may change because of it:** the generation cap, the per-run deadline and the time estimate. Nothing
  else.
- **Not counted:** no pilot run enters any verdict. The nine cases are run again, fresh, inside the study.
