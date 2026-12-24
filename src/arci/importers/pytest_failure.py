"""What ended a failed pytest test: a check that said no, or an exception (record 0041).

pytest writes both as ``<failure>`` with no ``type``. The message starts with ``assert ...`` or
with the name of what was raised: bare for a builtin and for ``pytest.fail`` ("Failed"), else with
its module. The body prints every exception of a chain or a group. Only the first line of each
message says what it is, so text quoted further down never counts as a check.

The file says what was raised, never whose fault it was: a judge that is down, an agent that
crashed and a test that trips over the agent's bad answer look the same. When the file is not
clear, the answer is None. Nothing here changes how a result is read.
"""

from __future__ import annotations

import builtins
import re
from xml.etree import ElementTree

MAX_NAME = 80
DEEPEVAL = "DeepEval metric error"

_COLOUR = re.compile(r"(?:#x1B|\x1b)\[[0-9;]*m")
_NAME = r"[^\W\d][\w-]*(?:\.(?:[\w-]+|<locals>))*"  # a test folder can have a hyphen
_RAISED = re.compile(rf"(?P<name>{_NAME})(?::(?: (?P<text>.*))?)?$")
_SYNTAX = re.compile(r'File ".*", line \d+$')  # these errors print their place before their name
_PLACED = ("SyntaxError", "IndentationError", "TabError")
_CHAIN = re.compile(
    r"^(?:During handling of the above exception, another exception occurred"
    r"|The above exception was the direct cause of the following exception):$",
    re.MULTILINE,
)
_HEADER = re.compile(
    r"^(?:\+ )?(?:Exception Group )?Traceback \(most recent call last\):$", re.MULTILINE
)
_QUOTED = "Traceback (most recent call last):"
_GROUP_QUOTED = f"+ Exception Group {_QUOTED}"
_GROUP = re.compile(r"\s*(?:\+ Exception Group Traceback|\| )")  # the second form was never raised
_MEMBER = re.compile(r" *\+(?P<opens>-\+)?-+ (?:\d+|\.\.\.) -+$")
# Python prints at most 15 members of a group and 10 levels of groups.
_HIDDEN = re.compile(r"^ *(?:\+-+ \.\.\. -+|\| \.\.\. \(max_group_depth is \d+\))$", re.MULTILINE)
# The repr that pytest prints for a group's only member. It names a class without its module, so
# only a builtin can be told from any other text.
_ALONE = re.compile(r"(\w+)\(")
# pytest.fail texts by which pytest or pytest-timeout says that the test never reached its check.
_NEVER_CHECKED = (
    (re.compile(r"async def functions are not natively supported\."), "async test did not run"),
    # pytest-timeout up to 2.3.1 prints the first form and 2.4.0 the second.
    (
        re.compile(r"Timeout (?:>\d+(?:\.\d+)?s|\(>\d+(?:\.\d+)?s\) from pytest-timeout\.)\Z"),
        "pytest-timeout",
    ),
    (re.compile(r'Fixture ".*" called directly\.'), "fixture called directly"),
)
# DeepEval with --ignore-errors reports a metric that raised as an AssertionError with no score.
_SCORED = re.compile(r"\(score: (?!None\b|\{)")
# The name of the grading model can hold brackets of its own, such as "GPT (Azure)". Only the first
# "error: " is the field. A later one is free text in the reason.
_NO_SCORE = re.compile(
    r"\(score: None, (?:(?!\berror: )(?:[^()]|\([^()]*\)))*\berror: (?!None[,)])"
)


def _never_checked(text: str) -> str | None:
    return next((label for shape, label in _NEVER_CHECKED if shape.match(text)), None)


def _said_no(message: str) -> bool:
    """Whether the message of an exception is that of a check that said no."""
    first = message.split("\n", 1)[0].strip()
    if first.startswith("assert "):
        return True
    head = _RAISED.match(first)
    if head is None:
        return False
    if head["name"] == "Failed":
        return _never_checked(message.partition(":")[2].strip()) is None
    return head["name"].rsplit(".", 1)[-1] == "AssertionError"


def _below(text: str) -> str:
    """The message under the frames of a traceback, which are indented."""
    lines = text.split("\n")
    start = next((i for i, line in enumerate(lines) if line and not line[0].isspace()), len(lines))
    return "\n".join(lines[start:]).strip()


def _shows_no(message: str) -> bool:
    """Whether a message is that of a failed check, or quotes a traceback that ends with one.

    An exception from a worker process has a cause that quotes the whole traceback it had there.
    """
    if _said_no(message) or any(_said_no(_below(text)) for text in message.split(_QUOTED)[1:]):
        return True
    return _GROUP_QUOTED in message and _group_may_have_said_no(message)


def _group_may_have_said_no(text: str) -> bool:
    return bool(_HIDDEN.search(text)) or any(_said_no(said) for said, _ in _members(text))


def _printed(link: str) -> str:
    """The message of the exception that one traceback prints at its end, or ""."""
    header = _HEADER.match(link.lstrip())
    if header is not None:
        return _below(link.lstrip()[header.end() :])
    lines: list[str] = []
    margin = 0
    for line in link.split("\n"):  # pytest marks a message with an E, all of it or the first line
        marked = line[:1] == "E" and line[1:2] in (" ", "\t")
        text = line[1:] if line[:1] in ("E", " ") else line
        if lines:
            if not line:
                break
            lines.append(text[margin:] if text[:margin].isspace() else text)
        elif marked and text.strip() and not text.strip().startswith("= "):  # "E = 4" is a variable
            margin = len(text) - len(text.lstrip())
            lines.append(text.strip())
    return "\n".join(lines).strip()


def _members(body: str) -> list[tuple[str, bool]]:
    """The message of every exception in a group's traceback, and whether a member ended with it.

    One that was followed by another exception is only what came before. A nested group is left out,
    because its own members stand for it. If a message quotes a traceback, what follows it can be
    part of the quote, so no end is claimed.
    """
    found: list[tuple[str, bool]] = []
    begins: dict[int, int] = {}  # where in found the member that is open at a column begins
    quoting: set[int] = set()  # the columns of open members whose end is not clear
    lines: list[str] = []
    waiting = False
    for line in body.split("\n"):
        column = len(line) - len(line.lstrip(" "))
        text = line[column:].removeprefix("| ")
        member = _MEMBER.match(line)
        chained = _CHAIN.match(text)
        if member and member["opens"]:  # the last message was that of a group, and this opens it
            lines, column = [], column + 2
        if member or chained:
            if lines:
                found.append(("\n".join(lines), not quoting))
            if chained:
                begin = begins.get(column, 0)
                if any(_QUOTED in message for message, _ in found[begin:]):
                    quoting.add(column)
                found[begin:] = [(message, False) for message, _ in found[begin:]]
            else:
                quoting = {place for place in quoting if place < column}
            begins[column] = len(found)
            lines, waiting = [], True
        elif waiting and text and not text[0].isspace() and not _HEADER.match(text):
            lines, waiting = [text.strip()], False
        elif lines and line[column : column + 1] == "|":
            lines.append(text.rstrip())
    if lines:
        found.append(("\n".join(lines), not quoting))
    return found


def _class_name(line: str) -> str | None:
    """The exception named at the start of a line that pytest or Python printed."""
    head = _RAISED.match(line)
    if head is None:
        return None
    name = head["name"]
    if not name.rsplit(".", 1)[-1].isidentifier():
        return None
    if "." not in name:
        known = getattr(builtins, name, None)
        if not (isinstance(known, type) and issubclass(known, BaseException)):
            return None  # only a builtin is printed without its module
    return name


def _may_have_said_no(link: str) -> bool:
    """Whether one traceback shows a failed check, or a group that shows one or hides a member."""
    if _GROUP.match(link):
        return _group_may_have_said_no(link) or any(_shows_no(said) for said, _ in _members(link))
    # A cause that was never raised has no traceback, only its own text.
    return _shows_no(_printed(link)) or _shows_no(link.strip())


def _ended_by(failure: ElementTree.Element) -> tuple[bool, str | None]:
    """Whether one <failure> is, or may be, a check that said no and, if not, what was raised."""
    if failure.get("type") is not None:  # pytest never writes it, and other tools all differ
        return False, None
    message = _COLOUR.sub("", failure.get("message") or "").strip()
    body = _COLOUR.sub("", failure.text or "")
    first = message.split("\n", 1)[0].strip()
    *earlier, last = _CHAIN.split(body)
    if any(map(_may_have_said_no, earlier)):
        return True, None
    head = _RAISED.match(first)
    if head and head["name"] == "Failed":
        label = _never_checked(message.partition(":")[2].strip())
        return label is None, label
    if _said_no(first):
        text = f"{message}\n{body}"
        if (
            (head["text"] or "" if head else "").startswith("Metrics: ")
            and _NO_SCORE.search(message)
            and not _SCORED.search(text)
        ):
            return False, DEEPEVAL
        return True, None
    if _GROUP.match(last):
        if _may_have_said_no(last):
            return True, None
        ends = (text.split("\n", 1)[0] for text, ended in _members(last) if ended)
        return False, next(filter(None, map(_class_name, ends)), None)
    if "[single exception in " in message:  # a group whose traceback shows no members
        alone = _ALONE.match(message)
        if alone and _said_no(alone[1]):
            return True, None
        return False, alone and _class_name(alone[1])
    if _SYNTAX.match(first):
        return False, _placed(message, last)
    return False, _class_name(first) if _shown(first, last) else None


def _shown(first: str, link: str) -> bool:
    """Whether the traceback prints the same exception, so this is not just any text."""
    return _printed(link).split("\n", 1)[0].split(":", 1)[0] == first.split(":", 1)[0]


def _placed(message: str, link: str) -> str | None:
    """The name of an error that prints its place and its code first, if the traceback agrees."""
    place, *rest = message.split("\n")
    line = next((line for line in rest if line and not line[0].isspace()), "")
    name = line.split(":", 1)[0]
    shown = [line.removeprefix("E").strip() for line in link.split("\n")]
    if name in _PLACED and place.strip() in shown and line.strip() in shown:
        return name
    return None


def crash_name(case: ElementTree.Element) -> str | None:
    """What ended a failed test case in which no check said no, or None."""
    found = [_ended_by(child) for child in case if child.tag == "failure"]
    if any(said_no for said_no, _ in found):
        return None
    return next((name for _, name in found if name), None)


def crash_names(text: str) -> dict[str, str]:
    """The crashes among the fails of one JUnit file that the reader has accepted, by task id."""
    names: dict[str, str] = {}
    for case in ElementTree.fromstring(text.removeprefix("\ufeff")).iter("testcase"):
        tags = {child.tag for child in case}
        if "failure" in tags and not tags & {"error", "skipped"}:
            name = crash_name(case)
            if name is not None:
                names[f"{case.get('classname')}::{case.get('name')}"] = name
    return names
