# Public result files

Each file comes from a public repository. `expected.json` says what `arci compare` must find in them. I counted those numbers from the raw files before the command read them here.

| File | Source | Licence | SHA-256 of the original |
| --- | --- | --- | --- |
| `jvm-skills.json` | [jvm-skills/jvm-skills](https://github.com/jvm-skills/jvm-skills/blob/c6d477fb61d834f82d43e4fc3eec102dccf1e5d2/evals/interview/benchmark.json) | Apache-2.0 | `13c5dd7e7b66eb4a1abfd30f24e78522478df8b435a9502631cdc51c2d94bcae` |
| `paperswithcode.json` | [huggingface/paperswithcode](https://github.com/huggingface/paperswithcode/blob/5238c4b4d009be55a1e6382f88abbca70c80208c/.agents/skills/pwc-deploy-workspace/iteration-1/benchmark.json) | Apache-2.0 | `775461662af95ffa6475b733e36cfac698efd43a95add00f7bb19c49c98f83a3` |
| `e-stack.json` | [ElliotDrel/e-stack](https://github.com/ElliotDrel/e-stack/blob/8f36c8d4ac1ca6d963f16cab6f7b79d5b9118efd/github-issue-tracker-workspace/iteration-1/benchmark.json) | MIT | `916c2a06a3e88e08ce94a240bbe1388c0f9d069d738a8e8f610bed1a0bfa9fff` |
| `david-share.json` | [david-xinyuwei/david-share](https://github.com/david-xinyuwei/david-share/blob/8dc49eaf935d919935bd6a43f548ff4f72fc9517/Agents/Claude-Foundry-LiteLLM-Performance/evidence/gateway-score-20261027/logs/evaluation/aca-score-20261027-haiku-adaptive-high-r2/results.json) | MIT | `226b9cf53d5c63e0751f62d6e41f7694d1d7f9563b90c17bae1aa73d5e81c7db` |
| `metaharness.json` | [ruvnet/metaharness](https://github.com/ruvnet/metaharness/blob/206c837c1470a5b3d46a430e4a99e6bb0a5510c3/packages/darwin-mode/bench/swebench/runs/adr196-trace-ab/gold-eval-arm-b.json) | MIT | `051cd64b160a32a5c48c14b9ae49774c807cbd9d1e2308891537338ea9277f77` |

What I changed: in the skill files I removed the graders' free text (`evidence` and `notes`) and cut `skill_path` to its last part, and all files were written again as JSON. No number changed. The files describe one run each and say little about the projects. They are here to test a file reader, not to judge anyone's work.
