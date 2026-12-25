# Claude plugin evals whose run crashed

Two real result files from public repositories. In both, the only run stopped before Claude answered, so Claude Code wrote an error text, no grader results and an empty trace path.

| File | Source | Claude Code | What stopped it |
| --- | --- | --- | --- |
| `config-refused.json` | [frankbria/ralph-claude-code](https://github.com/frankbria/ralph-claude-code/blob/89d7c81c2e316ef3f53edf211f10a0c1db85a141/packages/adapter-claude-code/evals/results/2026-12-13T06-02-53-149Z/aggregate-result.json), MIT, copyright 2025 Frank Bria | 2.1.337 | a setting that a case may not change |
| `sandbox-refused.json` | [stylusnexus/agent-armor](https://github.com/stylusnexus/agent-armor/blob/cd6ebb5c8170981291d415e440a48047b08e5ec3/.agents/skills/agent-armor-tools/evals/results/2026-09-18T22-12-50-202Z/aggregate-result.json), MIT, copyright 2026 Stylus Nexus Holdings LLC | 2.1.277 | the sandbox could not start |

One change was made to each file: the folder paths in `suite.root` and `suite.plugins[].path` were cut to their last part. The SHA-256 of the originals is `0a9559feca42d93e742fbcac862d187aa002242fd971ef6718b7461b1434d413` and `9debf5b5ebe8c4ca7580fb795f786fd37fbab63b819688ba9490e7cf183435be`.

Both projects use the MIT License: permission is granted, free of charge, to use, copy, modify and distribute the software, provided that the copyright notice and this permission notice are included. The software is provided "as is", without warranty of any kind.
