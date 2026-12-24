"""What ended a failed pytest test: a check that said no, or an exception (record 0041).

pytest writes both as ``<failure>`` with no ``type``. The message starts with ``assert ...`` or
with the name of what was raised: bare for a builtin and for ``pytest.fail`` ("Failed"), else with
its module. The body prints every exception of a chain or a group. Only the first line that each
one prints is read, so text quoted inside a message never counts as a check.

The file says what was raised, never whose fault it was: a judge that is down, an agent that
crashed and a test that trips over the agent's bad answer look the same. When the file is not
clear, the answer is None. Nothing here changes how a result is read.
"""

from __future__ import annotations

import builtins
import re
from collections.abc import Iterator
from xml.etree import ElementTree

MAX_NAME = 80
DEEPEVAL = "DeepEval metric error"

_COLOUR = re.compile(r"(?:#x1B|\x1b)\[[0-9;]*m")
_NAME = r"[^\W\d][\w-]*(?:\.(?:[\w-]+|<locals>))*"  # a test folder can have a hyphen
_RAISED = re.compile(rf"(?P<name>{_NAME})(?::(?: (?P<text>.*))?)?$")
_SYNTAX = re.compile(r'File ".*", line \d+$')  # a SyntaxError prints its place before its name
_CHAIN = re.compile(
    r"^(?:During handling of the above exception, another exception occurred"
    r"|The above exception was the direct cause of the following exception):$",
    re.MULTILINE,
)
_TRACEBACK = "Traceback (most recent call last):"
_GROUP = "+ Exception Group Traceback"
_MEMBER = re.compile(r" *\+(?:-\+)?-+ (?:\d+|\.\.\.) -+$")
_NESTED = re.compile(r"\(\d+ sub-exceptions?\)$")
# The repr that pytest prints for a group's only member. It names a class without its module, so
# only a builtin can be told from any other text.
_ALONE = re.compile(r"(\w+)\(")
# pytest.fail texts by which pytest or pytest-timeout says that the test never reached its check.
_NEVER_CHECKED = (
    (re.compile(r"async def functions are not natively supported\."), "async test did not run"),
    (re.compile(r"Timeout \(?>[\d.]+s\)?(?: from pytest-timeout\.)?$"), "pytest-timeout"),
    (re.compile(r'Fixture ".*" called directly\.'), "fixture called directly"),
)
# DeepEval with --ignore-errors reports a metric that raised as an AssertionError with no score.
_SCORED = re.compile(r"\(score: (?!None\b|\{)")
# The name of the grading model can hold brackets of its own, such as "GPT (Azure)".
_NO_SCORE = re.compile(r"\(score: None, (?:[^()]|\([^()]*\))*?\berror: (?!None\b)")


def _never_checked(text: str) -> str | None:
    return next((label for shape, label in _NEVER_CHECKED if shape.match(text)), None)


def _said_no(line: str) -> bool:
    """Whether the first line of an exception is a check that said no."""
    if line.startswith("assert "):
        return True
    head = _RAISED.match(line)
    if head is None:
        return False
    if head["name"] == "Failed":
        return _never_checked(head["text"] or "") is None
    return head["name"].rsplit(".", 1)[-1] == "AssertionError"


def _printed(link: str) -> str:
    """The first line of the exception that one traceback prints at its end, or ""."""
    for line in link.split("\n"):
        if line[:1] == "E" and line[1:2] in (" ", "\t"):
            text = line[1:].strip()
            if text and not text.startswith("= "):  # "E = 4" shows a variable called E
                return text
    if _TRACEBACK in link:
        for line in link.rsplit(_TRACEBACK, 1)[1].split("\n"):
            if line and not line[0].isspace():
                return line.strip()
    return ""


def _members(body: str) -> Iterator[str]:
    """The first line of every exception inside a group's traceback, without nested groups."""
    waiting = False
    for line in body.split("\n"):
        text = line.lstrip(" ").removeprefix("| ")
        if _MEMBER.match(line) or _CHAIN.match(text):
            waiting = True
        elif waiting and text and not text[0].isspace() and not text.endswith(_TRACEBACK):
            waiting = False
            if _said_no(text) or not _NESTED.search(text):  # a failed check can end like that too
                yield text.strip()


def _class_name(line: str) -> str | None:
    """The exception named at the start of a line that pytest or Python printed."""
    head = _RAISED.match("SyntaxError" if _SYNTAX.match(line) else line)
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


def _earlier_said_no(links: list[str]) -> bool:
    """Whether a failed check came before the exception that ended the test."""
    # A cause that was never raised has no traceback, only its own text.
    return any(_said_no(_printed(link) or link.strip().split("\n", 1)[0]) for link in links[:-1])


def _ended_by(failure: ElementTree.Element) -> tuple[bool, str | None]:
    """Whether one <failure> is a check that said no and, if not, what was raised."""
    if failure.get("type") is not None:  # pytest never writes it, and other tools all differ
        return False, None
    message = _COLOUR.sub("", failure.get("message") or "").strip()
    body = _COLOUR.sub("", failure.text or "")
    first = message.split("\n", 1)[0].strip()
    head = _RAISED.match(first)
    if head and head["name"] == "Failed":
        label = _never_checked(head["text"] or "")
        if label is None or _earlier_said_no(_CHAIN.split(body)):
            return True, None
        return False, label
    if _said_no(first):
        text = f"{message}\n{body}"
        if (
            (head["text"] or "" if head else "").startswith("Metrics: ")
            and _NO_SCORE.search(message)
            and not _SCORED.search(text)
        ):
            return False, DEEPEVAL
        return True, None
    if body.lstrip().startswith(_GROUP):
        members = list(_members(body))
        if any(map(_said_no, members)):
            return True, None
        return False, next(filter(None, map(_class_name, members)), None)
    if "[single exception in " in message:  # a group whose traceback shows no members
        alone = _ALONE.match(message)
        name = alone and _class_name(alone[1])
        return (True, None) if alone and _said_no(alone[1]) else (False, name)
    name = _class_name(first)
    links = _CHAIN.split(body)
    if name is None or not _shown(first, links[-1]):
        return False, None
    if _earlier_said_no(links):
        return True, None
    return False, name


def _shown(first: str, link: str) -> bool:
    """Whether the traceback prints the same exception, so this is not just any text."""
    if _SYNTAX.match(first):
        return first in link
    return _printed(link).split(":", 1)[0] == first.split(":", 1)[0]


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
