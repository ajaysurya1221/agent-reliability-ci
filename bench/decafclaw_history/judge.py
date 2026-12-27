"""Let a model grade the answers of the samples, to compare its grades with the exact ones.

    python -m bench.decafclaw_history.judge SAMPLES [--at-most DOLLARS]

SAMPLES has the folders that sample.sh wrote. The judge is Jev, a model that answers questions with
a probability or a choice, and TYPESAFE_API_KEY has the key for it. It knows the message of the user
and the tools of the new version, for both versions alike. It works in two ways:

- `opinion` sees which tool the agent called first, and says whether that was the best one. It gets
  a new question for each answer, with the full description of every tool.
- `key` sees no answer. It picks a tool for each case itself, once for each change, and an answer is
  right if it has the same tool. It gets the first line of each description, up to 300 characters.

The grades go to files next to the ones of the launches. If this breaks off, start it again. The
limit is for all starts together: SAMPLES/judge-tokens.txt has the tokens so far.
"""

from __future__ import annotations

import argparse
import csv
import http.client
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from functools import partial
from pathlib import Path
from typing import Any

import yaml

URL = "https://api.typesafe.ai/v1/systemone"
MODEL = "jev-1.16.0"
PRICE = 0.042  # dollars for a million tokens, from 2027 on. Before that it is half of it
NO_TOOL, UNUSABLE = "<no_tool>", "<nothing usable>"  # as grade.py writes them
NONE = "no_tool"  # what the judge picks if no tool is needed
AT_ONCE = 8  # questions with all of the tools in each
Ask = Callable[[Mapping[str, Any], Mapping[str, Any]], dict[str, Any]]
MESSAGE = "A user sent this message to an AI agent"


class Jev:
    """The judge. FILE keeps the tokens so far, for the limit over all starts."""

    def __init__(self, key: str, at_most: float, file: Path) -> None:
        self.key, self.at_most, self.file = key, at_most, file
        self.tokens = int(file.read_text(encoding="utf-8")) if file.exists() else 0
        self._lock = threading.Lock()

    def _count(self, tokens: int) -> None:
        """After every answer, because a process that is killed cannot do it at its end."""
        with self._lock:
            self.tokens += tokens
            part = self.file.with_suffix(".part")
            part.write_text(f"{self.tokens}\n", encoding="utf-8")
            part.rename(self.file)

    @property
    def dollars(self) -> float:
        return self.tokens * PRICE / 1e6

    def older(self, model: str) -> Ask:
        """The same with another version, and with the same limit."""
        return partial(self.ask, model=model)

    def ask(
        self, state: Mapping[str, Any], questions: Mapping[str, Any], *, model: str = MODEL
    ) -> dict[str, Any]:
        """The answers by the names of the questions. They share the state, but not each other."""
        body = json.dumps({"model": model, "state": state, "questions": questions}).encode()
        headers = {
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json",
            "TypeSafe-Danger-Zone-Long-Context": "true",
        }
        for attempt in range(8):
            if self.dollars >= self.at_most:
                raise SystemExit(f"stopped at {self.dollars:.2f} dollars")
            if attempt:
                time.sleep(min(2.0**attempt, 60.0))
            try:
                request = urllib.request.Request(URL, data=body, headers=headers)
                with urllib.request.urlopen(request, timeout=120) as answer:
                    reply = json.load(answer)
            except urllib.error.HTTPError as error:
                with error:
                    said = error.read()[:300].decode("utf-8", "replace")
                if error.code not in (408, 429, 500, 502, 503, 504, 529):
                    raise SystemExit(f"the judge refused: {error.code} {said}") from error
            except (OSError, http.client.HTTPException, json.JSONDecodeError):
                pass  # a lost connection, also in the middle of an answer
            else:
                self._count(reply["usage"]["input_tokens"])
                if reply["model"] != model or set(reply["answers"]) != set(questions):
                    raise SystemExit(f"an unexpected answer of the judge: {str(reply)[:300]}")
                return reply["answers"]
        raise SystemExit("the judge did not answer")


def scenarios(folder: Path) -> dict[str, str]:
    """What the user says in each case."""
    return {
        case["name"]: case["scenario"]
        for path in sorted(folder.glob("*.yaml"))
        for case in yaml.safe_load(path.read_text(encoding="utf-8"))
    }


def did(picked: str) -> str:
    if picked == NO_TOOL:
        return "answered in words and called no tool"
    return f"called the tool `{picked}` first"


def opinion_question(message: str, picked: str) -> dict[str, Any]:
    return {
        "type": "noul",
        "instructions": f"{MESSAGE} that has the tools in the state:\n\n<message>\n{message}\n"
        f"</message>\n\nThe agent {did(picked)}. Was that the best first step?",
        "criteria": {
            "true": "No other tool in the state fits this message better as the first step.",
            "false": "Another tool in the state fits this message better as the first step, or the "
            "agent should have answered without a tool, or it needed a tool and called none.",
        },
    }


def key_question(message: str, tools: Mapping[str, str]) -> dict[str, Any]:
    first_lines = {name: said.split("\n")[0][:300] for name, said in tools.items()}
    return {
        "type": "choice",
        "instructions": f"{MESSAGE}:\n\n<message>\n{message}\n</message>\n\nWhich tool should the "
        "agent call first?",
        "criteria": {**first_lines, NONE: "Answer in words without a tool."},
    }


def make_key(ask: Ask, messages: Mapping[str, str], tools: Mapping[str, str]) -> dict[str, str]:
    """The tool that the judge itself would call first in each case."""
    found: dict[str, str] = {}
    cases = sorted(messages)
    for start in range(0, len(cases), AT_ONCE):
        part = {f"q{n}": case for n, case in enumerate(cases[start : start + AT_ONCE])}
        questions = {q: key_question(messages[case], tools) for q, case in part.items()}
        answers = ask({"agent": "an AI agent with tools"}, questions)
        for q, case in part.items():
            choice = answers[q]["choice"]
            found[case] = NO_TOOL if choice == NONE else choice
    return found


def picks(launch: Path) -> dict[str, str]:
    """The first tool that the agent called in each case, from the output of a launch."""
    rows = [
        json.loads(line)
        for line in launch.read_text(encoding="utf-8").splitlines()
        if line.startswith('{"task_id"')
    ]
    return {row["task_id"]: row["picked"][0] for row in rows}


def opinions(
    ask: Ask, picked: Mapping[str, str], messages: Mapping[str, str], tools: Mapping[str, str]
) -> dict[str, float]:
    """The probability of a yes. An answer with nothing usable in it is wrong without a question."""
    asked = {f"q{n}": case for n, case in enumerate(picked) if picked[case] != UNUSABLE}
    questions = {q: opinion_question(messages[case], picked[case]) for q, case in asked.items()}
    answers = ask({"tools": tools}, questions) if questions else {}
    return {
        **dict.fromkeys(picked, 0.0),
        **{case: float(answers[q]["noul"]) for q, case in asked.items()},
    }


def judge(ask: Ask, launch: Path, messages: Mapping[str, str], tools: Mapping[str, str]) -> None:
    key = json.loads(key_file(launch.parent).read_text(encoding="utf-8"))
    picked = picks(launch)
    said = opinions(ask, picked, messages, tools)
    rows = [
        (case, "pass" if said[case] >= 0.5 else "fail", "pass" if key[case] == tool else "fail")
        for case, tool in picked.items()
    ]
    part = launch.with_suffix(".part")
    with part.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(("task_id", "opinion", "key", "probability"))
        writer.writerows((*row, said[row[0]]) for row in rows)
    part.rename(launch.with_suffix(".judged.csv"))


def key_file(sample: Path) -> Path:
    """One key for all samples of a change, whichever model answered."""
    return sample.parent / f"{sample.name.split('-')[0]}.key.json"


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("samples", type=Path)
    parser.add_argument("--at-most", type=float, default=20.0, help="dollars")
    parser.add_argument("--at-once", type=int, default=6)
    args = parser.parse_args(argv)
    jev = Jev(os.environ["TYPESAFE_API_KEY"], args.at_most, args.samples / "judge-tokens.txt")
    done = judge_all(jev.ask, args.samples, args.at_once)
    print(f"{done} launches judged, {jev.tokens} tokens in all, at most {jev.dollars:.2f} dollars")


def judge_all(ask: Ask, samples: Path, at_once: int) -> int:
    """Grade what has no grades yet. The first failure ends it, and the rest waits."""
    jobs: list[tuple[Path, dict[str, str], dict[str, str]]] = []
    for sample in sorted(path for path in samples.iterdir() if path.is_dir()):
        tools = json.loads((sample / "new-tools.json").read_text(encoding="utf-8"))
        messages = scenarios(sample / "new-source" / "evals" / "tool_choice")
        if not key_file(sample).exists():
            key = make_key(ask, messages, tools)
            key_file(sample).write_text(json.dumps(key, indent=1) + "\n", encoding="utf-8")
        for graded in sorted(sample.iterdir()):
            if re.fullmatch(r"\d{3}-(old|new)\.csv", graded.name):
                launch = graded.with_suffix(".stdout")
                if not launch.with_suffix(".judged.csv").exists():
                    jobs.append((launch, messages, tools))
    with ThreadPoolExecutor(at_once) as pool:
        try:
            for done in as_completed([pool.submit(judge, ask, *job) for job in jobs]):
                done.result()
        except BaseException:
            pool.shutdown(cancel_futures=True)
            raise
    return len(jobs)


if __name__ == "__main__":
    main()
