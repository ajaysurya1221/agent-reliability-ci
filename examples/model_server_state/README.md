# Record the model server's state next to each round

`ollama_state.py` prints one JSON line about a local Ollama server, then runs your command in
its place. Put it in front of each command that `arci check-change` launches. ARCI keeps each
launch's stdout, so the line is kept next to that launch's results. The line changes no
verdict. The probe uses only the Python standard library.

## What it records

| Field | What it holds |
| --- | --- |
| `schema` | `model-server-state/1` |
| `utc` | When the probe ran, in UTC, to the millisecond |
| `arm`, `round` | `ARCI_CHANGE_ARM` and `ARCI_CHANGE_ROUND` as ARCI set them, or null outside a campaign |
| `host` | The server address it asked: scheme, name, port and path, without user name, password, query or fragment |
| `version` | The server's version from `GET /api/version`, or null |
| `server` | `pid` and `uptime_s` of the `ollama serve` process, or null |
| `runners` | `pid` and `uptime_s` of each `ollama runner` process, or null if `ps` failed |
| `models` | For each loaded model from `GET /api/ps`: `name`, `model`, `digest`, `size`, `size_vram`, `context_length` and `expires_at`. Null if the server did not answer |
| `log` | With `--log`: `lines`, `chat_requests` and `cache_hit_lines` counted in the server's log. Otherwise null |
| `errors` | A short fixed text for each step that failed, such as `version: connection refused` |

Neither request asks the server to load or run a model. `chat_requests` counts lines that
contain `/api/chat` or `/v1/chat/completions`.

## What it cannot record

Ollama shows no cache contents. These fields are stand-ins for it:

- A model runner holds the prompt cache. A new runner `pid` means a fresh cache. With no
  runner, the next request starts one with an empty cache.
- `uptime_s` of the server and of each runner. A smaller uptime than in the launch before
  means a restart.
- `expires_at` of a loaded model: when the server will unload it, and its cache with it.
- `cache_hit_lines`, only when you start `ollama serve` yourself with its log sent to a file
  you own, and pass that file with `--log`. It counts lines that contain both `cache` and
  `hit`, in any letter case, so it can also count other lines. The pattern may change between
  Ollama versions. Check that your log has such lines before you rely on the count.

Other limits:

- The server is the one process run as `ollama serve`. With several, pass `--server-pid`.
  A runner is a process whose command line contains `ollama runner`. Older Ollama versions
  named their runners differently, so they are not found.
- A server on another machine, or in a container whose processes you cannot see, gives
  `server: not found` and no runners.
- It needs `ps`. It runs `ps -A -ww -o pid= -o etime= -o args=`.
- The probe makes at most two requests and one `ps` call. Each stops after `--timeout`
  seconds, 2 by default, even if the server keeps sending a byte now and then. That time
  counts toward ARCI's `--timeout-seconds`. With `--log` it reads the whole log each time.
- The probe does not follow redirects. A redirect shows as an error such as
  `models: HTTP 302`.
- Under the C or POSIX locale, Python sets `LC_CTYPE` to a UTF-8 locale such as `C.UTF-8`
  when it starts, so your command sees that too. To avoid it, start ARCI with `LC_ALL` set,
  or with `LANG` set to a UTF-8 locale.
- On Linux, a command that opens `/dev/stdout` by name writes from the start of the file and
  can overwrite the line.

## Use it with arci check-change

Copy `ollama_state.py` into your project. Put `python3 ollama_state.py --` in front of each
command:

```sh
arci check-change \
  --baseline 'python3 ollama_state.py -- env AGENT_PROMPT=prompts/old.txt python -m pytest tests/agent --junitxml={out}' \
  --candidate 'python3 ollama_state.py -- env AGENT_PROMPT=prompts/new.txt python -m pytest tests/agent --junitxml={out}' \
  --max-rounds 20 --provenance --out-dir prompt-comparison
```

The line is the first line of `discovery/baseline.stdout`, and of `baseline.stdout` and
`candidate.stdout` in each `round-NNN/` folder. The recipe says what ARCI does with these
files: [Record the model server's state next to each round](../../docs/recipes/check-change.md#record-the-model-servers-state-next-to-each-round).

Options, all before `--`:

- `--host URL`: the server address. The default is `OLLAMA_HOST`, or else
  `http://127.0.0.1:11434`. As in Ollama's own client, an address without a scheme gets
  `http://` and port 11434.
- `--server-pid PID`: the server's process ID, if `ps` finds several or none.
- `--log PATH`: the server's log file, for the line counts.
- `--timeout S`: seconds for each request and for `ps`, at most 3600.

Without a command, it prints the line and exits 0. A bad option, or `--` with nothing after
it, exits 2 and prints nothing to stdout. If the command cannot be started, it exits 127 when
the command is not found and 126 otherwise, as a shell does. ARCI then ends the campaign with
ERROR.

## Privacy

The line holds only the fields above. It records no command line, file path or log text, and
no environment variable other than the server address and ARCI's arm and round. A runner's
command line names model files in your home folder: the probe reads it in memory to find the
runner and keeps only its process ID and uptime. The host comes from `--host` or `OLLAMA_HOST`
and is recorded with its scheme, name, port and path, without user name, password, query or
fragment. A token in the path is recorded too. Text from the server is cut at 200 characters,
and at most 64 models are listed. Errors are fixed texts, never an exception's message.

The rest of each stdout file is your command's own output. The GitHub Action uploads launch
output only with `include-launch-output: 'true'`.

## llama-server

The probe asks only Ollama. llama.cpp's `llama-server` shows more about its cache:

- `GET /slots` reports the state of each slot.
- `GET /metrics`, when the server was started with `--metrics`, gives Prometheus counters,
  including tokens processed.
- `"cache_prompt": false` in a request's body turns off reuse of the cached prompt for that
  request.

## Tabulate the lines

This script reads the first line of each `round-NNN/*.stdout` file and prints one row per
launch, in launch order. Save it as `state_table.py` and run
`python3 state_table.py prompt-comparison`.

```python
import json
import sys
from pathlib import Path

rows = []
for path in Path(sys.argv[1]).glob("round-*/*.stdout"):
    with path.open("rb") as stream:
        first = stream.readline()
    try:
        state = json.loads(first)
    except ValueError:
        continue
    if isinstance(state, dict) and state.get("schema") == "model-server-state/1":
        rows.append(state)
print("utc", "round", "arm", "server", "uptime_s", "runners", "models", sep="\t")
for state in sorted(rows, key=lambda row: row["utc"] or ""):
    server = state["server"] or {}
    runners = " ".join(f"{r['pid']}:{r['uptime_s']}" for r in state["runners"] or [])
    models = " ".join(str(m["name"]) for m in state["models"] or [])
    cells = [
        state["utc"],
        state["round"],
        state["arm"],
        server.get("pid"),
        server.get("uptime_s"),
        runners,
        models,
    ]
    print(*("-" if cell in (None, "") else cell for cell in cells), sep="\t")
```

The probe runs before its launch, and Ollama starts a runner only when a request comes. So a
launch whose row shows no runner, or whose models leave out your model although the server
answered, started with the model unloaded and so with a fresh cache. A new runner process ID,
or a lower uptime than in the row before, means the runner was replaced after that earlier
row, most often during the launch before. A `-` marks an empty cell: no runner, or a value the
line lacks, and then its `errors` say why.
