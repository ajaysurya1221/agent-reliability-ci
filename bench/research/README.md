# Research reports

Independent research reports for the next engineering cycle. They are records, not specifications: where a report and a frozen file disagree, the frozen file wins.

| Report | What it covers |
|---|---|
| [PR 96 and the low-disagreement frontier](PR%2096%20and%20the%20low-disagreement%20frontier.md) | Review of PR #96; the 0.75× deficit; embedded workloads; the failed B/200/2 BLOCK guard; the evidence-preserving wager; achievable limits; recommendations (§9) |
| [Ledger PRs review and low-disagreement research](Ledger%20PRs%20review%20and%20low-disagreement%20research.md) | Review of PRs #91–#94 (the 20K + 60 launch ledger) and its release fixes; earlier low-disagreement research |

[`pr96-research-code.tar.gz`](pr96-research-code.tar.gz) holds the scripts and summary results behind the PR 96 report: 718 files from the six investigations, the six referees and the fact-check. It also includes `ARCHIVE_README.md` with entry points and run instructions. Raw simulation tapes, files over 3 MB and downloaded papers are left out; the scripts regenerate them. Extract it outside the repository root, for example `tar -xzf bench/research/pr96-research-code.tar.gz -C /tmp/pr96-research`. The scripts are research code, not part of ARCI, and are not covered by its lint, type or test rules. Never use them on evaluation draws.

The scripts behind the ledger review are not stored here. That report gives the commands and seeds needed to regenerate its numbers from the PR checkouts.
