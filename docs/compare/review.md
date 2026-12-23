# Review a model change

Open the [sample decision](https://arcievals.com/compare/#memo) or read its
[inputs and calculations](sample.md). The example uses synthetic support
tasks and fictional prices. You can reproduce it without sharing your logs.

1. **Check required tasks.** Both versions passed 388 of 445 attempts.
   On account recovery, Support A passed three of five attempts and Support B
   passed none. Require a separate check if recovery must always work.
2. **Check the inputs.** In the [Switch worksheet](https://arcievals.com/switch/),
   enter the volume, price per request and recovery cost for each workflow.
   Change one assumption at a time. Record the value at which savings disappear.
3. **Choose a follow-up test.** Fix the tasks, grader, permitted drop and
   budget before collecting fresh pairs. The saved comparison cannot
   establish what caused the score changes.
4. **Inspect the brief.** Export Markdown or print to PDF if useful. Review
   the numbers and remove private details before sharing. Disable print headers
   if a local file path would be sensitive.

Older links to a written review now open the sample decision.
