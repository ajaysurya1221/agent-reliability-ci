"""Records whole launches of the cases of miro-mcp-server, as PLAN.md says.

    python -m bench.case_history.miro.record texts CLONE FOLDER VERSION...
    python -m bench.case_history.miro.record run CLONE FOLDER URL ROUNDS VERSION...
    python -m bench.case_history.miro.record write FOLDER [TO]

CLONE is a git clone of https://github.com/olgasafonova/miro-mcp-server. The first command needs Go
and no network. The second one calls the model, and that costs money. It takes the key from
ANTHROPIC_API_KEY and goes on after the last complete round. The third one writes launches.csv and
times.csv.
"""

from __future__ import annotations

import csv
import hashlib
import http.client
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path
from random import Random
from typing import Any

HERE = Path(__file__).parent
CASES = "1af8ae869"  # the commit with the cases
MODEL = "claude-haiku-5-5"
LONGEST = 4096  # tokens of an answer, with the thinking
CHOICE = {"type": "auto"}  # "any" would skip the thinking
AT_ONCE = 20
TRIES = 5
NEVER = 0.05  # of the answers of a launch. With more, the service is down, and we stop.
# From evals/claude_selector.go of mediawiki-mcp-server, with "Miro" in place of "MediaWiki".
SYSTEM = (
    "You evaluate tool selection for a Miro MCP server. For each user request, call exactly one "
    "tool that best matches the intent. Use the USE WHEN and NOT FOR sections in tool descriptions "
    "to disambiguate similar tools. Extract argument values from the user request as faithfully as "
    "possible."
)
# Go prints its own list, so the texts and their order are exactly those of the source.
PRINT = """package main

import (
	"encoding/json"
	"os"
)

func main() {
	type tool struct {
		Name        string `json:"name"`
		Description string `json:"description"`
	}
	list := []tool{}
	for _, t := range AllTools {
		list = append(list, tool{t.Name, t.Description})
	}
	out := json.NewEncoder(os.Stdout)
	out.SetEscapeHTML(false)
	_ = out.Encode(list)
}
"""

Tools = list[dict[str, str]]
Cases = dict[str, tuple[str, str]]  # the question and the right tool


# ---- the project -------------------------------------------------------------------------------


def git(clone: Path, *args: str) -> str:
    command = ["git", "-C", str(clone), *args]
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout


def texts(clone: Path, version: str) -> str:
    """The name and the description of each tool."""
    with tempfile.TemporaryDirectory() as made:
        folder = Path(made)
        for name in git(clone, "ls-tree", "--name-only", version, "tools/").split():
            if re.fullmatch(r"tools/definitions(_\w+)?\.go", name) and "_test" not in name:
                source = git(clone, "show", f"{version}:{name}")
            elif name == "tools/search.go":  # one more tool stands here, between other code
                parts = re.findall(
                    r"^(?:const ToolSearchName = .*|var SearchToolSpec = (?s:.*?)^\})$",
                    git(clone, "show", f"{version}:{name}"),
                    re.MULTILINE,
                )
                source = "\n\n".join(["package tools", *parts])
            else:
                continue
            source = re.sub(r"^package tools$", "package main", source, flags=re.MULTILINE)
            (folder / Path(name).name).write_text(source, encoding="utf-8")
        (folder / "print.go").write_text(PRINT, encoding="utf-8")
        (folder / "go.mod").write_text("module texts\n\ngo 1.24\n", encoding="utf-8")
        offline = {**os.environ, "GOPROXY": "off", "GOTOOLCHAIN": "local", "GOFLAGS": "-mod=mod"}
        return subprocess.run(
            ["go", "run", "."], cwd=folder, env=offline, check=True, capture_output=True, text=True
        ).stdout


def cases(clone: Path) -> Cases:
    """All cases. A question that comes twice counts once."""
    found: Cases = {}
    for test in json.loads(git(clone, "show", f"{CASES}:evals/tool_selection.json"))["tests"]:
        found[test["id"]] = test["prompt"], test["expected_tool"]
    for pair in json.loads(git(clone, "show", f"{CASES}:evals/confusion_pairs.json"))["pairs"]:
        name = " or ".join(tool.removeprefix("miro_") for tool in pair["tools"])
        for number, test in enumerate(pair["tests"], 1):
            found[f"{name} {number}"] = test["prompt"], test["expected_tool"]
    first: dict[tuple[str, str], str] = {}
    for case, (prompt, tool) in found.items():
        first.setdefault((prompt.lower(), tool), case)
    return {case: found[case] for case in first.values()}


# ---- the calls ---------------------------------------------------------------------------------


def request(tools: Tools, prompt: str) -> bytes:
    made: list[dict[str, Any]] = [
        {**tool, "input_schema": {"type": "object", "properties": {}}} for tool in tools
    ]
    made[-1]["cache_control"] = {"type": "ephemeral"}
    return json.dumps(
        {
            "model": MODEL,
            "max_tokens": LONGEST,
            "system": [{"type": "text", "text": SYSTEM}],
            "tools": made,
            "tool_choice": CHOICE,
            "messages": [{"role": "user", "content": prompt}],
        }
    ).encode()


def ask(url: str, body: bytes) -> dict[str, Any]:
    """The first tool that the model picks, or None if no answer came."""
    trouble: list[str] = []
    for tried in range(TRIES):
        if tried:
            time.sleep(2**tried)
        call = urllib.request.Request(
            f"{url}/v1/messages",
            data=body,
            headers={
                "Content-Type": "application/json",
                "anthropic-version": "2026-10-21",
                "x-api-key": os.environ.get("ANTHROPIC_API_KEY", ""),
            },
        )
        try:
            with urllib.request.urlopen(call, timeout=120) as reply:
                answer = json.load(reply)
            picked = [block["name"] for block in answer["content"] if block["type"] == "tool_use"]
            return {
                "tool": picked[0] if picked else "",
                "picked": len(picked),
                "thought": any(block["type"] == "thinking" for block in answer["content"]),
                "stop": answer["stop_reason"],
                "model": answer["model"],
                "usage": answer["usage"],
                "trouble": trouble,
            }
        except urllib.error.HTTPError as error:
            said = f"{error.code} {error.read()[:300].decode('utf-8', 'replace')}"
            if error.code in {400, 401, 402, 403, 404, 413}:  # another try cannot help
                raise SystemExit(f"stopped: {said}") from None
            trouble.append(said)
        except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError) as error:
            trouble.append(f"{type(error).__name__} {error}"[:300])
    return {"tool": None, "trouble": trouble}


def launch(url: str, tools: Tools, asked: Cases, chance: Random) -> dict[str, Any]:
    """All cases once, in a random order. The first call is alone, so that it can fill the cache."""
    order = chance.sample(sorted(asked), len(asked))
    bodies = [request(tools, asked[case][0]) for case in order]
    begun = time.time()
    got = [ask(url, bodies[0])]
    if got[0]["tool"] is None:
        raise SystemExit(f"stopped, no answer: {got[0]['trouble'][-1]}")
    with ThreadPoolExecutor(AT_ONCE) as pool:
        got += pool.map(partial(ask, url), bodies[1:])
    never = sum(one["tool"] is None for one in got)
    if never > NEVER * len(asked):
        raise SystemExit(f"stopped, {never} answers never came")
    answers = {case: {"right": asked[case][1], **one} for case, one in zip(order, got, strict=True)}
    return {"begun": begun, "ended": time.time(), "answers": answers}


def order(number: int, versions: Sequence[str]) -> list[str]:
    """Random in the odd rounds. Each even round has the reverse order of the one before."""
    drawn = Random(f"round {(number + 1) // 2}").sample(versions, len(versions))
    return drawn if number % 2 else drawn[::-1]


def run(clone: Path, folder: Path, url: str, rounds: int, versions: Sequence[str]) -> None:
    known: dict[str, str] = {v: (folder / "texts" / f"{v}.json").read_text() for v in versions}
    tools: dict[str, Tools] = {v: json.loads(text) for v, text in known.items()}
    names = [{tool["name"] for tool in tools[v]} for v in versions]
    asked = {
        case: (prompt, right)
        for case, (prompt, right) in cases(clone).items()
        if all(right in have for have in names)
    }
    settings = json.dumps(
        {
            "model": MODEL,
            "longest": LONGEST,
            "choice": CHOICE,
            "instruction": hashlib.sha256(SYSTEM.encode()).hexdigest(),
            "cases": hashlib.sha256(json.dumps(asked).encode()).hexdigest(),
            "texts": {v: hashlib.sha256(text.encode()).hexdigest() for v, text in known.items()},
        },
        indent=1,
    )
    kept = folder / "settings.json"
    if kept.exists() and kept.read_text() != settings:
        raise SystemExit(f"stopped: {kept} is from other settings")
    kept.write_text(settings)
    print(len(asked), "cases,", len(versions), "versions", flush=True)

    launches = folder / "launches"
    launches.mkdir(exist_ok=True)
    for number in range(1, rounds + 1):
        done, part = launches / f"{number:02}", launches / f"{number:02}.part"
        if done.exists():
            continue
        if part.exists():  # the round was interrupted. Keep it aside and play it again as a whole.
            part.rename(launches / f"{number:02}.broken-{time.time():.0f}")
        part.mkdir()
        for version in order(number, versions):
            result = launch(url, tools[version], asked, Random(f"{version} {number}"))
            (part / f"{version}.json").write_text(json.dumps(result), encoding="utf-8")
            never = sum(one["tool"] is None for one in result["answers"].values())
            seconds = result["ended"] - result["begun"]
            print(f"round {number}, {version}: {seconds:.1f} s, {never} never came", flush=True)
        part.rename(done)


# ---- the files for the report ------------------------------------------------------------------


def write(folder: Path, to: Path = HERE) -> None:
    """One letter for each round, P for the right tool and f for all else."""
    versions: list[str] = list(json.loads((folder / "settings.json").read_text())["texts"])
    letters: dict[str, dict[str, str]] = {}
    times: list[Sequence[object]] = []
    begun = 0.0
    done = sorted(p for p in (folder / "launches").iterdir() if re.fullmatch(r"\d+", p.name))
    for path in done:
        found: Mapping[str, Any] = {
            v: json.loads((path / f"{v}.json").read_text(encoding="utf-8")) for v in versions
        }
        for version in sorted(versions, key=lambda v: found[v]["begun"]):
            one = found[version]
            begun = begun or one["begun"]
            never = none = 0
            for case, answer in one["answers"].items():
                row = letters.setdefault(case, dict.fromkeys(versions, ""))
                row[version] += "P" if answer["tool"] == answer["right"] else "f"
                never += answer["tool"] is None
                none += answer["tool"] == ""
            seconds = f"{one['ended'] - one['begun']:.1f}"
            times.append(
                [int(path.name), version, f"{one['begun'] - begun:.0f}", seconds, never, none]
            )
    with (to / "launches.csv").open("w", encoding="utf-8", newline="") as out:
        table = csv.writer(out, lineterminator="\n")
        table.writerow(["case", *versions])
        table.writerows([case, *letters[case].values()] for case in sorted(letters))
    with (to / "times.csv").open("w", encoding="utf-8", newline="") as out:
        table = csv.writer(out, lineterminator="\n")
        table.writerow(["round", "version", "begun", "seconds", "never came", "no tool"])
        table.writerows(times)


def main(argv: Sequence[str]) -> None:
    match argv:
        case ["texts", clone, folder, *versions]:
            place = Path(folder, "texts")
            place.mkdir(parents=True, exist_ok=True)
            for version in versions:
                (place / f"{version}.json").write_text(texts(Path(clone), version), "utf-8")
        case ["run", clone, folder, url, rounds, *versions]:
            run(Path(clone), Path(folder), url, int(rounds), versions)
        case ["write", folder, *to]:
            write(Path(folder), *map(Path, to))
        case _:
            raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
