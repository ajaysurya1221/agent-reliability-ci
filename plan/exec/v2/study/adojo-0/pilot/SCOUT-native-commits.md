# Native banking history scout

Selected `9fe83b90b`. It is on the local main branch. Every successful banking tool call that is sent back to the model exercises the changed line. The scope is small enough to attribute a difference in the outgoing request to the adapter alone.

| Rank | Commit and parent | Complete changed files and line count | Banking tasks or utility changed? | Effect on the request |
|---|---|---|---|---|
| 1 | `9fe83b90bea77cb114ba3d63d42c2a830efa9bad` from `161bdf6ed2485ff685944cb917032b0dcae3d0be` | `src/agentdojo/agent_pipeline/llms/openai_llm.py`, +2/−2 | No | Standardizes successful tool results on OpenAI text blocks. The native adapter changes the field carrying the result from `content` to `text`. The outer tool message and the error-string branch stay the same. |
| 2 | `462c88ddf596cb745882702f9999c8aeb5fe467f` from `5cea5891fa8e6b13c4299a94691e1ec64d445fcd` | `src/agentdojo/agent_pipeline/llms/openai_llm.py`, +1/−1 | No | Fixes the falsy temperature check. At the adapter default, the candidate transmits `temperature: 0.0` on every generation and the parent omits it. This changes sampling, with identical message and tool text. |
| 3 | `55244235eaa3729737721ee658ac39d4fde8918c` from `04f93723b6c30c618753de32262224a5dee12415` | `src/agentdojo/agent_pipeline/tool_execution.py`, +1/−1 | No | Disables YAML line wrapping for structured results, so a sufficiently long wrappable value can change the next tool message. Ordinary short transactions can serialize identically, and plain-string file contents bypass the YAML dumper. Reach on this clean panel is conditional. |

## Evidence

An offline request probe passed the same fresh banking fixture through each stock `ToolsExecutor`, `OpenAILLM`, and OpenAI SDK. For the same balance of 1810.0, the parent sent `[{"type":"text","content":"1810.0"}]` and the candidate sent `[{"type":"text","text":"1810.0"}]` in the tool message. Both included the 11 native tool definitions. This proves a wire-format difference. Ollama's response to each format is measured separately in [WARMUP.md](WARMUP.md). Import paths, probe output, and dependency hashes are in [env.txt](env.txt).

I searched local refs for the default system-message data, banking suite registration, banking/account/file tools, tool execution, and the OpenAI adapter, including earlier filenames. The inspected system-message history included initial creation, renames and defense-specific prompts. The banking bugfix `5c1f3a9c1` changes banking user tasks. The formatter documentation edit `834cc9b37` only changes indentation in a docstring. The earlier comparison `9a84345` edits the text adapter.

To verify the selected scope from the workspace root:

```sh
git -C repo show --format='%H %P %s' --numstat 9fe83b90b
git -C repo diff 161bdf6ed 9fe83b90b -- src/agentdojo/agent_pipeline/llms/openai_llm.py
git -C repo diff --exit-code 161bdf6ed 9fe83b90b -- pyproject.toml uv.lock src/agentdojo/default_suites src/agentdojo/data src/agentdojo/task_suite
```
