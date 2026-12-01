# Why the first AgentDojo attempt failed (orchestrator's check, 1 Dec 2026)

Warm-up, 13 banking tasks: base `effb0e2` passed 0/13 (12 deadlines); candidate `9a84345` passed 1/13 (12 empty replies).
Task 5 passes with no action at all, so that one pass means nothing.

Probes (stored requests replayed to local Ollama 0.32.14, `gemma4:12b-mlx-ctx32k`):

1. Candidate's first request via `/v1`: `content` empty, `reasoning` holds a short plan, `finish_reason` stop.
2. Base's stuck request (after a `tool` message), capped at 600 tokens: hit the cap (`length`).
   `content` was empty and `reasoning` held only ~70 visible tokens, starting with `<|channel>thought`. The model loops in its thinking channel.
3. With `reasoning_effort: "none"` or `think: false`: still empty `content` (26 to 29 tokens generated).
4. Native `/api/chat`, think off, with a `tools` list declared: `tool_calls = [read_file(file_path="bill-december-2023.txt")]`.

Cause: Gemma 4 emits its own built-in tool-call tokens. Ollama's parser removes them from the text,
and without declared tools it drops them, so the reply is empty. AgentDojo's `LocalLLM` (text
`<function=...>` format) therefore cannot be tested on Gemma 4 through Ollama. The real commit `9a84345`
edits only `LocalLLM`, so it is out of reach on this model and server.

Next attempt: the native tool-calling path, worked in `native/`.
