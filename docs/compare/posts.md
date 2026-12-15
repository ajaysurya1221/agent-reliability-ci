# Discussion drafts

Prepared 13 December 2026. Use only after the public example works at the address below. Check the community's current rules and any earlier thread before posting. Keep the disclosure. No post has been submitted.

## Show HN

**Title**

Show HN: ARCI – Explore what identical AI benchmark scores hide

**URL**

https://ajaysurya1221.github.io/agent-reliability-ci/compare/

**First comment**

I built ARCI Compare. Try the included Terminal-Bench example. Two ForgeCode submissions each passed 364 of 445 trials. Look at `chess-best-move` (0 vs 5 passes), then `regex-chess` (5 vs 2). Across all 89 tasks, 24 pass counts changed.

I wanted to see which results survived a change in how the five attempts were paired. Matching by start order gives 54 disagreements. Reordering attempts within tasks can move that number anywhere from 48 to 56 in steps of two. The 24 changed task counts stay put.

These are public results collected by others. Five attempts aren't enough to declare a task regression. You can also compare two normalized JSONL files locally in the browser. If you try your own files, I'd be interested in the first question the comparison left unanswered. Please leave private data out of comments.

## Reddit discussion

**Title**

How do you decide whether to switch models when the scores are identical but different tasks fail?

**Body**

I'm the maintainer of ARCI. I compared two public ForgeCode submissions to Terminal-Bench 2.0, one with Opus 4.6 and one with GPT-5.4. Both solved 364/445 trials.

Across five attempts on each of 89 tasks, GPT had fewer passes on 13 tasks and more on 11. On `torch-pipeline-parallelism` the count went from 1 to 5. On `qemu-startup` it went from 5 to 3. The other 65 tasks had equal pass counts.

Those are leads to investigate. The jobs were separate, and I can't attribute the differences to the model alone.

If this were your agent, would you rerun everything, give certain tasks a veto, or accept the tie and choose on cost? I'm particularly interested in how you decide which tasks matter **before** you see the comparison.

[Interactive example and local comparison](https://ajaysurya1221.github.io/agent-reliability-ci/compare/) · [Original normalized results and provenance](https://github.com/ajaysurya1221/agent-reliability-ci/tree/v3.10.0/examples/terminal_bench)

---

The [full recount](article.md) includes every changed task and the calculation behind each number. If a forum disallows project links, omit the interactive link where permitted or skip the post. Avoid reposting the same pitch across communities.
