"""Makes the calls of the live test, as PLAN.md says.

    python -m bench.random_order.live.record draw FOLDER CLONE
    python -m bench.random_order.live.record run FOLDER URL [--limit 7] [--anyway]
    python -m bench.random_order.live.record write FOLDER [TO]

`draw` needs the texts of the tools in FOLDER/texts and a git clone of the project (README.md says
how). It calls no model. It lets ARCI build a rule file with a fresh seed for each track, and writes
down everything that is fixed before the first call. `run` calls the model, and that costs money. It
takes the key from ANTHROPIC_API_KEY and never writes it anywhere. It stops before the limit in
dollars, and the same command goes on where it stopped. It also stops if the test can no longer be a
yes, or if the money cannot be enough for the tracks. Then it only goes on with --anyway. `write`
makes the files for report.py.

Every call and every answer is one line in FOLDER/calls.jsonl, written when it happens. Ctrl-C,
`kill` and a closed terminal let the open calls come in, and then nothing that was paid is lost or
paid twice. After `kill -9`, the open calls are lost, and the next start makes them again. At most
60 are open, 15 in each of 4 tracks, and each can cost $0.005. So a hard kill costs at most $0.30.
The next start sees that they were sent and got no reply, and it counts the most for them.
"""

from __future__ import annotations

import argparse
import csv
import fcntl
import json
import math
import os
import re
import shlex
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from collections.abc import Generator, Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager, suppress
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from typing import IO, Any

import yaml

from arci.change_random_order import RandomOrderRule, build_rule
from bench.case_history.miro import record as miro
from bench.random_order.live.design import (
    ADDRESS,
    BLOCK,
    COMMANDS,
    ONLY_NAMED,
    PASS,
    PRICES,
    REQUESTS,
    ROUNDS,
    VERSION,
    Command,
    Track,
    call_cost,
    case_names,
    command_cases,
    command_easy,
    fixed,
    planted_name,
    readings,
    tracks,
)

HERE = Path(__file__).parent
ROOT = HERE.parents[2]
LIMIT = 7.0  # dollars, for all calls
AT_ONCE = 20  # calls of one launch at a time
TRIES = 8
PAUSE = 2.0  # seconds before the second try, and twice as long before each later one
LONGEST_PAUSE = 60  # seconds, also if the service asks for a longer one
TIMEOUT = 120  # seconds for a call
# ARCI must not end a launch while its calls still have tries left. A launch of 40 cases waits for
# one call, and then twice for 20 of them. If the service hangs in every try, that is 57 minutes.
LAUNCH_TIMEOUT = 3600
NEVER = 0.05  # of the answers of a launch. With more, the service is down, and we stop.
STILL_WARM = 240  # seconds. The service keeps the texts of the tools for five minutes.
HOPELESS = {400, 401, 402, 403, 404, 413}  # another try cannot help
OVERLOADED = 529  # the service took the call back, and nobody pays for it
NO_ID = "an answer without an id"
RIGHT = {PASS: 0, BLOCK: 1}  # exit codes of ARCI
# Dollars for a token of each kind: "kept" is new for the service, and it keeps it for later calls.
PRICE: dict[str, float] = dict(zip(("new", "kept", "read", "output"), PRICES, strict=True))

Line = dict[str, Any]


class Stopped(Exception):
    """No more calls now. All that came is saved, and `run` can go on from there."""


# ---- what is fixed before the first call -------------------------------------------------------


def digest(data: bytes | str) -> str:
    return sha256(data.encode() if isinstance(data, str) else data).hexdigest()


def versions() -> list[str]:
    return sorted({VERSION, *(v for command in COMMANDS for v in (command.old, command.new))})


def settings(folder: Path) -> Line:
    """All that decides what is asked and in which order. `run` refuses to start if it changed."""
    texts = {v: (folder / "texts" / f"{v}.json").read_bytes() for v in versions()}
    return {
        "fixed": fixed(),
        "questions": digest((folder / "cases.json").read_bytes()),
        "texts": {version: digest(text) for version, text in texts.items()},
        "tracks": [
            {"name": track.name, "rule_sha256": load_rule(folder, track.name).digest()}
            for track in tracks(case_names())
        ],
    }


def changed(folder: Path) -> list[str]:
    """The program files that changed since the plan. If anything else did, nothing runs."""
    now = json.loads(json.dumps(settings(folder)))  # as it looks after a way through a file
    plan = json.loads((folder / "plan.json").read_text(encoding="utf-8"))
    then, files = (one.get("fixed", {}).pop("files", {}) for one in (plan, now))
    if plan != now:
        raise SystemExit(f"stopped: {folder / 'plan.json'} is from other settings")
    return sorted(name for name in then | files if then.get(name) != files.get(name))


def load_rule(folder: Path, name: str) -> RandomOrderRule:
    path = folder / "rules" / f"{name}.yaml"
    return RandomOrderRule.from_mapping(yaml.safe_load(path.read_text(encoding="utf-8")))


def draw(folder: Path, clone: Path) -> None:
    if (folder / "plan.json").exists():
        raise SystemExit(f"stopped: {folder} already has a plan, and its order must stay")
    found = miro.cases(clone)
    asked = {case: found[case] for case in case_names()}
    for version in versions():
        tools = json.loads((folder / "texts" / f"{version}.json").read_text(encoding="utf-8"))
        missing = {right for _, right in asked.values()} - {tool["name"] for tool in tools}
        if missing:
            raise SystemExit(f"stopped: {version} has no tool {', '.join(sorted(missing))}")
    (folder / "cases.json").write_text(json.dumps(asked, indent=1) + "\n", encoding="utf-8")
    (folder / "rules").mkdir(exist_ok=True)
    null = readings()[0]
    planted = [planted_name(number + 1) for number in range(null.planted)]
    for track in tracks(case_names()):
        # ARCI draws the seed here, and the seed decides which version runs first in each round.
        rule = build_rule("live-test", [*track.cases, *planted], ROUNDS, margin=str(null.margin))
        rule.check_plan()
        text = yaml.safe_dump(rule.rule_fields(), sort_keys=False)
        (folder / "rules" / f"{track.name}.yaml").write_text(text, encoding="utf-8")
    text = json.dumps(settings(folder), indent=1) + "\n"
    (folder / "plan.json").write_text(text, encoding="utf-8")
    print(f"{len(tracks(case_names()))} tracks drawn. Publish this before the first call:")
    print(f"sha256 of plan.json: {digest(text)}")


# ---- every call is written down ----------------------------------------------------------------


class Ledger:
    """calls.jsonl. Several threads and processes can write to it, one line at a time."""

    def __init__(self, path: Path, limit: float) -> None:
        self.path, self.limit = path, limit
        self.lock = threading.Lock()
        self.read_to = 0
        self.at = 0.0  # the time of the last line
        self.address = ""
        self.tries = 0
        self.spent = 0.0
        self.unsure: dict[int, float] = {}  # tries without a reply, and the most they can cost
        self.answers: dict[str, Line] = {}
        self.began: dict[str, Line] = {}
        self.ended: dict[str, Line] = {}
        # When a launch last used the texts of a version, apart for easy and hard launches. Nobody
        # knows if the service keeps the texts once for both.
        self.used: dict[tuple[str, bool], float] = {}
        self.stopped: dict[str, str] = {}  # runs of the command that one of our stops broke
        self.why: str | None = "not started"  # why the last `run` stopped before all was done
        path.touch()
        self.write()

    def _take(self, line: Line) -> None:
        self.at = line["at"]
        if "sent" in line:
            self.tries = line["try"]
            self.unsure[line["try"]] = line["most"]
        elif "reply" in line:
            self.unsure.pop(line["try"], None)
            self.spent += line["dollars"]
            if "tool" in line:
                self.answers[line["reply"]] = line
        elif "began" in line:
            self.began[line["began"]] = line
        elif "ended" in line:
            self.ended[line["ended"]] = line
            began = self.began[line["ended"]]
            self.used[began["version"], began["easy"]] = line["at"]
        elif "stopped" in line:
            self.stopped[line["stopped"]] = line["why"]
        elif "start" in line:
            self.why = "killed, or it still goes on"
        elif "end" in line:
            self.why = line["end"]
        elif "address" in line:
            self.address = line["address"]

    @contextmanager
    def _alone(self) -> Generator[IO[bytes]]:
        """The file, read to its end. Nobody else writes to it now."""
        with self.lock, self.path.open("r+b") as file:
            fcntl.flock(file, fcntl.LOCK_EX)
            file.seek(self.read_to)
            data = file.read()
            # A last line without its end was cut off when a program or the machine died.
            whole = data.rfind(b"\n") + 1
            for text in data[:whole].splitlines():
                self._take(json.loads(text))
            self.read_to += whole
            file.seek(self.read_to)
            file.truncate()
            yield file

    def _add(self, file: IO[bytes], line: Line) -> None:
        # The times have to be in the order of the lines, also if somebody sets the clock back.
        line = {**line, "at": max(self.at, time.time())}
        data = json.dumps(line).encode() + b"\n"
        file.write(data)
        file.flush()
        os.fsync(file.fileno())
        self.read_to += len(data)
        self._take(line)

    def write(self, *lines: Line) -> None:
        with self._alone() as file:
            for line in lines:
                self._add(file, line)

    def belongs_to(self, address: str) -> None:
        """The first line names the service, so practised answers never count as real ones."""
        with self._alone() as file:
            if not self.read_to:
                self._add(file, {"address": address})
        if self.address != address:
            raise SystemExit(
                f"stopped: the answers in {self.path} came from {self.address or 'nobody knows'}"
            )

    def send(self, call: str, most: float) -> int | None:
        """Note a call before it is made. None if it might cost more than what is left."""
        with self._alone() as file:
            if self.dollars() + most > self.limit:
                return None
            number = self.tries + 1
            self._add(file, {"sent": call, "try": number, "most": most})
            return number

    def dollars(self) -> float:
        """What was spent. A try without a reply counts with the most that it can cost."""
        return self.spent + sum(self.unsure.values())


# ---- the calls ---------------------------------------------------------------------------------


class NoRedirects(urllib.request.HTTPRedirectHandler):
    """urllib would send the key along to the other place."""

    def redirect_request(self, *_: Any, **__: Any) -> None:
        return None


def request(tools: miro.Tools, prompt: str, easy: bool) -> bytes:
    """The call of the older bench. In an easy launch, the model has to pick a tool."""
    made = json.loads(miro.request(tools, prompt))
    return json.dumps({**made, **REQUESTS["easy" if easy else "hard"]}).encode()


def most_dollars(body: bytes) -> float:
    """A token has more than two bytes here, and no answer can be longer than LONGEST."""
    return len(body) / 2 * PRICE["kept"] + miro.LONGEST * PRICE["output"]


def seconds(text: str | None) -> float:
    try:
        return max(0.0, float(text or 0))
    except ValueError:
        return 0.0


def kind(error: object) -> str:
    """Never the text of an error, because Python puts a header that it refuses into the text."""
    number = getattr(error, "errno", None)
    return type(error).__name__ + (f" {number}" if number else "")


def read(answer: Any) -> Line:
    """What we keep of an answer. Anything that is missing raises an error."""
    usage, blocks = answer["usage"], answer["content"]
    picked = [block["name"] for block in blocks if block["type"] == "tool_use"]
    tokens = {
        "new": usage["input_tokens"],
        "kept": usage.get("cache_creation_input_tokens") or 0,
        "read": usage.get("cache_read_input_tokens") or 0,
        "output": usage["output_tokens"],
    }
    return {
        "tool": picked[0] if picked else "",
        # Without a tool, the text can say why. It stays in calls.jsonl, and `write` leaves it out.
        "text": "" if picked else "".join(block.get("text", "") for block in blocks),
        "stop": answer["stop_reason"],
        "model": answer["model"],
        "id": answer["id"],
        "blocks": [block["type"] for block in blocks],
        "tokens": tokens,
        "dollars": sum(PRICE[name] * count for name, count in tokens.items()),
    }


def key_from_environment() -> str:
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not key:
        raise SystemExit("stopped: ANTHROPIC_API_KEY is not set")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", key):
        raise SystemExit("stopped: ANTHROPIC_API_KEY has characters that do not belong in a key")
    return key


class Caller:
    """Makes launches. Once somebody says stop, no other call starts, and open ones come in."""

    def __init__(self, folder: Path, url: str, limit: float, anyway: bool = False) -> None:
        self.key = key_from_environment()
        place = urllib.parse.urlsplit(url)
        here = place.scheme == "http" and place.hostname in ("127.0.0.1", "localhost")
        if not here and place.scheme != "https":
            raise SystemExit("stopped: a key must not go over an open line, so use https")
        self.folder, self.url, self.anyway = folder, url.rstrip("/"), anyway
        self.opener = urllib.request.build_opener(NoRedirects)
        self.ledger = Ledger(folder / "calls.jsonl", limit)
        self.ledger.belongs_to(self.url)
        self.asked: miro.Cases = json.loads((folder / "cases.json").read_text(encoding="utf-8"))
        self.tools: dict[str, miro.Tools] = {
            v: json.loads((folder / "texts" / f"{v}.json").read_text(encoding="utf-8"))
            for v in versions()
        }
        self.first = {(v, easy): threading.Lock() for v in versions() for easy in (True, False)}
        self.open, self.came_in = 0, threading.Condition()
        self.go: IO[str] | None = None
        self.why = ""

    def halt(self, why: str) -> Stopped:
        """It uses no lock, because a signal can come while this program holds one."""
        self.why = self.why or why
        if self.go:
            self.go.close()
        return Stopped(self.why)

    def go_on(self) -> None:
        if self.why:
            raise Stopped(self.why)

    def wait(self, pause: float) -> None:
        until = time.monotonic() + pause
        while not self.why and (left := until - time.monotonic()) > 0:
            time.sleep(min(left, 0.2))

    def send(self, call: str, most: float) -> int:
        """Open calls keep the most that they can cost aside. So if the money is too little for
        one more call, we wait until they are in, and stop only if it is still too little."""
        with self.came_in:
            while True:
                self.go_on()
                if number := self.ledger.send(call, most):
                    self.open += 1
                    return number
                if not self.open:
                    raise self.halt(f"the limit of ${self.ledger.limit:.2f} is reached")
                self.came_in.wait()

    def post(self, body: bytes) -> Line:
        """One try. It costs nothing if the service refused it or never got the whole call. If
        nobody can tell, `dollars` is the most that it can cost."""

        def clean(text: bytes | str | None) -> str:
            text = text.decode("utf-8", "replace") if isinstance(text, bytes) else text or ""
            return text.replace(self.key, "<key>")

        call = urllib.request.Request(
            f"{self.url}/v1/messages",
            data=body,
            headers={
                "Content-Type": "application/json",
                "anthropic-version": "2026-10-21",
                "x-api-key": self.key,
            },
        )
        begun, most = time.time(), most_dollars(body)
        line: Line = {"status": 0, "dollars": most}
        try:
            with self.opener.open(call, timeout=TIMEOUT) as reply:
                line["request_id"] = clean(reply.headers.get("request-id"))
                answer = json.loads(clean(reply.read()))
            if answer.get("id"):
                line |= read(answer)
            else:
                line["trouble"] = NO_ID
            line["status"] = 200
        except urllib.error.HTTPError as error:
            line["status"], line["wait"] = error.code, seconds(error.headers.get("retry-after"))
            line["request_id"] = clean(error.headers.get("request-id"))
            if error.code < 500 or error.code == OVERLOADED:
                line["dollars"] = 0.0
            with suppress(Exception):  # the status alone is enough
                line["trouble"] = clean(error.read())[:300]
        except urllib.error.URLError as error:
            # urllib raises it only as long as it connects or sends.
            line["trouble"], line["dollars"] = kind(error.reason), 0.0
        except Exception as error:  # a broken answer can have any form
            line["trouble"] = kind(error)
        return {**line, "seconds": round(time.time() - begun, 2)}

    def ask(self, call: str, body: bytes) -> None:
        """Up to TRIES tries. If no answer comes, the ledger has none."""
        for tried in range(TRIES):
            number = self.send(call, most_dollars(body))
            try:
                line = self.post(body)
                self.ledger.write({"reply": call, "try": number, **line})
            finally:
                with self.came_in:
                    self.open -= 1
                    self.came_in.notify_all()
            if line["status"] in HOPELESS or 300 <= line["status"] < 400:
                raise self.halt(f"the service said {line['status']}, see calls.jsonl")
            if line.get("trouble") == NO_ID:
                raise self.halt("an answer had no id, so it is not from the real service")
            if "tool" in line:
                if line["model"] != miro.MODEL and not self.anyway:
                    raise self.halt(f"another model answered: {line['model']}")
                return
            if tried < TRIES - 1:
                pause = max(line.get("wait", 0.0), PAUSE * 2**tried)
                self.wait(min(pause, LONGEST_PAUSE))

    def launch(
        self, name: str, side: str, easy: bool, version: str, cases: Sequence[str]
    ) -> dict[str, Line | None]:
        """All cases once, at the same time. Answers that came before a stop are not asked again."""
        ledger = self.ledger
        if name not in ledger.ended:
            self.go_on()
            begun, texts = time.time(), (version, easy)
            mark = "again" if name in ledger.began else "began"
            ledger.write({mark: name, "side": side, "easy": easy, "version": version})
            tools = self.tools[version]
            todo = [
                (f"{name}/{case}", request(tools, self.asked[case][0], easy))
                for case in cases
                if f"{name}/{case}" not in ledger.answers
            ]
            # If the service does not have the texts any more, one call brings them back, and the
            # others wait for it. Without this, each of them would pay for the texts. If it gets no
            # answer, the service is down, and the others would only add tries that may cost money.
            with self.first[texts]:
                if todo and time.time() - ledger.used.get(texts, 0.0) > STILL_WARM:
                    call, body = todo.pop(0)
                    self.ask(call, body)
                    if call not in ledger.answers:
                        raise self.halt("the first answer of a launch never came")
                    ledger.used[texts] = time.time()
            with ThreadPoolExecutor(AT_ONCE) as pool:  # it waits for every call that has begun
                running = [pool.submit(self.ask, *one) for one in todo]
            for one in running:
                one.result()
            never = [case for case in cases if f"{name}/{case}" not in ledger.answers]
            if len(never) > NEVER * len(cases):
                raise self.halt(f"{len(never)} answers of one launch never came")
            ledger.write({"ended": name, "never": len(never)})
            # The first call kept the texts for the others. If they had to pay for them again, all
            # later calls would too, and then the limit is reached long before the end. But after a
            # long pause in the middle of a launch, it is no wonder that the texts were gone.
            again = sum(
                ledger.answers[call]["tokens"]["kept"] > 0
                for call, _ in todo
                if call in ledger.answers
            )
            quick = time.time() - begun < STILL_WARM
            if again > len(todo) / 2 and quick and not self.anyway:
                raise self.halt("the service does not keep the texts, so calls cost far too much")
        return {case: ledger.answers.get(f"{name}/{case}") for case in cases}

    def play(self, track: Track, rule: RandomOrderRule) -> None:
        """All rounds of a track. The second launch of a round starts right after the first one."""
        if f"{track.name}/{ROUNDS}/2" in self.ledger.ended:
            return
        for number in range(1, ROUNDS + 1):
            sides = ("old", "new") if rule.old_first(number) else ("new", "old")
            for half, side in enumerate(sides, 1):
                easy = track.easy[2 * (number - 1) + half - 1]
                self.launch(f"{track.name}/{number}/{half}", side, easy, VERSION, track.cases)
        say(f"{track.name} is done, ${self.ledger.dollars():.2f} in all")

    # ---- the real command ----

    def command(self, command: Command, lock: IO[str]) -> None:
        """One run of the command. ARCI cannot go on with a campaign that was broken, so it is
        played again as a whole then. A run that came to its end stands, whatever it says."""
        number, code = whole_run(self.folder, command)
        if code is not None:
            return
        self.go_on()
        run, ledger = f"{command.name}.{number}", self.ledger
        highest = command.calls * command.cases * (1 + 2 * ROUNDS)
        if ledger.dollars() + highest > ledger.limit:
            raise self.halt(f"the limit leaves less than the ${highest:.2f} that {run} may need")
        module = [sys.executable, "-m", "bench.random_order.live.record", "one", str(self.folder)]
        module += ["--anyway"] if self.anyway else []
        old, new = (
            f"{shlex.join([*module, run, side, self.url, str(ledger.limit)])} {{out}}"
            for side in ("old", "new")
        )
        arguments = [sys.executable, "-m", "arci", "check-change", "--rule", "random-order"]
        arguments += ["--baseline", old, "--candidate", new, "--format", "csv"]
        arguments += ["--margin", str(command.margin), "--timeout-seconds", str(LAUNCH_TIMEOUT)]
        arguments += ["--out-dir", str(self.folder / "commands" / run)]
        paths = [str(ROOT), str(ROOT / "src"), *filter(None, [os.environ.get("PYTHONPATH")])]
        made = self.folder / "commands"
        made.mkdir(exist_ok=True)
        with (made / f"{run}.go").open("w") as go:
            # The launches make calls only as long as this lock is held. A stop lets it go, and so
            # does the system if this program is killed.
            fcntl.flock(go, fcntl.LOCK_EX)
            self.go = go
            self.go_on()
            with (made / f"{run}.txt").open("w") as said:
                # The shell notes the exit code, so it is not lost if this program is killed. All of
                # it has its own session, so that Ctrl-C does not break it. It also holds the lock
                # of `run`, so nothing else starts before its last calls are in.
                subprocess.run(
                    f"{shlex.join(arguments)}; echo $? > {shlex.quote(str(made / run))}.exit",
                    shell=True,
                    cwd=ROOT,
                    env={**os.environ, "PYTHONPATH": os.pathsep.join(paths)},
                    stdout=said,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                    pass_fds=(lock.fileno(),),
                    check=False,
                )
        ledger.write()  # it reads what the launches of the command wrote and paid
        ended = state(self.folder, run)
        if isinstance(ended, str):
            raise self.halt(ledger.stopped.get(run, f"{run} was {ended}, see {run}.txt"))
        say(f"{run} is done, ${ledger.dollars():.2f} in all")

    def stop_with(self, run: str) -> None:
        """For a launch of the command: it stops when the program that started it does."""

        def wait() -> None:
            with (self.folder / "commands" / f"{run}.go").open() as go:
                fcntl.flock(go, fcntl.LOCK_SH)
            self.halt("the program that makes the calls was stopped")

        threading.Thread(target=wait, daemon=True).start()

    def check_hope(self, files: Iterable[str]) -> None:
        """Stops before more money goes into a test that can no longer be a yes."""
        found = [f"{name} changed since the plan" for name in files if name not in ONLY_NAMED]
        if any(line["model"] != miro.MODEL for line in self.ledger.answers.values()):
            found.append("another model answered")
        for command in COMMANDS:
            _, code = whole_run(self.folder, command)
            if code not in (None, RIGHT[command.right]):
                found.append(f"{command.name} did not end as it should")
        if found and not self.anyway:
            why = " and ".join(found)
            raise self.halt(f"{why}, so this test cannot be a yes any more. --anyway goes on")

    def check_money(self) -> None:
        """Stops before the tracks if the money cannot be enough for all of them. With one launch
        missing, the test gives no answer."""
        need = sum(
            len(track.cases) * call_cost(VERSION, "easy" if easy else "hard")
            for track in tracks(case_names())
            for at, easy in enumerate(track.easy[: 2 * ROUNDS])
            if f"{track.name}/{at // 2 + 1}/{at % 2 + 1}" not in self.ledger.ended
        )
        left = self.ledger.limit - self.ledger.dollars()
        if need > left and not self.anyway:
            raise self.halt(
                f"the tracks still need about ${need:.2f}, and the limit leaves only ${left:.2f}"
            )


def state(folder: Path, run: str) -> int | str:
    """The exit code of a run of the command, or what broke it from outside."""
    made = folder / "commands"
    try:
        code = int((made / f"{run}.exit").read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):  # empty if the machine died at that moment
        return "killed"
    if code not in (0, 1, 2, 3):
        return "killed"
    # ARCI makes a .stdout file for each launch, and a launch that works leaves its results. If
    # one did not, a stop, a full disk or a fault of our own ended it. That says nothing about ARCI.
    # Without any launch, the code is no verdict: Python also ends with 1 if a program breaks.
    launches = list((made / run).glob("*/*.stdout"))
    whole = launches and all(path.with_suffix(".csv").exists() for path in launches)
    return code if whole else "stopped"


def whole_run(folder: Path, command: Command) -> tuple[int, int | None]:
    """The first run that came to its end, with its exit code, or the number of the next one."""
    number = 1
    while (folder / "commands" / f"{command.name}.{number}.txt").exists():
        code = state(folder, f"{command.name}.{number}")
        if isinstance(code, int):
            return number, code
        number += 1
    return number, None


def say(text: str) -> None:
    """A terminal that was closed must not end the program in the middle of its calls."""
    try:
        print(f"{text}\n", end="", flush=True)
    except OSError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())


def let_calls_come_in(caller: Caller) -> None:
    """Ctrl-C, `kill` and a closed terminal end the program after the open calls are in."""

    def stop(*_: object) -> None:
        caller.halt("asked to stop")
        with suppress(OSError):  # `print` could be busy, and the terminal could be gone
            os.write(1, b"stopping as soon as the open calls are in\n")

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    if signal.getsignal(signal.SIGHUP) != signal.SIG_IGN:  # that is how nohup asks to go on
        signal.signal(signal.SIGHUP, stop)


def run(folder: Path, url: str, limit: float, together: int, anyway: bool = False) -> int:
    folder = folder.resolve()
    if not 0 < limit < math.inf:
        raise SystemExit("stopped: the limit has to be a sum of dollars above 0")
    key_from_environment()
    files = changed(folder)
    with (folder / "run.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise SystemExit(
                "stopped: another run still goes on, or the last calls of one that was killed"
            ) from None
        caller = Caller(folder, url, limit, anyway)
        let_calls_come_in(caller)
        if files:
            say(f"changed since the plan: {', '.join(files)}")
        why: str | None = "a fault in this program"
        caller.ledger.write({"start": limit, "anyway": anyway})
        try:
            for command in COMMANDS:
                caller.check_hope(files)
                caller.command(command, lock)
            caller.check_hope(files)
            caller.check_money()
            with ThreadPoolExecutor(together) as pool:
                running = [
                    pool.submit(caller.play, track, load_rule(folder, track.name))
                    for track in tracks(case_names())
                ]
                for one in as_completed(running):
                    if not isinstance(one.exception(), Stopped | None):
                        caller.halt(why)  # the other tracks must not go on
                    one.result()
            why = None
        except Stopped as stopped:
            why = str(stopped)
        finally:
            caller.ledger.write({"end": why})
    say(f"stopped: {why}. ${caller.ledger.dollars():.2f} in all" if why else "all is done")
    return 3 if why else 0


def one(
    folder: Path, run: str, side: str, url: str, limit: float, out: Path, anyway: bool = False
) -> None:
    """One launch for ARCI. It writes the results where ARCI wants them."""
    command = next(c for c in COMMANDS if c.name == run.rpartition(".")[0])
    caller = Caller(folder, url, limit, anyway)
    let_calls_come_in(caller)
    caller.stop_with(run)
    try:
        number = sum(name.startswith(f"{run}/") for name in caller.ledger.began)
        version = command.old if side == "old" else command.new
        cases, easy = command_cases(command), command_easy(command)[number]
        answers = caller.launch(f"{run}/{number}", side, easy, version, cases)
        rows = [(case, outcome(answers[case], caller.asked[case][1])) for case in cases]
        always = "pass" if side == "old" else "fail"
        rows += [(planted_name(k + 1), always) for k in range(command.planted)]
        part = out.with_suffix(".part")
        write_csv(part, ("task_id", "outcome"), rows)
        part.replace(out)  # so there is never half a file
    except Exception as error:
        why = str(error) if isinstance(error, Stopped) else f"{kind(error)} in a launch of {run}"
        caller.ledger.write({"stopped": run, "why": why})
        raise


def outcome(answer: Line | None, right: str) -> str:
    return "error" if answer is None else "pass" if answer["tool"] == right else "fail"


# ---- the files for the report ------------------------------------------------------------------


def write_csv(path: Path, head: Sequence[str], rows: Iterable[Sequence[object]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as out:
        table = csv.writer(out, lineterminator="\n")
        table.writerow(head)
        table.writerows(rows)


def letter(answer: Line | None, right: str) -> str:
    """P for the right tool, f for another one, n for no tool, - if no answer came."""
    if answer is None:
        return "-"
    return "P" if answer["tool"] == right else "f" if answer["tool"] else "n"


def write(folder: Path, to: Path) -> None:
    """The plan, the rule files, and what came of each launch, each answer and each command."""
    ledger = Ledger(folder / "calls.jsonl", 0.0)
    if not ledger.began:
        raise SystemExit("stopped: there are no launches yet")
    asked: miro.Cases = json.loads((folder / "cases.json").read_text(encoding="utf-8"))
    cases = {track.name: list(track.cases) for track in tracks(case_names())}
    cases |= {command.name: command_cases(command) for command in COMMANDS}
    (to / "rules").mkdir(parents=True, exist_ok=True)
    (to / "plan.json").write_bytes((folder / "plan.json").read_bytes())
    for path in sorted((folder / "rules").iterdir()):
        (to / "rules" / path.name).write_bytes(path.read_bytes())
    runs: list[Sequence[object]] = []
    for said in sorted((folder / "commands").glob("*.txt")):
        rule = folder / "commands" / said.stem / "rule.yaml"
        if rule.exists():
            (to / "rules" / f"{said.stem}.yaml").write_bytes(rule.read_bytes())
        runs.append([said.stem, state(folder, said.stem)])
    write_csv(to / "commands.csv", ("run", "exit code"), runs)

    start = min(line["at"] for line in ledger.began.values())
    rows: list[Sequence[object]] = []
    tokens = {name: Counter[str](dict.fromkeys(("calls", *PRICE), 0)) for name in REQUESTS}
    with (to / "answers.jsonl").open("w", encoding="utf-8") as out:
        for name, line in ledger.began.items():
            part, easy = name.partition("/")[0], "easy" if line["easy"] else "hard"
            letters = ""
            for case in cases[part.partition(".")[0]]:
                answer, right = ledger.answers.get(f"{name}/{case}"), asked[case][1]
                letters += letter(answer, right)
                if answer is None:
                    continue
                tokens[easy].update({"calls": 1, **answer["tokens"]})
                found = {"command" if "." in part else "track": part, "launch": name, "case": case}
                found["passed"] = answer["tool"] == right
                kept = ("tool", "model", "id", "request_id", "blocks", "tokens")
                out.write(json.dumps(found | {key: answer[key] for key in kept}) + "\n")
            if name in ledger.ended:
                begun, ended = line["at"] - start, ledger.ended[name]["at"] - start
                rows.append([name, line["side"], easy, f"{begun:.2f}", f"{ended:.2f}", letters])
    write_csv(to / "launches.csv", ("launch", "side", "kind", "begun", "ended", "answers"), rows)

    summary = {
        "address": ledger.address,
        "practice": ledger.address != ADDRESS,
        "first call": datetime.fromtimestamp(start, UTC).isoformat(timespec="seconds"),
        "answers": len(ledger.answers),
        "lost": sum(line["never"] for line in ledger.ended.values()),
        "tries": ledger.tries,
        "tries without a reply": len(ledger.unsure),
        "tokens": tokens,
        "dollars": round(ledger.dollars(), 4),
        "models": dict(Counter(line["model"] for line in ledger.answers.values())),
        "stopped": ledger.why,
    }
    (to / "run.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m bench.random_order.live.record")
    commands = parser.add_subparsers(dest="command", required=True)
    drawer = commands.add_parser("draw")
    drawer.add_argument("folder", type=Path)
    drawer.add_argument("clone", type=Path)
    runner = commands.add_parser("run")
    runner.add_argument("folder", type=Path)
    runner.add_argument("url")
    runner.add_argument("--limit", type=float, default=LIMIT, help="dollars, for all calls")
    runner.add_argument("--tracks-at-once", type=int, default=4)
    launcher = commands.add_parser("one", help="only for ARCI")
    launcher.add_argument("folder", type=Path)
    launcher.add_argument("run")
    launcher.add_argument("side", choices=("old", "new"))
    launcher.add_argument("url")
    launcher.add_argument("limit", type=float)
    launcher.add_argument("out", type=Path)
    for one_of in (runner, launcher):
        one_of.add_argument(
            "--anyway",
            action="store_true",
            help="go on if the test cannot be a yes any more or the money is too little",
        )
    writer = commands.add_parser("write")
    writer.add_argument("folder", type=Path)
    writer.add_argument("to", type=Path, nargs="?", default=HERE / "result")
    o = parser.parse_args(argv)
    if o.command == "draw":
        draw(o.folder, o.clone)
    elif o.command == "run":
        return run(o.folder, o.url, o.limit, o.tracks_at_once, o.anyway)
    elif o.command == "one":
        one(o.folder, o.run, o.side, o.url, o.limit, o.out, o.anyway)
    else:
        write(o.folder, o.to)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
