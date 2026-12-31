"""A pytest plugin that runs one test: the one that arci check-change --rule random-cases has drawn.

ARCI puts the folder of this file on PYTHONPATH and its name in PYTEST_PLUGINS. Without the variable
ARCI_CHANGE_CASE it does nothing. The folder holds nothing else, so it hides no other module.
"""

from __future__ import annotations

import contextlib
import json
import os
import re

import pytest

# What pytest escapes in its JUnit file (_pytest/junitxml.py, bin_xml_escape).
_ESCAPED = re.compile(
    "[^\u0009\u000a\u000d\u0020-\u007e\u0080-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]"
)


def _escape(match: re.Match[str]) -> str:
    number = ord(match[0])
    return f"#x{number:02X}" if number <= 0xFF else f"#x{number:04X}"


def case_id(nodeid: str, prefix: str | None = None) -> str:
    """The name that ARCI reads from pytest's JUnit file: classname::name."""
    path, bracket, parameters = nodeid.partition("[")
    names = path.split("::")
    names[0] = re.sub(r"\.py$", "", names[0].replace("/", "."))
    names[-1] += bracket + parameters
    folder = ".".join([prefix, *names[:-1]] if prefix else names[:-1])
    return f"{folder}::{_ESCAPED.sub(_escape, names[-1])}"


def _leave_environment() -> None:
    """An agent under test may run pytest itself. That run must not look for ARCI's one test."""
    os.environ.pop("ARCI_CHANGE_CASE", None)
    here = os.path.dirname(os.path.abspath(__file__))
    for name, separator, own in (
        ("PYTEST_PLUGINS", ",", __name__),
        ("PYTHONPATH", os.pathsep, here),
    ):
        if name in os.environ:
            rest = [part for part in os.environ[name].split(separator) if part != own]
            if rest:
                os.environ[name] = separator.join(rest)
            else:
                del os.environ[name]


def _write_list(names: list[str]) -> None:
    """For the check before the campaign: all tests that this command would run."""
    path = os.environ.get("ARCI_CHANGE_LIST")
    if path:
        # In a container the folder may not exist. Then ARCI goes on without the list.
        with contextlib.suppress(OSError), open(path, "w", encoding="utf-8") as file:
            json.dump(sorted(names), file)


# pytest-xdist collects in its workers, which inherit the variables, so this works there as well.
@pytest.hookimpl(trylast=True)
def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    wanted = os.environ.get("ARCI_CHANGE_CASE")
    _leave_environment()
    if not wanted:
        return
    prefix = config.getoption("junitprefix", None)
    names = [case_id(item.nodeid, prefix) for item in items]
    if names.count(wanted) != 1:
        _write_list(names)
        raise pytest.UsageError(
            f"arci: {names.count(wanted)} of the {len(items)} tests that pytest collected are "
            f"named {wanted}"
        )
    chosen = names.index(wanted)
    config.hook.pytest_deselected(items=items[:chosen] + items[chosen + 1 :])
    items[:] = [items[chosen]]
