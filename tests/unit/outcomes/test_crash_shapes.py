"""Random chains and groups of exceptions, written by the installed pytest and read by ARCI.

Two things must hold for every one of them (record 0041). A test with a failed check anywhere in
what it raised is never called a crash. The name of a crash is that of what ended the test, or of
a member of the group that did.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

import pytest

from arci.importers.pytest_failure import crash_name

CASES = 400
SUITE = '''
import json
import random
import traceback

import pytest


class JudgeDown(RuntimeError):
    pass


class InvalidAssertionError(RuntimeError):
    pass


CHAINED = "During handling of the above exception, another exception occurred:"
TEXTS = [
    "", "503", "assert 1 == 2", "AssertionError: quoted", "a\\nAssertionError: b",
    "Traceback (most recent call last):", "x (2 sub-exceptions)", "E   assert 0",
    "\\nafter a blank", CHAINED, f"a\\n\\n{CHAINED}\\n\\nb", "+---------------- 2 ----------------",
    "two\\nlines", "... (max_group_depth is 10)", "(score: None, error: x)",
    "Timeout >5.0s\\nthe answer was slow", "wrong\\nE   details",
]
CRASHES = [JudgeDown, InvalidAssertionError, RuntimeError, KeyError, OSError, "code", "json"]
CHECKS = [AssertionError, "assert", "fail"]


class RemoteTraceback(Exception):
    """The cause that a process pool gives to an error: the text of its traceback there."""

    def __init__(self, error):
        self.error = error
        text = "".join(traceback.format_exception(error))
        super().__init__(f'\\n"""\\n{text}"""')

    def __str__(self):
        return self.args[0]


def leaf(rng, checks):
    text = rng.choice(TEXTS)
    kind = rng.choice(CRASHES + (CHECKS * 3 if checks else []))
    if not isinstance(kind, str):
        return kind(text)
    try:
        if kind == "code":
            compile(rng.choice(["x = = 1", "  x = 1"]), "answer.py", "exec")
        elif kind == "json":
            json.loads("prose")
        elif kind == "assert":
            assert text is None, text
        pytest.fail(text)
    except BaseException as error:
        return error


def tree(rng, depth, checks, raised=False):
    if depth and rng.random() < 0.35:
        size = rng.choice([1, 1, 2, 2, 3, 5, 15, 16])
        rare = 0.5 if size < 4 else 0.12
        members = [tree(rng, depth - 1, checks and rng.random() < rare) for _ in range(size)]
        error = BaseExceptionGroup(rng.choice(["g", "x (1 sub-exception)", "two\\nlines"]), members)
    else:
        error = leaf(rng, checks)
    before = None
    if depth and rng.random() < 0.35:
        remote = rng.random() < 0.2  # a worker process quotes only what was raised there
        before = tree(rng, depth - 1, checks, raised or remote)
        if remote:
            before = RemoteTraceback(before)
    try:
        if before is not None and rng.random() < 0.5:
            raise error from before  # a cause that may never have been raised
        if before is not None:
            try:
                raise before
            finally:
                raise error
        if raised or rng.random() < 0.6:
            raise error
    except BaseException as raised:
        return raised
    return error


def made(seed):
    rng = random.Random(seed)
    return tree(rng, rng.randrange(4), rng.random() < 0.6)


def before(error):
    if error.__cause__ is not None or error.__suppress_context__:
        return error.__cause__
    return error.__context__


def has_check(error):
    if error is None:
        return False
    if isinstance(error, (AssertionError, pytest.fail.Exception)):
        return True
    if isinstance(error, RemoteTraceback):
        return has_check(error.error)
    return has_check(before(error)) or any(map(has_check, getattr(error, "exceptions", ())))


def names(error):
    """What may be named: the exception, or for a group what its members are."""
    if not isinstance(error, BaseExceptionGroup):
        return {type(error).__name__}
    return set().union(*map(names, error.exceptions))


@pytest.mark.parametrize("seed", range(CASES))
def test_shape(seed, record_property):
    error = made(seed)
    record_property("names", " ".join(names(error)))
    record_property("check", has_check(error))
    raise error
'''


@pytest.mark.parametrize("style", ["auto", "native"])
def test_random_shapes(tmp_path: Path, style: str) -> None:
    (tmp_path / "test_suite.py").write_text(SUITE.replace("CASES", str(CASES)), "utf-8")
    clean = {name: value for name, value in os.environ.items() if not name.startswith("PYTEST_")}
    done = subprocess.run(
        [
            *(sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--tb={style}"),
            *("--rootdir", str(tmp_path), "--junitxml=out.xml", ".", "--basetemp=tmp"),
        ],
        cwd=tmp_path,
        capture_output=True,
        env={**clean, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"},
        timeout=300,
    )
    assert done.returncode == 1, done.stdout[-2000:] + done.stderr[-2000:]
    named = 0
    cases = list(ElementTree.parse(tmp_path / "out.xml").iter("testcase"))
    assert len(cases) == CASES
    for case in cases:
        known = {p.get("name"): str(p.get("value")) for p in case.iter("property")}
        name = crash_name(case)
        if name is not None:
            named += 1
            assert known["check"] == "False", (case.get("name"), name)
            assert name.rsplit(".", 1)[-1] in known["names"].split(), (case.get("name"), name)
    assert named > CASES / 3
